"""Cohen's kappa between original gold labels and a second annotation pass."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

QA_DIR = K.EXPERIMENTS_DIR / "qa"
LABELS = K.GOLD_LABELS


def kappa(y1: list[str], y2: list[str]) -> dict:
    n = len(y1)
    if n == 0:
        raise ValueError("empty")
    agree = sum(a == b for a, b in zip(y1, y2))
    p_o = agree / n
    c1, c2 = Counter(y1), Counter(y2)
    p_e = sum((c1[lab] / n) * (c2[lab] / n) for lab in LABELS)
    k = 0.0 if p_e == 1 else (p_o - p_e) / (1 - p_e)
    matrix = {a: {b: 0 for b in LABELS} for a in LABELS}
    disagreements = []
    for i, (a, b) in enumerate(zip(y1, y2)):
        matrix[a][b] += 1
        if a != b:
            disagreements.append({"index": i, "original": a, "second": b})
    return {
        "n": n,
        "observed_agreement": round(p_o, 4),
        "expected_agreement": round(p_e, 4),
        "cohen_kappa": round(k, 4),
        "confusion": matrix,
        "n_disagree": len(disagreements),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--second", default=str(QA_DIR / "annotation_second.json"))
    parser.add_argument("--gold", default=str(QA_DIR / "annotation_gold.json"))
    parser.add_argument("--out", default=str(QA_DIR / "kappa.json"))
    parser.add_argument("--min-kappa", type=float, default=0.6)
    args = parser.parse_args()
    gold = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    second_raw = json.loads(Path(args.second).read_text(encoding="utf-8"))
    second = second_raw["labels"] if isinstance(second_raw, dict) and "labels" in second_raw else second_raw
    missing = [i for i in gold if i not in second]
    extra = [i for i in second if i not in gold]
    if missing or extra:
        print(f"id mismatch: missing {len(missing)} extra {len(extra)}")
        return 1
    ids = sorted(gold)
    result = kappa([gold[i] for i in ids], [second[i] for i in ids])
    result["ids"] = ids
    disagreements = []
    blind_items = {}
    blind_path = QA_DIR / "annotation_blind.json"
    if blind_path.exists():
        for item in json.loads(blind_path.read_text(encoding="utf-8"))["items"]:
            blind_items[item["id"]] = item
    for i in ids:
        if gold[i] != second[i]:
            row = {"id": i, "original": gold[i], "second": second[i]}
            if i in blind_items:
                row["text"] = blind_items[i]["text"]
                row["user"] = blind_items[i]["user"]
            disagreements.append(row)
    result["disagreements"] = disagreements
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("n", "observed_agreement", "cohen_kappa", "n_disagree")}, indent=2))
    if result["cohen_kappa"] < args.min_kappa:
        print(f"kappa {result['cohen_kappa']} < {args.min_kappa}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
