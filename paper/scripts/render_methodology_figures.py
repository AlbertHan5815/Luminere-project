"""Render labeled source and runtime PNGs for paper/methodology.md.

Code figures are syntax-highlighted crops of the live skill. Runtime figures
prefer Playwright screenshots of the JWT-pivot dashboard; F7/F8 use small HTML
pages from real JSON. If no browser is available, the same payload is drawn
with Pillow so the paper still has figures.
"""

from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / ".cursor" / "skills" / "dialogue-state-gating"
SCRIPTS = SKILL / "scripts"
FIGURES = REPO / "paper" / "figures"
PIPELINE = SCRIPTS / "pipeline.py"

NAVY = "#243652"
PAPER = "#fffcf6"
BG = "#ece8df"
INK = "#1c1b18"
MUTED = "#6f6b64"
LINE = "#d6d0c4"
GREEN = "#1b7f3a"
GREEN_BG = "#e5f4ea"
RED = "#b42318"
RED_BG = "#f8e8e6"
GREY = "#7a756c"
GREY_BG = "#eeebe4"

CODE_FIGURES = [
    {
        "id": "f1",
        "fid": "F1",
        "header": "theme_tracker.py  ·  _attach_or_open  ·  F1  ·  lines 25–76",
        "spans": [{"file": "theme_tracker.py", "start": 25, "end": 76}],
    },
    {
        "id": "f2",
        "fid": "F2",
        "header": "_common.py  ·  keyword_hits  ·  F2  ·  lines 221–248",
        "spans": [{"file": "_common.py", "start": 221, "end": 248}],
    },
    {
        "id": "f10",
        "fid": "F10",
        "header": "_common.py  ·  rank_themes  ·  F10  ·  lines 435–472",
        "spans": [{"file": "_common.py", "start": 435, "end": 472}],
    },
    {
        "id": "f4",
        "fid": "F4",
        "header": "_common.py  ·  detect_shift  ·  F4  ·  lines 475–510",
        "spans": [{"file": "_common.py", "start": 475, "end": 510}],
    },
    {
        "id": "f5",
        "fid": "F5",
        "header": "_common.py  ·  score_snippet  ·  F5  ·  lines 320–364",
        "spans": [{"file": "_common.py", "start": 320, "end": 364}],
    },
    {
        "id": "f3",
        "fid": "F3",
        "header": "relevance_gate.py  ·  gate_candidate  ·  F3  ·  lines 51–120",
        "spans": [{"file": "relevance_gate.py", "start": 51, "end": 120}],
    },
    {
        "id": "f7",
        "fid": "F7",
        "header": "theme_tracker.py  ·  update_from_turn (clarify)  ·  F7  ·  lines 192–204",
        "spans": [{"file": "theme_tracker.py", "start": 192, "end": 204}],
    },
    {
        "id": "f8",
        "fid": "F8",
        "header": "_common.py  ·  empty_memory  ·  F8  ·  lines 134–151",
        "spans": [{"file": "_common.py", "start": 134, "end": 151}],
    },
    {
        "id": "f9",
        "fid": "F9",
        "header": "visualize_stream.py  ·  inject_payload / write_stream  ·  F9  ·  lines 65–84",
        "spans": [{"file": "visualize_stream.py", "start": 65, "end": 84}],
    },
    {
        "id": "f6",
        "fid": "F6",
        "header": "relevance_gate.py  ·  ledger record + metrics  ·  F6  ·  lines 135–183",
        "spans": [
            {"file": "relevance_gate.py", "start": 135, "end": 161},
            {"file": "relevance_gate.py", "start": 164, "end": 183},
        ],
    },
]

DASHBOARD_SELECTORS = {
    "f1": ["#themes"],
    "f2": ["#keywords"],
    "f3": [".mix"],
    "f4": ["#lane-block"],
    "f5": ["table"],
    "f6": ["#cards", "#funnel"],
    "f9": [".lanes"],
    "f10": ["#incoming", "table"],
}

WIN_FONTS = Path(r"C:\Windows\Fonts")


