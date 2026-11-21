# Methodology

*Draft for the Lumiere Research Scholar Program. This section describes the system and the rules it follows. It is not the experiment write-up: working thresholds are not frozen, and the collected figures come from a demonstration scenario (JWT login debugging, then restyling a login button), not from the later ablation. Reference window: 2025–2026. APA entries live in [references.md](references.md).*

---

## 2.1 The Filter and the Four Required Features

This section specifies a system-building method together with the controlled comparison reported in Sections 3 and 4. System-building here means writing the filter down so that another student can rebuild it and obtain the same class of log. The comparison itself—matched transcripts, conditions C0–C4, tokens, and task success—is reported in the Experiments section.

The filter is "dialogue-state gating," a Python program used as a Cursor skill. It is a retrieval filter. It is not a prompt that says "stay on topic." After each user message, and again before every candidate file read, search, or documentation fetch, the program updates a live record of what the conversation is about and returns one of three decisions. "Keep" means the snippet may be fetched and used. "Skip" means the agent saw the candidate but must not fetch it. "Block" means the snippet is rejected (a blocked keyword, or material from an abandoned goal) and must not enter working context. The Introduction defines these three decisions. This section states when each one fires.

The four features the Introduction requires map onto this pipeline in a one-to-one way. A live representation of what the dialogue is about is the theme graph plus the priority series (P1, P2, P3…), described in Section 2.5. A way for the user to block unrelated material is the keyword allow/block table (Section 2.6). A gate that refuses or trims low-value fetches is the keep, skip, or block policy, scored before the host agent reads the file (Sections 2.8 and 2.9). A visible trace of those decisions is the green, grey, and red stream together with the JSONL ledger (Section 2.12). If any one of those four is missing, the later experiment cannot test the matching hypothesis. Without ranked themes there is no test of Hypothesis No. 4 (long dialogue). Without a user-editable block list there is no correction loop for Hypothesis No. 5 (inspectability). Without a gate that refuses work there is no token saving for Hypothesis No. 1 (efficiency). Without a stream there is nothing for a person to inspect.

A user-steerable dialogue state, as the Introduction defines it, is a priority series of big themes plus keyword allow and block lists. What it is: the live ranking of those themes. How it works: the current main theme receives a larger share of the fetch budget than the themes behind it. The demonstration shares are 0.50, 0.30, and 0.20 for P1, P2, and P3 (Section 2.3). Why it matters: Hypothesis No. 4 (long dialogue) asks whether that ranking allocates budget better than a single theme label.

The scorer is implemented in Python scripts, not in the model's hidden reasoning (Mei et al., 2025; Liu et al., 2026). That split is deliberate. If the agent judged relevance only in natural language, a reader could not replay the same rule, log the same numbers, or refuse a tool call in a way that is visible and correctable. The user can steer theme state and keyword lists. The gate is the intervention that can save tokens, because "skip" and "block" never fetch. The color-coded stream is the inspectable trace of those decisions (Chang et al., 2025; Yu et al., 2026). Section 2.14 states the limit on that claim: token savings and task success are separate measures.

The public commands are `pipeline.py turn` (consume one user utterance) and `pipeline.py fetch` (gate one candidate). The source listings below are copies of the live skill. Runtime panels are collected figures of the JSONL replay dashboard from the same JWT → restyle demonstration used as a worked example, unless a function has no dashboard panel (clarification and the memory file).

## 2.2 Factors, Measures, and Design Rules

The independent factors that the later experiment can switch on or off are present in the code: theme tracking, the keyword table, the gate, the scorer type (lexical versus embedding), and whether the live stream is shown. The log yields three dependent measures: tokens proposed versus tokens kept, counts of keep, skip, and block, and elapsed time in milliseconds (`latency_ms`). Task success on the same coding tasks is a utility check. The gate does not compute that check. Hypothesis No. 1 (efficiency) reads the token and fetch counts. Hypothesis No. 2 (utility) reads task success beside those counts. Section 2.14 states why the two measures stay together.

