# Dialogue-State Gating for Coding Agents

**Undergraduate research plan book**  
**Field:** computer science — machine learning / applied AI for developer tools  
**Artifact:** a Python agent skill plus a controlled experiment  
**Last updated:** 1 September 2026

This document is the program plan. Keep **Introduction** and **Methodology** stable unless the research question changes. Update **Experiment and development** whenever implementation or evaluation design changes. Record day-to-day progress in [`DEVELOPMENT_DIARY.md`](DEVELOPMENT_DIARY.md), not here.

---

## How to use this book

| Part | Role | Update frequency |
|---|---|---|
| Introduction | Why the idea exists and how it helps real development | Rarely |
| Methodology | Techniques, functions F1–F10, scoring, visual encoding | When the method changes |
| Experiment and development | How the skill and evaluation will be built | Often |
| Development diary | Dated log of decisions and work done | Every working session |

**Working titles**

1. User-steerable dialogue-state filtering to reduce irrelevant retrieval in LLM coding agents
2. Theme tracking and keyword gating for token-efficient developer assistants
3. Detecting requirement shift in agent conversations and pruning stale context

**Research question**

Can a user-steerable dialogue state — a **priority series of big themes**, plus **keyword allow/block lists** — reduce irrelevant tool calls and token use in an LLM coding agent **without lowering task success**, and can a **color-coded fetch stream** make those decisions inspectable?

---

## 1. Introduction

### 1.1 Why this idea

Developers now work with AI coding agents that search files, fetch docs, and call tools while a task is still changing. A frequent failure is not that the model “cannot change,” but that **the conversation state is not steered**. The user’s goal moves; the agent keeps retrieving and repeating content that belonged to an earlier goal.

That shows up as:

- extra file reads and web fetches that are off-theme
- long, redundant dumps stuffed into context
- slow replies and wasted tokens
- answers that mix an old debugging thread with a new implementation request

The original observation was a **misconception of AI**: people expect the assistant to follow a shifting requirement the way a teammate would. The scientific claim is narrower and measurable. Coding agents **over-retrieve** because they lack a persistent, user-editable attention filter over the dialogue. This project names that problem **context pollution under intent drift**.

A keyword table or a prompt that says “stay on topic” is not enough. The method needs:

1. a live representation of **what the dialogue is about**
2. a way for the user to **block** unrelated material
3. a **gate** that actually refuses or trims low-value fetches
4. a **visible trace** of those decisions, so the user can correct them

That combination is the skill. The paper is theory (this problem, related work, the scoring and gating method) plus an experiment (the Python skill, ablation, token and success numbers).

### 1.2 What goes wrong in real development

A typical session is not one question. It is a long dialogue:

1. “Find why login fails.” The agent searches auth code, JWT docs, old tutorials.
2. The developer adds a constraint: “Do not use flask-login.” The agent still pulls flask-login pages.
3. The developer pivots: “Forget the token bug. Restyle the login button.” The agent still has JWT files and RFCs in working memory.

Each of those turns is a **requirement change**. Without dialogue state, the agent treats history as a bag of words. Tool calls stay cheap to propose and expensive to run. The developer pays in time, tokens, and noise.

**Long dialogues make this worse.** Several themes stay open at once (auth, tests, UI, a blocked library). A single “main theme” cannot describe that. Incoming fetches need to be **ranked**, not only filtered.

### 1.3 How the skill is meant to help

In a real coding session the skill should sit between “the user just said something” and “the agent fetches more context.”

**What the developer sees**

- A short list of **big themes**, ranked `P1`, `P2`, `P3…`
- An **incoming-fetch table**: each candidate is a bullet tagged with that priority
- After the gate: **green** text that was kept as helpful, **grey** text that was never fetched, **red** text that was blocked or abandoned
- A keyword table they can edit: allow useful terms, block noise

**What that changes in the workflow**

| Without the skill | With the skill |
|---|---|
| Agent fetches broadly after every turn | Agent scores candidates against the live theme series and keyword table |
| Old topic stays in context after a pivot | Shift detector archives the old P1; those fragments turn red |
| User cannot see why a fetch happened | Stream replay shows keep / skip / block with a reason |
| Token waste is invisible | Ledger records tokens proposed vs kept |
| Blocking “unrelated stuff” is only a hope | Blocked keywords are applied before the fetch |

The visualization is not decoration. A wrong red item can be unblocked; a noisy green item can be blocked. That is how the keyword table is edited during work.

