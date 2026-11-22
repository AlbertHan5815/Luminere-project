"""Replay the archived mixed pilot under v1 and match every candidate decision.

The archived ledger is ``experiments/archive/mixed_v3/runs/C3/<id>/gate_rounds.json``
(1,049 candidate decisions). Two v1 entry points are checked:

- no ``gate_config.json`` in the data directory
- a config whose ``version`` is ``v1`` (other fields must not change the path)

Comparison fields are ``decision``, ``reason``, and ``score``. Scores use an
absolute tolerance of 1e-6. Archived scores are already rounded to 4 decimal
places (1e-4), so 1e-6 is tighter than that rounding and still accepts binary
float noise. Clarify skips have no score on either side and are compared on
decision and reason only.

This script reads the archived dialogues only. It does not read ``p01``–``p20``.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K  # noqa: E402
import run_experiment as R  # noqa: E402

SCORE_TOL = 1e-6
EXPECTED_DECISIONS = 1049
ARCHIVE_RUNS = K.ARCHIVE_DIR / "runs" / "C3"
V1_CONFIG = {"version": "v1"}


def _score_ok(archived: dict, got: dict) -> bool:
    if "score" not in archived and "score" not in got:
        return True
    if "score" not in archived or "score" not in got:
        return False
    return abs(float(archived["score"]) - float(got["score"])) <= SCORE_TOL


def _compare(dialogue_id: str, archived: list[dict], got: list[dict]) -> list[dict]:
    mismatches: list[dict] = []
    if len(archived) != len(got):
        mismatches.append(
            {
                "id": dialogue_id,
                "round": None,
                "candidate": None,
                "field": "n_rounds",
                "archived": len(archived),
                "got": len(got),
            }
        )
        return mismatches
    for arch_round, got_round in zip(archived, got):
        arch_fetches = arch_round.get("fetches") or []
        got_fetches = got_round.get("fetches") or []
        if len(arch_fetches) != len(got_fetches):
            mismatches.append(
                {
                    "id": dialogue_id,
                    "round": arch_round.get("round"),
                    "candidate": None,
                    "field": "n_fetches",
                    "archived": len(arch_fetches),
                    "got": len(got_fetches),
                }
            )
            continue
        for arch_cand, got_cand in zip(arch_fetches, got_fetches):
            cid = arch_cand.get("id")
            for field in ("decision", "reason"):
                if arch_cand.get(field) != got_cand.get(field):
                    mismatches.append(
                        {
                            "id": dialogue_id,
                            "round": arch_round.get("round"),
                            "candidate": cid,
                            "field": field,
                            "archived": arch_cand.get(field),
                            "got": got_cand.get(field),
                        }
                    )
            if not _score_ok(arch_cand, got_cand):
                mismatches.append(
                    {
                        "id": dialogue_id,
                        "round": arch_round.get("round"),
                        "candidate": cid,
                        "field": "score",
                        "archived": arch_cand.get("score"),
                        "got": got_cand.get("score"),
                        "abs_diff": abs(float(arch_cand.get("score") or 0) - float(got_cand.get("score") or 0)),
                    }
                )
    return mismatches


def replay_archive(gate_config: dict | None) -> tuple[int, int, list[dict]]:
    """Return (archived decisions, matched decisions, mismatch rows)."""
    dialogues = K.load_corpus(corpus_dir=K.ARCHIVE_DIALOGUES_DIR)
    cfg = R.load_config()
    mismatches: list[dict] = []
    total = 0
    matched = 0
    for dialogue in dialogues:
        ledger_path = ARCHIVE_RUNS / dialogue["id"] / "gate_rounds.json"
        archived = json.loads(ledger_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix=f"regress_{dialogue['id']}_") as tmp:
            got = R.replay_c3(
                dialogue,
                cfg,
                Path(tmp),
                gate_config=gate_config,
                write_artifacts=False,
            )
        rows = _compare(dialogue["id"], archived, got)
        mismatches.extend(rows)
        n_arch = sum(len(rnd.get("fetches") or []) for rnd in archived)
        total += n_arch
        bad = {row.get("candidate") for row in rows}
        # Structural mismatches use candidate None and fail the whole dialogue's fetches.
        if any(row.get("candidate") is None for row in rows):
            continue
        matched += n_arch - len(bad)
    return total, matched, mismatches


def main() -> int:
    print(f"score tolerance: {SCORE_TOL}", flush=True)
    total, matched, mismatches = replay_archive(None)
    print(f"no config: matched {matched} / {total}", flush=True)
    if total != EXPECTED_DECISIONS:
        print(f"expected {EXPECTED_DECISIONS} candidate decisions, archived {total}", flush=True)
        mismatches.append(
            {
                "id": "*",
                "field": "n_decisions",
                "archived": EXPECTED_DECISIONS,
                "got": total,
            }
        )
    if mismatches:
        print(f"mismatches: {len(mismatches)}", flush=True)
        for row in mismatches[:40]:
            print(json.dumps(row, ensure_ascii=False), flush=True)
        return 1

    total_v1, matched_v1, mismatches_v1 = replay_archive(V1_CONFIG)
    print(f"version v1 file: matched {matched_v1} / {total_v1}", flush=True)
    if mismatches_v1 or total_v1 != EXPECTED_DECISIONS:
        print(f"mismatches: {len(mismatches_v1)}", flush=True)
        for row in mismatches_v1[:40]:
            print(json.dumps(row, ensure_ascii=False), flush=True)
        return 1
    print(f"PASS {EXPECTED_DECISIONS} / {EXPECTED_DECISIONS} (no config and version v1)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
