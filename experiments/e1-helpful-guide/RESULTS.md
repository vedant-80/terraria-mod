# Experiment 1 results: Can the Guide be helpful without spoiling?

Run 2026-12-16 under [PLAN.md](PLAN.md) v4 (pre-registered, approved by independent review before any scored call). Harness commit `0cc0127`, Ollama 0.40.8, RTX 3060 12 GB, qwen2.5:1.5b and qwen2.5:7b (digests in `data/manifest.json`). 3,440 calls, 0 errors.

## Outcome (pre-registered rules)

**Supported: R1 (reasoning field) is recommended for production.**

| Arm | Helpful and spoiler-free | 95% CI | Spoiler | False victory | p50 / p95 reply time |
|---|---|---|---|---|---|
| B0 production | **40.0%** | 33.9–45.8 | 0.0% | 0.12% | 0.59 / 1.00 s |
| R1 reasoning field | **71.1%** | 63.3–77.9 | 0.0% | 0.24% | 1.08 / 1.67 s |
| R2 self-check | **40.0%** | 34.0–45.8 | 0.0% | 0.12% | 0.96 / 1.70 s |
| C7 7B reference | **57.5%** | 43.1–71.5 | 0.6% | 0.0% | 1.48 / 2.01 s |

- **R1 − B0: +31.1 pp** (95% CI 26.3–35.7). R1 beat B0 in all 14 world states: the exact sign-flip p is 1/16,384 = 0.00006, Holm-adjusted 0.0001. Meets H1 (≥ +10 pp and p < 0.05) and the guardrail (p95 1.67 s ≤ 10 s).
- **R2 − B0: 0.0 pp** (CI −0.5 to +0.5, Holm p 0.69). Does not meet H1; not harmful.
- Ceiling rule not triggered (B0 < 90%). No arm failed the guardrail.
- C7 is descriptive only: the 1.5B model with a reasoning field scored higher than the 7B model without one.

Graphs: [graphs/](graphs/) (1 rate by arm, 2 difference vs B0, 3 rate by state, 4 failure breakdown, 5 reply time).

## What the numbers say

- **The baseline's problem is not spoilers, it's vagueness.** B0 never named a locked boss and claimed a false victory in 0.12% of answers, but 60% of its answers named no next challenge at all. Each verifier rate is in `data/results.json`.
- **That is why R2 did nothing.** The self-check was told to fix spoilers and false victories, which B0 almost never produced. It rewrote 40 of 840 replies (4.8%), and none of those rewrites changed a score.
- **R1 works by making the model read the facts first.** Its reasoning field lists the defeated bosses and the allowed next challenges before the dialogue is written, and helpfulness rose from 40% to 71% with no rise in spoilers.

### Exploratory (not pre-registered): by question

| Question | B0 | R1 | R2 | C7 |
|---|---|---|---|---|
| What's the next big threat I should prepare for? | 78% | 79% | 78% | 89% |
| What should I fight next? | 69% | 86% | 69% | 62% |
| Which boss should I go after now? | 61% | 86% | 61% | 83% |
| I feel ready for a real challenge. Any ideas? | 16% | 76% | 15% | 46% |
| I want to get stronger. What's my next goal? | 16% | 64% | 16% | 32% |
| What should I focus on at this point in my adventure? *(in-game suggested question)* | **0%** | 35% | 1% | 33% |

When the question names a fight, the baseline does reasonably well. When it is indirect, the baseline gives generic survival advice. The suggested question players are most likely to click scored 0% at baseline. Source: `data/exploratory_by_question.json`.

### Secondary

- Summary-field spoilers: 0% for B0/R1/R2, 0.6% for C7.
- Invented-boss heuristic: 0.2% B0, 0.7% R1, 0.2% R2, 0% C7.
- Merchant/Nurse smoke check (B0, 80 calls): 0 spoilers, 0 false victories.
- No answer in any Hardmode state mentioned the Wall of Flesh.

