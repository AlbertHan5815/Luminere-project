"""Build result tables and SVG figures from experiments/results/summary.json."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

RESULTS = K.EXPERIMENTS_DIR / "results"
RUNS = K.EXPERIMENTS_DIR / "runs"
FIG = K.REPO_ROOT / "paper" / "figures"
TABLES = RESULTS / "tables.md"


def skip_reason_bucket(reason: str) -> str:
    r = (reason or "").lower()
    if "too long" in r:
        return "too_long"
    if "score" in r and "<" in r:
        return "below_tau"
    if "redundant" in r:
        return "redundant"
    if "budget" in r:
        return "budget"
    if "blocked keyword" in r:
        return "blocked_keyword"
    if "abandoned" in r:
        return "abandoned"
    if "clarify" in r:
        return "clarify"
    return "other"


def tally_gate() -> dict:
    decisions = Counter()
    reasons = Counter()
    needed_reasons = Counter()
    n = 0
    for d in K.load_corpus():
        path = RUNS / "C3" / d["id"] / "gate_rounds.json"
        rounds = json.loads(path.read_text(encoding="utf-8"))
        for rnd in rounds:
            for cand in rnd["fetches"]:
                n += 1
                decisions[cand["decision"]] += 1
                bucket = skip_reason_bucket(cand.get("reason") or "")
                if cand["decision"] != "keep":
                    reasons[bucket] += 1
                if cand["gold"] == "needed":
                    needed_reasons[bucket if cand["decision"] != "keep" else "kept"] += 1
    return {"n": n, "decisions": dict(decisions), "reject_reasons": dict(reasons), "needed_reasons": dict(needed_reasons)}


def fmt(n) -> str:
    if isinstance(n, float):
        if abs(n) >= 100:
            return f"{n:,.1f}"
        if abs(n) >= 1:
            return f"{n:.3f}"
        return f"{n:.4g}"
    if isinstance(n, int):
        return f"{n:,}"
    return str(n)


def paired_table(summary: dict, which: str) -> str:
    block = summary[which]
    lines = [
        "| Measure | C0 mean | C3 mean | Median difference (C3 − C0) | 95% bootstrap CI | Wilcoxon *p* | Rank-biserial |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "tokens_kept": "Tokens kept",
        "tool_calls": "Tool calls",
        "n_irrelevant_fetched": "Irrelevant fetches",
        "n_stale_fetched": "Stale fetches",
        "n_banned_fetched": "Banned fetches",
        "needed_recall": "Needed-evidence recall",
        "rounds_answerable": "Share of rounds answerable",
        "mean_context_tokens": "Mean context tokens",
        "mean_stale_in_context": "Mean stale tokens in context",
        "mean_response_ms": "Modeled response time (ms)",
        "billed_input_tokens": "Modeled billed input tokens",
        "cost_usd": "Modeled cost (USD)",
    }
    for key, name in labels.items():
        v = block[key]
        ci = f"[{fmt(v['bootstrap_ci95_low'])}, {fmt(v['bootstrap_ci95_high'])}]"
        lines.append(
            f"| {name} | {fmt(v['mean_x'])} | {fmt(v['mean_y'])} | {fmt(v['median_diff'])} | {ci} | {v['p_two_sided']:.3g} | {fmt(v['rank_biserial'])} |"
        )
    return "\n".join(lines)


def confusion_table(matrix: dict) -> str:
    lines = [
        "| Gold label | Keep | Skip | Block | Total |",
        "|---|---:|---:|---:|---:|",
    ]
    for gold in K.GOLD_LABELS:
        row = matrix[gold]
        total = row["keep"] + row["skip"] + row["block"]
        lines.append(f"| {gold} | {row['keep']} | {row['skip']} | {row['block']} | {total} |")
    return "\n".join(lines)


def category_table(summary: dict) -> str:
    lines = [
        "| Scenario | C0 tokens kept | C3 tokens kept | C0 needed recall | C3 needed recall | C0 response ms | C3 response ms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    names = K.CATEGORY_NAMES
    for cat, row in summary["by_category"].items():
        lines.append(
            f"| {names.get(cat, cat)} | {fmt(row['tokens_kept']['c0_mean'])} | {fmt(row['tokens_kept']['c3_designed_mean'])} "
            f"| {fmt(row['needed_recall']['c0_mean'])} | {fmt(row['needed_recall']['c3_designed_mean'])} "
            f"| {fmt(row['mean_response_ms']['c0_mean'])} | {fmt(row['mean_response_ms']['c3_designed_mean'])} |"
        )
    return "\n".join(lines)


def bar_svg(path: Path, title: str, series: list[tuple[str, float, float]], ylabel: str) -> None:
    width, height = 720, 280
    margin_l, margin_r, margin_t, margin_b = 70, 20, 36, 48
    inner_w = width - margin_l - margin_r
    inner_h = height - margin_t - margin_b
    ymax = max(max(a, b) for _, a, b in series) * 1.15 or 1
    n = len(series)
    group_w = inner_w / n
    bar_w = group_w * 0.32
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="22" text-anchor="middle" font-family="Arial, sans-serif" font-size="14">{title}</text>',
        f'<text x="16" y="{margin_t + inner_h/2}" font-family="Arial, sans-serif" font-size="11" transform="rotate(-90,16,{margin_t + inner_h/2})">{ylabel}</text>',
    ]
    for i, (label, a, b) in enumerate(series):
        x0 = margin_l + i * group_w + group_w * 0.12
        ha = inner_h * (a / ymax)
        hb = inner_h * (b / ymax)
        y_a = margin_t + inner_h - ha
        y_b = margin_t + inner_h - hb
        parts.append(f'<rect x="{x0:.1f}" y="{y_a:.1f}" width="{bar_w:.1f}" height="{ha:.1f}" fill="#7a7a7a"/>')
        parts.append(f'<rect x="{x0 + bar_w + 6:.1f}" y="{y_b:.1f}" width="{bar_w:.1f}" height="{hb:.1f}" fill="#2c6e49"/>')
        parts.append(
            f'<text x="{x0 + bar_w:.1f}" y="{height - 16}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11">{label}</text>'
        )
    parts.append(f'<line x1="{margin_l}" y1="{margin_t}" x2="{margin_l}" y2="{margin_t+inner_h}" stroke="#333"/>')
    parts.append(f'<line x1="{margin_l}" y1="{margin_t+inner_h}" x2="{width-margin_r}" y2="{margin_t+inner_h}" stroke="#333"/>')
    parts.append('<text x="92" y="44" font-family="Arial, sans-serif" font-size="11">C0</text>')
    parts.append('<rect x="74" y="34" width="12" height="12" fill="#7a7a7a"/>')
    parts.append('<text x="172" y="44" font-family="Arial, sans-serif" font-size="11">C3 designed</text>')
    parts.append('<rect x="154" y="34" width="12" height="12" fill="#2c6e49"/>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def stacked_svg(path: Path, title: str, matrix: dict) -> None:
    width, height = 720, 300
    margin_l, margin_r, margin_t, margin_b = 90, 20, 36, 40
    inner_w = width - margin_l - margin_r
    inner_h = height - margin_t - margin_b
    labels = list(K.GOLD_LABELS)
    totals = [matrix[g]["keep"] + matrix[g]["skip"] + matrix[g]["block"] for g in labels]
    ymax = max(totals) * 1.15 or 1
    colors = {"keep": "#2c6e49", "skip": "#9a9a9a", "block": "#9b2226"}
    n = len(labels)
    bar_w = inner_w / n * 0.5
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="22" text-anchor="middle" font-family="Arial, sans-serif" font-size="14">{title}</text>',
    ]
    for i, gold in enumerate(labels):
        x = margin_l + i * (inner_w / n) + (inner_w / n - bar_w) / 2
        y = margin_t + inner_h
        for dec in ("keep", "skip", "block"):
            val = matrix[gold][dec]
            h = inner_h * (val / ymax)
            y -= h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{colors[dec]}"/>')
        parts.append(
            f'<text x="{x + bar_w/2:.1f}" y="{height-12}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11">{gold}</text>'
        )
    parts.append(f'<line x1="{margin_l}" y1="{margin_t}" x2="{margin_l}" y2="{margin_t+inner_h}" stroke="#333"/>')
    parts.append(f'<line x1="{margin_l}" y1="{margin_t+inner_h}" x2="{width-margin_r}" y2="{margin_t+inner_h}" stroke="#333"/>')
    legend_x = 500
    for i, (dec, col) in enumerate(colors.items()):
        parts.append(f'<rect x="{legend_x}" y="{30+i*16}" width="12" height="12" fill="{col}"/>')
        parts.append(f'<text x="{legend_x+18}" y="{41+i*16}" font-family="Arial, sans-serif" font-size="11">{dec}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    tallies = tally_gate()
    summary["gate_tallies"] = tallies
    FIG.mkdir(parents=True, exist_ok=True)
    d = summary["paired_designed"]
    bar_svg(
        FIG / "exp_tokens.svg",
        "Tokens kept per dialogue (C0 vs C3 designed)",
        [
            ("Tokens kept", d["tokens_kept"]["mean_x"], d["tokens_kept"]["mean_y"]),
            ("Tool calls", d["tool_calls"]["mean_x"], d["tool_calls"]["mean_y"]),
            ("Context", d["mean_context_tokens"]["mean_x"], d["mean_context_tokens"]["mean_y"]),
        ],
        "Mean per dialogue",
    )
    bar_svg(
        FIG / "exp_utility.svg",
        "Utility proxies (C0 vs C3 designed)",
        [
            ("Needed recall", d["needed_recall"]["mean_x"] * 100, d["needed_recall"]["mean_y"] * 100),
            ("Rounds answerable", d["rounds_answerable"]["mean_x"] * 100, d["rounds_answerable"]["mean_y"] * 100),
        ],
        "Percent",
    )
    stacked_svg(FIG / "exp_confusion.svg", "C3 decisions by gold label", summary["confusion_designed"])
    text = "\n".join(
        [
            "# Generated experiment tables",
            "",
            "Source: `experiments/results/summary.json`. Do not edit by hand.",
            "",
            "## Table A. Paired C0 versus C3 (designed accounting)",
            "",
            paired_table(summary, "paired_designed"),
            "",
            "## Table B. Paired C0 versus C3 (deployed accounting)",
            "",
            paired_table(summary, "paired_deployed"),
            "",
            "## Table C. C3 decision by gold label",
            "",
            confusion_table(summary["confusion_designed"]),
            "",
            "## Table D. Descriptive means by scenario (designed C3)",
            "",
            category_table(summary),
            "",
            "## Table E. C3 reject reasons",
            "",
            "| Reason | All candidates | Needed candidates |",
            "|---|---:|---:|",
            *[
                f"| {k} | {tallies['reject_reasons'].get(k, 0)} | {tallies['needed_reasons'].get(k, 0)} |"
                for k in ("too_long", "below_tau", "redundant", "budget", "blocked_keyword", "abandoned", "clarify", "other")
            ],
            "",
            f"Candidates scored: {tallies['n']}. Keep/skip/block: {tallies['decisions']}.",
            "",
            f"Shift detector: {summary['shift_summary']['true_positives']} true positives, "
            f"{summary['shift_summary']['missed']} missed, {summary['shift_summary']['false_positives']} false positives "
            f"out of {summary['shift_summary']['declared']} declared shifts.",
            "",
        ]
    )
    if args.check:
        current = TABLES.read_text(encoding="utf-8") if TABLES.exists() else ""
        if current != text:
            print("tables.md is stale")
            return 1
        print("tables.md is up to date")
        return 0
    TABLES.write_text(text, encoding="utf-8", newline="\n")
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {TABLES}")
    print(f"wrote {FIG / 'exp_tokens.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
