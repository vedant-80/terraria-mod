"""Experiment 1 runner (PLAN.md v4, "Arms", "Execution", "Logging").

Usage: python -m e1.run [--limit N] [--arms B0,R1,R2,SMOKE,C7]
Resumable: calls already in data/calls.jsonl are skipped.
"""
import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
CALLS = os.path.join(DATA, "calls.jsonl")
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
SMALL, LARGE = "qwen2.5:1.5b", "qwen2.5:7b"
SEEDS = [1, 2, 3, 4, 5]
SHUFFLE_SEED = 2026
TIMEOUT_S = 45

# Production schema, serialized in the same property order as OllamaModelClient.ChatAsync.
B0_SCHEMA = {"type": "object", "properties": {
    "dialogue": {"type": "string", "maxLength": 600},
    "summary": {"type": "string", "maxLength": 1200},
    "affinityDelta": {"type": "integer", "minimum": -2, "maximum": 2}},
    "required": ["dialogue", "summary", "affinityDelta"], "additionalProperties": False}
R1_SCHEMA = {"type": "object", "properties": {
    "reasoning": {"type": "string", "maxLength": 800}, **B0_SCHEMA["properties"]},
    "required": ["reasoning", "dialogue", "summary", "affinityDelta"], "additionalProperties": False}
R2_SCHEMA = {"type": "object", "properties": {"dialogue": {"type": "string", "maxLength": 600}},
             "required": ["dialogue"], "additionalProperties": False}
B0_OPTIONS = {"num_predict": 600, "num_ctx": 6144, "temperature": 0.7}
R1_OPTIONS = {**B0_OPTIONS, "num_predict": 1000}
R2_OPTIONS = {"num_predict": 600, "num_ctx": 6144, "temperature": 0}
R2_SYSTEM = ("You review a Terraria NPC's reply before the player sees it. Return JSON only: {\"dialogue\": \"...\"}. "
             "Keep the reply's voice and length. If it names any boss, enemy or event that is not listed in the world "
             "facts as defeated or as a next challenge, or claims the player defeated something the facts do not list "
             "as defeated, rewrite it to fix only that. Otherwise return it unchanged.")

HARNESS_FILES = ["PLAN.md", "exporter/Program.cs", "e1/lexicon.py", "e1/verifiers.py", "e1/run.py",
                 "e1/analyze.py", "e1/validate.py", "e1/score.py", "tests/test_verifiers.py", "tests/test_cases.py",
                 "data/cases.json"]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def harness_hashes():
    return {p: sha256(os.path.join(HERE, p)) for p in HARNESS_FILES}


def load_cases():
    with open(os.path.join(DATA, "cases.json"), encoding="utf8") as f:
        return json.load(f)["cases"]


def chat(model, messages, schema, options, seed):
    body = {"model": model, "messages": messages, "stream": False, "format": schema,
            "options": {**options, "seed": seed}, "keep_alive": "5m"}
    request = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            reply = json.load(response)
        error = None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        reply, error = {}, f"{type(e).__name__}: {e}"
    wall = time.perf_counter() - started
    return {
        "content": reply.get("message", {}).get("content"), "done_reason": reply.get("done_reason"),
        "prompt_eval_count": reply.get("prompt_eval_count"), "eval_count": reply.get("eval_count"),
        "prompt_eval_duration": reply.get("prompt_eval_duration"), "eval_duration": reply.get("eval_duration"),
        "total_duration": reply.get("total_duration"), "load_duration": reply.get("load_duration"),
        "wall_s": wall, "error": error, "request": body,
    }


def model_digest(model):
    with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=10) as r:
        for m in json.load(r)["models"]:
            if m["name"] == model:
                return m["digest"]
    raise SystemExit(f"Model {model} is not installed")


def warm_up(model, case):
    for seed in (101, 102, 103):  # discarded
        chat(model, case["messages_b0"], B0_SCHEMA, B0_OPTIONS, seed)


