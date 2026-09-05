# Methodology

*Draft for the Lumiere Research Scholar Program. This section describes the system I built and the rules it follows. It is not the experiment write-up: working thresholds are not frozen, and the dashboard screenshots come from a demonstration scenario (JWT login debugging, then restyling a login button), not from the later ablation. Reference window: 2025–2026. APA entries live in [references.md](references.md).*

---

## 2.1 What the method has to do

The introduction names the coding-dialogue form of the context-engineering problem "context pollution under intent drift": after the user’s requirement changes, stale fetches and fragments continue to occupy working context (Mei et al., 2025; Xia et al., 2026; Liu et al., 2026). The research question that follows is whether a user-steerable dialogue state—a priority series of big themes, plus keyword allow/block lists—can reduce irrelevant tool calls and token use in an LLM coding agent without lowering task success, and whether a color-coded fetch stream can make those decisions inspectable.

I built "dialogue-state gating" to put that question on a machine that another student can rerun. It is a retrieval filter, not a prompt that says "stay on topic." After each user message, and again before every candidate file read, search, or documentation fetch, a Python program updates a live record of what the conversation is about and returns one of three decisions: "keep", "skip", or "block". "Keep" means the snippet may be fetched and used. "Skip" means the agent saw the candidate but must not fetch it. "Block" means the snippet is rejected (a blocked keyword, or material from an abandoned goal) and must not enter working context.

The four features the introduction requires map onto this pipeline in a one-to-one way. A live representation of what the dialogue is about is the theme graph plus the priority series P1, P2, P3… (Section 2.5). A way for the user to block unrelated material is the keyword allow/block table (Section 2.6). A gate that actually refuses or trims low-value fetches is the keep / skip / block policy, scored before the host agent reads the file (Sections 2.8 and 2.9). A visible trace of those decisions is the green / grey / red stream together with the JSONL ledger (Section 2.12). If any one of those four is missing, the later experiment cannot test the matching hypothesis: without ranked themes there is no H4, without a user-editable block list there is no H5 correction loop, without a gate that refuses work there is no H1 token saving, and without a stream there is nothing for a person to inspect.

Scoring lives in scripts, not in the model’s hidden reasoning (Mei et al., 2025; Liu et al., 2026). That split is deliberate. If the agent judged relevance only in natural language, a reader could not replay the same rule, log the same numbers, or refuse a tool call in a way that is visible and correctable. Theme state and keyword lists are steerable by the user. The gate is the intervention that can actually save tokens, because "skip" and "block" never fetch. The color-coded stream is the inspectable trace of those decisions (Chang et al., 2025; Yu et al., 2026).

The public commands are `pipeline.py turn` (consume one user utterance) and `pipeline.py fetch` (gate one candidate). Source listings below are copied from the live skill under `.cursor/skills/dialogue-state-gating/scripts/` into [methodology_code.py](methodology_code.py). I will screenshot those listings myself. Runtime panels are screenshots of the JSONL replay dashboard from the same JWT → restyle demonstration used as a worked example, unless a function has no dashboard panel (clarification and the memory file).

## 2.2 Research design

This paper uses a system-building method with a planned controlled comparison. The present section specifies the system so that another student could rebuild the same filter and obtain the same class of log. The comparison itself—matched transcripts, conditions C0–C4, tokens and task success—belongs with the experiment, not here.

The independent factors that the later experiment can turn on or off are already visible in the code: theme tracking, the keyword table, the gate, the scorer type (lexical versus embedding), and whether the live stream is shown. The dependent measures that can be read from the log are tokens proposed versus kept, keep / skip / block counts, and wall-clock latency. Task success on the same coding tasks is a utility check that the gate itself does not compute. That split is how H1 (efficiency) and H2 (utility) stay honest: a gate that fetches almost nothing will look efficient on tokens and then fail the coding task.

Three design rules follow from the research question, and they are rules rather than slogans. The agent must know the current ranked themes and keyword constraints before it reads a file, because tracking themes without a gate would not change context size. The user must be able to pin or drop a theme and edit allow/block terms, because a filter the user cannot correct cannot test inspectability (H5). Every candidate must be logged, because efficiency claims (H1) have to come from a ledger of proposed versus kept tokens, not from an impression of the chat.

The demonstration run below is a worked example of the pipeline. Counts such as "2 keep, 3 skip, 4 block" illustrate the logger. They are not results for H1–H5.

