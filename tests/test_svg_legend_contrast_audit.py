"""mm2 W445: SVG chart-legend dark-contrast audit (tools/svg_legend_contrast_audit.py).

Pins the measurement laws (WCAG 1.4.3 text 4.5:1, SC 1.4.11 non-text 3:1,
adjacent-series ambiguity 3:1), the panel/backdrop resolution chain, the
fill-opacity compositing law, and the legend-cluster gate that keeps
sparkline bars, numeric axis ticks and scattered data-point circles out.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from svg_legend_contrast_audit import (  # noqa: E402
    ROOT, audit, audit_block, composite, legend_entries, main, page_background,
    panel_of, ratio,
)

SITE = ROOT / "site"


def svg(body: str) -> str:
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">'
            + body + "</svg>")


def legend(rows, panel: str | None = "#10151c", dy: int = 24) -> str:
    """A vertical legend stack: swatch at x=20, label at x=40, baseline +4."""
    parts = []
    if panel:
        parts.append(f'<rect width="400" height="200" fill="{panel}"/>')
    for i, (sw, tx, label, size) in enumerate(rows):
        y = 40 + i * dy
        parts.append(f'<rect x="20" y="{y - 5}" width="12" height="10" '
                     f'fill="{sw}"/>')
        parts.append(f'<text x="40" y="{y + 4}" fill="{tx}" '
                     f'font-size="{size}">{label}</text>')
    return svg("".join(parts))


# ---- the math -------------------------------------------------------------

def test_ratio_known_pairs():
    assert ratio("#000000", "#ffffff") == 21.0  # symmetric
    # 3.0 is the SC 1.4.11 line: straddle it so the threshold cannot drift.
    assert ratio("#585858", "#000000") < 3.0 < ratio("#5a5a5a", "#000000")
    # 4.5 is the AA line: same straddle on the text threshold.
    assert ratio("#6e6e6e", "#000000") < 4.5 < ratio("#767676", "#000000")


def test_composite_source_over():
    assert composite("#ffffff", "#000000", 0.5) == "#808080"
    assert composite("#ff0000", "#0000ff", 1.0) == "#ff0000"
    assert composite("#ff0000", "#0000ff", 0.0) == "#0000ff"


# ---- backdrop resolution --------------------------------------------------

def test_full_cover_rect_panel_beats_page_background():
    s = legend([("#58a6ff", "#e6edf3", "aggregate", 13),
                ("#f78166", "#e6edf3", "optimal", 13)], panel="#0d1117")
    assert panel_of(s, "#ffffff") == "#0d1117"


def test_partial_rect_does_not_become_the_panel():
    # 200x200 over a 400x200 viewBox is only 50%: the page stays the panel.
    s = svg('<rect width="200" height="200" fill="#0d1117"/>')
    assert panel_of(s, "#0b0d12") == "#0b0d12"


def test_page_background_chain(tmp_path):
    assert page_background(
        '<style>:root{--bg:#0b0d12}</style><body style="background:#123456">',
        SITE) == "#123456"
    assert page_background('<body style="background:#161b22">x',
                           SITE) == "#161b22"
    assert page_background("<style>:root{--bg:#0b0d12}</style><body>x",
                           SITE) == "#0b0d12"
    bare = tmp_path / "sub"
    bare.mkdir()
    assert page_background("<html><body>x</body></html>", bare) == "#ffffff"
    assert page_background('<body style="background:var(--bg)">x',
                           SITE) == "#0b0d12"  # site style.css beside page


# ---- the cluster gate -----------------------------------------------------

def test_sparkline_bars_are_not_a_legend():
    bars = "".join(f'<rect x="{20 + i * 16}" y="40" width="4" height="1" '
                   f'fill="#3fb950"/>' for i in range(6))
    labels = "".join(f'<text x="{20 + i * 16}" y="48" fill="#8b949e" '
                     f'font-size="11">t{i}</text>' for i in range(6))
    assert legend_entries(svg(bars + labels)) == []


def test_axis_tick_circles_are_not_a_legend():
    dots = "".join(f'<circle cx="{56 + i * 43}" cy="{196 - i * 50}" r="4" '
                   f'fill="#58a6ff"/>' for i in range(4))
    ticks = "".join(f'<text x="{56 + i * 43}" y="{200 - i * 50}" '
                    f'fill="#8b949e" font-size="10">{i * 25}</text>'
                    for i in range(4))
    assert legend_entries(svg(dots + ticks)) == []


def test_isolated_chip_is_not_a_legend():
    s = svg('<rect x="12" y="18" width="10" height="10" fill="#d29922"/>'
            '<text x="28" y="27" fill="#e3e8f0" font-size="12.5">4.5 / 5</text>')
    assert legend_entries(s) == []


def test_legend_stack_is_detected_in_reading_order():
    s = legend([("#58a6ff", "#e6edf3", "aggregate", 13),
                ("#f78166", "#e6edf3", "optimal", 13),
                ("#3fb950", "#e6edf3", "median", 13)])
    es = legend_entries(s)
    assert [e["text"]["label"] for e in es] == ["aggregate", "optimal",
                                                "median"]


def test_two_row_horizontal_legend_stack_is_detected():
    rows = "".join(f'<rect x="{30 + i * 90}" y="45" width="12" height="10" '
                   f'fill="{sw}"/><text x="{50 + i * 90}" y="54" '
                   f'fill="#e6edf3" font-size="13">{n}</text>'
                   for i, (sw, n) in enumerate((("#58a6ff", "left"),
                                                ("#f78166", "right"))))
    assert len(legend_entries(svg(rows))) == 2


# ---- laws -----------------------------------------------------------------

def test_low_contrast_swatch_fails_sc_1_4_11():
    s = legend([("#0b0d12", "#e6edf3", "shadow", 13),
                ("#58a6ff", "#e6edf3", "blue", 13)])
    hits = [v for v in audit_block("p.html", 0, s, "#10151c")
            if v["law"] == "LEGEND_SWATCH_LOW_CONTRAST"]
    assert hits and hits[0]["swatch"] == "#0b0d12" and hits[0]["ratio"] < 3.0


def test_translucent_swatch_is_composited_before_measuring():
    # #58a6ff at fill-opacity 0.16 over a dark panel is nearly the panel:
    # it must fail even though the raw hex clears 3:1.
    s = legend([("#58a6ff", "#e6edf3", "band", 13),
                ("#f78166", "#e6edf3", "line", 13)], panel="#0d1117")
    s = s.replace('width="12" height="10" fill="#58a6ff"',
                  'width="22" height="10" fill="#58a6ff" fill-opacity="0.16"')
    assert ratio("#58a6ff", "#0d1117") >= 3.0  # raw would pass
    hits = [v for v in audit_block("p.html", 0, s, "#0d1117")
            if v["law"] == "LEGEND_SWATCH_LOW_CONTRAST"]
    assert hits and hits[0]["ratio"] < 3.0


def test_legend_text_below_aa_fails_and_large_text_passes():
    # #6e7481 on #10151c is 3.91: fails AA 4.5 normal, passes 3.0 large.
    s = legend([("#58a6ff", "#6e7481", "dim label", 13),
                ("#f0f6fc", "#e6edf3", "bright", 13)])
    hits = [v for v in audit_block("p.html", 0, s, "#10151c")
            if v["law"] == "LEGEND_TEXT_AA"]
    assert hits and hits[0]["label"] == "dim label"
    assert hits[0]["ratio"] < 4.5
    big = legend([("#58a6ff", "#6e7481", "huge", 24),
                  ("#f0f6fc", "#e6edf3", "bright", 13)])
    assert not [v for v in audit_block("p.html", 0, big, "#10151c")
                if v["law"] == "LEGEND_TEXT_AA" and v["label"] == "huge"]


def test_adjacent_swatch_ambiguity_fails_only_inside_the_legend():
    s = legend([("#7fd6a5", "#e6edf3", "strict", 13),
                ("#ff8fa8", "#e6edf3", "lenient", 13)])
    hits = [v for v in audit_block("p.html", 0, s, "#0b0d12")
            if v["law"] == "LEGEND_SWATCH_AMBIGUOUS_ADJ"]
    assert hits and hits[0]["ratio"] < 3.0
    assert hits[0]["adjacent"] == "#7fd6a5"


def test_compliant_dark_legend_is_clean():
    s = legend([("#58a6ff", "#e6edf3", "one", 13),
                ("#f78166", "#e6edf3", "two", 13),
                ("#3fb950", "#e6edf3", "three", 13)])
    assert audit_block("p.html", 0, s, "#0b0d12") == []


def test_horizontal_line_keys_form_a_legend():
    """pass_at_k-style legends key series with 22px horizontal <line>s on a
    ~18px pitch, not rects; vertical/horizontal axis lines must not qualify."""
    keys = "".join(f'<line x1="56" y1="{372 + i * 18}" x2="78" '
                   f'y2="{372 + i * 18}" stroke="{sw}"/>'
                   f'<text x="86" y="{376 + i * 18}" fill="#e6edf3" '
                   f'font-size="11.5">{n}</text>'
                   for i, (sw, n) in enumerate((("#58a6ff", "series a"),
                                                ("#3fb950", "series b"),
                                                ("#d29922", "series c"))))
    axes = ('<line x1="0" y1="300" x2="400" y2="300" stroke="#30363d"/>'
            '<line x1="40" y1="0" x2="40" y2="200" stroke="#30363d"/>')
    got = legend_entries(svg(keys + axes))
    assert [e["text"]["label"] for e in got] == ["series a", "series b",
                                                  "series c"]


# ---- corpus + CLI ---------------------------------------------------------

def test_live_corpus_has_exactly_the_shipped_findings():
    stats = audit(SITE)
    assert stats["svg_blocks"] > 200
    laws = [v["law"] for v in stats["violations"]]
    assert laws == ["LEGEND_SWATCH_LOW_CONTRAST",
                    "LEGEND_SWATCH_AMBIGUOUS_ADJ"]
    band, rag = stats["violations"]
    assert band["page"] == ("media/charts/pass-at-k-confidence/"
                            "pass_at_k_confidence.svg")
    assert band["panel"] == "#0d1117" and band["swatch"] == "#19293c"
    assert rag["page"] == "rag-injection-fuzz-walkthrough.html"
    assert {rag["swatch"], rag["adjacent"]} == {"#7fd6a5", "#ff8fa8"}
    assert band["ratio"] < 3.0 and rag["ratio"] < 3.0


def test_cli_exit_codes_and_evidence(tmp_path):
    site = tmp_path / "site"
    (site / "blog").mkdir(parents=True)
    (site / "blog" / "bad.html").write_text(
        "<html><body>" + legend([
            ("#0b0d12", "#e6edf3", "shadow", 13),
            ("#101820", "#e6edf3", "deeper", 13)]) + "</body></html>",
        encoding="utf8")
    out = tmp_path / "runs"
    assert main(["--site", str(site), "--out", str(out), "--json"]) == 1
    doc = json.loads((out / "results.json").read_text(encoding="utf8"))
    assert doc["schema"] == "mm2.svg_legend_contrast_audit/1"
    assert doc["violations"]
    assert "FINDINGS" in (out / "report.md").read_text(encoding="utf8")

    good = tmp_path / "ok" / "site"
    good.mkdir(parents=True)
    (good / "a.html").write_text("<html><body>" + legend([
        ("#1f6feb", "#e6edf3", "one", 13),
        ("#f0f6fc", "#e6edf3", "two", 13)]) + "</body></html>",
        encoding="utf8")
    assert main(["--root", str(tmp_path / "ok")]) == 0
    assert main(["--root", str(tmp_path / "nope")]) == 2


def test_deterministic_output_bytes(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        assert main(["--site", str(SITE), "--out", str(out), "--json"]) == 1
    assert (a / "results.json").read_bytes() == (b / "results.json").read_bytes()
    assert (a / "report.md").read_bytes() == (b / "report.md").read_bytes()


def test_cli_runs_as_executable():
    r = subprocess.run([sys.executable,
                        str(ROOT / "tools" / "svg_legend_contrast_audit.py"),
                        "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--root" in r.stdout