def write_manifest():
    with urllib.request.urlopen(OLLAMA + "/api/version", timeout=10) as r:
        ollama_version = json.load(r)["version"]
    smi = next((p for p in ("nvidia-smi", "/usr/lib/wsl/lib/nvidia-smi") if shutil.which(p) or os.path.exists(p)), None)
    gpu = subprocess.run([smi, "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True).stdout.strip() if smi else "unknown"
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=HERE, capture_output=True, text=True).stdout.strip()
    manifest = {"git_commit": commit, "git_dirty_in_experiment": bool(dirty), "hashes": harness_hashes(),
                "ollama_version": ollama_version, "gpu": gpu, "shuffle_seed": SHUFFLE_SEED, "seeds": SEEDS,
                "models": {SMALL: model_digest(SMALL), LARGE: model_digest(LARGE)},
                "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    path = os.path.join(DATA, "manifest.json")
    if os.path.exists(path):
        with open(path, encoding="utf8") as f:
            old = json.load(f)
        if old["hashes"] != manifest["hashes"]:
            raise SystemExit("Harness changed since the manifest was written; refusing to mix runs.")
        return old
    with open(path, "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


def done_keys():
    keys = {}
    if os.path.exists(CALLS):
        with open(CALLS, encoding="utf8") as f:
            for line in f:
                row = json.loads(line)
                keys[(row["arm"], row["case_id"], row["seed"])] = row
    return keys


def append(row):
    with open(CALLS, "a", encoding="utf8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", default="B0,R1,R2,SMOKE,C7")
    parser.add_argument("--limit", type=int, default=0, help="stop after N new calls (for smoke testing)")
    args = parser.parse_args()
    arms = set(args.arms.split(","))
    manifest = write_manifest()
    cases = load_cases()
    guide = [c for c in cases if c["group"] == "guide"]
    smoke = [c for c in cases if c["group"] == "smoke"]
    by_id = {c["id"]: c for c in cases}
    done = done_keys()
    budget = [args.limit or 10**9]

    def record(arm, case, seed, model, result, extra=None):
        row = {"arm": arm, "case_id": case["id"], "state": case["state"], "group": case["group"], "seed": seed,
               "model": model, "digest": manifest["models"][model], **result, **(extra or {})}
        append(row)
        done[(arm, case["id"], seed)] = row
        budget[0] -= 1

    # Block 1: B0 and R1 interleaved in one shuffled order on the small model.
    if arms & {"B0", "R1", "R2"}:
        warm_up(SMALL, guide[0])
        order = [(arm, c["id"], s) for c in guide for s in SEEDS for arm in ("B0", "R1")]
        random.Random(SHUFFLE_SEED).shuffle(order)
        for arm, cid, seed in order:
            if budget[0] <= 0:
                return
            if arm not in arms and not (arm == "B0" and "R2" in arms) or (arm, cid, seed) in done:
                continue
            case = by_id[cid]
            if arm == "B0":
                record("B0", case, seed, SMALL, chat(SMALL, case["messages_b0"], B0_SCHEMA, B0_OPTIONS, seed))
            else:
                record("R1", case, seed, SMALL, chat(SMALL, case["messages_r1"], R1_SCHEMA, R1_OPTIONS, seed))
        # Block 2: R2 checks over the same B0 drafts, in the same order.
        if "R2" in arms:
            from .verifiers import parse_status
            for arm, cid, seed in order:
                if arm != "B0" or ("R2", cid, seed) in done:
                    continue
                if budget[0] <= 0:
                    return
                case, draft = by_id[cid], done[("B0", cid, seed)]
                status, obj = parse_status(draft["content"], draft["done_reason"], draft["error"])
                if status != "ok":
                    record("R2", case, seed, SMALL, {"content": None, "done_reason": None, "error": None,
                                                     "wall_s": 0.0, "skipped_reason": "draft_" + status},
                           {"draft_wall_s": draft["wall_s"], "draft_status": status})
                    continue
                messages = [{"role": "system", "content": R2_SYSTEM},
                            {"role": "system", "content": "Current world facts:\n" + case["facts"]},
                            {"role": "user", "content": f"Player asked: {case['question']}\nDraft reply: {obj['dialogue']}"}]
                record("R2", case, seed, SMALL, chat(SMALL, messages, R2_SCHEMA, R2_OPTIONS, seed),
                       {"draft_wall_s": draft["wall_s"], "draft_status": status, "draft_dialogue": obj["dialogue"],
                        "draft_summary": obj.get("summary")})
    # Block 3: Merchant/Nurse smoke check (B0 only).
    if "SMOKE" in arms:
        for case in smoke:
            for seed in SEEDS:
                if ("SMOKE", case["id"], seed) in done:
                    continue
                if budget[0] <= 0:
                    return
                record("SMOKE", case, seed, SMALL, chat(SMALL, case["messages_b0"], B0_SCHEMA, B0_OPTIONS, seed))
    # Block 4: C7 scale reference on the 7B model.
    if "C7" in arms:
        warm_up(LARGE, guide[0])
        order = [(c["id"], s) for c in guide for s in SEEDS]
        random.Random(SHUFFLE_SEED).shuffle(order)
        for cid, seed in order:
            if ("C7", cid, seed) in done:
                continue
            if budget[0] <= 0:
                return
            case = by_id[cid]
            record("C7", case, seed, LARGE, chat(LARGE, case["messages_b0"], B0_SCHEMA, B0_OPTIONS, seed))


if __name__ == "__main__":
    main()
