"""F2: load allow/block/aliases and return hit spans."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C


def cmd_show(args: argparse.Namespace) -> None:
    keywords = C.load_keywords(C.data_dir(args.data_dir))
    C.emit(keywords)


def cmd_add(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    keywords = C.load_keywords(d)
    changed = False
    if args.allow:
        for term in args.allow:
            if term not in keywords["allow"]:
                keywords["allow"].append(term)
                changed = True
            if term in keywords["block"]:
                keywords["block"].remove(term)
                changed = True
    if args.block:
        for term in args.block:
            if term not in keywords["block"]:
                keywords["block"].append(term)
                changed = True
            if term in keywords["allow"]:
                keywords["allow"].remove(term)
                changed = True
    if args.alias:
        src, dst = args.alias
        keywords["aliases"][src] = dst
        changed = True
    if changed:
        C.save_json(C.path_keywords(d), keywords)
    C.emit({"ok": True, "changed": changed, "keywords": keywords})


def cmd_remove(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    keywords = C.load_keywords(d)
    term = args.term
    changed = False
    for bucket in ("allow", "block"):
        if term in keywords[bucket]:
            keywords[bucket].remove(term)
            changed = True
    aliases = {k: v for k, v in keywords["aliases"].items() if k != term and v != term}
    if aliases != keywords["aliases"]:
        keywords["aliases"] = aliases
        changed = True
    if changed:
        C.save_json(C.path_keywords(d), keywords)
    C.emit({"ok": True, "changed": changed, "keywords": keywords})


def cmd_hits(args: argparse.Namespace) -> None:
    keywords = C.load_keywords(C.data_dir(args.data_dir))
    hits = C.keyword_hits(args.text, keywords)
    blocked = [h for h in hits if h["kind"] == "block"]
    C.emit(
        {
            "text": args.text,
            "hits": hits,
            "block": bool(blocked),
            "force_decision": "block" if blocked else None,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Keyword allow/block table (F2)")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    add = sub.add_parser("add")
    add.add_argument("--allow", action="append", default=[])
    add.add_argument("--block", action="append", default=[])
    add.add_argument("--alias", nargs=2, metavar=("SRC", "DST"))
    remove = sub.add_parser("remove")
    remove.add_argument("term")
    hits = sub.add_parser("hits")
    hits.add_argument("--text", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    {"show": cmd_show, "add": cmd_add, "remove": cmd_remove, "hits": cmd_hits}[args.cmd](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
