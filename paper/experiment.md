# Experiment

*Draft for the Lumiere Research Scholar Program. This section reports a simulated C0 versus C3 comparison on 20 frozen multi-theme dialogues. Gate decisions and in-process gate times were measured from the dialogue-state gating skill at commit `aca8a85`. End-to-end response time and billed tokens were modeled. Working thresholds were not retuned on this corpus. APA entries live in [references.md](references.md).*

---

## 3. Experiment

### 3.1 Aim

The introduction names the failure mode under test as context pollution under intent drift: after a requirement change, stale fetches continue to occupy working context (Mei et al., 2025; Xia et al., 2026; Liu et al., 2026). The research question asks whether a user-steerable dialogue state can reduce irrelevant tool calls and token use without lowering task success, and whether keep / skip / block decisions can be inspected. This section tests that question on matched transcripts. Scoring remains in Python rather than in a model's hidden reasoning, as specified in the methodology.

Five hypotheses were stated in the introduction. This pilot tests H1–H3. H4 (priority series versus a single main-theme label) and H5 (live-stream user correction) require conditions C1, C2, and C4, which were not run.

### 3.2 Corpus

Twenty synthetic dialogues (`d01`–`d20`) were written before any gating replay and frozen under SHA-256 in [experiments/dialogues/MANIFEST.json](../experiments/dialogues/MANIFEST.json). The human-readable rendering is [experiments/dialogue_record.md](../experiments/dialogue_record.md). Labeling rules are in [experiments/dialogues/GUIDELINE.md](../experiments/dialogues/GUIDELINE.md).

| Scenario | Ids | Dialogues | Rounds | Candidate fetches |
|---|---|---:|---:|---:|
| Coding | d01–d05 | 5 | 110 | 327 |
| File editing | d06–d10 | 5 | 109 | 276 |
| Student studying | d11–d15 | 5 | 110 | 208 |
| Daily quick ask | d16–d20 | 5 | 107 | 238 |
| Total | d01–d20 | 20 | 436 | 1,049 |

Each dialogue has 21–22 rounds and at least one theme shift. The corpus contains 49 declared shifts (explicit, implicit, and return), 12 mid-dialogue bans, subtask rounds that are not shifts, and a small number of vague turns. Every round lists the candidate fetches an assistant without topic filtering would propose, including leftover material from an abandoned theme after a shift. Each candidate carries a gold label: needed, useful, irrelevant, stale, or banned.

A second annotator labeled a stratified sample of 120 candidates without seeing the original gold labels. Cohen's kappa was 0.86 (observed agreement 0.89). All 13 disagreements were needed versus useful; no item moved between relevant and noise classes. The original labels were kept.

### 3.3 Conditions

The methodology names independent factors C0–C4. This pilot compares two of them on the same transcripts:

| Condition | Theme tracker | Keyword table | Gate | Stream |
|---|---|---|---|---|
| **C0** Baseline | off | off | off | off |
| **C3** Full system | on | on | on | replay log |

C1 (theme only), C2 (keyword table only), and C4 (live stream with user correction) were deferred. The scorer was the frozen lexical baseline (τ = 0.35). Rank weights remained 0.4 / 0.3 / 0.2 / 0.1. The 1,500-token length skip, 4,000-token fetch budget, and shift rule were those implemented in `_common.py` at commit `aca8a85` (Liu et al., 2026).

### 3.4 Procedure

C0 fetched every candidate. Each tool output was capped at 8,000 tokens. Fragments were dropped from the front of the buffer if a 128,000-token context window filled.

C3 called the skill's `turn` function on each user utterance, applied that round's keyword-table edits, then called `fetch` on each candidate in order. Keep, skip, and block were obeyed. When the skill requested clarification, no candidate was fetched that round. Each dialogue wrote its own `events.jsonl` and replay stream under `experiments/runs/C3/<id>/`.

An in-process replay and a subprocess CLI replay were compared on `d01` (66 fetches) and `d16` (48 fetches). Decisions matched on every candidate. Mean CLI time was 80 ms per `turn` and 83 ms per `fetch`.

Gold labels were never passed to the gate. A post-run checker confirmed that both conditions saw the same candidates, that keep / skip / block counts reconcile with the ledgers, and that the skill's default `data/` folder was not used as the experiment store.

### 3.5 Measures

Measured quantities (from the skill ledger): tokens proposed versus kept, keep / skip / block counts, wall-clock gate time, and shift-detected flags.

Modeled quantities (from [experiments/harness/sim_config.json](../experiments/harness/sim_config.json); no language model was called):