Three design rules follow from the research question. The agent must know the current ranked themes and keyword constraints before it reads a file, because tracking themes without a gate would not change context size. The user must be able to pin or drop a theme and edit allow/block terms, because a filter the user cannot correct cannot test Hypothesis No. 5 (inspectability). Every candidate must be logged, because efficiency claims under Hypothesis No. 1 (efficiency) have to come from a ledger of proposed versus kept tokens, not from an impression of the chat.

The demonstration run below is a worked example of the pipeline. Counts such as "2 keep, 3 skip, 4 block" illustrate the logger. They are not results for Hypotheses No. 1–5.

## 2.3 Terms and Working Constants

The glossary below gives the terms this section uses. The Introduction defines the dialogue state, the four features, and the three gate decisions. The rows below are the smaller units those ideas are built from.

Table 1. Terms used in the method.

| Term | Meaning in this paper |
|---|---|
| Turn | One user utterance. |
| Candidate | A file path, a code snippet, or a documentation dump that the host agent is about to fetch. |
| Theme | A short label for what the dialogue is currently about, stored as a node with an id such as `t3`. |
| P1, P2, P3 | Ranks on the live theme list, not separate data types. P1 is the theme that currently receives the largest share of the fetch budget. |
| Token | A chunk of text the language model consumes. |

Fetching a 48,000-token specification dump can crowd out the few hundred tokens that actually answer the current request. The gate stops that dump from entering context.

The keep threshold τ is the minimum snippet score required for "keep." Jaccard similarity of two token sets A and B is |A ∩ B| / |A ∪ B|. A value of 1 means identical token sets. A value of 0 means no shared tokens. Cosine similarity of two vectors is 1 when they point the same way and near 0 when they are unrelated. Those two numbers are the only similarity measures the lexical path uses.

Table 2 records the working constants that Listing 1 copies from `_common.py`. The table shows the values the demonstration actually runs: how themes are ranked, when a snippet is kept, when the system asks a question, and when a snippet is too long to fetch. They are implemented and used in the demonstration. They will be frozen only after a labeled validation set for the formal experiment. They are not frozen experimental parameters.

Table 2. Working constants used in the demonstration, not yet frozen for the formal experiment.

| Constant | Working value | What it controls |
|---|---|---|
| Theme rank weights | 0.4 / 0.3 / 0.2 / 0.1 | Recency, user emphasis, unfinished subtask, allow-list hits |
| Block penalty | 0.5 | Subtracted from a theme’s rank score if its label hits the block list |
| Keep threshold τ | 0.35 lexical; 0.40 embedding | Minimum score to "keep" |
| Clarification threshold | 0.28 | Designed trigger for asking one question instead of fetching |
| Fetch budget | 4000 tokens | Cap on tokens that may be kept in one gating round |
| Budget shares | 0.50 / 0.30 / 0.20 | Portion of the budget for P1, P2, P3 (renormalized if fewer themes) |
| Length skip | 1500 tokens | Snippets longer than this are skipped without a fetch |
| Redundancy | Jaccard ≥ 0.85 | Near-duplicate of an already kept fragment → "skip" |

![Listing 1. Working constants from `_common.py`.](figures/listing01_constants.png)

*Figure 1.* Listing 1 shows the constant block behind Table 2: rank weights, the block penalty, τ, the clarification threshold, the fetch budget, the budget shares, the length skip, and the redundancy cutoff.

## 2.4 Pipeline Overview

On each user turn the skill walks a fixed pipeline. Theme nodes and the keyword table are state. Only the gate can refuse a fetch. A short chat can live with one main theme. A long coding session keeps several themes open so candidates are ranked as a priority series (P1–P3) rather than scored against a single label. That ranking is the operational form of Hypothesis No. 4 (long dialogue) from the Introduction.

```
User turn
    → theme tracker (F1)
    → priority series (F10)
    → keyword table (F2)
    → shift detector (F4)
    → relevance scorer (F5)
    → retrieval gate (F3): keep, skip, or block
         ↳ low-confidence clarification (F7), if triggered
    → working / session memory (F8)
    → JSONL ledger (F6) + green/grey/red stream (F9)
```

