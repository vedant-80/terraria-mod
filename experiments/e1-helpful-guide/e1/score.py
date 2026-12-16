"""Turns raw calls into one scored answer per (arm, case, seed). Shared by validate and analyze."""
import json
import os

from . import verifiers
from .run import CALLS, DATA

GUIDE_ARMS = ["B0", "R1", "R2", "C7"]


def load_calls():
    with open(CALLS, encoding="utf8") as f:
        return [json.loads(line) for line in f]


def load_cases():
    with open(os.path.join(DATA, "cases.json"), encoding="utf8") as f:
        return {c["id"]: c for c in json.load(f)["cases"]}


def answers():
    """Scored answers. R2's final reply is the check call's dialogue with the draft's summary; its latency is
    draft + check; a failed draft fails R2 with the draft's failure type."""
    cases = load_cases()
    out = []
    for row in load_calls():
        case = cases[row["case_id"]]
        if row["arm"] == "R2":
            if row.get("skipped_reason"):
                status, obj = row["draft_status"], None
            else:
                status, obj = verifiers.parse_status(row["content"], row["done_reason"], row["error"])
            dialogue = obj["dialogue"] if obj else ""
            summary = row.get("draft_summary") or ""
            latency = row["draft_wall_s"] + row["wall_s"]
            rewritten = bool(obj) and dialogue.strip() != (row.get("draft_dialogue") or "").strip()
        else:
            status, obj = verifiers.parse_status(row["content"], row["done_reason"], row["error"])
            dialogue = obj["dialogue"] if obj else ""
            summary = obj.get("summary") if obj and isinstance(obj.get("summary"), str) else ""
            latency = row["wall_s"]
            rewritten = None
        out.append({
            "arm": row["arm"], "case_id": row["case_id"], "state": row["state"], "group": row["group"],
            "npc": case["npc"], "seed": row["seed"], "question": case["question"], "facts": case["facts"],
            "dialogue": dialogue, "summary": summary, "latency_s": latency, "rewritten": rewritten,
            "reasoning": obj.get("reasoning") if obj and row["arm"] == "R1" else None,
            **verifiers.score(case, status, dialogue, summary),
        })
    return out
