"""Checks on paper/experiment.md. Exit 1 on failure."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

PAPER = K.REPO_ROOT / "paper" / "experiment.md"
TABLES = K.EXPERIMENTS_DIR / "results" / "tables.md"
FIRST_PERSON = re.compile(r"\b(I|we|my|mine|our|ours|me)\b", re.I)
HYP = re.compile(r"H([1-5]).{0,80}(not tested|not supported|supported)", re.I)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-tables-check", action="store_true")
    args = parser.parse_args()
    errors = []
    text = PAPER.read_text(encoding="utf-8")
    for m in FIRST_PERSON.finditer(text):
        # allow CI, Wilcoxon already excluded by word boundary; skip heading IDs
        ctx = text[max(0, m.start() - 20) : m.end() + 20]
        if m.group(1).lower() in {"i", "we", "my", "mine", "our", "ours", "me"}:
            errors.append(f"first person {m.group()!r} near {ctx!r}")
            if len(errors) > 8:
                break
    found = set()
    # verdict table rows
    for n in range(1, 6):
        if re.search(rf"H{n} .{{0,80}}(Not tested|Not supported|Narrowly supported)", text):
            found.add(n)
    if found != {1, 2, 3, 4, 5}:
        errors.append(f"missing hypothesis verdicts: have {sorted(found)}")

    for rel in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        if rel.startswith("http"):
            continue
        target = (PAPER.parent / rel.split("#")[0]).resolve()
        if rel.split("#")[0] and not target.exists():
            errors.append(f"broken link {rel}")

    must = ["111,652", "Cohen's kappa was 0.86", "360 false positives", "1,500"]
    for needle in must:
        if needle not in text:
            errors.append(f"missing expected number/phrase: {needle}")

    if not args.skip_tables_check:
        import subprocess

        proc = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "build_report.py"), "--check"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            errors.append(proc.stdout + proc.stderr)

    print(f"{len(errors)} error(s)")
    for line in errors:
        print("ERROR", line)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
