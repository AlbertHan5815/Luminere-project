"""Write experiments/dialogues/MANIFEST.json with SHA-256 of each frozen dialogue file."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    files = []
    for path in K.dialogue_paths():
        files.append({"path": f"experiments/dialogues/{path.name}", "sha256": sha256(path), "bytes": path.stat().st_size})
    extra = [K.DIALOGUES_DIR / "GUIDELINE.md"]
    for path in extra:
        files.append({"path": f"experiments/dialogues/{path.name}", "sha256": sha256(path), "bytes": path.stat().st_size})
    payload = {
        "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_commit": "aca8a854894795c3f5589ce98b41b27d82cc7d0a",
        "note": "Corpus frozen before any gating replay. Do not edit d01-d20.json after this file is written.",
        "files": files,
    }
    dest = K.DIALOGUES_DIR / "MANIFEST.json"
    dest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {dest} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
