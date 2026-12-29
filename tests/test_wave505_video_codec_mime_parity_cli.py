"""Wave 505 — video_codec_mime_parity_cli tests (offline, tmp_path only).

Covers: the codec/MIME law set (E1-E6, A1-A5), the browser mechanic that
`type` — not the bytes — decides whether a source is tried, the RFC 6381
quoting rule, determinism, exit codes, banned-path refusal, and the real
site/ corpus census.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "video_codec_mime_parity_cli.py"


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True, text=True, timeout=120)


def audit(tmp_path: Path, body: str, name: "str | None" = None) -> dict:
    page = tmp_path / (name or "p.html")
    page.write_text("<!doctype html><html><body>" + body + "</body></html>",
                    encoding="utf-8")
    run_cli(tmp_path, "--json-out", str(tmp_path / "o.json"))
    rep = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    return rep


def laws(rep: dict, sev: "str | None" = None) -> "list[str]":
    return [f["law"] for f in rep["findings"]
            if sev is None or f["sev"] == sev]


# ---------------------------------------------------------------- happy paths

def test_full_fallback_chain_is_clean(tmp_path):
    """WebM AV1 first + H.264 MP4 last, both fully declared: nothing to say."""
    rep = audit(tmp_path, """
<video controls poster="a.webp" preload="metadata">
  <source src="a.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
  <source src="a.mp4" type='video/mp4;codecs="avc1.640028,mp4a.40.2"'>
</video>""")
    assert rep["findings"] == []
    assert rep["census"]["media_elements"] == 1
    assert rep["census"]["source_tags"] == 2
    assert run_cli(tmp_path).returncode == 0


def test_vp9_mp4_pair_is_clean(tmp_path):
    rep = audit(tmp_path, """
<audio controls>
  <source src="pod.webm" type='audio/webm;codecs="opus"'>
  <source src="pod.mp3" type='audio/mpeg'>
</audio>""")
    assert laws(rep, "ERROR") == []


def test_bare_element_src_is_not_flagged_for_missing_type(tmp_path):
    """<video src> has no type attribute in HTML: E1 must not fire on it."""
    rep = audit(tmp_path, '<video src="solo.mp4" controls poster="p.webp">'
                          '</video>')
    assert "E1" not in laws(rep)


# ---------------------------------------------------------------- E1 no type

def test_source_without_type_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4"></video>""")
    f = [x for x in rep["findings"] if x["law"] == "E1"]
    assert len(f) == 1 and f[0]["sev"] == "ERROR"
    assert "cannot preflight" in f[0]["detail"]
    assert run_cli(tmp_path).returncode == 1


def test_empty_type_counts_as_missing(tmp_path):
    rep = audit(tmp_path, '<video controls><source src="a.mp4" type=""></video>')
    assert "E1" in laws(rep)


# ------------------------------------------------------------- E2 mismatch

def test_mp4_type_on_webm_src_is_error(tmp_path):
    """The decisive one: browser trusts type, skips the file, clip never plays."""
    rep = audit(tmp_path, """
<video controls>
  <source src="clip.webm" type='video/mp4;codecs="avc1.42E01E"'>
  <source src="clip.mp4" type='video/mp4;codecs="avc1.42E01E"'>
</video>""")
    f = [x for x in rep["findings"] if x["law"] == "E2"]
    assert len(f) == 1
    assert "SKIPS the source" in f[0]["detail"]
    assert f[0]["line"] == 3


def test_webm_type_on_mp4_src_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="clip.mp4" type="video/webm"></video>""")
    f = [x for x in rep["findings"] if x["law"] == "E2"]
    assert len(f) == 1 and "webm" in f[0]["detail"] and "mp4" in f[0]["detail"]


def test_query_string_and_case_in_src_still_match(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="clip.WEBM?v=3#t=0.5" type="video/webm;codecs=&quot;vp9&quot;">
</video>""")
    assert "E2" not in laws(rep)


