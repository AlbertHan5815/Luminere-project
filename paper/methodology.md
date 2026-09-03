# Methodology

*Draft for the Lumiere Research Scholar Program. Pasteable into the paper; describes the implemented skill, not a formal ablation. Working thresholds and rank weights are not frozen. Reference window: 2025–2026 (agent-era literature). Runtime figures are from the paper-pivot fixture (JWT login → restyle the login button), not experiment results.*

---

Dialogue-state gating is a **retrieval gate**, not a prompt. After each user turn, and again before every candidate file read, search, or doc fetch, a Cursor-hosted Python skill updates a live dialogue state and returns a three-way decision—**keep**, **skip**, or **block**—as JSON. The host agent is instructed only *when* to run the scripts; it does not score relevance in natural language (Mei et al., 2025; Liu et al., 2026). That split is the method: theme state and keyword constraints are **steerable**, the gate is the **intervention** that can refuse a tool call, and a color-coded stream is the **inspectable trace** (Chang et al., 2025; Yu et al., 2026).

Scoring, ranking, and logging live under `.cursor/skills/dialogue-state-gating/scripts/`. The public CLI is `pipeline.py turn` (consume a user utterance) and `pipeline.py fetch` (gate one candidate). Source crops below are the live files; runtime panels are screenshots of the JSONL replay dashboard from the same pivot fixture used in the introduction, unless a function has no dashboard panel (F7, F8).

## System overview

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

Theme nodes and the keyword table are **state**. The gate is the only step that can save tokens, because skip and block never fetch. Tracking without a gate does not change context size. A single “main theme” is enough for a short chat (F1); a long coding session keeps several themes open, so incoming candidates are ranked as a **priority series** P1–P3… (F10) rather than filtered against one label.

| ID | Function | Critical Python symbol |
|---|---|---|
| **F1** | Incremental theme graph | `theme_tracker._attach_or_open` |
| **F2** | Keyword allow / block hits | `_common.keyword_hits` |
| **F10** | Rank P1…Pn and budget share | `_common.rank_themes` |
| **F4** | Requirement-shift detector | `_common.detect_shift` |
| **F5** | Lexical vs embedding score | `_common.score_snippet` |
| **F3** | Keep / skip / block before fetch | `relevance_gate.gate_candidate` |
| **F7** | Low-confidence clarification | `theme_tracker.update_from_turn` (clarify branch) |
| **F8** | Working vs session memory | `_common.empty_memory` |
| **F9** | Green / grey / red replay | `visualize_stream.inject_payload` / `write_stream` |
| **F6** | Token and latency ledger | `gate_candidate` event record + `relevance_gate.metrics` |

Working constants (not frozen for the formal experiment): rank weights 0.4 / 0.3 / 0.2 / 0.1; block penalty 0.5; τ = 0.35 lexical, 0.40 embedding; `clarify_tau` = 0.28; fetch budget 4000 tokens with shares 0.50 / 0.30 / 0.20 for P1–P3; skip if a snippet exceeds 1500 tokens; redundant if Jaccard ≥ 0.85 against a kept fragment.

## Theme tracking (F1)

**Technique.** Incremental dialogue-state tracking, not a one-shot summary of the chat. On each user turn, `extract_theme_candidates` pulls quoted phrases, cue spans (`focus on`, `restyle`, `debug`, …), and file-like tokens. Each candidate is either **attached** to an existing active theme node or **opened** as a new node. Abandoned nodes and unpinned subtopics are ignored. The user can `pin` or `drop` a node; a Mermaid diagram of nodes and `subtopic_of` / `replaced_by` edges is optional.

**Critical code.** `theme_tracker._attach_or_open` (`.cursor/skills/dialogue-state-gating/scripts/theme_tracker.py`, lines 25–76). Similarity is embedding cosine when `--scorer embedding`, otherwise the max of lexical Jaccard on content tokens and hashed character n-gram cosine. A path-like label attaches on a weak match (one overlapping token or similarity ≥ 0.12); a phrase needs two overlapping tokens or lexical overlap ≥ 0.5. Attachment updates `last_mention_turn` and `mention_count`; otherwise a new `tN` node is appended with `status=active`.

![F1 source: _attach_or_open](figures/f1_code.png)

*Figure 1a.* Theme attachment vs. opening a new node (`_attach_or_open`).

![F1 runtime: live theme pills](figures/f1_runtime.png)

*Figure 1b.* Replay dashboard after the pivot fixture: P1 **login button**, P2 **login fails**, abandoned JWT themes struck through.

## Keyword table (F2)

