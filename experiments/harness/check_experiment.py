"""Checks on paper/experiment.md and paper/conclusion.md. Exit 1 on failure."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

PAPER = K.REPO_ROOT / "paper" / "experiment.md"
CONCLUSION = K.REPO_ROOT / "paper" / "conclusion.md"
FIRST_PERSON = re.compile(r"\b(I|we|my|mine|our|ours|me)\b", re.I)


def scan_first_person(text: str, label: str, errors: list[str]) -> None:
    for m in FIRST_PERSON.finditer(text):
        ctx = text[max(0, m.start() - 20) : m.end() + 20]
        errors.append(f"{label} first person {m.group()!r} near {ctx!r}")
        if sum(1 for e in errors if "first person" in e) > 8:
            break


def hypothesis_verdicts(text: str) -> set[int]:
    found: set[int] = set()
    for n in range(1, 6):
        if re.search(rf"H{n} .{{0,80}}(Not tested|Not supported|Narrowly supported)", text):
            found.add(n)
    return found


def check_links(text: str, base: Path, errors: list[str]) -> None:
    for rel in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        if rel.startswith("http"):
            continue
        target = (base.parent / rel.split("#")[0]).resolve()
        if rel.split("#")[0] and not target.exists():
            errors.append(f"broken link {rel}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-tables-check", action="store_true")
    args = parser.parse_args()
    errors: list[str] = []
    text = PAPER.read_text(encoding="utf-8")

    if not CONCLUSION.is_file():
        errors.append("missing paper/conclusion.md")
        print(f"{len(errors)} error(s)")
        for line in errors:
            print("ERROR", line)
        return 1

    conclusion = CONCLUSION.read_text(encoding="utf-8")
    scan_first_person(conclusion, "conclusion.md", errors)

    found = hypothesis_verdicts(conclusion)
    if found != {1, 2, 3, 4, 5}:
        errors.append(f"missing hypothesis verdicts in conclusion.md: have {sorted(found)}")

    if "conclusion.md" not in text:
        errors.append("experiment.md missing pointer to conclusion.md")

    check_links(text, PAPER, errors)
    check_links(conclusion, CONCLUSION, errors)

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
