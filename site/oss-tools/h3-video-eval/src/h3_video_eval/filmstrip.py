"""Annotated PNG frames and a zero-CDN HTML filmstrip.

PNG encoding is pure stdlib (zlib + struct + crc32); the HTML references
only inline base64 data URIs, so a filmstrip works fully offline.
"""
from __future__ import annotations

import base64
import struct
import zlib
from typing import Sequence, Tuple

from .core import AnalysisResult, Frame, detect_artifacts

__all__ = ["png_bytes", "annotate_frame", "filmstrip_html"]

MOUTH_BOX_COLOR = (34, 197, 94)     # green outline
ENERGY_BAR_COLOR = (245, 158, 11)   # amber, top bar
MOTION_BAR_COLOR = (59, 130, 246)   # blue, bottom bar
BAR_HEIGHT = 2

_CSS = """
:root { color-scheme: dark; }
body { margin: 0; background: #111318; color: #e5e7eb;
       font: 14px/1.45 system-ui, sans-serif; }
header { padding: 18px 22px 10px; }
h1 { font-size: 18px; margin: 0 0 10px; }
.summary { display: flex; flex-wrap: wrap; gap: 14px; margin: 0; }
.summary div { background: #1b1e26; border: 1px solid #2a2e39;
               border-radius: 8px; padding: 8px 12px; }
.summary dt { font-size: 11px; text-transform: uppercase; color: #9ca3af; }
.summary dd { margin: 2px 0 0; font-size: 15px; font-weight: 600; }
.strip { display: flex; flex-wrap: wrap; gap: 10px; padding: 12px 22px 22px; }
figure { margin: 0; background: #1b1e26; border: 1px solid #2a2e39;
         border-radius: 8px; padding: 6px; }
figure img { display: block; image-rendering: pixelated; }
figcaption { font-size: 11px; color: #9ca3af; margin-top: 4px; }
.bar { display: block; height: 4px; background: #2a2e39; border-radius: 2px;
       margin-top: 2px; overflow: hidden; }
.bar > span { display: block; height: 100%; }
.bar.energy > span { background: #f59e0b; }
.bar.motion > span { background: #3b82f6; }
.badge { display: inline-block; margin: 3px 4px 0 0; padding: 0 5px;
         border-radius: 4px; font-size: 10px; font-weight: 700;
         text-transform: uppercase; color: #111318; }
.badge.flicker { background: #ef4444; }
.badge.freeze { background: #9ca3af; }
.badge.seam { background: #d946ef; }
footer { padding: 0 22px 20px; color: #6b7280; font-size: 12px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 8px; padding: 0 22px 6px; }
.toolbar button { background: #1b1e26; color: #e5e7eb; border: 1px solid #2a2e39;
                 border-radius: 999px; padding: 5px 12px;
                 font: 12px/1 system-ui, sans-serif; cursor: pointer; }
.toolbar button[aria-pressed="true"] { background: #e5e7eb; color: #111318;
                                      border-color: #e5e7eb; }
body.f-lag figure:not([data-lag="1"]) { display: none; }
body.f-flicker figure:not([data-flicker="1"]) { display: none; }
body.f-freeze figure:not([data-freeze="1"]) { display: none; }
body.f-seam figure:not([data-seam="1"]) { display: none; }
.compare { padding: 4px 22px 10px; }
.compare h2 { font-size: 13px; text-transform: uppercase; color: #9ca3af;
              margin: 10px 0 6px; }
.cmp-row { display: flex; align-items: flex-end; gap: 2px; height: 56px;
          background: #1b1e26; border: 1px solid #2a2e39; border-radius: 8px;
          padding: 4px 6px; margin-bottom: 6px; }
.cmp-cell { flex: 1 1 0; min-width: 2px; border-radius: 1px; }
.cmp-cell.audio { background: #f59e0b; }
.cmp-cell.mouth { background: #3b82f6; }
.cmp-cell.gap { background: transparent; border: 1px dashed #2a2e39; }
.cmp-note { font-size: 11px; color: #6b7280; margin: 4px 0 0; }
"""


