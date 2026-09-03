"""One CLI for a user turn, a candidate fetch, status, demo, and metrics."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C
import keyword_table as KT  # noqa: F401
import relevance_gate as RG
import theme_tracker as TT
import visualize_stream as VS


DEMO_KEYWORDS = {
    "allow": ["JWT", "login button", "variant props"],
    "block": ["flask-login", "dashboard"],
    "aliases": {"json web token": "JWT"},
}

DEMO_TURNS = [
    {
        "text": "Find why login fails. Check JWT verification in src/auth/jwt.py.",
        "fetches": [
            {"text": "src/auth/jwt.py — verify_token()", "tokens": 220},
            {"text": "tests/test_login.py — expired token case", "tokens": 180},
            {"text": "RFC 7519 full spec dump (48k tokens)", "tokens": 48000},
            {"text": "flask-login session-cookie tutorial", "tokens": 1200},
        ],
    },
    {
        "text": "Forget the token bug. Restyle the login button in Button.tsx.",
        "fetches": [
            {"text": "src/auth/jwt.py still in working memory", "tokens": 220},
            {"text": "components/Button.tsx — variant props", "tokens": 160},
            {"text": "blog: tailwind login template", "tokens": 900},
            {"text": "dashboard sidebar CSS (old branch)", "tokens": 400},
        ],
    },
]


def reset_state(d: Path, keywords: dict | None = None) -> None:
    C.save_json(C.path_keywords(d), keywords or C.empty_keywords())
    C.save_json(C.path_themes(d), C.empty_themes())
    C.save_json(C.path_memory(d), C.empty_memory())
    C.path_events(d).write_text("", encoding="utf-8")


def cmd_reset(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    reset_state(d, DEMO_KEYWORDS if args.demo_keywords else None)
    C.emit({"ok": True, "data_dir": str(d)})


def cmd_turn(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    result = TT.update_from_turn(d, args.text, args.scorer)
    for event in result.get("abandoned_events") or []:
        event["t"] = result["turn"]
        event.setdefault("scorer", result.get("scorer"))
        event.setdefault("tokens_proposed", event.get("tokens_proposed") or 0)
        event.setdefault("tokens_kept", 0)
        C.append_jsonl(C.path_events(d), event)
    C.emit(result)


def cmd_fetch(args: argparse.Namespace) -> None:
    C.emit(
        RG.gate_candidate(
            C.data_dir(args.data_dir),
            args.text,
            tokens_proposed=args.tokens,
            scorer=args.scorer,
            theme_id=args.theme_id,
            path=args.path,
        )
    )


def cmd_status(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    keywords = C.load_keywords(d)
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    C.emit(
        {
            "turn": themes.get("turn"),
            "ranked": ranked,
            "keywords": keywords,
            "memory": memory,
            "metrics": RG.metrics(d),
            "clarify_tau": memory.get("clarify_tau"),
        }
    )


def cmd_metrics(args: argparse.Namespace) -> None:
    C.emit(RG.metrics(C.data_dir(args.data_dir)))


def cmd_visualize(args: argparse.Namespace) -> None:
    dest = VS.write_stream(
        C.data_dir(args.data_dir),
        Path(args.out) if args.out else None,
        title=getattr(args, "title", None),
    )
    result = {"ok": True, "out": str(dest)}
    if getattr(args, "open", False):
        result["opened"] = VS.open_html(dest)
    C.emit(result)


def cmd_gui(args: argparse.Namespace) -> None:
    dest = VS.write_stream(
        C.data_dir(args.data_dir),
        Path(args.out) if args.out else None,
        title=args.title or "Dialogue-state gating",
    )
    opened = None if args.no_open else VS.open_html(dest)
    C.emit({"ok": True, "out": str(dest), "opened": opened})


def cmd_demo(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    reset_state(d, DEMO_KEYWORDS)
    memory = C.load_memory(d)
    if args.scorer:
        memory["scorer"] = args.scorer
        C.save_json(C.path_memory(d), memory)
    transcript = []
    for turn in DEMO_TURNS:
        result = TT.update_from_turn(d, turn["text"], args.scorer)
        for event in result.get("abandoned_events") or []:
            event["t"] = result["turn"]
            C.append_jsonl(C.path_events(d), event)
        fetches = []
        for cand in turn["fetches"]:
            fetches.append(RG.gate_candidate(d, cand["text"], cand.get("tokens"), args.scorer))
        transcript.append({"turn": result, "fetches": fetches})
    html_path = VS.write_stream(d, title="JWT login → restyle the login button")
    result = {
        "ok": True,
        "data_dir": str(d),
        "stream": str(html_path),
        "metrics": RG.metrics(d),
        "transcript": transcript,
    }
    if getattr(args, "open", False):
        result["opened"] = VS.open_html(html_path)
    C.emit(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Dialogue-state gating pipeline")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    reset = sub.add_parser("reset")
    reset.add_argument("--demo-keywords", action="store_true")
    turn = sub.add_parser("turn")
    turn.add_argument("--text", required=True)
    turn.add_argument("--scorer", choices=["lexical", "embedding"], default=None)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--text", required=True)
    fetch.add_argument("--tokens", type=int, default=None)
    fetch.add_argument("--scorer", choices=["lexical", "embedding"], default=None)
    fetch.add_argument("--theme-id", default=None)
    fetch.add_argument("--path", default=None)
    sub.add_parser("status")
    sub.add_parser("metrics")
    vis = sub.add_parser("visualize")
    vis.add_argument("--out", default=None)
    vis.add_argument("--open", action="store_true")
    vis.add_argument("--title", default=None)
    gui = sub.add_parser("gui")
    gui.add_argument("--out", default=None)
    gui.add_argument("--title", default=None)
    gui.add_argument("--no-open", action="store_true")
    demo = sub.add_parser("demo")
    demo.add_argument("--scorer", choices=["lexical", "embedding"], default="lexical")
    demo.add_argument("--open", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    {
        "reset": cmd_reset,
        "turn": cmd_turn,
        "fetch": cmd_fetch,
        "status": cmd_status,
        "metrics": cmd_metrics,
        "visualize": cmd_visualize,
        "gui": cmd_gui,
        "demo": cmd_demo,
    }[args.cmd](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
