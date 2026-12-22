"""Targeted tests for tools/explainer_sheet_html.py (schema l3-portfolio/explainer-sheet/v1).

Pins the 30s explainer video shot-list & script sheet laws: beat count/order,
the boundary-inclusive RUNTIME law (0.8x..1.2x target -> ON-TARGET),
cumulative m:ss timecodes, caption carries target+runtime+verdict, shot
optional (em-dash placeholder), seconds FORMAT, ESCAPE, dark house palette,
PRINT-CSS, NO-JS, single-file document structure, DETERMINISM, --title
override, optional PRODUCT trimming, payload fields, and CLI rc 0/2.
19 law pins (incl. example-render + dogfood-drift) + 16 parametrized
fail-closed kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explainer_sheet_html as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def beat(label: str, seconds: float = 6, **kw) -> dict:
    b = {
        "label": label,
        "seconds": seconds,
        "voiceover": "VO for %s" % label,
        "caption": "Caption for %s" % label,
    }
    b.update(kw)
    return b


def spec(n_beats: int = 5, target: float = 30) -> dict:
    beats = [beat("B%d" % i, 6) for i in range(n_beats)]
    # make the total exactly `target` when n_beats*6 != target
    if beats:
        beats[0]["seconds"] = target - 6 * (len(beats) - 1)
    return {
        "schema": "l3-portfolio/explainer-sheet/v1",
        "title": "Video sheet",
        "product": "example.com",
        "target_seconds": target,
        "beats": beats,
    }


def html_of(n_beats: int = 5, target: float = 30) -> str:
    return cli.render(spec(n_beats, target))[0]


# --- law pins -----------------------------------------------------------------


def test_beat_count_and_order_law():
    for n, ok in ((0, False), (1, True), (12, True), (13, False)):
        s = spec(max(n, 1))
        s["beats"] = [beat("B%d" % i, 6) for i in range(n)]
        if ok:
            out = cli.render(s)[0]
            assert out.count('<th scope="row">%d</th>' % n) == 1
            labels = [s["beats"][i]["label"] for i in range(n)]
            pos = [out.index('>%s</th>' % lb) for lb in labels]
            assert pos == sorted(pos)  # input order, never sorted
        else:
            with pytest.raises(cli.Fail) as ei:
                cli.render(s)
            assert ei.value.kind == "beat-count"


def test_timecode_law():
    s = spec(1)
    s["beats"] = [beat("a", 4), beat("b", 61), beat("c", 90)]
    out = cli.render(s)[0]
    assert '<td class="es-time">0:00&ndash;0:04</td>' in out
    assert '<td class="es-time">0:04&ndash;1:05</td>' in out
    assert '<td class="es-time">1:05&ndash;2:35</td>' in out


def test_verdict_law():
    # total == target -> ON-TARGET
    _, p = cli.render(spec(5, 30))
    assert p["verdict"] == "ON-TARGET" and p["total_seconds"] == 30
    # boundary-inclusive: exactly 0.8x and exactly 1.2x are ON-TARGET
    _, p80 = cli.render(spec(1, 10))  # total 4? no: spec() forces total==target
    assert p80["verdict"] == "ON-TARGET"
    s = spec(1, 10)
    s["beats"][0]["seconds"] = 8  # == 0.8 * 10 -> ON-TARGET
    _, p_lo = cli.render(s)
    assert p_lo["verdict"] == "ON-TARGET"
    s["beats"][0]["seconds"] = 12  # == 1.2 * 10 -> ON-TARGET
    _, p_hi = cli.render(s)
    assert p_hi["verdict"] == "ON-TARGET"
    s["beats"][0]["seconds"] = 7.9  # < 0.8*10 -> UNDER
    _, p_un = cli.render(s)
    assert p_un["verdict"] == "UNDER"
    s["beats"][0]["seconds"] = 12.1  # > 1.2*10 -> OVER
    _, p_ov = cli.render(s)
    assert p_ov["verdict"] == "OVER"
    out = html_of()
    assert '<span class="b b-pass">ON-TARGET</span>' in out  # text badge


def test_caption_carries_target_runtime_verdict_law():
    out = html_of()
    assert "<caption>Video sheet | target 30 s | runtime 30 s | ON-TARGET</caption>" in out


def test_shot_optional_law():
    s = spec(1)
    s["beats"][0].pop("shot", None)
    out = cli.render(s)[0]
    assert '<td class="es-shot">&mdash;</td>' in out
    s["beats"][0]["shot"] = "A & B"
    assert '<td class="es-shot">A &amp; B</td>' in cli.render(s)[0]


def test_voiceover_caption_cells_law():
    out = html_of()
    assert '<td class="es-vo">VO for B0</td>' in out
    assert '<td class="es-cap">Caption for B4</td>' in out


def test_seconds_format_law():
    s = spec(1)
    s["beats"][0]["seconds"] = 2.5
    out = cli.render(s)[0]
    assert "2.5 s of 30 s target" in out  # %g trim + tfoot format


def test_escape_law():
    s = spec(1)
    s["title"] = "A & B <c>"
    s["product"] = "ex &ample.com"
    s["beats"][0] = beat("L <x>", 6, voiceover="v &w", caption="c <y>", shot="s >z")
    out = cli.render(s)[0]
    assert "<h1>A &amp; B &lt;c&gt;</h1>" in out
    assert '<p class="es-product">ex &amp;ample.com</p>' in out
    assert ">L &lt;x&gt;</th>" in out
    assert '<td class="es-vo">v &amp;w</td>' in out
    assert '<td class="es-cap">c &lt;y&gt;</td>' in out
    assert '<td class="es-shot">s &gt;z</td>' in out


def test_palette_law():
    out = html_of()
    for hex_ in ("#070b13", "#101828", "#e6edf7", "#a882ff", "#38bdf8", "#fb7185"):
        assert hex_ in out


def test_print_css_law():
    out = html_of()
    assert "@media print" in out
    assert "print-color-adjust:exact" in out


def test_no_js_law():
    assert "<script" not in html_of()


def test_document_law():
    out = html_of()
    assert out.startswith("<!doctype html>")
    assert '<html lang="en">' in out
    assert '<meta charset="utf-8">' in out
    assert "<main" in out and "<h1>Video sheet</h1>" in out
    assert "<title>Video sheet</title>" in out
    assert out.rstrip().endswith("</html>")


def test_determinism_law():
    assert html_of() == html_of()


def test_title_override_law():
    out, payload = cli.render(spec(1), title_override="Custom Title")
    assert "<h1>Custom Title</h1>" in out
    assert payload["title"] == "Custom Title"


def test_product_optional_law():
    s = spec(1)
    del s["product"]
    out = cli.render(s)[0]
    assert '<p class="es-product">' not in out
    s["product"] = "  spaced.com  "
    assert '<p class="es-product">spaced.com</p>' in cli.render(s)[0]


def test_payload_law():
    _, payload = cli.render(spec(5, 30))
    assert payload["schema"] == "l3-portfolio/explainer-sheet/v1"
    assert payload["beats"] == 5
    assert payload["target_seconds"] == 30
    assert payload["total_seconds"] == 30
    assert payload["verdict"] == "ON-TARGET"
    assert payload["bytes"] > 500


def test_cli_rc_law(tmp_path):
    p = tmp_path / "sheet.json"
    p.write_text(json.dumps(spec()))
    r = subprocess.run(
        [sys.executable, str(cli.__file__), str(p)],
        capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "<!doctype html>" in r.stdout
    rj = subprocess.run(
        [sys.executable, str(cli.__file__), str(p), "--json"],
        capture_output=True, text=True, check=False)
    assert rj.returncode == 0 and json.loads(rj.stdout)["beats"] == 5
    rt = subprocess.run(
        [sys.executable, str(cli.__file__), str(p), "--title", "T&x"],
        capture_output=True, text=True, check=False)
    assert rt.returncode == 0 and "<h1>T&amp;x</h1>" in rt.stdout
    # usage: no positional
    r2 = subprocess.run(
        [sys.executable, str(cli.__file__)],
        capture_output=True, text=True, check=False)
    assert r2.returncode == 2 and "usage" in r2.stderr
    # bad-spec-json
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    r3 = subprocess.run(
        [sys.executable, str(cli.__file__), str(bad)],
        capture_output=True, text=True, check=False)
    assert r3.returncode == 2 and "bad-spec-json" in r3.stderr


def test_example_render_law():
    ex = REPO / "tools" / "explainer_sheet_example.json"
    if not ex.exists():
        pytest.skip("example not yet added")
    out, payload = cli.render(json.loads(ex.read_text()))
    assert "<h1>H3 overview — 30s video production sheet</h1>" in out
    assert payload["beats"] == 5 and payload["total_seconds"] == 30
    assert payload["verdict"] == "ON-TARGET"
    assert "0:00&ndash;0:04" in out and "29:30&ndash;0:30" not in out
    assert "<script" not in out


def test_example_dogfood_law():
    dog = REPO / "runs" / "explainer-sheet" / "sheet.html"
    if not dog.exists():
        pytest.skip("dogfood not yet rendered")
    ex = REPO / "tools" / "explainer_sheet_example.json"
    out = cli.render(json.loads(ex.read_text()))[0]
    assert dog.read_text() == out  # byte-identical drift pin


# --- parametrized fail-closed kinds (16) --------------------------------------


def _mut(kind: str, mutate) -> dict:
    s = spec(1)
    mutate(s)
    return s


KIND_CASES = [
    ("bad-schema", lambda s: s.update(schema="l3-portfolio/other/v1")),
    ("bad-title", lambda s: s.update(title="   ")),
    ("bad-product", lambda s: s.update(product=42)),
    ("bad-target-type", lambda s: s.update(target_seconds="30")),
    ("bad-target-finite", lambda s: s.update(target_seconds=float("inf"))),
    ("bad-target-range", lambda s: s.update(target_seconds=0)),
    ("beats-not-list", lambda s: s.update(beats={"label": "x"})),
    ("beat-count", lambda s: s.update(beats=[])),
    ("bad-beat-entry", lambda s: s.update(beats=["not-a-dict"])),
    ("bad-beat-label", lambda s: s["beats"][0].update(label="")),
    ("bad-beat-seconds", lambda s: s["beats"][0].update(seconds="6")),
    ("bad-beat-voiceover", lambda s: s["beats"][0].pop("voiceover")),
    ("bad-beat-caption", lambda s: s["beats"][0].update(caption=None)),
    ("bad-beat-shot", lambda s: s["beats"][0].update(shot=7)),
    ("seconds-nonfinite", lambda s: s["beats"][0].update(seconds=float("nan"))),
    ("seconds-nonpositive", lambda s: s["beats"][0].update(seconds=-1)),
]


@pytest.mark.parametrize("kind,mutate", KIND_CASES, ids=[k for k, _ in KIND_CASES])
def test_fail_closed_kinds(kind, mutate):
    with pytest.raises(cli.Fail) as ei:
        cli.render(_mut(kind, mutate))
    assert ei.value.kind == kind