## 2.3 Problem setup and notation

A "turn" is one user utterance. A "candidate" is a file path, a code snippet, or a documentation dump that the host agent is about to fetch. A "theme" is a short label for what the dialogue is currently about, stored as a node with an id such as `t3`. "P1", "P2", and "P3" are ranks on the live theme list, not separate data types: P1 is the theme that currently gets the largest share of the fetch budget. A "token" here is a chunk of text the language model consumes. Fetching a 48,000-token specification dump can crowd out the few hundred tokens that actually answer the current request. The gate’s job is to stop that dump from entering context.

The keep threshold τ is the minimum snippet score required for "keep". Jaccard similarity of two token sets A and B is |A ∩ B| / |A ∪ B|: 1 means identical token sets, 0 means no shared tokens. Cosine similarity of two vectors is 1 when they point the same way and near 0 when they are unrelated. Those two numbers are the only similarity measures the lexical path uses.

Table 2 records the working constants that Listing 1 copies from `_common.py`. They are implemented and used in the demonstration. They will be frozen only after a labeled validation set for the formal experiment.

Table 2. Working constants.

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

*Figure 0.* Screenshot of Listing 1 in `paper/methodology_code.py`. Capture the banner and the constant block yourself.

## 2.4 Pipeline overview

On each user turn the skill walks a fixed pipeline. Theme nodes and the keyword table are state. Only the gate can refuse a fetch. A short chat can live with one main theme. A long coding session keeps several themes open, so candidates are ranked as a priority series P1–P3… rather than scored against a single label. That ranking is the operational form of Hypothesis No. 4 from the introduction.