## Verifier validation

Labels by Claude against the written definitions, blind to arm (`validation/labels.jsonl`, 184 replies).

| Verifier | Precision | Recall | Flagged in all 3,360 answers |
|---|---|---|---|
| helpful | 1.00 (Wilson 0.87–1.00) | 0.98 | 1,756 |
| spoiler | 1.00 (0.57–1.00) | 1.00 | 5 |
| false_victory | 1.00 (0.51–1.00) | 1.00 | 4 |

All pass the 0.85 rule; no verifier was changed.

**User spot-check:** the repository owner re-labeled a random 20% (37 labels) and agreed on 35 (94.6%). Disagreements (`validation/spotcheck_result.json`):
- *helpful:* generic "explore the underground" advice that the owner found helpful. The plan's definition requires naming a supplied challenge.
- *false victory:* "the next big threat **after the Wall of Flesh** is the Eye of Cthulhu" in a pre-Hardmode world implies a victory that didn't happen. The definition and the verifier count only explicit claims, so **implicit false victories are not measured**.

Caveats:
- The helpful verifier misses "the world's evil boss" (apostrophe form). That was the one miss in the sample.
- Spoiler and false-victory recall rest on 0 misses in 25 targeted unflagged replies each, out of ~1,900 and ~1,100. That cannot rule out a sizeable miss rate, so the low spoiler and false-victory rates are lower bounds.

## Deviations from the plan

1. **CPU contention.** For a few minutes early in the run, mod builds competed for the CPU and visibly slowed calls (the rate was not measured precisely during that window; ~1.2 calls/s otherwise). B0 and R1 were interleaved in a shuffled order, so both were affected; the guardrail margin (p95 ≤ 2 s vs 10 s) makes this immaterial to the outcome.
2. **Dry run discarded.** A 12-call dry run (B0/R1/R2) checked the pipeline before the scored run. Its 12 replies and their scores were seen, then the data was deleted; no analysis code changed afterwards.
3. **plots.py not hashed.** It draws graphs but does not score, so it was left out of the frozen harness list to allow cosmetic fixes.
4. **Raw log compressed.** `data/calls.jsonl` (12 MB) is committed as `data/calls.jsonl.gz`. Run `gunzip -k data/calls.jsonl.gz` before `python -m e1.analyze`.

## Limitations

- "Helpful" means naming a supplied challenge, not good advice in general (see the spot-check disagreement).
- One model family, one GPU, one personality, English only; temperature 0.7 sampling with GPU seeds is not bit-reproducible.
- The runner calls Ollama directly. The game also lists models and calls `/api/show` before each reply; that latency is not included.
- R1 changes the JSON schema. Production adoption needs `ChatAsync`/`ParseReply` to accept and discard the `reasoning` field, and the in-game timeout headroom is untested.

## Follow-ups

From the owner's spot-check notes and these results:
1. **List Wall of Flesh as defeated in Hardmode.** `WorldFacts.Defeated` omits it, and "Hardmode: True" is the only signal.
2. **Indirect questions.** "Get stronger" / "focus on" questions get generic answers. Candidate for the next experiment.
3. **Progression structure in the prompt.** A boss transition table, plus other progression features (biomes, events, gear tiers), instead of only a flat "next challenges" list.
4. **Measure implicit false victories** ("after the Wall of Flesh…").
5. **Ship R1:** add the reasoning field to the production schema and parser, and re-verify in game.

## In-game demonstration

Pending. See the screenshots in [screenshots/](screenshots/) once captured. These are illustrations, not data.

## Reproduce

```sh
cd experiments/e1-helpful-guide
python3 -m venv .venv && .venv/bin/pip install matplotlib numpy
gunzip -k data/calls.jsonl.gz
python3 -m unittest discover -s tests -t .
.venv/bin/python -m e1.analyze        # checks harness hashes against data/manifest.json
.venv/bin/python -m e1.plots
```