```mermaid
flowchart TD
  userTurn[UserTurn]
  f1[F1_themeTracker]
  f10[F10_prioritySeries]
  f2[F2_keywordTable]
  f4[F4_shiftDetector]
  f5[F5_scorer]
  f3[F3_gate]
  f7[F7_clarify]
  f8[F8_memory]
  f9[F9_stream]
  f6[F6_ledger]
  userTurn --> f1 --> f10 --> f2 --> f4
  f4 --> f7
  f4 --> f5 --> f3
  f3 --> f8
  f3 --> f9
  f3 --> f6
```

*Figure 2.* Dialogue-state gating pipeline.

Table 3. Functions in the skill and the job each one does.

| ID | Name | Job in one sentence |
|---|---|---|
| F1 | Theme tracker | Attach the new utterance to an existing theme or open a new one. |
| F2 | Keyword table | Record user allow/block terms and report hits on each snippet. |
| F10 | Priority series | Rank live themes P1, P2, P3… and give each a share of the fetch budget. |
| F4 | Shift detector | Notice when the user’s goal has moved, then archive the old P1. |
| F5 | Relevance scorer | Score a snippet against live themes (lexical overlap or embeddings). |
| F3 | Retrieval gate | Apply keep, skip, or block before the fetch. |
| F7 | Clarification | If the theme list is too weak, ask one question instead of fetching. |
| F8 | Memory split | Keep current themes in working memory; store abandoned ids in session memory. |
| F9 | Visual stream | Replay each decision as green, grey, or red text plus a lane. |
| F6 | Ledger | Write one JSONL record per candidate so metrics are sums, not guesses. |

## 2.5 Dialogue State: Theme Nodes and the Priority Series

A coding chat is not one topic. The user may start with login failures, mention JWT, then switch to button styling. Task-oriented dialogue-state trackers keep slot–value pairs for a booking or reservation dialogue and often put a deterministic check in front of any state mutation (Lin et al., 2026). A coding session needs something different: ranked themes such as authentication, tests, or UI that the user can pin, drop, or reorder. If the system only summarized the whole history once, the old goal and the new goal would be mixed. Incremental tracking keeps a small list of theme nodes that can be pinned, dropped, or replaced. That list is the "live representation of what the dialogue is about" required by the Introduction. Hypothesis No. 1 (efficiency) and Hypothesis No. 4 (long dialogue) both depend on it. Hypothesis No. 1 asks whether full gating reduces tokens and irrelevant fetches. Hypothesis No. 4 asks whether a priority series allocates fetch budget better than a single main-theme label.

On each user turn, `extract_theme_candidates` pulls quoted phrases, cue spans (for example `focus on`, `restyle`, and `debug`), and file-like tokens. Each candidate attaches to an existing active node or opens as a new node `tN`. Abandoned nodes and unpinned subtopics are ignored. The user can pin or drop a node. When the embedding scorer is on, attachment uses cosine similarity of theme vectors. Otherwise it uses the maximum of Jaccard overlap on content tokens and hashed character n-gram cosine. A path-like label (for example `src/auth/jwt.py`) attaches on a weak match: one overlapping token, or similarity of at least 0.12. A phrase needs two overlapping tokens, or lexical overlap of at least 0.5. Attachment updates `last_mention_turn` and `mention_count`. Otherwise a new active node is appended. The critical function is `_attach_or_open` in `theme_tracker.py` (Listing 2).

![Listing 2. Theme attachment versus opening a new node.](figures/listing02_attach_or_open.png)

*Figure 3a.* Listing 2 shows `_attach_or_open` choosing between two outcomes: join the utterance to an existing theme, or open a new node. That choice is what keeps an old goal from being silently merged with a new one.

![F1 runtime: live theme pills](figures/f1_runtime.png)

*Figure 3b.* Replay of the demonstration: P1 is "login button," P2 is "login fails," and abandoned JWT themes are struck through.

One main theme is enough for a short chat. In a long session, authentication, tests, and UI can all stay open. If every fetch is scored only against a single label, secondary but still-useful files starve, or old and new topics compete in one bag. The ranker therefore assigns a fetch-budget share so that P1 may spend more tokens than P3, which is the allocation Hypothesis No. 4 (long dialogue) tests. Incoming candidates are tagged `• P1`, `• P2`, and `• P3`, and they stay grey until the gate colors them.

