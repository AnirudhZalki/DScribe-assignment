"""
tools.py
Mock clinical tools the agent can invoke.
Each tool returns {"status": "ok"|"error", "result": ..., "flags": [...]}
"""
import random

# ── Known drug interaction pairs (mock database) ──────────────────────────────
_INTERACTIONS = {
    frozenset(["warfarin", "aspirin"]): "HIGH: Increased bleeding risk",
    frozenset(["metformin", "contrast"]): "HIGH: Risk of lactic acidosis",
    frozenset(["ssri", "tramadol"]): "MODERATE: Serotonin syndrome risk",
    frozenset(["ciprofloxacin", "antacid"]): "MODERATE: Reduced ciprofloxacin absorption",
    frozenset(["metronidazole", "alcohol"]): "HIGH: Disulfiram-like reaction",
    frozenset(["nsaid", "anticoagulant"]): "HIGH: Increased bleeding risk",
    frozenset(["meftal", "anticoagulant"]): "MODERATE: GI bleed risk (NSAID)",
}

# ── Tool definitions (schema exposed to the LLM) ─────────────────────────────
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "check_drug_interactions",
            "description": (
                "Check for known drug-drug interactions among a list of medications. "
                "Returns any flagged interaction pairs with severity."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "medications": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of medication names (lowercase)"
                    }
                },
                "required": ["medications"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "flag_for_clinician_review",
            "description": (
                "Escalate an issue for mandatory clinician review. "
                "Use when data is missing, conflicting, or clinically unsafe to resolve automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section": {
                        "type": "string",
                        "description": "Discharge summary section affected"
                    },
                    "reason": {
                        "type": "string",
                        "description": "Clear description of what needs clinician attention"
                    },
                    "severity": {
                        "type": "string",
                        "enum": ["INFO", "WARNING", "CRITICAL"],
                        "description": "How urgently clinician review is needed"
                    }
                },
                "required": ["section", "reason", "severity"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_normal_ranges",
            "description": "Return normal reference ranges for a lab test by name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "test_name": {
                        "type": "string",
                        "description": "Name of the lab test, e.g. 'serum sodium', 'hemoglobin'"
                    }
                },
                "required": ["test_name"]
            }
        }
    }
]

# ── Reference ranges (mock) ───────────────────────────────────────────────────
_RANGES = {
    "serum sodium":      "136-146 mmol/L",
    "serum potassium":   "3.5-5.0 mmol/L",
    "serum creatinine":  "0.6-1.2 mg/dL",
    "hemoglobin":        "12.0-17.5 g/dL",
    "blood sugar":       "70-140 mg/dL (fasting: 70-100)",
    "wbc":               "4000-11000 cells/cumm",
    "platelet count":    "1.5-4.5 Lakhs/cumm",
    "tsh":               "0.4-4.0 mIU/L",
    "serum chloride":    "96-107 mmol/L",
    "bicarbonate":       "20-28 mmol/L",
    "ph":                "7.35-7.45",
}


# ── Tool dispatcher ───────────────────────────────────────────────────────────
def run_tool(name: str, args: dict) -> dict:
    """Dispatch a tool call and return structured result."""
    try:
        if name == "check_drug_interactions":
            return _check_drug_interactions(args["medications"])
        elif name == "flag_for_clinician_review":
            return _flag_for_clinician_review(args["section"], args["reason"], args["severity"])
        elif name == "lookup_normal_ranges":
            return _lookup_normal_ranges(args["test_name"])
        else:
            return {"status": "error", "result": f"Unknown tool: {name}", "flags": []}
    except Exception as exc:
        return {"status": "error", "result": f"Tool {name} failed: {exc}", "flags": []}


def _check_drug_interactions(medications: list) -> dict:
    meds_lower = [m.lower().strip() for m in medications]
    found = []
    for pair, msg in _INTERACTIONS.items():
        pair_list = list(pair)
        # Partial match: check if any med name contains the key
        matches = [m for m in meds_lower if any(k in m for k in pair_list)]
        if len(matches) >= 2:
            found.append({"pair": pair_list, "interaction": msg})
    if found:
        return {
            "status": "ok",
            "result": f"Found {len(found)} interaction(s)",
            "flags": found
        }
    return {"status": "ok", "result": "No known interactions found", "flags": []}


def _flag_for_clinician_review(section: str, reason: str, severity: str) -> dict:
    flag = {"section": section, "reason": reason, "severity": severity}
    return {
        "status": "ok",
        "result": f"[{severity}] Flagged '{section}' for clinician review",
        "flags": [flag]
    }


def _lookup_normal_ranges(test_name: str) -> dict:
    key = test_name.lower().strip()
    for k, v in _RANGES.items():
        if k in key or key in k:
            return {"status": "ok", "result": f"{test_name}: normal range = {v}", "flags": []}
    return {"status": "ok", "result": f"No reference range found for '{test_name}'", "flags": []}