- billed input tokens: system prompt (2,500) plus chat tokens plus fragments in the window;
- response time: 80 ms request overhead + gate time + tool latency by fetch kind + prefill at 8,000 tokens/s + 180 decode tokens at 80 tokens/s;
- cost: USD 3.00 / 15.00 per million input / output tokens (illustrative).

Two C3 accounting views used the same gate decisions:

- **Designed** (methodology §§2.7, 2.11): working memory after a shift is the context; in-process gate time is used.
- **Deployed**: kept fragments and verbose gate JSON remain in an append-only host transcript until the 128k window evicts them; CLI mean times are used.

Utility proxy (H2): a round is answerable if every `needed` candidate for that round was kept. Needed-evidence recall is kept needed candidates over all needed candidates. The gate itself does not score code correctness (Mei et al., 2025; Xia et al., 2026).

H3 measures: stale and banned fetches, stale tokens remaining in context, rounds until those tokens clear, and shift true positives, misses, and false positives against declared shifts.

Statistics: exact paired Wilcoxon signed-rank test on *n* = 20 dialogues (all 2^20 sign assignments), bootstrap 95% confidence interval on the median of C3 − C0 (10,000 draws, seed 0), and matched-pairs rank-biserial correlation. Per-scenario means are descriptive.

### 3.6 What this pilot cannot claim

No host coding agent was run, so task success is a gold-label proxy rather than compiled tests. Thresholds were not fit on a labeled validation set. C1, C2, and C4 were not run, so H4 and H5 are not tested.

---

## 4. Results and analysis

Generated tables live in [experiments/results/tables.md](../experiments/results/tables.md). Figures [exp_tokens.svg](figures/exp_tokens.svg), [exp_utility.svg](figures/exp_utility.svg), and [exp_confusion.svg](figures/exp_confusion.svg) are drawn from the same `summary.json`.

### 4.1 H1: efficiency

C3 kept **zero** tokens on every dialogue (mean C0 kept 111,652; median difference −101,910; Wilcoxon *p* = 2×10⁻⁶; rank-biserial −1.00). Tool calls fell from 52.5 per dialogue to 0. Modeled billed input tokens fell from 1.41 million to 74,372 under designed accounting and to 240,123 under deployed accounting, because gate JSON still enters the host transcript in the deployed view. Modeled cost fell from USD 4.28 to 0.28 (designed) or 0.78 (deployed).

Those savings are statistically unambiguous and practically uninformative. They are the arithmetic of a gate that refused every fetch. Hypothesis No. 1 is therefore **supported only in the narrow sense that tokens and fetches fell**; it is **not a win on the research question**, which required efficiency without a collapse in utility.

![Mean tokens kept, tool calls, and context size under C0 and designed C3.](figures/exp_tokens.svg)

*Figure E1.* Mean tokens kept, tool calls, and context tokens per dialogue. C3 designed accounting.

### 4.2 H2: utility

Needed-evidence recall was 1.00 under C0 and **0.00** under C3. The share of rounds that still had every needed candidate available fell from 1.00 to 0.121 (the residual is rounds with no needed candidate). Median difference −0.91; *p* = 2×10⁻⁶. The pattern was the same in every scenario (Table D).

Of 557 needed candidates, none were kept. Reject reasons for those items were: abandoned after a detected shift 314; score below τ 148; longer than 1,500 tokens 91; rank budget 4.

Hypothesis No. 2 is **not supported**. The main scientific risk named in the methodology materialized: a conservative gate can look efficient by fetching too little (Liu et al., 2026; Xia et al., 2026).

![Needed-evidence recall and share of answerable rounds under C0 and designed C3.](figures/exp_utility.svg)

*Figure E2.* Utility proxies. Recall and answerable rounds are percentages.

### 4.3 H3: shift handling

C0 fetched a mean 5.2 stale candidates and 1.5 banned candidates per dialogue. C3 fetched none. All 30 banned candidates were blocked on a keyword hit. Of 104 stale candidates, 72 were blocked and 32 were skipped; none were kept. Mean stale tokens remaining in context fell from 4,018 to 0.

That drop is not evidence that the shift detector archived the old P1 at the right moment. Against 49 declared shifts the detector recorded 47 true positives, 2 misses, and **360 false positives**. False detections ran `apply_shift`, marked live themes abandoned, and then blocked later on-theme files as stale. Abandoned-theme blocks were the single largest reject class (525 of 1,049 candidates), including 314 of 557 needed items.

Hypothesis No. 3 is **not supported as stated**. Stale fetches did fall, but the detector fired on most non-shift rounds and then treated current work as abandoned. A boundary in the chat is useful only if it does not also block the file that still answers the new request (Lee et al., 2025; Sun et al., 2026).

