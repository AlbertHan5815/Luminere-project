"""Draw a stratified 120-candidate sample for a second, blind gold-label pass.

Writes:
  experiments/qa/annotation_blind.json   — no gold labels
  experiments/qa/annotation_gold.json    — hidden gold for kappa
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

QA_DIR = K.EXPERIMENTS_DIR / "qa"
QUOTA = {"needed": 30, "useful": 30, "irrelevant": 20, "stale": 25, "banned": 15}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    rng = random.Random(args.seed)

    buckets: dict[str, list[dict]] = defaultdict(list)
    for dialogue in K.load_corpus():
        themes = dialogue["themes"]
        for rnd in dialogue["rounds"]:
            blocked = K.active_block_terms(dialogue, rnd["round"])
            for cand in rnd.get("candidates") or []:
                buckets[cand["gold"]].append(
                    {
                        "id": cand["id"],
                        "dialogue": dialogue["id"],
                        "category": dialogue["category"],
                        "round": rnd["round"],
                        "user": rnd["user"],
                        "current_theme": rnd["theme"],
                        "current_theme_desc": themes[rnd["theme"]],
                        "blocked_terms": blocked,
                        "kind": cand["kind"],
                        "text": cand["text"],
                        "tokens": cand["tokens"],
                        "candidate_theme": cand["theme"],
                        "candidate_theme_desc": themes.get(cand["theme"], cand["theme"]),
                        "gold": cand["gold"],
                    }
                )

    chosen: list[dict] = []
    for label, n in QUOTA.items():
        pool = buckets[label]
        if len(pool) < n:
            raise SystemExit(f"not enough {label} candidates: {len(pool)} < {n}")
        chosen.extend(rng.sample(pool, n))
    rng.shuffle(chosen)

    QA_DIR.mkdir(parents=True, exist_ok=True)
    gold = {item["id"]: item["gold"] for item in chosen}
    blind = [{k: v for k, v in item.items() if k != "gold"} for item in chosen]
    (QA_DIR / "annotation_blind.json").write_text(
        json.dumps({"guideline": "experiments/dialogues/GUIDELINE.md#gold-labels", "items": blind}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (QA_DIR / "annotation_gold.json").write_text(json.dumps(gold, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(blind)} items; quotas { {k: len([i for i in chosen if i['gold']==k]) for k in QUOTA} }")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
