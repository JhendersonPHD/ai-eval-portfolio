"""Offline tests for video_poster_preload_parity_cli.py (W499).

Behaviour under test is the CROSS-PAGE join, not attribute presence: every
case is a two-page (or two-element) fixture whose per-page state is legal
on its own and only the pair is a defect.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import video_poster_preload_parity_cli as cli  # noqa: E402


def write(root: Path, rel: str, body: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")


def run(root: Path, **kw):
    return cli.build(str(root), **kw)


def laws(d):
    return [f["law"] for f in d["findings"]]


def errors(d):
    return [f["law"] for f in d["findings"] if f["grade"] == "ERROR"]


def video(attrs="", src="media/a.mp4", extra=""):
    inner = f'<source src="{src}">' if src else ""
    return f"<video {attrs}>{inner}{extra}</video>"


# --- input law ---------------------------------------------------------------


def test_missing_root_is_input_law(tmp_path):
    with pytest.raises(cli.InputLaw):
        run(tmp_path / "nope")


def test_root_with_zero_html_is_input_law(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    with pytest.raises(cli.InputLaw):
        run(tmp_path)


def test_input_law_rc_is_2(tmp_path, capsys):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2


# --- clean baseline ----------------------------------------------------------


def test_single_consistent_page_is_clean(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                     'width="1280" height="720"'))
    d = run(tmp_path)
    assert d["rc"] == 0
    assert d["findings"] == []
    assert d["census"]["assets"] == 1


def test_same_asset_same_everything_across_two_pages_is_clean(tmp_path):
    for name in ("a.html", "b.html"):
        write(tmp_path, name, video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["census"]["assets"] == 1


# --- V1 poster drift ---------------------------------------------------------


def test_poster_drift_across_pages_is_error(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/b.webp" preload="none" '
                                    'width="1280" height="720"'))
    d = run(tmp_path)
    assert errors(d) == ["V1"]
    assert d["rc"] == 1
    assert "a.mp4" in d["findings"][0]["detail"]


def test_same_poster_file_written_two_ways_is_not_drift(tmp_path):
    """../media/a.webp from a subdir and media/a.webp from the root are one file."""
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "sub/b.html", video('poster="../media/a.webp" preload="none" '
                                        'width="1280" height="720"',
                                        src="../media/a.mp4"))
    d = run(tmp_path)
    assert "V1" not in laws(d)
    assert d["census"]["assets"] == 1


def test_one_asset_two_posters_on_one_page_is_error(tmp_path):
    write(tmp_path, "a.html",
          video('poster="media/a.webp" preload="none" width="1280" height="720"')
          + video('poster="media/z.webp" preload="none" width="1280" height="720"'))
    assert errors(run(tmp_path)) == ["V1"]


def test_poster_drift_names_both_pages(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/b.webp" preload="none" '
                                    'width="1280" height="720"'))
    detail = run(tmp_path)["findings"][0]["detail"]
    assert "a.html:" in detail and "b.html:" in detail


# --- V2 / A3 preload ---------------------------------------------------------


def test_preload_drift_is_error(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="metadata" '
                                    'width="1280" height="720"'))
    d = run(tmp_path)
    assert errors(d) == ["V2"]


def test_preload_value_is_case_insensitive(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="NONE" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    assert errors(run(tmp_path)) == []


def test_explicit_vs_omitted_preload_is_advisory_only(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" '
                                    'width="1280" height="720"'))
    d = run(tmp_path)
    assert d["rc"] == 0
    assert [f["grade"] for f in d["findings"] if f["law"] == "A3"] == ["ADVISORY"]


def test_advisories_alone_rc_0_but_rc_1_under_strict(tmp_path):
    write(tmp_path, "a.html", video('preload="none" width="1280" height="720"'))
    d = run(tmp_path)
    assert "A1" in laws(d) and d["rc"] == 0
    assert run(tmp_path, strict_advisories=True)["rc"] == 1


# --- V3 aspect drift ---------------------------------------------------------


def test_same_ratio_different_pixels_is_not_drift(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="640" height="360"'))
    assert errors(run(tmp_path)) == []


def test_different_ratio_is_error(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="832" height="480"'))
    d = run(tmp_path)
    assert errors(d) == ["V3"]
    assert "1.7333" in d["findings"][0]["detail"]


def test_ratio_drift_within_tolerance_is_not_error(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="1281" height="720"'))
    assert errors(run(tmp_path, tolerance=0.01)) == []
    assert errors(run(tmp_path, tolerance=0.0)) == ["V3"]


def test_style_aspect_ratio_participates_in_parity(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'style="aspect-ratio:4/3"'))
    d = run(tmp_path)
    assert errors(d) == ["V3"]


def test_attrs_beat_style_when_both_present(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720" '
                                    'style="aspect-ratio:4/3"'))
    assert errors(run(tmp_path)) == []


def test_zero_or_garbage_dims_fall_through_to_style_then_undeclared(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="auto" height="x"'))
    assert "A2" in laws(run(tmp_path))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="0" height="0" '
                                    'style="aspect-ratio:16/9"'))
    d = run(tmp_path)
    assert "A2" not in [f["law"] for f in d["findings"] if f["page"] == "b.html"]


# --- V4 hint contradiction ---------------------------------------------------


def test_preload_hint_against_element_preload_none_is_error(tmp_path):
    write(tmp_path, "a.html",
          '<link rel="preload" as="video" href="media/a.mp4">'
          + video('poster="media/a.webp" preload="none" width="1280" height="720"'))
    d = run(tmp_path)
    assert errors(d) == ["V4"]
    assert d["census"]["preload_hints_video"] == 1


def test_hint_matching_a_preload_metadata_element_is_clean(tmp_path):
    write(tmp_path, "a.html",
          '<link rel="preload" as="video" href="media/a.mp4">'
          + video('poster="media/a.webp" preload="metadata" width="1280" height="720"'))
    assert errors(run(tmp_path)) == []


def test_hint_for_a_different_asset_is_clean(tmp_path):
    write(tmp_path, "a.html",
          '<link rel="preload" as="video" href="media/other.mp4">'
          + video('poster="media/a.webp" preload="none" width="1280" height="720"'))
    assert errors(run(tmp_path)) == []


def test_non_video_preload_hint_is_censused_not_judged(tmp_path):
    write(tmp_path, "a.html",
          '<link rel="preload" as="image" href="media/a.webp">'
          + video('poster="media/a.webp" preload="none" width="1280" height="720"'))
    d = run(tmp_path)
    assert errors(d) == []
    assert d["census"]["preload_hints_other"] == 1


def test_hint_on_another_page_does_not_contradict(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    write(tmp_path, "b.html", '<link rel="preload" as="video" href="media/a.mp4">')
    assert errors(run(tmp_path)) == []


# --- V5 autoplay -------------------------------------------------------------


def test_autoplay_with_preload_none_is_error(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'autoplay muted width="1280" height="720"'))
    assert errors(run(tmp_path)) == ["V5"]


def test_autoplay_with_preload_auto_is_clean(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="auto" '
                                    'autoplay muted width="1280" height="720"'))
    assert errors(run(tmp_path)) == []


# --- src-less / external census ---------------------------------------------


def test_src_less_placeholder_element_produces_no_findings(tmp_path):
    write(tmp_path, "a.html",
          '<video id="m" controls preload="none"></video>'
          + video('poster="media/a.webp" preload="none" width="1280" height="720"'))
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["census"]["videos_no_declarative_src"] == 1
    assert d["census"]["videos"] == 2


def test_js_only_data_src_is_censused_not_a_finding(tmp_path):
    write(tmp_path, "a.html",
          '<video id="m" data-vp-src="media/a.mp4" preload="none"></video>')
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["census"]["videos_js_src_only"] == 1


def test_external_asset_is_censused_and_never_grouped(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"',
                                    src="https://cdn.example.com/a.mp4"))
    write(tmp_path, "b.html", video('poster="media/b.webp" preload="metadata" '
                                    'width="640" height="480"',
                                    src="https://cdn.example.com/a.mp4"))
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["census"]["assets_external_or_opaque"] == 2


def test_query_and_fragment_do_not_split_one_asset(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"', src="media/a.mp4?v=2"))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"', src="media/a.mp4#t=3"))
    d = run(tmp_path)
    assert d["census"]["assets"] == 1
    assert d["findings"] == []


def test_absolute_root_relative_src_joins_relative_src(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"', src="media/a.mp4"))
    write(tmp_path, "b.html", video('poster="media/a.webp" preload="metadata" '
                                    'width="1280" height="720"', src="/media/a.mp4"))
    assert errors(run(tmp_path)) == ["V2"]


def test_src_escaping_root_is_not_grouped(tmp_path):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"', src="../../out.mp4"))
    write(tmp_path, "b.html", video('poster="media/b.webp" preload="metadata" '
                                    'width="640" height="480"', src="../../out.mp4"))
    d = run(tmp_path)
    assert d["findings"] == []
    assert d["census"]["assets_external_or_opaque"] == 2


def test_two_source_children_are_one_element_two_assets(tmp_path):
    write(tmp_path, "a.html",
          '<video poster="media/a.webp" preload="none" width="1280" height="720">'
          '<source src="media/a.mp4" type="video/mp4">'
          '<source src="media/a.webm" type="video/webm"></video>')
    d = run(tmp_path)
    assert d["census"]["assets"] == 2
    assert d["findings"] == []


def test_duplicate_source_child_is_not_double_counted(tmp_path):
    write(tmp_path, "a.html",
          '<video poster="media/a.webp" preload="none" width="1280" height="720">'
          '<source src="media/a.mp4"><source src="media/a.mp4"></video>')
    assert run(tmp_path)["census"]["assets"] == 1


# --- determinism & output ----------------------------------------------------


def test_two_runs_are_byte_identical(tmp_path):
    for i in range(4):
        write(tmp_path, "p%d.html" % i,
              video('poster="media/p%d.webp" preload="none" width="1280" height="720"' % i,
                    src="media/p%d.mp4" % i))
    write(tmp_path, "q.html", video('poster="media/p0.webp" preload="auto" '
                                    'width="832" height="480"', src="media/p0.mp4"))
    a = json.dumps(run(tmp_path), sort_keys=True)
    b = json.dumps(run(tmp_path), sort_keys=True)
    assert a == b
    assert errors(run(tmp_path)) == ["V2", "V3"] or errors(run(tmp_path)) == ["V3", "V2"]


def test_findings_sorted_by_page_then_line_then_law(tmp_path):
    write(tmp_path, "a.html",
          video('preload="none" autoplay muted') + video('poster="media/a.webp" '
                                                          'preload="none" '
                                                          'width="1280" height="720"'))
    fs = run(tmp_path)["findings"]
    assert [(f["page"], f["line"], f["law"]) for f in fs] == \
        sorted((f["page"], f["line"], f["law"]) for f in fs)


def test_json_and_md_written_and_match_schema(tmp_path, capsys):
    write(tmp_path, "a.html", video('poster="media/a.webp" preload="none" '
                                    'width="1280" height="720"'))
    j = tmp_path / "o.json"
    m = tmp_path / "o.md"
    rc = cli.main(["--root", str(tmp_path), "--json-out", str(j),
                   "--md-out", str(m), "--quiet"])
    assert rc == 0
    d = json.loads(j.read_text(encoding="utf-8"))
    assert d["schema"] == cli.SCHEMA
    assert "Errors (0)" in m.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_negative_tolerance_is_rc_2(tmp_path, capsys):
    assert cli.main(["--root", str(tmp_path), "--tolerance", "-1"]) == 2


def test_nested_dirs_and_htm_extension_are_walked(tmp_path):
    write(tmp_path, "deep/er/c.htm", video('poster="media/a.webp" preload="none" '
                                           'width="1280" height="720"'))
    assert run(tmp_path)["census"]["pages"] == 1


def test_laws_table_documents_every_emitted_law(tmp_path):
    write(tmp_path, "a.html",
          video('preload="none" autoplay muted', src="media/a.mp4")
          + video('poster="media/a.webp" preload="none" width="832" height="480"',
                  src="media/a.mp4"))
    d = run(tmp_path)
    for f in d["findings"]:
        assert f["law"] in cli.LAWS
        assert f["law"] in d["laws"]