```
User turn
    → theme tracker (F1)
    → priority series (F10)
    → keyword table (F2)
    → shift detector (F4)
    → relevance scorer (F5)
    → retrieval gate (F3): keep / skip / block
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

Table 1. Functions in the skill and the job each one does.

| ID | Name | Job in one sentence |
|---|---|---|
| F1 | Theme tracker | Attach the new utterance to an existing theme or open a new one. |
| F2 | Keyword table | Record user allow/block terms and report hits on each snippet. |
| F10 | Priority series | Rank live themes P1, P2, P3… and give each a share of the fetch budget. |
| F4 | Shift detector | Notice when the user’s goal has moved, then archive the old P1. |
| F5 | Relevance scorer | Score a snippet against live themes (lexical overlap or embeddings). |
| F3 | Retrieval gate | Apply keep / skip / block before the fetch. |
| F7 | Clarification | If the theme list is too weak, ask one question instead of fetching. |
| F8 | Memory split | Keep current themes in working memory; store abandoned ids in session memory. |
| F9 | Visual stream | Replay each decision as green, grey, or red text plus a lane. |
| F6 | Ledger | Write one JSONL record per candidate so metrics are sums, not guesses. |

## 2.5 Dialogue state: theme nodes and the priority series

A coding chat is not one topic. The user may start with login failures, mention JWT, then switch to button styling. Task-oriented dialogue-state trackers keep slot–value pairs for a booking or reservation dialogue and often put a deterministic check in front of any state mutation (Lin et al., 2026). A coding session needs something different: ranked themes such as authentication, tests, or UI that the user can pin, drop, or re-order. If the system only summarized the whole history once, the old goal and the new goal would be mixed. Incremental tracking keeps a small list of theme nodes that can be pinned, dropped, or replaced. That list is the "live representation of what the dialogue is about" required by the introduction, and it is the state that Hypothesis No. 1 and Hypothesis No. 4 both depend on.

On each user turn, `extract_theme_candidates` pulls quoted phrases, cue spans (for example `focus on`, `restyle`, `debug`), and file-like tokens. Each candidate is either attached to an existing active node or opened as a new node `tN`. Abandoned nodes and unpinned subtopics are ignored. The user can pin or drop a node. When the embedding scorer is on, attachment uses cosine similarity of theme vectors. Otherwise it uses the maximum of Jaccard overlap on content tokens and hashed character n-gram cosine. A path-like label (for example `src/auth/jwt.py`) attaches on a weak match—one overlapping token or similarity ≥ 0.12. A phrase needs two overlapping tokens or lexical overlap ≥ 0.5. Attachment updates `last_mention_turn` and `mention_count`; otherwise a new active node is appended. The critical function is `_attach_or_open` in `theme_tracker.py` (Listing 2).

![Listing 2. Theme attachment versus opening a new node.](figures/listing02_attach_or_open.png)

*Figure 1a.* Screenshot of Listing 2 in `paper/methodology_code.py` (`_attach_or_open`). Capture this yourself from the labeled file.

![F1 runtime: live theme pills](figures/f1_runtime.png)

*Figure 1b.* Replay dashboard after the demonstration: P1 "login button", P2 "login fails", abandoned JWT themes struck through.

One "main theme" is enough for a short chat. In a long session, authentication, tests, and UI can all stay open. If every fetch is scored only against a single label, secondary but still-useful files starve, or old and new topics compete in one bag. Hypothesis No. 4 in the introduction is exactly this claim: a priority series (P1–P3) should allocate fetch budget better than a single main-theme label. The ranker therefore assigns a fetch-budget share so P1 may spend more tokens than P3. Incoming candidates are tagged `• P1`, `• P2`, `• P3` and stay grey until the gate colors them.

The working rank score is

> score(*t*) = 0.4·recency + 0.3·user emphasis + 0.2·unfinished subtask + 0.1·allow-list hits − block penalty

Recency is `max(0, 1 − age/10)`, where age is turns since the theme was last mentioned. User emphasis is 1.0 if the user pinned the theme, otherwise `min(1, mention_count / 5)`. Unfinished subtask is 1 if the theme is still marked unfinished, else 0. Allow-list hits contribute up to 1.0 from allow terms in the theme label. The block penalty is 0.5 if the label hits the block list, else 0. Themes are sorted descending and labeled P1, P2, P3…. The first three budget shares are 0.50 / 0.30 / 0.20, renormalized when fewer than three themes are live. A requirement shift (Section 2.7) re-sorts the series instead of mixing the old goal with the new one. The function is `rank_themes` in `_common.py` (Listing 4). The incoming-fetch table is emitted by `theme_priority.incoming_table`.

![Listing 4. Priority series and budget shares.](figures/listing04_rank_themes.png)

*Figure 3a.* Screenshot of Listing 4 in `paper/methodology_code.py` (`rank_themes`). Capture this yourself from the labeled file.

![F10 runtime: incoming-fetch bullets](figures/f10_runtime.png)

*Figure 3b.* Incoming-fetch table: each row carries a P-rank bullet, then settles to keep / skip / block.

## 2.6 User control: the keyword allow/block table

Theme labels catch what the dialogue is about. They do not, by themselves, enforce a hard constraint such as "do not pull flask-login." The introduction’s second required feature is a way for the user to block unrelated material, and Hypothesis No. 5 needs the same list so a person can correct a wrong gate. Allow terms should raise a snippet’s score. Block terms should force a red decision.

Allow list, block list, and optional aliases are stored in `keywords.json` so a run can be repeated. Aliases rewrite the probe string before matching (`json web token` → `JWT`). A block hit forces "block" unless the user later unblocks from the stream. An allow hit raises the theme rank (Section 2.5) and the snippet score (Section 2.8). Phrase terms are substring matches; single tokens are bounded by word boundaries. Each hit records `kind`, `term`, `matched`, and character offsets. The human-in-the-loop surface is `keyword_table.py add --allow` / `--block`. The matcher used at gate time is shared (`keyword_hits` in `_common.py`, Listing 3).

![Listing 3. Allow/block span detector.](figures/listing03_keyword_hits.png)

*Figure 2a.* Screenshot of Listing 3 in `paper/methodology_code.py` (`keyword_hits`). Capture this yourself from the labeled file.

![F2 runtime: keyword pills](figures/f2_runtime.png)

*Figure 2b.* Demonstration table: allow JWT, login button, variant props; block flask-login, dashboard.

## 2.7 Requirement shift and archiving

Hypothesis No. 3 is about mid-task pivots: "Forget the token bug. Restyle the login button." If the old JWT files stay green in working memory, the agent will keep mixing the abandoned thread with the new request, which is the failure mode the introduction called context pollution under intent drift. Recent dialogue topic segmentation work shows how to mark a boundary in a transcript, either by deductive shift detection (Lee et al., 2025) or by modeling lexical and semantic discontinuities at utterance edges (Sun et al., 2026). A boundary in the chat is useful, but a boundary alone cannot block a file read. The method must archive the old P1 and turn those fragments red.

Two signals are combined. The first is an intent-change cue in the turn (`forget`, `instead`, `restyle`, `switch to`, `don't use`, `focus on`, and related phrases in `SHIFT_CUES`). The second is similarity to the current P1: embedding cosine, or, for the lexical scorer, the max of content-token Jaccard and n-gram cosine. A turn is far from P1 when that similarity is below 0.35. It is closer to a new label when the best new candidate exceeds P1 similarity by more than 0.08. A shift is detected if (cue and (far-from-P1 or closer-to-new)) or (far-from-P1 and closer-to-new).

