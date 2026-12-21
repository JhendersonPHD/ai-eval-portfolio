#!/usr/bin/env python3
"""judge_agreement_matrix_html.py — pin suite (wave 281, ft5_l3_jobhunt_outreach_packs).

18 pin functions + 20 parametrized items (5 verdict bands, 15 fail-closed kinds)
= 38 checks total.
Every pin is a law from the tool's docstring (schema
``l3-portfolio/judge-agreement-matrix/v1``). RED-first: the tool did not exist
when this file was written.

Base payload law values (hand-computed, never re-derived here):
  matrix [[9,1],[2,7]] -> total 19, trace 16, po 84.2105% -> "84.2"
  rm [10,9] cm [11,8]  -> pe (110+72)/361 = 0.5041551
  k = (0.8421053-0.5041551)/0.4958449 = 0.681564 -> "0.682" -> SUBSTANTIAL
  heat mix(t) = round(22+41t), round(27+158t), round(34+46t) as #rrggbb
    t=1     -> #3fb950 (max cell), t=1/9 -> #1b2d27, t=2/9 -> #1f3e2c,
    t=7/9   -> #369646
  text contrast: t >= 0.5 -> #0d1117 else #e6edf3 (boundary INCLUSIVE)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "judge_agreement_matrix_html.py"
EXAMPLE = ROOT / "tools" / "judge_agreement_matrix_example.json"
DOGFOOD = ROOT / "runs" / "judge-agreement-matrix" / "snippet.html"

SCHEMA = "l3-portfolio/judge-agreement-matrix/v1"

BASE = {
    "title": "Judge agreement — synthetic",
    "labels": ["pass", "fail"],
    "matrix": [[9, 1], [2, 7]],
}

# band word -> (matrix, kappa string, agreement string)
BANDS = {
    "ALMOST PERFECT": ([[9, 0], [0, 9]], "1.000", "100.0"),
    "SUBSTANTIAL": ([[8, 2], [2, 8]], "0.600", "80.0"),
    # k = 0.4286 (strictly inside MODERATE); [[7,3],[3,7]] floats to 0.39999... -> FAIR
    "MODERATE": ([[5, 6], [0, 9]], "0.429", "70.0"),
    # k = (0.6-0.485)/0.515 = 0.2233 (strictly inside 0 < k < 0.40)
    "FAIR": ([[5, 6], [2, 7]], "0.223", "60.0"),
    "POOR": ([[0, 10], [10, 0]], "-1.000", "0.0"),
}


def _mut(**over):
    p = dict(BASE)
    p.update(over)
    return p


KINDS = {
    "missing-title": {"labels": ["a", "b"], "matrix": [[1, 0], [0, 1]]},
    "empty-title": _mut(title="   "),
    "missing-labels": {"title": "t", "matrix": [[1, 0], [0, 1]]},
    "labels-not-list": _mut(labels="pass"),
    "empty-labels": _mut(labels=[], matrix=[]),
    "dup-label": _mut(labels=["a", "a"], matrix=[[1, 0], [0, 1]]),
    "labels-not-str": _mut(labels=["a", 3]),
    "missing-matrix": {"title": "t", "labels": ["a", "b"]},
    "matrix-not-list": _mut(matrix={"r0": [9, 1]}),
    "row-not-list": _mut(matrix=[9, 1, 2, 7]),
    "row-len-mismatch": _mut(matrix=[[9, 1], [2]]),
    "bool-count": _mut(matrix=[[True, 1], [2, 7]]),
    "count-not-int": _mut(matrix=[[9.5, 1], [2, 7]]),
    "negative-count": _mut(matrix=[[9, -1], [2, 7]]),
    "empty-matrix": _mut(matrix=[[0, 0], [0, 0]]),
}


@pytest.fixture(scope="module")
def workdir(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("jam")


def run(payload, workdir: Path, *extra: str) -> subprocess.CompletedProcess:
    """Run the CLI on `payload` (dict -> JSON file, str -> verbatim file)."""
    f = workdir / "payload.json"
    text = payload if isinstance(payload, str) else json.dumps(payload)
    f.write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(TOOL), str(f), *extra],
        capture_output=True,
        text=True,
    )


def out(payload, workdir: Path, *extra: str) -> str:
    r = run(payload, workdir, *extra)
    assert r.returncode == 0, r.stderr
    return r.stdout


# ---------------------------------------------------------------- laws


def test_schema_and_snippet_law(workdir):
    """Snippet law: output is an embeddable <div class="jam"> fragment —
    no DOCTYPE, no <html>, no <body>; zero external CDN (no <script>, <link>,
    src=, href=http, @import); one scoped <style> block; deterministic."""
    o = out(BASE, workdir)
    assert o.startswith('<div class="jam">')
    assert o.rstrip().endswith("</div>")
    for banned in ("<!DOCTYPE", "<html", "<body", "<script", "<link", 'src="http', 'href="http', "@import"):
        assert banned not in o, banned
    assert "<style>" in o and ".jam{" in o


def test_geometry_law(workdir):
    """Geometry law: LABEL_W=150, HEAD_H=44, CELL=64, TOTAL_W=90, TOTAL_H=50;
    n=2 -> viewBox '0 0 368 222' (150+128+90 x 44+128+50)."""
    o = out(BASE, workdir)
    assert 'viewBox="0 0 368 222"' in o


def test_label_order_law(workdir):
    """Order law: labels render in INPUT order — never re-sorted."""
    o = out(_mut(labels=["z", "a"], matrix=[[1, 2], [3, 4]]), workdir)
    assert o.index(">z<") < o.index(">a<")


def test_agreement_math_law(workdir):
    """Agreement law: observed agreement = 100*trace/total, '%.1f'."""
    o = out(BASE, workdir)
    assert "84.2%" in o  # 16/19 = 84.2105%
    assert "rows=human, cols=judge" in o
    assert "n=19" in o


def test_kappa_math_and_pe_one_law(workdir):
    """Kappa law: k=(po-pe)/(1-pe), pe=Sum(rm_i*cm_i)/total^2, '%.3f';
    pe==1 (all mass one cell) -> 0.000, never div-by-zero."""
    o = out(BASE, workdir)
    assert "0.682" in o  # (0.8421053-0.5041551)/0.4958449
    r = run(_mut(matrix=[[5, 0], [0, 0]]), workdir)
    assert r.returncode == 0, r.stderr
    assert "0.000" in r.stdout and "100.0%" in r.stdout


def test_escapes_and_determinism(workdir):
    """Escape + determinism laws: html.escape every node/attr; no clock ->
    two runs byte-identical."""
    o = out(_mut(title='R&D <lab> "q"'), workdir)
    assert "R&amp;D &lt;lab&gt; &quot;q&quot;" in o
    assert "<lab>" not in o
    assert out(BASE, workdir) == out(BASE, workdir)


def test_accessibility_law(workdir):
    """Accessibility law: svg role=img + aria-label (numeric only) + <title> +
    <desc>; visually-hidden mirror table with <caption>, scope='col' x(n+1),
    scope='row' x(n+1)."""
    o = out(BASE, workdir)
    assert 'role="img"' in o
    assert "aria-label=" in o and "84.2%" in o.split("aria-label")[1].split(">")[0]
    assert "<title>" in o and "<desc>" in o
    assert "<caption>" in o and "jam-sr" in o
    assert o.count('scope="col"') == 3  # corner + 2 labels
    assert o.count('scope="row"') == 3  # 2 row headers + tfoot corner


def test_diagonal_law(workdir):
    """Diagonal law: the n judge==human cells carry class jam-diag
    (CSS .jam-diag{stroke:#e3b341;stroke-width:2}); exactly n+1 occurrences
    (1 CSS rule + n rects)."""
    o = out(BASE, workdir)
    assert o.count("jam-diag") == 3  # n=2
    assert ".jam-diag{stroke:#e3b341;stroke-width:2}" in o


def test_marginals_law(workdir):
    """Marginals law: row totals + column totals + grand total rendered;
    Sigma markers x3 (svg total-col header, svg total-row header, tfoot
    corner th — the thead corner th reads 'human / judge')."""
    o = out(BASE, workdir)
    assert ">10<" in o and ">11<" in o and ">8<" in o and ">19<" in o
    assert o.count("Σ") == 3
    assert "<tfoot>" in o


def test_heatmap_color_law(workdir):
    """Heatmap law: cell fill = mix(#161b22, #3fb950, count/max), exact
    round-per-channel hex; zero cells -> #161b22; max cell -> #3fb950."""
    o = out(BASE, workdir)
    assert o.count("#3fb950") == 1  # the (0,0) max cell (badge is SUBSTANTIAL)
    assert "#1b2d27" in o  # t=1/9
    assert "#1f3e2c" in o  # t=2/9
    assert "#369646" in o  # t=7/9


def test_text_contrast_law(workdir):
    """Contrast law (per confusion_matrix_svg.py precedent): the count text
    fill is measured against the CELL fill — t >= 0.5 (boundary INCLUSIVE)
    -> dark #0d1117, else light #e6edf3."""
    o = out(BASE, workdir)
    assert o.count('fill="#0d1117"') == 2  # (0,0) t=1, (1,1) t=7/9
    assert o.count('fill="#e6edf3"') == 2  # (0,1) t=1/9, (1,0) t=2/9


def test_heatmap_example_law(workdir):
    """Example-payload colors incl. the t=0.5 boundary and a zero cell:
    [[12,1,0],[2,8,1],[0,2,6]] max=12 -> t=0.5 cell '#2a6a39' with DARK text
    (inclusive), t=1/6 '#1d352a' light text, t=1/12 '#192826', zero '#161b22'."""
    ex = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    o = out(ex, workdir)
    assert "#2a6a39" in o and "#1d352a" in o and "#192826" in o and "#161b22" in o
    assert "81.2%" in o and "0.711" in o  # 26/32=81.25 -> '%.1f' half-even "81.2"; k=0.4619140625/0.6494140625
    assert o.count('fill="#0d1117"') == 3  # 12 (t=1), 8 (t=2/3), 6 (t=0.5 incl.)


@pytest.mark.parametrize("word", list(BANDS))
def test_verdict_bands_law(word, workdir):
    """Band law (Landis-Koch style, boundary INCLUSIVE): >=0.80 ALMOST PERFECT,
    >=0.60 SUBSTANTIAL, >=0.40 MODERATE, >0.00 FAIR, else POOR; the band word
    appears EXACTLY ONCE (badge only — never in meta/aria/labels); badge
    colors #3fb950/#4ade80/#d29922/#f0883e/#f85149."""
    matrix, kstr, astr = BANDS[word]
    o = out(_mut(matrix=matrix), workdir)
    assert f">{word}<" in o  # badge
    assert o.count(word) == 1  # badge-only
    for other in BANDS:
        if other != word:
            assert other not in o, other
    assert kstr in o and f"{astr}%" in o


@pytest.mark.parametrize("kind,payload", list(KINDS.items()))
def test_fail_closed_kinds_law(kind, payload, workdir):
    """Fail-closed law: every malformed shape -> rc 2 + 'jam: <kind>:' on
    stderr, empty stdout (never a half-render)."""
    r = run(payload, workdir)
    assert r.returncode == 2, (kind, r.stdout[:200])
    assert f"jam: {kind}:" in r.stderr
    assert r.stdout == ""


def test_bad_json_kind(workdir):
    r = run("not json at all{", workdir)
    assert r.returncode == 2 and "jam: bad-json:" in r.stderr and r.stdout == ""


def test_rc_law(workdir):
    """rc law: 0 success; 2 validation, missing input file, unwritable --out."""
    assert run(BASE, workdir).returncode == 0
    assert run(_mut(matrix=[[0, 0], [0, 0]]), workdir).returncode == 2
    missing = workdir / "nope.json"
    r = subprocess.run([sys.executable, str(TOOL), str(missing)], capture_output=True, text=True)
    assert r.returncode == 2 and r.stdout == ""
    f = workdir / "payload.json"
    f.write_text(json.dumps(BASE), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(TOOL), str(f), "--out", str(workdir / "ghost" / "x.html")],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 2


def test_out_receipt_law(workdir):
    """--out law: atomic write; stdout becomes the receipt 'wrote PATH (N
    bytes)' and the FILE bytes == no-`--out` stdout bytes."""
    html = out(BASE, workdir)
    dest = workdir / "out.html"
    r = run(BASE, workdir, "--out", str(dest))
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == f"wrote {dest} ({len(html)} bytes)"
    assert "<div" not in r.stdout
    assert dest.read_text(encoding="utf-8") == html


def test_json_payload_law(workdir):
    """--json law: payload-only (no HTML), keys exactly
    {schema,title,labels,agreement_pct,kappa,verdict,cells,total,bytes};
    bytes == rendered snippet length."""
    html = out(BASE, workdir)
    r = run(BASE, workdir, "--json")
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("{") and r.stdout.rstrip().endswith("}")
    assert "<div" not in r.stdout
    p = json.loads(r.stdout)
    assert set(p) == {"schema", "title", "labels", "agreement_pct", "kappa", "verdict", "cells", "total", "bytes"}
    assert p["schema"] == SCHEMA
    assert p["labels"] == ["pass", "fail"]
    assert p["agreement_pct"] == 84.2
    assert p["kappa"] == 0.682
    assert p["verdict"] == "SUBSTANTIAL"
    assert p["total"] == 19 and p["cells"] == 19
    assert p["bytes"] == len(html)


def test_title_override_law(workdir):
    """--title law: overrides the payload title in figcaption, svg <title>,
    aria-label and the --json payload."""
    r = run(BASE, workdir, "--title", "Override Title")
    assert r.returncode == 0, r.stderr
    assert "Override Title" in r.stdout and "synthetic" not in r.stdout
    p = json.loads(run(BASE, workdir, "--title", "Override Title", "--json").stdout)
    assert p["title"] == "Override Title"


def test_example_matches_dogfood(workdir):
    """Drift pin: the committed dogfood snippet is byte-identical to a fresh
    render of tools/judge_agreement_matrix_example.json."""
    ex = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    fresh = out(ex, workdir)
    assert DOGFOOD.exists(), DOGFOOD
    assert DOGFOOD.read_text(encoding="utf-8") == fresh
