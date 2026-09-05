"""Verbatim listings for paper/methodology.md.

Do not edit the function bodies by hand. Regenerate with:
    python paper/scripts/build_code_listings.py

Screenshot each LISTING banner plus the code beneath it, and save the
PNG under the path named in that banner. Runtime dashboard panels are
still captured from `python scripts/pipeline.py gui` after the JWT
login → restyle demonstration.
"""

from __future__ import annotations

# The imports below are documentary. This file is not executed as a program.
# Each listing is a copy of the live skill, labeled for the methodology.

# ==============================================================
# LISTING 1  |  Listing 1 / Table 2    |  Section 2.3  Working constants
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 21-37
# Job: Rank weights, tau, budget, shift and length cutoffs used by the gate
# Screenshot as: paper/figures/listing01_constants.png
# ==============================================================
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

# ==============================================================
# LISTING 2  |  Figure 1               |  Section 2.5  Theme tracking
# Source: .cursor/skills/dialogue-state-gating/scripts/theme_tracker.py, lines 25-76
# Job: Attach a new utterance to an existing theme or open a new node
# Screenshot as: paper/figures/listing02_attach_or_open.png
# ==============================================================
def _attach_or_open(
    themes: dict,
    label: str,
    turn: int,
    scorer: str,
) -> tuple[dict, str, float]:
    best = None
    best_sim = 0.0
    for node in themes["nodes"]:
        if node.get("status") == "abandoned":
            continue
        if node.get("role") == "subtopic":
            continue
        if scorer == "embedding":
            sim = C.embedding_cosine(label, node.get("label") or "")
        else:
            sim = max(
                C.lexical_overlap(label, node.get("label") or ""),
                C.ngram_cosine(label, node.get("label") or ""),
            )
        if sim > best_sim:
            best_sim = sim
            best = node
    lex = 0.0
    token_overlap = 0
    if best is not None:
        other = best.get("label") or ""
        lex = C.lexical_overlap(label, other)
        token_overlap = len(set(C.content_tokens(label)) & set(C.content_tokens(other)))
    if _is_path(label):
        attach = best is not None and (token_overlap >= 1 or best_sim >= 0.12 or lex >= 0.12)
    else:
        attach = best is not None and (token_overlap >= 2 or lex >= 0.5)
    if attach and best is not None:
        best["last_mention_turn"] = turn
        best["mention_count"] = int(best.get("mention_count") or 0) + 1
        best["status"] = "active"
        return best, "attached", best_sim
    node = {
        "id": C.next_theme_id(themes["nodes"]),
        "label": label,
        "status": "active",
        "created_turn": turn,
        "last_mention_turn": turn,
        "mention_count": 1,
        "pinned": False,
        "unfinished": True,
        "role": "theme",
        "confidence": round(best_sim if best is not None else 0.5, 4),
    }
    themes["nodes"].append(node)
    return node, "opened", best_sim

# ==============================================================
# LISTING 3  |  Figure 2               |  Section 2.6  Keyword table
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 221-248
# Job: Detect allow/block spans on a snippet before the fetch
# Screenshot as: paper/figures/listing03_keyword_hits.png
# ==============================================================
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

# ==============================================================
# LISTING 4  |  Figure 3               |  Section 2.5  Priority series
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 435-472
# Job: Rank live themes P1, P2, P3... and split the fetch budget
# Screenshot as: paper/figures/listing04_rank_themes.png
# ==============================================================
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

# ==============================================================
# LISTING 5  |  Figure 4               |  Section 2.7  Requirement shift
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 475-510
# Job: Detect a goal change, then archive the old P1 cluster
# Screenshot as: paper/figures/listing05_shift.png
# ==============================================================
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


