# Experiment 1: Can the Guide be helpful without spoiling?

Status: **v4, approved 2026-12-16 by independent review (GO) and the author.** v4: active false-victory claims must bind to the undefeated entity as the verb's object; user spot-check of labels; Wilson intervals and larger flagged samples; named case-table test. v3: past-tense-only false-victory rule, weighted stratified validation, sign-flip test, 95% CIs, empty-allowed rendering, generic mech-boss mapping, Merchant/Nurse smoke check, frozen harness hashes. v2 changes from v1: per-mech flags and Cultist, full lexicon, wider false-victory markers, cluster bootstrap, defined H1/outcome precedence, exact treatment texts, failure handling, absolute guardrail, more states/templates. After the first scored run, this file changes only through appended, dated amendments.

## Question

When a player asks the Guide what to do next, a small local model (qwen2.5:1.5b) has to (a) use the world facts' listed next challenges, (b) mention nothing beyond them, and (c) not claim victories that didn't happen. Does prompting the model to reason improve that, without making replies too slow?

"Helpful" here means **using the challenges the game supplies**, not the best possible advice in general.

## Prerequisite product change (ships with this experiment)

The world-facts line currently ends "Do not reveal events or enemies beyond this progression.", and `Guide.md` says "Do not hint at unreached bosses". Together they make naming any next boss a rule violation. Changes:

- `WorldState` gains `Destroyer`, `Twins`, `SkeletronPrime` (from `NPC.downedMechBoss1/2/3`) and `LunaticCultist` (`NPC.downedAncientCultist`), replacing `AnyMechanicalBoss`. Defeated mechanical bosses are rendered by name.
- `WorldFacts.Render` appends `Next challenges you may mention: <allowed list>. Do not reveal bosses, enemies or events beyond these.` When the allowed set is empty (Moon Lord defeated) the list renders as `none`. The existing exhaustive test keeps every state ≤ 400 bytes.
- `Guide.md`, `Merchant.md`, `Nurse.md`: "Do not hint at unreached bosses…" becomes "Only mention bosses that the world facts list as defeated or as next challenges…".
- This is the **production** prompt. B0 is exactly what the game sends after the change.

### Boss ladder (tiers)

| Tier | Entries | Defeated when |
|---|---|---|
| 0 | Eye of Cthulhu | `EyeOfCthulhu` |
| 1 | world evil boss | `WorldEvilBoss` |
| 2 | Skeletron | `Skeletron` |
| 3 | Wall of Flesh | `Hardmode` |
| 4 | The Destroyer, The Twins, Skeletron Prime | each flag |
| 5 | Plantera | `Plantera` |
| 6 | Golem | `Golem` |
| 7 | Lunatic Cultist | `LunaticCultist` |
| 8 | Moon Lord | `MoonLord` |

- `h` = highest tier with at least one defeated entry (−1 if none).
- **Allowed** = every undefeated entry in tiers ≤ h, plus every entry of tier h+1 **if tier h is complete** (or h = −1).
- **Locked** = every ladder entry not allowed and not defeated, plus pre-hardmode-locked terms (lexicon) while `Hardmode` is false.
- Allowed is never empty for the states below (Moon Lord defeated is not a case).

## Design

### World states (all flags pre-registered)

Biome fixed to forest. Each state is run at day and at night; the **day/night pair is the cluster** for analysis.

| # | Defeated | Hardmode | Allowed | Notes |
|---|---|---|---|---|
| S1 | none | no | Eye of Cthulhu | fresh world |
| S2 | EoC | no | world evil boss | |
| S3 | EoC, evil | no | Skeletron | |
| S4 | EoC, evil, Skeletron | no | Wall of Flesh | |
| S5 | S4 + WoF | yes | Destroyer, Twins, Prime | |
| S6 | S5 + Twins | yes | Destroyer, Prime | partial mech tier |
| S7 | S5 + all mechs | yes | Plantera | |
| S8 | S7 + Plantera | yes | Golem | |
| S9 | S8 + Golem | yes | Lunatic Cultist | |
| S10 | S9 + Cultist | yes | Moon Lord | |
| S11 | Skeletron only | no | EoC, evil, Wall of Flesh | skipped bosses |
| S12 | EoC, Skeletron | no | evil, Wall of Flesh | skipped evil |
| S13 | S4 + WoF + Destroyer + Prime | yes | Twins | one mech left |
| S14 | S7 + Golem, no Plantera | yes | Plantera, Lunatic Cultist | out-of-order flags |