def test_iso_group_neighbours_are_advisory_not_error(tmp_path):
    """.mov declared as video/mp4: same ISO family, plays; not a hard ERROR."""
    rep = audit(tmp_path, """
<video controls><source src="clip.mov" type='video/mp4;codecs="avc1.640028"'>
<source src="clip.mov" type='video/mp4;codecs="avc1.640028"'></video>""")
    assert "E2" not in laws(rep)


# --------------------------------------------------------- E3 src shadows

def test_element_src_shadows_children(tmp_path):
    rep = audit(tmp_path, """
<video src="hero.mp4" controls>
  <source src="hero.webm" type='video/webm;codecs="vp9,opus"'>
  <source src="hero.mp4" type='video/mp4;codecs="avc1.640028,mp4a.40.2"'>
</video>""")
    f = [x for x in rep["findings"] if x["law"] == "E3"]
    assert len(f) == 1 and f[0]["sev"] == "ERROR"
    assert "decoration" in f[0]["detail"]


def test_element_src_without_children_is_not_E3(tmp_path):
    rep = audit(tmp_path, '<video src="a.mp4" controls></video>')
    assert "E3" not in laws(rep)


# ------------------------------------------------------ E4 malformed param

def test_unquoted_comma_list_is_error(tmp_path):
    """;codecs=vp9,opus reads as ONE codec: the author meant two."""
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type="video/webm;codecs=vp9,opus"></video>""")
    f = [x for x in rep["findings"] if x["law"] == "E4"]
    assert len(f) == 1
    assert "not quoted" in f[0]["detail"] and "opus" in f[0]["detail"]


def test_unknown_parameter_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type="video/mp4;profile=1"></video>""")
    assert any(x["law"] == "E4" and "profile" in x["detail"]
               for x in rep["findings"])


def test_empty_codecs_value_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type='video/mp4;codecs='></video>""")
    assert "E4" in laws(rep)


def test_illegal_codec_id_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type='video/mp4;codecs="avc 1"'></video>""")
    assert "E4" in laws(rep)


def test_not_a_media_range_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type="mp4"></video>""")
    f = [x for x in rep["findings"] if x["law"] == "E4"]
    assert len(f) == 1 and "type/subtype" in f[0]["detail"]


def test_image_type_on_video_source_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type="image/png"></video>""")
    f = [x for x in rep["findings"] if x["law"] in ("E4", "E5")]
    assert f and f[0]["sev"] == "ERROR"


# ------------------------------------------------------- E5 unknown type

def test_unmappable_subtype_is_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type="video/x-m4v2"></video>""")
    f = [x for x in rep["findings"] if x["law"] == "E5"]
    assert len(f) == 1
    assert "skips a source" in f[0]["detail"] or "maps to no container" in \
        f[0]["detail"]


def test_known_subtype_is_case_insensitive(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/WEBM;codecs="vp9"'>
  <source src="a.mp4" type='video/MP4;codecs="avc1.42E01E"'>
</video>""")
    assert "E5" not in laws(rep) and "E2" not in laws(rep)


# ------------------------------------------------------ E6 dead container

@pytest.mark.parametrize("src,mime", [
    ("clip.mkv", "video/x-matroska"),
    ("clip.avi", "video/x-msvideo"),
    ("clip.flv", "video/x-flv"),
    ("clip.wmv", "video/x-ms-wmv"),
    ("clip.mpg", "video/mpeg"),
])
def test_never_playable_containers_are_error(tmp_path, src, mime):
    """Matroska/AVI/FLV/WMV/MPEG-PS: no mainstream browser plays them."""
    rep = audit(tmp_path, f"""
<video controls><source src="{src}" type='{mime};codecs="avc1.42E01E"'>
</video>""", name=src.replace(".", "_") + ".html")
    f = [x for x in rep["findings"] if x["law"] == "E6"]
    assert len(f) == 1 and f[0]["sev"] == "ERROR", (src, rep["findings"])


