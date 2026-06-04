"""
main.py
Entry point for the DScribe Discharge Summary Agent.

Usage:
    python main.py --patient_dir patients/patient_2
    python main.py --patient_dir patients/patient_2 --api_key <your_gemini_key>

The script will:
  1. Find all PDFs in the patient directory
  2. Extract text (text-based PDFs directly, scanned PDFs via OCR)
  3. Run the agentic loop
  4. Write discharge summary + trace to output/
"""
import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime

# ── Ensure local imports work ─────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: E402 – must come after sys.path insert


def parse_args():
    p = argparse.ArgumentParser(description="DScribe Discharge Summary Agent")
    p.add_argument(
        "--patient_dir",
        default="patients/patient_2",
        help="Folder containing patient PDF(s)"
    )
    p.add_argument(
        "--api_key",
        default="",
        help="Groq API key (overrides GROQ_API_KEY env var and config.py)"
    )
    p.add_argument(
        "--ocr_only",
        action="store_true",
        help="Only run OCR extraction, skip agent (for testing)"
    )
    return p.parse_args()


def collect_pdfs(patient_dir: str) -> list[str]:
    base = Path(patient_dir)
    if not base.exists():
        print(f"[ERROR] Patient directory not found: {patient_dir}")
        sys.exit(1)
    pdfs = sorted(base.glob("*.pdf"))
    if not pdfs:
        print(f"[ERROR] No PDF files found in: {patient_dir}")
        sys.exit(1)
    return [str(p) for p in pdfs]


def run_extraction(pdf_paths: list[str]) -> str:
    from pdf_extractor import extract_pdf

    all_sections = []
    for pdf_path in pdf_paths:
        print(f"\n[EXTRACTOR] Processing: {pdf_path}")
        result = extract_pdf(pdf_path)

        if result["error"]:
            print(f"  [WARNING] Extraction error: {result['error']}")
            all_sections.append(f"[EXTRACTION_ERROR: {pdf_path}]\n{result['error']}")
            continue

        print(f"  Method: {result['method']} | Pages: {len(result['pages'])}")
        pages_with_text = sum(1 for p in result["pages"] if p["text"].strip())
        print(f"  Pages with content: {pages_with_text}/{len(result['pages'])}")
        all_sections.append(
            f"### Source Document: {Path(pdf_path).name} (method={result['method']}) ###\n"
            + result["full_text"]
        )

    return "\n\n" + ("=" * 80 + "\n").join(all_sections)


def save_outputs(output: dict, output_dir: str):
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    pid = output["patient_id"].replace(" ", "_")
    ts  = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Discharge summary (human-readable)
    summary_path = Path(output_dir) / f"{pid}_discharge_summary_{ts}.txt"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write(f"DISCHARGE SUMMARY DRAFT\n")
        f.write(f"Patient ID : {output['patient_id']}\n")
        f.write(f"Generated  : {output['generated_at']}\n")
        f.write(f"Iterations : {output['iterations']}\n")
        f.write("=" * 70 + "\n\n")
        f.write(output["summary"])
    print(f"\n[OUTPUT] Discharge summary saved: {summary_path}")

    # Step trace
    trace_path = Path(output_dir) / f"{pid}_trace_{ts}.txt"
    with open(trace_path, "w", encoding="utf-8") as f:
        f.write(output["trace"])
    print(f"[OUTPUT] Agent trace saved     : {trace_path}")

    # Full JSON (for programmatic use / Part 2 learning)
    json_path = Path(output_dir) / f"{pid}_full_{ts}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        # Exclude trace from JSON to keep it clean
        json_out = {k: v for k, v in output.items() if k != "trace"}
        json.dump(json_out, f, indent=2, ensure_ascii=False)
    print(f"[OUTPUT] Full JSON saved       : {json_path}")

    return summary_path


def main():
    args = parse_args()

    # Override API key if passed as argument
    if args.api_key:
        config.GROQ_API_KEY = args.api_key

    patient_id = Path(args.patient_dir).name

    # ── Step 1: Extract PDFs ─────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  PHASE 1: PDF EXTRACTION")
    print("=" * 70)
    pdf_paths = collect_pdfs(args.patient_dir)
    print(f"Found {len(pdf_paths)} PDF(s): {[Path(p).name for p in pdf_paths]}")

    doc_text = run_extraction(pdf_paths)

    if args.ocr_only:
        print("\n[OCR_ONLY mode] Extraction complete. Skipping agent.")
        print("\n--- Extracted Text Preview (first 2000 chars) ---")
        print(doc_text[:2000])
        return

    # ── Step 2: Run Agent ────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  PHASE 2: AGENTIC DISCHARGE SUMMARY GENERATION")
    print("=" * 70)

    if not config.GROQ_API_KEY:
        print("\n[WARNING] No GROQ_API_KEY found.")
        print("  Set it via:  set GROQ_API_KEY=your_key_here")
        print("  Or pass:     python main.py --api_key your_key_here")
        print("  Get a free key at: https://console.groq.com/keys\n")

    from agent import DischargeAgent

    agent = DischargeAgent(patient_id=patient_id, doc_text=doc_text)
    try:
        output = agent.run()
    except StopIteration as e:
        print(f"\n[CAP] Agent stopped: {e}")
        output = agent._build_output()

    # ── Step 3: Save Outputs ─────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  PHASE 3: SAVING OUTPUTS")
    print("=" * 70)
    save_outputs(output, config.OUTPUT_DIR)

    print("\n" + "=" * 70)
    print(f"  DONE — Total iterations: {output['iterations']}/{config.MAX_ITERATIONS}")
    print(f"  Clinician flags raised : {len(output['flags'])}")
    print("=" * 70)

    # Print summary to console
    print("\n" + "=" * 70)
    print("  DISCHARGE SUMMARY DRAFT (console preview)")
    print("=" * 70)
    print(output["summary"][:3000])
    if len(output["summary"]) > 3000:
        print(f"\n... [truncated — see full output file]")


if __name__ == "__main__":
    main()
