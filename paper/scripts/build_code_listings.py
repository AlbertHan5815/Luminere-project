"""Emit paper/methodology_code.py from live skill source.

Each listing is a labeled banner plus a verbatim copy of the functions the
methodology cites. Re-run this script after the skill changes so the paper
listings cannot drift from the code that actually runs.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / ".cursor" / "skills" / "dialogue-state-gating" / "scripts"
OUT = REPO / "paper" / "methodology_code.py"

LISTINGS = [
    {
        "n": 1,
        "figure": "Listing 1 / Table 2",
        "section": "2.3  Working constants",
        "job": "Rank weights, tau, budget, shift and length cutoffs used by the gate",
        "target": "figures/listing01_constants.png",
        "spans": [{"file": "_common.py", "start": 21, "end": 37}],
    },
    {
        "n": 2,
        "figure": "Figure 1",
        "section": "2.5  Theme tracking",
        "job": "Attach a new utterance to an existing theme or open a new node",
        "target": "figures/listing02_attach_or_open.png",
        "spans": [{"file": "theme_tracker.py", "start": 25, "end": 76}],
    },
    {
        "n": 3,
        "figure": "Figure 2",
        "section": "2.6  Keyword table",
        "job": "Detect allow/block spans on a snippet before the fetch",
        "target": "figures/listing03_keyword_hits.png",
        "spans": [{"file": "_common.py", "start": 221, "end": 248}],
    },
    {
        "n": 4,
        "figure": "Figure 3",
        "section": "2.5  Priority series",
        "job": "Rank live themes P1, P2, P3... and split the fetch budget",
        "target": "figures/listing04_rank_themes.png",
        "spans": [{"file": "_common.py", "start": 435, "end": 472}],
    },
    {
        "n": 5,
        "figure": "Figure 4",
        "section": "2.7  Requirement shift",
        "job": "Detect a goal change, then archive the old P1 cluster",
        "target": "figures/listing05_shift.png",
        "spans": [
            {"file": "_common.py", "start": 475, "end": 510},
            {"file": "theme_tracker.py", "start": 79, "end": 119},
        ],
    },
    {
        "n": 6,
        "figure": "Figure 5",
        "section": "2.8  Relevance scoring",
        "job": "Score a snippet against live themes (lexical or embedding)",
        "target": "figures/listing06_score_snippet.png",
        "spans": [{"file": "_common.py", "start": 320, "end": 364}],
    },
    {
        "n": 7,
        "figure": "Figure 6",
        "section": "2.9  Retrieval gate",
        "job": "Apply keep / skip / block before the host agent reads the file",
        "target": "figures/listing07_gate_candidate.png",
        "spans": [{"file": "relevance_gate.py", "start": 51, "end": 120}],
    },
    {
        "n": 8,
        "figure": "Figure 7",
        "section": "2.10  Clarification",
        "job": "Floor new-node confidence, then ask one question if ranking is empty or weak",
        "target": "figures/listing08_clarify.png",
        "spans": [
            {"file": "theme_tracker.py", "start": 141, "end": 142},
            {"file": "theme_tracker.py", "start": 192, "end": 204},
        ],
    },
    {
        "n": 9,
        "figure": "Figure 8",
        "section": "2.11  Working versus session memory",
        "job": "Schema the gate reads: live theme ids in working memory, abandoned ids in session memory",
        "target": "figures/listing09_empty_memory.png",
        "spans": [{"file": "_common.py", "start": 134, "end": 151}],
    },
    {
        "n": 10,
        "figure": "Figure 9",
        "section": "2.12  Visual stream",
        "job": "Inject the JSONL ledger into the dashboard template",
        "target": "figures/listing10_write_stream.png",
        "spans": [{"file": "visualize_stream.py", "start": 65, "end": 84}],
    },
    {
        "n": 11,
        "figure": "Figure 10",
        "section": "2.12  Token ledger",
        "job": "Write one JSONL record per candidate and sum tokens proposed versus kept",
        "target": "figures/listing11_ledger.png",
        "spans": [
            {"file": "relevance_gate.py", "start": 135, "end": 161},
            {"file": "relevance_gate.py", "start": 164, "end": 183},
        ],
    },
]


def _extract(path: Path, start: int, end: int) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    chunk = lines[start - 1 : end]
    if not chunk:
        raise ValueError(f"empty span {path.name} {start}-{end}")
    return "\n".join(chunk)


def _banner(spec: dict, span: dict) -> str:
    source = f".cursor/skills/dialogue-state-gating/scripts/{span['file']}, lines {span['start']}-{span['end']}"
    width = 62
    bar = "# " + "=" * width
    lines = [
        bar,
        f"# LISTING {spec['n']:<2} |  {spec['figure']:<22} |  Section {spec['section']}",
        f"# Source: {source}",
        f"# Job: {spec['job']}",
        f"# Screenshot as: paper/{spec['target']}",
        bar,
    ]
    return "\n".join(lines)


def build() -> str:
    parts = [
        '"""Verbatim listings for paper/methodology.md.',
        "",
        "Do not edit the function bodies by hand. Regenerate with:",
        "    python paper/scripts/build_code_listings.py",
        "",
        "Screenshot each LISTING banner plus the code beneath it, and save the",
        "PNG under the path named in that banner. Runtime dashboard panels are",
        "still captured from `python scripts/pipeline.py gui` after the JWT",
        "login → restyle demonstration.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "# The imports below are documentary. This file is not executed as a program.",
        "# Each listing is a copy of the live skill, labeled for the methodology.",
        "",
    ]
    for spec in LISTINGS:
        for i, span in enumerate(spec["spans"]):
            src = SCRIPTS / span["file"]
            if i == 0:
                parts.append(_banner(spec, span))
            else:
                parts.append("")
                parts.append(
                    f"# --- continued from {span['file']}, lines {span['start']}-{span['end']} ---"
                )
            parts.append(_extract(src, span["start"], span["end"]))
            parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def main() -> int:
    text = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(REPO)} ({len(LISTINGS)} listings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