def png_bytes(width: int, height: int, rgb: bytes) -> bytes:
    """Encode RGB bytes as a PNG (8-bit, color type 2, filter 0)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    stride = width * 3
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        rows += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def annotate_frame(frame: Frame, box: Tuple[int, int, int, int],
                   energy_level: float, motion_level: float) -> bytes:
    """Draw the mouth-box outline + energy/motion bars; returns RGB bytes."""
    rgb = bytearray(frame.rgb)
    w, h = frame.width, frame.height
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)

    def put(x: int, y: int, color: Tuple[int, int, int]) -> None:
        if 0 <= x < w and 0 <= y < h:
            i = (y * w + x) * 3
            rgb[i:i + 3] = color

    for x in range(x0, x1):
        put(x, y0, MOUTH_BOX_COLOR)
        put(x, y1 - 1, MOUTH_BOX_COLOR)
    for y in range(y0, y1):
        put(x0, y, MOUTH_BOX_COLOR)
        put(x1 - 1, y, MOUTH_BOX_COLOR)
    e_w = int(round(w * min(1.0, max(0.0, energy_level))))
    for x in range(e_w):
        for dy in range(BAR_HEIGHT):
            put(x, dy, ENERGY_BAR_COLOR)
    m_w = int(round(w * min(1.0, max(0.0, motion_level))))
    for x in range(m_w):
        for dy in range(BAR_HEIGHT):
            put(x, h - 1 - dy, MOTION_BAR_COLOR)
    return bytes(rgb)


def _direction(lag: int) -> str:
    if lag > 0:
        return "mouth lags audio"
    if lag < 0:
        return "mouth leads audio"
    return "in sync"


def filmstrip_html(result: AnalysisResult, frames: Sequence[Frame],
                   title: str = "H3 mouth-lag filmstrip") -> str:
    """One self-contained HTML document: summary, filter toolbar, annotated
    frame strip and a lag-aligned audio-vs-mouth compare panel.

    Frames carry the mouth box, energy/motion bars, detector badges (temporal
    flicker, frame freeze, mouth-seam spikes) and per-category data
    attributes so the inline toolbar can filter the strip; the compare panel
    shows the audio-energy row against the mouth-motion row offset by the
    best lag. Everything is inline, so it works with zero CDN requests.
    """
    if not frames:
        frames = result.frames
    art = result.artifacts
    if art is None and frames:
        art = detect_artifacts(frames, result.mouth_box)
    flicker = set(art.flicker_spikes) if art else set()
    seam = set(art.seam_spikes) if art else set()
    frozen = set()
    if art:
        for start, end in art.freeze_runs:
            frozen.update(range(start, end + 1))
    max_energy = max((s.energy for s in result.per_frame), default=0.0) or 1.0
    max_motion = max((s.motion for s in result.per_frame), default=0.0) or 1.0
    lag_frames = result.lag.lag_frames
    per = result.per_frame
    cells = []
    for frame, stat in zip(frames, result.per_frame):
        e_pct = 100.0 * stat.energy / max_energy
        m_pct = 100.0 * stat.motion / max_motion
        img = base64.b64encode(
            png_bytes(frame.width, frame.height,
                      annotate_frame(frame, result.mouth_box,
                                     e_pct / 100.0, m_pct / 100.0))
        ).decode("ascii")
        badges = ""
        if stat.index in flicker:
            badges += "<span class=\"badge flicker\">flicker</span>"
        if stat.index in frozen:
            badges += "<span class=\"badge freeze\">freeze</span>"
        if stat.index in seam:
            badges += "<span class=\"badge seam\">seam</span>"
        prev_i = stat.index - lag_frames
        prev = per[prev_i] if 0 <= prev_i < len(per) else None
        lag_hit = int(stat.motion > 0 and prev is not None and prev.energy > 0)
        cells.append(
            "<figure data-flicker=\"%d\" data-freeze=\"%d\" data-seam=\"%d\" "
            "data-lag=\"%d\"><img width=\"%d\" height=\"%d\" alt=\"frame %d\" "
            "src=\"data:image/png;base64,%s\">"
            "<figcaption>#%d t=%.3fs"
            "<span class=\"bar energy\"><span style=\"width:%.1f%%\"></span></span>"
            "<span class=\"bar motion\"><span style=\"width:%.1f%%\"></span></span>"
            "%s</figcaption></figure>"
            % (int(stat.index in flicker), int(stat.index in frozen),
               int(stat.index in seam), lag_hit,
               frame.width, frame.height, stat.index, img,
               stat.index, stat.t_seconds, e_pct, m_pct, badges)
        )
    lag = result.lag
    n_flicker = len(art.flicker_spikes) if art else 0
    n_freeze = len(art.freeze_runs) if art else 0
    n_seam = len(art.seam_spikes) if art else 0
    summary = (
        "<dl class=\"summary\">"
        "<div><dt>Mouth lag</dt><dd>%d frames (%.3f s)</dd></div>"
        "<div><dt>Correlation</dt><dd>%.3f</dd></div>"
        "<div><dt>Clip</dt><dd>%d frames @ %.1f fps</dd></div>"
        "<div><dt>Direction</dt><dd>%s</dd></div>"
        "<div><dt>Flicker spikes</dt><dd>%d</dd></div>"
        "<div><dt>Freeze runs</dt><dd>%d</dd></div>"
        "<div><dt>Seam spikes</dt><dd>%d</dd></div>"
        "</dl>"
        % (lag.lag_frames, lag.lag_frames / result.fps, lag.score,
           result.n_frames, result.fps, _direction(lag.lag_frames),
           n_flicker, n_freeze, n_seam)
    )
    toolbar = (
        "<div class=\"toolbar\" role=\"group\" aria-label=\"Frame filters\">"
        "<button type=\"button\" data-filter=\"all\" aria-pressed=\"true\">"
        "All frames</button>"
        "<button type=\"button\" data-filter=\"lag\" aria-pressed=\"false\">"
        "Lag-aligned</button>"
        "<button type=\"button\" data-filter=\"flicker\" aria-pressed=\"false\">"
        "Flicker</button>"
        "<button type=\"button\" data-filter=\"freeze\" aria-pressed=\"false\">"
        "Freeze</button>"
        "<button type=\"button\" data-filter=\"seam\" aria-pressed=\"false\">"
        "Seam</button>"
        "</div>"
    )
    compare = ""
    if per:
        audio_cells, mouth_cells = [], []
        for st in per:
            a_pct = 100.0 * st.energy / max_energy
            audio_cells.append(
                "<span class=\"cmp-cell audio\" title=\"frame %d energy %.3f\" "
                "style=\"height:%.1f%%\"></span>"
                % (st.index, st.energy, a_pct))
            j = st.index - lag_frames
            if 0 <= j < len(per):
                m_pct = 100.0 * per[j].motion / max_motion
                mouth_cells.append(
                    "<span class=\"cmp-cell mouth\" title=\"mouth of frame %d "
                    "aligned to audio frame %d (motion %.3f)\" "
                    "style=\"height:%.1f%%\"></span>"
                    % (per[j].index, st.index, per[j].motion, m_pct))
            else:
                mouth_cells.append(
                    "<span class=\"cmp-cell gap\" title=\"no mouth frame at "
                    "offset %d\"></span>" % st.index)
        compare = (
            "<section class=\"compare\">"
            "<h2>Audio vs mouth — lag-aligned (%s)</h2>"
            "<div class=\"cmp-row\">%s</div>"
            "<div class=\"cmp-row\">%s</div>"
            "<p class=\"cmp-note\">Top row: audio energy per frame. Bottom "
            "row: mouth motion offset by the best lag (%d frames) — a dashed "
            "cell means no mouth frame existed at that offset.</p>"
            "</section>"
            % (_direction(lag_frames), "".join(audio_cells),
               "".join(mouth_cells), abs(lag_frames))
        )
    script = (
        "<script>\n"
        "document.querySelectorAll(\".toolbar button\").forEach(function (b) {\n"
        "  b.addEventListener(\"click\", function () {\n"
        "    document.body.className = b.dataset.filter === \"all\"\n"
        "      ? \"\" : \"f-\" + b.dataset.filter;\n"
        "    document.querySelectorAll(\".toolbar button\").forEach(function (o) {\n"
        "      o.setAttribute(\"aria-pressed\", o === b ? \"true\" : \"false\");\n"
        "    });\n"
        "  });\n"
        "});\n"
        "</script>"
    )
    return (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<title>%s</title>\n<style>%s</style>\n</head>\n<body>\n"
        "<header>\n<h1>%s</h1>\n%s\n%s\n</header>\n"
        "<main class=\"strip\">\n%s\n</main>\n"
        "%s\n"
        "<footer>h3-video-eval: green box = mouth region, amber bar = audio "
        "energy, blue bar = mouth motion. Badges: red = temporal-flicker "
        "spike, grey = frame freeze, magenta = mouth-seam spike. Toolbar "
        "buttons filter the strip to one category; the compare panel shows "
        "audio energy against lag-aligned mouth motion. "
        "Zero-CDN, works offline.</footer>\n"
        "%s\n</body>\n</html>\n"
        % (title, _CSS, title, summary, toolbar, "\n".join(cells),
           compare, script)
    )
