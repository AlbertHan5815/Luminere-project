"""F3/F5/F6: score a candidate, decide keep/skip/block, append JSONL."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C
import theme_priority as TP


def _abandoned_ids(themes: dict, memory: dict) -> set[str]:
    ids = set(memory.get("session", {}).get("abandoned_theme_ids") or [])
    for node in themes.get("nodes") or []:
        if node.get("status") == "abandoned":
            ids.add(node["id"])
    return ids


def _gate_candidate_v2(
    d: Path,
    text: str,
    tokens_proposed: int | None,
    scorer: str | None,
    theme_id: str | None,
    path: str | None,
    config: dict,
) -> dict:
    """v2 decisions: rank does not scale the score; demotion uses a stale margin.

    With themes off, only keyword blocks, length, budget, and redundancy apply.
    Everything else is kept.
    """
    started = time.perf_counter()
    keywords = C.load_keywords(d)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    scorer = scorer or memory.get("scorer") or "lexical"
    use_keywords = bool(config.get("use_keywords", True))
    use_themes = bool(config.get("use_themes", True))
    tokens_proposed = tokens_proposed if tokens_proposed is not None else C.estimate_tokens(text)
    hits = C.keyword_hits(text, keywords) if use_keywords else []
    block_hits = [h for h in hits if h["kind"] == "block"]
    allow_hits = [h for h in hits if h["kind"] == "allow"]
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"), config) if use_themes else []
    score, meta = C.score_snippet(text, ranked, keywords, scorer, config)

    if use_themes:
        chosen_id = theme_id or meta.get("theme_id")
        theme = next((t for t in ranked if t.get("id") == chosen_id), None)
        if theme is None and ranked:
            theme = ranked[0]
            chosen_id = theme["id"]
        priority = int((theme or {}).get("priority") or meta.get("priority") or 1)
    else:
        chosen_id = None
        theme = None
        priority = 1

    tau = float(config.get("tau", C.DEFAULT_TAU["lexical"]))
    length_limit = int(config.get("length_limit", C.MAX_SNIPPET_TOKENS))
    budget_total = float(config.get("budget", C.DEFAULT_BUDGET))
    memory["working"]["budget_total"] = budget_total

    decision = "keep"
    reason = f"score {score:.2f} ≥ τ {tau:.2f}"
    color = "green"
    stale_node = None
    if use_themes:
        margin = float(config.get("stale_margin", 0.18))
        demoted = [node for node in ranked if node.get("demoted")]
        active = [node for node in ranked if not node.get("demoted")]
        if demoted and active:
            cand_tokens = C.v2_content_tokens(text)
            best_dem = -1.0
            best_dem_node = None
            for node in demoted:
                sim = C.overlap_coefficient(cand_tokens, C.theme_profile_tokens(node))
                if sim > best_dem:
                    best_dem = sim
                    best_dem_node = node
            best_act = max(
                C.overlap_coefficient(cand_tokens, C.theme_profile_tokens(node)) for node in active
            )
            if best_dem_node is not None and best_dem >= best_act + margin:
                stale_node = best_dem_node

    if block_hits:
        decision, color = "block", "red"
        reason = f"blocked keyword: {block_hits[0]['term']}"
    elif stale_node is not None:
        decision, color = "block", "red"
        reason = f"demoted after shift: {stale_node.get('label')}"
        chosen_id = stale_node.get("id")
        theme = stale_node
        priority = int(stale_node.get("priority") or 1)
    else:
        redundant = False
        for frag in memory["working"].get("green_fragments") or []:
            if C.jaccard(C.tokenize(text), C.tokenize(frag.get("text") or "")) >= C.REDUNDANT_JACCARD:
                decision, color = "skip", "grey"
                reason = "redundant with kept fragment"
                redundant = True
                break
        if not redundant:
            if tokens_proposed > length_limit:
                decision, color = "skip", "grey"
                reason = f"too long ({tokens_proposed} tokens)"
            elif use_themes and score < tau:
                decision, color = "skip", "grey"
                reason = f"score {score:.2f} < τ {tau:.2f}"
            else:
                used = memory["working"].setdefault("budget_used", {"1": 0, "2": 0, "3": 0})
                if use_themes:
                    raw_share = (theme or {}).get("budget_share")
                    share = float(raw_share) if raw_share is not None else 0.0
                else:
                    share = 1.0
                cap = budget_total * share
                already = int(used.get(str(min(priority, 3)), 0))
                if already + tokens_proposed > cap and already > 0:
                    decision, color = "skip", "grey"
                    reason = f"budget exhausted for P{priority}"
                elif not use_themes:
                    reason = "kept (themes off)"

    tokens_kept = tokens_proposed if decision == "keep" else 0
    if decision == "keep":
        used = memory["working"].setdefault("budget_used", {"1": 0, "2": 0, "3": 0})
        key = str(min(priority, 3))
        used[key] = int(used.get(key, 0)) + tokens_kept
        memory["working"].setdefault("green_fragments", []).append(
            {
                "text": text,
                "theme_id": chosen_id,
                "tokens_kept": tokens_kept,
            }
        )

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


def gate_candidate(
    d: Path,
    text: str,
    tokens_proposed: int | None = None,
    scorer: str | None = None,
    theme_id: str | None = None,
    path: str | None = None,
) -> dict:
    config = C.load_gate_config(d)
    if C.is_v2(config):
        return _gate_candidate_v2(
            d, text, tokens_proposed, scorer, theme_id, path, config or {}
        )
    started = time.perf_counter()
    keywords = C.load_keywords(d)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    scorer = scorer or memory.get("scorer") or "lexical"
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    tokens_proposed = tokens_proposed if tokens_proposed is not None else C.estimate_tokens(text)
    hits = C.keyword_hits(text, keywords)
    block_hits = [h for h in hits if h["kind"] == "block"]
    allow_hits = [h for h in hits if h["kind"] == "allow"]

    # Pass config only for the rank-weight diagnostic. Every other v1 call,
    # including a version-v1 file with no diagnostic key, scores as before.
    score_config = config if C.has_diagnostic(config, "no_rank") else None
    score, meta = C.score_snippet(text, ranked, keywords, scorer, score_config)
    chosen_id = theme_id or meta.get("theme_id")
    theme = next((t for t in ranked if t.get("id") == chosen_id), None)
    if theme is None and ranked:
        theme = ranked[0]
        chosen_id = theme["id"]
    priority = int((theme or {}).get("priority") or meta.get("priority") or 3)
    tau = float((memory.get("tau") or C.DEFAULT_TAU).get(scorer, C.DEFAULT_TAU["lexical"]))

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
            length_limit = 10**12 if C.has_diagnostic(config, "no_length") else C.MAX_SNIPPET_TOKENS
            if tokens_proposed > length_limit:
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
                if not C.has_diagnostic(config, "no_budget") and already + tokens_proposed > cap and already > 0:
                    decision, color = "skip", "grey"
                    reason = f"budget exhausted for P{priority}"

    tokens_kept = tokens_proposed if decision == "keep" else 0
    if decision == "keep":
        used = memory["working"].setdefault("budget_used", {"1": 0, "2": 0, "3": 0})
        key = str(min(priority, 3))
        used[key] = int(used.get(key, 0)) + tokens_kept
        memory["working"].setdefault("green_fragments", []).append(
            {
                "text": text,
                "theme_id": chosen_id,
                "tokens_kept": tokens_kept,
            }
        )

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


def cmd_score(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    keywords = C.load_keywords(d)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    scorer = args.scorer or memory.get("scorer") or "lexical"
    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    score, meta = C.score_snippet(args.text, ranked, keywords, scorer)
    C.emit({"score": round(score, 4), "scorer": scorer, **meta, "hits": C.keyword_hits(args.text, keywords)})


def cmd_gate(args: argparse.Namespace) -> None:
    event = gate_candidate(
        C.data_dir(args.data_dir),
        args.text,
        tokens_proposed=args.tokens,
        scorer=args.scorer,
        theme_id=args.theme_id,
        path=args.path,
    )
    C.emit(event)


def cmd_metrics(args: argparse.Namespace) -> None:
    C.emit(metrics(C.data_dir(args.data_dir)))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Relevance gate and token ledger (F3 F5 F6)")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    score = sub.add_parser("score")
    score.add_argument("--text", required=True)
    score.add_argument("--scorer", choices=["lexical", "embedding"], default=None)
    gate = sub.add_parser("gate")
    gate.add_argument("--text", required=True)
    gate.add_argument("--tokens", type=int, default=None)
    gate.add_argument("--scorer", choices=["lexical", "embedding"], default=None)
    gate.add_argument("--theme-id", default=None)
    gate.add_argument("--path", default=None)
    sub.add_parser("metrics")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    {"score": cmd_score, "gate": cmd_gate, "metrics": cmd_metrics}[args.cmd](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