def _font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = {
        "ui": ["segoeui.ttf", "SegoeUI.ttf", "calibri.ttf", "arial.ttf"],
        "ui-bold": ["segoeuib.ttf", "SegoeUIB.ttf", "calibrib.ttf", "arialbd.ttf"],
        "mono": ["consola.ttf", "CascadiaMono.ttf", "cour.ttf"],
    }[name]
    for fname in candidates:
        path = WIN_FONTS / fname
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _extract_span(path: Path, start: int, end: int) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    chunk = lines[start - 1 : end]
    if not chunk:
        raise ValueError(f"empty span {path} {start}-{end}")
    return "\n".join(chunk) + "\n"


def _highlight_png(code: str, line_start: int) -> Image.Image:
    from pygments import highlight
    from pygments.formatters import ImageFormatter
    from pygments.lexers import PythonLexer

    formatter = ImageFormatter(
        image_format="PNG",
        line_numbers=True,
        line_number_start=line_start,
        line_number_chars=4,
        font_name="Consolas",
        font_size=14,
        line_pad=4,
        image_pad=14,
        style="friendly",
    )
    raw = highlight(code, PythonLexer(), formatter)
    return Image.open(BytesIO(raw)).convert("RGB")


def _add_header(img: Image.Image, text: str, runtime: bool = False) -> Image.Image:
    header_h = 42
    width = max(img.width, 720)
    canvas = Image.new("RGB", (width, img.height + header_h), NAVY if not runtime else "#2f3d52")
    if img.width < width:
        padded = Image.new("RGB", (width, img.height), PAPER if runtime else img.getpixel((0, 0)))
        padded.paste(img, (0, 0))
        img = padded
        canvas = Image.new("RGB", (width, img.height + header_h), NAVY if not runtime else "#2f3d52")
    canvas.paste(img, (0, header_h))
    draw = ImageDraw.Draw(canvas)
    draw.text((14, 12), text, fill="#fffcf6", font=_font("ui", 15))
    return canvas


def _stack(images: list[Image.Image], gap: int = 10, bg: str = "#f7f4ee") -> Image.Image:
    width = max(im.width for im in images)
    height = sum(im.height for im in images) + gap * (len(images) - 1)
    out = Image.new("RGB", (width, height), bg)
    y = 0
    for im in images:
        if im.width < width:
            pad = Image.new("RGB", (width, im.height), bg)
            pad.paste(im, (0, 0))
            im = pad
        out.paste(im, (0, y))
        y += im.height + gap
    return out


def render_code_figure(spec: dict) -> Path:
    parts: list[Image.Image] = []
    for span in spec["spans"]:
        path = SCRIPTS / span["file"]
        code = _extract_span(path, span["start"], span["end"])
        parts.append(_highlight_png(code, span["start"]))
    img = parts[0] if len(parts) == 1 else _stack(parts, gap=8, bg="#f0f0f0")
    labeled = _add_header(img, spec["header"])
    dest = FIGURES / f"{spec['id']}_code.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    labeled.save(dest, "PNG", optimize=True)
    return dest


def _run_pipeline(args: list[str], data_dir: Path) -> dict:
    cmd = [sys.executable, str(PIPELINE), "--data-dir", str(data_dir), *args]
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8")
    text = proc.stdout.strip()
    return json.loads(text) if text else {}


def run_demo(data_dir: Path) -> dict:
    data_dir.mkdir(parents=True, exist_ok=True)
    return _run_pipeline(["demo"], data_dir)


def run_clarify(data_dir: Path) -> dict:
    data_dir.mkdir(parents=True, exist_ok=True)
    _run_pipeline(["reset"], data_dir)
    return _run_pipeline(["turn", "--text", " "], data_dir)


def _load_demo_payload(data_dir: Path) -> dict:
    sys.path.insert(0, str(SCRIPTS))
    import _common as C  # noqa: E402
    import visualize_stream as VS  # noqa: E402

    VS.write_stream(data_dir, title="JWT login → restyle the login button")
    return VS._payload(data_dir, title="JWT login → restyle the login button")


