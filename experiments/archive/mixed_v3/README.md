# Archived mixed-scenario pilot (v3)

This folder holds the simulated C0 versus C3 pilot that the October 2026 AJSR submission reported. It is kept unchanged as the record behind that manuscript. The revision does not use it as evidence.

- **Corpus:** `dialogues/d01.json` … `d20.json`. The scenarios are d01–d05 coding, d06–d10 file editing, d11–d15 studying, and d16–d20 daily quick asks. In total: 436 rounds and 1,049 candidate fetches. `dialogues/GUIDELINE.md` is the v3 authoring guideline, and `dialogues/MANIFEST.json` holds the SHA-256 hashes frozen before the replay.
- **Authorship:** four AI subagents (Cursor, generalPurpose type) wrote the dialogues and their gold labels.
- **Gold-label check:** a further AI subagent performed the "second annotation" in `qa/`. Its blind file showed the candidate's theme key and the active block terms. Those fields decide the irrelevant, stale and banned labels, so the reported kappa of 0.86 overstates agreement. The programming-only retake replaces this check with a blind human annotation that hides those fields.
- **Gate:** dialogue-state gating skill, v1 rules, at commit `aca8a854894795c3f5589ce98b41b27d82cc7d0a`; lexical scorer, τ = 0.35.
- **Outputs:** `runs/C3/<id>/` holds the per-dialogue ledgers and replay streams. `results/` holds `summary.json`, `per_dialogue.*`, `per_round.csv` and `tables.md`. `figures/` holds the three result figures from the submitted manuscript.

## Reproducing the archived run

The files sit here at their archived paths. To run the original harness against them at their original paths, check out the tag `pilot-v3-mixed`, then run:

```
python experiments/harness/run_experiment.py
python experiments/harness/build_report.py
```

The revised harness reads this folder directly for the v1 regression check:

```
python experiments/harness/regress_v1.py
```

That check replays these 20 dialogues with the v1 rules and requires every one of the 1,049 keep, skip and block decisions to match `runs/C3/<id>/gate_rounds.json`.