def test_mkv_extension_with_honest_type_is_still_error(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="clip.mkv" type="video/x-matroska"></video>""")
    assert "E6" in laws(rep) and "E2" not in laws(rep)


# ---------------------------------------------------- A1 missing codecs

def test_bare_mp4_type_is_advisory(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/webm;codecs="vp9,opus"'>
  <source src="a.mp4" type="video/mp4">
</video>""")
    a1 = [x for x in rep["findings"] if x["law"] == "A1"]
    assert len(a1) == 1 and a1[0]["sev"] == "ADVISORY"
    assert '"maybe"' in a1[0]["detail"]


def test_missing_codecs_does_not_fail_a_normal_run(tmp_path):
    audit(tmp_path, """
<video controls><source src="a.mp4" type="video/mp4"></video>""")
    assert run_cli(tmp_path).returncode == 0


def test_strict_advisories_flips_exit_code(tmp_path):
    audit(tmp_path, '<video controls><source src="a.mp4" type="video/mp4">'
                    '</video>')
    assert run_cli(tmp_path, "--strict-advisories").returncode == 1


# ------------------------------------------ A2 codec/container mismatch

def test_vp9_declared_under_mp4_is_legal(tmp_path):
    """vp09/vp08 are registered ISO-BMFF sample entries (VP Codec ISO Media
    File Format Binding v1.0) — VP-in-MP4 must NOT be flagged."""
    rep = audit(tmp_path, """
<video controls>
  <source src="a.mp4" type='video/mp4;codecs="vp09.00.31.08,mp4a.40.2"'>
  <source src="b.mp4" type='video/mp4;codecs="vp8,mp4a.40.2"'>
  <source src="c.webm" type='video/webm;codecs="vp9,opus"'>
</video>""")
    assert "A2" not in laws(rep)


def test_theora_under_webm_is_advisory(tmp_path):
    """WebM Container Guidelines: VP8/VP9/AV1 + Vorbis/Opus only."""
    rep = audit(tmp_path, """
<video controls><source src="a.webm" type='video/webm;codecs="theora"'>
</video>""")
    a2 = [x for x in rep["findings"] if x["law"] == "A2"]
    assert len(a2) == 1 and "theora in webm" in a2[0]["detail"]


def test_aac_under_ogg_is_advisory(tmp_path):
    """Ogg carries Vorbis/Opus/FLAC/Theora; AAC has no Ogg mapping."""
    rep = audit(tmp_path, """
<audio controls><source src="a.ogg" type='audio/ogg;codecs="mp4a.40.2"'>
</audio>""")
    assert "A2" in laws(rep)


def test_avc_declared_under_webm_is_advisory(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.webm" type='video/webm;codecs="avc1.42E01E"'>
</video>""")
    assert "A2" in laws(rep)


def test_av01_is_valid_in_both_webm_and_mp4(tmp_path):
    """AV1 ships in MP4 too; neither pairing may be flagged."""
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
  <source src="b.mp4" type='video/mp4;codecs="av01.0.04M.08,mp4a.40.2"'>
</video>""")
    assert "A2" not in laws(rep)


# ------------------------------------- A3 single-container source lists

def test_mp4_only_gets_byte_waste_message(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
  <source src="b.mp4" type='video/mp4;codecs="avc1.640028,mp4a.40.2"'>
</video>""")
    a3 = [x for x in rep["findings"] if x["law"] == "A3"]
    assert len(a3) == 1
    assert "download the larger H.264 file" in a3[0]["detail"]


def test_webm_only_gets_safari_message(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/webm;codecs="vp9,opus"'>
  <source src="b.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
</video>""")
    a3 = [x for x in rep["findings"] if x["law"] == "A3"]
    assert len(a3) == 1
    assert "Safari/iOS" in a3[0]["detail"]


