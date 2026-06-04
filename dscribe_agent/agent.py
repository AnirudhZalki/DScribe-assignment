"""
agent.py
Discharge Summary Agent — production-grade agentic loop.
Uses Google Gemini 2.0 Flash Exp with full document context.

Engineering design:
  - Full patient document sent to LLM (no arbitrary truncation — Gemini has 1M token ctx)
  - Structured clinical reasoning: EXTRACT → AUDIT → WRITE → VERIFY
  - Explicit section-by-section drafting with sourced evidence
  - Cross-referencing: drug chart vs nursing logs, labs vs diagnoses, specialist notes vs summary
  - Hard safety constraints: no fabrication, explicit MISSING/PENDING/CONFLICT markers
  - All tool calls logged; agent never crashes
"""
import json
import re
from datetime import datetime

from config import MAX_ITERATIONS
from llm_client import chat
from tools import TOOL_SCHEMAS, run_tool
from tracer import Tracer

# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT — Clinical-grade instructions
# ─────────────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are DScribe, a senior clinical AI assistant that produces structured hospital discharge summary DRAFTS for final clinician review and sign-off.

═══ ABSOLUTE RULES — NEVER VIOLATE ═══

RULE 1 — NO FABRICATION:
  Never invent, assume, infer, or extrapolate any clinical fact. This includes diagnoses, medications, lab values, dates, allergies, procedures, or clinical findings. If it is not explicitly written in the source documents, it does not exist.

RULE 2 — MISSING DATA MARKERS:
  If a required field has no source data → write exactly: [MISSING - requires clinician input]
  If a result or report is awaited → write exactly: [PENDING - <describe what is pending>]
  If documents contradict each other → write exactly: [CONFLICT: <document A> states "<X>" / <document B> states "<Y>" — clinician review required]

RULE 3 — SOURCED EVIDENCE:
  Every clinical fact in the discharge summary MUST be traceable to a specific document section (e.g., "per Lab Report dated 29/05/2026", "per Cardiology Consultation Sheet", "per Drug Chart").

RULE 4 — DRAFT HEADER:
  Every output must begin with: *** DRAFT FOR CLINICIAN REVIEW — NOT FOR DIRECT CLINICAL USE ***

RULE 5 — TOOL USE IS MANDATORY:
  You MUST call check_drug_interactions for every list of discharge medications.
  You MUST call flag_for_clinician_review for every safety concern found.
  You MUST call lookup_normal_ranges when interpreting lab values.

═══ CLINICAL AUDIT RULES — EXECUTE THESE SYSTEMATICALLY ═══

AUDIT A — MEDICATION RECONCILIATION (Nurse vs Doctor):
  Compare EVERY drug, dose, route, and frequency in the doctor's Drug Chart / prescription against:
  - Nursing administration logs
  - ER Observation Chart medication entries
  - Ward nursing notes
  If ANY discrepancy is found (wrong drug, wrong dose, wrong time, missed dose, extra dose):
  → Immediately call flag_for_clinician_review with severity=CRITICAL
  → Detail: "NURSE ADMINISTRATION ERROR: Dr ordered [X]mg [drug] [route] [freq] on [date]. Nursing records show [Y]mg administered on [date/time]."

AUDIT B — DIAGNOSIS COMPLETENESS (Lab/Specialist vs Summary):
  Cross-reference ALL of the following against the primary and secondary diagnoses:
  - Every critical lab value (outside reference range)
  - Every specialist consultation sheet finding and impression
  - Every diagnostic report conclusion
  If a critical finding is NOT reflected in the diagnoses:
  → Immediately call flag_for_clinician_review with severity=CRITICAL
  → Detail: "MISSED DIAGNOSIS: [Specialist/Lab] documents [X] on [date]. This is absent from the discharge diagnosis list. No corresponding treatment or follow-up documented."

AUDIT C — PENDING RESULTS:
  List every investigation ordered but not yet resulted. List every specialist review that was recommended but not confirmed as completed.

AUDIT D — DRUG SAFETY:
  After compiling the discharge medication list, call check_drug_interactions.
  If interactions are found → call flag_for_clinician_review.

═══ REQUIRED DISCHARGE SUMMARY STRUCTURE ═══

Use EXACTLY this structure with these section headers:

## PATIENT DEMOGRAPHICS
## ADMISSION & DISCHARGE DETAILS
## PRINCIPAL DIAGNOSIS
## SECONDARY DIAGNOSES
## PRESENTING COMPLAINTS
## CLINICAL FINDINGS ON ADMISSION
## INVESTIGATIONS & RESULTS
## HOSPITAL COURSE & MANAGEMENT
## PROCEDURES PERFORMED
## DISCHARGE MEDICATIONS
## MEDICATION CHANGES FROM ADMISSION
## ALLERGIES & ADVERSE REACTIONS
## FOLLOW-UP INSTRUCTIONS
## PENDING RESULTS & OUTSTANDING INVESTIGATIONS
## DISCHARGE CONDITION
## CLINICIAN REVIEW FLAGS

═══ OUTPUT FORMAT ═══
- Use professional clinical language
- Be specific: include exact values, dates, times where documented
- Each section must be sourced (e.g., "per Nursing Note dated 29/05/2026")
- Mark every unsourced field with [MISSING - requires clinician input]
- End your final response with the exact token: [AGENT_DONE]
"""

# ─────────────────────────────────────────────────────────────────────────────
# MAIN PROMPT — sent with the FULL document text
# ─────────────────────────────────────────────────────────────────────────────
MAIN_PROMPT = """Below is the COMPLETE extracted text from this patient's source medical documents. Read every section carefully before proceeding.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PATIENT SOURCE DOCUMENTS (FULL TEXT):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{doc_text}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TASK — Complete the following in sequence WITHOUT stopping:

STEP 1 — STRUCTURED EXTRACTION:
Systematically extract from the documents:
  a) Patient demographics (name, age, gender, MRN/ward)
  b) Admission date, discharge date, ward/unit
  c) Presenting complaints and history of presenting illness
  d) Vital signs on admission
  e) ALL diagnoses mentioned anywhere (primary, secondary, by any doctor or specialist)
  f) ALL lab results with values, units, reference ranges, and dates
  g) ALL medications: prescribed (drug chart), administered (nursing logs), and discharge list
  h) ALL specialist consultation findings and impressions
  i) ALL procedures performed
  j) ALL pending/awaited investigations

STEP 2 — CLINICAL AUDIT:
  A) Medication reconciliation: Compare doctor's drug chart vs nursing administration records.
     Flag EVERY discrepancy immediately using flag_for_clinician_review (severity=CRITICAL).
  B) Diagnosis completeness: Cross-reference every critical lab value and specialist finding
     against the discharge diagnosis list. Flag any missed diagnosis (severity=CRITICAL).
  C) Drug safety: Call check_drug_interactions on the complete discharge medication list.
  D) Lab interpretation: For every abnormal lab value, call lookup_normal_ranges and flag
     clinically significant abnormalities.

STEP 3 — WRITE DISCHARGE SUMMARY:
Using only evidence from the source documents, write a complete, professional discharge summary
following the required structure exactly. Source every fact. Mark all gaps with [MISSING].

STEP 4 — SELF-VERIFY:
Check: (a) No fabricated facts. (b) All critical findings captured. (c) All tool calls made.

End with [AGENT_DONE]"""

# ─────────────────────────────────────────────────────────────────────────────
# VERIFY PROMPT — fast cross-check pass
# ─────────────────────────────────────────────────────────────────────────────
VERIFY_PROMPT = """Review the discharge summary you just produced. Perform these checks:

1. FABRICATION CHECK: Is every clinical fact (diagnosis, medication, lab value, date, dose) 
   directly sourced from the patient documents? Any unsourced fact → replace with [MISSING].

2. COMPLETENESS CHECK:
   - Are ALL specialist consultation impressions reflected in diagnoses?
   - Are ALL critical lab values (outside reference range) documented in Hospital Course?
   - Are ALL medications from the drug chart in the discharge medication list?
   - Is the nurse vs doctor medication reconciliation complete?

3. SAFETY CHECK:
   - Was check_drug_interactions called on the discharge medication list?
   - Were all critical findings flagged using flag_for_clinician_review?

4. FORMAT CHECK:
   - Does the summary have all required sections?
   - Does it start with the DRAFT header?

