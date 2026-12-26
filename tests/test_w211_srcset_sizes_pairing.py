"""W211 (mm2, 2026-12-26) — srcset x sizes PAIRING contract.

Each test writes a tiny tmp_path tree (no repo copies) and asserts the exact
code set plus the census row the law depends on. The pairing axis is what no
sibling owns: W104 checks srcset/sizes GRAMMAR and presence; these tests pin
first-match-wins reachability, the missing-default fallback, and the width
band implied by a PARSED sizes list.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from check_img_srcset_descriptor_cli import main  # noqa: E402


def run(tmp_path, html, *extra):
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    (site / "p.html").write_text(html, encoding="utf-8")
    out = tmp_path / "out.json"
    rc = main(["--root", str(site), "--json-out", str(out), "--quiet", *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def test_shadowed_and_conditional_last_fire_f1_f2(tmp_path):
    # (max-width:600px) is never first-match behind (max-width:1024px); the
    # last item carries a condition, so wide viewports fall back to 100vw.
    rc, d = run(tmp_path, '<img srcset="a.jpg 400w, b.jpg 800w" '
                 'sizes="(max-width:1024px) 100vw, (max-width:600px) 50vw, '
                 '(min-width:2000px) 40vw">')
    assert rc == 1 and d["exit_code"] == 1
    assert (d["totals"]["F1"], d["totals"]["F2"]) == (1, 1)
    assert "first-match-wins" in d["findings"][0]["detail"]
    assert "100vw" in d["findings"][1]["detail"]


def test_width_below_sizes_demand_fires_f3(tmp_path):
    # 90vw at the 1920 sweep ceiling with dpr-cap 2 needs 3840w; 2400 upscales.
    rc, d = run(tmp_path, '<img srcset="c.jpg 300w, d.jpg 2400w" '
                 'sizes="(max-width:600px) 90vw, 50vw">')
    assert rc == 1
    assert d["totals"]["F3"] == 1 and d["totals"]["findings"] == 1
    assert "largest w is 2400" in d["findings"][0]["detail"]


def test_dpr_cap_raises_the_band(tmp_path):
    html = ('<img srcset="c.jpg 300w, d.jpg 2400w" '
            'sizes="(max-width:600px) 90vw, 50vw">')
    _, d1 = run(tmp_path / "a", html, "--dpr-cap", "1.0")
    assert d1["totals"]["findings"] == 0  # 1920 demand <= 2400w at 1x
    rc, d2 = run(tmp_path / "b", html, "--dpr-cap", "1.7")
    assert rc == 1 and d2["totals"]["F3"] == 1


def test_oversized_candidate_is_advisory_only(tmp_path):
    # Peak demand 400px x default dpr-cap 2.0 = 800; 900w already covers it,
    # so 2000w can never be the smallest sufficient candidate — dead weight,
    # rc-neutral A1, never a finding.
    rc, d = run(tmp_path, '<img srcset="e.jpg 900w, f.jpg 2000w" '
                 'sizes="400px">')
    assert rc == 0 and d["exit_code"] == 0
    assert (d["totals"]["findings"], d["totals"]["A1"]) == (0, 1)
    assert "never be selected" in d["advisories"][0]["detail"]


def test_link_sizes_and_density_only_never_pair(tmp_path):
    # rel=icon sizes="any" is legal and must not be parsed as a source-size
    # list; a density-only srcset makes sizes inert (A2), not a finding; an
    # unsupported condition is counted opaque and skipped, never guessed.
    rc, d = run(tmp_path, '<link rel="icon" sizes="any" href="f.ico">\n'
                 '<img srcset="g.jpg 1x, h.jpg 2x" sizes="100vw">\n'
                 '<img srcset="i.jpg 100w" sizes="(hover) 50vw, 20vw">')
    assert rc == 0
    c = d["census"]
    assert (c["elements"], c["link_sizes"], c["srcset_pairs"]) == (3, 1, 2)
    assert (c["density_only"], c["opaque_conditions"]) == (1, 1)
    assert d["totals"]["findings"] == 0 and d["totals"]["A2"] == 1