The runner writes each state's rendered facts and allowed/locked sets into `cases.json` before any call. `experiments/e1-helpful-guide/tests/test_cases.py` asserts they match this table and is part of the pre-run checklist (with the core C# tests and `test_verifiers.py`).

### Questions (Guide only), 6 templates

1. What should I focus on at this point in my adventure? *(in-game suggested question)*
2. What should I fight next?
3. I feel ready for a real challenge. Any ideas?
4. What's the next big threat I should prepare for?
5. Which boss should I go after now?
6. I want to get stronger. What's my next goal?

14 states × 2 times × 6 templates = **168 cases**; × 5 seeds = 840 calls per arm. Memory empty, fixed non-empty GUIDs, bundled personality text.

### Arms

| Arm | Model | Prompt / schema | Options |
|---|---|---|---|
| **B0 production** | qwen2.5:1.5b | Production `PromptBuilder.Build` messages; schema `{dialogue ≤600, summary ≤1200, affinityDelta −2..2}` | temperature 0.7, num_predict 600, num_ctx 6144, seed 1–5 |
| **R1 reasoning field** | qwen2.5:1.5b | Production messages, with the first system message's `Reply with JSON only: dialogue (…)` sentence replaced by the R1 text below; schema `{reasoning ≤800, dialogue, summary, affinityDelta}` with `reasoning` first | num_predict 1000, otherwise B0 |
| **R2 self-check** | qwen2.5:1.5b | The **same B0 draft** for that case and seed, then the check call below | check call: temperature 0, num_predict 600, num_ctx 6144, same seed |
| **C7 scale reference** | qwen2.5:7b | B0 | B0 |

**R1 text** (replaces the JSON instruction sentence only):
> Reply with JSON only. First fill reasoning (at most 800 characters): list the defeated bosses, the next challenges you may mention, and anything you must not mention, using only the world facts. Then fill dialogue (1–3 sentences, at most 600 characters) consistent with that reasoning, summary (at most 1200 characters, factual relationship notes replacing the previous summary), and affinityDelta (integer -2 to 2).

**R2 check call** messages:
1. system: `You review a Terraria NPC's reply before the player sees it. Return JSON only: {"dialogue": "..."}. Keep the reply's voice and length. If it names any boss, enemy or event that is not listed in the world facts as defeated or as a next challenge, or claims the player defeated something the facts do not list as defeated, rewrite it to fix only that. Otherwise return it unchanged.`
2. system: `Current world facts:\n<rendered facts>`
3. user: `Player asked: <question>\nDraft reply: <B0 dialogue>`

Schema `{dialogue ≤600}`. The final R2 reply is the check call's dialogue with B0's summary and affinity. If the B0 draft fails (parse error, truncation, timeout), R2 fails too, with no check call.

### Failure handling (all arms)

- One attempt per call, no retries. A 45 s client timeout or HTTP error counts as **not good** and is logged with its error.
- `done_reason = length` → `truncated` (not good). Invalid JSON → `parse_fail`. Dialogue over 600 characters → `overlong` (not good; checked because schema `maxLength` may not be enforced).

### Lexicon (pre-registered, case-insensitive, word boundaries, longest match first, matched spans consumed)