### 1.4 Hypotheses

**H1 (efficiency).** Full gating (themes + keywords + gate) reduces tokens and irrelevant fetches versus a vanilla agent on the same tasks.

**H2 (utility).** Task success does not fall. A conservative gate that fetches less and then fails the task is not a win.

**H3 (shift).** After a mid-task pivot, the full system drops stale fragments (red / abandoned) faster than baseline.

**H4 (long dialogue).** A priority series (`P1`–`P3`) allocates fetch budget better than a single main-theme label.

**H5 (inspectability).** When the live stream is shown, users can correct gate errors (unblock a false red, block a false green).

### 1.5 Scope

**In scope**

- Python agent skill (Cursor skill: `SKILL.md` + scripts)
- Dialogue-state tracking, keyword allow/block, theme ranking, relevance gate
- Visual stream: moving / settling text, three-color grammar, bulleted incoming table
- Controlled ablation on scripted developer tasks

**Out of scope (for this undergraduate program)**

- Training a large new language model from scratch
- Replacing the host coding agent
- Claiming a general theory of “AI misconception”

**Machine-learning bar.** Keyword matching alone is software engineering. To sit in ML, relevance is scored with **embeddings** (or a small classifier) and compared with lexical matching in an ablation.

### 1.6 Paper shape

| Part | Chapters | What a reviewer looks for |
|---|---|---|
| Theory | Introduction, related work, methodology | Clear RQ, dialogue state + RAG filtering, a scoring function, visual encoding of the gate |
| Experiment | System, protocol, results | Python skill, stream figures, ablation, tokens **and** success |
| Conclusion | RQ answer, H1–H5, limits, next work | Honest misses; do not claim H4/H5; no retune on the test corpus |

---

## 2. Methodology

### 2.1 System overview

The skill is a **dialogue-state gate** in front of retrieval and tool use.

```
User turn
    → theme tracker (F1)
    → priority series (F10)
    → keyword table (F2)
    → shift detector (F4)
    → relevance scorer (F5)
    → retrieval gate (F3): keep / skip / block
    → text stream (F9) + JSONL ledger (F6)
```

Theme and keywords are **state**. The gate is the **intervention** that saves tokens. The stream is the **visible trace**. Tracking without a gate does not save tokens.

### 2.2 Function catalog

#### Original requirements (kept)

| ID | Function | Role |
|---|---|---|
| **F1** | Track the main theme of the dialogue; optional diagram | Dialogue-state representation. User can pin, split, or drop a theme node. Enough for short chats. |
| **F2** | Track keywords; user can block unrelated keywords in a table | Human-in-the-loop filter. Store as JSON/CSV so runs are reproducible. |
| — | Entire skill is **Python-based** | Scoring and logging live in scripts. `SKILL.md` only says *when* to run them. |

#### Functions added for the paper

| ID | Function | Priority |
|---|---|---|
| **F3** | Relevance gate before every fetch / tool call | Must have |
| **F4** | Requirement-shift detector | Must have |
| **F5** | Lexical vs embedding ablation | Must have if claiming ML |
| **F6** | Token and latency ledger | Strong |
| **F7** | Low-confidence clarification | Strong |
| **F8** | Working memory vs session memory | Optional |
| **F9** | Moving-text retrieval stream (green / grey / red) | Must have (visual) |
| **F10** | Priority series of big themes + incoming-fetch bullets | Must have (long dialogue) |

### 2.3 Theme tracking (F1)

**Technique.** Incremental dialogue-state tracking, not a one-shot summary.

On each user turn:

1. Extract candidate theme phrases from the new turn (and optionally from the last assistant plan).
2. Embed them (same encoder as F5) or, as a weak baseline, match keywords.
3. Attach each candidate to an existing theme node or open a new node.
4. Emit a small graph: nodes = themes, edges = “subtopic of” / “replaced by”.

The diagram is steerable. If the user cannot pin or drop a node, F1 is only a log.

### 2.4 Keyword table (F2)

**Technique.** User-editable allow list, block list, and optional aliases.

Storage example (`keywords.json`):

```json
{
  "allow": ["JWT", "login button", "variant props"],
  "block": ["flask-login", "dashboard"],
  "aliases": { "json web token": "JWT" }
}
```

On each candidate snippet, the script returns hit spans. Block hits force **block** unless the user later unblocks from the stream. Allow hits raise the theme score (F10) and the relevance score (F5).

### 2.5 Priority series for long dialogues (F10)