On detection, `apply_shift` archives the old P1 cluster (`status=abandoned`), writes a `replaced_by` edge, moves those ids into session memory, and converts working-memory green fragments that belonged only to the old cluster into red ledger events. Blocked keywords stay blocked. Listing 5 copies `detect_shift` and `apply_shift` together so the screenshot shows both the test and the archive.

![Listing 5. Shift test and archive of the old P1.](figures/listing05_shift.png)

*Figure 4a.* Screenshot of Listing 5 in `paper/methodology_code.py` (`detect_shift` and `apply_shift`). Capture this yourself from the labeled file.

![F4 runtime: abandoned red lane](figures/f4_runtime.png)

*Figure 4b.* After "Forget the token bug. Restyle the login button…", JWT fragments and block-list hits sit in the red lane.

## 2.8 Relevance scoring: lexical baseline versus embeddings

The gate needs a number, not a vibe. The introduction is explicit that keyword matching alone would be ordinary software, and that the same candidates should be scored with embeddings and compared with lexical matching if the project is to sit in machine learning as well as systems work. That pair is the ablation factor for this step: if embeddings do not beat overlap on the later tasks, the paper should say so.

Lexical similarity is `max(content-token Jaccard, 0.5 · n-gram cosine)` against each live theme label. Embedding similarity is cosine of `sentence-transformers` `all-MiniLM-L6-v2` when that package loads. If it does not, the code falls back to hashed character trigrams in 256 dimensions—the same n-gram fallback the lexical path already uses. A high similarity on P3 still receives a smaller weight than a moderate similarity on P1, because budget should follow the priority series (Hypothesis No. 4 again).

The working snippet score is

> combined = min(1, 0.65·best_weighted_sim + 0.35·allow_boost)

`allow_boost` is 1 if the snippet hits the allow list, else 0. `best_weighted_sim` is `sim(theme) · ranked_weight(priority)` over the top five live themes. Rank weights on the snippet are 1.0 (P1), 0.6 (P2), 0.35 (P3), and 0.2 thereafter. The function is `score_snippet` in `_common.py` (Listing 6).

![Listing 6. Combined theme similarity and allow-list boost.](figures/listing06_score_snippet.png)

*Figure 5a.* Screenshot of Listing 6 in `paper/methodology_code.py` (`score_snippet`). Capture this yourself from the labeled file.

![F5 runtime: score versus tau](figures/f5_runtime.png)

*Figure 5b.* Demonstration table, lexical scorer, τ = 0.35: `verify_token()` and `Button.tsx` keep at 0.46; the long RFC dump and low-overlap tests skip; flask-login blocks.

## 2.9 The gate: "keep", "skip", "block"

Scoring without a decision does not save tokens. The introduction’s third required feature is a gate that actually refuses or trims low-value fetches, which is also the intervention behind Hypothesis No. 1. The policy is a threshold rule applied before the host agent reads the file. Default is "keep". The first matching rule wins.

Table 3. Gate policy and stream color.

| Decision | Stream color | When it fires |
|---|---|---|
| Block | Red | Block-list hit; chosen theme abandoned; snippet closer to an abandoned label (similarity ≥ 0.18 and ≥ live similarity); allow-list term that belongs only to an abandoned theme |
| Skip | Grey | Redundant with a kept fragment (Jaccard ≥ 0.85); longer than 1500 tokens; score < τ; remaining rank budget exceeded |
| Keep | Green | Score ≥ τ, not blocked, budget remaining for that rank |

τ is 0.35 (lexical) or 0.40 (embedding) until a labeled validation set freezes it. "Keep" appends the snippet to `working.green_fragments` and increments `budget_used` for that priority. This policy is conservative on purpose. A gate that fetches almost nothing will look efficient on tokens and then fail the coding task. Hypothesis No. 2 requires that success be reported next to savings; the method must not hide that risk. The function is `gate_candidate` in `relevance_gate.py` (Listing 7).

