"""Grid-search gate v2 on experiments/dev (d01–d05) only.

The grid and the objective were fixed before any v2 replay of the dev set.

Objective
    Maximize needed-evidence recall, subject to tokens kept <= 0.50 × C0
    on the same five dialogues.
    Tokens kept = sum over kept candidates of min(tokens, 8000).
    C0 tokens use the same cap over every candidate (C0 keeps them all).
    Needed recall is pooled: needed candidates kept / needed candidates.

Tie-break
    Lower token ratio (equivalently fewer capped tokens, since C0 is fixed),
    then higher shift precision, then the earliest grid index.

Shift precision is TP / (TP + FP) over declared shift rounds. A round counts
as a positive prediction when the gate reports a shift. Precision is 0 when
the gate reports no shifts.

Grid (Cartesian product, index increases in this loop order)
    tau:           0.15, 0.25, 0.35, 0.45
    length_limit:  2000, 4000, 8000, 16000
    budget:        4000, 8000, 16000, 32000
    stale_margin:  0.05, 0.10, 0.20

Every point is written to experiments/dev/tuning_log.csv.
The chosen full-v2 config and the ablation configs are written under
experiments/configs/. Ablations keep the chosen tau, length, budget, and
stale margin; only the flags change. This script does not read p01–p20.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K  # noqa: E402
import run_experiment as R  # noqa: E402

TOKEN_CAP = 8000
TOKEN_RATIO_LIMIT = 0.50

# Fixed before looking at dev-set objective values.
TAUS = (0.15, 0.25, 0.35, 0.45)
LENGTH_LIMITS = (2000, 4000, 8000, 16000)
BUDGETS = (4000, 8000, 16000, 32000)
STALE_MARGINS = (0.05, 0.10, 0.20)

LOG_PATH = K.DEV_DIR / "tuning_log.csv"
CONFIG_DIR = K.EXPERIMENTS_DIR / "configs"
LOG_FIELDS = [
    "index",
    "tau",
    "length_limit",
    "budget",
    "stale_margin",
    "needed_kept",
    "needed_total",
    "needed_recall",
    "tokens_kept",
    "tokens_c0",
    "token_ratio",
    "shift_tp",
    "shift_fp",
    "shift_precision",
    "feasible",
    "chosen",
]


def full_v2(tau: float, length_limit: int, budget: int, stale_margin: float) -> dict:
    return {
        "version": "v2",
        "tau": tau,
        "length_limit": length_limit,
        "budget": budget,
        "stale_margin": stale_margin,
        "use_keywords": True,
        "use_themes": True,
        "single_label": False,
    }


def c0_tokens(dialogues: list[dict]) -> tuple[int, int]:
    tokens = 0
    needed = 0
    for dialogue in dialogues:
        for rnd in dialogue["rounds"]:
            for cand in rnd.get("candidates") or []:
                tokens += min(int(cand["tokens"]), TOKEN_CAP)
                if cand.get("gold") == "needed":
                    needed += 1
    return tokens, needed


def shift_precision(tp: int, fp: int) -> float:
    den = tp + fp
    if den == 0:
        return 0.0
    return tp / den


def evaluate(dialogues: list[dict], cfg: dict, gate_config: dict, dest: Path) -> dict:
    needed_kept = 0
    tokens_kept = 0
    tp = 0
    fp = 0
    for dialogue in dialogues:
        rounds = R.replay_c3(
            dialogue,
            cfg,
            dest / dialogue["id"],
            gate_config=gate_config,
            write_artifacts=False,
        )
        declared = {int(s["round"]) for s in dialogue.get("shifts") or []}
        detected = {int(r["round"]) for r in rounds if r.get("shift_detected")}
        tp += len(detected & declared)
        fp += len(detected - declared)
        for gated in rounds:
            for cand in gated["fetches"]:
                if cand.get("decision") == "keep":
                    tokens_kept += min(int(cand["tokens"]), TOKEN_CAP)
                if cand.get("gold") == "needed" and cand.get("decision") == "keep":
                    needed_kept += 1
    return {
        "needed_kept": needed_kept,
        "tokens_kept": tokens_kept,
        "shift_tp": tp,
        "shift_fp": fp,
        "shift_precision": shift_precision(tp, fp),
    }


def write_log(rows: list[dict]) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def choose(rows: list[dict]) -> dict:
    feasible = [row for row in rows if row["feasible"] == 1]
    if not feasible:
        raise SystemExit("no grid point met tokens kept <= 0.50 × C0")
    return min(
        feasible,
        key=lambda row: (
            -int(row["needed_kept"]),
            int(row["tokens_kept"]),
            -float(row["shift_precision"]),
            int(row["index"]),
        ),
    )


def _quiet_keyword_echo() -> None:
    """Keyword edits print their table. The grid log does not need that echo."""
    import _common as C

    real = C.emit

    def emit(payload):  # type: ignore[no-untyped-def]
        if isinstance(payload, dict) and payload.get("ok") is True and "keywords" in payload:
            return
        real(payload)

    C.emit = emit


def main() -> int:
    _quiet_keyword_echo()
    dialogues = K.load_corpus(corpus_dir=K.DEV_DIR)
    ids = [d["id"] for d in dialogues]
    if ids != ["d01", "d02", "d03", "d04", "d05"]:
        raise SystemExit(f"dev set must be d01–d05, got {ids}")
    cfg = R.load_config()
    tokens_c0, needed_total = c0_tokens(dialogues)
    if needed_total <= 0 or tokens_c0 <= 0:
        raise SystemExit("dev set has no needed candidates or no tokens")

    rows: list[dict] = []
    index = 0
    dest = Path(tempfile.mkdtemp(prefix="tune_v2_"))
    try:
        for tau in TAUS:
            for length_limit in LENGTH_LIMITS:
                for budget in BUDGETS:
                    for stale_margin in STALE_MARGINS:
                        print(
                            f"grid {index} tau={tau} length={length_limit} "
                            f"budget={budget} margin={stale_margin}",
                            file=sys.stderr,
                            flush=True,
                        )
                        stats = evaluate(
                            dialogues,
                            cfg,
                            full_v2(tau, length_limit, budget, stale_margin),
                            dest,
                        )
                        kept = int(stats["tokens_kept"])
                        ratio = kept / tokens_c0
                        row = {
                            "index": index,
                            "tau": tau,
                            "length_limit": length_limit,
                            "budget": budget,
                            "stale_margin": stale_margin,
                            "needed_kept": stats["needed_kept"],
                            "needed_total": needed_total,
                            "needed_recall": stats["needed_kept"] / needed_total,
                            "tokens_kept": kept,
                            "tokens_c0": tokens_c0,
                            "token_ratio": ratio,
                            "shift_tp": stats["shift_tp"],
                            "shift_fp": stats["shift_fp"],
                            "shift_precision": stats["shift_precision"],
                            "feasible": int(kept * 2 <= tokens_c0),
                            "chosen": 0,
                        }
                        rows.append(row)
                        write_log(rows)
                        index += 1
    finally:
        shutil.rmtree(dest, ignore_errors=True)

    best = choose(rows)
    for row in rows:
        row["chosen"] = int(row["index"] == best["index"])
    write_log(rows)

    tau = best["tau"]
    length_limit = int(best["length_limit"])
    budget = int(best["budget"])
    margin = best["stale_margin"]
    # JSON may emit 0.1 for 0.10; round-trip the grid float as stored.
    base = {
        "tau": tau,
        "length_limit": length_limit,
        "budget": budget,
        "stale_margin": margin,
    }
    configs = {
        "gate_v1.json": {
            "version": "v1",
            "tau": 0.35,
            "length_limit": 1500,
            "budget": 4000,
            "stale_margin": 0.18,
            "budget_shares": [0.5, 0.3, 0.2],
            "rank_score_weights": {"P1": 1.0, "P2": 0.6, "P3": 0.35, "else": 0.2},
            "score_mix": {"similarity": 0.65, "allow": 0.35},
            "use_keywords": True,
            "use_themes": True,
            "single_label": False,
        },
        "gate_v2.json": {
            "version": "v2",
            **base,
            "use_keywords": True,
            "use_themes": True,
            "single_label": False,
        },
        "gate_v2_single.json": {
            "version": "v2",
            **base,
            "use_keywords": True,
            "use_themes": True,
            "single_label": True,
        },
        "gate_v2_theme_only.json": {
            "version": "v2",
            **base,
            "use_keywords": False,
            "use_themes": True,
            "single_label": False,
        },
        "gate_v2_keyword_only.json": {
            "version": "v2",
            **base,
            "use_keywords": True,
            "use_themes": False,
            "single_label": False,
        },
    }
    for name, payload in configs.items():
        write_json(CONFIG_DIR / name, payload)

    summary = {
        "chosen_index": best["index"],
        "tau": tau,
        "length_limit": length_limit,
        "budget": budget,
        "stale_margin": margin,
        "needed_kept": best["needed_kept"],
        "needed_total": best["needed_total"],
        "needed_recall": best["needed_recall"],
        "tokens_kept": best["tokens_kept"],
        "tokens_c0": best["tokens_c0"],
        "token_ratio": best["token_ratio"],
        "shift_precision": best["shift_precision"],
        "shift_tp": best["shift_tp"],
        "shift_fp": best["shift_fp"],
        "n_grid": len(rows),
        "n_feasible": sum(int(r["feasible"]) for r in rows),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