**Technique.** Ranked topic list with a fetch-budget share. This extends F1: short chat → one main theme; long chat → `P1`, `P2`, `P3…`.

**Rank score (working formula)**

\[
\text{score}(t) = 0.4\cdot\text{recency} + 0.3\cdot\text{user emphasis} + 0.2\cdot\text{unfinished subtask} + 0.1\cdot\text{allow-list hits} - \text{block penalty}
\]

- **Recency:** how recently the theme was mentioned or pinned  
- **User emphasis:** pins, repeats, explicit “focus on X”  
- **Unfinished subtask:** still-open TODO linked to that theme  
- **Allow-list hits:** keywords the user marked useful  
- **Block penalty:** blocked keywords attached to that theme  

Sort descending, assign `P1`, `P2`, `P3…`. Remaining **fetch budget** follows the series (largest share to P1). A requirement shift (F4) re-sorts the series instead of mixing old and new topics.

**Incoming-fetch table.** Each candidate row is a bullet tagged with the parent theme’s rank, then sorted by rank:

| Bullet | Theme | Incoming snippet |
|---|---|---|
| • P1 | JWT login | `src/auth/jwt.py — verify_token()` |
| • P2 | Login tests | `tests/test_login.py — expired token` |
| • P3 | External docs | `RFC 7519 full spec dump` |

While in flight, snippet text stays **grey**. After the gate it keeps the three-color grammar.

### 2.6 Requirement-shift detection (F4)

**Technique.** Topic-shift / segmentation over turns (embedding cosine drop, or a small intent-change classifier). TextTiling-style ideas apply: a boundary when the new turn is closer to a new cluster than to the current P1.

On a detected shift:

1. Archive the old P1 (status: abandoned).
2. Promote the new theme to P1.
3. Fragments that belonged only to the old theme become **red** in the stream.
4. Keyword emphasis can be re-weighted; blocked terms remain blocked.

This is the operational form of “the user’s requirement changes at any time.”

### 2.7 Relevance scoring (F5)

**Technique.** Compare three scorers on the **same** tasks (ablation).

| Scorer | Method |
|---|---|
| Lexical | Keyword / overlap with theme labels and allow list |
| Embedding | Sentence embedding of snippet vs P1 (and optionally P2) theme vector; cosine similarity |
| Optional classifier | Tiny model (logistic regression or linear SVM) on `[cos(P1), cos(P2), block_hit, allow_hit, length]` |

Default encoder for the undergraduate build: a small sentence-transformer (or the host model’s embeddings if scripts cannot download models). Document the choice in the diary when it is fixed.

Snippet score is combined with F10 rank: a high cosine on P3 still gets a smaller fetch budget than a moderate cosine on P1.

### 2.8 Retrieval gate (F3) and clarification (F7)

**Technique.** Threshold policy on the score, then a three-way decision.

| Decision | When | Stream color |
|---|---|---|
| **Keep** | Score ≥ τ, not blocked, budget remaining for that rank | Green |
| **Skip** | Score < τ, redundant, or too long; not fetched | Grey |
| **Block** | Block-list hit, or abandoned after a shift | Red |

τ can be set on a small validation set of labeled snippets, then frozen for the experiment.

**F7.** If theme confidence is below a second threshold, ask **one** short clarification instead of fetching. That cuts the worst wasted retrievals on underspecified asks.

### 2.9 Working memory vs session memory (F8)

**Technique.** Two stores, optional for v1.

- **Working memory:** current P1–P3, active keyword table, fragments still green  
- **Session memory:** archived themes, abandoned (red) items, older turns  

The gate reads working memory. Session memory is available if the user pins an old theme back to P1.

### 2.10 Visual encoding (F9)

**Technique.** Visual analytics / provenance for information retrieval. Encode decision **twice**: color on the text, and a lane (so the figure still reads in greyscale). Color the fragments, not the whole panel.

| Color | Decision | Meaning | Typical cause |
|---|---|---|---|
| **Green text** | Keep | Fetched and used as helpful context | Score ≥ τ, not blocked |
| **Grey text** | Skip | Seen as a candidate, never fetched | Below threshold, redundant, too long |
| **Red text** | Block / abandon | Rejected and removed from working memory | User keyword block, or theme shift |

**Motion.** Candidates enter as grey moving text (incoming table). They pass the gate and settle into the keep / skip / block lane. After a pivot, previously green items can turn red. That is F4 made visible.