![Listing 7. Keep / skip / block policy.](figures/listing07_gate_candidate.png)

*Figure 6a.* Screenshot of Listing 7 in `paper/methodology_code.py` (`gate_candidate`). Capture this yourself from the labeled file.

![F3 runtime: decision mix](figures/f3_runtime.png)

*Figure 6b.* Illustrative mix on the demonstration (2 keep, 3 skip, 4 block). Not an ablation result.

## 2.10 Clarification when confidence is low

If the user says something too vague to rank a theme, fetching widely is the most expensive failure. The designed test is `best_conf < 0.28` or an empty ranked list. The agent must then ask one short question and must not retrieve. The question is fixed: "Which theme should stay P1 for the next fetches?"

There is a known gap in the current build. After `_attach_or_open` returns, `update_from_turn` floors a new node’s stored confidence at 0.4, which sits above the clarification threshold. In this version, clarification therefore fires when no theme is ranked (empty candidates after a vacuous turn), not yet on merely weak labels. The policy is implemented; the confidence floor is a limitation relative to the plan and is left unchanged here so the paper describes the code that actually runs. Listing 8 copies the floor and the clarify branch together.

![Listing 8. Confidence floor and the clarification gate.](figures/listing08_clarify.png)

*Figure 7a.* Screenshot of Listing 8 in `paper/methodology_code.py`. Capture this yourself from the labeled file.

![F7 runtime: clarify JSON](figures/f7_runtime.png)

*Figure 7b.* Empty-state `pipeline.py turn`: `clarify.ask = true`, `ranked = []`, confidence 0.0.

## 2.11 Working memory versus session memory

After a pivot, abandoned theme ids must leave the set the gate reads, or the gate will keep treating them as live. Agentic context-management work has begun to treat that split as a first-class action: keep a short working buffer and offload the rest to an external store the agent can query later (Li et al., 2026; Yu et al., 2026; Hu et al., 2026). Two stores in `memory.json` make the same split explicit for this skill, without training a new model.

Working memory is what the gate reads: current P1–P3 ids, green fragments still in context, and per-rank budget used. Session memory is the archive of abandoned theme ids. After a shift, Section 2.7 moves the old cluster out of `working.theme_ids` and into `session.abandoned_theme_ids`, and strips matching green fragments. Pinning an old theme can return it to the working set. The gate does not search session memory on its own. The schema is `empty_memory` in `_common.py` (Listing 9). No dedicated dashboard panel exists; Figure 8b is the memory file after the demonstration.

![Listing 9. Working versus session schema.](figures/listing09_empty_memory.png)

*Figure 8a.* Screenshot of Listing 9 in `paper/methodology_code.py` (`empty_memory`). Capture this yourself from the labeled file.

![F8 runtime: memory.json](figures/f8_runtime.png)

*Figure 8b.* After the demonstration: working keeps `Button.tsx` (160 tokens on P1); session holds abandoned JWT theme ids.

## 2.12 Visual stream and JSONL ledger

Hypothesis No. 5 asks whether a person can correct a wrong gate. That is possible only if keep / skip / block are visible, which is the introduction’s fourth required feature. The stream is provenance, not decoration: the same decision is written to JSONL and shown twice—color on the snippet and a lane—so the figure still reads in greyscale (Liu et al., 2026). Color the fragments, not the whole panel.

Table 4. Stream grammar.

| Color | Decision | Meaning | Typical cause |
|---|---|---|---|
| Green text | Keep | Fetched and used as helpful context | Score ≥ τ, not blocked |
| Grey text | Skip | Seen as a candidate, never fetched | Below threshold, redundant, too long |
| Red text | Block / abandon | Rejected or removed from working memory | Keyword block, or theme shift |

Candidates enter as grey moving text (incoming table), pass the gate, and settle into a lane. After a pivot, previously green items can turn red—that is the shift detector made visible. Every candidate is one JSONL event; `visualize_stream.py` injects the ledger into `templates/dashboard.html` (Listing 10). Paper figures of the stream are therefore replays of the log, not a separately drawn cartoon. A false red can be unblocked; a false green can be blocked. That loop is how the keyword table is meant to be edited during work.

