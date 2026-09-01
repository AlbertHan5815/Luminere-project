"""Shared paths, state I/O, scoring, and config for the dialogue-state gate.

Scoring lives here so SKILL.md never has to restate the method.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any, Iterable

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_ROOT / "scripts"
DEFAULT_DATA_DIR = SKILL_ROOT / "data"

RANK_WEIGHTS = {
    "recency": 0.4,
    "emphasis": 0.3,
    "unfinished": 0.2,
    "allow": 0.1,
}
BLOCK_PENALTY = 0.5
DEFAULT_TAU = {"lexical": 0.35, "embedding": 0.40}
CLARIFY_TAU = 0.28
DEFAULT_BUDGET = 4000
MAX_SNIPPET_TOKENS = 1500
REDUNDANT_JACCARD = 0.85
BUDGET_SHARES = (0.50, 0.30, 0.20)
SHIFT_COSINE = 0.35
THEME_ATTACH = 0.32
NGRAM_DIM = 256
NGRAM_N = 3

STOP = {
    "the", "a", "an", "to", "of", "and", "or", "for", "with", "this", "that",
    "please", "can", "you", "i", "we", "my", "our", "it", "is", "be", "on",
    "in", "at", "as", "by", "from", "do", "not", "don't", "just", "now",
    "then", "than", "but", "if", "so", "use", "using", "used", "me", "your",
    "find", "why", "how", "what", "check", "forget", "instead", "ignore",
    "restyle", "switch", "focus", "implement", "debug", "build", "style",
}

SHIFT_CUES = re.compile(
    r"\b(forget|instead|ignore|pivot|restyle|switch\s+to|rather\s+than|"
    r"do\s+not\s+use|don't\s+use|new\s+(task|goal|focus)|focus\s+on|"
    r"never\s+mind|drop\s+that|abandon)\b",
    re.I,
)
FILE_LIKE = re.compile(r"[\w./\\-]+\.(?:tsx|jsx|py|ts|js|md|json|css)\b", re.I)

_st_model = None
_st_tried = False


def data_dir(override: str | None = None) -> Path:
    path = Path(override) if override else DEFAULT_DATA_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def path_keywords(d: Path) -> Path:
    return d / "keywords.json"


def path_themes(d: Path) -> Path:
    return d / "themes.json"


def path_memory(d: Path) -> Path:
    return d / "memory.json"


def path_events(d: Path) -> Path:
    return d / "events.jsonl"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists() or path.stat().st_size == 0:
        return default
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def emit(payload: Any) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        print(text)
    except UnicodeEncodeError:
        print(json.dumps(payload, indent=2, ensure_ascii=True))


def empty_keywords() -> dict[str, Any]:
    return {"allow": [], "block": [], "aliases": {}}


def empty_themes() -> dict[str, Any]:
    return {"turn": 0, "nodes": [], "edges": []}


def empty_memory() -> dict[str, Any]:
    return {
        "working": {
            "theme_ids": [],
            "green_fragments": [],
            "budget_total": DEFAULT_BUDGET,
            "budget_used": {"1": 0, "2": 0, "3": 0},
        },
        "session": {
            "abandoned_theme_ids": [],
        },
        "last_p1_id": None,
        "last_turn_text": "",
        "scorer": "lexical",
        "tau": dict(DEFAULT_TAU),
        "clarify_tau": CLARIFY_TAU,
        "rank_weights": dict(RANK_WEIGHTS),
    }


def load_keywords(d: Path) -> dict[str, Any]:
    data = load_json(path_keywords(d), empty_keywords())
    data.setdefault("allow", [])
    data.setdefault("block", [])
    data.setdefault("aliases", {})
    return data


def load_themes(d: Path) -> dict[str, Any]:
    data = load_json(path_themes(d), empty_themes())
    data.setdefault("turn", 0)
    data.setdefault("nodes", [])
    data.setdefault("edges", [])
    return data


def load_memory(d: Path) -> dict[str, Any]:
    data = load_json(path_memory(d), empty_memory())
    base = empty_memory()
    base.update({k: data.get(k, v) for k, v in base.items()})
    base["working"] = {**empty_memory()["working"], **data.get("working", {})}
    base["session"] = {**empty_memory()["session"], **data.get("session", {})}
    base["tau"] = {**DEFAULT_TAU, **data.get("tau", {})}
    return base


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def tokenize(text: str) -> list[str]:
    return [tok for tok in re.findall(r"[A-Za-z][A-Za-z0-9_\-]{1,}", text.lower())]


def content_tokens(text: str) -> list[str]:
    return [tok for tok in tokenize(text) if tok not in STOP]


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def apply_aliases(text: str, aliases: dict[str, str]) -> str:
    out = text
    for src, dst in sorted(aliases.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(re.escape(src), dst, out, flags=re.I)
    return out


def _span_iter(text: str, term: str):
    if not term:
        return
    if re.search(r"\s", term):
        pattern = re.compile(re.escape(term), re.I)
    else:
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.I)
    for match in pattern.finditer(text):
        yield match.start(), match.end(), match.group(0)


def keyword_hits(text: str, keywords: dict[str, Any]) -> list[dict[str, Any]]:
    aliases = keywords.get("aliases") or {}
    expanded = apply_aliases(text, aliases)
    hits: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, int]] = set()
    for kind in ("block", "allow"):
        for term in keywords.get(kind) or []:
            search_terms = [term]
            for src, dst in aliases.items():
                if dst.lower() == term.lower():
                    search_terms.append(src)
            for probe in search_terms:
                for start, end, matched in _span_iter(expanded, probe):
                    key = (kind, term.lower(), start, end)
                    if key in seen:
                        continue
                    seen.add(key)
                    hits.append(
                        {
                            "kind": kind,
                            "term": term,
                            "matched": matched,
                            "start": start,
                            "end": end,
                        }
                    )
    hits.sort(key=lambda h: (h["start"], 0 if h["kind"] == "block" else 1))
    return hits


def _stable_hash(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16)


def ngram_vector(text: str, dim: int = NGRAM_DIM, n: int = NGRAM_N) -> list[float]:
    vec = [0.0] * dim
    norm = " ".join((text or "").lower().split())
    if not norm:
        return vec
    padded = f"  {norm}  "
    for i in range(max(0, len(padded) - n + 1)):
        gram = padded[i : i + n]
        digest = _stable_hash(gram)
        vec[digest % dim] += 1.0
        vec[(digest // dim) % dim] -= 0.5
    norm_l2 = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm_l2 for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return float(sum(x * y for x, y in zip(a, b)))


def ngram_cosine(a: str, b: str) -> float:
    return max(0.0, cosine(ngram_vector(a), ngram_vector(b)))


def _sentence_transformer():
    global _st_model, _st_tried
    if _st_tried:
        return _st_model
    _st_tried = True
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        _st_model = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        _st_model = None
    return _st_model


def embedding_cosine(a: str, b: str) -> float:
    model = _sentence_transformer()
    if model is None:
        return ngram_cosine(a, b)
    va, vb = model.encode([a or "", b or ""], normalize_embeddings=True)
    return float(max(0.0, sum(float(x) * float(y) for x, y in zip(va, vb))))


def encoder_name() -> str:
    return "sentence-transformers:all-MiniLM-L6-v2" if _sentence_transformer() else "hashed-char-ngram"


def lexical_overlap(text: str, label: str) -> float:
    return jaccard(content_tokens(text), content_tokens(label))


def ranked_weight(priority: int) -> float:
    if priority <= 1:
        return 1.0
    if priority == 2:
        return 0.6
    if priority == 3:
        return 0.35
    return 0.2


def score_snippet(
    text: str,
    ranked_themes: list[dict[str, Any]],
    keywords: dict[str, Any],
    scorer: str,
) -> tuple[float, dict[str, Any]]:
    hits = keyword_hits(text, keywords)
    allow_hits = [h for h in hits if h["kind"] == "allow"]
    allow_boost = min(1.0, 1.0 if allow_hits else 0.0)
    best = 0.0
    best_theme = None
    details: list[dict[str, Any]] = []
    for index, theme in enumerate(ranked_themes[:5]):
        priority = index + 1
        label = theme.get("label") or ""
        if scorer == "embedding":
            sim = embedding_cosine(text, label)
        else:
            sim = max(lexical_overlap(text, label), ngram_cosine(text, label) * 0.5)
        weighted = sim * ranked_weight(priority)
        details.append(
            {
                "theme_id": theme.get("id"),
                "priority": priority,
                "similarity": round(sim, 4),
                "weighted": round(weighted, 4),
            }
        )
        if weighted > best:
            best = weighted
            best_theme = theme
    combined = min(1.0, 0.65 * best + 0.35 * allow_boost)
    meta = {
        "best": round(best, 4),
        "allow_boost": round(allow_boost, 4),
        "theme_id": (best_theme or {}).get("id"),
        "theme_label": (best_theme or {}).get("label"),
        "priority": next(
            (d["priority"] for d in details if d["theme_id"] == (best_theme or {}).get("id")),
            3,
        ),
        "per_theme": details,
        "encoder": encoder_name() if scorer == "embedding" else "lexical",
    }
    return combined, meta


def extract_theme_candidates(text: str) -> list[str]:
    found: list[str] = []
    for match in re.finditer(r'["“](.+?)["”]', text):
        found.append(match.group(1).strip())
    cue = re.compile(
        r"(?:focus on|implement|fix|restyle|switch to|about|regarding|"
        r"debug|check|build|style)\s+(.{3,80}?)(?:[.!?,]|$)",
        re.I,
    )
    for match in cue.finditer(text):
        found.append(match.group(1).strip())
    for match in FILE_LIKE.finditer(text):
        found.append(match.group(0))
    cleaned: list[str] = []
    seen: set[str] = set()
    first = re.split(r"[.!?]", text, maxsplit=1)[0]
    if first:
        words = content_tokens(first)
        if words:
            found.append(" ".join(words[:6]))
    for item in found:
        label = re.sub(r"\s+", " ", item).strip(" .,-")
        label = re.sub(r"^(the|a|an)\s+", "", label, flags=re.I)
        label = re.split(r"\s+in\s+", label, maxsplit=1)[0].strip()
        key = label.lower()
        if len(label) < 3 or key in seen:
            continue
        seen.add(key)
        cleaned.append(label[:80])
    if not cleaned:
        words = content_tokens(text)[:8]
        fallback = " ".join(words) if words else text.strip()[:60]
        if fallback:
            cleaned.append(fallback)
    return cleaned


def next_theme_id(nodes: list[dict[str, Any]]) -> str:
    nums = []
    for node in nodes:
        match = re.fullmatch(r"t(\d+)", str(node.get("id", "")))
        if match:
            nums.append(int(match.group(1)))
    return f"t{(max(nums) + 1) if nums else 1}"


def recency_score(node: dict[str, Any], turn: int) -> float:
    age = max(0, turn - int(node.get("last_mention_turn") or turn))
    return max(0.0, 1.0 - age / 10.0)


def emphasis_score(node: dict[str, Any]) -> float:
    if node.get("pinned"):
        return 1.0
    mentions = int(node.get("mention_count") or 1)
    return min(1.0, mentions / 5.0)


def allow_hit_score(label: str, keywords: dict[str, Any]) -> float:
    hits = [h for h in keyword_hits(label, keywords) if h["kind"] == "allow"]
    return min(1.0, 0.5 * len(hits) if hits else 0.0)


def block_penalty_score(label: str, keywords: dict[str, Any]) -> float:
    hits = [h for h in keyword_hits(label, keywords) if h["kind"] == "block"]
    return BLOCK_PENALTY if hits else 0.0


def rank_themes(
    themes: dict[str, Any],
    keywords: dict[str, Any],
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    weights = weights or RANK_WEIGHTS
    turn = int(themes.get("turn") or 1)
    scored: list[dict[str, Any]] = []
    for node in themes.get("nodes") or []:
        if node.get("status") == "abandoned":
            continue
        if node.get("role") == "subtopic" and not node.get("pinned"):
            continue
        rec = recency_score(node, turn)
        emp = emphasis_score(node)
        unfinished = 1.0 if node.get("unfinished", True) else 0.0
        allow_s = allow_hit_score(node.get("label") or "", keywords)
        penalty = block_penalty_score(node.get("label") or "", keywords)
        score = (
            weights["recency"] * rec
            + weights["emphasis"] * emp
            + weights["unfinished"] * unfinished
            + weights["allow"] * allow_s
            - penalty
        )
        row = dict(node)
        row["rank_score"] = round(score, 4)
        scored.append(row)
    scored.sort(key=lambda n: (-n["rank_score"], n.get("id") or ""))
    total = sum(BUDGET_SHARES[i] for i in range(min(3, len(scored)))) or 1.0
    for index, row in enumerate(scored):
        row["priority"] = index + 1
        row["bullet"] = f"P{index + 1}"
        if index < 3:
            row["budget_share"] = round(BUDGET_SHARES[index] / total, 4)
        else:
            row["budget_share"] = 0.0
    return scored


def detect_shift(
    turn_text: str,
    p1: dict[str, Any] | None,
    new_labels: list[str],
    scorer: str,
) -> dict[str, Any]:
    if not p1:
        return {"detected": False, "reason": "no current P1"}
    p1_label = p1.get("label") or ""
    if scorer == "embedding":
        drop = embedding_cosine(turn_text, p1_label)
        new_sims = [embedding_cosine(turn_text, label) for label in new_labels] or [0.0]
    else:
        drop = max(lexical_overlap(turn_text, p1_label), ngram_cosine(turn_text, p1_label))
        new_sims = [
            max(lexical_overlap(turn_text, label), ngram_cosine(turn_text, label))
            for label in new_labels
        ] or [0.0]
    best_new = max(new_sims)
    cue = bool(SHIFT_CUES.search(turn_text or ""))
    far_from_p1 = drop < SHIFT_COSINE
    closer_to_new = best_new > drop + 0.08
    detected = (cue and (far_from_p1 or closer_to_new)) or (far_from_p1 and closer_to_new)
    return {
        "detected": bool(detected),
        "cue": cue,
        "p1_similarity": round(drop, 4),
        "new_similarity": round(best_new, 4),
        "reason": (
            "shift cue and topic change"
            if detected and cue
            else "cosine drop vs P1, closer to new theme"
            if detected
            else "no shift"
        ),
    }


def now_ms() -> int:
    return int(time.time() * 1000)