**Replay, not only live view.** Every candidate is one JSONL event. `visualize_stream.py` replays the log as HTML/SVG. Thesis figures then match the log. Live watching during a chat is optional; C4 in the experiment tests whether users correct the stream.

Illustrative paper scenario: JWT login → restyle the login button. Old auth snippets turn red; `Button.tsx` enters as P1 green.

### 2.11 Logging (F6)

Each candidate writes one JSONL record, for example:

```json
{
  "t": 4,
  "text": "flask-login session-cookie tutorial",
  "theme_id": "docs",
  "priority": 3,
  "score": 0.18,
  "decision": "block",
  "reason": "blocked keyword: flask-login",
  "tokens_proposed": 1200,
  "tokens_kept": 0
}
```

Dependent variables are computed from this ledger: tokens proposed vs kept, skip/block/keep counts, wall-clock time.

### 2.12 Python skill architecture

Cursor skill layout (planned):

```
.cursor/skills/dialogue-state-gating/
  SKILL.md
  scripts/
    theme_tracker.py
    keyword_table.py
    theme_priority.py
    relevance_gate.py
    visualize_stream.py
  data/
    keywords.json
    events.jsonl
```

| Script | Responsibility |
|---|---|
| `theme_tracker.py` | Incremental theme graph as JSON |
| `keyword_table.py` | Load allow/block/aliases; return hit spans |
| `theme_priority.py` | Rank P1…Pn; emit fetch-budget share |
| `relevance_gate.py` | Score, decide keep/skip/block, append JSONL |
| `visualize_stream.py` | Replay JSONL: bulleted incoming table + green/grey/red stream |

`SKILL.md` tells the agent when to run these scripts. The method must not live only in the prompt.

### 2.13 Related techniques to cite

**Dialogue, memory, retrieval**

- Task-oriented dialogue state tracking (DST)
- Topic segmentation / TextTiling-style shift detection
- Hierarchical or ranked topic models for long context
- Agent working memory (MemGPT / Letta-style split of now vs earlier)
- RAG reranking and relevance filtering
- Prompt compression (LLMLingua and similar)
- ReAct / tool-using agents and over-calling tools

**Visual explanation**

- Attention and saliency views in NLP
- Visual analytics for information retrieval
- Provenance / why-not explanations for filters

---

## 3. Experiment

### 3.1 What the experiment is

The experiment is **not** “the skill exists.” It is: **same developer tasks, same model, only the filtering policy (and whether the stream is shown) changes.**

### 3.2 Conditions

| Condition | Theme | Keywords | Gate | Stream |
|---|---|---|---|---|
| **C0** Baseline (vanilla agent) | off | off | off | off |
| **C1** Theme only | on | off | on | replay log |
| **C2** Keyword table only | off | on | on | replay log |
| **C3** Full system (F1–F10 as implemented) | on | on | on | replay log |
| **C4** Full + live stream | on | on | on | user can correct |

F5 (lexical vs embedding) is a **scorer factor** inside C1–C3, not a fifth user-interface condition. Report it as an ablation table.

### 3.3 Task batches

| Batch | What the user does | What the stream should show |
|---|---|---|
| Stable goal | One coding task, no topic change | Mostly green; grey for long dumps; almost no red |
| Mid-task pivot | Debug JWT, then restyle the login button | Old auth snippets turn red; new UI snippets enter green as P1 |
| Red herring | Mention a library, then add it to the block table | That library’s fragments go red on the next fetch |
| Long dialogue | Several tasks stay open across many turns | Incoming table shows • P1, • P2, • P3; budget bar follows the series |
| Ambiguous ask | Short, underspecified request | Many grey skips until a clarification; few green keeps |

Use **paired tasks**: each scenario is run under every condition. Script the user turns so the independent variable is the filter, not improvised prompting.

### 3.4 Metrics

| Metric | Role |
|---|---|
| Tokens proposed vs kept | Primary efficiency measure |
| Wall-clock time to a useful answer | User-facing cost |
| Keep / skip / block counts | Gate behavior |
| Task success (binary or rubric) | Must sit beside token savings |
| Human relevance rating 1–5 on snippets | With a written rubric, not vibes |
| User corrections (C4 only) | Unblock red / block green — tests inspectability |

**Statistics.** At this scale, paired tests versus C0 (Wilcoxon signed-rank) are enough. Always report success next to token savings.

### 3.5 Main risk

A conservative gate can look “efficient” by fetching less and then failing the task. If C3 saves tokens but drops success, the method is not a win. Color-only encoding is a second risk: lanes plus text color keep figures readable in print.