The working rank score is

> score(*t*) = 0.4·recency + 0.3·user emphasis + 0.2·unfinished subtask + 0.1·allow-list hits − block penalty

Recency is `max(0, 1 − age/10)`, where age is turns since the theme was last mentioned. User emphasis is 1.0 if the user pinned the theme, or else `min(1, mention_count / 5)`. Unfinished subtask is 1 if the theme is still marked unfinished, or else 0. Allow-list hits contribute up to 1.0 from allow terms in the theme label. The block penalty is 0.5 if the label hits the block list, or else 0. Themes are sorted descending and labeled P1, P2, P3…. The first three budget shares are 0.50, 0.30, and 0.20, renormalized when fewer than three themes are live. A requirement shift (Section 2.7) re-sorts the series instead of mixing the old goal with the new one. The function is `rank_themes` in `_common.py` (Listing 4). The incoming-fetch table is emitted by `theme_priority.incoming_table`.

![Listing 4. Priority series and budget shares.](figures/listing04_rank_themes.png)

*Figure 4a.* Listing 4 shows `rank_themes` sorting live themes and assigning the budget shares 0.50, 0.30, and 0.20 to P1, P2, and P3.

![F10 runtime: incoming-fetch bullets](figures/f10_runtime.png)

*Figure 4b.* Each row of the incoming-fetch table carries a P-rank bullet, then settles to keep, skip, or block.

## 2.6 User Control: The Keyword Allow and Block Table

Theme labels record what the dialogue is about. They do not, by themselves, enforce a hard constraint such as "do not pull flask-login."

The keyword table is the Introduction's second required feature: a way for the user to block unrelated material. Hypothesis No. 5 (inspectability) uses the same list, so a person can correct a wrong gate. Allow terms raise a snippet's score. Block terms force a red decision.

Allow list, block list, and optional aliases are stored in `keywords.json` so a run can be repeated. Aliases rewrite the probe string before matching (`json web token` → `JWT`). A block hit forces "block" unless the user later unblocks from the stream. An allow hit raises the theme rank (Section 2.5) and the snippet score (Section 2.8). Phrase terms are substring matches. Single tokens are bounded by word boundaries. Each hit records `kind`, `term`, `matched`, and character offsets. The human-in-the-loop surface is `keyword_table.py add --allow` or `--block`. The matcher used at gate time is shared (`keyword_hits` in `_common.py`, Listing 3).

![Listing 3. Allow/block span detector.](figures/listing03_keyword_hits.png)

*Figure 5a.* Listing 3 shows `keyword_hits` marking allow and block spans, including aliases, and recording the kind, term, match, and character offsets of each hit.

![F2 runtime: keyword pills](figures/f2_runtime.png)

*Figure 5b.* The demonstration table allows JWT, login button, and variant props, and blocks flask-login and dashboard.

## 2.7 Requirement Shift and Archiving

Hypothesis No. 3 (shift) is the mechanism for a mid-task pivot. The demonstration utterance is "Forget the token bug. Restyle the login button." It is not a quotation from a published source. It is the worked example that moves the dialogue from a JWT token bug to login-button styling. If the old JWT files stay green in working memory, the agent keeps mixing the abandoned thread with the new request. That mixture is the failure mode the Introduction calls context pollution under intent drift. Recent dialogue topic segmentation shows how to mark a boundary in a transcript, either by deductive shift detection (Lee et al., 2025) or by modeling lexical and semantic discontinuities at utterance edges (Sun et al., 2026). A boundary in the chat is useful, but a boundary alone cannot block a file read. The method must archive the old P1 and turn those fragments red. This section states that mechanism. It does not compare hypotheses or report a result.

Two signals are combined. The first is an intent-change cue in the turn (`forget`, `instead`, `restyle`, `switch to`, `don't use`, `focus on`, and related phrases in `SHIFT_CUES`). The second is similarity to the current P1. Under the embedding scorer, that similarity is embedding cosine. Under the lexical scorer, it is the maximum of content-token Jaccard and n-gram cosine. A turn is far from P1 when that similarity is below 0.35. It is closer to a new label when the best new candidate exceeds P1 similarity by more than 0.08. A shift is detected when `(cue and (far-from-P1 or closer-to-new)) or (far-from-P1 and closer-to-new)`. Those parentheses match `detect_shift`: a cue together with either distance signal, or both distance signals with no cue.

