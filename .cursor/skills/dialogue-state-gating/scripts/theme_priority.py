"""F10: rank live themes P1…Pn and emit fetch-budget share."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C


def incoming_table(ranked: list[dict], snippets: list[dict] | None = None) -> list[dict]:
    rows = []
    for theme in ranked:
        rows.append(
            {
                "bullet": theme["bullet"],
                "theme": theme.get("label"),
                "theme_id": theme.get("id"),
                "priority": theme.get("priority"),
                "budget_share": theme.get("budget_share"),
                "status": "grey",
                "snippet": None,
            }
        )
    if not snippets:
        return rows
    tagged = []
    for snippet in snippets:
        theme_id = snippet.get("theme_id")
        theme = next((t for t in ranked if t["id"] == theme_id), ranked[0] if ranked else None)
        priority = (theme or {}).get("priority") or 3
        tagged.append(
            {
                "bullet": f"P{priority}",
                "theme": (theme or {}).get("label"),
                "theme_id": (theme or {}).get("id"),
                "priority": priority,
                "incoming": snippet.get("text"),
                "status": "grey",
            }
        )
    tagged.sort(key=lambda r: r["priority"])
    return tagged


def cmd_rank(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    themes = C.load_themes(d)
    keywords = C.load_keywords(d)
    memory = C.load_memory(d)
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    C.save_json(C.path_memory(d), memory)
    C.emit(
        {
            "ranked": ranked,
            "incoming_table": incoming_table(ranked),
            "weights": memory.get("rank_weights") or C.RANK_WEIGHTS,
        }
    )


def cmd_show(args: argparse.Namespace) -> None:
    cmd_rank(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Theme priority series (F10)")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rank")
    sub.add_parser("show")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    {"rank": cmd_rank, "show": cmd_show}[args.cmd](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