def _json_page(title: str, subtitle: str, payload: dict, extra_html: str = "") -> str:
    body = html.escape(json.dumps(payload, indent=2, ensure_ascii=False))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>
  body {{ margin:0; background:{BG}; color:{INK}; font:14px/1.45 "Segoe UI", system-ui, sans-serif; }}
  .wrap {{ padding:22px; max-width:820px; }}
  .panel {{ background:{PAPER}; border:1px solid {LINE}; border-radius:10px; padding:16px 18px; }}
  h1 {{ margin:0 0 4px; font-size:16px; }}
  .sub {{ color:{MUTED}; font-size:12px; margin-bottom:12px; }}
  pre {{ margin:0; background:#f3efe6; padding:12px 14px; border-radius:8px; font:12.5px/1.45 Consolas, ui-monospace, monospace; overflow:auto; }}
  .ask {{ display:inline-block; margin-bottom:10px; padding:6px 10px; border-radius:6px; background:{RED_BG}; color:{RED}; font-weight:700; font-size:13px; }}
  .ok {{ display:inline-block; margin-bottom:10px; padding:6px 10px; border-radius:6px; background:{GREEN_BG}; color:{GREEN}; font-weight:700; font-size:13px; }}
  .cols {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  h2 {{ margin:0 0 8px; font-size:11px; letter-spacing:.05em; text-transform:uppercase; color:{MUTED}; }}
</style></head>
<body><div class="wrap"><div class="panel">
  <h1>{html.escape(title)}</h1>
  <div class="sub">{html.escape(subtitle)}</div>
  {extra_html}
  <pre>{body}</pre>
</div></div></body></html>
"""


def write_f7_html(clarify: dict, dest: Path) -> Path:
    extra = '<div class="ask">clarify.ask = true · do not fetch</div>'
    dest.write_text(
        _json_page(
            "F7  Low-confidence clarification",
            "pipeline.py turn on empty state (whitespace). v1 floors new-theme confidence at 0.4, so this path fires when no theme is ranked.",
            {
                "clarify": clarify.get("clarify"),
                "ranked": clarify.get("ranked"),
                "candidates": clarify.get("candidates"),
                "shift": clarify.get("shift"),
            },
            extra_html=extra,
        ),
        encoding="utf-8",
    )
    return dest


def write_f8_html(memory: dict, dest: Path) -> Path:
    subset = {
        "working": {
            "theme_ids": (memory.get("working") or {}).get("theme_ids"),
            "green_fragments": (memory.get("working") or {}).get("green_fragments"),
            "budget_used": (memory.get("working") or {}).get("budget_used"),
        },
        "session": {
            "abandoned_theme_ids": (memory.get("session") or {}).get("abandoned_theme_ids"),
        },
        "last_p1_id": memory.get("last_p1_id"),
        "last_turn_text": memory.get("last_turn_text"),
    }
    extra = (
        '<div class="ok">gate reads working memory</div>'
        '<div class="ask">session holds abandoned theme ids after F4</div>'
    )
    dest.write_text(
        _json_page(
            "F8  Working memory vs session memory",
            "memory.json after the JWT login → restyle the login button demo.",
            subset,
            extra_html=extra,
        ),
        encoding="utf-8",
    )
    return dest


def _screenshot_locator(page, selector: str, pad: int = 12) -> Image.Image:
    loc = page.locator(selector).first
    loc.wait_for(state="visible", timeout=8000)
    loc.scroll_into_view_if_needed()
    raw = loc.screenshot()
    inner = Image.open(BytesIO(raw)).convert("RGB")
    out = Image.new("RGB", (inner.width + 2 * pad, inner.height + 2 * pad), PAPER)
    out.paste(inner, (pad, pad))
    return out


def _try_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    return sync_playwright


def _launch_browser(p):
    errors = []
    for kwargs in (
        {"channel": "msedge"},
        {"channel": "chrome"},
        {},
    ):
        try:
            return p.chromium.launch(headless=True, **kwargs)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{kwargs or 'chromium'}: {exc}")
    raise RuntimeError("Playwright could not launch a browser: " + " | ".join(errors))


def screenshot_html(page, html_path: Path) -> Image.Image:
    page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
    page.wait_for_timeout(200)
    loc = page.locator(".panel").first
    loc.wait_for(state="visible")
    raw = loc.screenshot()
    return Image.open(BytesIO(raw)).convert("RGB")


def screenshot_dashboard(page, stream_html: Path, selectors: list[str]) -> Image.Image:
    page.goto(stream_html.resolve().as_uri(), wait_until="networkidle")
    page.wait_for_selector("#themes", timeout=8000)
    page.wait_for_timeout(250)
    crops = [_screenshot_locator(page, sel) for sel in selectors]
    return crops[0] if len(crops) == 1 else _stack(crops, gap=12, bg=BG)


# --- Pillow fallback (real demo JSON, dashboard colors) ---


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    return int(draw.textlength(text, font=font))


def _new_panel(width: int, height: int, title: str, subtitle: str) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((16, 16, width - 16, height - 16), radius=12, fill=PAPER, outline=LINE)
    ui = _font("ui-bold", 16)
    sub = _font("ui", 12)
    draw.text((32, 28), title, fill=INK, font=ui)
    draw.text((32, 52), subtitle, fill=MUTED, font=sub)
    return img, draw, 78


def _pill(draw, xy, text, fill, outline, fg, font):
    x, y = xy
    pad_x, pad_y = 10, 5
    tw = _text_width(draw, text, font)
    w, h = tw + 2 * pad_x, 24
    draw.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=fill, outline=outline)
    draw.text((x + pad_x, y + pad_y - 1), text, fill=fg, font=font)
    return w + 8


def _wrap(draw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for word in words[1:]:
        trial = f"{cur} {word}"
        if _text_width(draw, trial, font) <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def pillow_f1(payload: dict, dest: Path) -> None:
    img, draw, y = _new_panel(1100, 220, "Live themes (F1)", "Ranked theme nodes after the JWT → restyle pivot")
    font = _font("ui", 13)
    x = 32
    for theme in payload.get("ranked") or []:
        label = f"{theme.get('bullet') or 'P?'}  {theme.get('label') or theme.get('id')}"
        x += _pill(draw, (x, y), label, "#fff", LINE, INK, font)
    for node in payload.get("abandoned") or []:
        x += _pill(draw, (x, y), str(node.get("label") or node.get("id")), GREY_BG, LINE, MUTED, font)
    _add_header(img, "F1 runtime  ·  live theme pills on the replay dashboard", runtime=True).save(dest)


def pillow_f2(payload: dict, dest: Path) -> None:
    img, draw, y = _new_panel(1100, 200, "Keyword table (F2)", "User-editable allow / block lists applied before fetch")
    font = _font("ui", 13)
    kw = payload.get("keywords") or {}
    x = 32
    for term in kw.get("allow") or []:
        x += _pill(draw, (x, y), f"allow  {term}", GREEN_BG, "#9dccad", GREEN, font)
    x = 32
    y += 40
    for term in kw.get("block") or []:
        x += _pill(draw, (x, y), f"block  {term}", RED_BG, "#e3b4ae", RED, font)
    _add_header(img, "F2 runtime  ·  allow / block keyword pills", runtime=True).save(dest)


def pillow_f3(payload: dict, dest: Path) -> None:
    img, draw, y = _new_panel(1100, 280, "Retrieval gate (F3)", "keep / skip / block mix from the JWT-pivot ledger")
    counts = (payload.get("metrics") or {}).get("counts") or {}
    keep, skip, block = counts.get("keep", 0), counts.get("skip", 0), counts.get("block", 0)
    total = keep + skip + block or 1
    cx, cy, r = 120, y + 70, 54
    start = -90
    for n, color in ((keep, GREEN), (skip, GREY), (block, RED)):
        sweep = 360 * n / total
        draw.pieslice((cx - r, cy - r, cx + r, cy + r), start, start + sweep, fill=color)
        start += sweep
    draw.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=PAPER)
    font = _font("ui", 14)
    bold = _font("ui-bold", 14)
    legend_y = y + 20
    for label, n, color in (("Keep · fetched", keep, GREEN), ("Skip · never fetched", skip, GREY), ("Block · rejected", block, RED)):
        draw.rectangle((210, legend_y + 4, 222, legend_y + 16), fill=color)
        draw.text((232, legend_y), f"{label}   {n}", fill=INK, font=font)
        legend_y += 32
    draw.text((210, legend_y + 8), f"n = {keep + skip + block} candidates", fill=MUTED, font=bold)
    _add_header(img, "F3 runtime  ·  decision mix after the paper-pivot demo", runtime=True).save(dest)


def pillow_f4(payload: dict, dest: Path) -> None:
    events = [e for e in payload.get("events") or [] if e.get("decision") == "block"]
    height = 160 + 56 * max(1, len(events))
    img, draw, y = _new_panel(1100, height, "Blocked / abandoned (F4)", "Red lane after the requirement shift")
    font = _font("mono", 13)
    why = _font("ui", 12)
    for event in events:
        text = str(event.get("text") or "")
        reason = str(event.get("reason") or "")
        draw.rounded_rectangle((32, y, 1068, y + 48), radius=8, fill=RED_BG, outline="#e3b4ae")
        draw.text((44, y + 8), text[:110], fill=RED, font=font)
        draw.text((44, y + 28), reason, fill=MUTED, font=why)
        y += 56
    _add_header(img, "F4 runtime  ·  abandoned fragments after JWT → restyle", runtime=True).save(dest)


def pillow_table(payload: dict, dest: Path, title: str, subtitle: str, header: str) -> None:
    events = payload.get("events") or []
    row_h = 44
    img, draw, y = _new_panel(1180, 130 + row_h * (len(events) + 1), title, subtitle)
    font = _font("ui", 12)
    mono = _font("mono", 12)
    cols = [("Turn", 70), ("Bullet", 80), ("Theme", 180), ("Snippet", 430), ("Score / τ", 150), ("Decision", 110)]
    x = 32
    for name, w in cols:
        draw.text((x, y), name.upper(), fill=MUTED, font=font)
        x += w
    y += 22
    draw.line((32, y, 1148, y), fill=LINE)
    y += 8
    colors = {"keep": GREEN, "skip": GREY, "block": RED}
    for event in events:
        x = 32
        score = event.get("score")
        tau = event.get("tau")
        score_s = "—" if score is None else f"{float(score):.2f} / τ {float(tau):.2f}"
        decision = event.get("decision") or "skip"
        vals = [
            str(event.get("t") or ""),
            f"• {event.get('bullet') or ''}",
            str(event.get("theme") or event.get("theme_id") or "")[:22],
            str(event.get("text") or "")[:48],
            score_s,
            decision,
        ]
        for (name, w), val in zip(cols, vals):
            fill = colors.get(decision, INK) if name in {"Snippet", "Decision"} else INK
            use = mono if name in {"Score / τ", "Turn"} else font
            draw.text((x, y), val, fill=fill, font=use)
            x += w
        y += row_h
    _add_header(img, header, runtime=True).save(dest)


def pillow_f6(payload: dict, dest: Path) -> None:
    m = payload.get("metrics") or {}
    img, draw, y = _new_panel(1100, 320, "Token ledger (F6)", "Tokens proposed vs kept, from events.jsonl")
    font = _font("ui", 12)
    big = _font("ui-bold", 22)
    cards = [
        ("Tokens proposed", m.get("tokens_proposed") or 0, INK),
        ("Tokens kept", m.get("tokens_kept") or 0, GREEN),
        ("Tokens saved", m.get("tokens_saved") or 0, INK),
        ("Save ratio", f"{100 * float(m.get('save_ratio') or 0):.2f}%", INK),
    ]
    x = 32
    for label, val, color in cards:
        draw.rounded_rectangle((x, y, x + 250, y + 78), radius=10, fill="#fff", outline=LINE)
        draw.text((x + 14, y + 10), label.upper(), fill=MUTED, font=font)
        draw.text((x + 14, y + 34), f"{val:,}" if isinstance(val, int) else str(val), fill=color, font=big)
        x += 262
    y += 110
    proposed = float(m.get("tokens_proposed") or 1)
    kept = float(m.get("tokens_kept") or 0)
    saved = float(m.get("tokens_saved") or 0)
    draw.text((32, y), "Kept vs discarded tokens", fill=MUTED, font=font)
    y += 24
    draw.rounded_rectangle((32, y, 1068, y + 16), radius=8, fill=GREY_BG)
    kw = 32 + int(1036 * (kept / proposed))
    draw.rounded_rectangle((32, y, max(40, kw), y + 16), radius=8, fill=GREEN)
    y += 28
    draw.text((32, y), f"{int(kept):,} kept  ·  {int(saved):,} saved  ·  latency {m.get('latency_ms_total') or 0} ms", fill=MUTED, font=font)
    _add_header(img, "F6 runtime  ·  token funnel from the JSONL ledger", runtime=True).save(dest)


def pillow_f9(payload: dict, dest: Path) -> None:
    events = payload.get("events") or []
    lanes = {"skip": [], "keep": [], "block": []}
    for event in events:
        lanes.get(event.get("decision") or "skip", lanes["skip"]).append(event)
    img, draw, y = _new_panel(1180, 520, "Retrieval stream (F9)", "Color on the snippet; lanes keep the figure readable in greyscale")
    font = _font("ui-bold", 12)
    mono = _font("mono", 12)
    why = _font("ui", 11)
    titles = [("Unfetched (grey)", "skip", GREY, GREY_BG), ("Helpful (green)", "keep", GREEN, GREEN_BG), ("Blocked / abandoned (red)", "block", RED, RED_BG)]
    col_w = 360
    for i, (title, key, fg, bg) in enumerate(titles):
        x = 32 + i * (col_w + 12)
        draw.text((x, y), title.upper(), fill=MUTED, font=font)
        draw.line((x, y + 22, x + col_w - 16, y + 22), fill=LINE)
        yy = y + 34
        for event in lanes[key]:
            text = str(event.get("text") or "")[:42]
            reason = str(event.get("reason") or "")[:48]
            draw.rounded_rectangle((x, yy, x + col_w - 16, yy + 52), radius=6, fill=bg)
            draw.text((x + 8, yy + 8), f"• {event.get('bullet') or ''}  {text}", fill=fg, font=mono)
            draw.text((x + 8, yy + 30), reason, fill=MUTED, font=why)
            yy += 60
    _add_header(img, "F9 runtime  ·  green / grey / red stream after the pivot demo", runtime=True).save(dest)


def pillow_f7(clarify: dict, dest: Path) -> None:
    blob = json.dumps(
        {
            "clarify": clarify.get("clarify"),
            "ranked": clarify.get("ranked"),
            "candidates": clarify.get("candidates"),
        },
        indent=2,
        ensure_ascii=False,
    )
    lines = blob.splitlines()
    img, draw, y = _new_panel(820, 160 + 18 * len(lines), "Low-confidence clarification (F7)", "pipeline.py turn on empty state · no ranked themes")
    draw.rounded_rectangle((32, y, 400, y + 28), radius=6, fill=RED_BG)
    draw.text((42, y + 6), "clarify.ask = true  ·  do not fetch", fill=RED, font=_font("ui-bold", 13))
    y += 44
    mono = _font("mono", 13)
    for line in lines:
        draw.text((40, y), line, fill=INK, font=mono)
        y += 18
    _add_header(img, "F7 runtime  ·  clarification JSON (empty ranked series)", runtime=True).save(dest)


def pillow_f8(memory: dict, dest: Path) -> None:
    working = memory.get("working") or {}
    session = memory.get("session") or {}
    left = json.dumps(
        {
            "theme_ids": working.get("theme_ids"),
            "green_fragments": working.get("green_fragments"),
            "budget_used": working.get("budget_used"),
        },
        indent=2,
        ensure_ascii=False,
    ).splitlines()
    right = json.dumps(
        {
            "abandoned_theme_ids": session.get("abandoned_theme_ids"),
            "last_p1_id": memory.get("last_p1_id"),
        },
        indent=2,
        ensure_ascii=False,
    ).splitlines()
    height = 200 + 18 * max(len(left), len(right))
    img, draw, y = _new_panel(1100, height, "Working vs session memory (F8)", "memory.json after the JWT → restyle demo")
    mono = _font("mono", 13)
    head = _font("ui-bold", 12)
    draw.text((40, y), "WORKING", fill=GREEN, font=head)
    draw.text((580, y), "SESSION", fill=RED, font=head)
    y += 28
    yy = y
    for line in left:
        draw.text((40, yy), line[:70], fill=INK, font=mono)
        yy += 18
    yy = y
    for line in right:
        draw.text((580, yy), line[:60], fill=INK, font=mono)
        yy += 18
    _add_header(img, "F8 runtime  ·  working memory vs archived session state", runtime=True).save(dest)


def render_runtime_pillow(payload: dict, clarify: dict, memory: dict) -> None:
    pillow_f1(payload, FIGURES / "f1_runtime.png")
    pillow_f2(payload, FIGURES / "f2_runtime.png")
    pillow_f3(payload, FIGURES / "f3_runtime.png")
    pillow_f4(payload, FIGURES / "f4_runtime.png")
    pillow_table(
        payload,
        FIGURES / "f5_runtime.png",
        "Relevance scores (F5)",
        f"scorer {payload.get('scorer')}  ·  τ {payload.get('tau')}",
        "F5 runtime  ·  snippet score vs τ on the incoming-fetch table",
    )
    pillow_f6(payload, FIGURES / "f6_runtime.png")
    pillow_f7(clarify, FIGURES / "f7_runtime.png")
    pillow_f8(memory, FIGURES / "f8_runtime.png")
    pillow_f9(payload, FIGURES / "f9_runtime.png")
    pillow_table(
        payload,
        FIGURES / "f10_runtime.png",
        "Incoming-fetch bullets (F10)",
        "Each candidate tagged with the parent theme rank (P1 / P2 / P3)",
        "F10 runtime  ·  priority bullets on the incoming-fetch table",
    )


def render_runtime_playwright(payload: dict, clarify: dict, memory: dict, demo_dir: Path) -> bool:
    sync_playwright = _try_playwright()
    if sync_playwright is None:
        return False
    stream_html = demo_dir / "stream.html"
    html_dir = demo_dir.parent / "html"
    html_dir.mkdir(parents=True, exist_ok=True)
    f7 = write_f7_html(clarify, html_dir / "f7.html")
    f8 = write_f8_html(memory, html_dir / "f8.html")
    headers = {
        "f1": "F1 runtime  ·  live theme pills on the replay dashboard",
        "f2": "F2 runtime  ·  allow / block keyword pills",
        "f3": "F3 runtime  ·  keep / skip / block mix",
        "f4": "F4 runtime  ·  blocked / abandoned lane after the pivot",
        "f5": "F5 runtime  ·  snippet score vs τ",
        "f6": "F6 runtime  ·  token cards and funnel",
        "f9": "F9 runtime  ·  green / grey / red stream lanes",
        "f10": "F10 runtime  ·  incoming-fetch bullets",
        "f7": "F7 runtime  ·  clarification JSON (empty ranked series)",
        "f8": "F8 runtime  ·  working vs session memory.json",
    }
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            page = browser.new_page(viewport={"width": 1280, "height": 1400}, reduced_motion="reduce")
            for fid, selectors in DASHBOARD_SELECTORS.items():
                crop = screenshot_dashboard(page, stream_html, selectors)
                _add_header(crop, headers[fid], runtime=True).save(FIGURES / f"{fid}_runtime.png")
            _add_header(screenshot_html(page, f7), headers["f7"], runtime=True).save(FIGURES / "f7_runtime.png")
            _add_header(screenshot_html(page, f8), headers["f8"], runtime=True).save(FIGURES / "f8_runtime.png")
            browser.close()
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"Playwright runtime screenshots failed ({exc}); using Pillow fallback.", file=sys.stderr)
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render methodology figures")
    parser.add_argument("--pillow-only", action="store_true")
    args = parser.parse_args(argv)
    FIGURES.mkdir(parents=True, exist_ok=True)

    print("Rendering code figures…")
    for spec in CODE_FIGURES:
        dest = render_code_figure(spec)
        print(f"  {dest.name}")

    with tempfile.TemporaryDirectory(prefix="dsg-method-") as tmp:
        root = Path(tmp)
        demo_dir = root / "demo"
        clarify_dir = root / "clarify"
        print("Running JWT pivot demo…")
        run_demo(demo_dir)
        payload = _load_demo_payload(demo_dir)
        print("Running F7 empty-state turn…")
        clarify = run_clarify(clarify_dir)
        memory = json.loads((demo_dir / "memory.json").read_text(encoding="utf-8"))
        used_pw = False
        if not args.pillow_only:
            print("Screenshotting runtime via Playwright…")
            used_pw = render_runtime_playwright(payload, clarify, memory, demo_dir)
        if not used_pw:
            print("Rendering runtime figures with Pillow…")
            render_runtime_pillow(payload, clarify, memory)
        print("runtime backend:", "playwright" if used_pw else "pillow")
        print("clarify.ask:", bool((clarify.get("clarify") or {}).get("ask")))
    print(f"Wrote figures to {FIGURES}")
    return 0


if __name__ == "__main__":
    # ImageFormatter needs a display-style font name on Windows.
    raise SystemExit(main())
