"""F1 + F4: incremental theme graph and requirement-shift detection."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C


def _is_path(label: str) -> bool:
    return bool(C.FILE_LIKE.fullmatch(label.strip()) or C.FILE_LIKE.search(label))


def _cluster_ids(themes: dict, root_id: str) -> set[str]:
    ids = {root_id}
    for edge in themes.get("edges") or []:
        if edge.get("rel") == "subtopic_of" and edge.get("from") == root_id:
            ids.add(edge["to"])
    return ids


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


def _update_themes_off(d: Path, text: str, scorer: str | None, config: dict) -> dict:
    """Keyword, length, budget, and redundancy only. No theme graph and no shift."""
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    scorer = scorer or memory.get("scorer") or "lexical"
    turn = int(themes.get("turn") or 0) + 1
    themes["turn"] = turn
    memory["last_turn_text"] = text
    memory["working"]["budget_total"] = float(config.get("budget", C.DEFAULT_BUDGET))
    memory["working"]["budget_used"] = {"1": 0, "2": 0, "3": 0}
    if "tau" in config and config["tau"] is not None:
        memory.setdefault("tau", dict(C.DEFAULT_TAU))
        memory["tau"]["lexical"] = float(config["tau"])
    C.save_json(C.path_themes(d), themes)
    C.save_json(C.path_memory(d), memory)
    return {
        "turn": turn,
        "shift": {"detected": False, "reason": "themes off"},
        "candidates": [],
        "attached": [],
        "ranked": [],
        "clarify": None,
        "abandoned_events": [],
        "scorer": scorer,
    }


def _update_from_turn_v2(
    d: Path,
    text: str,
    scorer: str | None,
    config: dict,
    label_override: list[str] | None = None,
) -> dict:
    """v2 turn: cue-plus-distance shift demotes P1 and does not pin or abandon."""
    if not bool(config.get("use_themes", True)):
        return _update_themes_off(d, text, scorer, config)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    keywords = C.load_keywords(d)
    scorer = scorer or memory.get("scorer") or "lexical"
    turn = int(themes.get("turn") or 0) + 1
    themes["turn"] = turn
    memory["last_turn_text"] = text
    memory["working"]["budget_total"] = float(config.get("budget", C.DEFAULT_BUDGET))
    if "tau" in config and config["tau"] is not None:
        memory.setdefault("tau", dict(C.DEFAULT_TAU))
        memory["tau"]["lexical"] = float(config["tau"])

    ranked_before = C.rank_themes(themes, keywords, memory.get("rank_weights"), config)
    p1 = None
    if ranked_before:
        p1 = next((n for n in themes["nodes"] if n["id"] == ranked_before[0]["id"]), None)
    labels = list(label_override) if label_override is not None else C.extract_theme_candidates(text)
    shift = C.detect_shift(text, p1, labels, scorer, config)

    freeze_ids = {p1["id"]} if shift["detected"] and p1 is not None else set()
    attached = []
    for label in labels:
        node, how, sim = _attach_or_open(themes, label, turn, scorer)
        if node["id"] in freeze_ids:
            node["demoted"] = True
        else:
            node["demoted"] = False
            C.add_profile_tokens(node, text)
        node["confidence"] = round(max(float(node.get("confidence") or 0), sim, 0.4), 4)
        attached.append(
            {"id": node["id"], "label": node["label"], "how": how, "similarity": round(sim, 4)}
        )

    if shift["detected"] and p1 is not None:
        old = next((n for n in themes["nodes"] if n["id"] == p1["id"]), None)
        if old is not None:
            old["demoted"] = True

    ranked = C.rank_themes(themes, keywords, memory.get("rank_weights"), config)
    keep_n = 1 if config.get("single_label") else 3
    memory["working"]["theme_ids"] = [n["id"] for n in ranked[:keep_n]]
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

    C.save_json(C.path_themes(d), themes)
    C.save_json(C.path_memory(d), memory)
    return {
        "turn": turn,
        "shift": shift,
        "candidates": labels,
        "attached": attached,
        "ranked": ranked,
        "clarify": clarify,
        "abandoned_events": [],
        "scorer": scorer,
    }


def update_from_turn(
    d: Path,
    text: str,
    scorer: str | None = None,
    label_override: list[str] | None = None,
) -> dict:
    config = C.load_gate_config(d)
    if C.is_v2(config):
        return _update_from_turn_v2(d, text, scorer, config or {}, label_override)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    keywords = C.load_keywords(d)
    scorer = scorer or memory.get("scorer") or "lexical"
    turn = int(themes.get("turn") or 0) + 1
    themes["turn"] = turn
    memory["last_turn_text"] = text

    ranked_before = C.rank_themes(themes, keywords, memory.get("rank_weights"))
    p1 = None
    if ranked_before:
        p1 = next((n for n in themes["nodes"] if n["id"] == ranked_before[0]["id"]), None)
    labels = list(label_override) if label_override is not None else C.extract_theme_candidates(text)
    shift = C.detect_shift(text, p1, labels, scorer)

    attached = []
    new_nodes = []
    for label in labels:
        node, how, sim = _attach_or_open(themes, label, turn, scorer)
        node["confidence"] = round(max(float(node.get("confidence") or 0), sim, 0.4), 4)
        attached.append({"id": node["id"], "label": node["label"], "how": how, "similarity": round(sim, 4)})
        if how == "opened":
            new_nodes.append(node)

    red_events: list[dict] = []
    # diagnostic "no_abandon" is off unless a v1 config asks for it. A missing
    # config leaves this false, so the archived abandon path is unchanged.
    no_abandon = C.has_diagnostic(config, "no_abandon")
    if shift["detected"] and p1 is not None and not no_abandon:
        roots = [
            n for n in new_nodes
            if n.get("role") != "subtopic" and n["id"] != p1["id"]
        ]
        target = roots[0] if roots else (new_nodes[0] if new_nodes else None)
        if target is None:
            for item in attached:
                node = next(n for n in themes["nodes"] if n["id"] == item["id"])
                if node["id"] != p1["id"] and node.get("role") != "subtopic":
                    target = node
                    break
        if target is None:
            target = {
                "id": C.next_theme_id(themes["nodes"]),
                "label": labels[0] if labels else text[:60],
                "status": "active",
                "created_turn": turn,
                "last_mention_turn": turn,
                "mention_count": 1,
                "pinned": False,
                "unfinished": True,
                "role": "theme",
                "confidence": 0.6,
            }
            themes["nodes"].append(target)
        target["pinned"] = True
        target["role"] = "theme"
        target["status"] = "active"
        target["mention_count"] = int(target.get("mention_count") or 1) + 2
        red_events = apply_shift(themes, memory, p1, target, turn)
        for node in themes["nodes"]:
            if (
                node.get("created_turn") == turn
                and node["id"] != target["id"]
                and node.get("role") != "subtopic"
                and not node.get("pinned")
            ):
                node["status"] = "abandoned"
                node["unfinished"] = False
                abandoned = memory["session"].setdefault("abandoned_theme_ids", [])
                if node["id"] not in abandoned:
                    abandoned.append(node["id"])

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

    C.save_json(C.path_themes(d), themes)
    C.save_json(C.path_memory(d), memory)
    return {
        "turn": turn,
        "shift": shift,
        "candidates": labels,
        "attached": attached,
        "ranked": ranked,
        "clarify": clarify,
        "abandoned_events": red_events,
        "scorer": scorer,
    }


def mermaid(themes: dict) -> str:
    lines = ["graph LR"]
    for node in themes.get("nodes") or []:
        label = (node.get("label") or node["id"]).replace('"', "'")
        status = node.get("status") or "active"
        pin = " pin" if node.get("pinned") else ""
        lines.append(f'  {node["id"]}["{node["id"]} {label} ({status}{pin})"]')
    for edge in themes.get("edges") or []:
        rel = edge.get("rel") or "related"
        lines.append(f'  {edge["from"]} -->|{rel}| {edge["to"]}')
    if len(lines) == 1:
        lines.append("  empty[no themes yet]")
    return "\n".join(lines)


def cmd_update(args: argparse.Namespace) -> None:
    C.emit(update_from_turn(C.data_dir(args.data_dir), args.text, args.scorer))


def cmd_pin(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    themes = C.load_themes(d)
    node = next((n for n in themes["nodes"] if n["id"] == args.id), None)
    if node is None:
        C.emit({"ok": False, "error": f"unknown theme {args.id}"})
        return
    node["pinned"] = True
    node["status"] = "active"
    node["last_mention_turn"] = themes.get("turn") or 0
    C.save_json(C.path_themes(d), themes)
    C.emit({"ok": True, "node": node})


def cmd_drop(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    themes = C.load_themes(d)
    memory = C.load_memory(d)
    node = next((n for n in themes["nodes"] if n["id"] == args.id), None)
    if node is None:
        C.emit({"ok": False, "error": f"unknown theme {args.id}"})
        return
    node["status"] = "abandoned"
    node["pinned"] = False
    node["unfinished"] = False
    abandoned = memory["session"].setdefault("abandoned_theme_ids", [])
    if node["id"] not in abandoned:
        abandoned.append(node["id"])
    ids = memory["working"].setdefault("theme_ids", [])
    if node["id"] in ids:
        ids.remove(node["id"])
    C.save_json(C.path_themes(d), themes)
    C.save_json(C.path_memory(d), memory)
    C.emit({"ok": True, "node": node})


def cmd_show(args: argparse.Namespace) -> None:
    d = C.data_dir(args.data_dir)
    C.emit(C.load_themes(d))


def cmd_diagram(args: argparse.Namespace) -> None:
    themes = C.load_themes(C.data_dir(args.data_dir))
    C.emit({"mermaid": mermaid(themes), "themes": themes})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Theme tracker (F1) and shift detector (F4)")
    parser.add_argument("--data-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    update = sub.add_parser("update")
    update.add_argument("--text", required=True)
    update.add_argument("--scorer", choices=["lexical", "embedding"], default=None)
    pin = sub.add_parser("pin")
    pin.add_argument("--id", required=True)
    drop = sub.add_parser("drop")
    drop.add_argument("--id", required=True)
    sub.add_parser("show")
    sub.add_parser("diagram")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    {
        "update": cmd_update,
        "pin": cmd_pin,
        "drop": cmd_drop,
        "show": cmd_show,
        "diagram": cmd_diagram,
    }[args.cmd](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
