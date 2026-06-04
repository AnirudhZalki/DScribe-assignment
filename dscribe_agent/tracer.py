"""
tracer.py
Emits a human-readable, structured trace of every agent step.
Format per step:
  [Step N] REASONING → ACTION → INPUTS → RESULT → NEXT_DECISION
"""
import json
from datetime import datetime


class Tracer:
    def __init__(self, patient_id: str):
        self.patient_id = patient_id
        self.steps: list[dict] = []
        self._start = datetime.now()

    def log(self, step: int, reasoning: str, action: str,
            inputs: dict, result: str, next_decision: str):
        entry = {
            "step"         : step,
            "timestamp"    : datetime.now().isoformat(),
            "reasoning"    : reasoning,
            "action"       : action,
            "inputs"       : inputs,
            "result"       : result,
            "next_decision": next_decision
        }
        self.steps.append(entry)
        self._print(entry)

    def _print(self, e: dict):
        sep = "-" * 70
        print(f"\n{sep}")
        print(f"[Step {e['step']}] @ {e['timestamp']}")
        print(f"  REASONING   : {e['reasoning']}")
        print(f"  ACTION      : {e['action']}")
        if e["inputs"]:
            inp_str = json.dumps(e["inputs"], indent=4)
            print(f"  INPUTS      :\n{self._indent(inp_str)}")
        print(f"  RESULT      : {e['result']}")
        print(f"  NEXT        : {e['next_decision']}")
        print(sep)

    def _indent(self, text: str, spaces: int = 16) -> str:
        pad = " " * spaces
        return "\n".join(pad + line for line in text.splitlines())

    def to_text(self) -> str:
        lines = [
            f"=== AGENT TRACE — Patient: {self.patient_id} ===",
            f"Started : {self._start.isoformat()}",
            f"Total steps: {len(self.steps)}",
            ""
        ]
        for e in self.steps:
            lines += [
                f"[Step {e['step']}] {e['timestamp']}",
                f"  REASONING   : {e['reasoning']}",
                f"  ACTION      : {e['action']}",
                f"  INPUTS      : {json.dumps(e['inputs'])}",
                f"  RESULT      : {e['result']}",
                f"  NEXT        : {e['next_decision']}",
                ""
            ]
        return "\n".join(lines)