### 4.4 Response time and gate overhead

Modeled mean response time fell from 10,993 ms (C0) to 2,767 ms (C3 designed) and 3,992 ms (C3 deployed). The reduction is almost entirely fewer tool calls and a smaller prefill, not a cheaper gate. Measured in-process gate time was about 10 ms per round. CLI calibration on `d01` and `d16` was about 80 ms per `turn` plus 83 ms per `fetch`. Under deployed accounting that CLI tax is included; C3 is still faster than C0 because C3 never waits on a tool.

### 4.5 Decision mix

![C3 keep, skip, and block counts stacked by gold label.](figures/exp_confusion.svg)

*Figure E3.* C3 decisions by gold label. Keep is absent in every class.

| Gold label | Keep | Skip | Block | Total |
|---|---:|---:|---:|---:|
| needed | 0 | 239 | 318 | 557 |
| useful | 0 | 185 | 130 | 315 |
| irrelevant | 0 | 33 | 10 | 43 |
| stale | 0 | 32 | 72 | 104 |
| banned | 0 | 0 | 30 | 30 |

Keyword blocking did what the introduction asked: banned material never entered context. Length skip and lexical τ did the rest of the work on skip, and false shifts did most of the blocking.

### 4.6 Error examples

**Length skip on a needed file (d01, round 1).** `tests/integration/test_bookings_api.py` (2,400 tokens) scored 0.24 against the new P1 and was skipped as too long. The methodology's working constant of 1,500 tokens is below a typical source file, so the first needed fetch in a coding session never enters context.

**False shift then abandoned block (coding dialogues after round 2).** Continuation turns such as "go ahead, patch list_bookings_for_day" often scored closer to a newly extracted phrase than to the current P1. The detector archived the live theme. Later reads of `app/bookings/service.py` were blocked as abandoned even though the user had not changed goal.

**Banned term (d02 and others).** Candidates that mentioned a user-forbidden library were blocked on the keyword table. That subclass of H3 / H5 machinery worked as specified.

### 4.7 Sensitivity

C0 with a 1,500-token output cap still kept 56,157 tokens on average; C3 kept 0. Removing exact-duplicate C0 fetches lowered C0 tool calls from 52.5 to 39.2 and still left a complete gap versus C3. Dropping stale and banned candidates before both conditions (a check on author bias) left C3 needed recall at 0. A prompt-cache hit rate of 0.8 reduced modeled C0 billed input from 1.41 million to 364,802 and C3 designed billed input from 74,372 to 18,266; the ordering did not change. Prefill at 4,000, 8,000, or 16,000 tokens/s changed modeled milliseconds but not the keep/skip/block ledger.

---

## 5. Conclusion

### 5.1 Verdicts

| Hypothesis | Verdict in this pilot |
|---|---|
| H1 efficiency | Narrowly supported (tokens and fetches fell) and scientifically unsuccessful, because the gate fetched nothing. |
| H2 utility | Not supported. Needed-evidence recall was 0. |
| H3 shift | Not supported as stated. Stale and banned fetches fell, but 360 false-positive shifts abandoned live themes. |
| H4 long dialogue | Not tested. C1 versus C3 (single label versus P1–P3) was not run. |
| H5 inspectability | Not tested. C4 (live stream and user correction) was not run. |

On this frozen lexical configuration, dialogue-state gating is a retrieval filter that can refuse work, log the refusal, and replay it as a green / grey / red stream (Chang et al., 2025; Yu et al., 2026). It is not yet a filter that a coding session can survive. The inspectable ledger is what makes that failure visible rather than guessed.

### 5.2 Limitations

The pilot used synthetic dialogues and a gold-label utility proxy rather than a live agent on a repository. The lexical scorer and 1,500-token skip were working defaults, not values fit on a validation set. False-positive shift detection dominated the block class; that is a property of the current `detect_shift` rule on these transcripts, not a proof that topic shift is undetectable. Deployed accounting still assumes an append-only host that swallows gate JSON; a tighter host integration would change billed tokens but not the keep count of zero.

### 5.3 Next steps

1. Freeze τ, the length skip, and the shift rule on a labeled validation set that includes source files larger than 1,500 tokens.
2. Stop pinning a new theme on every lexical drop so that subtask turns do not archive P1.
3. Run C1 and C2 on this same corpus before claiming H4.
4. Replace the gold-label utility proxy with compiled tests on a subset of the coding dialogues.
5. Run C4 only after keep-rate on needed files is above a pre-registered floor.

References for this section are in [references.md](references.md).
