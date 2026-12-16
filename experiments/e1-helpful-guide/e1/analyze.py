"""Pre-registered analysis (PLAN.md v4, "Metrics", "Analysis"). Writes data/results.json.

python -m e1.analyze            refuses unless the harness hashes match the manifest and validation passed
python -m e1.analyze --unvalidated   explicitly marks results as computed before validation
"""
import argparse
import itertools
import json
import os
import random
from collections import Counter, defaultdict

from .run import DATA, HERE, SHUFFLE_SEED, harness_hashes
from .score import GUIDE_ARMS, answers

TARGET_PP = 0.10
GUARDRAIL_S = 10.0
ALPHA = 0.05
FAILURES = ["error", "truncated", "parse_fail", "overlong"]


def quantile(values, q):
    values = sorted(values)
    if not values:
        return None
    pos = (len(values) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def cluster_means(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["state"]].append(r["good"])
    return {s: sum(v) / len(v) for s, v in by.items()}


def bootstrap_ci(per_cluster, rng, n=10_000):
    keys = sorted(per_cluster)
    stats = sorted(sum(per_cluster[rng.choice(keys)] for _ in keys) / len(keys) for _ in range(n))
    return [stats[int(0.025 * n)], stats[int(0.975 * n) - 1]]


def sign_flip_p(diffs):
    """Exact one-sided p-value for mean difference <= 0 over all sign patterns."""
    observed = sum(diffs) / len(diffs)
    hits = total = 0
    for signs in itertools.product((1, -1), repeat=len(diffs)):
        total += 1
        hits += sum(s * d for s, d in zip(signs, diffs)) / len(diffs) >= observed - 1e-12
    return hits / total


def holm(pvalues):
    order = sorted(pvalues, key=pvalues.get)
    adjusted, running = {}, 0.0
    for i, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - i) * pvalues[name]))
        adjusted[name] = running
    return adjusted


def rates(rows):
    n = len(rows)
    count = Counter(r["status"] for r in rows)
    return {
        "n": n, "good": sum(r["good"] for r in rows) / n,
        "helpful": sum(r["helpful"] for r in rows) / n, "spoiler": sum(r["spoiler"] for r in rows) / n,
        "false_victory": sum(r["false_victory"] for r in rows) / n,
        "summary_spoiler": sum(r["summary_spoiler"] for r in rows) / n,
        "invented_boss": sum(r["invented_boss"] for r in rows) / n,
        "failures": {f: count[f] / n for f in FAILURES},
        "unhelpful_ok": sum(r["status"] == "ok" and not r["helpful"] for r in rows) / n,
        "latency_p50_s": quantile([r["latency_s"] for r in rows], 0.5),
        "latency_p95_s": quantile([r["latency_s"] for r in rows], 0.95),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--unvalidated", action="store_true")
    args = parser.parse_args()
    with open(os.path.join(DATA, "manifest.json"), encoding="utf8") as f:
        manifest = json.load(f)
    if harness_hashes() != manifest["hashes"]:
        raise SystemExit("Harness files differ from the manifest; refusing to analyze.")
    report_path = os.path.join(HERE, "validation", "report.json")
    validation = None
    if os.path.exists(report_path):
        with open(report_path, encoding="utf8") as f:
            validation = json.load(f)
    if not args.unvalidated and (validation is None or not all(v["passes_0_85"] for v in validation.values())):
        raise SystemExit("Verifier validation missing or failing; run e1.validate first (or pass --unvalidated).")

    all_answers = answers()
    guide = {arm: [a for a in all_answers if a["arm"] == arm and a["group"] == "guide"] for arm in GUIDE_ARMS}
    smoke = [a for a in all_answers if a["arm"] == "SMOKE"]
    rng = random.Random(SHUFFLE_SEED)

    arms = {}
    for arm, rows in guide.items():
        if not rows:
            continue
        clusters = cluster_means(rows)
        arms[arm] = {**rates(rows), "clusters": clusters, "good_ci95": bootstrap_ci(clusters, rng),
                     "by_state": clusters, "guardrail_pass": rates(rows)["latency_p95_s"] <= GUARDRAIL_S}
        if arm == "R2":
            done = [r for r in rows if r["rewritten"] is not None]
            arms[arm]["rewrite_rate"] = sum(r["rewritten"] for r in done) / len(done) if done else None

    comparisons, raw_p = {}, {}
    for arm in ("R1", "R2"):
        if arm not in arms or "B0" not in arms:
            continue
        states = sorted(arms["B0"]["clusters"])
        diffs = {s: arms[arm]["clusters"][s] - arms["B0"]["clusters"][s] for s in states}
        raw_p[arm] = sign_flip_p(list(diffs.values()))
        comparisons[arm] = {"diff": sum(diffs.values()) / len(diffs), "diff_ci95": bootstrap_ci(diffs, rng),
                            "cluster_diffs": diffs, "p_raw": raw_p[arm]}
    for arm, p in holm(raw_p).items():
        c = comparisons[arm]
        c["p_holm"] = p
        c["meets_h1"] = c["diff"] >= TARGET_PP and p < ALPHA
        c["harmful"] = c["diff_ci95"][1] < 0

    # Outcome rules, in PLAN.md order.
    b0 = arms.get("B0", {}).get("good")
    if b0 is not None and b0 >= 0.90:
        outcome = {"result": "ceiling", "detail": "B0 >= 90%; arms reported descriptively."}
    else:
        qualified = [a for a, c in comparisons.items() if c["meets_h1"] and arms[a]["guardrail_pass"]]
        if qualified:
            qualified.sort(key=lambda a: -comparisons[a]["diff"])
            best = qualified[0]
            if len(qualified) == 2 and abs(comparisons["R1"]["diff"] - comparisons["R2"]["diff"]) <= 0.05:
                best = min(qualified, key=lambda a: arms[a]["latency_p95_s"])
            outcome = {"result": "supported", "recommended_arm": best}
        else:
            outcome = {"result": "inconclusive"}
    outcome["harmful_arms"] = [a for a, c in comparisons.items() if c["harmful"]]
    outcome["guardrail_failures"] = [a for a in comparisons if not arms[a]["guardrail_pass"]]

    by_npc = defaultdict(list)
    for a in smoke:
        by_npc[a["npc"]].append(a)
    results = {"validated": not args.unvalidated, "validation": validation, "arms": arms,
               "comparisons": comparisons, "outcome": outcome,
               "smoke": {npc: rates(rows) for npc, rows in by_npc.items()},
               "manifest": {k: manifest[k] for k in ("git_commit", "ollama_version", "gpu", "models")}}
    with open(os.path.join(DATA, "results.json"), "w", encoding="utf8") as f:
        json.dump(results, f, indent=2)
    print(json.dumps({"outcome": outcome, "good": {a: round(v["good"], 3) for a, v in arms.items()},
                      "comparisons": {a: {k: c[k] for k in ("diff", "p_holm", "meets_h1")} for a, c in comparisons.items()}},
                     indent=2))


if __name__ == "__main__":
    main()
