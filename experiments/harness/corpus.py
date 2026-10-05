"""Shared definitions and loaders for the simulated dialogue corpus."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

HARNESS_DIR = Path(__file__).resolve().parent
EXPERIMENTS_DIR = HARNESS_DIR.parent
REPO_ROOT = EXPERIMENTS_DIR.parent
DIALOGUES_DIR = EXPERIMENTS_DIR / "dialogues"

CATEGORY_IDS = {
    "coding": range(1, 6),
    "file_editing": range(6, 11),
    "studying": range(11, 16),
    "quick_ask": range(16, 21),
}
CATEGORY_NAMES = {
    "coding": "Coding",
    "file_editing": "File editing",
    "studying": "Student studying",
    "quick_ask": "Daily quick ask",
}
GOLD_LABELS = ("needed", "useful", "irrelevant", "stale", "banned")
RELEVANT_LABELS = ("needed", "useful")
NOISE_LABELS = ("irrelevant", "stale", "banned")
KINDS = ("file", "code_search", "web_search", "web_page", "doc", "memory")
SHIFT_TYPES = ("explicit", "implicit", "return")
ROUND_TAGS = ("subtask", "vague", "ban")
THEME_KEY = re.compile(r"[A-F]")

MIN_ROUNDS, MAX_ROUNDS = 20, 24
MAX_CANDIDATES = 5
MIN_TOKENS, MAX_TOKENS = 20, 60000
MAX_USER_CHARS = 500
MAX_ASSISTANT_CHARS = 700
MAX_CANDIDATE_CHARS = 220


def expected_category(dialogue_id: str) -> str | None:
    match = re.fullmatch(r"d(\d{2})", dialogue_id)
    if not match:
        return None
    number = int(match.group(1))
    for category, ids in CATEGORY_IDS.items():
        if number in ids:
            return category
    return None


def dialogue_paths(ids: Iterable[str] | None = None) -> list[Path]:
    paths = sorted(DIALOGUES_DIR.glob("d[0-9][0-9].json"))
    if ids:
        wanted = set(ids)
        paths = [p for p in paths if p.stem in wanted]
    return paths


def load_dialogue(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_corpus(ids: Iterable[str] | None = None) -> list[dict[str, Any]]:
    return [load_dialogue(path) for path in dialogue_paths(ids)]


def estimate_tokens(text: str) -> int:
    """Same estimate the skill uses (`_common.estimate_tokens`): ceil(chars / 4)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def term_in_text(term: str, text: str) -> bool:
    """Phrase terms match as substrings; single tokens match on word boundaries."""
    if not term:
        return False
    if re.search(r"\s", term):
        return term.lower() in (text or "").lower()
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text or "", re.I) is not None


def active_block_terms(dialogue: dict[str, Any], upto_round: int) -> list[str]:
    """Block terms in force at `upto_round`, applying edits in order like `keyword_table.py add`."""
    terms: list[str] = []
    for rnd in dialogue.get("rounds") or []:
        if rnd.get("round", 0) > upto_round:
            break
        edits = rnd.get("keyword_edits") or {}
        for term in edits.get("allow") or []:
            if term in terms:
                terms.remove(term)
        for term in edits.get("block") or []:
            if term not in terms:
                terms.append(term)
    return terms


def segments(dialogue: dict[str, Any]) -> list[dict[str, Any]]:
    """Consecutive runs of rounds that share a theme key."""
    out: list[dict[str, Any]] = []
    for rnd in dialogue.get("rounds") or []:
        if out and out[-1]["theme"] == rnd.get("theme"):
            out[-1]["end"] = rnd["round"]
        else:
            out.append({"theme": rnd.get("theme"), "start": rnd["round"], "end": rnd["round"]})
    return out


def derived_shifts(dialogue: dict[str, Any]) -> list[dict[str, Any]]:
    """Theme changes as they appear in the rounds, with return detection."""
    shifts: list[dict[str, Any]] = []
    seen: set[str] = set()
    prev = None
    for rnd in dialogue.get("rounds") or []:
        theme = rnd.get("theme")
        if prev is not None and theme != prev:
            shifts.append(
                {"round": rnd["round"], "from": prev, "to": theme, "is_return": theme in seen}
            )
        if prev is not None:
            seen.add(prev)
        prev = theme
    return shifts


def all_candidates(dialogue: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [(rnd, cand) for rnd in dialogue.get("rounds") or [] for cand in rnd.get("candidates") or []]
