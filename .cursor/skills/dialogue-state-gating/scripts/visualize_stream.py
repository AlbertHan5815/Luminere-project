"""F9: replay events.jsonl as a dashboard + green/grey/red stream."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C
import relevance_gate as RG

TEMPLATE = C.SKILL_ROOT / "templates" / "dashboard.html"
PLACEHOLDER = "%%PAYLOAD%%"


def _payload(d: Path, trial: dict | None = None, title: str | None = None) -> dict:
    events = C.read_jsonl(C.path_events(d))
    themes = C.load_themes(d)
    keywords = C.load_keywords(d)
    memory = C.load_memory(d)
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    abandoned = [
        {"id": n.get("id"), "label": n.get("label"), "status": n.get("status")}
        for n in themes.get("nodes") or []
        if n.get("status") == "abandoned"
    ]
    if trial is None and (d / "trial.json").exists():
        trial = C.load_json(d / "trial.json", None)
    return {
        "title": title or "Retrieval stream",
        "data_dir": str(d),
        "scorer": memory.get("scorer") or "lexical",
        "tau": (memory.get("tau") or {}).get(memory.get("scorer") or "lexical"),
        "events": events,
        "metrics": RG.metrics(d),
        "ranked": ranked,
        "abandoned": abandoned,
        "keywords": keywords,
        "last_turn": memory.get("last_turn_text") or "",
        "trial": trial,
    }


def render_html(
    events: list[dict],
    themes: dict | None = None,
    *,
    extra: dict | None = None,
) -> str:
    """Keep the old signature: tests / callers may pass events + themes."""
    d = C.DEFAULT_DATA_DIR
    payload = extra or {}
    if "events" not in payload:
        payload = _payload(d, trial=payload.get("trial"), title=payload.get("title"))
        payload["events"] = events
        if themes is not None:
            keywords = C.load_keywords(d)
            payload["ranked"] = C.rank_themes(themes, keywords)
    return inject_payload(payload)


def inject_payload(payload: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"dashboard template missing {PLACEHOLDER}")
    return template.replace(PLACEHOLDER, blob, 1)


def write_stream(
    d: Path,
    out: Path | None = None,
    trial: dict | None = None,
    title: str | None = None,
) -> Path:
    if trial is not None:
        C.save_json(d / "trial.json", trial)
    dest = out or (d / "stream.html")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(inject_payload(_payload(d, trial=trial, title=title)), encoding="utf-8")
    return dest


def open_html(path: Path) -> str:
    uri = path.resolve().as_uri()
    webbrowser.open(uri)
    return uri


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay the fetch stream (F9)")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--title", default=None)
    args = parser.parse_args(argv)
    d = C.data_dir(args.data_dir)
    dest = write_stream(d, Path(args.out) if args.out else None, title=args.title)
    result = {"ok": True, "out": str(dest), "n_events": len(C.read_jsonl(C.path_events(d)))}
    if args.open:
        result["opened"] = open_html(dest)
    C.emit(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
