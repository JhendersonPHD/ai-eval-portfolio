"""Behavioral pins for scripts/mobile_card_clamp_budget_cli.py.

Every fixture is a tiny tmp_path page + stylesheet: no repo asset is touched,
no media is written, no clock or RNG is read. Pins assert observable CLI facts
(rc, law codes, measured lines/capacity) rather than internal state.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "mobile_card_clamp_budget_cli.py"

# 390px - 2*16px page padding - 2*14px card padding - 2*1px border = 328px
PAGE_CSS = """
body{margin:0;padding:0 16px}
.card{border:1px solid #000;padding:14px}
.card h3{font-size:13px;line-height:1.26;display:-webkit-box;
  -webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.card p{font-size:11.5px;display:-webkit-box;-webkit-line-clamp:2;
  -webkit-box-orient:vertical;overflow:hidden}
"""


def _site(tmp: Path, body: str, css: str = PAGE_CSS) -> Path:
    site = tmp / "site"
    site.mkdir(exist_ok=True)
    (site / "page.css").write_text(css, encoding="utf-8")
    (site / "index.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<link rel='stylesheet' href='page.css'></head>"
        f"<body>{body}</body></html>", encoding="utf-8")
    return site


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--site", str(site), "--files",
         "index.html", *extra],
        capture_output=True, text=True, timeout=120)


def _codes(res: subprocess.CompletedProcess) -> set:
    return {f["code"] for f in json.loads(res.stdout)["findings"]}


def test_title_inside_budget_is_clean(tmp_path: Path):
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>")
    res = _run(site, "--json")
    assert res.returncode == 0, res.stdout
    payload = json.loads(res.stdout)
    assert payload["schema"] == "l3-portfolio/mobile-card-clamp-budget/v1"
    assert payload["counts"]["findings_total"] == 0
    row = payload["rows"][0]
    assert row["lines"] == 1 and row["clamp"] == 2 and row["measured"] is True


def test_overlong_title_is_severe_with_measured_overshoot(tmp_path: Path):
    title = ("Building a Negative-Enriched Golden Set and Wiring It Into a "
             "Production Evaluation Gate So Regressions Cannot Ship")
    site = _site(tmp_path, f"<div class='card'><h3>{title}</h3></div>")
    res = _run(site, "--json")
    assert res.returncode == 1
    payload = json.loads(res.stdout)
    assert _codes(res) == {"M1_clamp_overflow"}
    row = payload["rows"][0]
    assert row["lines"] > row["clamp"] == 2
    detail = payload["findings"][0]["detail"]
    assert f"{row['capacity_chars']} chars/line" in detail
    assert f"{len(title) - row['capacity_chars'] * 2} chars past" in detail


def test_truncated_subtitle_is_advisory_and_keeps_rc_zero(tmp_path: Path):
    body = ("A production voice pipeline answered in seconds while a vision "
            "agent quietly ingested poisoned screenshots and neither trace "
            "showed the failure, so both defenses are measured end to end.")
    site = _site(tmp_path, f"<div class='card'><p>{body}</p></div>")
    res = _run(site, "--json")
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert [f["code"] for f in payload["findings"]] == ["A5_subtitle_truncated"]
    assert payload["findings"][0]["detail"].startswith("index.html: subtitle/body")


def test_inert_clamp_without_the_box_triad_is_severe(tmp_path: Path):
    css = PAGE_CSS.replace("display:-webkit-box;\n  -webkit-line-clamp:2;"
                           "-webkit-box-orient:vertical;overflow:hidden",
                           "-webkit-line-clamp:2;overflow:hidden")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 1
    assert _codes(res) == {"M2_clamp_inert"}
    assert "does not activate" in json.loads(res.stdout)["findings"][0]["detail"]


def test_webkit_inline_box_also_activates_the_clamp(tmp_path: Path):
    css = PAGE_CSS.replace("display:-webkit-box", "display:-webkit-inline-box")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    assert _codes(_run(site, "--json")) == set()


def test_standard_line_clamp_needs_no_webkit_triad(tmp_path: Path):
    css = PAGE_CSS.replace(
        "display:-webkit-box;\n  -webkit-line-clamp:2;"
        "-webkit-box-orient:vertical;overflow:hidden",
        "line-clamp:2;overflow:hidden")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == set()
    assert json.loads(res.stdout)["rows"][0]["clamp"] == 2


def test_standard_clamp_over_budget_is_still_measured(tmp_path: Path):
    css = PAGE_CSS.replace(
        "display:-webkit-box;\n  -webkit-line-clamp:2;"
        "-webkit-box-orient:vertical;overflow:hidden",
        "line-clamp:4;overflow:hidden")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A3_heading_clamp_over_budget"}


def test_standard_clamp_on_a_webkit_box_is_advisory(tmp_path: Path):
    css = PAGE_CSS.replace(
        "-webkit-line-clamp:2;-webkit-box-orient:vertical;",
        "line-clamp:2;")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A6_legacy_box_with_standard_clamp"}


def test_unclipped_clamp_is_advisory_not_a_clamp_failure(tmp_path: Path):
    # per MDN the ellipsis still renders without overflow:hidden; only the
    # excess lines stay visible, so this must not be SEVERE.
    css = PAGE_CSS.replace(";overflow:hidden", "")
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A7_clamp_not_clipped"}
    assert "ellipsis still renders" in json.loads(
        res.stdout)["findings"][0]["detail"]


def test_non_integer_clamp_is_severe_and_not_measured(tmp_path: Path):
    css = PAGE_CSS.replace("-webkit-line-clamp:2", "-webkit-line-clamp:2.5", 1)
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 1
    assert _codes(res) == {"M3_clamp_value_invalid"}
    assert json.loads(res.stdout)["counts"]["measured"] == 0


def test_clamp_over_the_heading_budget_is_advisory(tmp_path: Path):
    css = PAGE_CSS.replace("-webkit-line-clamp:2", "-webkit-line-clamp:4", 1)
    site = _site(tmp_path, "<div class='card'><h3>Short card title</h3></div>",
                 css)
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A3_heading_clamp_over_budget"}


def test_unclamped_card_heading_is_advisory(tmp_path: Path):
    site = _site(tmp_path, "<div class='card'><h4>No clamp here</h4></div>")
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A1_unclamped_card_heading"}


def test_multi_track_grid_item_is_unresolved_not_guessed(tmp_path: Path):
    css = PAGE_CSS + ".grid{display:grid;grid-template-columns:repeat(2,1fr)}"
    site = _site(tmp_path,
                 "<div class='grid'><div class='card'><h3>Title</h3></div></div>",
                 css)
    res = _run(site, "--json")
    payload = json.loads(res.stdout)
    assert res.returncode == 0
    assert _codes(res) == {"A2_width_unresolved"}
    assert payload["rows"][0]["measured"] is False
    assert payload["rows"][0]["lines"] is None


def test_grid_item_spanning_every_track_is_measured(tmp_path: Path):
    css = (PAGE_CSS + ".grid{display:grid;grid-template-columns:repeat(2,1fr)}"
           ".grid>.card{grid-column:span 2}")
    site = _site(tmp_path,
                 "<div class='grid'><div class='card'><h3>Title</h3></div></div>",
                 css)
    payload = json.loads(_run(site, "--json").stdout)
    assert payload["counts"]["measured"] == 1
    assert payload["rows"][0]["lines"] == 1


def test_unbreakable_token_clips_the_title_horizontally(tmp_path: Path):
    token = "x" * 120
    site = _site(tmp_path, f"<div class='card'><h3>{token}</h3></div>")
    res = _run(site, "--json")
    assert res.returncode == 1
    payload = json.loads(res.stdout)
    assert _codes(res) == {"A4_unbreakable_token", "M1_clamp_overflow"}
    # the greedy line count stays at one: the cut is horizontal, not vertical
    assert payload["rows"][0]["lines"] == 1


def test_unbreakable_token_in_body_copy_stays_advisory(tmp_path: Path):
    site = _site(tmp_path, f"<div class='card'><p>{'y' * 120}</p></div>")
    res = _run(site, "--json")
    assert res.returncode == 0
    assert _codes(res) == {"A4_unbreakable_token"}


def test_hidden_and_empty_headings_are_not_measured(tmp_path: Path):
    body = ("<div class='card' hidden><h3>Hidden title</h3></div>"
            "<div class='card'><h3>  </h3></div>"
            "<div class='card'><h3>Visible</h3></div>")
    payload = json.loads(_run(_site(tmp_path, body), "--json").stdout)
    assert payload["counts"]["clamped_elements"] == 1
    assert payload["rows"][0]["chars"] == len("Visible")


def test_missing_stylesheet_and_bad_arguments_exit_two(tmp_path: Path):
    site = _site(tmp_path, "<div class='card'><h3>Title</h3></div>")
    (site / "page.css").unlink()
    res = _run(site, "--json")
    assert res.returncode == 0
    assert "A2_width_unresolved" in _codes(res)

    assert _run(site, "--viewport", "0").returncode == 2
    assert _run(site, "--max-lines", "0").returncode == 2
    assert _run(site, "--files", "nope.html").returncode == 2
    bad = tmp_path / "not-a-dir"
    bad.write_text("x", encoding="utf-8")
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--site", str(bad), "--files",
         "index.html"], capture_output=True, text=True, timeout=120)
    assert res.returncode == 2
    assert "l3-portfolio/mobile-card-clamp-budget/v1" in res.stderr


def test_output_is_deterministic_across_runs(tmp_path: Path):
    title = ("Building a Negative-Enriched Golden Set and Wiring It Into a "
             "Production Evaluation Gate So Regressions Cannot Ship")
    site = _site(tmp_path, f"<div class='card'><h3>{title}</h3></div>")
    first, second = _run(site, "--json"), _run(site, "--json")
    assert first.stdout == second.stdout
    assert first.returncode == second.returncode == 1
