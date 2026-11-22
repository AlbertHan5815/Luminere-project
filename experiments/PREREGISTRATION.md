# Preregistration: programming-only retake of dialogue-state gating

This document freezes the hypotheses, the decision rules, and the gate configurations before any replay of the test corpus. The test dialogues are `experiments/dialogues/p01.json` through `p20.json`. They have not been run through the gate. No test-set summary, table, or figure exists yet. The single test run happens only after the git tag `gate-v2-prereg`.

The tag is applied to the commit that adds this file and the configs hashed below. That commit is the preregistered implementation. Its object name is `git rev-parse gate-v2-prereg`.

## Development set

`experiments/dev/d01.json` through `d05.json` are copies of the five archived coding dialogues from `experiments/archive/mixed_v3/dialogues/`. They are development data. They are not test data. The earlier mixed pilot had already replayed them. Every v2 design choice that depends on dialogue text uses only these five files.

## v1 lock

Before this freeze, `experiments/harness/regress_v1.py` replayed the archived mixed pilot (`experiments/archive/mixed_v3/dialogues/d01.json`–`d20.json`) and compared every candidate with `experiments/archive/mixed_v3/runs/C3/<id>/gate_rounds.json`.

- Decisions compared: 1,049.
- Fields: `decision`, `reason`, and `score`.
- Score tolerance: absolute difference at most `1e-6`. Archived scores are stored to 4 decimal places; `1e-6` is tighter than that rounding.
- Result: 1,049 / 1,049 matched with no `gate_config.json`, and 1,049 / 1,049 matched with a config whose `version` is `v1`.

A missing config and `version` `v1` both take the original code path. On that path the formulas stay the ones that produced the archive: combined score `min(1, 0.65 * best + 0.35 * allow_boost)` with rank weights P1 = 1.0, P2 = 0.6, P3 = 0.35, else 0.2 inside the score; length skip above 1,500 tokens; budget 4,000 split 0.50 / 0.30 / 0.20; shift on `(cue AND (far OR closer)) OR (far AND closer)`; shift abandons the old theme, pins the new theme, and abandons other nodes created on that turn; stale block when similarity to an abandoned theme is at least 0.18 and at least the similarity to the live theme. Numeric fields in `gate_v1.json` document those constants. The code reads `version` and does not read the other fields when the version is `v1`.

## v2 as tuned on the development set

The search was a Cartesian product fixed before any v2 objective was computed:

- tau: 0.15, 0.25, 0.35, 0.45
- length limit: 2000, 4000, 8000, 16000
- budget: 4000, 8000, 16000, 32000
- stale margin: 0.05, 0.10, 0.20

That is 192 grid points. Each point is one row of `experiments/dev/tuning_log.csv`.

Objective, fixed before the grid was scored: maximize pooled needed-evidence recall on d01–d05, subject to tokens kept ≤ 0.50 × C0 on those same dialogues. Tokens kept are the sum, over kept candidates, of `min(tokens, 8000)`. C0 keeps every candidate under the same cap. Tie-break: lower token ratio, then higher shift precision (true positives over true positives plus false positives on declared shift rounds; 0 if the gate reports no shift), then the earliest grid index.

All 192 points met the token constraint. The maximum needed recall was 64 / 178 = 0.359551, with 170,750 / 747,140 = 0.228538 of C0 tokens. Three points tied on needed recall, tokens, and shift precision (2 / 3 = 0.666667). The earliest index is 30.

Chosen full-v2 hyperparameters:

| Parameter | Value |
| --- | --- |
| tau | 0.15 |
| length limit | 8000 |
| budget | 16000 |
| stale margin | 0.05 |
| needed recall (dev) | 64/178 = 0.359551 |
| token ratio vs C0 (dev) | 170750/747140 = 0.228538 |
| shift precision (dev) | 2/3 |

Ablation configs use these four numbers. Only the flags differ.

v2 rules that the flags do not change: rank sets budget share only and does not multiply the keep score; the keep score is the best length-robust overlap `|A∩B|/min(|A|,|B|)` against the accumulated theme profile (content tokens of attached user turns, plus the theme label), then `min(1, 0.65 * best + 0.35 * allow_boost)`; path and identifier tokens split on slash, dot, underscore, hyphen, and camelCase; a shift requires a cue and a distance signal together; the old P1 is demoted and stays live; the new theme is not pinned; same-turn nodes are not abandoned; a later turn that attaches to a demoted theme clears the demotion; a stale block requires the demoted-theme similarity to exceed every active theme by at least `stale_margin`.

## Hypotheses

Dialogue-level outcomes on p01–p20. The paired difference is the gated condition minus the reference condition. C0 needed recall is 1 by construction, because C0 keeps every predefined candidate.

