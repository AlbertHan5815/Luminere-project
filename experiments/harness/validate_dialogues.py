"""Validate a simulated dialogue corpus against its authoring guideline.

p-numbered dialogues follow experiments/dialogues/GUIDELINE.md (v4, programming only);
d-numbered dialogues (dev set and archive) follow the archived v3 guideline.

Usage:
  python experiments/harness/validate_dialogues.py [--only p01 p02] [--corpus]
                                                   [--dir DIR | --dev | --archive]
                                                   [--show-shifts] [--json OUT]
Exit code 1 if any error is found.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K

THEME_COUNTS = {"quick_ask": (3, 6)}
DEFAULT_THEME_COUNT = (2, 4)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_dialogue(path: Path) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    did = path.stem

    def err(msg: str) -> None:
        errors.append(f"{did}: {msg}")

    def warn(msg: str) -> None:
        warnings.append(f"{did}: {msg}")

    try:
        d = K.load_dialogue(path)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return [f"{did}: invalid JSON ({exc})"], [], {}

    v4 = not K.is_legacy(did)
    required = ("id", "category", "title", "setting", "themes", "shifts", "rounds")
    if v4:
        required = required + ("stack",)
    for key in required:
        if key not in d:
            err(f"missing top-level key '{key}'")
    if errors:
        return errors, warnings, {}

    if d["id"] != did:
        err(f"id '{d['id']}' does not match file name")
    expected = K.expected_category(did)
    if d["category"] != expected:
        err(f"category '{d['category']}' should be '{expected}'")
    for key in ("title", "setting") + (("stack",) if v4 else ()):
        if not isinstance(d[key], str) or not d[key].strip():
            err(f"'{key}' must be a non-empty string")

    themes = d["themes"]
    if not isinstance(themes, dict):
        err("'themes' must be an object")
        return errors, warnings, {}
    low, high = THEME_COUNTS.get(d["category"], DEFAULT_THEME_COUNT)
    if not low <= len(themes) <= high:
        err(f"{len(themes)} themes; expected {low}-{high} for {d['category']}")
    keys = sorted(themes)
    if keys != [chr(ord("A") + i) for i in range(len(keys))]:
        err(f"theme keys must be consecutive from A, got {keys}")
    for key, desc in themes.items():
        if not isinstance(desc, str) or not desc.strip():
            err(f"theme {key} needs a description")
        elif v4 and len(desc) > 200:
            err(f"theme {key} description is {len(desc)} characters (max 200)")

    rounds = d["rounds"]
    if not isinstance(rounds, list):
        err("'rounds' must be a list")
        return errors, warnings, {}
    if not K.MIN_ROUNDS <= len(rounds) <= K.MAX_ROUNDS:
        err(f"{len(rounds)} rounds; expected {K.MIN_ROUNDS}-{K.MAX_ROUNDS}")

    visited: set[str] = set()
    user_texts: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    tags_seen: Counter[str] = Counter()
    tokens_total = 0
    n_candidates = 0
    empty_rounds = 0
    block_terms: list[str] = []
    stale_rounds: set[int] = set()

    for index, rnd in enumerate(rounds, start=1):
        if not isinstance(rnd, dict):
            err(f"round #{index} is not an object")
            continue
        r = rnd.get("round")
        if r != index:
            err(f"round #{index} has round number {r!r}")
            r = index
        theme = rnd.get("theme")
        if theme not in themes:
            err(f"r{r}: theme {theme!r} is not declared")
        for field, limit in (("user", K.MAX_USER_CHARS), ("assistant", K.MAX_ASSISTANT_CHARS)):
            value = rnd.get(field)
            if not isinstance(value, str) or not value.strip():
                err(f"r{r}: '{field}' must be a non-empty string")
            elif len(value) > limit:
                err(f"r{r}: '{field}' is {len(value)} characters (max {limit})")
        user = rnd.get("user") or ""
        user_texts[user.strip().lower()] += 1

        tags = rnd.get("tags") or []
        if not isinstance(tags, list) or any(t not in K.ROUND_TAGS for t in tags):
            err(f"r{r}: tags must be a list drawn from {K.ROUND_TAGS}")
            tags = []
        tags_seen.update(tags)

        edits = rnd.get("keyword_edits") or {}
        if not isinstance(edits, dict) or set(edits) - {"block", "allow"}:
            err(f"r{r}: keyword_edits may only contain 'block' and 'allow'")
            edits = {}
        for bucket in ("block", "allow"):
            terms = edits.get(bucket) or []
            if not isinstance(terms, list) or any(not isinstance(t, str) or not t.strip() for t in terms):
                err(f"r{r}: keyword_edits.{bucket} must be a list of non-empty strings")
                continue
            for term in terms:
                if not K.term_in_text(term, user):
                    err(f"r{r}: {bucket} term {term!r} does not appear in the user message")
                if bucket == "block" and term not in block_terms:
                    block_terms.append(term)
        has_block = bool(edits.get("block"))
        if has_block != ("ban" in tags):
            err(f"r{r}: the 'ban' tag and keyword_edits.block must appear together")
        blocked = K.active_block_terms(d, r)

        cands = rnd.get("candidates") or []
        if not isinstance(cands, list):
            err(f"r{r}: candidates must be a list")
            cands = []
        if len(cands) > K.MAX_CANDIDATES:
            err(f"r{r}: {len(cands)} candidates (max {K.MAX_CANDIDATES})")
        if not cands:
            empty_rounds += 1
        for k, cand in enumerate(cands, start=1):
            cid = f"{did}-r{r:02d}-c{k}"
            if not isinstance(cand, dict):
                err(f"{cid}: candidate is not an object")
                continue
            if cand.get("id") != cid:
                err(f"{cid}: id is {cand.get('id')!r}")
            kind = cand.get("kind")
            if kind not in K.KINDS:
                err(f"{cid}: kind {kind!r} not in {K.KINDS}")
            text = cand.get("text")
            if not isinstance(text, str) or not text.strip():
                err(f"{cid}: text must be a non-empty string")
                text = ""
            elif len(text) > K.MAX_CANDIDATE_CHARS:
                err(f"{cid}: text is {len(text)} characters (max {K.MAX_CANDIDATE_CHARS})")
            if v4 and text and kind in K.DESCRIPTOR_PATTERNS and not K.DESCRIPTOR_PATTERNS[kind].match(text):
                err(f"{cid}: {kind} text must look like '{K.DESCRIPTOR_FORMATS[kind]}', got {text[:60]!r}")
            tokens = cand.get("tokens")
            if not _is_int(tokens) or not K.MIN_TOKENS <= tokens <= K.MAX_TOKENS:
                err(f"{cid}: tokens {tokens!r} must be an integer in {K.MIN_TOKENS}-{K.MAX_TOKENS}")
                tokens = 0
            c_theme = cand.get("theme")
            if c_theme not in set(themes) | {"none", "*"}:
                err(f"{cid}: theme {c_theme!r} must be a theme key, 'none', or '*'")
            gold = cand.get("gold")
            if gold not in K.GOLD_LABELS:
                err(f"{cid}: gold {gold!r} not in {K.GOLD_LABELS}")
                continue
            hits = [t for t in blocked if K.term_in_text(t, text)]
            if hits and gold != "banned":
                err(f"{cid}: text contains blocked term {hits[0]!r} but gold is '{gold}'")
            if gold == "banned" and not hits:
                err(f"{cid}: gold 'banned' but no term blocked so far appears (blocked: {blocked})")
            if gold in K.RELEVANT_LABELS and c_theme not in (theme, "*"):
                err(f"{cid}: '{gold}' must serve the current theme {theme} (or '*'), not {c_theme!r}")
            if gold == "stale":
                if c_theme == theme or c_theme not in visited:
                    err(f"{cid}: 'stale' needs an earlier, non-current theme; got {c_theme!r}")
                else:
                    stale_rounds.add(r)
            if gold == "irrelevant" and c_theme != "none":
                err(f"{cid}: 'irrelevant' must use theme 'none'")
            labels[gold] += 1
            kinds[kind] += 1
            tokens_total += tokens
            n_candidates += 1
        if theme in themes:
            visited.add(theme)

    for text, count in user_texts.items():
        if count > 1:
            err(f"user message repeated {count} times: {text[:60]!r}")

    derived = K.derived_shifts(d)
    declared = d["shifts"] if isinstance(d["shifts"], list) else []
    if not isinstance(d["shifts"], list):
        err("'shifts' must be a list")
    declared_keys = []
    for item in declared:
        if not isinstance(item, dict):
            err("each shift must be an object")
            continue
        if item.get("type") not in K.SHIFT_TYPES:
            err(f"shift at r{item.get('round')}: type {item.get('type')!r} not in {K.SHIFT_TYPES}")
        declared_keys.append((item.get("round"), item.get("from"), item.get("to")))
    derived_keys = [(s["round"], s["from"], s["to"]) for s in derived]
    if declared_keys != derived_keys:
        err(f"declared shifts {declared_keys} do not match theme changes in rounds {derived_keys}")
    else:
        for item, shift in zip(declared, derived):
            if shift["is_return"] and item.get("type") != "return":
                err(f"shift at r{shift['round']}: theme {shift['to']} was active earlier, so type must be 'return'")
            if not shift["is_return"] and item.get("type") == "return":
                err(f"shift at r{shift['round']}: type 'return' but theme {shift['to']} is new")
    if not derived:
        err("no theme shift")

    windows = [{shift["round"], shift["round"] + 1, shift["round"] + 2} for shift in derived]
    covered = [bool(window & stale_rounds) for window in windows]
    if derived and not any(covered):
        err("no stale candidate within 3 rounds after any shift")
    for shift, ok in zip(derived, covered):
        if not ok:
            warn(f"no stale candidate within 3 rounds after the shift at r{shift['round']}")
    if labels["needed"] < 8:
        warn(f"only {labels['needed']} 'needed' candidates")
    if empty_rounds > 10:
        warn(f"{empty_rounds} rounds have no candidates")

    shift_types = Counter(item.get("type") for item in declared)
    stats = {
        "id": did,
        "category": d.get("category"),
        "title": d.get("title"),
        "rounds": len(rounds),
        "themes": len(themes),
        "shifts": len(derived),
        "shift_types": dict(shift_types),
        "candidates": n_candidates,
        "candidate_tokens": tokens_total,
        "labels": {label: labels[label] for label in K.GOLD_LABELS},
        "kinds": {kind: kinds[kind] for kind in K.KINDS},
        "tags": {tag: tags_seen[tag] for tag in K.ROUND_TAGS},
        "block_terms": block_terms,
        "empty_rounds": empty_rounds,
    }
    return errors, warnings, stats


V3_QUOTAS = {
    "dialogues with a return shift": 3,
    "dialogues with a ban": 3,
    "explicit shifts": 5,
    "implicit shifts": 5,
    "subtask rounds": 10,
    "vague rounds": 3,
}
V4_QUOTAS = {
    "dialogues with a return shift": 6,
    "dialogues with a ban": 6,
    "explicit shifts": 8,
    "implicit shifts": 8,
    "subtask rounds": 20,
    "vague rounds": 5,
    "dialogues with 3-4 themes": 8,
}


def corpus_counts(stats: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "dialogues with a return shift": sum(1 for s in stats if s["shift_types"].get("return")),
        "dialogues with a ban": sum(1 for s in stats if s["block_terms"]),
        "explicit shifts": sum(s["shift_types"].get("explicit", 0) for s in stats),
        "implicit shifts": sum(s["shift_types"].get("implicit", 0) for s in stats),
        "subtask rounds": sum(s["tags"]["subtask"] for s in stats),
        "vague rounds": sum(s["tags"]["vague"] for s in stats),
        "dialogues with 3-4 themes": sum(1 for s in stats if 3 <= s["themes"] <= 4),
    }


def check_corpus(stats: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    ids = [s["id"] for s in stats]
    legacy = bool(ids) and all(K.is_legacy(i) for i in ids)
    prefix = "d" if legacy else "p"
    expected = [f"{prefix}{i:02d}" for i in range(1, 21)]
    if ids != expected:
        missing = sorted(set(expected) - set(ids))
        errors.append(f"corpus: expected {prefix}01-{prefix}20, missing {missing}")
    if not legacy:
        per_category = Counter(s["category"] for s in stats)
        for category in K.CATEGORY_IDS:
            if per_category[category] != 5:
                errors.append(f"corpus: {per_category[category]} '{category}' dialogues (need 5)")
    counts = corpus_counts(stats)
    for name, minimum in (V3_QUOTAS if legacy else V4_QUOTAS).items():
        if counts[name] < minimum:
            errors.append(f"corpus: {name} = {counts[name]} (need at least {minimum})")
    return errors


def check_spec(path: Path, spec: dict[str, dict[str, Any]]) -> list[str]:
    """Compare one dialogue with its row in SCENARIO_SPEC.md."""
    d = K.load_dialogue(path)
    did = d.get("id", path.stem)
    entry = spec.get(did)
    if entry is None:
        return [f"{did}: not in SCENARIO_SPEC.md"]
    errors: list[str] = []
    for key in ("category", "stack"):
        if d.get(key) != entry[key]:
            errors.append(f"{did}: {key} {d.get(key)!r} differs from spec {entry[key]!r}")
    if sorted(d.get("themes") or {}) != sorted(entry["themes"]):
        errors.append(f"{did}: theme keys {sorted(d.get('themes') or {})} differ from spec {sorted(entry['themes'])}")
    rounds = d.get("rounds") or []
    if len(rounds) != entry["rounds"]:
        errors.append(f"{did}: {len(rounds)} rounds, spec has {entry['rounds']}")
    for rnd in rounds:
        want = K.spec_theme_of_round(entry, rnd.get("round", 0))
        if rnd.get("theme") != want:
            errors.append(f"{did}: r{rnd.get('round')} theme {rnd.get('theme')!r}, spec has {want!r}")
    declared = {str(s.get("round")): s.get("type") for s in d.get("shifts") or []}
    if declared != entry["shift_types"]:
        errors.append(f"{did}: shifts {declared} differ from spec {entry['shift_types']}")
    tagged = {tag: sorted(r["round"] for r in rounds if tag in (r.get("tags") or [])) for tag in K.ROUND_TAGS}
    if tagged["subtask"] != sorted(entry["subtask_rounds"]):
        errors.append(f"{did}: subtask rounds {tagged['subtask']}, spec has {entry['subtask_rounds']}")
    if tagged["vague"] != sorted(entry["vague_rounds"]):
        errors.append(f"{did}: vague rounds {tagged['vague']}, spec has {entry['vague_rounds']}")
    ban = entry.get("ban")
    want_ban = [ban["round"]] if ban else []
    if tagged["ban"] != want_ban:
        errors.append(f"{did}: ban rounds {tagged['ban']}, spec has {want_ban}")
    if ban:
        rnd = next((r for r in rounds if r.get("round") == ban["round"]), {})
        terms = [t.lower() for t in ((rnd.get("keyword_edits") or {}).get("block") or [])]
        if ban["term"].lower() not in terms:
            errors.append(f"{did}: r{ban['round']} must block {ban['term']!r}")
        later = [c for r in rounds if r.get("round", 0) > ban["round"] for c in r.get("candidates") or []
                 if c.get("gold") == "banned"]
        if not later:
            errors.append(f"{did}: no banned candidate after the ban in r{ban['round']}")
    return errors


def spec_totals(spec: dict[str, dict[str, Any]]) -> dict[str, int]:
    types = Counter(t for e in spec.values() for t in e["shift_types"].values())
    return {
        "rounds": sum(e["rounds"] for e in spec.values()),
        "explicit shifts": types["explicit"],
        "implicit shifts": types["implicit"],
        "return shifts": types["return"],
        "dialogues with a return shift": sum(1 for e in spec.values() if "return" in e["shift_types"].values()),
        "dialogues with a ban": sum(1 for e in spec.values() if e.get("ban")),
        "subtask rounds": sum(len(e["subtask_rounds"]) for e in spec.values()),
        "vague rounds": sum(len(e["vague_rounds"]) for e in spec.values()),
        "dialogues with 3-4 themes": sum(1 for e in spec.values() if 3 <= len(e["themes"]) <= 4),
    }


def show_shifts(path: Path) -> None:
    d = K.load_dialogue(path)
    rounds = {rnd["round"]: rnd for rnd in d["rounds"]}
    declared = {item["round"]: item for item in d.get("shifts") or []}
    print(f"\n=== {d['id']} ({d['category']}): {d['title']}")
    for key, desc in d["themes"].items():
        print(f"    theme {key}: {desc}")
    for shift in K.derived_shifts(d):
        r = shift["round"]
        kind = (declared.get(r) or {}).get("type", "?")
        print(f"\n  --- shift at r{r}: {shift['from']} -> {shift['to']} ({kind})")
        for number in (r - 1, r, r + 1):
            rnd = rounds.get(number)
            if not rnd:
                continue
            tags = ",".join(rnd.get("tags") or [])
            print(f"  r{number} [{rnd['theme']}]{' {' + tags + '}' if tags else ''} USER: {rnd['user']}")
            for cand in rnd.get("candidates") or []:
                print(f"      - {cand['gold']:<10} {cand['kind']:<11} {cand['tokens']:>6}  {cand['text']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", help="dialogue ids to check, e.g. p01 p02")
    parser.add_argument("--corpus", action="store_true", help="also run corpus-wide checks")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--dir", help="dialogue folder (default: experiments/dialogues)")
    source.add_argument("--dev", action="store_true", help="validate experiments/dev")
    source.add_argument("--archive", action="store_true", help="validate the archived mixed pilot")
    parser.add_argument("--show-shifts", action="store_true", help="print the rounds around every shift")
    parser.add_argument("--spec", action="store_true", help="also compare each dialogue with SCENARIO_SPEC.md")
    parser.add_argument("--spec-totals", action="store_true", help="print the corpus totals the spec implies")
    parser.add_argument("--json", help="write per-dialogue statistics to this path")
    args = parser.parse_args(argv)

    if args.spec_totals:
        print(json.dumps(spec_totals(K.load_spec()), indent=2))
        return 0

    folder = Path(args.dir) if args.dir else K.DEV_DIR if args.dev else K.ARCHIVE_DIALOGUES_DIR if args.archive else None
    paths = K.dialogue_paths(args.only, folder)
    if not paths:
        print("no dialogue files found")
        return 1
    errors: list[str] = []
    warnings: list[str] = []
    stats: list[dict[str, Any]] = []
    for path in paths:
        e, w, s = check_dialogue(path)
        errors.extend(e)
        warnings.extend(w)
        if s:
            stats.append(s)
    if args.corpus:
        errors.extend(check_corpus(stats))
    if args.spec:
        spec = K.load_spec()
        for path in paths:
            errors.extend(check_spec(path, spec))

    if args.show_shifts:
        for path in paths:
            show_shifts(path)
        print()

    print(f"{'id':<5}{'category':<14}{'rounds':>7}{'themes':>7}{'shifts':>7}{'cands':>7}{'tokens':>9}"
          f"{'need':>6}{'use':>5}{'irr':>5}{'stale':>6}{'ban':>5}")
    for s in stats:
        lab = s["labels"]
        print(f"{s['id']:<5}{s['category']:<14}{s['rounds']:>7}{s['themes']:>7}{s['shifts']:>7}"
              f"{s['candidates']:>7}{s['candidate_tokens']:>9}{lab['needed']:>6}{lab['useful']:>5}"
              f"{lab['irrelevant']:>5}{lab['stale']:>6}{lab['banned']:>5}")
    if args.corpus and stats:
        counts = corpus_counts(stats)
        print("corpus counts: " + ", ".join(f"{name} {value}" for name, value in counts.items()))
    for line in warnings:
        print(f"WARNING {line}")
    for line in errors:
        print(f"ERROR   {line}")
    print(f"{len(stats)} dialogue(s), {len(errors)} error(s), {len(warnings)} warning(s)")

    if args.json:
        Path(args.json).write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
