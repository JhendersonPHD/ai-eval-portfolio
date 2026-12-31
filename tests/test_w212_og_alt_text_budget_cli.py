"""W212 (mm2, 2026-12-26) — og image alt-text budget contract.

Tiny tmp_path trees only (no repo copies). Pins the meta-tag alt axis nobody
else owns: card-type-agnostic presence (check_og_card_parity A1 only fires
under summary_large_image), the 420 hard cap vs 125 soft budget split,
cross-page duplicate detection that must NOT misread same-page og×twitter
parity, and the rc-2 input-law ladder.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from check_og_alt_text_budget_cli import main  # noqa: E402


def run(tmp_path, files, *extra, sub="site"):
    """Scan tmp_path/sub (creating it, writing files), read tmp_path JSON.

    out lives OUTSIDE the scanned root — an output-inside-root path is itself
    an rc-2 law, so the helper must not trip it on normal runs.
    """
    site = tmp_path / sub
    site.mkdir(parents=True, exist_ok=True)
    for name, html in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    out = tmp_path / (sub + "-out.json")
    rc = main(["--root", str(site), "--json-out", str(out), "--quiet", *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def test_b1_fires_without_large_card_and_blank_counts_missing(tmp_path):
    # check_og_card_parity A1 would stay silent (no summary_large_image);
    # B1 is card-type agnostic. A whitespace-only alt is MISSING, not short.
    rc, d = run(tmp_path, {
        "a.html": '<meta property="og:image" content="a.png">'
                  '<meta property="og:image:alt" content="   ">'})
    assert rc == 1 and d["totals"]["B1"] == 1
    assert "no non-blank" in d["findings"][0]["detail"]
    assert d["census"]["blank_alts"] == 1
    assert d["census"]["pages_with_alt"] == 0


def test_hard_and_soft_budgets_split_at_flags(tmp_path):
    mid = "x" * 130      # >125 soft, <420 hard  -> B3 advisory only
    over = "y" * 210     # >200 when --alt-max 200 -> B2 finding
    rc, d = run(tmp_path, {
        "b.html": '<meta property="og:image" content="i.png">'
                  '<meta property="twitter:image:alt" content="%s">' % mid},
        "--alt-max", "420", sub="b")
    assert rc == 0 and (d["totals"]["B3"], d["totals"]["B2"]) == (1, 0)
    rc2, d2 = run(tmp_path, {
        "c.html": '<meta property="og:image" content="i.png">'
                  '<meta property="og:image:alt" content="%s">' % over},
        "--alt-max", "200", "--alt-soft", "150", sub="c")
    assert rc2 == 1 and (d2["totals"]["B2"], d2["totals"]["B3"]) == (1, 0)


def test_b4_cross_page_dupes_not_same_page_parity(tmp_path):
    same = "A banner over the eval lab."
    # one page carrying the identical text on og AND twitter is PARITY
    # (no A1); the SAME text on two different pages is B4.
    rc, d = run(tmp_path, {
        "p1.html": '<meta property="og:image" content="x.png">'
                   '<meta property="og:image:alt" content="%s">'
                   '<meta name="twitter:image:alt" content="%s">' % (same, same),
        "p2.html": '<meta property="og:image" content="y.png">'
                   '<meta property="og:image:alt" content="%s">' % same})
    assert rc == 0 and (d["totals"]["B4"], d["totals"]["A1"]) == (1, 0)
    b4 = [a for a in d["advisories"] if a["code"] == "B4"]
    assert "2 distinct pages" in b4[0]["detail"]
    # --dup-min 3 retires the 2-page group on the identical tree
    _, d3 = run(tmp_path, {}, "--dup-min", "3")
    assert d3["totals"]["B4"] == 0 and d3["totals"]["findings"] == 0


def test_a1_og_twitter_mismatch_is_advisory(tmp_path):
    rc, d = run(tmp_path, {
        "m.html": '<meta property="og:image" content="i.png">'
                  '<meta property="og:image:alt" content="One reading">'
                  '<meta name="twitter:image:alt" content="Another reading">'})
    assert rc == 0 and d["totals"]["A1"] == 1
    assert d["census"]["pages_alt_mismatch"] == 1
    assert "two different narrations" in d["advisories"][0]["detail"]
    assert d["totals"]["findings"] == 0  # deliberate per-network copy is legal


def test_rc2_input_laws_and_legacy_link(tmp_path):
    html = ('<link rel="image_src" href="t.png">'
            '<meta property="og:image:alt" content="orphan alt, no image">')
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "p.html").write_text('<meta property="og:image" content="a.png">'
                                '<meta property="og:image:alt" content="ok">'
                                '<meta name="twitter:card" content="summary">',
                                encoding="utf-8")
    assert main(["--root", str(bad), "--alt-soft", "0", "--quiet"]) == 2
    assert main(["--root", str(bad), "--alt-soft", "500", "--alt-max", "420",
                 "--quiet"]) == 2
    assert main(["--root", str(bad), "--dup-min", "1", "--quiet"]) == 2
    assert main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    # writing the report INTO a scanned root is itself an rc-2 law
    assert main(["--root", str(bad), "--json-out", str(bad / "o.json"),
                 "--quiet"]) == 2
    # legacy link rel=image_src counts in census; with no og/twitter image
    # decl the orphan-alt page must NOT trigger B1 (rc 0, pages_with_alt 1)
    rc3, d3 = run(tmp_path, {"z.html": html}, sub="x")
    assert rc3 == 0 and d3["census"]["legacy_link_image_src"] == 1
    assert d3["totals"]["B1"] == 0
