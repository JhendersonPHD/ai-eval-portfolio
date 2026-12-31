"""W336 — pins for scripts/check_svg_title_a11y.py
(l3-portfolio/svg-title-a11y/v1).

Five tests, each on behaviour the runtime-root audit exists to add over W282
(scripts/portfolio_inline_svg_title_cli.py, which owns the static name law):

1. a runtime root inside <script> CDATA is invisible to W282's parser yet
   recovered here, and the two counts sum to the raw <svg> occurrence count.
2. R1 fires on an unnamed non-decorative runtime root; a <title> child, an
   aria-label, and a decorative root each suppress it.
3. R2 fires on the contradiction W282 can never judge (it returns None for
   every aria-hidden root): decorative + role=img, and decorative + name.
4. R3 reports a tag split across JS string fragments as an unjudgeable
   coverage gap, never as a pass and never as R1.
5. the CLI end to end: rc ladder (0 clean / 1 violations / 2 InputLaw),
   --max-examples truncation, and byte-identical Markdown + JSON across
   consecutive runs.

Pure in-memory strings plus tiny tmp_path fixtures; no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_svg_title_a11y.py"


def load():
    spec = importlib.util.spec_from_file_location("w336", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load()


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *argv],
                          capture_output=True, text=True)


def codes(res) -> list[str]:
    return sorted(f["code"] for f in res["findings"])


def test_runtime_roots_recovered_and_static_untouched():
    html = (
        '<h1>x</h1><svg role="img" aria-label="static named"></svg>'
        '<script>var s = \'<svg viewBox="0 0 9 9" role="img" '
        'aria-label="runtime named"><circle r="1"/></svg>\';</script>'
    )
    res = mod.scan_page(html)
    assert res["static_roots"] == 1
    assert len(res["runtime_roots"]) == 1
    assert res["runtime_roots"][0]["named"] is True
    assert res["findings"] == []
    raw = len(re.findall(r"<svg\b", html, re.I))
    assert res["static_roots"] + len(res["runtime_roots"]) == raw == 2


def test_r1_unnamed_runtime_root_and_suppressions():
    unnamed = mod.scan_page('<script>var s = \'<svg viewBox="0 0 9 9">'
                            '<circle r="1"/></svg>\';</script>')
    assert codes(unnamed) == ["R1"]

    titled = mod.scan_page('<script>var s = \'<svg viewBox="0 0 9 9">'
                           '<title>Chart</title><circle r="1"/></svg>\';'
                           '</script>')
    assert codes(titled) == []

    labelled = mod.scan_page('<script>var s = \'<svg role="img" '
                             'aria-label="Chart"></svg>\';</script>')
    assert codes(labelled) == []

    decorative = mod.scan_page('<script>var s = \'<svg aria-hidden="true">'
                               '<circle r="1"/></svg>\';</script>')
    assert codes(decorative) == []
    assert decorative["runtime_roots"][0]["decorative"] is True


def test_r2_decorative_contradiction():
    both = mod.scan_page('<script>var s = \'<svg aria-hidden="true" '
                         'role="img" aria-label="Chart"></svg>\';</script>')
    assert codes(both) == ["R2"]
    assert both["runtime_roots"][0]["role_img"] is True

    presentational = mod.scan_page('<script>var s = \'<svg '
                                   'role="presentation" '
                                   'aria-label="Chart"></svg>\';</script>')
    assert codes(presentational) == ["R2"]

    # a decorative root with no name and no role=img is census-only
    clean = mod.scan_page('<script>var s = \'<svg role="none"></svg>\';'
                          '</script>')
    assert codes(clean) == []


def test_r3_unparsed_is_coverage_gap():
    # a root whose start tag never closes within the scan window (attrs
    # concatenated at runtime, or markup split across JS string fragments
    # with no '>' for >SCAN_WINDOW chars) cannot be judged at all
    long_attrs = "x" * (mod.SCAN_WINDOW + 100)
    split = mod.scan_page("<script>var s = ['<svg " + long_attrs +
                          "', W];</script>")
    assert codes(split) == ["R3"]
    assert split["runtime_roots"][0]["kind"] == "unparsed"
    # an unparsed root must never also raise R1 (never a pass, never a guess)
    assert "R1" not in codes(split)

    # a tag that DOES close is judged, even when built by concatenation
    closes = mod.scan_page("<script>var s = ['<svg viewBox=\"0 0 \", W, '"
                           "' H, '\" role=\"img\" aria-label=\"Chart\">'];"
                           "</script>")
    assert codes(closes) == []


def test_cli_rc_ladder_examples_and_determinism(tmp_path):
    (tmp_path / "clean.html").write_text(
        '<svg role="img" aria-label="static"></svg>'
        '<script>var s = \'<svg aria-hidden="true"></svg>\';</script>',
        encoding="utf-8")
    (tmp_path / "bad.html").write_text(
        '<script>var s = \'<svg viewBox="0 0 9 9"></svg>\';</script>',
        encoding="utf-8")

    assert run("--root", str(tmp_path)).returncode == 1
    assert run("--files", str(tmp_path / "clean.html")).returncode == 0
    assert run("--root", str(tmp_path / "nodir")).returncode == 2
    assert run("--root", str(tmp_path), "--max-examples", "0").returncode == 2

    def args(stem: str) -> list[str]:
        return ["--root", str(tmp_path), "--out", str(tmp_path / f"{stem}.md"),
                "--json-out", str(tmp_path / f"{stem}.json")]

    assert run(*args("a")).returncode == 1
    assert run(*args("b")).returncode == 1
    assert (tmp_path / "a.md").read_bytes() == (tmp_path / "b.md").read_bytes()
    assert (tmp_path / "a.json").read_bytes() == \
        (tmp_path / "b.json").read_bytes()

    payload = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/svg-title-a11y/v1"
    assert payload["meta"]["by_code"] == {"R1": 1}
    assert payload["meta"]["runtime_roots"] == 2
    assert "R1" in (tmp_path / "a.md").read_text(encoding="utf-8")