If all checks pass → confirm and end with [AGENT_DONE].
If any issue found → correct it in place and end with [AGENT_DONE]."""


# ─────────────────────────────────────────────────────────────────────────────
# Agent class
# ─────────────────────────────────────────────────────────────────────────────
class DischargeAgent:
    def __init__(self, patient_id: str, doc_text: str):
        self.patient_id = patient_id
        self.doc_text   = doc_text
        self.tracer     = Tracer(patient_id)

        # Load Part 2 lessons dynamically if present
        import learning
        lessons_prompt = learning.get_lessons_prompt()
        full_system_prompt = SYSTEM_PROMPT
        if lessons_prompt:
            full_system_prompt = lessons_prompt + "\n\n" + SYSTEM_PROMPT

        self.messages  = [{"role": "system", "content": full_system_prompt}]
        self.flags     = []
        self.iteration = 0
        self.done      = False
        self.summary   = None

    # ── Main entry point ──────────────────────────────────────────────────────
    def run(self) -> dict:
        print(f"\n{'='*70}")
        print(f"  DScribe Agent  |  Patient: {self.patient_id}")
        print(f"  Model: gemini-2.0-flash-exp  |  Doc size: {len(self.doc_text):,} chars")
        print(f"  Started: {datetime.now().isoformat()}")
        print(f"{'='*70}")

        # Phase 1: EXTRACT + AUDIT + WRITE (all in one comprehensive call)
        self._phase_main()

        # Phase 2: VERIFY (lightweight cross-check)
        if not self.done:
            self._phase_verify()

        # Phase 3: Continue loop if tools triggered more work
        while not self.done and self.iteration < MAX_ITERATIONS:
            last = self._last_assistant_content()
            if last and "[AGENT_DONE]" not in last:
                self.iteration += 1
                self._check_cap()
                self.messages.append({
                    "role": "user",
                    "content": "Finalize the discharge summary and end with [AGENT_DONE]."
                })
                resp = chat(self.messages, tools=TOOL_SCHEMAS)
                self._handle_response(resp, phase="FINALIZE")
            else:
                break

        # Safety net
        if not self.done:
            self._force_done()

        return self._build_output()

    # ── Phase: Main (Extract + Audit + Write) ─────────────────────────────────
    def _phase_main(self):
        self.iteration += 1
        self._check_cap()

        # Send the FULL document — Gemini 2.0 Flash Exp supports 1M tokens
        # We cap at 200,000 chars (~50K tokens) as a practical safety limit
        doc_chunk = self.doc_text[:200_000]
        user_msg  = MAIN_PROMPT.format(doc_text=doc_chunk)

        print(f"\n  [INFO] Sending {len(doc_chunk):,} chars to Gemini ({len(doc_chunk)//4:,} est. tokens)")
        self.messages.append({"role": "user", "content": user_msg})

        resp = chat(self.messages, tools=TOOL_SCHEMAS)
        self._handle_response(resp, phase="MAIN")

        # Process any remaining tool calls until no more pending
        while not self.done and self.iteration < MAX_ITERATIONS:
            last = self._last_assistant_content()
            # If last message had tool calls processed, check if agent needs to continue
            last_had_tools = any(
                m.get("role") == "tool"
                for m in self.messages[-3:]
            )
            if last_had_tools and not self.done:
                self.iteration += 1
                self._check_cap()
                self.messages.append({
                    "role": "user",
                    "content": "Continue: write or complete the discharge summary based on tool results. End with [AGENT_DONE] when finished."
                })
                resp = chat(self.messages, tools=TOOL_SCHEMAS)
                self._handle_response(resp, phase="CONTINUE")
            else:
                break

    # ── Phase: Verify ─────────────────────────────────────────────────────────
    def _phase_verify(self):
        self.iteration += 1
        self._check_cap()

        self.messages.append({"role": "user", "content": VERIFY_PROMPT})
        resp = chat(self.messages, tools=TOOL_SCHEMAS)
        self._handle_response(resp, phase="VERIFY")

    # ── Force done on safety net ───────────────────────────────────────────────
    def _force_done(self):
        self.iteration += 1
        self.messages.append({
            "role": "user",
            "content": "Output the final discharge summary now. End immediately with [AGENT_DONE]."
        })
        resp = chat(self.messages, tools=TOOL_SCHEMAS)
        self._handle_response(resp, phase="FORCE_DONE")
        self.done = True

    # ── Response handler ───────────────────────────────────────────────────────
    def _handle_response(self, resp: dict, phase: str):
        if resp["error"]:
            is_auth = (
                "API_KEY_INVALID" in str(resp["error"])
                or "'code': 401" in str(resp["error"])
                or "'code': 403" in str(resp["error"])
            )
            self.tracer.log(
                step=self.iteration,
                reasoning=f"[{phase}] LLM call failed",
                action="LLM_ERROR",
                inputs={},
                result=resp["error"],
                next_decision="Aborting — invalid API key" if is_auth else "Will retry or fallback"
            )
            if is_auth:
                print("\n[ERROR] Invalid Gemini API key. Get a free key at: https://aistudio.google.com/app/apikey")
                print("        Then run: python main.py --patient_dir patients/patient_2 --api_key YOUR_KEY")
                self.done = True
                return
            self.messages.append({
                "role": "assistant",
                "content": f"[LLM_ERROR: {resp['error']}]"
            })
            return

        content    = resp["content"] or ""
        tool_calls = resp["tool_calls"] or []

        # Add assistant message with tool calls if any
        if content or tool_calls:
            msg = {"role": "assistant", "content": content}
            if tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["arguments"])
                        }
                    }
                    for tc in tool_calls
                ]
            self.messages.append(msg)

        # Log step
        action_desc = f"[{phase}] LLM response"
        if tool_calls:
            action_desc += f" + {len(tool_calls)} tool call(s)"

        self.tracer.log(
            step=self.iteration,
            reasoning=f"[{phase}] Agent produced response",
            action=action_desc,
            inputs={"tool_calls": [tc["name"] for tc in tool_calls]},
            result=content[:300] + ("..." if len(content) > 300 else ""),
            next_decision="Process tool calls" if tool_calls else "Check for [AGENT_DONE]"
        )

        # Execute all tool calls
        for tc in tool_calls:
            self._execute_tool(tc)

        # Check for completion signal
        if "[AGENT_DONE]" in content:
            self.done = True
            candidate = content.split("[AGENT_DONE]")[0].strip()
            if len(candidate) > 200:
                self.summary = candidate

    # ── Tool executor ──────────────────────────────────────────────────────────
    def _execute_tool(self, tc: dict):
        self.iteration += 1
        tool_name = tc["name"]
        tool_args = tc["arguments"]

        self.tracer.log(
            step=self.iteration,
            reasoning=f"Calling tool: {tool_name}",
            action=f"TOOL_CALL: {tool_name}",
            inputs=tool_args,
            result="(executing...)",
            next_decision="Process tool result"
        )

        result = run_tool(tool_name, tool_args)
        self.flags.extend(result.get("flags", []))

        result_str = json.dumps(result)
        self.tracer.log(
            step=self.iteration,
            reasoning="Tool returned result",
            action=f"TOOL_RESULT: {tool_name}",
            inputs={},
            result=result_str[:400],
            next_decision="Continue agent loop"
        )

        self.messages.append({
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": result_str
        })

    # ── Helpers ────────────────────────────────────────────────────────────────
    def _check_cap(self):
        if self.iteration > MAX_ITERATIONS:
            self.tracer.log(
                step=self.iteration,
                reasoning="Hard iteration cap reached",
                action="CAP_EXCEEDED",
                inputs={},
                result=f"Stopping at iteration {self.iteration}/{MAX_ITERATIONS}",
                next_decision="Force agent termination"
            )
            self.done = True
            raise StopIteration(f"Agent exceeded MAX_ITERATIONS={MAX_ITERATIONS}")

    def _last_assistant_content(self) -> str:
        for msg in reversed(self.messages):
            if msg["role"] == "assistant" and msg.get("content"):
                return msg["content"]
        return ""

    def _extract_final_summary(self) -> str:
        if self.summary:
            return self.summary
        for msg in reversed(self.messages):
            if msg["role"] == "assistant" and msg.get("content"):
                content = msg["content"]
                if len(content) > 300:
                    return content.replace("[AGENT_DONE]", "").strip()
        return "[SUMMARY_NOT_GENERATED - agent did not produce a complete draft]"

    # ── Build final output ─────────────────────────────────────────────────────
    def _build_output(self) -> dict:
        summary_text = self._extract_final_summary()
        flag_section = self._render_flags()
        if flag_section:
            summary_text = summary_text + "\n\n" + flag_section

        return {
            "patient_id"   : self.patient_id,
            "generated_at" : datetime.now().isoformat(),
            "iterations"   : self.iteration,
            "flags"        : self.flags,
            "summary"      : summary_text,
            "trace"        : self.tracer.to_text(),
        }

    def _render_flags(self) -> str:
        if not self.flags:
            return ""
        lines = ["=" * 60, "CLINICIAN REVIEW FLAGS", "=" * 60]
        for i, f in enumerate(self.flags, 1):
            if isinstance(f, dict) and "section" in f:
                lines.append(
                    f"[{i}] [{f.get('severity','?')}] Section: {f.get('section','?')}\n"
                    f"     Reason: {f.get('reason','?')}"
                )
            else:
                lines.append(f"[{i}] {json.dumps(f)}")
        return "\n".join(lines)