**Technique.** A user-editable allow list, block list, and optional aliases, stored as `keywords.json` so runs are reproducible. Aliases rewrite the probe string before matching (`json web token` → `JWT`). Block hits force **block** unless the user later unblocks from the stream. Allow hits raise the theme rank (F10) and the snippet score (F5). The CLI (`keyword_table.py add --allow` / `--block`) is the human-in-the-loop edit surface; the matcher used at gate time is shared.

**Critical code.** `_common.keyword_hits` (`.cursor/skills/dialogue-state-gating/scripts/_common.py`, lines 221–248). Phrase terms are substring matches; single tokens are bounded by word boundaries. Each hit records `kind`, `term`, `matched`, and character offsets.

![F2 source: keyword_hits](figures/f2_code.png)

*Figure 2a.* Allow/block span detector (`keyword_hits`).

![F2 runtime: keyword pills](figures/f2_runtime.png)

*Figure 2b.* Fixture table: allow JWT, login button, variant props; block flask-login, dashboard.

## Priority series for long dialogues (F10)

**Technique.** F1 is one main theme. Long coding sessions keep several themes live, so F10 ranks active nodes and assigns a fetch-budget share. Incoming candidates are tagged with the parent rank (`• P1`, `• P2`, `• P3`) and stay grey until F3 colors them. `theme_priority.incoming_table` emits that bulleted table; the score that orders it is `rank_themes`.

**Working rank score**

> score(*t*) = 0.4·recency + 0.3·user emphasis + 0.2·unfinished subtask + 0.1·allow-list hits − block penalty

- **Recency:** `max(0, 1 − age/10)`, where age is turns since `last_mention_turn`.
- **User emphasis:** 1.0 if pinned, otherwise `min(1, mention_count / 5)`.
- **Unfinished subtask:** 1 if `unfinished` is true, else 0.
- **Allow-list hits:** up to 1.0 from allow terms in the theme label.
- **Block penalty:** 0.5 if the label hits the block list, else 0.

Sort descending, assign `P1`, `P2`, `P3`…. The first three shares are 0.50 / 0.30 / 0.20, renormalized when fewer than three themes are live. A requirement shift (F4) re-sorts the series instead of mixing old and new topics in one bag.

**Critical code.** `_common.rank_themes` (lines 435–472).

![F10 source: rank_themes](figures/f10_code.png)

*Figure 3a.* Priority series and budget shares (`rank_themes`).

![F10 runtime: incoming-fetch bullets](figures/f10_runtime.png)

*Figure 3b.* Incoming-fetch table: each row carries a P-rank bullet, then settles to keep / skip / block.

## Requirement-shift detection (F4)

**Technique.** Topic-boundary ideas (a drop in similarity to the current P1, plus an optional intent-change cue) decide when the user’s requirement has moved. Cues include `forget`, `instead`, `restyle`, `switch to`, `don't use`, `focus on`, and related phrases (`SHIFT_CUES`). Similarity to P1 is embedding cosine or, for the lexical scorer, the max of content-token Jaccard and n-gram cosine. A turn is “far from P1” when that similarity is below 0.35 (`SHIFT_COSINE`). It is “closer to a new label” when the best new candidate exceeds P1 similarity by more than 0.08.

**Decision.** A shift is detected if (cue and (far-from-P1 or closer-to-new)) or (far-from-P1 and closer-to-new). On detection, `apply_shift` archives the old P1 cluster (`status=abandoned`), writes a `replaced_by` edge, moves those ids into session memory, and turns working-memory green fragments that belonged only to the old cluster into red ledger events. Blocked keywords stay blocked.

**Critical code.** `_common.detect_shift` (lines 475–510). The archive side effect is `theme_tracker.apply_shift`.

![F4 source: detect_shift](figures/f4_code.png)

*Figure 4a.* Shift test: cue, cosine/overlap drop vs P1, closer-to-new (`detect_shift`).

![F4 runtime: abandoned red lane](figures/f4_runtime.png)

*Figure 4b.* After “Forget the token bug. Restyle the login button…”, JWT fragments and block-list hits sit in the red lane.

## Relevance scoring (F5)

**Technique.** The same tasks can be scored with a **lexical** baseline or an **embedding** scorer (the ML-facing ablation factor). Lexical similarity is `max(content-token Jaccard, 0.5 · n-gram cosine)` against each live theme label. Embedding similarity is cosine of `sentence-transformers` `all-MiniLM-L6-v2` when that package loads; otherwise hashed character trigrams in 256 dimensions—the same fallback the lexical path already uses for n-grams. A high similarity on P3 still receives a smaller weight than a moderate similarity on P1.

**Working snippet score**

> combined = min(1, 0.65·best_weighted_sim + 0.35·allow_boost)

where `allow_boost` is 1 if the snippet hits the allow list else 0, and `best_weighted_sim` is `sim(theme) · ranked_weight(priority)` over the top five live themes. Rank weights are 1.0 (P1), 0.6 (P2), 0.35 (P3), 0.2 thereafter.

