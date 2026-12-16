"""Graphs for Experiment 1 (PLAN.md v4, "Graphs"), drawn from data/results.json.

python -m e1.plots [results.json] [output dir]
Static PNGs, light mode. Arm identity uses the validated categorical order (blue, orange, aqua, yellow);
every arm is also named in text, so identity never relies on color alone.
"""
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .run import DATA, HERE  # noqa: E402

ARMS = ["B0", "R1", "R2", "C7"]
NAMES = {"B0": "B0 production", "R1": "R1 reasoning field", "R2": "R2 self-check", "C7": "C7 7B reference"}
COLOR = {"B0": "#257de0", "R1": "#f47230", "R2": "#00b894", "C7": "#f2a600"}
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e5e5e5", "#ffffff"
STATES = [f"S{i}" for i in range(1, 15)]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
    "axes.edgecolor": GRID, "axes.linewidth": 1, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def pct(x):
    return f"{100 * x:.0f}%"


def reference_line(ax, value, label, side="right"):
    """Vertical dashed reference line, named inside the plot at its foot."""
    ax.axvline(value, color=TEXT2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
    ax.annotate(label, (value, 0), xycoords=("data", "axes fraction"), xytext=(5 if side == "right" else -5, 5),
                textcoords="offset points", va="bottom", ha="left" if side == "right" else "right",
                color=TEXT2, fontsize=9)


def title(fig, ax, main, sub):
    lines = sub.count("\n") + 1
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", color=TEXT, pad=12 + 14 * lines)
    ax.annotate(sub, (0, 1), xycoords="axes fraction", xytext=(0, 6), textcoords="offset points",
                color=TEXT2, fontsize=9.5, va="bottom", ha="left")


def present(results):
    return [a for a in ARMS if a in results["arms"]]


def good_rate(results, out):
    arms = present(results)
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ys = range(len(arms))[::-1]
    for y, arm in zip(ys, arms):
        a = results["arms"][arm]
        lo, hi = a["good_ci95"]
        ax.barh(y, a["good"], height=0.36, color=COLOR[arm], zorder=2)
        ax.plot([lo, hi], [y, y], color=TEXT, linewidth=1.5, zorder=3, solid_capstyle="butt")
        for x in (lo, hi):
            ax.plot([x, x], [y - 0.1, y + 0.1], color=TEXT, linewidth=1.5, zorder=3)
        ax.text(hi + 0.015, y, pct(a["good"]), va="center", color=TEXT, fontsize=10, fontweight="bold")
    ax.set_yticks(list(ys), [NAMES[a] for a in arms])
    ax.set_xlim(0, 1.08)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
    ax.tick_params(axis="y", length=0)
    title(fig, ax, "Helpful and spoiler-free replies, by arm",
          "Share of Guide answers that name an allowed next challenge with no spoiler, false victory or failure. "
          "\nWhiskers: 95% cluster-bootstrap interval (14 world states).")
    fig.savefig(os.path.join(out, "1-good-rate-by-arm.png"))
    plt.close(fig)


def differences(results, out):
    comps = [a for a in ("R1", "R2") if a in results["comparisons"]]
    if not comps:
        return
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    ys = range(len(comps))[::-1]
    lows = [results["comparisons"][a]["diff_ci95"][0] for a in comps]
    highs = [results["comparisons"][a]["diff_ci95"][1] for a in comps]
    span = max(0.15, max(abs(v) for v in lows + highs) + 0.05)
    reference_line(ax, 0, "no change", side="left")
    reference_line(ax, 0.10, "target +10 pp")
    for y, arm in zip(ys, comps):
        c = results["comparisons"][arm]
        lo, hi = c["diff_ci95"]
        ax.plot([lo, hi], [y, y], color=COLOR[arm], linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([c["diff"]], [y], s=80, color=COLOR[arm], edgecolor=SURFACE, linewidth=2, zorder=3)
        verdict = "meets H1" if c["meets_h1"] else "does not meet H1"
        ax.annotate(f"{100 * c['diff']:+.1f} pp  (Holm p = {c['p_holm']:.3f}, {verdict})", (hi, y),
                    xytext=(8, 0), textcoords="offset points", va="center", color=TEXT, fontsize=9.5)
    ax.set_yticks(list(ys), [NAMES[a] + " − B0" for a in comps])
    ax.set_ylim(-0.9, len(comps) - 0.4)
    ax.set_xlim(-span, span + 0.25)
    ticks = [t / 100 for t in range(-100, 101, 10) if -span <= t / 100 <= span + 0.25]
    ax.set_xticks(ticks, [f"{round(100 * t):+d}" if t else "0" for t in ticks])
    ax.set_xlabel("Difference in helpful-and-spoiler-free rate (percentage points)")
    ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
    ax.tick_params(axis="y", length=0)
    title(fig, ax, "Did reasoning beat the production baseline?",
          "Paired by world state. Dot: mean difference; line: 95% cluster-bootstrap interval. "
          "\nDecision: exact sign-flip test, Holm-adjusted, plus a +10 pp minimum effect.")
    fig.savefig(os.path.join(out, "2-difference-vs-baseline.png"))
    plt.close(fig)


def by_state(results, out):
    arms = present(results)
    fig, ax = plt.subplots(figsize=(9, 4.4))
    xs = list(range(len(STATES)))
    for arm in arms:
        values = [results["arms"][arm]["by_state"].get(s) for s in STATES]
        ax.plot(xs, values, color=COLOR[arm], linewidth=2, solid_joinstyle="round", solid_capstyle="round",
                marker="o", markersize=7, markeredgecolor=SURFACE, markeredgewidth=2, label=NAMES[arm], zorder=2)
    ax.axvspan(9.5, 13.5, color=GRID, alpha=0.5, zorder=0, linewidth=0)
    ax.text(11.5, 1.06, "irregular states", ha="center", color=TEXT2, fontsize=9)
    ax.set_xticks(xs, STATES)
    ax.set_ylim(0, 1.1)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color=GRID, linewidth=1, zorder=0)
    ax.set_xlabel("World state (S1 fresh world → S10 everything but Moon Lord; S11–S14 skipped or out-of-order bosses)")
    ax.legend(frameon=False, ncol=len(arms), loc="upper left", bbox_to_anchor=(0, -0.16))
    title(fig, ax, "Helpful and spoiler-free rate by world state",
          "Each point: 60 answers (day + night × 6 questions × 5 seeds).")
    fig.savefig(os.path.join(out, "3-good-rate-by-state.png"))
    plt.close(fig)


def failures(results, out):
    arms = present(results)
    rows = [("Unhelpful (no allowed challenge named)", lambda a: a["unhelpful_ok"]),
            ("Spoiler (names something locked)", lambda a: a["spoiler"]),
            ("False victory claimed", lambda a: a["false_victory"]),
            ("Truncated, unparseable, overlong or error", lambda a: sum(a["failures"].values()))]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    band, bar = 1.0, 0.18
    for r, (label, get) in enumerate(rows):
        base = (len(rows) - 1 - r) * band
        for k, arm in enumerate(arms):
            y = base + (len(arms) - 1 - k - (len(arms) - 1) / 2) * (bar + 0.02)
            value = get(results["arms"][arm])
            ax.barh(y, value, height=bar, color=COLOR[arm], zorder=2)
            ax.text(value + 0.008, y, pct(value), va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks([(len(rows) - 1 - r) * band for r in range(len(rows))], [label for label, _ in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOR[a]) for a in arms]
    ax.legend(handles, [NAMES[a] for a in arms], frameon=False, ncol=len(arms), loc="upper left",
              bbox_to_anchor=(0, -0.08))
    title(fig, ax, "Why answers failed, by arm",
          "Share of all answers with each problem. An answer can have more than one (e.g. a spoiler that also names the next challenge).")
    fig.savefig(os.path.join(out, "4-failure-breakdown.png"))
    plt.close(fig)


def latency(results, out):
    arms = present(results)
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ys = range(len(arms))[::-1]
    reference_line(ax, 10, "guardrail: p95 ≤ 10 s", side="left")
    top = max(12, max(results["arms"][a]["latency_p95_s"] for a in arms) * 1.15)
    for y, arm in zip(ys, arms):
        a = results["arms"][arm]
        ax.plot([a["latency_p50_s"], a["latency_p95_s"]], [y, y], color=COLOR[arm], linewidth=2, zorder=2)
        ax.scatter([a["latency_p50_s"]], [y], s=60, color=SURFACE, edgecolor=COLOR[arm], linewidth=2, zorder=3)
        ax.scatter([a["latency_p95_s"]], [y], s=80, color=COLOR[arm], edgecolor=SURFACE, linewidth=2, zorder=3)
        ax.annotate(f"p95 {a['latency_p95_s']:.1f} s", (a["latency_p95_s"], y), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=9.5, color=TEXT)
    ax.set_yticks(list(ys), [NAMES[a] for a in arms])
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.9, len(arms) - 0.5)
    ax.set_xlim(0, top)
    ax.set_xlabel("Seconds per answer (hollow dot: median; filled dot: 95th percentile)")
    ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
    title(fig, ax, "Reply time per answer", "Measured in the runner on an RTX 3060. R2 includes the draft and the check call.")
    fig.savefig(os.path.join(out, "5-latency.png"))
    plt.close(fig)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DATA, "results.json")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "graphs")
    with open(path, encoding="utf8") as f:
        results = json.load(f)
    os.makedirs(out, exist_ok=True)
    for draw in (good_rate, differences, by_state, failures, latency):
        draw(results, out)
    print("Graphs written to", out)


if __name__ == "__main__":
    main()
