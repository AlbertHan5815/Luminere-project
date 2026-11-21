"""Write experiments/dialogues/MANIFEST.json with the SHA-256 of every frozen corpus file.

Usage:
  python experiments/harness/write_manifest.py          # write the manifest
  python experiments/harness/write_manifest.py --check  # exit 1 if any frozen file changed
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

MANIFEST = K.DIALOGUES_DIR / "MANIFEST.json"
EXTRA = ("GUIDELINE.md", "SCENARIO_SPEC.md", "AUTHORING.md")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def head_commit() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=K.REPO_ROOT, capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else "unknown"


def frozen_files() -> list[Path]:
    files = list(K.dialogue_paths())
    files += [K.DIALOGUES_DIR / name for name in EXTRA if (K.DIALOGUES_DIR / name).exists()]
    return files


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        bad = []
        for entry in manifest["files"]:
            path = K.REPO_ROOT / entry["path"]
            if not path.exists() or sha256(path) != entry["sha256"]:
                bad.append(entry["path"])
        listed = {entry["path"] for entry in manifest["files"]}
        unlisted = [p for p in K.dialogue_paths() if p.relative_to(K.REPO_ROOT).as_posix() not in listed]
        for path in bad:
            print(f"changed or missing since freeze: {path}")
        for path in unlisted:
            print(f"dialogue not in manifest: {path.name}")
        print("manifest OK" if not bad and not unlisted else "manifest check FAILED")
        return 1 if bad or unlisted else 0
    files = [
        {"path": p.relative_to(K.REPO_ROOT).as_posix(), "sha256": sha256(p), "bytes": p.stat().st_size}
        for p in frozen_files()
    ]
    payload = {
        "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_commit": head_commit(),
        "note": "Test corpus frozen before any gating replay of p01-p20. Do not edit these files after this "
                "manifest is written; label corrections from adjudication go into experiments/qa/gold_overrides.json.",
        "files": files,
    }
    MANIFEST.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {MANIFEST} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
