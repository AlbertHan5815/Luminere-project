"""F9: replay events.jsonl as a bulleted incoming table + green/grey/red stream."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C


def render_html(events: list[dict], themes: dict | None = None) -> str:
    payload = json.dumps(events, ensure_ascii=False)
    ranked = []
    if themes:
        keywords = {"allow": [], "block": [], "aliases": {}}
        ranked = C.rank_themes(themes, keywords)
    series = "".join(
        f'<span class="pill">P{t.get("priority")} {html.escape(str(t.get("label") or ""))}</span>'
        for t in ranked[:5]
    ) or '<span class="muted">no live themes</span>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Dialogue-state retrieval stream</title>
<style>
  :root {{
    --bg: #f6f5f1;
    --ink: #1f1e1b;
    --muted: #6f6b64;
    --line: #d9d4c8;
    --green: #1b7f3a;
    --red: #b42318;
    --grey: #7a756c;
    --paper: #fffcf6;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font: 14px/1.45 "Segoe UI", system-ui, sans-serif;
    color: var(--ink);
    background: var(--bg);
  }}
  main {{ max-width: 980px; margin: 32px auto; padding: 0 20px 48px; }}
  h1 {{ font-size: 22px; font-weight: 650; margin: 0 0 6px; }}
  .sub {{ color: var(--muted); margin-bottom: 20px; }}
  .row {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }}
  button {{
    border: 1px solid var(--line);
    background: var(--paper);
    padding: 6px 12px;
    cursor: pointer;
    font: inherit;
  }}
  button.primary {{ background: var(--ink); color: #fff; border-color: var(--ink); }}
  .pill {{
    border: 1px solid var(--line);
    padding: 2px 8px;
    font-size: 12px;
    background: var(--paper);
  }}
  .muted, .caption {{ color: var(--muted); font-size: 12px; }}
  .panel {{
    background: var(--paper);
    border: 1px solid var(--line);
    padding: 16px;
    min-height: 420px;
  }}
  .incoming {{ min-height: 64px; margin: 10px 0 18px; font-family: ui-monospace, Consolas, monospace; font-size: 13px; color: var(--grey); }}
  .lanes {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }}
  .lane h2 {{ font-size: 12px; letter-spacing: .04em; text-transform: uppercase; margin: 0 0 8px; border-bottom: 1px solid var(--line); padding-bottom: 6px; }}
  .frag {{ font-family: ui-monospace, Consolas, monospace; font-size: 12px; margin: 0 0 10px; }}
  .why {{ color: var(--muted); font-size: 11px; margin-top: 2px; }}
  .keep {{ color: var(--green); }}
  .skip {{ color: var(--grey); }}
  .block {{ color: var(--red); }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0 18px; font-size: 13px; }}
  th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); }}
  th {{ color: var(--muted); font-weight: 600; }}
</style>
</head>
<body>
<main>
  <h1>Retrieval stream</h1>
  <p class="sub">Grey incoming snippets pass the gate and settle: green keep, grey skip, red block or abandon. Color is on the text; lanes keep the figure readable in greyscale.</p>
  <div class="row">
    <button class="primary" id="play">Play stream</button>
    <button id="pause">Pause</button>
    <button id="reset">Reset</button>
    <span class="muted" id="step"></span>
  </div>
  <div class="row" id="series">{series}</div>
  <div class="panel">
    <div class="muted">Incoming fetch</div>
    <div class="incoming" id="incoming">Press Play stream.</div>
    <table>
      <thead><tr><th>Bullet</th><th>Theme</th><th>Snippet</th><th>Decision</th></tr></thead>
      <tbody id="table"></tbody>
    </table>
    <div class="lanes">
      <div class="lane"><h2>Unfetched</h2><div id="skip"></div></div>
      <div class="lane"><h2>Helpful</h2><div id="keep"></div></div>
      <div class="lane"><h2>Blocked / abandoned</h2><div id="block"></div></div>
    </div>
  </div>
  <p class="caption">Replay of events.jsonl. Source: dialogue-state gating ledger (F6 → F9).</p>
</main>
<script>
const EVENTS = {payload};
let tick = 0, timer = null;
const el = (id) => document.getElementById(id);
function frag(ev, cls) {{
  const d = document.createElement("div");
  d.className = "frag " + cls;
  d.innerHTML = (ev.bullet ? "• " + ev.bullet + "  " : "") + escapeHtml(ev.text || "")
    + '<div class="why">' + escapeHtml(ev.reason || "") + "</div>";
  return d;
}}
function escapeHtml(s) {{
  return String(s).replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#39;"}}[c]));
}}
function render() {{
  el("step").textContent = "Step " + tick + " / " + EVENTS.length;
  const seen = EVENTS.slice(0, tick);
  const last = seen[seen.length - 1];
  el("incoming").textContent = last ? ("• " + (last.bullet || "") + "  " + (last.text || "")) : "Press Play stream.";
  el("incoming").style.color = "var(--grey)";
  ["keep","skip","block"].forEach((k) => el(k).innerHTML = "");
  seen.forEach((ev) => el(ev.decision || "skip").appendChild(frag(ev, ev.decision || "skip")));
  el("table").innerHTML = seen.map((ev) =>
    "<tr><td>• " + escapeHtml(ev.bullet || "") + "</td><td>" + escapeHtml(ev.theme || ev.theme_id || "")
    + "</td><td class='" + (ev.decision || "skip") + "'>" + escapeHtml(ev.text || "")
    + "</td><td>" + escapeHtml(ev.decision || "") + "</td></tr>"
  ).join("");
}}
function play() {{
  if (tick >= EVENTS.length) tick = 0;
  if (timer) return;
  timer = setInterval(() => {{
    if (tick >= EVENTS.length) {{ clearInterval(timer); timer = null; return; }}
    tick += 1;
    render();
  }}, 700);
}}
el("play").onclick = play;
el("pause").onclick = () => {{ if (timer) {{ clearInterval(timer); timer = null; }} }};
el("reset").onclick = () => {{ if (timer) {{ clearInterval(timer); timer = null; }} tick = 0; render(); }};
render();
</script>
</body>
</html>
"""


def write_stream(d: Path, out: Path | None = None) -> Path:
    events = C.read_jsonl(C.path_events(d))
    themes = C.load_themes(d)
    dest = out or (d / "stream.html")
    dest.write_text(render_html(events, themes), encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay the fetch stream (F9)")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    d = C.data_dir(args.data_dir)
    dest = write_stream(d, Path(args.out) if args.out else None)
    C.emit({"ok": True, "out": str(dest), "n_events": len(C.read_jsonl(C.path_events(d)))})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
