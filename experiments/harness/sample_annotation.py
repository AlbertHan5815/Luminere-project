"""Draw the seeded, stratified sample for the author's blind gold-label annotation.

The sample is stratified by gold label and, within each label, by sub-scenario. Each item
shows the theme list, the theme of every round so far, the keyword-table edits so far, the
last rounds of the conversation (including the current round's user message and assistant
reply), and the candidate's kind, text and size. The candidate's theme key and gold label
are never written to the annotator's files.

Writes:
  experiments/qa/annotation_sheet.md    - what the annotator reads
  experiments/qa/annotation_form.csv    - one row per item; the annotator fills `label`
  experiments/qa/sampling_report.json   - seed, quotas and achieved cells (open after annotating)
Gold labels stay in the frozen corpus; kappa.py looks them up by candidate id.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

QA_DIR = K.EXPERIMENTS_DIR / "qa"
QUOTA = {"needed": 45, "useful": 40, "irrelevant": 20, "stale": 30, "banned": 15}
HISTORY_ROUNDS = 5


def largest_remainder(total: int, weights: dict[str, int]) -> dict[str, int]:
    """Split `total` across keys in proportion to `weights` (deterministic, capped by weight)."""
    pool = {k: w for k, w in weights.items() if w > 0}
    if not pool or total <= 0:
        return {k: 0 for k in weights}
    total = min(total, sum(pool.values()))
    base = sum(pool.values())
    raw = {k: total * w / base for k, w in pool.items()}
    alloc = {k: min(pool[k], int(v)) for k, v in raw.items()}
    order = sorted(pool, key=lambda k: (-(raw[k] - int(raw[k])), k))
    while sum(alloc.values()) < total:
        progressed = False
        for k in order:
            if sum(alloc.values()) >= total:
                break
            if alloc[k] < pool[k]:
                alloc[k] += 1
                progressed = True
        if not progressed:
            break
    return {k: alloc.get(k, 0) for k in weights}


def label_quotas(pools: dict[str, int], n: int) -> dict[str, int]:
    """Design quotas, with any shortfall in a small class moved to the classes that have room."""
    quotas = {label: min(QUOTA[label], pools.get(label, 0)) for label in QUOTA}
    shortfall = n - sum(quotas.values())
    while shortfall > 0:
        room = {label: pools.get(label, 0) - quotas[label] for label in QUOTA}
        extra = largest_remainder(shortfall, {k: v for k, v in room.items() if v > 0})
        if not any(extra.values()):
            break
        for label, add in extra.items():
            quotas[label] += add
        shortfall = n - sum(quotas.values())
    return quotas


def build_item(dialogue: dict, rnd: dict, cand: dict) -> dict:
    r = rnd["round"]
    rounds = [x for x in dialogue["rounds"] if x["round"] <= r]
    timeline = [{"round": x["round"], "theme": x["theme"]} for x in rounds]
    edits = []
    for x in rounds:
        for bucket in ("block", "allow"):
            for term in (x.get("keyword_edits") or {}).get(bucket) or []:
                edits.append({"round": x["round"], "edit": bucket, "term": term})
    history = [{"round": x["round"], "user": x["user"], "assistant": x["assistant"]}
               for x in rounds[-HISTORY_ROUNDS:]]
    return {
        "id": cand["id"],
        "dialogue": dialogue["id"],
        "category": dialogue["category"],
        "round": r,
        "setting": dialogue["setting"],
        "themes": dialogue["themes"],
        "current_theme": rnd["theme"],
        "theme_timeline": timeline,
        "keyword_edits_so_far": edits,
        "history": history,
        "kind": cand["kind"],
        "text": cand["text"],
        "tokens": cand["tokens"],
    }


def sheet(items: list[dict]) -> str:
    lines = [
        "# Blind annotation sheet",
        "",
        "Label every item with exactly one of `needed`, `useful`, `irrelevant`, `stale`, `banned`, following the "
        "'Gold labels' section of `experiments/dialogues/GUIDELINE.md`. The label is relative to the current round. "
        "Write each label in the `label` column of `annotation_form.csv` (same item number). "
        "Do not open the dialogue JSON files, `experiments/dialogue_record.md`, `sampling_report.json`, "
        "`experiments/runs/` or `experiments/results/` until every row is filled.",
        "",
    ]
    for no, item in enumerate(items, start=1):
        lines.append(f"## Item {no}: `{item['id']}`")
        lines.append("")
        lines.append(f"*Setting.* {item['setting']}")
        lines.append("")
        lines.append("Themes: " + "; ".join(f"**{k}** {v}" for k, v in item["themes"].items()))
        lines.append("")
        runs = []
        for entry in item["theme_timeline"]:
            if runs and runs[-1][0] == entry["theme"]:
                runs[-1][2] = entry["round"]
            else:
                runs.append([entry["theme"], entry["round"], entry["round"]])
        lines.append("Theme by round so far: " + ", ".join(
            f"{t} (r{a})" if a == b else f"{t} (r{a}-r{b})" for t, a, b in runs)
            + f". **Current round {item['round']}, theme {item['current_theme']}.**")
        lines.append("")
        if item["keyword_edits_so_far"]:
            lines.append("Keyword-table edits so far: " + ", ".join(
                f"r{e['round']} {e['edit']} `{e['term']}`" for e in item["keyword_edits_so_far"]))
            lines.append("")
        for h in item["history"]:
            lines.append(f"> **r{h['round']} user:** {h['user']}")
            lines.append(">")
            lines.append(f"> **r{h['round']} assistant:** {h['assistant']}")
            lines.append("")
        lines.append(f"**Candidate:** {item['kind']} | {item['tokens']:,} tokens | {item['text']}")
        lines.append("")
        lines.append("Label: ____________")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--n", type=int, default=150)
    parser.add_argument("--dir", help="dialogue folder (default: experiments/dialogues)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing annotation form")
    args = parser.parse_args()
    rng = random.Random(args.seed)
    form_path = QA_DIR / "annotation_form.csv"
    if form_path.exists() and not args.force:
        raise SystemExit(f"{form_path} exists; refusing to overwrite a form that may hold labels (use --force)")

    cells: dict[str, dict[str, list[tuple[dict, dict, dict]]]] = defaultdict(lambda: defaultdict(list))
    for dialogue in K.load_corpus(corpus_dir=Path(args.dir) if args.dir else None):
        for rnd in dialogue["rounds"]:
            for cand in rnd.get("candidates") or []:
                cells[cand["gold"]][dialogue["category"]].append((dialogue, rnd, cand))

    pools = {label: sum(len(v) for v in cells[label].values()) for label in QUOTA}
    quotas = label_quotas(pools, args.n)
    chosen: list[tuple[dict, dict, dict]] = []
    achieved: dict[str, dict[str, int]] = {}
    for label in QUOTA:
        by_cat = {cat: len(cells[label][cat]) for cat in K.CATEGORY_IDS}
        per_cat = largest_remainder(quotas[label], by_cat)
        achieved[label] = per_cat
        for cat in K.CATEGORY_IDS:
            pool = sorted(cells[label][cat], key=lambda t: t[2]["id"])
            chosen.extend(rng.sample(pool, per_cat[cat]))
    rng.shuffle(chosen)
    items = [build_item(d, r, c) for d, r, c in chosen]

    QA_DIR.mkdir(parents=True, exist_ok=True)
    (QA_DIR / "annotation_sheet.md").write_text(sheet(items), encoding="utf-8", newline="\n")
    with form_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item", "id", "label", "note"])
        for no, item in enumerate(items, start=1):
            writer.writerow([no, item["id"], "", ""])
    report = {
        "seed": args.seed,
        "n": len(items),
        "design_quota": QUOTA,
        "pool_sizes": pools,
        "label_quotas": quotas,
        "achieved_by_label_and_category": achieved,
        "history_rounds_shown": HISTORY_ROUNDS,
        "hidden_fields": ["candidate theme key", "candidate theme description", "gold label"],
        "ids": [item["id"] for item in items],
    }
    (QA_DIR / "sampling_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(items)} items; per-category totals "
          f"{dict(Counter(item['category'] for item in items))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
