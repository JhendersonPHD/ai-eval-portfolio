"""MM2 W100 — pins for scripts/check_img_lazy_loading.py.

Strict SFW below-fold lazy-load + async-decode gate. Synthetic tmp_path
fixtures only (NO dogfood paths), stdlib + pytest, no network.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_img_lazy_loading_w100",
        REPO / "scripts" / "check_img_lazy_loading.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LZ = _load()

# compliant above-the-fold hero: explicit priority, async decode, box dims
HERO = ('<img src="hero{i}.png" alt="Hero benchmark dashboard shot {i}" '
        'fetchpriority="high" decoding="async" width="640" height="360">')
# compliant below-the-fold image: lazy + async + reserved box
GOOD = ('<img src="x{i}.png" alt="Throughput curve number {i}" '
        'loading="lazy" decoding="async" width="640" height="360">')
BARE = '<img src="b{i}.png" alt="Plain untagged chart image {i}">'


def _site(tmp_path: Path, name: str, imgs) -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    (site / name).write_text(
        "<!doctype html><html><body>\n"
        + "\n".join(imgs) + "\n</body></html>", encoding="utf-8")
    return site


def _laws(site: Path, **kw):
    return [f["law"] for f in LZ.audit_site(site, **kw)["findings"]]


def _folded(tmp_path: Path, name: str, *below) -> Path:
    """A page with a clean 3-image fold followed by `below` images."""
    return _site(tmp_path, name,
                 [HERO.format(i=n) for n in range(1, 4)] + list(below))


# ---------------------------------------------------------------- fold model

def test_above_fold_never_gets_lazy_laws(tmp_path):
    site = _site(tmp_path, "p.html", [BARE.format(i=n) for n in range(1, 4)])
    assert _laws(site) == ["L4 hero_missing_fetchpriority"] * 3


def test_below_fold_missing_lazy_and_decode(tmp_path):
    site = _folded(tmp_path, "p.html", BARE.format(i=9))
    assert _laws(site) == ["L1 below_fold_missing_lazy",
                           "L2 below_fold_missing_async_decode"]


def test_below_fold_fully_compliant_is_clean(tmp_path):
    site = _folded(tmp_path, "p.html", *[GOOD.format(i=n) for n in range(1, 3)])
    payload = LZ.audit_site(site)
    assert payload["clean"] and payload["clean_strict"]
    assert payload["imgs"] == 5


def test_bare_eager_below_fold_is_flagged(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="z.png" alt="Scatter of scores below fold" '
                   'loading="eager" decoding="async" width="4" height="4">')
    assert "L1 below_fold_missing_lazy" in _laws(site)


def test_eager_plus_fetchpriority_high_exempt(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="z.png" alt="Scatter of scores below fold" '
                   'loading="eager" fetchpriority="high" decoding="async" '
                   'width="4" height="4">')
    assert "L1 below_fold_missing_lazy" not in _laws(site)


def test_fold_imgs_zero_puts_everything_below(tmp_path):
    site = _site(tmp_path, "p.html", [GOOD.format(i=1)])
    assert _laws(site, fold_imgs=0) == []
    site2 = _site(tmp_path, "q.html", [BARE.format(i=1)])
    assert _laws(site2, fold_imgs=0) == ["L1 below_fold_missing_lazy",
                                         "L2 below_fold_missing_async_decode"]


# ---------------------------------------------------------------- L3/L4/L5

def test_l3_lazy_hero_without_priority(tmp_path):
    site = _site(tmp_path, "p.html",
                 ['<img src="hero.png" alt="Hero dashboard screenshot" '
                  'loading="lazy" decoding="async" width="8" height="8">'])
    assert _laws(site) == ["L3 lcp_lazy_risk"]


def test_lazy_hero_with_high_priority_clean(tmp_path):
    site = _site(tmp_path, "p.html",
                 ['<img src="hero.png" alt="Hero dashboard screenshot" '
                  'loading="lazy" fetchpriority="high" decoding="async" '
                  'width="8" height="8">'])
    assert _laws(site) == []


def test_l5_lazy_without_dimensions(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="c.png" alt="Bar chart of token counts" '
                   'loading="lazy" decoding="async">')
    assert _laws(site) == ["L5 lazy_without_dimensions"]


def test_decoding_sync_flagged(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="c.png" alt="Bar chart of token counts" '
                   'loading="lazy" decoding="sync" width="8" height="8">')
    assert _laws(site) == ["L2 below_fold_missing_async_decode"]


# ---------------------------------------------------------------- exemptions

def test_data_uri_below_fold_exempt_lazy(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="data:image/svg+xml,%3Csvg/%3E" alt="Spacer rule '
                   'divider graphic" width="8" height="8">')
    assert _laws(site) == []


def test_dialog_subtree_exempts_images(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<dialog><img src="m.png" alt="Modal confirmation marker">'
                   '</dialog>')
    assert _laws(site) == []
    assert LZ.audit_site(site)["imgs"] == 3


def test_template_and_noscript_subtrees_exempt(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<template><img src="t.png" alt="Cloned row template image">'
                   '</template>',
                   '<noscript><img src="n.png" alt="No script fallback chart">'
                   '</noscript>')
    assert _laws(site) == []
    assert LZ.audit_site(site)["imgs"] == 3


def test_hidden_self_on_image_exempts(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="h.png" alt="Hidden debug marker asset" hidden>')
    assert _laws(site) == []


def test_display_none_parent_exempts(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<div style="display:none"><img src="d.png" alt="Retired '
                   'legacy diagram"></div>')
    assert _laws(site) == []


def test_remote_src_flagged_below_fold(tmp_path):
    site = _folded(tmp_path, "p.html",
                   '<img src="https://cdn.example.com/r.png" alt="External '
                   'sponsor badge" width="8" height="8">')
    assert _laws(site) == ["L1 below_fold_missing_lazy",
                           "L2 below_fold_missing_async_decode"]


# ---------------------------------------------------------------- sfw gate

def test_sfw_scan_hits_alt_and_path():
    assert LZ.sfw_scan("an erotic render of a chart", "a.png") == "erotic"
    assert LZ.sfw_scan("clean alt here", "media/porn/x.png") == "porn"
    assert LZ.sfw_scan("pipeline throughput chart", "a.png") is None


def test_audit_sfw_raises_before_payload(tmp_path):
    site = _site(tmp_path, "p.html",
                 ['<img src="x.png" alt="a nude tone analysis chart" '
                  'loading="lazy" decoding="async" width="4" height="4">'])
    with pytest.raises(LZ.SfwViolation):
        LZ.audit_site(site)


# ---------------------------------------------------------------- determinism

def test_payload_byte_identical(tmp_path):
    site = _folded(tmp_path, "p.html", BARE.format(i=4))
    a = json.dumps(LZ.audit_site(site), indent=1)
    b = json.dumps(LZ.audit_site(site), indent=1)
    assert a == b
    assert str(tmp_path) not in a


# ---------------------------------------------------------------- main / rc

def test_main_rc0_clean(tmp_path):
    site = _folded(tmp_path, "p.html", GOOD.format(i=4), GOOD.format(i=5))
    assert LZ.main(["--site", str(site)]) == 0


def test_main_rc1_on_errors(tmp_path):
    site = _folded(tmp_path, "err.html", BARE.format(i=9))
    assert LZ.main(["--site", str(site)]) == 1


def test_main_advisory_only_zero_but_strict_one(tmp_path):
    site = _site(tmp_path, "adv.html", [BARE.format(i=1)])
    assert LZ.main(["--site", str(site)]) == 0
    assert LZ.main(["--site", str(site), "--strict-advisories"]) == 1


def test_main_rc2_bad_site_and_negative_fold(tmp_path):
    assert LZ.main(["--site", str(tmp_path / "nope")]) == 2
    site = _site(tmp_path, "p.html", [GOOD.format(i=1)])
    assert LZ.main(["--site", str(site), "--fold-imgs", "-2"]) == 2


def test_main_rc3_sfw_writes_nothing(tmp_path):
    site = _site(tmp_path, "p.html",
                 ['<img src="x.png" alt="graphic of an orgasm chart" '
                  'width="4" height="4">'])
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = LZ.main(["--site", str(site), "--md-out", str(md),
                  "--json-out", str(js)])
    assert rc == 3
    assert not md.exists() and not js.exists()


def test_main_single_page_and_json_out(tmp_path):
    site = _folded(tmp_path, "p.html", BARE.format(i=4))
    (site / "q.html").write_text("<p>no images here</p>", encoding="utf-8")
    js = tmp_path / "r.json"
    assert LZ.main(["--site", str(site), "--page", "q.html",
                    "--json-out", str(js)]) == 0
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == LZ.SCHEMA and payload["pages"] == 1
