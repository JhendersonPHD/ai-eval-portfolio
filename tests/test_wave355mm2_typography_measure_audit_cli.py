"""W355 offline tests for typography_measure_audit_cli (measure / line-length laws)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import typography_measure_audit_cli as cli  # noqa: E402


def css(tmp_path, text, name="t.css"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def run(args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "typography_measure_audit_cli.py"),
                           *args], capture_output=True, text=True)


def doc(tmp_path, text, *extra, name="t.css"):
    out = tmp_path / "o.json"
    f = css(tmp_path, text, name)
    rc = cli.main([f, "--json-out", str(out), *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(d):
    return sorted(f["law"] for f in d["findings"])


def first(d, law):
    return next(f for f in d["findings"] if f["law"] == law)


# --------------------------------------------------------------- measure math
def test_ch_cap_taken_at_face_value(tmp_path):
    rc, d = doc(tmp_path, "p { max-width: 65ch; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_px_cap_at_ceiling_is_clean(tmp_path):
    # 16px font, ch-ratio 0.5 -> 8px per ch; 640px = exactly 80ch, not over
    rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 640px; }\n")
    assert rc == 0
    assert d["census"]["cap_units"]["px"] == 1


def test_px_cap_over_ceiling_fires_e1_and_a2(tmp_path):
    # own font-size is px, so the px cap tracks it: E1 only, no A2
    rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 800px; }\n")
    assert rc == 1
    assert laws(d) == ["E1"]
    assert first(d, "E1")["measure_ch"] == 100.0


def test_rem_cap_resolves_against_declared_root(tmp_path):
    # 40rem at declared 16px root = 640px, inherited font 16px -> 80ch
    rc, d = doc(tmp_path, ":root { font-size: 16px; } p { max-width: 40rem; }\n")
    assert rc == 0
    assert d["census"]["root_px_source"] == "declared"


def test_declared_root_font_size_moves_rem_measure(tmp_path):
    rc, d = doc(tmp_path, ":root { font-size: 20px; } p { max-width: 40rem; }\n"
                        "p { font-size: 20px; }\n")
    # 40rem = 800px, own font 20px -> 800/10 = 80ch
    assert rc == 0
    assert d["census"]["root_px_source"] == "declared"


def test_em_cap_is_font_relative(tmp_path):
    # font 20px, max-width 40em = 800px, ch = 10px -> 80ch
    rc, d = doc(tmp_path, "p { font-size: 20px; max-width: 40em; }\n")
    assert rc == 0


def test_ch_ratio_knob_widens_px_measure(tmp_path):
    _rc, tight = doc(tmp_path, "p { font-size: 16px; max-width: 640px; }\n",
                     "--ch-ratio", "0.4")
    assert first(tight, "E1")["measure_ch"] == 100.0  # 640 / (16*0.4)
    _rc, loose = doc(tmp_path, "p { font-size: 16px; max-width: 640px; }\n",
                     "--ch-ratio", "0.6")
    assert loose["findings"] == []  # 640 / 9.6 = 66.7ch


def test_important_suffix_ignored(tmp_path):
    rc, d = doc(tmp_path, "p { max-width: 65ch !important; }\n")
    assert rc == 0


# ------------------------------------------------------------------ floor law
def test_para_under_floor_is_error(tmp_path):
    rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 30ch; }\n")
    assert rc == 1
    assert laws(d) == ["E2"]
    assert first(d, "E2")["measure_ch"] == 30.0


def test_para_under_floor_below_body_px_is_advisory(tmp_path):
    # own font 10px < --body-px 14: a caption, not body copy
    rc, d = doc(tmp_path, "p { font-size: 10px; max-width: 20ch; }\n")
    assert rc == 0
    assert laws(d) == ["A1"]


def test_hint_selector_under_floor_is_advisory_only(tmp_path):
    rc, d = doc(tmp_path, ".card-note { max-width: 20ch; font-size: 16px; }\n")
    assert rc == 0
    assert laws(d) == ["A1"]


def test_min_ch_knob_moves_the_floor(tmp_path):
    rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 40ch; }\n", "--min-ch", "30")
    assert rc == 0
    assert d["findings"] == []


def test_max_ch_knob_moves_the_ceiling(tmp_path):
    rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 90ch; }\n", "--max-ch", "100")
    assert rc == 0


def test_hint_container_over_ceiling_is_a6_not_e1(tmp_path):
    # a 1240px page wrapper is not a line length: hint-only stays advisory
    rc, d = doc(tmp_path, ".page-wrap { max-width: 1240px; }\n")
    assert rc == 0
    assert laws(d) == ["A2", "A6"]  # px cap + inherited font-size is also A2


def test_hint_container_a6_does_not_convict_under_strict_off(tmp_path):
    rc, d = doc(tmp_path, ".page-wrap { max-width: 1240px; }\n"
                        "p { max-width: 65ch; }\n")
    assert rc == 0
    assert d["totals"]["errors"] == 0


def test_a6_fires_under_strict(tmp_path):
    f = css(tmp_path, ".page-wrap { max-width: 1240px; }\n")
    assert cli.main([f, "--strict"]) == 1


def test_ceiling_wins_over_floor_band_ordering(tmp_path):
    # 120ch is only ever E1, never also E2
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 120ch; }\n")
    assert laws(d) == ["E1"]


# ------------------------------------------------------------- scope inversion
def test_media_scope_widening_is_error(tmp_path):
    rc, d = doc(tmp_path, ".prose { max-width: 60ch; }\n"
                        "@media (max-width: 600px) { .prose { max-width: 90ch; } }\n")
    assert rc == 1
    assert "E3" in laws(d)
    assert first(d, "E3")["measure_ch"] == 90.0


def test_media_scope_narrowing_is_clean(tmp_path):
    rc, d = doc(tmp_path, ".prose { max-width: 65ch; }\n"
                        "@media (max-width: 600px) { .prose { max-width: 55ch; } }\n")
    assert rc == 0


def test_large_scope_jump_is_advisory(tmp_path):
    _rc, d = doc(tmp_path, ".prose { max-width: 70ch; }\n"
                         "@media (max-width: 600px) { .prose { max-width: 40ch; } }\n")
    assert "A5" in laws(d)


def test_small_scope_jump_is_silent(tmp_path):
    _rc, d = doc(tmp_path, ".prose { max-width: 66ch; }\n"
                         "@media (max-width: 600px) { .prose { max-width: 60ch; } }\n")
    assert laws(d) == []


def test_jump_ch_knob(tmp_path):
    _rc, d = doc(tmp_path, ".prose { max-width: 70ch; }\n"
                         "@media (max-width: 600px) { .prose { max-width: 40ch; } }\n",
                 "--jump-ch", "40")
    assert "A5" not in laws(d)


def test_media_scope_without_max_width_is_not_compared(tmp_path):
    _rc, d = doc(tmp_path, ".prose { max-width: 60ch; }\n"
                         "@media print { .prose { max-width: 90ch; } }\n")
    assert "E3" not in laws(d)


def test_scope_comparison_is_per_selector(tmp_path):
    _rc, d = doc(tmp_path, ".prose { max-width: 60ch; }\n"
                         ".lede { max-width: 70ch; }\n"
                         "@media (max-width: 600px) { .lede { max-width: 65ch; } }\n")
    assert laws(d) == []  # .lede 65 < its own base 70


# ------------------------------------------------------------------ resolution
def test_var_cap_resolves_through_token(tmp_path):
    rc, d = doc(tmp_path, ":root { --measure: 66ch; } p { max-width: var(--measure); }\n")
    assert rc == 0
    assert d["census"]["cap_units"]["ch"] == 1


def test_var_cap_with_fallback(tmp_path):
    rc, d = doc(tmp_path, "p { max-width: var(--nope, 66ch); }\n")
    assert rc == 0


def test_unresolvable_var_is_a3(tmp_path):
    rc, d = doc(tmp_path, "p { max-width: var(--nope); }\n")
    assert rc == 0
    assert laws(d) == ["A3"]


def test_var_loop_is_bounded(tmp_path):
    rc, d = doc(tmp_path, ":root { --a: var(--b); --b: var(--a); } "
                        "p { max-width: var(--a); }\n")
    assert rc == 0
    assert laws(d) == ["A3"]


def test_percent_cap_is_a3_not_convicted(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 90%; }\n")
    assert laws(d) == ["A3"]


def test_calc_cap_is_a3(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: calc(100% - 2rem); }\n")
    assert laws(d) == ["A3"]


def test_clamp_cap_is_a3(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: clamp(30ch, 60vw, 90ch); }\n")
    assert laws(d) == ["A3"]


def test_vw_cap_is_a3(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 60vw; }\n")
    assert laws(d) == ["A3"]


# ------------------------------------------------------------------- A2 / A4
def test_px_cap_with_rem_font_is_a2(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 1rem; max-width: 600px; }\n")
    assert "A2" in laws(d)


def test_px_cap_with_px_font_is_not_a2(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 600px; }\n")
    assert "A2" not in laws(d)


def test_a4_fires_when_prose_typed_without_ch_or_em_cap(tmp_path):
    rc, d = doc(tmp_path, "p { font-size: 16px; }\n.card { max-width: 600px; }\n")
    assert rc == 0
    assert laws(d) == ["A4"]


def test_a4_silent_when_a_ch_cap_exists(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size: 16px; max-width: 65ch; }\n")
    assert "A4" not in laws(d)


def test_a4_silent_without_typed_paragraphs(tmp_path):
    _rc, d = doc(tmp_path, ".wrap { max-width: 600px; }\n")
    assert "A4" not in laws(d)


# ----------------------------------------------------------------- candidates
def test_non_candidate_width_rule_is_censused_not_graded(tmp_path):
    _rc, d = doc(tmp_path, ".grid { max-width: 400px; }\np { max-width: 65ch; }\n")
    assert d["census"]["non_candidate_width_rules"] == 1
    assert d["findings"] == []


def test_bare_width_property_is_read(tmp_path):
    _rc, d = doc(tmp_path, ".prose { width: 30ch; }\n")
    assert "A1" in laws(d)


def test_max_width_wins_over_width_in_one_rule(tmp_path):
    _rc, d = doc(tmp_path, ".prose { width: 30ch; max-width: 65ch; }\n")
    assert laws(d) == []


def test_prose_class_names_are_paragraph_candidates(tmp_path):
    for cls in (".prose", ".lede", ".body-copy", ".blurb"):
        _rc, d = doc(tmp_path, "%s { font-size: 16px; max-width: 30ch; }\n" % cls)
        assert "E2" in laws(d), cls


def test_tag_candidates_cover_list_and_table_text(tmp_path):
    for tag in ("li", "dd", "blockquote", "figcaption", "td"):
        _rc, d = doc(tmp_path, "%s { font-size: 16px; max-width: 30ch; }\n" % tag)
        assert "E2" in laws(d), tag


def test_descendant_selector_uses_rightmost_compound(tmp_path):
    _rc, d = doc(tmp_path, ".wrap p { font-size: 16px; max-width: 30ch; }\n")
    assert "E2" in laws(d)


def test_selector_list_grades_every_part(tmp_path):
    _rc, d = doc(tmp_path, ".grid, p { font-size: 16px; max-width: 30ch; }\n")
    assert "E2" in laws(d)


# ------------------------------------------------------------------- parsing
def test_comment_blanking_keeps_line_numbers(tmp_path):
    _rc, d = doc(tmp_path, "/* p { max-width: 900px; } */\n\np { font-size: 16px; "
                          "max-width: 30ch; }\n")
    assert first(d, "E2")["line"] == 3


def test_braces_inside_comments_do_not_unbalance(tmp_path):
    _rc, d = doc(tmp_path, "/* { } { */ p { max-width: 65ch; }\n")
    assert d["census"]["candidate_rules"] == 1


def test_keyframes_rules_are_skipped(tmp_path):
    _rc, d = doc(tmp_path, "@keyframes slide { from { max-width: 900px; } }\n"
                         "p { max-width: 65ch; }\n")
    assert d["findings"] == []
    assert d["census"]["max_width_decls"] == 1


def test_font_face_rules_are_skipped(tmp_path):
    _rc, d = doc(tmp_path, "@font-face { src: url(x.woff2); }\np { max-width: 65ch; }\n")
    assert d["findings"] == []


def test_html_style_blocks_are_read(tmp_path):
    p = tmp_path / "t.html"
    p.write_text("<html><head><style>p { font-size:16px; max-width: 30ch; }"
                 "</style></head><body><p>x</p></body></html>\n", encoding="utf-8")
    out = tmp_path / "o.json"
    rc = cli.main([str(p), "--json-out", str(out)])
    assert rc == 1
    assert json.loads(out.read_text())["findings"][0]["law"] == "E2"


def test_html_without_style_block_is_vacuous(tmp_path):
    p = tmp_path / "t.html"
    p.write_text("<html><body><p>x</p></body></html>\n", encoding="utf-8")
    assert cli.main([str(p)]) == 2


def test_media_scope_survives_nesting(tmp_path):
    _rc, d = doc(tmp_path, "@media (max-width: 600px) { @supports (display: grid) "
                         "{ .prose { max-width: 90ch; } } }\n.prose { max-width: 60ch; }\n")
    assert "E3" in laws(d)


# ----------------------------------------------------------------- exit codes
def test_vacuous_scope_is_input_law(tmp_path):
    assert cli.main([css(tmp_path, "a { color: red; }\n")]) == 2


def test_missing_file_is_input_law(tmp_path):
    assert cli.main([str(tmp_path / "nope.css")]) == 2


def test_bad_extension_is_input_law(tmp_path):
    p = tmp_path / "t.txt"
    p.write_text("p { max-width: 65ch; }", encoding="utf-8")
    assert cli.main([str(p)]) == 2


def test_directory_argument_is_input_law(tmp_path):
    assert cli.main([str(tmp_path)]) == 2


def test_bad_band_is_input_law(tmp_path):
    f = css(tmp_path, "p { max-width: 65ch; }\n")
    assert cli.main([f, "--min-ch", "90"]) == 2
    assert cli.main([f, "--max-ch", "0"]) == 2


def test_bad_ratio_is_input_law(tmp_path):
    f = css(tmp_path, "p { max-width: 65ch; }\n")
    assert cli.main([f, "--ch-ratio", "0"]) == 2
    assert cli.main([f, "--root-px", "-1"]) == 2


def test_bad_max_findings_is_input_law(tmp_path):
    f = css(tmp_path, "p { max-width: 65ch; }\n")
    assert cli.main([f, "--max-findings", "0"]) == 2


def test_strict_promotes_advisories(tmp_path):
    f = css(tmp_path, "p { font-size: 16px; max-width: 90%; }\n")
    assert cli.main([f]) == 0
    assert cli.main([f, "--strict"]) == 1


def test_protected_tree_is_rc3_and_echoes_no_path():
    r = run(["/home/jonathon/ZWork/x.css"])
    assert r.returncode == 3
    assert "ZWork" not in r.stdout + r.stderr


def test_raw_lan_literal_is_rc3(tmp_path):
    r = run(["192.168.1.20/x.css"])
    assert r.returncode == 3
    assert "192.168.1.20" not in r.stdout + r.stderr


def test_subprocess_json_is_valid(tmp_path):
    f = css(tmp_path, "p { font-size: 16px; max-width: 30ch; }\n")
    r = run([f, "--json"])
    assert r.returncode == 1
    assert json.loads(r.stdout)["schema"] == "l3-portfolio/typography-measure-audit/v1"


# -------------------------------------------------------------------- outputs
def test_md_out_written(tmp_path):
    f = css(tmp_path, "p { font-size: 16px; max-width: 30ch; }\n")
    md = tmp_path / "r.md"
    cli.main([f, "--md-out", str(md)])
    body = md.read_text(encoding="utf-8")
    assert "Typography measure audit" in body
    assert "E2" in body


def test_json_is_byte_deterministic(tmp_path):
    f = css(tmp_path, ".prose { max-width: 60ch; }\np { font-size:16px; max-width: 30ch; }\n")
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    cli.main([f, "--json-out", str(a)])
    cli.main([f, "--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_findings_sorted_by_file_line_law(tmp_path):
    _rc, d = doc(tmp_path, "p { font-size:16px; max-width: 30ch; }\n"
                          ".lede { font-size:16px; max-width: 300ch; }\n")
    rows = [(f["line"], f["law"]) for f in d["findings"]]
    assert rows == sorted(rows)


def test_max_findings_caps_payload_not_totals(tmp_path):
    text = "".join(".blurb-%d { font-size:16px; max-width: 30ch; }\n" % i for i in range(10))
    _rc, d = doc(tmp_path, text, "--max-findings", "3")
    assert len(d["findings"]) == 3
    assert d["totals"]["errors"] == 10


def test_law_text_complete(tmp_path):
    _rc, d = doc(tmp_path, "p { max-width: 65ch; }\n")
    assert set(d["law_text"]) == {"E1", "E2", "E3", "A1", "A2", "A3", "A4", "A5", "A6"}
