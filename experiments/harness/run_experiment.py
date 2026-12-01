"""Replay the frozen corpus under C0 (no gate) and C3 (full skill)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corpus as K
import stats as S

SKILL_SCRIPTS = K.REPO_ROOT / ".cursor" / "skills" / "dialogue-state-gating" / "scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))
import _common as C  # noqa: E402
import keyword_table as KT  # noqa: E402
import pipeline as P  # noqa: E402
import relevance_gate as RG  # noqa: E402
import theme_tracker as TT  # noqa: E402
import visualize_stream as VS  # noqa: E402

CONFIG_PATH = Path(__file__).resolve().parent / "sim_config.json"
RUNS = K.EXPERIMENTS_DIR / "runs"
RESULTS = K.EXPERIMENTS_DIR / "results"
GOLD_TO_DESIRED = {
    "needed": "keep",
    "useful": "keep",
    "irrelevant": "skip",
    "stale": "block",
    "banned": "block",
}


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def skill_fingerprint() -> dict[str, str]:
    files = {}
    for path in sorted(SKILL_SCRIPTS.glob("*.py")):
        files[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def estimate_json_tokens(payload: Any) -> int:
    return C.estimate_tokens(json.dumps(payload, ensure_ascii=False))


def apply_keyword_edits(data_dir: Path, edits: dict[str, Any]) -> None:
    if not edits:
        return
    argv = ["--data-dir", str(data_dir), "add"]
    for term in edits.get("allow") or []:
        argv.extend(["--allow", term])
    for term in edits.get("block") or []:
        argv.extend(["--block", term])
    if len(argv) == 3:
        return
    KT.main(argv)


def reset_c3(data_dir: Path) -> None:
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    P.reset_state(data_dir, C.empty_keywords())


class Window:
    def __init__(self, window: int, cap: int | None):
        self.window = window
        self.cap = cap
        self.system = 0
        self.chat = 0
        self.frags: list[dict[str, Any]] = []
        self.overhead = 0

    def frag_tokens(self) -> int:
        return sum(int(f["tokens_in_context"]) for f in self.frags)

    def total(self) -> int:
        return self.system + self.chat + self.frag_tokens() + self.overhead

    def evict(self) -> None:
        while self.frags and self.total() > self.window:
            self.frags.pop(0)

    def add_frag(self, frag: dict[str, Any]) -> int:
        tokens = int(frag["tokens_raw"])
        if self.cap is not None:
            tokens = min(tokens, self.cap)
        if tokens <= 0:
            return 0
        row = dict(frag)
        row["tokens_in_context"] = tokens
        self.frags.append(row)
        self.evict()
        return tokens

    def drop_texts(self, texts: set[str]) -> None:
        self.frags = [f for f in self.frags if f.get("text") not in texts]


def modeled_time(cfg: dict, billed: int, gate_ms: float, fetched_kinds: list[str]) -> float:
    prefill_ms = (billed / float(cfg["prefill_tokens_per_s"])) * 1000.0
    decode_ms = (cfg["decode_tokens_per_round"] / float(cfg["decode_tokens_per_s"])) * 1000.0
    tool_ms = sum(cfg["tool_latency_ms"].get(kind, 200) for kind in fetched_kinds)
    return cfg["request_overhead_ms"] + gate_ms + tool_ms + prefill_ms + decode_ms


def cost_usd(cfg: dict, billed_in: int, billed_out: int) -> float:
    prices = cfg["prices_usd_per_million"]
    return (billed_in / 1_000_000) * prices["input"] + (billed_out / 1_000_000) * prices["output"]


def replay_c0(dialogue: dict, cfg: dict, skip_exact_dupes: bool = False, drop_noise: bool = False) -> dict:
    window = Window(cfg["context_window_tokens"], cfg["c0_output_cap_tokens"])
    window.system = cfg["system_prompt_tokens"]
    rounds_out = []
    seen_text: set[str] = set()
    stale_clear: dict[int, int | None] = {}
    pending_stale: dict[int, str] = {}

    for rnd in dialogue["rounds"]:
        user_tok = C.estimate_tokens(rnd["user"])
        asst_tok = C.estimate_tokens(rnd["assistant"])
        window.chat += user_tok
        cands = list(rnd.get("candidates") or [])
        if drop_noise:
            cands = [c for c in cands if c["gold"] in K.RELEVANT_LABELS]
        fetched = []
        kinds = []
        for cand in cands:
            if skip_exact_dupes and cand["text"] in seen_text:
                fetched.append({**cand, "decision": "skip", "tokens_kept": 0, "reason": "exact duplicate"})
                continue
            seen_text.add(cand["text"])
            kept = window.add_frag(
                {
                    "text": cand["text"],
                    "gold": cand["gold"],
                    "theme": cand["theme"],
                    "kind": cand["kind"],
                    "round": rnd["round"],
                    "tokens_raw": cand["tokens"],
                }
            )
            fetched.append({**cand, "decision": "keep", "tokens_kept": kept, "reason": "c0 fetch all"})
            kinds.append(cand["kind"])
        billed = window.total()
        window.chat += asst_tok
        needed = [c for c in cands if c["gold"] == "needed"]
        needed_kept = [c for c in fetched if c["gold"] == "needed" and c["tokens_kept"] > 0]
        stale_in = sum(f["tokens_in_context"] for f in window.frags if f["gold"] == "stale")
        if rnd["round"] in {s["round"] for s in dialogue["shifts"]}:
            pending_stale[rnd["round"]] = next(s["from"] for s in dialogue["shifts"] if s["round"] == rnd["round"])
            stale_clear[rnd["round"]] = None
        for shift_round, abandoned in list(pending_stale.items()):
            left = sum(
                f["tokens_in_context"]
                for f in window.frags
                if f["theme"] == abandoned or f["gold"] == "stale"
            )
            if left == 0 and stale_clear[shift_round] is None:
                stale_clear[shift_round] = rnd["round"] - shift_round
        rounds_out.append(
            {
                "round": rnd["round"],
                "theme": rnd["theme"],
                "n_cand": len(cands),
                "tokens_proposed": sum(c["tokens"] for c in cands),
                "tokens_kept": sum(c["tokens_kept"] for c in fetched),
                "tool_calls": sum(1 for c in fetched if c["tokens_kept"] > 0),
                "n_irrelevant_fetched": sum(1 for c in fetched if c["gold"] == "irrelevant" and c["tokens_kept"] > 0),
                "n_stale_fetched": sum(1 for c in fetched if c["gold"] == "stale" and c["tokens_kept"] > 0),
                "n_banned_fetched": sum(1 for c in fetched if c["gold"] == "banned" and c["tokens_kept"] > 0),
                "needed": len(needed),
                "needed_kept": len(needed_kept),
                "answerable": int(len(needed_kept) == len(needed)),
                "context_tokens": billed,
                "stale_in_context": stale_in,
                "gate_ms": 0.0,
                "shift_detected": False,
                "clarify": False,
                "response_ms": modeled_time(cfg, billed, 0.0, kinds),
                "fetches": fetched,
            }
        )
    return _aggregate(dialogue, "C0", rounds_out, cfg, stale_clear, gate_cli_ms=0.0)


def account_c3(
    dialogue: dict,
    gate_rounds: list[dict],
    cfg: dict,
    accounting: str,
    cli_ms_turn: float | None = None,
    cli_ms_fetch: float | None = None,
    before_fetch: bool = False,
) -> dict:
    cap = None if accounting == "designed" else cfg["c0_output_cap_tokens"]
    window = Window(cfg["context_window_tokens"], cap)
    window.system = cfg["system_prompt_tokens"]
    rounds_out = []
    stale_clear: dict[int, int | None] = {}
    pending_stale: dict[int, str] = {}
    declared = {s["round"]: s for s in dialogue["shifts"]}
    for rnd, gated in zip(dialogue["rounds"], gate_rounds):
        window.chat += C.estimate_tokens(rnd["user"])
        kinds = []
        fetched = gated["fetches"]
        if accounting == "designed":
            window.frags = []
            window.overhead = 0
            meta = {}
            for prev in rounds_out:
                for cand in prev["fetches"]:
                    meta[cand["text"]] = cand
            for cand in fetched:
                meta[cand["text"]] = cand
            for frag in gated.get("live_frags") or []:
                info = meta.get(frag.get("text") or "", {})
                window.add_frag(
                    {
                        "text": frag.get("text"),
                        "gold": info.get("gold", "useful"),
                        "theme": info.get("theme", "none"),
                        "kind": info.get("kind", "file"),
                        "round": rnd["round"],
                        "tokens_raw": int(frag.get("tokens_kept") or 0),
                    }
                )
            kinds = [c["kind"] for c in fetched if c.get("tokens_kept")]
            gate_ms = gated["gate_ms_inprocess"]
        else:
            for cand in fetched:
                if cand.get("tokens_kept"):
                    window.add_frag(
                        {
                            "text": cand["text"],
                            "gold": cand["gold"],
                            "theme": cand["theme"],
                            "kind": cand["kind"],
                            "round": rnd["round"],
                            "tokens_raw": cand["tokens_kept"],
                        }
                    )
                    kinds.append(cand["kind"])
            window.overhead += gated.get("turn_json_tokens", 0) + gated.get("fetch_json_tokens", 0)
            if before_fetch:
                cli_tok = int(cfg.get("cli_command_tokens", 0))
                window.overhead += sum(
                    C.estimate_tokens(c.get("text") or "") + cli_tok for c in fetched
                )
            window.evict()
            n_fetch = max(1, gated["n_cand"]) if not gated["clarify"] else 1
            gate_ms = (cli_ms_turn or 0.0) + n_fetch * (cli_ms_fetch or 0.0)
            if cli_ms_turn is None:
                gate_ms = gated["gate_ms_inprocess"]
        if before_fetch and not gated.get("clarify"):
            preview = cfg.get("preview_latency_ms") or {}
            gate_ms += sum(float(preview.get(c.get("kind"), 10)) for c in fetched)
        billed = window.total()
        window.chat += C.estimate_tokens(rnd["assistant"])
        stale_in = sum(f["tokens_in_context"] for f in window.frags if f["gold"] == "stale")
        if rnd["round"] in declared:
            pending_stale[rnd["round"]] = declared[rnd["round"]]["from"]
            stale_clear[rnd["round"]] = None
        for shift_round, abandoned in list(pending_stale.items()):
            left = sum(
                f["tokens_in_context"]
                for f in window.frags
                if f["theme"] == abandoned or f["gold"] == "stale"
            )
            if left == 0 and stale_clear.get(shift_round) is None:
                stale_clear[shift_round] = rnd["round"] - shift_round
        row = dict(gated)
        row["context_tokens"] = billed
        row["stale_in_context"] = stale_in
        row["gate_ms"] = gate_ms
        row["response_ms"] = modeled_time(cfg, billed, gate_ms, kinds)
        rounds_out.append(row)
    agg = _aggregate(dialogue, f"C3_{accounting}", rounds_out, cfg, stale_clear, gate_cli_ms=None)
    agg["shift_eval"] = _shift_eval(dialogue, rounds_out)
    agg["confusion"] = _confusion(rounds_out)
    return agg


def replay_c3(
    dialogue: dict,
    cfg: dict,
    dest: Path,
    drop_noise: bool = False,
    gate_config: dict | None = None,
    write_artifacts: bool = True,
    label_for_round=None,
) -> list[dict]:
    """Replay one dialogue through the skill.

    ``gate_config`` is written to ``data/gate_config.json`` after reset.
    None, or a document whose version is ``v1``, keeps the v1 path.
    A ``v2`` document selects the v2 rules. ``write_artifacts`` defaults to
    the historical ledger files; tuning can turn that off.
    """
    data_dir = dest / "data"
    reset_c3(data_dir)
    if gate_config is not None:
        C.save_json(data_dir / "gate_config.json", gate_config)
    rounds_out = []
    for rnd in dialogue["rounds"]:
        t0 = time.perf_counter()
        override = label_for_round(rnd) if label_for_round is not None else None
        turn = TT.update_from_turn(data_dir, rnd["user"], "lexical", label_override=override)
        for event in turn.get("abandoned_events") or []:
            event = dict(event)
            event["t"] = turn["turn"]
            event.setdefault("scorer", turn.get("scorer"))
            event.setdefault("tokens_proposed", event.get("tokens_proposed") or 0)
            event.setdefault("tokens_kept", 0)
            C.append_jsonl(C.path_events(data_dir), event)
        turn_ms = (time.perf_counter() - t0) * 1000.0
        turn_tokens = estimate_json_tokens(turn)
        apply_keyword_edits(data_dir, rnd.get("keyword_edits") or {})
        clarify = bool((turn.get("clarify") or {}).get("ask"))
        cands = list(rnd.get("candidates") or [])
        if drop_noise:
            cands = [c for c in cands if c["gold"] in K.RELEVANT_LABELS]
        fetched = []
        fetch_ms_total = 0.0
        fetch_json_tokens = 0
        if not clarify:
            for cand in cands:
                t1 = time.perf_counter()
                event = RG.gate_candidate(
                    data_dir,
                    cand["text"],
                    tokens_proposed=cand["tokens"],
                    scorer="lexical",
                    path=cand.get("kind"),
                )
                fetch_ms_total += (time.perf_counter() - t1) * 1000.0
                fetch_json_tokens += estimate_json_tokens(event)
                fetched.append(
                    {
                        **cand,
                        "decision": event["decision"],
                        "tokens_kept": int(event["tokens_kept"]),
                        "reason": event["reason"],
                        "score": event.get("score"),
                        "color": event.get("color"),
                        "gate_ms": event.get("latency_ms"),
                    }
                )
        else:
            for cand in cands:
                fetched.append({**cand, "decision": "skip", "tokens_kept": 0, "reason": "clarify: no fetch"})
        memory = C.load_memory(data_dir)
        live_frags = list(memory["working"].get("green_fragments") or [])
        live = {f.get("text") for f in live_frags}
        needed = [c for c in cands if c["gold"] == "needed"]
        needed_kept = [c for c in fetched if c["gold"] == "needed" and c["tokens_kept"] > 0]
        rounds_out.append(
            {
                "round": rnd["round"],
                "theme": rnd["theme"],
                "n_cand": len(cands),
                "tokens_proposed": sum(c["tokens"] for c in cands),
                "tokens_kept": sum(c["tokens_kept"] for c in fetched),
                "tool_calls": sum(1 for c in fetched if c["tokens_kept"] > 0),
                "n_irrelevant_fetched": sum(1 for c in fetched if c["gold"] == "irrelevant" and c["tokens_kept"] > 0),
                "n_stale_fetched": sum(1 for c in fetched if c["gold"] == "stale" and c["tokens_kept"] > 0),
                "n_banned_fetched": sum(1 for c in fetched if c["gold"] == "banned" and c["tokens_kept"] > 0),
                "needed": len(needed),
                "needed_kept": len(needed_kept),
                "answerable": int(len(needed_kept) == len(needed)),
                "gate_ms_inprocess": turn_ms + fetch_ms_total,
                "turn_json_tokens": turn_tokens,
                "fetch_json_tokens": fetch_json_tokens,
                "live_texts": sorted(t for t in live if t),
                "live_frags": live_frags,
                "shift_detected": bool(turn.get("shift", {}).get("detected")),
                "shift_reason": (turn.get("shift") or {}).get("reason"),
                "clarify": clarify,
                "fetches": fetched,
            }
        )
    if write_artifacts:
        VS.write_stream(data_dir, dest / "stream.html", title=dialogue["title"])
        metrics = RG.metrics(data_dir)
        (dest / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
        (dest / "gate_rounds.json").write_text(json.dumps(rounds_out, indent=2) + "\n", encoding="utf-8")
    return rounds_out


def _shift_eval(dialogue: dict, rounds_out: list[dict]) -> dict:
    declared = {s["round"] for s in dialogue["shifts"]}
    detected = {r["round"] for r in rounds_out if r["shift_detected"]}
    hits = declared & detected
    false_pos = sorted(detected - declared)
    missed = sorted(declared - detected)
    lags = []
    for s in dialogue["shifts"]:
        if s["round"] in detected:
            lags.append(0)
            continue
        later = [r["round"] for r in rounds_out if r["round"] > s["round"] and r["shift_detected"]]
        next_shift = min((t["round"] for t in dialogue["shifts"] if t["round"] > s["round"]), default=10**9)
        later = [x for x in later if x < next_shift]
        lags.append(None if not later else later[0] - s["round"])
    return {
        "declared": sorted(declared),
        "detected": sorted(detected),
        "true_positives": sorted(hits),
        "false_positives": false_pos,
        "missed": missed,
        "lag_rounds": lags,
    }


def _confusion(rounds_out: list[dict]) -> dict:
    matrix = {g: {"keep": 0, "skip": 0, "block": 0} for g in K.GOLD_LABELS}
    for rnd in rounds_out:
        for cand in rnd["fetches"]:
            gold = cand.get("gold")
            dec = cand.get("decision")
            if gold in matrix and dec in matrix[gold]:
                matrix[gold][dec] += 1
    return matrix


def _aggregate(dialogue: dict, condition: str, rounds_out: list[dict], cfg: dict, stale_clear: dict, gate_cli_ms: float | None) -> dict:
    billed_in = sum(r["context_tokens"] for r in rounds_out)
    billed_out = cfg["decode_tokens_per_round"] * len(rounds_out)
    n_needed = sum(r["needed"] for r in rounds_out)
    n_needed_kept = sum(r["needed_kept"] for r in rounds_out)
    needed_rounds = [r for r in rounds_out if r["needed"] > 0]
    capped = 0
    for rnd in rounds_out:
        for cand in rnd["fetches"]:
            if int(cand.get("tokens_kept") or 0) > 0:
                capped += min(int(cand["tokens"]), 8000)
    clears = [v for v in stale_clear.values() if v is not None]
    never = sum(1 for v in stale_clear.values() if v is None)
    return {
        "id": dialogue["id"],
        "category": dialogue["category"],
        "condition": condition,
        "rounds": len(rounds_out),
        "tokens_proposed": sum(r["tokens_proposed"] for r in rounds_out),
        "tokens_kept": sum(r["tokens_kept"] for r in rounds_out),
        "tokens_kept_capped": capped,
        "rounds_with_needed": len(needed_rounds),
        "rounds_zero_needed": sum(1 for r in rounds_out if r["needed"] == 0),
        "answerable_given_needed": (
            sum(r["answerable"] for r in needed_rounds) / len(needed_rounds) if needed_rounds else 1.0
        ),
        "tool_calls": sum(r["tool_calls"] for r in rounds_out),
        "n_irrelevant_fetched": sum(r["n_irrelevant_fetched"] for r in rounds_out),
        "n_stale_fetched": sum(r["n_stale_fetched"] for r in rounds_out),
        "n_banned_fetched": sum(r["n_banned_fetched"] for r in rounds_out),
        "needed_recall": (n_needed_kept / n_needed) if n_needed else 1.0,
        "rounds_answerable": sum(r["answerable"] for r in rounds_out) / len(rounds_out),
        "mean_context_tokens": S.mean([r["context_tokens"] for r in rounds_out]),
        "median_context_tokens": S.median([r["context_tokens"] for r in rounds_out]),
        "max_context_tokens": max(r["context_tokens"] for r in rounds_out),
        "mean_stale_in_context": S.mean([r["stale_in_context"] for r in rounds_out]),
        "mean_response_ms": S.mean([r["response_ms"] for r in rounds_out]),
        "mean_gate_ms": S.mean([r["gate_ms"] for r in rounds_out]),
        "billed_input_tokens": billed_in,
        "billed_output_tokens": billed_out,
        "cost_usd": cost_usd(cfg, billed_in, billed_out),
        "stale_clear_rounds_mean": S.mean(clears) if clears else None,
        "stale_never_cleared": never,
        "rounds_detail": rounds_out,
    }


def cli_replay(dialogue: dict) -> list[dict]:
    """Subprocess replay used only as a determinism check on a subset."""
    here = RUNS / "C3_cli" / dialogue["id"]
    data_dir = here / "data"
    if here.exists():
        shutil.rmtree(here)
    data_dir.mkdir(parents=True, exist_ok=True)
    pipeline = SKILL_SCRIPTS / "pipeline.py"
    kw = SKILL_SCRIPTS / "keyword_table.py"

    def run(script: Path, args: list[str]) -> dict:
        proc = subprocess.run(
            [sys.executable, str(script), "--data-dir", str(data_dir), *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return json.loads(proc.stdout)

    run(pipeline, ["reset"])
    decisions = []
    timings = []
    for rnd in dialogue["rounds"]:
        t0 = time.perf_counter()
        turn = run(pipeline, ["turn", "--text", rnd["user"], "--scorer", "lexical"])
        timings.append(("turn", (time.perf_counter() - t0) * 1000.0))
        edits = rnd.get("keyword_edits") or {}
        add_args: list[str] = ["add"]
        for term in edits.get("allow") or []:
            add_args.extend(["--allow", term])
        for term in edits.get("block") or []:
            add_args.extend(["--block", term])
        if len(add_args) > 1:
            run(kw, add_args)
        if (turn.get("clarify") or {}).get("ask"):
            for cand in rnd.get("candidates") or []:
                decisions.append({"id": cand["id"], "decision": "skip"})
            continue
        for cand in rnd.get("candidates") or []:
            t1 = time.perf_counter()
            event = run(
                pipeline,
                ["fetch", "--text", cand["text"], "--tokens", str(cand["tokens"]), "--scorer", "lexical"],
            )
            timings.append(("fetch", (time.perf_counter() - t1) * 1000.0))
            decisions.append({"id": cand["id"], "decision": event["decision"]})
    turn_ms = [t for k, t in timings if k == "turn"]
    fetch_ms = [t for k, t in timings if k == "fetch"]
    return {
        "decisions": decisions,
        "mean_turn_ms": S.mean(turn_ms),
        "mean_fetch_ms": S.mean(fetch_ms),
        "n_turn": len(turn_ms),
        "n_fetch": len(fetch_ms),
    }


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def flatten_confusion(rows: list[dict]) -> dict:
    matrix = {g: {"keep": 0, "skip": 0, "block": 0} for g in K.GOLD_LABELS}
    for row in rows:
        for gold, counts in (row.get("confusion") or {}).items():
            for dec, n in counts.items():
                matrix[gold][dec] += n
    return matrix


def pair_metric(c0: list[dict], c3: list[dict], key: str, cfg: dict) -> dict:
    x = [r[key] for r in c0]
    y = [r[key] for r in c3]
    return S.paired_report(x, y, cfg)


def summarize(c0_rows: list[dict], c3d_rows: list[dict], c3p_rows: list[dict], cfg: dict, extra: dict) -> dict:
    keys = [
        "tokens_kept",
        "tool_calls",
        "n_irrelevant_fetched",
        "n_stale_fetched",
        "n_banned_fetched",
        "needed_recall",
        "rounds_answerable",
        "mean_context_tokens",
        "mean_stale_in_context",
        "mean_response_ms",
        "billed_input_tokens",
        "cost_usd",
    ]
    by_id_c0 = {r["id"]: r for r in c0_rows}
    out = {
        "n_dialogues": len(c0_rows),
        "paired_designed": {},
        "paired_deployed": {},
        "confusion_designed": flatten_confusion(c3d_rows),
        "shift_summary": {
            "false_positives": sum(len(r["shift_eval"]["false_positives"]) for r in c3d_rows),
            "missed": sum(len(r["shift_eval"]["missed"]) for r in c3d_rows),
            "true_positives": sum(len(r["shift_eval"]["true_positives"]) for r in c3d_rows),
            "declared": sum(len(r["shift_eval"]["declared"]) for r in c3d_rows),
        },
        "by_category": {},
    }
    for label, rows in (("designed", c3d_rows), ("deployed", c3p_rows)):
        aligned_c0 = [by_id_c0[r["id"]] for r in rows]
        block = {}
        for key in keys:
            block[key] = pair_metric(aligned_c0, rows, key, cfg)
        out[f"paired_{label}"] = block
    cats = sorted({r["category"] for r in c0_rows})
    for cat in cats:
        a = [r for r in c0_rows if r["category"] == cat]
        b = [r for r in c3d_rows if r["category"] == cat]
        out["by_category"][cat] = {
            key: {"c0_mean": S.mean([r[key] for r in a]), "c3_designed_mean": S.mean([r[key] for r in b])}
            for key in keys
        }
    out.update(extra)
    return out


def strip_detail(row: dict) -> dict:
    return {k: v for k, v in row.items() if k != "rounds_detail"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--skip-cli", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    dialogues = K.load_corpus(args.only)
    RESULTS.mkdir(parents=True, exist_ok=True)

    c0_rows, c3d_rows, c3p_rows = [], [], []
    gate_by_id: dict[str, list[dict]] = {}
    round_rows = []
    for d in dialogues:
        print(f"C0 {d['id']}", flush=True)
        c0 = replay_c0(d, cfg)
        print(f"C3 {d['id']}", flush=True)
        dest = RUNS / "C3" / d["id"]
        gated = replay_c3(d, cfg, dest)
        gate_by_id[d["id"]] = gated
        c0_rows.append(c0)
        (dest / "c0.json").write_text(json.dumps(strip_detail(c0), indent=2) + "\n", encoding="utf-8")

    cli_info = {}
    if not args.skip_cli:
        for did in cfg["cli_calibration_dialogues"]:
            dialogue = next((d for d in dialogues if d["id"] == did), None)
            if dialogue is None:
                continue
            print(f"CLI {did}", flush=True)
            cli = cli_replay(dialogue)
            in_dec = []
            for rnd in gate_by_id[did]:
                for cand in rnd["fetches"]:
                    in_dec.append({"id": cand["id"], "decision": cand["decision"]})
            cli_dec = cli["decisions"]
            mismatch = [a for a, b in zip(in_dec, cli_dec) if a != b]
            cli_info[did] = {
                "mean_turn_ms": cli["mean_turn_ms"],
                "mean_fetch_ms": cli["mean_fetch_ms"],
                "n_compared": min(len(in_dec), len(cli_dec)),
                "n_mismatch": len(mismatch),
                "mismatches": mismatch[:10],
            }
    cli_turn = S.mean([v["mean_turn_ms"] for v in cli_info.values()]) if cli_info else None
    cli_fetch = S.mean([v["mean_fetch_ms"] for v in cli_info.values()]) if cli_info else None

    for d, c0 in zip(dialogues, c0_rows):
        gated = gate_by_id[d["id"]]
        c3d = account_c3(d, gated, cfg, "designed")
        c3p = account_c3(d, gated, cfg, "deployed", cli_ms_turn=cli_turn, cli_ms_fetch=cli_fetch)
        metrics_path = RUNS / "C3" / d["id"] / "metrics.json"
        if metrics_path.exists():
            c3d["skill_metrics"] = json.loads(metrics_path.read_text(encoding="utf-8"))
            c3p["skill_metrics"] = c3d["skill_metrics"]
        c3d_rows.append(c3d)
        c3p_rows.append(c3p)
        (RUNS / "C3" / d["id"] / "replay_designed.json").write_text(
            json.dumps(strip_detail(c3d), indent=2) + "\n", encoding="utf-8"
        )
        for cond, row in (("C0", c0), ("C3_designed", c3d), ("C3_deployed", c3p)):
            for rnd in row["rounds_detail"]:
                round_rows.append(
                    {
                        "id": d["id"],
                        "category": d["category"],
                        "condition": cond,
                        "round": rnd["round"],
                        "theme": rnd["theme"],
                        "tokens_proposed": rnd["tokens_proposed"],
                        "tokens_kept": rnd["tokens_kept"],
                        "tool_calls": rnd["tool_calls"],
                        "context_tokens": rnd["context_tokens"],
                        "stale_in_context": rnd["stale_in_context"],
                        "needed": rnd["needed"],
                        "needed_kept": rnd["needed_kept"],
                        "answerable": rnd["answerable"],
                        "gate_ms": rnd["gate_ms"],
                        "response_ms": rnd["response_ms"],
                        "shift_detected": int(rnd["shift_detected"]),
                        "clarify": int(rnd["clarify"]),
                    }
                )

    # Sensitivity: recompute C0 variants without rerunning the gate.
    sens = {}
    for cap in (1500, 8000, None):
        cfg_cap = dict(cfg)
        cfg_cap["c0_output_cap_tokens"] = 10**9 if cap is None else cap
        rows = [replay_c0(d, cfg_cap) for d in dialogues]
        sens[f"c0_cap_{cap or 'none'}"] = {
            "mean_tokens_kept": S.mean([r["tokens_kept"] for r in rows]),
            "mean_context": S.mean([r["mean_context_tokens"] for r in rows]),
            "mean_response_ms": S.mean([r["mean_response_ms"] for r in rows]),
        }
    rows_dupe = [replay_c0(d, cfg, skip_exact_dupes=True) for d in dialogues]
    sens["c0_skip_exact_dupes"] = {
        "mean_tokens_kept": S.mean([r["tokens_kept"] for r in rows_dupe]),
        "mean_tool_calls": S.mean([r["tool_calls"] for r in rows_dupe]),
    }
    c0_clean = [replay_c0(d, cfg, drop_noise=True) for d in dialogues]
    c3_clean = []
    for d in dialogues:
        tmp = RUNS / "_tmp" / d["id"]
        gated = replay_c3(d, cfg, tmp, drop_noise=True)
        c3_clean.append(account_c3(d, gated, cfg, "designed"))
    if (RUNS / "_tmp").exists():
        shutil.rmtree(RUNS / "_tmp")
    sens["no_stale_or_banned_candidates"] = {
        "c0_mean_tokens_kept": S.mean([r["tokens_kept"] for r in c0_clean]),
        "c3_mean_tokens_kept": S.mean([r["tokens_kept"] for r in c3_clean]),
        "tokens_kept": pair_metric(c0_clean, c3_clean, "tokens_kept", cfg),
        "needed_recall": pair_metric(c0_clean, c3_clean, "needed_recall", cfg),
    }
    for rate in (0.0, 0.8):
        def cached_billed(row: dict, hit: float) -> float:
            prev = 0.0
            total = 0.0
            for rnd in row["rounds_detail"]:
                billed = rnd["context_tokens"]
                total += billed - hit * prev
                prev = billed
            return total
        sens[f"prompt_cache_{rate}"] = {
            "c0_billed": S.mean([cached_billed(r, rate) for r in c0_rows]),
            "c3_designed_billed": S.mean([cached_billed(r, rate) for r in c3d_rows]),
        }
    for speed in (4000, 8000, 16000):
        cfg_s = dict(cfg)
        cfg_s["prefill_tokens_per_s"] = speed
        def retime(rows: list[dict]) -> float:
            vals = []
            for row in rows:
                kinds_by_round = []
                times = []
                for rnd in row["rounds_detail"]:
                    kinds = [c["kind"] for c in rnd["fetches"] if c.get("tokens_kept")]
                    times.append(modeled_time(cfg_s, rnd["context_tokens"], rnd["gate_ms"], kinds))
                vals.append(S.mean(times))
            return S.mean(vals)
        sens[f"prefill_{speed}"] = {"c0_ms": retime(c0_rows), "c3_designed_ms": retime(c3d_rows)}

    extra = {
        "skill_fingerprint": skill_fingerprint(),
        "config": cfg,
        "cli_calibration": cli_info,
        "sensitivity": sens,
        "kappa": json.loads((K.EXPERIMENTS_DIR / "qa" / "kappa.json").read_text(encoding="utf-8"))
        if (K.EXPERIMENTS_DIR / "qa" / "kappa.json").exists()
        else None,
    }
    summary = summarize(c0_rows, c3d_rows, c3p_rows, cfg, extra)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (RESULTS / "per_dialogue.json").write_text(
        json.dumps(
            {
                "C0": [strip_detail(r) for r in c0_rows],
                "C3_designed": [strip_detail(r) for r in c3d_rows],
                "C3_deployed": [strip_detail(r) for r in c3p_rows],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    fields = [
        "id", "category", "condition", "rounds", "tokens_proposed", "tokens_kept", "tool_calls",
        "n_irrelevant_fetched", "n_stale_fetched", "n_banned_fetched", "needed_recall",
        "rounds_answerable", "mean_context_tokens", "max_context_tokens", "mean_stale_in_context",
        "mean_response_ms", "mean_gate_ms", "billed_input_tokens", "cost_usd",
    ]
    write_csv(RESULTS / "per_dialogue.csv", [strip_detail(r) for r in c0_rows + c3d_rows + c3p_rows], fields)
    write_csv(
        RESULTS / "per_round.csv",
        round_rows,
        [
            "id", "category", "condition", "round", "theme", "tokens_proposed", "tokens_kept",
            "tool_calls", "context_tokens", "stale_in_context", "needed", "needed_kept",
            "answerable", "gate_ms", "response_ms", "shift_detected", "clarify",
        ],
    )
    print(json.dumps({"ok": True, "n": len(dialogues), "cli": cli_info}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