# --- continued from theme_tracker.py, lines 79-119 ---
def apply_shift(themes: dict, memory: dict, old_p1: dict, new_node: dict, turn: int) -> list[dict]:
    cluster = _cluster_ids(themes, old_p1["id"])
    for node in themes["nodes"]:
        if node["id"] in cluster:
            node["status"] = "abandoned"
            node["unfinished"] = False
            node["pinned"] = False
            node["last_mention_turn"] = turn
    themes["edges"].append({"from": old_p1["id"], "to": new_node["id"], "rel": "replaced_by"})
    abandoned = memory["session"].setdefault("abandoned_theme_ids", [])
    for theme_id in cluster:
        if theme_id not in abandoned:
            abandoned.append(theme_id)
    working_ids = memory["working"].setdefault("theme_ids", [])
    memory["working"]["theme_ids"] = [i for i in working_ids if i not in cluster]
    if new_node["id"] not in memory["working"]["theme_ids"]:
        memory["working"]["theme_ids"].insert(0, new_node["id"])
    red_events: list[dict] = []
    remaining = []
    for frag in memory["working"].get("green_fragments") or []:
        if frag.get("theme_id") in cluster:
            red_events.append(
                {
                    "text": frag.get("text"),
                    "theme_id": old_p1["id"],
                    "theme": old_p1.get("label"),
                    "priority": 1,
                    "bullet": "P1",
                    "decision": "block",
                    "reason": f"abandoned after shift: {old_p1.get('label')}",
                    "tokens_proposed": frag.get("tokens_kept") or 0,
                    "tokens_kept": 0,
                    "color": "red",
                    "from_green": True,
                }
            )
        else:
            remaining.append(frag)
    memory["working"]["green_fragments"] = remaining
    memory["last_p1_id"] = new_node["id"]
    return red_events

# ==============================================================
# LISTING 6  |  Figure 5               |  Section 2.8  Relevance scoring
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 320-364
# Job: Score a snippet against live themes (lexical or embedding)
# Screenshot as: paper/figures/listing06_score_snippet.png
# ==============================================================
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

# ==============================================================
# LISTING 7  |  Figure 6               |  Section 2.9  Retrieval gate
# Source: .cursor/skills/dialogue-state-gating/scripts/relevance_gate.py, lines 51-120
# Job: Apply keep / skip / block before the host agent reads the file
# Screenshot as: paper/figures/listing07_gate_candidate.png
# ==============================================================
    decision = "keep"
    reason = f"score {score:.2f} ≥ τ {tau:.2f}"
    color = "green"

    abandoned = _abandoned_ids(themes, memory)
    stale = None
    stale_sim = 0.0
    for node in themes.get("nodes") or []:
        if node.get("id") not in abandoned:
            continue
        label = node.get("label") or ""
        sim = (
            C.embedding_cosine(text, label)
            if scorer == "embedding"
            else max(C.lexical_overlap(text, label), C.ngram_cosine(text, label))
        )
        if sim > stale_sim:
            stale_sim = sim
            stale = node
    live_sim = float(meta.get("best") or 0)
    abandoned_terms = " ".join(
        (n.get("label") or "") for n in themes.get("nodes") or [] if n.get("id") in abandoned
    ).lower()
    allow_on_abandoned = [
        h for h in allow_hits if h.get("term", "").lower() in abandoned_terms
    ]
    if block_hits:
        decision, color = "block", "red"
        reason = f"blocked keyword: {block_hits[0]['term']}"
    elif chosen_id in abandoned:
        decision, color = "block", "red"
        node = next((n for n in themes["nodes"] if n["id"] == chosen_id), None)
        reason = f"abandoned after shift: {(node or {}).get('label') or chosen_id}"
    elif stale is not None and stale_sim >= 0.18 and stale_sim >= live_sim:
        decision, color = "block", "red"
        reason = f"abandoned after shift: {stale.get('label')}"
        chosen_id = stale["id"]
        theme = stale
        priority = 1
    elif allow_on_abandoned and (stale is not None or abandoned):
        decision, color = "block", "red"
        label = (stale or {}).get("label") or abandoned_terms[:40]
        reason = f"abandoned after shift: {label}"
        if stale is not None:
            chosen_id = stale["id"]
            theme = stale
            priority = 1
    else:
        greens = memory["working"].get("green_fragments") or []
        for frag in greens:
            if C.jaccard(C.tokenize(text), C.tokenize(frag.get("text") or "")) >= C.REDUNDANT_JACCARD:
                decision, color = "skip", "grey"
                reason = "redundant with kept fragment"
                break
        else:
            if tokens_proposed > C.MAX_SNIPPET_TOKENS:
                decision, color = "skip", "grey"
                reason = f"too long ({tokens_proposed} tokens)"
            elif score < tau:
                decision, color = "skip", "grey"
                reason = f"score {score:.2f} < τ {tau:.2f}"
            else:
                used = memory["working"].setdefault("budget_used", {"1": 0, "2": 0, "3": 0})
                total = float(memory["working"].get("budget_total") or C.DEFAULT_BUDGET)
                share = float((theme or {}).get("budget_share") or 0.2)
                cap = total * share
                already = int(used.get(str(min(priority, 3)), 0))
                if already + tokens_proposed > cap and already > 0:
                    decision, color = "skip", "grey"
                    reason = f"budget exhausted for P{priority}"

