"""Redraw Figure E1 as three panels with their own scales (Comment 12).

Reads the archived mixed-pilot summary and writes paper/figures/exp_tokens_panels.png
at 300 dpi. Refuses to overwrite an existing file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = ROOT / "experiments" / "archive" / "mixed_v3" / "results" / "summary.json"
OUT = ROOT / "paper" / "figures" / "exp_tokens_panels.png"
C0_COLOR, C3_COLOR = "#7a7a7a", "#2c6e49"


def main() -> int:
    if OUT.exists():
        print(f"{OUT} exists; not overwritten")
        return 1
    designed = json.loads(SUMMARY.read_text(encoding="utf-8"))["paired_designed"]
    panels = [
        ("A. Tokens kept", "Tokens per dialogue", designed["tokens_kept"], "{:,.0f}"),
        ("B. Tool calls", "Calls per dialogue", designed["tool_calls"], "{:.1f}"),
        ("C. Context tokens", "Mean tokens per round", designed["mean_context_tokens"], "{:,.0f}"),
    ]
    plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10})
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6))
    for ax, (title, ylabel, block, fmt) in zip(axes, panels):
        values = [block["mean_x"], block["mean_y"]]
        bars = ax.bar(["C0", "C3 designed"], values, color=[C0_COLOR, C3_COLOR], width=0.6)
        top = max(values) * 1.18 or 1
        ax.set_ylim(0, top)
        ax.set_title(title, fontsize=10)
        ax.set_ylabel(ylabel)
        ax.ticklabel_format(axis="y", style="plain")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + top * 0.02, fmt.format(value),
                    ha="center", va="bottom", fontsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT, dpi=300)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