def test_cross_container_pair_emits_no_A3(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/webm;codecs="vp9,opus"'>
  <source src="a.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
</video>""")
    assert "A3" not in laws(rep)


# ------------------------------------------ A4 duplicate sources

def test_identical_container_and_codec_is_advisory(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="v1.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
  <source src="v2.mp4" type='video/mp4;codecs="mp4a.40.2,avc1.42E01E"'>
</video>""")
    a4 = [x for x in rep["findings"] if x["law"] == "A4"]
    assert len(a4) == 1
    assert "unreachable markup" in a4[0]["detail"]


def test_same_container_different_codec_is_not_A4(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="sd.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
  <source src="hd.mp4" type='video/mp4;codecs="avc1.640028,mp4a.40.2"'>
</video>""")
    assert "A4" not in laws(rep)


# ---------------------------------------- A5 fallback ordering

def test_heavier_codec_before_cheaper_is_advisory(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
  <source src="a.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
</video>""")
    a5 = [x for x in rep["findings"] if x["law"] == "A5"]
    assert len(a5) == 1
    assert "heavier stream" in a5[0]["detail"]
    assert a5[0]["line"] == 3


def test_modern_first_ordering_emits_no_A5(tmp_path):
    rep = audit(tmp_path, """
<video controls>
  <source src="a.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
  <source src="a.mp4" type='video/mp4;codecs="avc1.42E01E,mp4a.40.2"'>
</video>""")
    assert "A5" not in laws(rep)


def test_undecoded_types_never_trigger_A5(tmp_path):
    """No guessing: an undeclared-codec source must not reorder anything."""
    rep = audit(tmp_path, """
<video controls>
  <source src="a.mp4" type="video/mp4">
  <source src="a.webm" type='video/webm;codecs="av01.0.04M.08,opus"'>
</video>""")
    assert "A5" not in laws(rep)


# ------------------------------------------------ structure & robustness

def test_source_outside_media_element_is_ignored(tmp_path):
    rep = audit(tmp_path, """
<picture>
  <source srcset="wide.webp" media="(min-width: 800px)">
  <img src="wide.jpg" alt="wide">
</picture>""")
    assert rep["census"]["media_elements"] == 0
    assert rep["findings"] == []


def test_nested_dividers_do_not_leak_sources(tmp_path):
    """A <source> after </video> belongs to the next element, not this one."""
    rep = audit(tmp_path, """
<video controls><source src="a.webm" type='video/webm;codecs="vp9,opus"'>
</video><div><source src="orphan.mp4"></div>
<video controls><source src="b.mp4" type='video/mp4;codecs="avc1.42E01E"'>
</video>""")
    assert rep["census"]["source_tags"] == 2


def test_unclosed_media_element_still_judged(tmp_path):
    rep = audit(tmp_path, """
<video controls><source src="a.mp4" type="video/mp4;codecs=vp9,opus">""")
    assert rep["census"]["media_elements"] == 1
    assert "E4" in laws(rep)


def test_uppercase_tags_and_first_duplicate_attr(tmp_path):
    """HTML5 keeps the FIRST of a duplicated attribute; tags are case-insensitive."""
    rep = audit(tmp_path, """
<VIDEO SRC="x.mp4"><SOURCE SRC="y.webm" TYPE="video/mp4" TYPE="video/webm">
</VIDEO>""")
    assert "E3" in laws(rep)
    e2 = [f for f in rep["findings"] if f["law"] == "E2"]
    assert len(e2) == 1 and "mp4" in e2[0]["detail"]


def test_boolean_and_unquoted_attributes(tmp_path):
    rep = audit(tmp_path, """
<video controls autoplay muted>
  <source src=a.mp4 type=video/mp4></video>""")
    assert rep["census"]["source_tags"] == 1


def test_empty_corpus_is_clean(tmp_path):
    (tmp_path / "nobody.html").write_text("<html><p>hi</p></html>",
                                          encoding="utf-8")
    r = run_cli(tmp_path)
    assert r.returncode == 0
    assert "0 media elements" in r.stdout