On detection, `apply_shift` archives the old P1 cluster (`status=abandoned`), writes a `replaced_by` edge, moves those ids into session memory, and converts working-memory green fragments that belonged only to the old cluster into red ledger events. Blocked keywords stay blocked. Listing 5 copies *detect_shift* and *apply_shift* together. **Figure 6a** shows both the test and the archive.

![Listing 5. Shift test and archive of the old P1.](figures/listing05_shift.png)

*Figure 6a.* Listing 5 shows *detect_shift* testing the cue and the similarity drop, and *apply_shift* archiving the old P1.

![F4 runtime: abandoned red lane](figures/f4_runtime.png)

*Figure 6b.* After the demonstration utterance "Forget the token bug. Restyle the login button.", JWT fragments and block-list hits sit in the red lane.

## 2.8 Relevance Scoring: Lexical Baseline Versus Embeddings

The gate needs a numeric score. The Introduction is explicit that keyword matching alone would be ordinary software, and that the same candidates should be scored with embeddings and compared with lexical matching if the project is to sit in machine learning as well as systems work. That pair is the ablation factor for this step. If embeddings do not beat overlap on the later tasks, the paper should say so.

Lexical similarity is `max(content-token Jaccard, 0.5 · n-gram cosine)` against each live theme label. Embedding similarity is cosine of `sentence-transformers` `all-MiniLM-L6-v2` when that package loads. If it does not, the code falls back to hashed character trigrams in 256 dimensions, the same n-gram fallback the lexical path already uses. A high similarity on P3 still receives a smaller weight than a moderate similarity on P1, because budget follows the priority series (Hypothesis No. 4, long dialogue).

The working snippet score is

> combined = min(1, 0.65·best_weighted_sim + 0.35·allow_boost)

`allow_boost` is 1 if the snippet hits the allow list, or else 0. `best_weighted_sim` is `sim(theme) · ranked_weight(priority)` over the top five live themes. Rank weights on the snippet are 1.0 (P1), 0.6 (P2), 0.35 (P3), and 0.2 thereafter. The function is `score_snippet` in `_common.py` (Listing 6).

![Listing 6. Combined theme similarity and allow-list boost.](figures/listing06_score_snippet.png)

*Figure 7a.* Listing 6 shows `score_snippet` combining priority-weighted theme similarity with the allow-list boost, capped at 1.

![F5 runtime: score versus tau](figures/f5_runtime.png)

*Figure 7b.* Demonstration table, lexical scorer, τ = 0.35: `verify_token()` and `Button.tsx` keep at 0.46; the long RFC dump and low-overlap tests skip; flask-login blocks. The rows illustrate the scorer. They are not an experimental result.

## 2.9 Gate Policy Before a Fetch

Scoring without a decision does not save tokens. The Introduction's third required feature is a gate that refuses or trims low-value fetches, which is also the intervention behind Hypothesis No. 1 (efficiency). The policy is a threshold rule applied before the host agent reads the file. The default is "keep." The first matching rule wins. Table 4 is the policy. The three decision names are defined in the Introduction.

Table 4. Gate policy and stream color.

| Decision | Stream color | When it fires |
|---|---|---|
| Block | Red | Block-list hit; chosen theme abandoned; snippet closer to an abandoned label (similarity ≥ 0.18 and ≥ live similarity); allow-list term that belongs only to an abandoned theme |
| Skip | Grey | Redundant with a kept fragment (Jaccard ≥ 0.85); longer than 1500 tokens; score < τ; remaining rank budget exceeded |
| Keep | Green | Score ≥ τ, not blocked, budget remaining for that rank |

τ is 0.35 (lexical) or 0.40 (embedding) until a labeled validation set freezes it. "Keep" appends the snippet to `working.green_fragments` and increments `budget_used` for that priority. This policy is conservative on purpose. Hypothesis No. 2 (utility) requires task success to be reported beside token savings. Section 2.14 states that limit. The function is `gate_candidate` in `relevance_gate.py` (Listing 7).