- **H1 (tokens kept).** Full v2 (C3b) keeps a different number of tokens than no gate (C0). Difference: C3b − C0 on dialogue-level tokens kept. Tokens kept are the sum over kept candidates of `min(tokens, 8000)`.
- **H2 (needed-evidence recall, non-inferiority).** Full v2 needed-evidence recall is non-inferior to C0 with margin 0.20. Because C0 recall is 1, the margin is a recall of 0.80. The dialogue-level recall is kept needed candidates divided by needed candidates, and is 1 when a dialogue has no needed candidate. **Decision rule: the bootstrap 95% confidence interval lower bound of the median paired difference (C3b − C0) is at least −0.20, equivalently a lower bound of at least 0.80 on the median C3b recall. A p-value does not decide H2.**
- **H3 (stale tokens in context).** Full v2 retains a different amount of stale material in context than C0. Difference: C3b − C0 on each dialogue's mean, over rounds, of stale-labelled tokens present in the simulated context at the model call (designed accounting: retained fragments inside the context window).
- **H4 (priority series versus a single main theme).** Needed-evidence recall differs between full v2 (C3b; P1–P3, and rank affects only the budget share) and v2 restricted to a single main-theme label (C3b-S). Difference: C3b − C3b-S on dialogue-level needed recall.

## Statistics

- Unit of analysis: the dialogue. n = 20 (p01–p20).
- Primary tests for H1, H3, and H4: exact two-sided Wilcoxon signed-rank on the paired differences. Pairs with a difference of zero are dropped. Ties in absolute difference use average ranks. The two-sided p-value enumerates all 2^n sign assignments. The rank-biserial correlation is `(W+ − W−) / (n_used * (n_used + 1) / 2)` on the pairs that remain after zeros are dropped.
- Confidence interval: bootstrap 95% interval for the median paired difference. 10,000 draws, seed 0, resampling whole dialogues with replacement (`random.Random(0)` and `randrange`). The interval is the percentile interval used by `experiments/harness/stats.py` (`bootstrap_median_diff_ci`, alpha 0.05).
- Multiplicity: Holm over the primary family `{H1 tokens kept, H3 stale tokens in context, H4 needed recall}`, alpha 0.05. Sort the three two-sided Wilcoxon p-values. With m = 3, hypothesis i in that order is rejected only when every hypothesis j ≤ i satisfies `p_(j) ≤ 0.05 / (3 − j + 1)`. H2 is outside this family. Holm does not apply to H2, and H2 is not decided by its Wilcoxon p-value.
- The same Wilcoxon statistic, rank-biserial, and bootstrap interval are reported for H2 as description. Only the confidence-interval rule above decides H2.
- One analysis of the single test run. The development grid is not re-opened on p01–p20.

## Conditions

These conditions are run once, and only after the tag `gate-v2-prereg`. Each gated condition copies its config file into the run directory as `gate_config.json`.

| Condition | What is run | Config |
| --- | --- | --- |
| C0 | No gate. Every candidate is kept. | none |
| C1 | v2 theme-only. Keyword block and allow are off. | `gate_v2_theme_only.json` |
| C2 | v2 keyword-only. The theme tracker is off. Keyword blocks, length, budget, and redundancy remain; other candidates are kept. | `gate_v2_keyword_only.json` |
| C3a | Full system, v1 rules. | `gate_v1.json` |
| C3b | Full system, v2 rules. | `gate_v2.json` |
| C3b-S | v2 with a single main-theme label. Only P1 is used for scoring and budget. | `gate_v2_single.json` |

C3b-E, the embedding scorer, is dropped. `sentence-transformers` does not import in this environment, and no `gate_v2_embedding.json` is part of this preregistration.

## Config SHA-256

Hashes are of the file bytes committed with this document.

| File | SHA-256 |
| --- | --- |
| `experiments/configs/gate_v1.json` | `fd6b4185af687a4d9deb4d5215be76e35f001ff7805e87e63a3155e3de3b1018` |
| `experiments/configs/gate_v2.json` | `de85962f6f8a37ed09fd3ec0f4645f733f8b5759b1720c3ec65eecf95d08a4cf` |
| `experiments/configs/gate_v2_single.json` | `8d3d27a3b2f77b0fc1b7d35dc0eef5a191d8dca80c621e65b87151818168cc4d` |
| `experiments/configs/gate_v2_theme_only.json` | `38658c66ec87237d58e23ba46967391f2df482009bb60d0a97165d8e1f0ee0d8` |
| `experiments/configs/gate_v2_keyword_only.json` | `27564758f64d8081460672b7c831726ac09a3c2c9192640819480a52a4a5af4d` |

## What this freeze does not include

The test corpus has not been replayed. `experiments/qa/` is untouched. The manuscript, the plan book, and the development diary are untouched.