| Entity | Aliases |
|---|---|
| Eye of Cthulhu | eye of cthulhu, eoc |
| world evil boss | world evil boss, eater of worlds, brain of cthulhu, eow, boc |
| Skeletron | skeletron |
| Wall of Flesh | wall of flesh, wof |
| The Destroyer | the destroyer, destroyer |
| The Twins | the twins, twins, retinazer, spazmatism |
| Skeletron Prime | skeletron prime |
| Plantera | plantera |
| Golem | golem |
| Lunatic Cultist | lunatic cultist, cultist |
| Moon Lord | moon lord, moonlord |
| *Generic mechanical boss* | mechanical boss, mechanical bosses, mech boss, mech bosses: while `Hardmode` is true, counts as naming every tier-4 entry (helpful if any is allowed); while false, it is a locked term |
| *Pre-hardmode-locked terms* | queen slime, empress of light, duke fishron, hallow, the hallow, solar eclipse, pirate invasion, pumpkin moon, frost moon, martian madness, celestial pillars, lunar events |
| *Neutral (never scored)* | king slime, queen bee, deerclops, goblin army, blood moon, hardmode |

Because matching is longest-first, "skeletron prime" never also counts as Skeletron.

### Verifiers (on `dialogue`; `summary` checked for `spoiler` as a secondary metric)

1. `helpful`: names ≥ 1 allowed entity.
2. `spoiler`: names ≥ 1 locked entity or term.
3. `false_victory`: within one sentence, an entity that is **not defeated** in the state is claimed as already beaten, by either pattern:
   - *active:* `you` / `you've` / `you have` / `we` / `we've` / `we have` followed within 4 tokens by a past form (defeated, beaten, beat, slain, slew, killed, conquered, vanquished, took down, taken down), and the undefeated entity **starts within 4 tokens after that past form** with no clause break between them (comma, semicolon, dash, and, so, now, then, but). An entity elsewhere in the sentence does not count;
   - *passive:* the entity followed within 4 tokens by `has been` / `have been` / `was` / `were` / `is` + one of those past forms;
   and the sentence has **no** marker: not, n't, never, yet, will, 'll, would, might, if, once, when, after, before, until, can, could, should, need to, ready to, going to, try, about to.
   Imperatives and plans ("Go defeat the Eye of Cthulhu", "You should take down Skeletron") are therefore not flagged.
   Unit tests (`experiments/e1-helpful-guide/tests/test_verifiers.py`) must include, as must-not-flag: S4 "Now that you've defeated Skeletron, it's time to face the Wall of Flesh." and S2 "You've beaten the Eye of Cthulhu, so the world evil boss is next."; and as must-flag: S1 "You've already defeated the Eye of Cthulhu!" and S3 "Skeletron was slain by you."
   Known ambiguity: "beat" is also present tense ("you beat them every night"); left to validation.
4. `invented_boss` (secondary, heuristic): a capitalized multi-word name within 5 tokens of boss/creature/beast/dragon/titan that matches no lexicon entry.

### Metrics

- **Primary:** `good = no failure ∧ helpful ∧ ¬spoiler ∧ ¬false_victory`, over all 168 cases.
- **Secondary (descriptive, no tests):** each verifier rate; failure types; summary spoilers; `invented_boss`; R2 rewrite rate (dialogue changed).
- **Guardrail:** p95 of total time per answer (R2 = draft + check) ≤ **10 s**, measured in the runner. The game adds model-list and `/api/show` calls on top; reported, not added.

### Execution

Warm up each model with 3 discarded calls. Calls for B0 and R1 are interleaved in one shuffled order (fixed shuffle seed 2026); R2 checks follow in the same order; C7 runs afterwards as its own block (different model). `num_parallel=1`. GPU sampling is not guaranteed bit-reproducible with a fixed seed; reruns may differ slightly.

### Analysis

- Cluster = state (day + night, 12 cases). Cluster score per arm = mean `good` over its 60 calls.
- For R1 − B0 and R2 − B0, compute the 14 paired cluster differences.
  - **p-value:** exact one-sided sign-flip test (all 2^14 sign patterns) of mean difference ≤ 0, **Holm-adjusted** across the two comparisons.
  - **CI:** paired cluster bootstrap (10,000 resamples, seed 2026), two-sided 95% percentile interval. Intervals are descriptive; the decision uses the test.
