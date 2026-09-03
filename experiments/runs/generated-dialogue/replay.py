"""Replay the generated dialogue through the skill CLI (not in-process)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANSCRIPT = HERE / "transcript.json"
DATA_DIR = HERE / "data"
SKILL = HERE.parents[2] / ".cursor" / "skills" / "dialogue-state-gating"
PIPELINE = SKILL / "scripts" / "pipeline.py"
KEYWORD_TABLE = SKILL / "scripts" / "keyword_table.py"


def run(script: Path, args: list[str]) -> dict:
    proc = subprocess.run(
        [sys.executable, str(script), "--data-dir", str(DATA_DIR), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(proc.stdout)


def main() -> int:
    dialogue = json.loads(TRANSCRIPT.read_text(encoding="utf-8"))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    run(PIPELINE, ["reset"])
    keywords = dialogue["keywords"]
    add_args: list[str] = ["add"]
    for term in keywords.get("allow") or []:
        add_args.extend(["--allow", term])
    for term in keywords.get("block") or []:
        add_args.extend(["--block", term])
    for src, dst in (keywords.get("aliases") or {}).items():
        add_args.extend(["--alias", src, dst])
    run(KEYWORD_TABLE, add_args)

    transcript = []
    for turn in dialogue["turns"]:
        result = run(
            PIPELINE,
            ["turn", "--text", turn["text"], "--scorer", dialogue["scorer"]],
        )
        fetches = []
        if not (result.get("clarify") or {}).get("ask"):
            for cand in turn["fetches"]:
                fetches.append(
                    run(
                        PIPELINE,
                        [
                            "fetch",
                            "--text",
                            cand["text"],
                            "--tokens",
                            str(cand["tokens"]),
                            "--scorer",
                            dialogue["scorer"],
                        ],
                    )
                )
        transcript.append({"turn": result, "fetches": fetches})

    vis = run(PIPELINE, ["visualize", "--out", str(HERE / "stream.html"), "--title", dialogue["title"]])
    metrics = run(PIPELINE, ["metrics"])
    payload = {
        "ok": True,
        "id": dialogue["id"],
        "data_dir": str(DATA_DIR),
        "stream": vis.get("out"),
        "metrics": metrics,
        "transcript": transcript,
    }
    (HERE / "replay.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
