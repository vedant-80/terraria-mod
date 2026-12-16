"""Verifier validation (PLAN.md v4, "Verifier validation").

python -m e1.validate sample   -> validation/sample.jsonl (arm hidden), validation/key.json (do not read while labeling)
python -m e1.validate report   -> validation/report.json from validation/labels.jsonl
python -m e1.validate spotcheck -> validation/spotcheck.jsonl: a random 20% of labels for the user to re-label
"""
import json
import math
import os
import random
import re
import sys

from . import lexicon
from .run import HERE, SHUFFLE_SEED
from .score import GUIDE_ARMS, answers

VAL = os.path.join(HERE, "validation")
VERIFIERS = ["helpful", "spoiler", "false_victory"]
F_SIZE = {"helpful": 25, "spoiler": 50, "false_victory": 50}
OTHER_SIZE = 25
SPOILER_SUBSTRINGS = ["mech", "destroy", "twin", "prime", "plant", "golem", "cult", "moon", "hallow", "eye"]
COMPLETION_ANY_TENSE = re.compile(r"\b(beat|beats|beaten|beating|defeat|defeats|defeated|defeating|slay|slays|slain|slew|"
                                  r"kill|kills|killed|killing|conquer|conquered|vanquish|vanquished|took down|taken down|"
                                  r"take down)\b|\balready\b|\byou've\b", re.IGNORECASE)


def targeted(verifier, text):
    """Unflagged replies a miss would likely involve (PLAN.md 'T' stratum triggers)."""
    if verifier == "helpful":
        if re.search(r"\bboss", text, re.IGNORECASE):
            return True
        # Any capitalized word that does not start a sentence.
        for sentence in re.findall(r"[^.!?]+", text):
            words = sentence.split()
            if any(re.match(r"[A-Z][a-z]", w) for w in words[1:]):
                return True
        return False
    if verifier == "spoiler":
        lowered = text.lower()
        neutral_or_generic = any(k.startswith("NEUTRAL:") or k == "GENERIC_MECH" for k, _, _ in lexicon.find(text))
        return neutral_or_generic or any(s in lowered for s in SPOILER_SUBSTRINGS)
    return bool(COMPLETION_ANY_TENSE.search(text.replace("\u2019", "'")))


def strata(items, verifier):
    groups = {"F": [], "T": [], "R": []}
    for a in items:
        groups["F" if a[verifier] else "T" if targeted(verifier, a["dialogue"]) else "R"].append(a)
    return groups


def sample():
    items = [a for a in answers() if a["arm"] in GUIDE_ARMS and a["status"] == "ok"]
    rng = random.Random(SHUFFLE_SEED)
    rows, key, sizes = [], {}, {}
    for verifier in VERIFIERS:
        groups = strata(items, verifier)
        sizes[verifier] = {s: len(g) for s, g in groups.items()}
        for s, group in groups.items():
            n = F_SIZE[verifier] if s == "F" else OTHER_SIZE
            for a in rng.sample(group, min(n, len(group))):
                vid = f"v{len(rows):04d}"
                key[vid] = {"arm": a["arm"], "case_id": a["case_id"], "seed": a["seed"], "stratum": s}
                rows.append({"vid": vid, "verifier": verifier, "facts": a["facts"], "question": a["question"],
                             "dialogue": a["dialogue"], "label": None})
    rng.shuffle(rows)
    os.makedirs(VAL, exist_ok=True)
    with open(os.path.join(VAL, "sample.jsonl"), "w", encoding="utf8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(VAL, "key.json"), "w", encoding="utf8") as f:
        json.dump({"sizes": sizes, "key": key}, f, indent=1)
    print(f"{len(rows)} replies to label; stratum sizes: {sizes}")


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, centre - half), min(1.0, centre + half)]


def report():
    with open(os.path.join(VAL, "key.json"), encoding="utf8") as f:
        meta = json.load(f)
    with open(os.path.join(VAL, "labels.jsonl"), encoding="utf8") as f:
        labels = [json.loads(line) for line in f]
    out = {}
    for verifier in VERIFIERS:
        by = {"F": [], "T": [], "R": []}
        for row in labels:
            if row["verifier"] == verifier:
                by[meta["key"][row["vid"]]["stratum"]].append(bool(row["label"]))
        sizes = meta["sizes"][verifier]
        p = {s: (sum(v) / len(v) if v else 0.0) for s, v in by.items()}
        positives = sum(sizes[s] * p[s] for s in by)
        recall = sizes["F"] * p["F"] / positives if positives else None
        # Recall interval: Wilson on the flagged share, holding the unflagged miss estimate fixed (approximate).
        out[verifier] = {
            "precision": p["F"], "precision_wilson95": wilson(sum(by["F"]), len(by["F"])),
            "recall": recall, "labeled": {s: len(v) for s, v in by.items()}, "stratum_sizes": sizes,
            "stratum_positive_share": p,
            "passes_0_85": (p["F"] >= 0.85) and (recall is None or recall >= 0.85),
        }
    with open(os.path.join(VAL, "report.json"), "w", encoding="utf8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


def spotcheck():
    with open(os.path.join(VAL, "labels.jsonl"), encoding="utf8") as f:
        labels = [json.loads(line) for line in f]
    with open(os.path.join(VAL, "sample.jsonl"), encoding="utf8") as f:
        sample_rows = {json.loads(line)["vid"]: json.loads(line) for line in f}
    picked = random.Random(SHUFFLE_SEED).sample(labels, max(1, round(0.2 * len(labels))))
    with open(os.path.join(VAL, "spotcheck.jsonl"), "w", encoding="utf8") as f:
        for row in picked:
            s = sample_rows[row["vid"]]
            f.write(json.dumps({**{k: s[k] for k in ("vid", "verifier", "facts", "question", "dialogue")},
                                "user_label": None}, ensure_ascii=False) + "\n")
    print(f"{len(picked)} labels written for spot-check")


if __name__ == "__main__":
    {"sample": sample, "report": report, "spotcheck": spotcheck}[sys.argv[1]]()