# ==============================================================
# LISTING 8  |  Figure 7               |  Section 2.10  Clarification
# Source: .cursor/skills/dialogue-state-gating/scripts/theme_tracker.py, lines 141-142
# Job: Floor new-node confidence, then ask one question if ranking is empty or weak
# Screenshot as: paper/figures/listing08_clarify.png
# ==============================================================
        node, how, sim = _attach_or_open(themes, label, turn, scorer)
        node["confidence"] = round(max(float(node.get("confidence") or 0), sim, 0.4), 4)


# --- continued from theme_tracker.py, lines 192-204 ---
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    memory["working"]["theme_ids"] = [n["id"] for n in ranked[:3]]
    memory["last_p1_id"] = ranked[0]["id"] if ranked else None
    memory["working"]["budget_used"] = {"1": 0, "2": 0, "3": 0}

    best_conf = max((n.get("confidence") or 0) for n in ranked[:3]) if ranked else 0.0
    clarify = None
    if best_conf < float(memory.get("clarify_tau") or C.CLARIFY_TAU) or not ranked:
        clarify = {
            "ask": True,
            "question": "Which theme should stay P1 for the next fetches?",
            "confidence": round(best_conf, 4),
        }

# ==============================================================
# LISTING 9  |  Figure 8               |  Section 2.11  Working versus session memory
# Source: .cursor/skills/dialogue-state-gating/scripts/_common.py, lines 134-151
# Job: Schema the gate reads: live theme ids in working memory, abandoned ids in session memory
# Screenshot as: paper/figures/listing09_empty_memory.png
# ==============================================================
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

# ==============================================================
# LISTING 10 |  Figure 9               |  Section 2.12  Visual stream
# Source: .cursor/skills/dialogue-state-gating/scripts/visualize_stream.py, lines 65-84
# Job: Inject the JSONL ledger into the dashboard template
# Screenshot as: paper/figures/listing10_write_stream.png
# ==============================================================
def inject_payload(payload: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"dashboard template missing {PLACEHOLDER}")
    return template.replace(PLACEHOLDER, blob, 1)


def write_stream(
    d: Path,
    out: Path | None = None,
    trial: dict | None = None,
    title: str | None = None,
) -> Path:
    if trial is not None:
        C.save_json(d / "trial.json", trial)
    dest = out or (d / "stream.html")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(inject_payload(_payload(d, trial=trial, title=title)), encoding="utf-8")
    return dest

# ==============================================================
# LISTING 11 |  Figure 10              |  Section 2.12  Token ledger
# Source: .cursor/skills/dialogue-state-gating/scripts/relevance_gate.py, lines 135-161
# Job: Write one JSONL record per candidate and sum tokens proposed versus kept
# Screenshot as: paper/figures/listing11_ledger.png
# ==============================================================
    event = {
        "t": int(themes.get("turn") or 0),
        "text": text,
        "path": path,
        "theme_id": chosen_id,
        "theme": (theme or {}).get("label"),
        "priority": priority,
        "bullet": f"P{priority}",
        "score": round(score, 4),
        "tau": tau,
        "scorer": scorer,
        "encoder": meta.get("encoder"),
        "decision": decision,
        "reason": reason,
        "color": color,
        "tokens_proposed": tokens_proposed,
        "tokens_kept": tokens_kept,
        "allow_hits": allow_hits,
        "block_hits": block_hits,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "incoming_table": TP.incoming_table(
            ranked, [{"text": text, "theme_id": chosen_id}]
        ),
    }
    C.append_jsonl(C.path_events(d), event)
    C.save_json(C.path_memory(d), memory)
    return event


# --- continued from relevance_gate.py, lines 164-183 ---
def metrics(d: Path) -> dict:
    events = C.read_jsonl(C.path_events(d))
    counts = {"keep": 0, "skip": 0, "block": 0}
    proposed = kept = 0
    latency = 0.0
    for event in events:
        decision = event.get("decision") or "skip"
        counts[decision] = counts.get(decision, 0) + 1
        proposed += int(event.get("tokens_proposed") or 0)
        kept += int(event.get("tokens_kept") or 0)
        latency += float(event.get("latency_ms") or 0)
    return {
        "n": len(events),
        "counts": counts,
        "tokens_proposed": proposed,
        "tokens_kept": kept,
        "tokens_saved": proposed - kept,
        "save_ratio": round((proposed - kept) / proposed, 4) if proposed else 0.0,
        "latency_ms_total": round(latency, 2),
    }