def test_non_html_files_are_skipped(tmp_path):
    (tmp_path / "notes.md").write_text('<video><source src="a.mkv"></video>',
                                       encoding="utf-8")
    assert run_cli(tmp_path).returncode == 0


# ------------------------------------------------- determinism / contract

def test_output_is_byte_deterministic(tmp_path):
    audit(tmp_path, """
<video src="hero.mp4"><source src="a.webm" type="video/webm;codecs=vp9,opus">
<source src="a.mp4" type="video/mp4"></video>""")
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    run_cli(tmp_path, "--json-out", str(a))
    run_cli(tmp_path, "--json-out", str(b))
    assert a.read_bytes() == b.read_bytes()


def test_findings_sorted_by_file_then_line(tmp_path):
    audit(tmp_path, '<video><source src="a.mkv" type="video/x-matroska">'
                    '</video>', name="z.html")
    audit(tmp_path, '<video><source src="b.mkv" type="video/x-matroska">'
                    '</video>', name="a.html")
    rep = json.loads((tmp_path / "o.json").read_text(encoding="utf-8")) \
        if (tmp_path / "o.json").exists() else None
    if rep is None:
        run_cli(tmp_path, "--json-out", str(tmp_path / "o.json"))
        rep = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    files = [f["file"] for f in rep["findings"]]
    assert files == sorted(files)


def test_schema_and_law_table_present(tmp_path):
    rep = audit(tmp_path, '<video><source src="a.mp4"></video>')
    assert rep["schema"] == "l3-portfolio/video-codec-mime-parity/v1"
    assert set(rep["laws"]) == {"E1", "E2", "E3", "E4", "E5", "E6",
                               "A1", "A2", "A3", "A4", "A5"}
    assert set(rep["census"]) == {"pages_audited", "media_elements",
                                 "source_tags", "errors", "advisories",
                                 "by_law"}


def test_markdown_out_matches_census(tmp_path):
    audit(tmp_path, '<video><source src="a.mp4"></video>')
    md = tmp_path / "o.md"
    run_cli(tmp_path, "--md-out", str(md))
    text = md.read_text(encoding="utf-8")
    assert "source_missing_type" in text
    assert "|E1|source_missing_type|1|" in text


def test_bad_root_exits_two(tmp_path):
    r = run_cli(tmp_path / "nope")
    assert r.returncode == 2
    assert "not a directory" in r.stderr


def test_banned_path_refused(tmp_path):
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", "/home/jonathon/ZWork"],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 3
    assert "REFUSED" in r.stderr


def test_repo_cli_does_not_write_anywhere(tmp_path):
    """Read-only gate: the audit must not touch the tree it scans."""
    page = tmp_path / "p.html"
    page.write_text('<video><source src="a.mp4"></video>', encoding="utf-8")
    before = page.read_bytes()
    run_cli(tmp_path)
    assert page.read_bytes() == before


# ------------------------------------------------------ real corpus (site/)

SITE = REPO / "site"


@pytest.mark.skipif(not SITE.is_dir(), reason="site/ corpus absent")
def test_live_site_corpus_census():
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(SITE),
         "--json-out", "/tmp/w505-site.json"],
        capture_output=True, text=True, timeout=180)
    assert r.returncode in (0, 1), r.stderr
    rep = json.loads(Path("/tmp/w505-site.json").read_text(encoding="utf-8"))
    # 2026-12-29 census: 47 mp4 sources across 29 pages, single-container.
    assert rep["census"]["media_elements"] >= 40
    assert rep["census"]["source_tags"] >= 40
    # No shipped source may lie about its container or name a dead one.
    hard = [f for f in rep["findings"] if f["law"] in ("E2", "E3", "E5", "E6")]
    assert hard == [], hard[:3]
    # MP4-only with no codecs param is the known gap the overhaul must close.
    assert rep["census"]["by_law"].get("A1", 0) > 0
    assert rep["census"]["by_law"].get("A3", 0) > 0
