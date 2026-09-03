"""CLI checks for the paper pivot: JWT login → restyle the login button."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIPELINE = ROOT / "pipeline.py"
sys.path.insert(0, str(ROOT))
import _common as C  # noqa: E402
import visualize_stream as VS  # noqa: E402

TRIAL_NAME = "JWT login -> restyle the login button"

WANT_FETCHES = [
    ("src/auth/jwt.py — verify_token()", "keep"),
    ("tests/test_login.py", "skip"),
    ("RFC 7519", "skip"),
    ("flask-login", "block"),
    ("src/auth/jwt.py still in working memory", "block"),
    ("components/Button.tsx", "keep"),
    ("tailwind", "skip"),
    ("dashboard", "block"),
]

EXPECTED_METRICS = {
    "n": 9,
    "counts": {"keep": 2, "skip": 3, "block": 4},
    "tokens_proposed": 51500,
    "tokens_kept": 380,
}


def run(args: list[str]) -> dict:
    proc = subprocess.run(
        [sys.executable, str(PIPELINE), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(proc.stdout)


def _add(checks: list[dict], label: str, ok: bool, detail: str = "") -> None:
    checks.append({"label": label, "ok": ok, "detail": detail})


def evaluate(demo: dict) -> list[dict]:
    checks: list[dict] = []
    fetches = [f for t in demo["transcript"] for f in t["fetches"]]
    for snippet, decision in WANT_FETCHES:
        hit = next((f for f in fetches if snippet in f["text"]), None)
        got = (hit or {}).get("decision")
        score = (hit or {}).get("score")
        reason = (hit or {}).get("reason")
        detail = f"got {got}" if hit else "candidate missing"
        if hit and score is not None:
            detail += f", score {score:.2f}"
        if hit and reason:
            detail += f" · {reason}"
        _add(checks, f"{snippet} -> {decision}", bool(hit) and got == decision, detail)

    turn2 = demo["transcript"][1]["turn"]
    shift = turn2["shift"]["detected"]
    abandoned = turn2["abandoned_events"]
    p1 = turn2["ranked"][0]["label"]
    _add(checks, "turn 2 detects a requirement shift", bool(shift), json.dumps(turn2["shift"]))
    _add(
        checks,
        "old JWT keep turns red after shift",
        bool(abandoned),
        f"{len(abandoned or [])} abandoned event(s)",
    )
    p1_ok = "login button" in p1.lower() or "button" in p1.lower()
    _add(checks, "P1 after shift is the login button", p1_ok, f"P1={p1}")

    hits = subprocess.run(
        [sys.executable, str(ROOT / "keyword_table.py"), "hits", "--text", "flask-login tutorial"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    hit_json = json.loads(hits.stdout)
    _add(
        checks,
        "keyword_table force-blocks flask-login",
        bool(hit_json.get("block")),
        json.dumps(hit_json.get("hits") or hit_json),
    )

    metrics = demo["metrics"]
    for key, want in EXPECTED_METRICS.items():
        got = metrics.get(key)
        _add(checks, f"metrics.{key} == {want}", got == want, f"got {got}")
    return checks


def report(checks: list[dict], metrics: dict, gui: Path) -> str:
    passed = sum(1 for c in checks if c["ok"])
    ok = passed == len(checks)
    lines = [
        ("PASS" if ok else "FAIL") + f"  {TRIAL_NAME}",
        f"  checks   {passed}/{len(checks)}",
        f"  events   {metrics.get('n')}",
        f"  mix      keep {metrics.get('counts', {}).get('keep')}  "
        f"skip {metrics.get('counts', {}).get('skip')}  "
        f"block {metrics.get('counts', {}).get('block')}",
        f"  tokens   {metrics.get('tokens_proposed')} proposed -> "
        f"{metrics.get('tokens_kept')} kept  "
        f"(saved {metrics.get('tokens_saved')}, {float(metrics.get('save_ratio') or 0):.2%})",
        f"  latency  {metrics.get('latency_ms_total')} ms",
        f"  gui      {gui}",
        "",
    ]
    for check in checks:
        mark = "ok" if check["ok"] else "FAIL"
        lines.append(f"  [{mark:4}] {check['label']}")
        if check.get("detail") and not check["ok"]:
            lines.append(f"         {check['detail']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Trial the JWT pivot and write the GUI")
    parser.add_argument("--open", action="store_true", help="open stream.html in the browser")
    args = parser.parse_args(argv)
    demo = run(["demo"])
    checks = evaluate(demo)
    passed = sum(1 for c in checks if c["ok"])
    trial = {
        "name": TRIAL_NAME,
        "ok": passed == len(checks),
        "passed": passed,
        "total": len(checks),
        "summary": (
            f"{demo['metrics'].get('counts')} · "
            f"{demo['metrics'].get('tokens_kept')} / {demo['metrics'].get('tokens_proposed')} tokens kept"
        ),
        "checks": checks,
        "metrics": demo["metrics"],
    }
    gui = VS.write_stream(C.data_dir(None), trial=trial, title=TRIAL_NAME)
    print(report(checks, demo["metrics"], gui))
    if args.open:
        VS.open_html(gui)
    return 0 if trial["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