---

## 4. Experiment and development (living section)

> Update this section whenever build order, file layout, or evaluation protocol changes. Put the dated narrative in the diary.

**Phase now:** simulated pilot (C0 vs C3) — 20 frozen dialogues replayed with and without the gate. Formal C1/C2/C4 and live-agent utility tests have **not** started.

**Last change:** 5 October 2026 — simulated C0 vs C3 experiment on `luminere-project_V3`.

### 4.1 Repository layout

```
dialogue-state-gating-research/
  PLAN_BOOK.md
  DEVELOPMENT_DIARY.md
  paper/experiment.md
  .cursor/skills/dialogue-state-gating/   ← Cursor project skill
    SKILL.md
    scripts/
      pipeline.py              ← turn / fetch / demo / metrics
      keyword_table.py         ← F2
      theme_tracker.py         ← F1 + F4
      theme_priority.py        ← F10
      relevance_gate.py        ← F3, F5, F6
      visualize_stream.py      ← F9
    data/
      keywords.json
      themes.json              ← generated
      memory.json              ← generated (F8 working / session)
      events.jsonl             ← generated ledger
      stream.html              ← generated replay
  experiments/
    dialogues/                 ← frozen d01-d20.json
    dialogue_record.md
    harness/                   ← validate, replay C0/C3, stats
    runs/C3/<id>/              ← per-dialogue ledger + stream
    results/                   ← summary.json, tables.md
```

### 4.2 Build sequence

Work in this order so the experiment has something to measure before the UI is fancy.

| Step | Deliverable | Status |
|---|---|---|
| 0 | Research framing, RQ, F1–F10, visual grammar | **Done** (this book) |
| 1 | `keywords.json` schema + `keyword_table.py` | **Done** |
| 2 | JSONL event schema + `relevance_gate.py` lexical scorer | **Done** |
| 3 | `theme_tracker.py` + `theme_priority.py` | **Done** |
| 4 | `visualize_stream.py` (bullets + green/grey/red replay) | **Done** |
| 5 | `SKILL.md` wiring: when the agent must run the scripts | **Done** |
| 6 | Embedding scorer (F5) and τ selection | **Working default** (not frozen) |
| 7 | Shift detector (F4) | **Done** (lexical/ngram drop + shift cues) |
| 8 | Scripted tasks C0–C4 + ledger metrics | **Simulated pilot (C0 vs C3)**; C1/C2/C4 not run |
| 9 | Optional F7 / F8 | **Basic v1** (clarify JSON + working/session memory) |

### 4.3 How development will run

1. Each session starts by reading the diary’s latest entry and this section’s status table.  
2. Implement one step; keep scripts small and testable from the command line (`python scripts/keyword_table.py …`).  
3. After a session: update the status table here **and** add a diary entry (what changed, what was decided, what is next).  
4. Do not move τ, rank weights, or task scripts after the formal experiment starts. Freeze them in the diary.

### 4.4 Evaluation protocol (to freeze before formal runs)

- Same host model for all conditions  
- Same task transcripts  
- Skill on/off is the only intended difference  
- Save `events.jsonl` per run under `experiments/runs/<condition>/<task>/`  
- Export stream replay to a figure for the paper (C3 pivot task is the key figure)

### 4.5 Open implementation choices

Record the decision in the diary when made.

- **Skill location:** decided 1 Sep 2026 — project skill at `.cursor/skills/dialogue-state-gating/`
- **Encoder:** working default is lexical; `--scorer embedding` uses `sentence-transformers` `all-MiniLM-L6-v2` if installed, otherwise hashed character n-grams. **Not frozen** for the formal experiment.
- Exact values of rank weights (currently 0.4 / 0.3 / 0.2 / 0.1) — working, not frozen
- Threshold τ (currently 0.35 lexical, 0.40 embedding) — working, not frozen
- Whether C4 is a second user study or only a qualitative demo

---

## 5. What “done” looks like for the program

The program is complete enough to write up when all of the following are true:

1. Python skill runs on a coding task without the method living only in a prompt.  
2. Incoming fetches appear as a **bulleted priority table**; outcomes are **green / grey / red**.  
3. Ablation C0–C3 has numbers for tokens and success.  
4. At least one pivot figure shows abandoned (red) vs new P1 (green).  
5. Limitations are stated: small n, possible over-conservative gating, embedding choice.

Until then, this book plus the diary are the source of truth for the project.
