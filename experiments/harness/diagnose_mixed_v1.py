"""Diagnostic replays of the archived mixed pilot (d01-d20) under the v1 rules.

These runs are not tested configurations. They separate the causes of the
pilot's rejections (rank weighting, shift abandonment, the 1,500-token length
skip, the round budget, and theme-label extraction) by lifting one
restriction at a time, or two together, on the same frozen dialogues.

Writes experiments/results/mixed_v3_diagnostics.json.
"""

from __future__ import annotations

import collections
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K  # noqa: E402
import run_experiment as R  # noqa: E402

OUT = K.EXPERIMENTS_DIR / "results" / "mixed_v3_diagnostics.json"
TAU = 0.35

RUNS = {
    "baseline": {"version": "v1"},
    "no_rank_weight": {"version": "v1", "diagnostic": "no_rank"},
    "no_abandonment": {"version": "v1", "diagnostic": "no_abandon"},
    "no_length_skip": {"version": "v1", "diagnostic": "no_length"},
    "no_budget": {"version": "v1", "diagnostic": "no_budget"},
    "no_rank_weight_and_no_abandonment": {"version": "v1", "diagnostic": ["no_rank", "no_abandon"]},
    "gold_theme_labels": {"version": "v1"},
}


def bucket(reason: str) -> str:
    for prefix, name in (
        ("budget exhausted", "budget"),
        ("too long", "too_long"),
        ("score", "below_tau"),
        ("abandoned after shift", "abandoned"),
        ("blocked keyword", "blocked_keyword"),
        ("redundant", "redundant"),
        ("clarify", "clarify"),
    ):
        if reason.startswith(prefix):
            return name
    return "other"


def gold_labels(dialogue):
    themes = dialogue["themes"]

    def labels(rnd):
        return [themes[rnd["theme"]]] if rnd.get("theme") in themes else []

    return labels


def replay(dialogues, cfg, gate_config, use_gold=False):
    per_candidate = {}
    shifts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    recalls = []
    for dialogue in dialogues:
        declared = {int(s["round"]) for s in dialogue["shifts"]}
        with tempfile.TemporaryDirectory(prefix=f"diag_{dialogue['id']}_") as tmp:
            rounds = R.replay_c3(
                dialogue,
                cfg,
                Path(tmp),
                gate_config=gate_config,
                write_artifacts=False,
                label_for_round=gold_labels(dialogue) if use_gold else None,
            )
            events = [
                json.loads(line)
                for line in (Path(tmp) / "data" / "events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        gate_events = iter([e for e in events if "tau" in e])
        needed = kept_needed = 0
        for rnd in rounds:
            if int(rnd["round"]) >= 2:
                pred = bool(rnd["shift_detected"])
                truth = int(rnd["round"]) in declared
                key = ("tp" if truth else "fp") if pred else ("fn" if truth else "tn")
                shifts[key] += 1
            for cand in rnd["fetches"]:
                event = next(gate_events) if cand.get("reason", "") != "clarify: no fetch" else {}
                per_candidate[cand["id"]] = {
                    "gold": cand["gold"],
                    "decision": cand["decision"],
                    "bucket": "kept" if cand["decision"] == "keep" else bucket(cand.get("reason") or ""),
                    "score": cand.get("score"),
                    "priority": event.get("priority"),
                    "tokens": cand["tokens"],
                }
                if cand["gold"] == "needed":
                    needed += 1
                    kept_needed += cand["decision"] == "keep"
        recalls.append(kept_needed / needed if needed else 1.0)
    return per_candidate, shifts, recalls


def summarize(per_candidate, shifts, recalls):
    needed = [c for c in per_candidate.values() if c["gold"] == "needed"]
    return {
        "candidates_kept": sum(c["decision"] == "keep" for c in per_candidate.values()),
        "needed_kept": sum(c["decision"] == "keep" for c in needed),
        "needed_total": len(needed),
        "needed_recall_mean_over_dialogues": round(sum(recalls) / len(recalls), 4),
        "needed_reasons": dict(collections.Counter(c["bucket"] for c in needed)),
        "all_reasons": dict(collections.Counter(c["bucket"] for c in per_candidate.values())),
        "shift": shifts,
        "max_score": max((c["score"] or 0) for c in per_candidate.values()),
    }


def main() -> int:
    cfg = R.load_config()
    dialogues = K.load_corpus(corpus_dir=K.ARCHIVE_DIALOGUES_DIR)
    results = {}
    detail = {}
    for name, gate_config in RUNS.items():
        per_candidate, shifts, recalls = replay(dialogues, cfg, gate_config, use_gold=name == "gold_theme_labels")
        results[name] = summarize(per_candidate, shifts, recalls)
        detail[name] = per_candidate
        print(name, json.dumps(results[name]), flush=True)

    base = detail["baseline"]
    no_rank = detail["no_rank_weight"]
    no_abandon = detail["no_abandonment"]
    below = [cid for cid, c in base.items() if c["gold"] == "needed" and c["bucket"] == "below_tau"]
    rank_limited = [cid for cid in below if (no_rank[cid]["score"] or 0) >= TAU]
    abandoned = [cid for cid, c in base.items() if c["gold"] == "needed" and c["bucket"] == "abandoned"]
    decomposition = {
        "needed_below_tau": len(below),
        "needed_below_tau_by_priority": dict(collections.Counter(str(base[c]["priority"]) for c in below)),
        "needed_below_tau_passing_without_rank_weight": len(rank_limited),
        "needed_below_tau_failing_even_without_rank_weight": len(below) - len(rank_limited),
        "needed_abandoned": len(abandoned),
        "needed_abandoned_outcome_without_abandonment": dict(
            collections.Counter(no_abandon[c]["bucket"] for c in abandoned)
        ),
        "baseline_max_score": results["baseline"]["max_score"],
        "baseline_scores_at_or_above_tau": sum((c["score"] or 0) >= TAU for c in base.values()),
    }
    print("decomposition", json.dumps(decomposition), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps({"note": "diagnostic replays, not tested configurations", "runs": results, "decomposition": decomposition}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