**Critical code.** `_common.score_snippet` (lines 320–364).

![F5 source: score_snippet](figures/f5_code.png)

*Figure 5a.* Combined theme similarity and allow-list boost (`score_snippet`).

![F5 runtime: score versus tau](figures/f5_runtime.png)

*Figure 5b.* Fixture table, lexical scorer, τ = 0.35: `verify_token()` and `Button.tsx` keep at 0.46; long RFC dump and low-overlap tests skip; flask-login blocks.

## Retrieval gate (F3)

**Technique.** A threshold policy on the F5 score, then a three-way decision. Default is keep. The first matching rule wins:

| Decision | Stream color | When |
|---|---|---|
| **Block** | Red | Block-list hit; chosen theme abandoned; snippet closer to an abandoned label (similarity ≥ 0.18 and ≥ live similarity); allow-list term that belongs only to an abandoned theme |
| **Skip** | Grey | Redundant with a kept fragment (Jaccard ≥ 0.85); longer than 1500 tokens; score < τ; remaining rank budget exceeded |
| **Keep** | Green | Score ≥ τ, not blocked, budget remaining for that rank |

τ is 0.35 (lexical) or 0.40 (embedding) until a labeled validation set freezes it. Keep appends the snippet to `working.green_fragments` and increments `budget_used` for that priority.

**Critical code.** `relevance_gate.gate_candidate` decision chain (`.cursor/skills/dialogue-state-gating/scripts/relevance_gate.py`, lines 51–120).

![F3 source: gate_candidate](figures/f3_code.png)

*Figure 6a.* Keep / skip / block policy (`gate_candidate`).

![F3 runtime: decision mix](figures/f3_runtime.png)

*Figure 6b.* Illustrative mix on the pivot fixture (2 keep, 3 skip, 4 block). Not an ablation result.

## Low-confidence clarification (F7)

**Technique.** If the live theme series is too weak to justify a fetch, the turn returns one short question and the agent must not retrieve. The designed test is `best_conf < clarify_tau` (working value 0.28) **or** an empty ranked list. The question is fixed: “Which theme should stay P1 for the next fetches?”

**v1 limitation.** `_attach_or_open` floors a new node’s stored confidence at 0.4, which sits above `clarify_tau`. In the current build, F7 therefore fires when **no theme is ranked** (empty candidates after a vacuous turn), not yet on merely weak labels. The policy is implemented; the confidence floor is a known gap relative to the plan and is left unchanged here.

**Critical code.** `theme_tracker.update_from_turn` clarify branch (lines 192–204).

![F7 source: clarify branch](figures/f7_code.png)

*Figure 7a.* Clarification gate inside `update_from_turn`.

![F7 runtime: clarify JSON](figures/f7_runtime.png)

*Figure 7b.* Empty-state `pipeline.py turn`: `clarify.ask = true`, `ranked = []`, confidence 0.0. No dashboard panel exists for F7, so this is the turn JSON.

## Working memory vs session memory (F8)

**Technique.** Two stores, both in `memory.json`. The **gate reads working memory**: current P1–P3 ids, green fragments still in context, and per-rank budget used. **Session memory** holds abandoned theme ids. After a shift, F4 moves the old cluster out of `working.theme_ids` and into `session.abandoned_theme_ids`, and strips matching green fragments. Pinning an old theme can return it to the working set; the gate does not search session memory on its own (Yu et al., 2026; Hu et al., 2026).

**Critical code.** `_common.empty_memory` (lines 134–151) is the schema; `apply_shift` and `gate_candidate` are the readers/writers.

![F8 source: empty_memory](figures/f8_code.png)

*Figure 8a.* Working vs session schema (`empty_memory`).

![F8 runtime: memory.json](figures/f8_runtime.png)

*Figure 8b.* After the pivot: working keeps `Button.tsx` (160 tokens on P1); session holds abandoned JWT theme ids. No dedicated dashboard panel; this is the memory file.

## Visual encoding (F9)

**Technique.** Visual provenance for the gate: encode each decision **twice**—color on the snippet text, and a lane—so the figure still reads in greyscale (Liu et al., 2026). Color the fragments, not the panel.

| Color | Decision | Meaning | Typical cause |
|---|---|---|---|
| **Green text** | Keep | Fetched and used as helpful context | Score ≥ τ, not blocked |
| **Grey text** | Skip | Seen as a candidate, never fetched | Below threshold, redundant, too long |
| **Red text** | Block / abandon | Rejected or removed from working memory | Keyword block, or theme shift |

Candidates enter as grey moving text (incoming table), pass F3, and settle into keep / skip / block. After a pivot, previously green items can turn red—that is F4 made visible. Every candidate is one JSONL event; `visualize_stream.py` injects the ledger into `templates/dashboard.html`. Thesis figures are therefore replays of the log, not a separately drawn cartoon.

