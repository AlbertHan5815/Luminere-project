---
name: dialogue-state-gating
description: >-
  Gates coding-agent retrieval against a live dialogue state: ranked themes
  (P1–P3), keyword allow/block lists, keep/skip/block decisions, and a
  green/grey/red fetch stream. Use when fetching files or docs in this
  project, when the user mentions dialogue-state gating, theme tracking,
  keyword block lists, retrieval streams, or token-efficient context, or
  when a coding task may drift mid-conversation.
---

# Dialogue-state gating

Sit between the user turn and every fetch. **Do not score or filter in the prompt.** Run the Python scripts; obey their JSON.

Default cwd: this skill folder. From the repo root, prefix paths with `.cursor/skills/dialogue-state-gating/`.

```
python scripts/pipeline.py turn --text "USER_TURN"
python scripts/pipeline.py fetch --text "CANDIDATE" --tokens N --path "optional/path"
python scripts/pipeline.py visualize
```

`--data-dir` overrides `data/` (use this for experiment runs).

## When to run what

1. **Each user turn** — `pipeline.py turn --text "..."`
   - If `clarify.ask` is true: ask **one** short question from `clarify.question`. Do not fetch.
   - If `shift.detected`: treat old-P1 fragments as abandoned (already logged red).
   - Show the user the `ranked` series (`P1`, `P2`, `P3`) when useful.
2. **Before every file read, search, or web fetch** — `pipeline.py fetch --text "path or snippet" --tokens N`
   - `keep` (green): run the fetch.
   - `skip` (grey): do **not** fetch; continue with other candidates.
   - `block` (red): do **not** fetch; do not put the snippet in working context.
3. **Keyword edits** — `python scripts/keyword_table.py add --allow "TERM"` or `--block "TERM"`. Then re-gate.
4. **Pin / drop a theme** — `python scripts/theme_tracker.py pin --id tN` or `drop --id tN`.
5. **Replay / figure / GUI** — `pipeline.py visualize` writes `data/stream.html`. `pipeline.py gui` rebuilds it and opens the browser.
6. **Ledger** — `pipeline.py metrics` (tokens proposed vs kept, keep/skip/block counts).

## Scorer

`--scorer lexical` (default) or `--scorer embedding`. Embedding uses `sentence-transformers` `all-MiniLM-L6-v2` if installed, otherwise hashed character n-grams. τ and rank weights live in `data/memory.json` and are not frozen until the formal experiment.

## Do not

- Invent keep/skip/block without running `fetch`
- Fetch a `skip` or `block` candidate “just in case”
- Put abandoned (red) fragments back into context unless the user pins that theme
- Reimplement scoring in natural language

## Demo (paper pivot)

```
python scripts/pipeline.py demo
```

JWT login → restyle the login button. Open `data/stream.html`.

```
python scripts/pipeline.py gui
python scripts/selftest.py --open
```