![Listing 7. Keep / skip / block policy.](figures/listing07_gate_candidate.png)

*Figure 8a.* Listing 7 shows `gate_candidate` applying the first matching rule in Table 4 and returning keep, skip, or block before the file is read.

![F3 runtime: decision mix](figures/f3_runtime.png)

*Figure 8b.* The demonstration records 2 keep, 3 skip, and 4 block. The mix shows that the logger stored every candidate. It is not an ablation result.

## 2.10 Clarification When Confidence Is Low

If the user says something too vague to rank a theme, fetching widely is the most expensive failure. The designed test is `best_conf < 0.28` or an empty ranked list. The agent must then ask one short question and must not retrieve. The question is fixed: "Which theme should stay P1 for the next fetches?"

Clarification currently fires when the ranked theme list is empty, not when labels are merely weak, because `update_from_turn` floors a new node's stored confidence at 0.4, above the 0.28 threshold. After `_attach_or_open` returns, that floor sits above the designed trigger, so a newly opened node does not look too weak to the test. The question therefore fires on a vacuous turn that leaves no ranked theme. It does not yet fire on a weak but non-empty label. The policy is implemented. The confidence floor is a limitation relative to the plan and is left unchanged here so the paper describes the code that actually runs. Listing 8 copies the floor and the clarify branch together. Section 2.14 repeats this limit with the other limits of the method.

![Listing 8. Confidence floor and the clarification gate.](figures/listing08_clarify.png)

*Figure 9a.* Listing 8 shows the confidence floor of 0.4 beside the clarify branch, whose designed trigger is 0.28. Because 0.4 is above 0.28, a new node does not take the clarify branch.

![F7 runtime: clarify JSON](figures/f7_runtime.png)

*Figure 9b.* An empty `pipeline.py turn` returns `clarify.ask = true`, `ranked = []`, and confidence 0.0. Those three fields are the empty-list case. They are not a weak-label case.

## 2.11 Working Memory Versus Session Memory

After a pivot, abandoned theme ids must leave the set the gate reads, or the gate will keep treating them as live. Agentic context-management work has begun to treat that split as a first-class action: keep a short working buffer and offload the rest to an external store the agent can query later (Li et al., 2026; Yu et al., 2026; Hu et al., 2026). Two stores in `memory.json` make the same split explicit for this skill, without training a new model.

Working memory is what the gate reads: current P1–P3 ids, green fragments still in context, and per-rank budget used. Session memory is the archive of abandoned theme ids. After a shift, Section 2.7 moves the old cluster out of `working.theme_ids` and into `session.abandoned_theme_ids`, and strips matching green fragments. Pinning an old theme can return it to the working set. The gate does not search session memory on its own. The schema is `empty_memory` in `_common.py` (Listing 9). No dedicated dashboard panel exists. Figure 10b is the memory file after the demonstration.

![Listing 9. Working versus session schema.](figures/listing09_empty_memory.png)

*Figure 10a.* Listing 9 shows `empty_memory`: working memory holds live theme ids, green fragments, and budget used; session memory holds abandoned theme ids.

![F8 runtime: memory.json](figures/f8_runtime.png)

*Figure 10b.* After the demonstration, working memory keeps `Button.tsx` (160 tokens on P1). Session memory holds the abandoned JWT theme ids.

## 2.12 Visual Stream and JSONL Ledger

Hypothesis No. 5 (inspectability) asks whether a person can correct a wrong gate. That correction is possible only when keep, skip, and block are visible, which is the Introduction's fourth required feature. The stream is provenance, not decoration. The same decision is written to JSONL and shown twice, as color on the snippet and as a lane, so the figure still reads in greyscale (Liu et al., 2026). The stream colors each fragment. It leaves the surrounding panel uncolored.

Table 5. Stream grammar.

| Color | Decision | Meaning | Typical cause |
|---|---|---|---|
| Green text | Keep | Fetched and used as helpful context | Score ≥ τ, not blocked |
| Grey text | Skip | Seen as a candidate, never fetched | Below threshold, redundant, too long |
| Red text | Block / abandon | Rejected or removed from working memory | Keyword block, or theme shift |

