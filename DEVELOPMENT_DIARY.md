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

### 2026-10-05 — Essay conclusion (standalone)

- **Phase:** paper design
- **Worked on:**
  - Wrote `paper/conclusion.md` as the essay close (Google Doc Conclusion tab)
  - Replaced nested `paper/experiment.md` §5 with a pointer
  - Moved H1–H5 verdict and first-person checks onto `conclusion.md`
- **Decisions:**
  - Conclusion answers the RQ against the C0 vs C3 pilot only; H4 and H5 stay untested
  - Efficiency without utility is not claimed; frozen constants stay frozen
- **Files touched:**
  - `paper/conclusion.md`, `paper/experiment.md`
  - `experiments/harness/check_experiment.py`
  - `PLAN_BOOK.md` §1.6
  - `DEVELOPMENT_DIARY.md`
- **Next:**
  - Paste the conclusion into the Google Doc Conclusion tab after review

---

### 2026-10-05 — Simulated C0 vs C3 pilot (V3)

- **Phase:** experiment (simulated pilot)
- **Worked on:**
  - Froze 20 multi-theme dialogues (coding, file editing, studying, daily quick ask), 21–22 rounds each, with gold-labeled candidate fetches
  - Second annotation on 120 items, Cohen's kappa 0.86
  - Replayed every transcript under C0 (no gate) and C3 (full skill at commit aca8a85, lexical τ = 0.35)
  - CLI determinism check on d01 and d16: 0 decision mismatches
  - Wrote `paper/experiment.md` from the measured ledger
- **Decisions:**
  - Working constants were not retuned on this corpus
  - H1 is only a token-saving result: C3 kept 0 tokens, so H2 failed
  - 360 false-positive shifts were the main source of abandoned-theme blocks
  - C1, C2, and C4 remain unrun; H4 and H5 are not tested
- **Files touched:**
  - `experiments/dialogues/`, `experiments/dialogue_record.md`, `experiments/harness/`, `experiments/runs/`, `experiments/results/`
  - `paper/experiment.md`, `paper/figures/exp_*.svg`
  - `PLAN_BOOK.md` §4 (step 8)
  - `DEVELOPMENT_DIARY.md`
- **Next:**
  - Fit τ, length skip, and shift detection on a labeled validation set that includes files larger than 1,500 tokens
  - Then C1/C2 on this corpus, and a live-agent utility check on a coding subset

---

### 2026-09-05 — References cleaned to paper-ready format

- **Phase:** paper design
- **Worked on:**
  - Reformatted `paper/references.md` to read as an actual APA 7 reference page (title, one-line formatting note, alphabetized entries) instead of a dev-facing file
  - Removed the verification/provenance commentary from the reader-facing file and archived it here instead
- **Decisions:**
  - `paper/references.md` now carries no meta-commentary about how entries were checked — that belongs in this diary, not in a section a reader (or Lumiere reviewer) sees
  - Provenance, for the record: Hu et al. (2026) is 5 authors (Zhanghao Hu, Qinglin Zhu, Hanqi Yan, Yulan He, Lin Gui) per arXiv 2602.02007; an earlier draft had two extra names not on that record, now removed. The OpenHands SDK paper (arXiv 2511.03690, Nov 2025) is cited from its MLSys 2026 industry-track publication, so in-text citations use Wang, Rosenberg, et al. (2026). Dong et al. (2025) also has a *Journal of Software* 2026 version (37(8), 3089–3115); the open-access arXiv record stays primary. Lin et al. (2026, ReacTOD), Lee et al. (2025, Def-DTS), Sun et al. (2026, CobSeg), and Li et al. (2026, ACM) were added to back claims in `methodology.md` that the first introduction draft left uncited.
- **Files touched:**
  - `paper/references.md`
  - `DEVELOPMENT_DIARY.md`
- **Next:**
  - None — reference list is stable until new claims need new citations

---

### 2026-09-01 — Python skill v1 (F1–F10)

