#!/usr/bin/env python3
"""test_build_image_srcset_html.py — targeted unit tests for wave 322.

Covers all 21 laws of ``build_image_srcset_html.py``, plus the CROSS-TOOL
contract that pins the duplicated aspect-ratio helpers against their w320
sibling ``og_preview_card_html.py`` (verified duplication, not drift).

Stdlib + pytest only.  No network, no bytes, no fixtures beyond the committed
synthetic manifest.  Run:  ``python3 -m pytest tools/test_build_image_srcset_html.py``
"""

from __future__ import annotations

import fractions
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
EXAMPLE = TOOLS / "image_srcset_example.json"
CLI = TOOLS / "build_image_srcset_html.py"
SIBLING = TOOLS / "og_preview_card_html.py"


#: law 16 — the reproducible-builds stamp.  Every byte-comparing test pins it
#: so the wall clock can never make the suite flaky.
STAMP = "2026-12-21T12:00:00Z"


def _load(name: str, path: Path):
    """Load a tool module by unique spec — the repo never binds ``sys.path``."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


b = _load("build_image_srcset_html", CLI)
og = _load("og_preview_card_html", SIBLING)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def run_cli(*args: str, manifest: Path | None = EXAMPLE) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(CLI)]
    if manifest is not None:
        cmd.append(str(manifest))
    cmd.extend(args)
    return subprocess.run(cmd, capture_output=True, text=True)


def state_for(manifest: dict) -> dict:
    return b.compute(manifest, "test")


def one_asset(**overrides) -> dict:
    base = {
        "id": "a",
        "alt": "An alt text",
        "src": "/assets/a.png",
        "width": 800,
        "height": 600,
    }
    base.update(overrides)
    return {"assets": [base]}


def kinds_of(state: dict, asset_id: str | None = None) -> set[str]:
    pool = state["findings"] + state["audit"]
    if asset_id is not None:
        pool = [x for x in pool if x["asset"] == asset_id]
    return {x["kind"] for x in pool}


def has(state: dict, kind: str, asset_id: str | None = None) -> bool:
    return kind in kinds_of(state, asset_id)


def severities(state: dict, kind: str) -> set[str]:
    return {
        x["severity"]
        for x in state["findings"] + state["audit"]
        if x["kind"] == kind
    }


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def collect(markup: str) -> _Collector:
    p = _Collector()
    p.feed(markup)
    p.close()
    return p


def example_state(generated: str | None = None) -> dict:
    """The committed fixture, computed with the SAME title the CLI derives."""
    raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    title = b._clean(raw.get("title")) or "Portfolio image srcset & aspect-ratio audit"
    return b.compute(raw, title, generated=generated)


# --------------------------------------------------------------------------
# laws 1-2: manifest + required fields
# --------------------------------------------------------------------------
def test_schema_constants():
    assert b.SCHEMA == "l3-portfolio/image-srcset-aspect/v1"
    assert b.MANIFEST_SCHEMA == "l3-portfolio/image-asset-manifest/v1"


def test_law1_bare_list_manifest_is_accepted():
    state = b.compute([{"id": "x", "alt": "X", "src": "/x.png",
                        "width": 10, "height": 10}], "t")
    assert state["n_assets"] == 1
    assert not has(state, "assets_missing")


@pytest.mark.parametrize("key", ["image_assets", "images", "items", "records"])
def test_law1_alternate_manifest_keys(key):
    state = b.compute({key: [{"id": "x", "alt": "X", "src": "/x.png",
                              "width": 10, "height": 10}]}, "t")
    assert state["n_assets"] == 1
    assert has(state, f"manifest_key_{key}")


def test_law1_missing_and_non_list_assets():
    assert has(state_for({}), "assets_missing")
    assert has(state_for({"assets": "nope"}), "assets_not_list")
    assert has(state_for("a string"), "manifest_not_object")


def test_law1_rc2_on_empty_unreadable_and_bad_json(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("   \n", encoding="utf-8")
    assert run_cli(manifest=empty).returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert run_cli(manifest=bad).returncode == 2
    assert run_cli(manifest=tmp_path / "nope.json").returncode == 2


def test_law2_required_fields_each_fire():
    for field in ("alt", "width", "height"):
        payload = one_asset()
        del payload["assets"][0][field]
        assert has(state_for(payload), "asset_required_field"), field


def test_law2_blank_counts_as_missing():
    payload = one_asset(alt="   ", width=0, height=None)
    assert has(state_for(payload), "asset_required_field")


def test_law2_src_is_exempt_when_sources_exist():
    payload = one_asset()
    del payload["assets"][0]["src"]
    payload["assets"][0]["sources"] = [{"type": "image/avif", "src": "/a.avif",
                                        "width": 800, "height": 600}]
    state = state_for(payload)
    assert not has(state, "asset_required_field")


def test_law2_missing_src_without_sources_is_a_violation():
    payload = one_asset()
    del payload["assets"][0]["src"]
    assert has(state_for(payload), "asset_required_field")


def test_law2_id_falls_back_to_slug_then_index():
    state = b.compute({"assets": [{"slug": "my-slug", "alt": "X",
                                   "src": "/x.png", "width": 10, "height": 10},
                                  {"alt": "Y", "src": "/y.png",
                                   "width": 10, "height": 10}]}, "t")
    assert [a["id"] for a in state["assets"]] == ["my-slug", "asset-2"]


# --------------------------------------------------------------------------
# laws 3-4: CLS + aspect ratio (and the CROSS-TOOL contract)
# --------------------------------------------------------------------------
RATIO_MATRIX = [
    (1200, 630), (1200, 675), (800, 600), (1920, 1080), (640, 480),
    (1, 1), (3, 2), (2400, 120), (1000000, 999983), (7, 13),
    (0, 630), (1200, 0), (-5, 10), (0, 0),
    ("abc", 10), (None, None), (12.0, 6.0), ("800", "600"),
]


def test_law4_ratio_fraction_reduces_exactly():
    assert b.ratio_fraction(1200, 630) == fractions.Fraction(40, 21)
    assert b.ratio_fraction(1200, 675) == fractions.Fraction(16, 9)
    assert b.ratio_fraction(800, 600) == fractions.Fraction(4, 3)
    assert b.ratio_fraction(2400, 120) == fractions.Fraction(20, 1)


def test_law4_ratio_fraction_rejects_non_positive_and_garbage():
    for w, h in [(0, 630), (1200, 0), (-5, 10), ("abc", 10), (None, None)]:
        assert b.ratio_fraction(w, h) is None, (w, h)


@pytest.mark.parametrize("w,h", RATIO_MATRIX)
def test_law4_ratio_contract_matches_the_og_preview_sibling(w, h):
    """VERIFIED duplication: the w320 sibling owns the same contract."""
    mine = b.ratio_fraction(w, h)
    theirs = og.ratio_fraction(w, h)
    assert mine == theirs, (w, h, mine, theirs)
    assert b.format_ratio(mine) == og.format_ratio(theirs), (w, h)


def test_law4_bool_is_the_one_documented_divergence_from_the_sibling():
    """``bool`` subclasses ``int``.  This module rejects it as a dimension; the
    w320 sibling coerces it via ``int(True) == 1``.  The ONLY input where the
    two contracts differ — pinned so neither side can drift silently."""
    assert b.ratio_fraction(True, 5) is None
    assert og.ratio_fraction(True, 5) == fractions.Fraction(1, 5)
    assert b._int(True, 0) == 0
    assert og._int(True, 0) == 1


def test_law4_format_ratio_switches_to_decimal_past_the_cap():
    small = b.ratio_fraction(1200, 630)
    assert b.format_ratio(small) == "40:21"
    big = b.ratio_fraction(1000000, 999983)
    assert big.denominator > b.RATIO_DEN_MAX
    assert b.format_ratio(big) == "1.00:1"
    assert b.format_ratio(None) == b.EM_DASH


def test_law3_emitted_img_always_carries_width_and_height():
    state = state_for(one_asset())
    doc = b.render_doc(state)
    imgs = [d for t, d in collect(doc).tags if t == "img"]
    assert len(imgs) == 1
    assert imgs[0]["width"] == "800"
    assert imgs[0]["height"] == "600"


def test_law3_source_without_dimensions_is_a_violation():
    payload = one_asset()
    payload["assets"][0]["sources"] = [{"type": "image/avif", "src": "/a.avif",
                                        "width": 1600}]
    state = state_for(payload)
    assert has(state, "cls_unreserved_source")
    assert "violation" in severities(state, "cls_unreserved_source")


def test_law4_aspect_mismatch_and_unparsable():
    payload = one_asset(width=1200, height=675, aspect="4:3")
    assert has(state_for(payload), "aspect_mismatch")
    payload = one_asset(aspect="banana")
    assert has(state_for(payload), "aspect_unparsable")
    payload = one_asset(width=1600, height=900, aspect="16:9")
    assert not has(state_for(payload), "aspect_mismatch")


@pytest.mark.parametrize("aspect", ["16:9", "16 / 9", "16/9", " 16 : 9 "])
def test_law4_split_aspect_accepts_every_ratio_form(aspect):
    assert b.ratio_fraction(*b._split_aspect(aspect)) == fractions.Fraction(16, 9)


def test_law4_split_aspect_forms_and_its_decimal_lossiness():
    assert b._split_aspect("banana") == (0, 0)
    assert b._split_aspect("16x9") == (0, 0)   # the "Nx" spelling is NOT supported
    # A bare decimal is parsed as 100:N, which loses precision.  Pinned so a
    # future change to _split_aspect has to update this on purpose.
    assert b._split_aspect("1.78") == (100, 56)
    assert b.ratio_fraction(100, 56) != fractions.Fraction(16, 9)


def test_law4_aspect_findings_only_fire_on_a_real_disagreement():
    exact = state_for(one_asset(width=1600, height=900, aspect="16:9"))
    assert not has(exact, "aspect_mismatch")
    assert not has(exact, "aspect_unparsable")
    wrong = state_for(one_asset(width=1200, height=675, aspect="4:3"))
    assert has(wrong, "aspect_mismatch")
    assert severities(wrong, "aspect_mismatch") == {"violation"}
    assert has(state_for(one_asset(aspect="banana")), "aspect_unparsable")


def test_law4_source_aspect_differs_is_a_WARNING_not_a_violation():
    payload = one_asset(width=1200, height=675)
    payload["assets"][0]["sources"] = [
        {"type": "image/webp", "src": "/a.webp", "width": 960, "height": 600}
    ]
    state = state_for(payload)
    assert has(state, "source_aspect_differs")
    assert severities(state, "source_aspect_differs") == {"warning"}


# --------------------------------------------------------------------------
# laws 5-7: srcset descriptors + sizes
# --------------------------------------------------------------------------
def test_law5_width_descriptor_must_match_the_declared_width():
    payload = one_asset()
    payload["assets"][0]["srcset"] = [
        {"src": "/a-480.png", "width": 480},
        {"src": "/a-800.png", "width": 640, "descriptor": "800w"},
    ]
    state = state_for(payload)
    assert has(state, "srcset_width_mismatch")
    assert "violation" in severities(state, "srcset_width_mismatch")


def test_law5_density_and_bad_descriptors():
    payload = one_asset()
    payload["assets"][0]["srcset"] = [
        {"src": "/a-2x.png", "descriptor": "2x", "density": 0},
        {"src": "/a-bad.png", "descriptor": "maybe"},
    ]
    state = state_for(payload)
    assert has(state, "srcset_density_bad")
    assert has(state, "srcset_descriptor_bad")


def test_law5_duplicate_descriptor_is_a_warning():
    payload = one_asset()
    payload["assets"][0]["srcset"] = [
        {"src": "/a.png", "width": 800},
        {"src": "/a.png", "width": 800},
    ]
    state = state_for(payload)
    assert has(state, "srcset_duplicate_descriptor")
    assert severities(state, "srcset_duplicate_descriptor") == {"warning"}


def test_law5_parses_both_the_string_and_list_forms():
    from_list = b.parse_srcset([{"src": "/a.png", "width": 800}])
    from_string = b.parse_srcset("/a.png 800w")
    assert from_list[0]["descriptor"] == from_string[0]["descriptor"] == "800w"
    assert b.parse_srcset(None) == []
    assert b.parse_srcset("") == []
    assert b.parse_srcset(42) == []


def test_law5_srcset_entry_without_src_or_descriptor_is_incomplete():
    payload = one_asset()
    payload["assets"][0]["srcset"] = [{"width": 800}]
    assert has(state_for(payload), "srcset_entry_incomplete")


def test_law6_sizes_pairing():
    # sizes with density-only srcset
    p1 = one_asset()
    p1["assets"][0]["srcset"] = [{"src": "/a.png", "density": 2}]
    p1["assets"][0]["sizes"] = "100vw"
    assert has(state_for(p1), "sizes_needs_width_descriptors")
    # sizes with no srcset at all
    p2 = one_asset(sizes="100vw")
    assert has(state_for(p2), "sizes_without_srcset")
    # width descriptors with no sizes
    p3 = one_asset()
    p3["assets"][0]["srcset"] = [{"src": "/a-800.png", "width": 800}]
    assert has(state_for(p3), "srcset_widths_need_sizes")
    # the clean case fires none of the three
    p4 = one_asset()
    p4["assets"][0]["srcset"] = [{"src": "/a-800.png", "width": 800}]
    p4["assets"][0]["sizes"] = "auto, 100vw"
    state = state_for(p4)
    for kind in ("sizes_needs_width_descriptors", "sizes_without_srcset",
                 "srcset_widths_need_sizes"):
        assert not has(state, kind), kind


def test_law7_sizes_auto_rules():
    assert b.sizes_auto_ok("auto") == (True, None)
    assert b.sizes_auto_ok("auto, 100vw") == (True, None)          # spec's own form
    assert b.sizes_auto_ok("auto, (max-width: 50em) 100vw, 50vw") == (True, None)
    assert b.sizes_auto_ok("auto , 100vw") == (False, "sizes_auto_spacing")
    assert b.sizes_auto_ok("auto\n") == (False, "sizes_auto_spacing")
    assert b.sizes_auto_ok("(max-width: 50em) 100vw, auto") == (False, "sizes_auto_not_first")
    assert b.sizes_auto_ok("100vw") == (True, None)


def test_law7_sizes_auto_requires_a_width():
    payload = one_asset(width=0, sizes="auto")
    assert has(state_for(payload), "sizes_auto_without_width")
    payload = one_asset(sizes="auto, 100vw")
    assert not has(state_for(payload), "sizes_auto_without_width")


def test_law7_sizes_auto_records_the_implied_contain_intrinsic_size():
    payload = one_asset(sizes="auto, 100vw")
    asset = state_for(payload)["assets"][0]
    assert asset["uses_sizes_auto"] is True
    assert asset["contain_intrinsic_px"] == b.AUTO_CONTAIN_INTRINSIC == 300


def test_split_sizes_is_paren_aware():
    assert b.split_sizes("auto, (max-width: 50em) 100vw, 50vw") == [
        "auto", "(max-width: 50em) 100vw", "50vw",
    ]
    assert b.split_sizes("") == []


# --------------------------------------------------------------------------
# laws 8-10: art direction, fallback, alt
# --------------------------------------------------------------------------
def test_law8_source_must_carry_something():
    payload = one_asset()
    payload["assets"][0]["sources"] = [
        {"media": "(min-width: 40em)"},                      # media, no srcset
        {"width": 800, "height": 600},                       # neither
        {"media": "(min-width: 40em)", "srcset": ["/a.avif 800w"],
         "width": 800, "height": 600},                       # the good one
    ]
    state = state_for(payload)
    assert has(state, "source_media_without_srcset")
    assert has(state, "source_neither_media_nor_type")


def test_law8_media_plausibility():
    assert b.media_plausible("(min-width: 40em)")
    assert b.media_plausible("screen")
    assert b.media_plausible("(orientation: landscape), print")
    assert not b.media_plausible("banana")
    assert not b.media_plausible("")
    payload = one_asset()
    payload["assets"][0]["sources"] = [
        {"media": "banana", "type": "image/webp", "src": "/a.webp",
         "width": 800, "height": 600}
    ]
    assert has(state_for(payload), "source_media_unparsable")


def test_law9_asset_without_src_and_sources():
    payload = one_asset()
    del payload["assets"][0]["src"]
    assert has(state_for(payload), "asset_without_src_and_sources")


def test_law9_img_src_should_match_a_width_candidate():
    payload = one_asset(width=800)
    payload["assets"][0]["srcset"] = [{"src": "/assets/a-1200.png", "width": 1200}]
    payload["assets"][0]["sizes"] = "1200px"
    state = state_for(payload)
    assert has(state, "img_src_not_in_srcset")
    assert severities(state, "img_src_not_in_srcset") == {"warning"}


def test_law10_alt_laws():
    assert "info" in severities(state_for(one_asset(alt="")), "decorative_alt")
    long_alt = "x" * (b.ALT_MAX + 1)
    assert has(state_for(one_asset(alt=long_alt)), "alt_too_long")
    assert not has(state_for(one_asset(alt="x" * b.ALT_MAX)), "alt_too_long")
    payload = one_asset(decorative=True)
    assert has(state_for(payload), "decorative_alt_conflict")


def test_law10_empty_alt_is_decorative_not_a_violation():
    state = state_for(one_asset(alt=""))
    assert not has(state, "asset_required_field")
    assert has(state, "decorative_alt")


# --------------------------------------------------------------------------
# laws 11-14: duplicate ids, escape, zero-resource, loading
# --------------------------------------------------------------------------
def test_law11_duplicate_ids_attach_to_both_asset_rows():
    payload = {"assets": [
        {"id": "same", "alt": "A", "src": "/a.png", "width": 10, "height": 10},
        {"id": "same", "alt": "B", "src": "/b.png", "width": 10, "height": 10},
    ]}
    state = state_for(payload)
    assert has(state, "duplicate_asset_id")
    for asset in state["assets"]:
        assert has(state, "duplicate_asset_id", asset["id"])
        assert any(x["kind"] == "duplicate_asset_id" for x in asset["findings"])


def test_law12_escape_law():
    payload = one_asset(alt='He said "go" & <left>')
    doc = b.render_doc(state_for(payload))
    assert "&quot;" in doc
    assert "&amp;" in doc
    assert "&lt;left&gt;" in doc
    # the exact escaped attribute value, not merely "an entity is present"
    assert 'alt="He said &quot;go&quot; &amp; &lt;left&gt;"' in doc


def test_law12_jsonld_script_body_is_raw_text_escaped():
    doc = b.render_doc(state_for(one_asset()))
    body = doc.split('<script type="application/ld+json">', 1)[1]
    body = body.split("</script>", 1)[0]
    assert "&amp;" not in body                 # raw text: no entity decoding
    assert "&lt;" not in body
    assert "\\u003c" in body or "\\u003e" in body
    assert "</script" not in body              # the breakout hole is closed
    json.loads(body.replace("\\u003c", "<").replace("\\u003e", ">"))


def test_law13_zero_external_resource():
    doc = b.render_doc(state_for(one_asset()))
    assert "<link" not in doc
    assert "@import" not in doc
    assert "url(" not in doc
    for tag, attrs in collect(doc).tags:
        if tag == "script":
            assert attrs.get("type") == "application/ld+json"


def test_law13_url_classification_laws():
    assert b.classify_url("/a.png") == "src_root_relative"
    assert b.classify_url("https://x/a.png") == "src_absolute"
    assert b.classify_url("//x/a.png") == "src_protocol_relative"
    assert b.classify_url("data:image/png;base64,AA") == "src_scheme_other"
    assert b.classify_url("a.png") == "src_bare"
    assert b.classify_url(None) == "src_empty"
    payload = one_asset(src="assets/a.png")
    assert has(state_for(payload), "src_not_root_relative")
    payload = one_asset()
    payload["assets"][0]["srcset"] = [{"src": "a-800.png", "width": 800}]
    assert has(state_for(payload), "srcset_not_root_relative")


def test_law19_rootify_prefixes_exactly_once():
    assert b.rootify("/a.png", "/site") == "/site/a.png"
    assert b.rootify("/site/a.png", "/site") == "/site/a.png"     # no doubling
    assert b.rootify("/a.png", "/site/") == "/site/a.png"
    assert b.rootify("/a.png", "") == "/a.png"
    assert b.rootify("https://x/a.png", "/site") == "https://x/a.png"
    assert b.rootify(None, "/site") is None


def test_law14_loading_laws():
    payload = one_asset(loading="sideways", decoding="fast", fetchpriority="urgent")
    state = state_for(payload)
    assert has(state, "loading_bad")
    assert has(state, "decoding_bad")
    assert has(state, "fetchpriority_bad")


def test_law14_lcp_asset_must_not_be_lazy():
    payload = one_asset(loading="lazy")
    assert has(state_for(payload), "lcp_asset_lazy")          # index 0 IS the LCP
    payload = {"assets": [
        {"id": "a", "alt": "A", "src": "/a.png", "width": 10, "height": 10,
         "loading": "eager"},
        {"id": "b", "alt": "B", "src": "/b.png", "width": 10, "height": 10,
         "loading": "lazy"},
    ]}
    assert not has(state_for(payload), "lcp_asset_lazy")


def test_law14_fetchpriority_high_on_a_non_first_asset_is_a_warning():
    payload = {"assets": [
        {"id": "a", "alt": "A", "src": "/a.png", "width": 10, "height": 10},
        {"id": "b", "alt": "B", "src": "/b.png", "width": 10, "height": 10,
         "fetchpriority": "high"},
    ]}
    state = state_for(payload)
    assert has(state, "fetchpriority_non_first")
    assert severities(state, "fetchpriority_non_first") == {"warning"}


def test_law14_decoding_defaults_to_async():
    doc = b.render_doc(state_for(one_asset()))
    imgs = [d for t, d in collect(doc).tags if t == "img"]
    assert imgs[0]["decoding"] == "async"


def test_unknown_manifest_keys_pass_through_with_a_warning():
    payload = one_asset(credit="synthetic CC0", mystery=1)
    state = state_for(payload)
    assert has(state, "unknown_asset_key")
    assert severities(state, "unknown_asset_key") == {"warning"}


# --------------------------------------------------------------------------
# laws 15-21: a11y, determinism, rc, json, root, self-audit, fragment
# --------------------------------------------------------------------------
def test_law15_a11y_law():
    doc = b.render_doc(state_for(one_asset()))
    p = collect(doc)
    tags = [t for t, _ in p.tags]
    assert tags.count("h1") == 1
    assert any(t == "html" and d.get("lang") for t, d in p.tags if t == "html")
    assert any(t == "main" and d.get("role") == "main" for t, d in p.tags)
    assert any(t == "section" and d.get("aria-labelledby") for t, d in p.tags)
    ths = [d for t, d in p.tags if t == "th"]
    assert ths and all(d.get("scope") in ("row", "col") for d in ths)
    assert any(d.get("role") == "status" for _, d in p.tags)
    assert not any(int(d.get("tabindex", "0")) > 0 for _, d in p.tags)


def test_law16_determinism():
    manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    a = b.render_doc(b.compute(manifest, "t", generated=STAMP))
    c = b.render_doc(b.compute(manifest, "t", generated=STAMP))
    assert a == c
    findings = b.compute(manifest, "t", generated=STAMP)["findings"]
    keys = [(x["asset"], x["kind"], x["severity"], x["detail"]) for x in findings]
    assert keys == sorted(keys)


def test_law16_cli_determinism():
    assert run_cli("--out", "/tmp/_w322_a.html",
                   "--generated", STAMP).returncode == 1
    assert run_cli("--out", "/tmp/_w322_b.html",
                   "--generated", STAMP).returncode == 1
    assert (Path("/tmp/_w322_a.html").read_bytes()
            == Path("/tmp/_w322_b.html").read_bytes())


def test_law16_generated_stamp_normalises_and_rejects_garbage():
    assert b._generated_stamp("2026-12-21T00:00:00Z") == "2026-12-21T00:00:00Z"
    assert b._generated_stamp("2026-12-21T00:00:00+00:00") == "2026-12-21T00:00:00Z"
    assert b._generated_stamp("2026-12-21T05:00:00+05:00") == "2026-12-21T00:00:00Z"
    assert b._generated_stamp("2026-12-21T00:00:00") == "2026-12-21T00:00:00Z"
    assert b._generated_stamp("banana") == ""
    fallback = b._generated_stamp(None)
    assert len(fallback) == 20 and fallback.endswith("Z")


def test_law17_malformed_generated_stamp_is_rc2(tmp_path):
    out = tmp_path / "p.json"
    proc = run_cli("--generated", "yesterday", "--json", "--out", str(out))
    assert proc.returncode == 2
    assert json.loads(out.read_text(encoding="utf-8"))["generated_utc"] == ""


def test_law17_rc_contract():
    assert run_cli().returncode == 1                       # the fixture has violations
    clean = {"assets": [{"id": "c", "alt": "C", "src": "/c.png", "width": 800,
                         "height": 600, "srcset": [{"src": "/c-800.png",
                                                    "width": 800}],
                         "sizes": "auto, 100vw"}]}
    path = Path("/tmp/_w322_clean.json")
    path.write_text(json.dumps(clean), encoding="utf-8")
    assert run_cli(manifest=path).returncode == 0


def test_law18_json_payload_shape(tmp_path):
    out = tmp_path / "payload.json"
    proc = run_cli("--json", "--out", str(out), "--generated", STAMP)
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert proc.returncode == 1
    assert payload["schema"] == b.SCHEMA
    assert "html" not in payload
    doc = b.render_doc(example_state(STAMP))
    assert payload["html_bytes"] == len(doc.encode("utf-8"))
    assert payload["html_sha256"] == hashlib.sha256(doc.encode("utf-8")).hexdigest()
    assert len(payload["records"]) == payload["n_assets"] == 10
    for record in payload["records"]:
        assert "html" not in record
        assert "figure_html" not in record
        for value in record.values():
            assert not isinstance(value, str) or "<" not in value
        for key in ("violations", "warnings", "info", "n_sources",
                    "n_candidates", "n_width_candidates"):
            assert isinstance(record[key], int)


def test_law19_root_via_cli(tmp_path):
    out = tmp_path / "rooted.html"
    assert run_cli("--root", "/site", "--out", str(out)).returncode == 1
    text = out.read_text(encoding="utf-8")
    assert 'src="/site/assets/img/hero-eval-radar-1200.avif"' in text
    assert '"/site/site/' not in text
    assert 'src="//' not in text


def test_law20_self_audit_clean_on_the_fixture():
    state = example_state()
    assert state["audit"] == [] or all(
        x["kind"] == "audit_missing_dimensions" for x in state["audit"]
    )
    assert all(x["asset"] == "no-dimensions" for x in state["audit"])


def test_law20_self_audit_catches_a_broken_fragment():
    assets = [
        {"id": "a", "width": 800, "height": 600},
        {"id": "b", "width": 800, "height": 600},
    ]
    for asset in assets:
        asset["alt"] = "X"
        asset["findings"] = []
    fragment = (
        '<figure><img src="/a.png" width="800" height="600" alt="X"></figure>\n'
        '<figure><img src="/b.png" alt="X"></figure>\n'
    )
    audit = b.self_audit(assets, fragment)
    kinds = {x["kind"] for x in audit}
    assert "audit_missing_dimensions" in kinds
    assert "audit_img_count" not in kinds


def test_law20_self_audit_catches_aspect_drift_and_img_count():
    assets = [{"id": "a", "width": 800, "height": 600, "alt": "X", "findings": []}]
    audit = b.self_audit(
        assets,
        '<figure><img src="/a.png" width="16" height="9" alt="X"></figure>\n'
        '<figure><img src="/z.png" width="16" height="9" alt="Z"></figure>\n',
    )
    kinds = {x["kind"] for x in audit}
    assert "audit_aspect_drift" in kinds
    assert "audit_img_count" in kinds


def test_law21_fragment_is_shell_free():
    state = example_state()
    fragment = b.render_fragment(state["assets"])
    p = collect(fragment)
    tags = {t for t, _ in p.tags}
    assert tags <= {"figure", "picture", "source", "img", "figcaption"}
    for forbidden in ("<html", "<head", "<body", "<style", "<script", "<link",
                      "<main", "<h1", "<table"):
        assert forbidden not in fragment
    assert fragment.count("<img ") == state["n_assets"]
    # and the fragment still satisfies the self-audit law
    audit = b.self_audit(state["assets"], fragment)
    assert all(x["kind"] == "audit_missing_dimensions" for x in audit)


def test_law21_emit_fragment_via_cli(tmp_path):
    out = tmp_path / "fragment.html"
    assert run_cli("--emit-fragment", "--out", str(out)).returncode == 1
    text = out.read_text(encoding="utf-8")
    assert "<!DOCTYPE" not in text
    assert text.count("<img ") == 10
    assert text.startswith("<figure")


_VOID = {"img", "source", "br", "hr", "meta", "link", "input"}


def test_law21_fragment_is_tag_balanced():
    """Every non-void tag the emitter opens must close exactly."""
    fragment = b.render_fragment(example_state()["assets"])
    counts: dict[str, list[int]] = {}

    class _Count(HTMLParser):
        def handle_starttag(self, tag, attrs):
            counts.setdefault(tag, [0, 0])[0] += 1

        def handle_endtag(self, tag):
            counts.setdefault(tag, [0, 0])[1] += 1

    p = _Count()
    p.feed(fragment)
    p.close()
    for tag, (opens, closes) in counts.items():
        if tag in _VOID:
            continue
        assert opens == closes, (tag, opens, closes)


def test_law13_emitted_markup_is_a_complete_self_contained_document():
    state = example_state()
    doc = b.render_doc(state)
    assert doc.count("<figure") == doc.count("</figure>") == 10
    assert doc.count("<img ") == 10
    # <picture> wraps ONLY the assets that offer art-direction <source>
    # elements; the rest emit a bare CLS-safe <img> (law 9).
    n_picture = sum(1 for a in state["assets"] if a["sources"])
    assert doc.count("<picture") == doc.count("</picture>") == n_picture == 3
    n_caption = sum(1 for a in state["assets"] if a["caption"])
    assert doc.count("<figcaption") == doc.count("</figcaption>") == n_caption
    tags = [t for t, _ in collect(doc).tags]
    assert tags.count("picture") == n_picture
    assert tags.count("figure") == 10
    assert tags.count("main") == 1
    assert tags.count("h1") == 1


# --------------------------------------------------------------------------
# the committed fixture is a pinned regression surface
# --------------------------------------------------------------------------
EXPECTED_KINDS = {
    "aspect_mismatch", "asset_required_field", "asset_without_src_and_sources",
    "audit_missing_dimensions", "cls_unreserved_source", "decorative_alt",
    "duplicate_asset_id", "fetchpriority_non_first", "img_src_not_in_srcset",
    "sizes_auto_not_first", "sizes_auto_without_width",
    "sizes_needs_width_descriptors", "sizes_without_srcset",
    "source_aspect_differs", "src_not_root_relative", "srcset_width_mismatch",
    "unknown_asset_key",
}


def test_example_fixture_covers_17_kinds():
    state = example_state()
    assert kinds_of(state) == EXPECTED_KINDS


def test_example_fixture_counts():
    state = example_state()
    assert state["n_assets"] == 10
    assert state["n_violations"] == 15
    assert state["n_warnings"] == 5
    assert state["n_info"] == 1


def test_example_fixture_hero_is_the_only_fully_clean_asset():
    state = example_state()
    hero = next(a for a in state["assets"] if a["id"] == "hero-eval-radar")
    assert not [x for x in hero["findings"] if x["severity"] == "violation"]
    assert [x["kind"] for x in hero["findings"]] == ["source_aspect_differs"]


def test_dogfood_html_on_disk_matches_a_fresh_render():
    """The committed artefact IS exactly what the CLI produces for its own stamp."""
    dogfood = REPO / "runs" / "image-srcset-aspect" / "image_srcset_aspect.html"
    if not dogfood.exists():
        pytest.skip("dogfood render not written yet")
    text = dogfood.read_text(encoding="utf-8")
    stamp = re.search(r"generated (\S+) &middot;", text).group(1)
    state = example_state(stamp)
    fresh = b.render_doc(state)
    assert text == fresh
    payload = b._json_payload(state, fresh)
    assert hashlib.sha256(dogfood.read_bytes()).hexdigest() == payload["html_sha256"]
    assert payload["html_bytes"] == len(dogfood.read_bytes())


def test_example_manifest_is_valid_json_with_the_declared_schema():
    raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert raw["schema"] == b.MANIFEST_SCHEMA
    assert len(raw["assets"]) == 10


def test_no_lan_ip_or_absolute_home_path_in_the_emitted_html():
    doc = b.render_doc(example_state())
    assert "/home/jonathon" not in doc
    assert "192.168." not in doc