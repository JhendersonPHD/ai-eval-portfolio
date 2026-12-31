"""Targeted unit tests for grounding_balance_card.py (wave 220).

Laws pinned: TOTALS / SHARE / BALANCE (incl. zero-min n/a guard) /
OVERALL-IMBALANCE / COVERAGE / ORDER / ZERO-HTTP / HTML-STRUCTURE /
CSV error codes / DETERMINISM (subprocess byte-compare) / CLI rc.
Determinism is LIVE-proven via two subprocess runs compared byte-for-byte.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import grounding_balance_card as gbc  # noqa: E402

CLI = HERE / "grounding_balance_card.py"
EXAMPLE = HERE / "grounding_balance_example.csv"
HEADER = "app_category,element_type,samples"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    """Run parse and return the gbc: error code (None on success)."""
    import io
    import contextlib

    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            gbc.parse(text)
        return None
    except SystemExit as exc:
        assert exc.code == 3
        return err.getvalue().strip().removeprefix("gbc: ")


# ------------------------------------------------------------ totals laws


def test_example_totals():
    env, _ = gbc.run(load_example())
    assert env["totals"] == {
        "samples": 577,
        "categories": 3,
        "element_types": 4,
        "cells": 10,
        "coverage_pct": 83.3,
    }


def test_coverage_law_matrix():
    env, _ = gbc.run(load_example())
    t = env["totals"]
    assert t["cells"] == 10
    # matrix = 3 categories x 4 element types = 12; 10/12 -> 83.3
    assert t["coverage_pct"] == round(10 / 12 * 100, 1)


# ------------------------------------------------------------ share laws


def test_share_laws():
    env, _ = gbc.run(load_example())
    cat_shares = {c["app_category"]: c["share_pct"] for c in env["per_category"]}
    assert cat_shares == {"shopping": 36.7, "travel": 32.1, "food": 31.2}
    type_shares = {r["element_type"]: r["share_pct"] for r in env["per_type"]}
    assert type_shares == {"button": 49.4, "input": 33.8, "link": 9.5,
                           "checkbox": 7.3}
    # category totals + cell dicts
    shopping = env["per_category"][0]
    assert shopping["total"] == 212
    assert shopping["cells"] == {"button": 120, "input": 80, "link": 0,
                                 "checkbox": 12}


# ------------------------------------------------------------ balance laws


def test_balance_ratio_law():
    env, _ = gbc.run(load_example())
    ratios = {r["element_type"]: r for r in env["per_type"]}
    assert ratios["button"]["balance_ratio"] == round(120 / 70, 2) == 1.71
    assert ratios["button"]["worst_category"] == "food"
    assert ratios["input"]["balance_ratio"] == round(80 / 55, 2) == 1.45
    assert ratios["input"]["worst_category"] == "food"
    assert ratios["checkbox"]["balance_ratio"] == 2.5
    assert ratios["checkbox"]["worst_category"] == "shopping"
    # link has a zero cell (shopping 0) -> ratio null (n/a guard)
    assert ratios["link"]["balance_ratio"] is None
    assert ratios["link"]["worst_category"] == "shopping"


def test_overall_imbalance_law():
    env, _ = gbc.run(load_example())
    assert env["overall_imbalance"] == 2.5
    # no-ratio corpus -> null
    env2, _ = gbc.run(_csv("a,button,5", "b,button,0"))
    assert env2["overall_imbalance"] is None


# ------------------------------------------------------------ order laws


def test_order_law_first_appearance():
    env, _ = gbc.run(load_example())
    assert [c["app_category"] for c in env["per_category"]] == \
        ["shopping", "travel", "food"]
    assert [r["element_type"] for r in env["per_type"]] == \
        ["button", "input", "link", "checkbox"]


# ------------------------------------------------------------ zero-http


def test_zero_http_law():
    _, html = gbc.run(load_example())
    assert "http" not in html
    assert "xmlns" not in html
    assert html.startswith("<!doctype html>")
    assert html.rstrip().endswith("</html>")


# ------------------------------------------------------------ html structure


def test_html_structure_laws():
    _, html = gbc.run(load_example())
    assert html.count('<section class="card"') == 3
    assert html.count('<tr><th scope="row"') == 4
    # chip widths proportional to the card max (shopping card_max = 120)
    assert 'width:66.7%' in html          # shopping input 80/120
    assert 'width:0.0%' in html           # shopping link 0/120
    assert 'width:63.2%' in html          # travel input 60/95
    # aria-label carries count + category + share (color never sole carrier)
    assert ('aria-label="button 120 samples in shopping, '
            '100.0% of the largest cell"') in html
    # scoped headers survive print without CSS
    assert '<th scope="col">balance ratio (max/min)</th>' in html
    assert "<td>n/a</td>" in html         # link row renders n/a


# ------------------------------------------------------------ csv error codes


def test_csv_error_codes():
    assert _code("foo\nshopping,button,5\n") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code("app_category,element_type,samples\nshopping,button\n") == \
        "bad_field_count_line_2"
    assert _code("app_category,element_type,samples\n,button,5\n") == \
        "bad_row_line_2"
    assert _code(_csv("shopping,button,5", "shopping,button,6")) == \
        "dup_row_line_3"
    assert _code("app_category,element_type,samples\nshopping,button,-5\n") == \
        "bad_number_line_2"
    assert _code("app_category,element_type,samples\nshopping,button,5\n\n"
                 "food,link,1\n") == "empty"


# ------------------------------------------------------------ determinism


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for i in (1, 2):
        p = tmp_path / f"balance{i}.html"
        rc = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE), "--out", str(p),
             "--json", "--quiet"],
            capture_output=True, text=True,
        )
        assert rc.returncode == 0, rc.stderr
        outs.append(p.read_bytes())
        env = json.loads(rc.stdout)
        assert env["html_sha256"] == \
            hashlib.sha256(outs[-1]).hexdigest()
    assert outs[0] == outs[1]


def test_envelope_law():
    env, html = gbc.run(load_example())
    assert env["schema"] == "l3-portfolio/grounding-balance-card/v1"
    assert env["html_sha256"] == \
        hashlib.sha256(html.encode("utf-8")).hexdigest()
    # sorted-key JSON round-trip (envelope is stable under --json)
    assert json.loads(json.dumps(env, sort_keys=True)) == env


# ------------------------------------------------------------ CLI rc laws


def test_cli_rc_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("<!doctype html>")
    missing = subprocess.run(
        [sys.executable, str(CLI), str(tmp_path / "no.csv")],
        capture_output=True, text=True)
    assert missing.returncode == 3 and missing.stderr.startswith("gbc: bad_input")
    bad = tmp_path / "bad.csv"
    bad.write_text("app_category,element_type,samples\nx,y,oops\n",
                   encoding="utf-8")
    badrun = subprocess.run([sys.executable, str(CLI), str(bad)],
                            capture_output=True, text=True)
    assert badrun.returncode == 3 and "gbc: bad_number_line_2" in badrun.stderr
    # --title override flows into the envelope + html
    titled = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--title", "X", "--json",
         "--quiet"],
        capture_output=True, text=True)
    env = json.loads(titled.stdout)
    assert env["title"] == "X"