- **Phase:** scaffolding
- **Worked on:**
  - Built the Cursor project skill so scoring lives in Python, not in the prompt
  - CLI pipeline: user turn → theme/shift/priority → gate keep/skip/block → JSONL ledger → HTML stream
  - Paper pivot demo: JWT login → restyle the login button (`python scripts/pipeline.py demo`)
  - Self-test for that pivot (`python scripts/selftest.py`)
- **Decisions:**
  - Skill path: `.cursor/skills/dialogue-state-gating/` (Cursor-discoverable project skill)
  - Default scorer: **lexical**. Embedding scorer uses sentence-transformers when installed, else hashed character n-grams. τ = 0.35 lexical / 0.40 embedding — **working, not frozen**
  - Rank weights stay 0.4 / 0.3 / 0.2 / 0.1 until the formal experiment
  - F7: if theme confidence < 0.28, `turn` returns one clarification and the agent must not fetch
  - F8: `data/memory.json` splits working vs session memory; the gate reads working memory
- **Files touched:**
  - `.cursor/skills/dialogue-state-gating/SKILL.md`
  - `.cursor/skills/dialogue-state-gating/scripts/*.py`
  - `.cursor/skills/dialogue-state-gating/data/keywords.json`
  - `PLAN_BOOK.md` §4
  - `DEVELOPMENT_DIARY.md`
- **Next:**
  - Step 8: scripted tasks C0–C4 under `experiments/runs/`
  - Freeze encoder, τ, and rank weights on a small labeled validation set before formal runs

---

### 2026-09-01 — Promotion review: paper design → scaffolding

- **Phase:** scaffolding (promoted from paper design)
- **Worked on:**
  - Audited [`PLAN_BOOK.md`](PLAN_BOOK.md) §4.2 against the repo, git history, and this diary
  - Checked which build-sequence items and open choices could be promoted, and which could not
- **Promotions made:**
  - **Step 0 stays Done.** Research framing, RQ, F1–F10, color grammar, and incoming-fetch bullets are agreed on paper. No further paper-design work is required before scripts.
  - **Phase: paper design → scaffolding.** The plan book already said the design was complete enough to start scaffolding (26 Aug); this diary had not recorded that promotion. Next work is §4.2 step 1.
  - **Skill location (one §4.5 choice).** Use a **project skill** in this repository, not a personal skill under `~/.cursor/skills/`. The experiment must live in the git repo so runs are reproducible. Exact folder (`skill/` vs `.cursor/skills/dialogue-state-gating/`) is still open until step 5.
- **Not promoted (nothing to raise yet):**
  - Steps 1–9 remain **Not started**. The working tree still has only `PLAN_BOOK.md` and this diary; no `keywords.json`, scripts, `SKILL.md`, or experiment logs.
  - Encoder (sentence-transformer vs host embeddings), rank weights, τ, and whether C4 is a user study or a qualitative demo stay open. Do not freeze them until there is a scorer and a validation set.
- **Backfill (26 Aug, never logged here):**
  - Repo is on GitHub as [AlbertHan5815/Luminere-project](https://github.com/AlbertHan5815/Luminere-project), branch `main`, commit `a2ffae8`
- **Files touched:**
  - `DEVELOPMENT_DIARY.md`
- **Next:**
  - Start step 1: `keywords.json` schema + `keyword_table.py` (CLI-testable)
  - Optionally pick the skill folder path before writing `SKILL.md`

---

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

## Progress snapshot (1 September 2026)

| Item | Status |
|---|---|
| Research question | Agreed |
| Functions F1–F10 | Implemented in the Python skill (v1) |
| Color grammar (green / grey / red) | Replay HTML |
| Incoming-fetch bullets + P1–P3 series | Implemented |
| Plan book | Updated (§4 living section) |
| Paper design (step 0) | Closed |
| Skill location | `.cursor/skills/dialogue-state-gating/` |
| GitHub remote | `AlbertHan5815/Luminere-project` (`main`) |
| Python skill scripts (steps 1–7, 9) | **v1 done** |
| Encoder / τ / rank weights | Working defaults, not frozen |
| C4 study vs demo | Still open |
| Formal experiment runs (step 8) | Not started |
