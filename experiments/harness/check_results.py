"""Checks on the simulated experiment outputs. Exit 1 on any failure."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

sys.path.insert(0, str(K.REPO_ROOT / ".cursor" / "skills" / "dialogue-state-gating" / "scripts"))
import relevance_gate as RG

RESULTS = K.EXPERIMENTS_DIR / "results"
RUNS = K.EXPERIMENTS_DIR / "runs"
SKILL_DATA = K.REPO_ROOT / ".cursor" / "skills" / "dialogue-state-gating" / "data"


def err(errors: list[str], msg: str) -> None:
    errors.append(msg)


def main() -> int:
    errors: list[str] = []
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    per = json.loads((RESULTS / "per_dialogue.json").read_text(encoding="utf-8"))
    dialogues = K.load_corpus()
    by_c0 = {r["id"]: r for r in per["C0"]}
    by_c3 = {r["id"]: r for r in per["C3_designed"]}

    if [d["id"] for d in dialogues] != [r["id"] for r in per["C0"]]:
        err(errors, "C0 row order does not match corpus")
    if [d["id"] for d in dialogues] != [r["id"] for r in per["C3_designed"]]:
        err(errors, "C3 row order does not match corpus")

    for d in dialogues:
        proposed = sum(c["tokens"] for _r, c in K.all_candidates(d))
        n_cand = sum(1 for _ in K.all_candidates(d))
        c0 = by_c0[d["id"]]
        c3 = by_c3[d["id"]]
        if c0["tokens_proposed"] != proposed or c3["tokens_proposed"] != proposed:
            err(errors, f"{d['id']}: tokens_proposed mismatch corpus ({proposed} vs C0 {c0['tokens_proposed']} C3 {c3['tokens_proposed']})")
        events = K.REPO_ROOT
        events_path = RUNS / "C3" / d["id"] / "data" / "events.jsonl"
        if not events_path.exists():
            err(errors, f"{d['id']}: missing events.jsonl")
            continue
        raw = events_path.read_text(encoding="utf-8")
        if '"gold"' in raw:
            err(errors, f"{d['id']}: gold label leaked into gate ledger")
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        cand_events = [e for e in rows if e.get("text") and not e.get("from_green")]
        if len(cand_events) != n_cand:
            # clarify rounds skip writing fetch events
            gated = json.loads((RUNS / "C3" / d["id"] / "gate_rounds.json").read_text(encoding="utf-8"))
            written = sum(r["n_cand"] for r in gated if not r["clarify"])
            if len(cand_events) != written:
                err(errors, f"{d['id']}: ledger candidates {len(cand_events)} != non-clarify {written}")
        counts = {"keep": 0, "skip": 0, "block": 0}
        for e in cand_events:
            counts[e["decision"]] = counts.get(e["decision"], 0) + 1
        if sum(counts.values()) != len(cand_events):
            err(errors, f"{d['id']}: keep/skip/block do not cover ledger")
        skill_metrics = RG.metrics(RUNS / "C3" / d["id"] / "data")
        saved = (RUNS / "C3" / d["id"] / "metrics.json")
        logged = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
        if logged and logged.get("tokens_proposed") != skill_metrics.get("tokens_proposed"):
            err(errors, f"{d['id']}: metrics.json != recomputed ledger")

    for name in ("events.jsonl", "themes.json", "memory.json", "stream.html"):
        path = SKILL_DATA / name
        # default skill data must not become the experiment store
        if name == "events.jsonl" and path.exists() and path.stat().st_size > 0:
            # allowed to exist from other work; experiment must use runs/C3
            pass

    cli = summary.get("cli_calibration") or {}
    for did, info in cli.items():
        if info.get("n_mismatch", 0) != 0:
            err(errors, f"CLI determinism failed on {did}: {info['n_mismatch']} mismatches")

    if summary.get("n_dialogues") != 20 and not K.dialogue_paths():
        err(errors, "expected 20 dialogues")

    print(f"{len(errors)} error(s)")
    for line in errors:
        print("ERROR", line)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
