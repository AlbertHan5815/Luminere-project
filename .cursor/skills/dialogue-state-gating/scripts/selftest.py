"""CLI checks for the paper pivot: JWT login → restyle the login button."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIPELINE = ROOT / "pipeline.py"


def run(args: list[str]) -> dict:
    proc = subprocess.run(
        [sys.executable, str(PIPELINE), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(proc.stdout)


def main() -> int:
    demo = run(["demo"])
    fetches = [f["text"] + " => " + f["decision"] for t in demo["transcript"] for f in t["fetches"]]
    want = [
        ("src/auth/jwt.py — verify_token()", "keep"),
        ("RFC 7519", "skip"),
        ("flask-login", "block"),
        ("src/auth/jwt.py still in working memory", "block"),
        ("components/Button.tsx", "keep"),
        ("tailwind", "skip"),
        ("dashboard", "block"),
    ]
    blob = " | ".join(fetches)
    failed = []
    for snippet, decision in want:
        ok = any(snippet in f["text"] and f["decision"] == decision for t in demo["transcript"] for f in t["fetches"])
        if not ok:
            failed.append(f"{snippet} -> {decision}")
    shift = demo["transcript"][1]["turn"]["shift"]["detected"]
    abandoned = demo["transcript"][1]["turn"]["abandoned_events"]
    p1 = demo["transcript"][1]["turn"]["ranked"][0]["label"]
    if not shift:
        failed.append("turn 2 should detect a shift")
    if not abandoned:
        failed.append("old jwt keep should turn red after shift")
    if "login button" not in p1.lower() and "button" not in p1.lower():
        failed.append(f"P1 after shift should be login button, got {p1}")
    hits = subprocess.run(
        [sys.executable, str(ROOT / "keyword_table.py"), "hits", "--text", "flask-login tutorial"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    hit_json = json.loads(hits.stdout)
    if not hit_json.get("block"):
        failed.append("keyword_table hits should force-block flask-login")
    if failed:
        print("FAIL")
        for item in failed:
            print(" -", item)
        print("seen:", blob)
        return 1
    print("ok", json.dumps(demo["metrics"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