![Listing 10. JSONL payload injected into the dashboard template.](figures/listing10_write_stream.png)

*Figure 9a.* Screenshot of Listing 10 in `paper/methodology_code.py` (`inject_payload` / `write_stream`). Capture this yourself from the labeled file.

![F9 runtime: three lanes](figures/f9_runtime.png)

*Figure 9b.* Grey unfetched / green helpful / red blocked-or-abandoned after the JWT → restyle demonstration.

Token savings must be a sum, not a story, or Hypothesis No. 1 cannot be tested. Each gated candidate appends one JSONL record: turn, snippet text, theme id and P-rank, score and τ, scorer name, decision, reason, color, tokens proposed versus kept, allow/block hits, and wall-clock microseconds converted to `latency_ms`. Dependent variables for the later experiment—tokens proposed versus kept, keep/skip/block counts, latency—are aggregates over this ledger. Listing 11 copies the event dict and the `metrics` sum.

![Listing 11. Per-candidate ledger record and aggregate metrics.](figures/listing11_ledger.png)

*Figure 10a.* Screenshot of Listing 11 in `paper/methodology_code.py`. Capture this yourself from the labeled file.

![F6 runtime: token funnel](figures/f6_runtime.png)

*Figure 10b.* Demonstration ledger cards and kept-versus-discarded bar. Counts illustrate the logger; they are not H1 results.

## 2.13 Implementation and reproducibility

`SKILL.md` tells the host coding agent (Cursor) to run `pipeline.py turn` on each user utterance and `pipeline.py fetch` before every repository or web read, and to obey "keep" / "skip" / "block". The scoring rules above are not restated as a prompt for the model to interpret.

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

The labeled source for every code figure in this section is [methodology_code.py](methodology_code.py), regenerated with `python paper/scripts/build_code_listings.py` so the listings cannot drift from the live skill. Runtime dashboard panels can be recaptured with `python scripts/pipeline.py gui` after `python scripts/pipeline.py demo` from the skill folder. `paper/scripts/render_methodology_figures.py` still screenshots those dashboard panels; it no longer draws code as an image.

Table 5. Capture checklist for the code listings. Screenshot each LISTING banner plus the code beneath it, and save the PNG under the path in the last column.

| Listing | Section | Source | Save as |
|---|---|---|---|
| 1 | 2.3 | `_common.py` constants | `figures/listing01_constants.png` |
| 2 | 2.5 | `theme_tracker._attach_or_open` | `figures/listing02_attach_or_open.png` |
| 3 | 2.6 | `_common.keyword_hits` | `figures/listing03_keyword_hits.png` |
| 4 | 2.5 | `_common.rank_themes` | `figures/listing04_rank_themes.png` |
| 5 | 2.7 | `_common.detect_shift` + `theme_tracker.apply_shift` | `figures/listing05_shift.png` |
| 6 | 2.8 | `_common.score_snippet` | `figures/listing06_score_snippet.png` |
| 7 | 2.9 | `relevance_gate.gate_candidate` | `figures/listing07_gate_candidate.png` |
| 8 | 2.10 | `update_from_turn` floor + clarify | `figures/listing08_clarify.png` |
| 9 | 2.11 | `_common.empty_memory` | `figures/listing09_empty_memory.png` |
| 10 | 2.12 | `inject_payload` / `write_stream` | `figures/listing10_write_stream.png` |
| 11 | 2.12 | ledger event + `metrics` | `figures/listing11_ledger.png` |

## 2.14 Scope and limitations of the current method

This section specifies how the filter works, not whether it wins on tokens and success. The limits should be read with the later experiment. Thresholds are working values, not yet fit on a labeled validation set. Clarification is incomplete relative to the design: it currently fires on an empty theme list, not on weak but non-empty labels, because new nodes are stored with confidence 0.4. The JWT → restyle run is a fixture used to explain figures; it is not evidence for H1–H5. The skill is a Cursor-hosted Python program. I do not train a new language model and I do not replace the host agent, which is the same scope the introduction already stated. The main scientific risk is the one Hypothesis No. 2 is there to catch: a strict gate can save tokens by fetching too little and then failing the task. Any claim of efficiency must sit beside a measure of task success.

The evaluation protocol—matched transcripts, conditions C0–C4, tokens and task success—is specified with the experiment.

References for this section are in [references.md](references.md).