**Critical code.** `visualize_stream.inject_payload` and `write_stream` (`.cursor/skills/dialogue-state-gating/scripts/visualize_stream.py`, lines 65–84).

![F9 source: write_stream](figures/f9_code.png)

*Figure 9a.* JSONL payload injected into the dashboard template.

![F9 runtime: three lanes](figures/f9_runtime.png)

*Figure 9b.* Grey unfetched / green helpful / red blocked-or-abandoned after the JWT → restyle fixture.

## Logging (F6)

**Technique.** Each gated candidate appends one JSONL record: turn, snippet text, theme id and P-rank, score and τ, scorer name, decision, reason, color, tokens proposed vs kept, allow/block hits, and wall-clock microseconds converted to `latency_ms`. Dependent variables for the later experiment—tokens proposed vs kept, keep/skip/block counts, latency—are sums over this ledger, not estimates from the prompt.

**Critical code.** The event dict in `gate_candidate` (lines 135–161) and `relevance_gate.metrics` (lines 164–183).

![F6 source: ledger record and metrics](figures/f6_code.png)

*Figure 10a.* Per-candidate ledger record and aggregate metrics.

![F6 runtime: token funnel](figures/f6_runtime.png)

*Figure 10b.* Fixture ledger cards and kept-vs-discarded bar. Counts illustrate the logger; they are not H1 results.

## Python skill architecture

`SKILL.md` tells the host agent to run `pipeline.py turn` on each user utterance and `pipeline.py fetch` before every repository or web read, and to obey `keep` / `skip` / `block`. The method is not reimplemented in the prompt.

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

Figures in this section can be regenerated from the live skill with `python paper/scripts/render_methodology_figures.py` (Pygments source crops; Playwright screenshots of the dashboard, with a Pillow fallback).

## Relation to adjacent methods

Task-oriented dialogue-state tracking supplies the idea of a persistent, user-correctable belief over what the conversation is about, but coding sessions need ranked **themes** rather than slot–value frames. Topic segmentation motivates F4; a boundary alone does not refuse a file read. RAG filters such as MAIN-RAG drop irrelevant passages before generation (Chang et al., 2025); agentic memory learns when to retrieve or summarize stores (Yu et al., 2026; Hu et al., 2026). Those systems optimize query–passage or memory–query relevance. They are not a persistent, keyword-steerable attention filter over a multi-theme *coding* dialogue, and they do not expose keep / skip / block to the developer before a fetch inflates context. Trajectory compression after the fact shortens an already-grown window (Liu et al., 2026); F3 aims to stop the off-theme call at the gate. F9 is provenance: the same decision is written to JSONL and shown as color plus lane so a false red can be unblocked and a false green blocked.

The evaluation protocol—matched transcripts, conditions C0–C4, tokens **and** task success—is specified with the experiment, not here.

---

## References

Chang, C.-Y., Jiang, Z., Rakesh, V., Pan, M., Yeh, C.-C. M., Wang, G., Hu, M., Xu, Z., Zheng, Y., Das, M., & Zou, N. (2025). MAIN-RAG: Multi-agent filtering retrieval-augmented generation. In *Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)* (pp. 2607–2622). Association for Computational Linguistics. https://doi.org/10.18653/v1/2025.acl-long.131

Hu, Z., Zhu, Q., Zhao, R., Liang, D., Yan, H., He, Y., & Gui, L. (2026). *Beyond RAG for agent memory: Retrieval by decoupling and aggregation*. arXiv. https://doi.org/10.48550/arXiv.2602.02007

Liu, S., Jiang, B., Yang, J., Li, Y., Guo, J., Liu, X., & Dai, B. (2026). Context as a tool: Context management for long-horizon SWE-agents. In *Findings of the Association for Computational Linguistics: ACL 2026* (pp. 20604–20617). Association for Computational Linguistics. https://doi.org/10.18653/v1/2026.findings-acl.1032

Mei, L., Yao, J., Ge, Y., Wang, Y., Bi, B., Cai, Y., Liu, J., Li, M., Li, Z.-Z., Zhang, D., Zhou, C., Mao, J., Xia, T., Guo, J., & Liu, S. (2025). *A survey of context engineering for large language models*. arXiv. https://doi.org/10.48550/arXiv.2507.13334

Yu, Y., Yao, L., Xie, Y., Tan, Q., Feng, J., Li, Y., & Wu, L. (2026). Agentic memory: Learning unified long-term and short-term memory management for large language model agents. In *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)* (pp. 21457–21483). Association for Computational Linguistics. https://doi.org/10.18653/v1/2026.acl-long.981