A candidate enters as grey moving text on the incoming table. It then passes the gate. It settles into one lane: green if kept, grey if skipped, red if blocked or abandoned. After a pivot, previously green items can turn red. Every candidate is one JSONL event. `visualize_stream.py` injects the ledger into `templates/dashboard.html` (Listing 10). Paper figures of the stream are therefore replays of the log, not a separately drawn cartoon. A false red can be unblocked. A false green can be blocked. That loop is how the keyword table is meant to be edited during work.

![Listing 10. JSONL payload injected into the dashboard template.](figures/listing10_write_stream.png)

*Figure 11a.* Listing 10 shows `inject_payload` and `write_stream` placing the JSONL ledger into the dashboard template. The stream figures in this paper are replays of that log.

![F9 runtime: three lanes](figures/f9_runtime.png)

*Figure 11b.* After the JWT → restyle demonstration, grey marks unfetched candidates, green marks helpful context, and red marks blocked or abandoned material.

Token savings have to be a sum. They cannot remain a story, or Hypothesis No. 1 (efficiency) cannot be tested. Each gated candidate appends one JSONL record. The record stores the turn, the snippet text, the path, the theme id, the theme label, the P-rank, the score, τ, the scorer, the encoder, the decision, the reason, the color, tokens proposed, tokens kept, allow hits, block hits, and elapsed time in milliseconds (`latency_ms`). Dependent variables for the later experiment—tokens proposed versus kept, counts of keep, skip, and block, and latency—are aggregates over this ledger. Listing 11 copies the event dict and the `metrics` sum. The `metrics` function adds `tokens_proposed` and `tokens_kept` across records. It does not estimate them from the chat.

![Listing 11. Per-candidate ledger record and aggregate metrics.](figures/listing11_ledger.png)

*Figure 12a.* Listing 11 shows one JSONL record per candidate and the `metrics` sum of tokens proposed and tokens kept.

![F6 runtime: token funnel](figures/f6_runtime.png)

*Figure 12b.* The demonstration ledger cards and the kept-versus-discarded bar count tokens proposed against tokens kept. The bar illustrates the logger. It is not a result for Hypothesis No. 1 (efficiency).

## 2.13 Implementation and Reproducibility

`SKILL.md` tells the host coding agent (Cursor) to run `pipeline.py turn` on each user utterance and `pipeline.py fetch` before every repository or web read, and to obey "keep," "skip," or "block." The scoring rules above are not restated as a prompt for the model to interpret.

```
.cursor/skills/dialogue-state-gating/
  SKILL.md
  scripts/
    pipeline.py           ← turn / fetch / demo / metrics / gui
    _common.py            ← F2 hits, F5 scores, F10 rank, F4 detect, F8 schema
    theme_tracker.py      ← F1 attach/open, F4 apply_shift, F7 clarify
    keyword_table.py      ← F2 CLI edits
    theme_priority.py     ← F10 incoming-fetch table
    relevance_gate.py     ← F3 gate, F6 ledger
    visualize_stream.py   ← F9 replay HTML
  templates/dashboard.html
  data/                   ← keywords.json, themes.json, memory.json, events.jsonl
```

The code figures in this section are copies of the live skill, and the runtime panels are replays of the demonstration ledger.

## 2.14 Scope and Limitations of the Current Method

This section specifies how the filter works. It does not claim that the filter wins on tokens and task success. The limits should be read with the later experiment. Thresholds are working values, not yet fit on a labeled validation set. Clarification currently fires when the ranked theme list is empty, not when labels are merely weak, because `update_from_turn` floors a new node's stored confidence at 0.4, above the 0.28 threshold. The JWT → restyle run is a fixture used to explain figures. It is not evidence for Hypotheses No. 1–5. The skill is a Cursor-hosted Python program. The project does not train a new language model and does not replace the host agent, which is the same scope the Introduction already stated.

The main scientific risk is the one Hypothesis No. 2 (utility) is there to catch. A strict gate can save tokens by fetching too little and then failing the task. Any claim of efficiency must sit beside a measure of task success.

The evaluation protocol—matched transcripts, conditions C0–C4, tokens, and task success—is specified with the experiment.

References follow the Conclusion.
