"""
dashboard_server.py
Flask backend that serves the DScribe dashboard and exposes APIs to:
  - List patients & their output files
  - Run the agent on a patient folder
  - Stream agent progress via SSE
  - Serve the React-style single-page dashboard
"""
import json
import os
import sys
import threading
import re
from pathlib import Path
from datetime import datetime

from flask import Flask, jsonify, request, Response, send_from_directory
from flask_cors import CORS

sys.path.insert(0, str(Path(__file__).parent))

app = Flask(__name__, static_folder="dashboard_ui", static_url_path="")
CORS(app)

PATIENTS_DIR = Path(__file__).parent / "patients"
OUTPUT_DIR   = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# In-memory run status per patient
_run_status: dict[str, dict] = {}


# ── Static dashboard ──────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("dashboard_ui", "index.html")


# ── API: list patients ────────────────────────────────────────────────────────
@app.route("/api/patients")
def list_patients():
    patients = []
    for d in sorted(PATIENTS_DIR.iterdir()):
        if d.is_dir():
            pdfs = list(d.glob("*.pdf"))
            outputs = _get_outputs(d.name)
            patients.append({
                "id"         : d.name,
                "pdfs"       : [p.name for p in pdfs],
                "pdf_count"  : len(pdfs),
                "output_count": len(outputs),
                "last_run"   : outputs[0]["generated_at"] if outputs else None,
            })
    return jsonify(patients)


# ── API: get outputs for a patient ────────────────────────────────────────────
@app.route("/api/patients/<patient_id>/outputs")
def get_outputs(patient_id):
    return jsonify(_get_outputs(patient_id))


# ── API: get a specific output ────────────────────────────────────────────────
@app.route("/api/outputs/<filename>")
def get_output(filename):
    json_path = OUTPUT_DIR / filename
    if not json_path.exists():
        return jsonify({"error": "Not found"}), 404
    data = json.loads(json_path.read_text(encoding="utf-8"))
    # Also attach trace if available
    trace_file = filename.replace("_full_", "_trace_").replace(".json", ".txt")
    trace_path = OUTPUT_DIR / trace_file
    if trace_path.exists():
        data["trace"] = trace_path.read_text(encoding="utf-8", errors="replace")
    return jsonify(data)


# ── API: run agent ────────────────────────────────────────────────────────────
@app.route("/api/run", methods=["POST"])
def run_agent():
    body       = request.get_json(force=True)
    patient_id = body.get("patient_id", "")
    api_key    = body.get("api_key", "")

    if not patient_id:
        return jsonify({"error": "patient_id required"}), 400

    patient_dir = PATIENTS_DIR / patient_id
    if not patient_dir.exists():
        return jsonify({"error": f"Patient folder not found: {patient_id}"}), 404

    if patient_id in _run_status and _run_status[patient_id].get("running"):
        return jsonify({"error": "Agent already running for this patient"}), 409

    _run_status[patient_id] = {"running": True, "log": [], "result": None, "error": None}

    def _run():
        try:
            import config
            config.load_dotenv() # Reload from .env in case it was updated on disk
            if api_key:
                config.GROQ_API_KEY = api_key

            from pdf_extractor import extract_pdf
            from agent import DischargeAgent

            pdfs = sorted(patient_dir.glob("*.pdf"))
            doc_text = ""
            for pdf in pdfs:
                res = extract_pdf(str(pdf))
                _log(patient_id, f"Extracted {pdf.name} ({res['method']}, {len(res['pages'])} pages)")
                doc_text += f"\n\n### {pdf.name} ###\n{res['full_text']}"

            _log(patient_id, "Starting agent loop...")
            agent = DischargeAgent(patient_id=patient_id, doc_text=doc_text)

            # Monkey-patch tracer to also push to SSE log
            orig_log = agent.tracer.log
            def _patched_log(step, reasoning, action, inputs, result, next_decision):
                orig_log(step, reasoning, action, inputs, result, next_decision)
                _log(patient_id, f"[Step {step}] {action} | {result[:120]}")
            agent.tracer.log = _patched_log

            try:
                output = agent.run()
            except StopIteration as e:
                _log(patient_id, f"[CAP] {e}")
                output = agent._build_output()

            # Save outputs
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            pid = patient_id.replace(" ", "_")
            json_path = OUTPUT_DIR / f"{pid}_full_{ts}.json"
            trace_path = OUTPUT_DIR / f"{pid}_trace_{ts}.txt"
            summary_path = OUTPUT_DIR / f"{pid}_discharge_summary_{ts}.txt"

            with open(json_path, "w", encoding="utf-8") as f:
                json.dump({k: v for k, v in output.items() if k != "trace"}, f, indent=2, ensure_ascii=False)
            with open(trace_path, "w", encoding="utf-8") as f:
                f.write(output.get("trace", ""))
            with open(summary_path, "w", encoding="utf-8") as f:
                f.write(output.get("summary", ""))

            _run_status[patient_id]["result"] = json_path.name
            _log(patient_id, f"DONE — saved {json_path.name}")

        except Exception as exc:
            _run_status[patient_id]["error"] = str(exc)
            _log(patient_id, f"ERROR: {exc}")
        finally:
            _run_status[patient_id]["running"] = False

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"status": "started", "patient_id": patient_id})


