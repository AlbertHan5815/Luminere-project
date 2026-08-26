# Development diary

**Project:** Dialogue-state gating for coding agents  
**Companion plan:** [`PLAN_BOOK.md`](PLAN_BOOK.md)

Use this file to record **what happened**, **what we decided**, and **what is next**. Do not rewrite history. If a decision changes, add a new entry that says so.

## How to add an entry

Copy this block to the **top** of the log (newest first):

```markdown
## YYYY-MM-DD — short title

- **Phase:** (e.g. paper design / scaffolding / experiment)
- **Worked on:**
- **Decisions:**
- **Files touched:**
- **Next:**
```

---

## Log

### 2026-08-26 — Plan book and diary created

- **Phase:** paper design (closing the planning pass)
- **Worked on:**
  - Created project folder `C:\Users\Hanmo\dialogue-state-gating-research`
  - Wrote the full program plan book (introduction, methodology, experiment, living development section)
  - Opened this diary and backfilled the session history from the research conversations
- **Decisions:**
  - Introduction and methodology stay relatively stable
  - Experiment / development in the plan book is updated when the build changes
  - This diary tracks every progress step going forward
  - Python implementation has not started yet; next work is scaffolding scripts (plan book §4.2, step 1)
- **Files touched:**
  - `PLAN_BOOK.md` (created)
  - `DEVELOPMENT_DIARY.md` (created)
- **Next:**
  - Start step 1: keyword table schema + `keyword_table.py`, or draft Introduction from the plan book if writing the paper first

---

### 2026-08-26 — F10: priority series and incoming-fetch bullets

- **Phase:** paper design
- **Worked on:**
  - Added a function for **long dialogues**: several live themes ranked as a **priority series** (`P1`, `P2`, `P3…`)
  - Incoming fetch is no longer a loose list: it is a **table of bullets**, each row tagged with the parent theme’s rank
  - Fetch budget follows the series (largest share to P1)
  - Updated the research canvas: priority table, budget bar, bulleted incoming-fetch table, pipeline node for F10
- **Decisions:**
  - F1 (single main theme) remains for short chats; F10 extends it for long chats
  - Working rank score: `0.4 recency + 0.3 user emphasis + 0.2 unfinished subtask + 0.1 allow-list hits − block penalty`
  - Incoming rows stay grey until the gate decides; then green / grey / red as before
  - New experiment batch: **long dialogue** (several tasks stay open)
  - New script in the planned skill: `theme_priority.py`
- **Files touched:**
  - Research canvas `dialogue-state-gating-research.canvas.tsx` (workspace canvases folder)
- **Next:**
  - User asked to freeze the plan into markdown (this diary + plan book)

---

### 2026-08-26 — Visual stream: moving text, green / grey / red

- **Phase:** paper design
- **Worked on:**
  - Added a **delicate visualization** of the fetch process as moving text
  - Color grammar locked:
    - **Green** = helpful / kept
    - **Grey** = unfetched (candidate seen, never fetched)
    - **Red** = blocked by the user **or** abandoned after a requirement shift
  - Stream is a **replay** of a JSONL log so paper figures match the run
  - Optional live stream (later C4) lets the user unblock a false red or block a false green
  - Added function **F9** (visual contribution) and experiment condition **C4** (live stream + user correction)
- **Decisions:**
  - Encode decision twice: text color **and** lane (readable in greyscale / print)
  - Color the fragments, not loud panels
  - Motion: grey incoming → pass the gate → settle in keep / skip / block
  - After a pivot, old green items may turn red (F4 made visible)
  - Planned script: `visualize_stream.py`
- **Files touched:**
  - Research canvas: new **Retrieval stream** tab and playable example (JWT login → restyle button)
- **Next:**
  - User requested bullets + priority series for long dialogues (see entry above)

---

### 2026-08-26 — Research framing and function set F1–F8

- **Phase:** paper design (first session)
- **Worked on:**
  - User proposed an undergraduate CS paper: theory (introduction + methodology) plus an experiment (an agent skill)
  - Problem as first stated: developers misunderstand AI; requirements change while the chatbot still fetches unrelated or redundant content, wasting tokens and time
  - User-required skill functions: (1) track the main theme, optional diagram; (2) keyword tracking and a block table; (3) Python-based
  - User asked for at least three more paper functions
  - User level: **undergraduate**; preference: **stay on paper design first** (do not build the skill yet)
- **Decisions:**
  - Narrow the claim: not “misconception of AI,” but **context pollution under intent drift**
  - Research question focused on tokens / irrelevant fetches **without lowering task success**
  - Keep F1 (theme) and F2 (keyword allow/block)
  - Added F3 relevance gate, F4 shift detector, F5 lexical vs embedding ablation, F6 token ledger, F7 low-confidence clarification, F8 working vs session memory
  - Keyword-only matching is SE; ML claim requires embeddings (or a small classifier) and an ablation
  - Experiment = ablation C0–C3 on the same scripted tasks, not “the skill exists”
  - Main risk: a conservative gate that saves tokens and fails the task
- **Files touched:**
  - Research canvas created: `dialogue-state-gating-research.canvas.tsx`
- **Next:**
  - User later added visualization (F9) and priority bullets (F10)

---

## Progress snapshot (26 August 2026)

| Item | Status |
|---|---|
| Research question | Agreed |
| Functions F1–F10 | Agreed on paper |
| Color grammar (green / grey / red) | Agreed |
| Incoming-fetch bullets + P1–P3 series | Agreed |
| Plan book | Created |
| Python skill scripts | Not started |
| Formal experiment runs | Not started |
