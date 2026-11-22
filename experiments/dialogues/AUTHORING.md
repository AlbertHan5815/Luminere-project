# Authoring record for p01-p20

The structural plan (stack, themes, round-by-round theme, shift types, ban round and term, subtask and vague rounds) was fixed in `SCENARIO_SPEC.md` before any dialogue text was written. Every dialogue follows `GUIDELINE.md` (v4). Authors were told not to read the gating code, the harness source, the development set, or the archived pilot. The validator (`experiments/harness/validate_dialogues.py --spec --corpus`) reports 0 errors and 0 warnings on the finished corpus.

No dialogue was filled from a template of the archived pilot. Gold labels were assigned at authoring time by the decision procedure in the guideline.

## Who wrote which dialogues

| Dialogues | Writer | Notes |
|---|---|---|
| p11-p15 | Cursor subagent, Claude Opus 5.5 (`generalPurpose`) | Testing, CI and build/deploy. Finished on the first attempt. |
| p16-p20 | Cursor subagent, Claude Opus 5.5 (`generalPurpose`) | Refactoring and migration. Finished on the first attempt. |
| p01, p02, p04 | Cursor subagent, GPT-5.6 Sol (`generalPurpose`) | Debugging. Claude Opus 5.5 was refused by its usage filter on these tasks (several attempts, including after the specification and the guideline were reworded). GPT-5.6 Sol then wrote the three files. |
| p03, p05-p10 | Lead session, Claude Opus 5.5 | Debugging (p03, p05) and feature implementation (p06-p10). Written after further background workers stopped because the non-default-model usage limit was reached. The text was composed for this corpus and written out by a one-off Python serializer, which was deleted after validation. It was not a reusable generator and it did not read the other dialogues. |

The same guideline and the same specification row were used for every writer. Prompt text asked for the file format, the before-fetch candidate rules, the gold-label decision procedure, the size ranges, and an exact match to the specification row, and it forbade reading the gating implementation.

## Specification changes made while authoring

Two specification edits were made before the affected dialogues were written, because Claude workers were refused when the original wording was in context. Round counts, shift types, and ban terms did not change.

- p01 theme B no longer mentions payment reconciliation. It is a `--dry-run` option on a search-index rebuild command.
- p02 theme B is partner webhooks rejected after a body-parsing change, not signature verification. Theme A says a pod was restarted for exceeding its memory limit, and theme C is a retrospective rather than a postmortem.
- p03 is a grocery stock service with duplicate stock-movement rows, not a payments ledger.
- Guideline sentences that described the assistant as unfiltered were reworded. The labeling rules were not changed.

## What this record does not include

The author's hidden-label content review and the blind annotation of the 150-candidate sample are recorded separately under `experiments/qa/` once they are done. Until that review, this corpus is validated but not frozen.