# ── API: SSE log stream ───────────────────────────────────────────────────────
@app.route("/api/run/<patient_id>/stream")
def stream_log(patient_id):
    def generate():
        sent = 0
        import time
        while True:
            status = _run_status.get(patient_id, {})
            logs = status.get("log", [])
            while sent < len(logs):
                yield f"data: {json.dumps({'msg': logs[sent]})}\n\n"
                sent += 1
            if not status.get("running", False):
                result = status.get("result")
                error  = status.get("error")
                yield f"data: {json.dumps({'done': True, 'result': result, 'error': error})}\n\n"
                break
            time.sleep(0.3)
    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── API: run status ───────────────────────────────────────────────────────────
@app.route("/api/run/<patient_id>/status")
def run_status(patient_id):
    return jsonify(_run_status.get(patient_id, {"running": False}))


# ── API: learning loop report ──────────────────────────────────────────────────
@app.route("/api/learning/report")
def learning_report():
    import learning
    mem = learning.load_memory()
    rewards = mem.get("rewards", [])
    avg_reward = round(sum(rewards) / max(len(rewards), 1), 4) if rewards else 0.0
    return jsonify({
        "iterations": mem.get("iterations", 0),
        "rewards": rewards,
        "lessons": mem.get("lessons", []),
        "avg_reward": avg_reward,
        "total_corrections": len(mem.get("corrections", {}))
    })


# ── API: submit clinician review / save edited draft ───────────────────────────
@app.route("/api/outputs/<filename>/review", methods=["POST"])
def review_output(filename):
    body = request.get_json(force=True)
    edited_text = body.get("summary", "")
    if not edited_text:
        return jsonify({"error": "summary is required"}), 400

    json_path = OUTPUT_DIR / filename
    if not json_path.exists():
        return jsonify({"error": "Output file not found"}), 404

    # Load existing draft data
    data = json.loads(json_path.read_text(encoding="utf-8"))
    draft_text = data.get("summary", "")

    # Clean up flags section if present in summary text for learning
    # learning loop compares draft text against edited text
    flag_header = "=" * 60 + "\nCLINICIAN REVIEW FLAGS"
    if flag_header in draft_text:
        draft_text = draft_text.split(flag_header)[0].strip()
    if flag_header in edited_text:
        edited_text = edited_text.split(flag_header)[0].strip()

    import learning
    metrics = learning.update_memory(draft_text, edited_text)

    # Save updated reviewed summary back
    data["summary"] = edited_text
    data["reviewed"] = True
    data["reviewed_at"] = datetime.now().isoformat()
    data["learning_metrics"] = metrics

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    # Update human-readable summary text file
    summary_file = filename.replace("_full_", "_discharge_summary_").replace(".json", ".txt")
    summary_path = OUTPUT_DIR / summary_file
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write(f"DISCHARGE SUMMARY (REVIEWED & SIGNED OFF)\n")
        f.write(f"Patient ID : {data.get('patient_id')}\n")
        f.write(f"Generated  : {data.get('generated_at')}\n")
        f.write(f"Reviewed   : {data['reviewed_at']}\n")
        f.write("=" * 70 + "\n\n")
        f.write(edited_text)

    return jsonify({"status": "ok", "metrics": metrics})


# ── API: get patient source notes (cached or dynamic) ──────────────────────────
@app.route("/api/patients/<patient_id>/source_notes")
def get_patient_source_notes(patient_id):
    patient_dir = PATIENTS_DIR / patient_id
    if not patient_dir.exists():
        return jsonify({"error": "Patient folder not found"}), 404

    # Check for cached text first to avoid slow OCR
    cache_path = patient_dir / "extracted_text.txt"
    if cache_path.exists():
        return jsonify({"source_notes": cache_path.read_text(encoding="utf-8")})

    # If patient 2 and we have patient2_full.txt in the root/workspace folder, cache and serve it
    if patient_id == "patient_2":
        root_full_txt = Path(__file__).parent.parent / "patient2_full.txt"
        if root_full_txt.exists():
            text = root_full_txt.read_text(encoding="utf-8", errors="replace")
            cache_path.write_text(text, encoding="utf-8")
            return jsonify({"source_notes": text})

    # Fallback: extract on the fly
    from pdf_extractor import extract_pdf
    pdfs = sorted(patient_dir.glob("*.pdf"))
    doc_text = ""
    for pdf in pdfs:
        res = extract_pdf(str(pdf))
        doc_text += f"\n\n### {pdf.name} ###\n{res['full_text']}"

    if doc_text:
        cache_path.write_text(doc_text, encoding="utf-8")

    return jsonify({"source_notes": doc_text})


# ── Helpers ───────────────────────────────────────────────────────────────────
def _get_outputs(patient_id: str) -> list:
    results = []
    pid = patient_id.replace(" ", "_")
    for f in sorted(OUTPUT_DIR.glob(f"{pid}_full_*.json"), reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            results.append({
                "filename"    : f.name,
                "generated_at": data.get("generated_at", ""),
                "iterations"  : data.get("iterations", 0),
                "flag_count"  : len(data.get("flags", [])),
                "patient_id"  : data.get("patient_id", patient_id),
                "reviewed"    : data.get("reviewed", False),
            })
        except Exception:
            pass
    return results


def _log(patient_id: str, msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    _run_status.setdefault(patient_id, {"running": False, "log": [], "result": None, "error": None})
    _run_status[patient_id]["log"].append(entry)
    print(entry)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  DScribe Dashboard")
    print("  Open: http://localhost:5000")
    print("="*60 + "\n")
    app.run(debug=False, port=5000, threaded=True)