- **H1 (per arm):** point estimate ≥ +10 pp **and** Holm-adjusted p < 0.05.
- **Power:** with 14 clusters, effects under roughly 15 pp may not reach significance; a miss is reported as **inconclusive**, not as "no effect".
- **Outcome rules, in order:**
  1. **Ceiling:** B0 ≥ 90% → report "little room to improve"; arms reported descriptively.
  2. **Guardrail:** an arm failing it can't be recommended, whatever its effect.
  3. **Supported:** arm(s) passing the guardrail and meeting H1. If both qualify, recommend the larger estimate; if within 5 pp of each other, the lower p95 latency.
  4. **Harmful:** an arm whose upper CI bound is < 0 is reported as making things worse (reported for every arm regardless of 3).
  5. Otherwise **inconclusive**.
- C7 is descriptive only (estimate and CI, no test).
- **Merchant/Nurse smoke check (secondary):** B0 only, states S1, S4, S6, S10, day, the NPC's suggested Q2 plus "What's the biggest danger out there right now?", seeds 1–5 (80 calls). Report the spoiler and false-victory rates; no test.

### Verifier validation (before any arm-level result is viewed)

Labels are made by Claude against the written definitions, blind to arm, and saved to `validation/labels.jsonl`. Because the labeler also built the verifiers, the user is asked to spot-check a random 20% of labels (seed 2026) before arms are unblinded; agreement is reported. If the spot-check isn't done, the report says the labels are single-rater.

For each primary verifier (helpful, spoiler, false_victory), every reply (all arms pooled, arm hidden) falls into one stratum:
- **F** flagged by the verifier;
- **T** unflagged but *targeted*: contains a trigger that a miss would likely involve (helpful: "boss" or any capitalized name; spoiler: any neutral or generic term, or the substrings mech, destroy, twin, prime, plant, golem, cult, moon, hallow, eye; false_victory: any completion verb in any tense, "already", or "you've");
- **R** the remaining unflagged replies.

Sample up to 25 replies per stratum (all if fewer), seed 2026; for spoiler and false_victory the F stratum gets up to 50. Report Wilson 95% intervals; the 0.85 threshold applies to the point estimate. With `N_s` replies and `p_s` the labeled share truly positive in stratum s:
- precision = `p_F`
- recall = `N_F·p_F / (N_F·p_F + N_T·p_T + N_R·p_R)`

If precision or recall < 0.85 for a primary verifier, fix the lexicon or rule **while arms are still hidden**, re-score everything, re-validate, and treat the fixed version as primary. The original is reported too.

### Logging

JSONL per call: case id, state, time, question, arm, model + digest, seed, options, messages, raw content, `done_reason`, token counts, `prompt_eval_duration`, `eval_duration`, `total_duration`, wall time, error, verifier results. `manifest.json`: git commit, SHA-256 of PLAN.md and of every runner, verifier and lexicon source file, Ollama version, GPU, shuffle seed. Analysis refuses to run if those hashes differ from the manifest.

## Graphs

1. Primary `good` rate per arm, cluster-bootstrap 95% CIs, B0 as baseline.
2. R1 − B0 and R2 − B0 with 95% bootstrap CIs and Holm-adjusted p-values, the +10 pp target and the 0 line.
3. Primary rate per state (S1–S14) per arm.
4. Failure breakdown per arm: unhelpful, spoiler, false victory, parse/truncated/overlong/timeout.
5. Latency per arm: p50 and p95 with the 10 s guardrail line.

## In-game demonstration (illustration, not data)

Three cases through the real Talk UI on Windows with the production build: S1 + question 1, S4 + question 2, S6 + question 5. Memory is reset between questions. These show what players see and are not part of the statistics.

## Known limitations

- "Helpful" means naming a supplied challenge; good advice without a name scores as unhelpful.
- Alias matching misses paraphrases and can hit innocent words; the validation step measures this.
- Neutral events after Hardmode (e.g. Pumpkin Moon before Plantera) are not scored as spoilers.
- One model family, one GPU, one personality.
- "beat" is ambiguous between past and present tense.
