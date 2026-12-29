"""W491 offline tests for scripts/og_twitter_card_cli.py.

Pure stdlib + pytest tmp_path fixtures: no network, no clock, no repo state,
no site/ reads.

Non-vacuity: every law (O1, O3-O6) fires on a crafted fixture here, and every
false-positive class the design REJECTS is pinned as a NON-fire — most
importantly (a) the correct dual declaration that must not be mistaken for a
namespace swap, (b) dangling ``og:image:*`` hints that belong to W326's E2
rather than O5, and (c) the namespace gate in O4 that keeps a mis-carried
attribute from being double-reported as a bad number.

The carve is asserted from the inside too: ``pages_with_card`` counts only the
HONOURED ``name=`` channel, so a page whose only card tag rides ``property=``
reads as card-less (the exact case W465's ``property or name`` merge hides).
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import og_twitter_card_cli as M  # noqa: E402

CLI = ROOT / "scripts" / "og_twitter_card_cli.py"


# ------------------------------------------------------------------ builders

def page(*tags: str) -> str:
    """A minimal HTML document with ``tags`` inside <head>."""
    return ("<html><head>" + "".join(tags) + "</head><body>x</body></html>")


def audit(*tags: str):
    """Run the page auditor on a synthetic page; return (findings, census)."""
    return M._audit_page("p.html", page(*tags))


def laws(*tags: str):
    return sorted(f["law"] for f in audit(*tags)[0])


def of(law: str, *tags: str):
    return [f for f in audit(*tags)[0] if f["law"] == law]


def write_page(root: Path, name: str, *tags: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(page(*tags), encoding="utf-8")
    return p


GOOD_CARD = ('<meta name="twitter:card" content="summary_large_image">',
             '<meta property="og:image" content="https://j.example/a.png">',
             '<meta property="og:locale" content="en_US">')


def run_cli(args, cwd=None):
    return subprocess.run([sys.executable, str(CLI)] + list(args),
                          capture_output=True, text=True, cwd=cwd)


# ---------------------------------------------------------------- O1 swap

def test_o1_twitter_key_on_property_attribute_fires():
    fs = of("O1", '<meta property="twitter:card" content="summary">')
    assert len(fs) == 1
    assert fs[0]["severity"] == "ERROR"
    assert fs[0]["kind"] == "swapped"
    assert fs[0]["value"] == "twitter:card"
    assert "name=" in fs[0]["detail"]


def test_o1_og_key_on_name_attribute_fires():
    fs = of("O1", '<meta name="og:image" content="https://j.example/a.png">')
    assert [f["value"] for f in fs] == ["og:image"]


def test_o1_both_directions_on_one_page_counted_independently():
    fs = of("O1", '<meta property="twitter:site" content="@jphd">',
            '<meta name="og:title" content="T">')
    assert sorted(f["value"] for f in fs) == ["og:title", "twitter:site"]


def test_o1_correct_pairing_is_silent():
    """The FP class: both namespaces declared, each on its own attribute."""
    assert not of("O1", *GOOD_CARD)


def test_o1_single_tag_with_both_attrs_and_matching_keys_is_silent():
    """``property=og:image name=twitter:image`` is a real dual declaration.

    Each attribute carries a key that belongs to that attribute's namespace,
    so nothing is invisible to any parser: firing here would be a false
    positive against the majority of hand-written card markup.
    """
    assert not of("O1", '<meta property="og:image" name="twitter:image" '
                        'content="https://j.example/a.png">')


def test_o1_correct_half_of_a_two_key_tag_stays_quiet():
    """``property=og:image name=twitter:card`` is a legitimate combined tag:
    each key rides its own namespace's attribute, so nothing is invisible and
    firing would blame markup that renders. The wrong half alone is reported."""
    assert not of("O1", '<meta property="og:image" name="twitter:card" '
                        'content="https://j.example/a.png">')
    fs = of("O1", '<meta property="og:image" name="og:title" content="T">')
    assert [f["value"] for f in fs] == ["og:title"]


def test_o1_census_counts_swapped_tags():
    _, c = audit('<meta property="twitter:card" content="summary">',
                 '<meta name="og:image" content="https://x/y.png">',
                 '<meta name="twitter:title" content="ok">')
    assert c["swapped_namespace_tags"] == 2


def test_o1_blind_spot_card_page_reads_as_cardless():
    """Card ONLY on property= -> pages_with_card 0 plus an O1 finding."""
    fs, c = audit('<meta property="twitter:card" content="summary">',
                  '<meta property="og:image" content="https://x/y.png">')
    assert c["pages_with_card"] == 0
    assert c["pages_with_social"] == 1
    assert [f["value"] for f in fs] == ["twitter:card"]


def test_o1_is_case_insensitive_on_key_and_attribute_value():
    assert not of("O1", '<meta PROPERTY="OG:IMAGE" '
                        'content="https://j.example/a.png">')
    assert len(of("O1", '<meta property="TWITTER:PLAYER" content="https://x">'
                       ' ')) == 1


def test_o1_ignores_non_social_namespaces():
    assert not of("O1", '<meta name="description" content="d">',
                  '<meta property="article:published_time" '
                  'content="2026-01-01">',
                  '<meta name="fb:app_id" content="123">')


def test_o1_line_points_at_the_meta_tag():
    text = ('<html><head>\n'
            '<meta name="og:image" content="https://x/y.png">\n'
            '</head></html>')
    fs, _ = M._audit_page("p.html", text)
    assert [f["location"] for f in fs] == ["p.html:2"]


# ---------------------------------------------------------------- O3 pairs

def test_o3_label_without_data_fires():
    fs = of("O3", '<meta name="twitter:label1" content="Written by">')
    assert len(fs) == 1
    assert fs[0]["kind"] == "orphan_data"
    assert fs[0]["value"] == "twitter:label1"


def test_o3_data_without_label_fires():
    fs = of("O3", '<meta name="twitter:data1" content="Jonathon Henderson">')
    assert fs[0]["kind"] == "orphan_label"
    assert fs[0]["value"] == "twitter:data1"


def test_o3_empty_label_with_populated_data_fires():
    fs = of("O3", '<meta name="twitter:label2" content="   ">',
            '<meta name="twitter:data2" content="Defect rate: 1.1%">')
    assert [f["kind"] for f in fs] == ["orphan_label"]


def test_o3_complete_pair_is_silent():
    assert not of("O3", '<meta name="twitter:label1" content="Written by">',
                  '<meta name="twitter:data1" content="Jonathon Henderson">')


def test_o3_both_halves_absent_fires_nothing_for_that_slot():
    """An empty label AND no data: nothing renders either way. W293 owns
    emptiness; pairing is not the failure mode, so O5/O3 stay quiet."""
    assert not of("O3", '<meta name="twitter:label1" content="">')


def test_o3_three_complete_slots_silent_and_counted():
    tags = []
    for n in (0, 1, 2):
        tags += [f'<meta name="twitter:label{n}" content="L{n}">',
                 f'<meta name="twitter:data{n}" content="D{n}">']
    fs, c = audit(*tags)
    assert not of("O3", *tags)
    assert c["label_pair_slots"] == 3


def test_o3_reports_once_per_slot_not_per_tag():
    fs = of("O3", '<meta name="twitter:label1" content="L">',
            '<meta name="twitter:label1" content="again">')
    assert len(fs) == 1


# ------------------------------------------------------- O4 numeric typing

def test_o4_unit_suffix_fires():
    fs = of("O4", '<meta property="og:image:width" content="1200px">')
    assert len(fs) == 1
    assert fs[0]["kind"] == "has a unit suffix"


def test_o4_zero_and_negative_fire():
    assert of("O4", '<meta property="og:image:height" content="0">')[0]["kind"] \
        == "zero or negative"
    assert of("O4", '<meta name="twitter:player:width" '
                    'content="-4">')[0]["kind"] == "zero or negative"


def test_o4_empty_fires_as_empty():
    assert of("O4", '<meta property="og:image:width" content="">')[0][
        "kind"] == "empty/whitespace-only"


def test_o4_decimal_duration_fires():
    fs = of("O4", '<meta property="og:video:duration" content="2.5">')
    assert "not an integer" in fs[0]["kind"]


def test_o4_non_numeric_fires():
    assert of("O4", '<meta property="og:audio:duration" content="two">')[0][
        "kind"] == "not a bare integer"


def test_o4_valid_uint_silent_for_every_watchlist_key():
    tags = [f'<meta {"name" if k.startswith("twitter:") else "property"}'
            f'="{k}" content="640">' for k in M.NUMERIC_HINTS]
    assert not of("O4", *tags)


def test_o4_namespace_gate_prevents_double_reporting():
    """A hint that is ALSO on the wrong attribute is an O1 problem: reading it
    as a number would double-count one defect and invent a second law."""
    fs4 = of("O4", '<meta name="og:image:width" content="1200px">')
    fs1 = of("O1", '<meta name="og:image:width" content="1200px">')
    assert not fs4
    assert len(fs1) == 1


def test_o4_census_counts_checked_and_bad():
    _, c = audit('<meta property="og:image:width" content="1200">',
                 '<meta property="og:image:height" content="1200px">',
                 '<meta name="twitter:player:width" content="720">')
    assert (c["numeric_hints_checked"], c["numeric_hints_bad"]) == (3, 1)


def test_o4_eight_digit_cap_is_valid_but_nine_is_not():
    assert not of("O4", '<meta property="og:image:width" content="1234567">')
    assert of("O4", '<meta property="og:image:width" content="12345678">')


# ---------------------------------------------------- O5 dangling hints

def test_o5_video_hint_without_anchor_fires():
    fs = of("O5", '<meta property="og:video:height" content="720">')
    assert fs[0]["kind"] == "no_anchor"
    assert fs[0]["severity"] == "ADVISORY"


def test_o5_audio_duration_without_anchor_fires():
    assert len(of("O5", '<meta property="og:audio:duration" content="300">')) == 1


def test_o5_anchored_family_is_silent():
    assert not of("O5", '<meta property="og:video" content="https://x/v.mp4">',
                  '<meta property="og:video:width" content="1280">',
                  '<meta property="og:video:type" content="video/mp4">')


def test_o5_empty_anchor_still_counts_as_dangling():
    assert of("O5", '<meta property="og:video" content="">',
              '<meta property="og:video:type" content="video/mp4">')


def test_o5_image_family_belongs_to_w326_not_here():
    """The carve: dangling og:image:* is W326's E2. Re-claiming it would make
    two tools blame one defect."""
    assert not of("O5", '<meta property="og:image:width" content="1200">')


def test_o5_census_counts_every_dangling_member():
    """Two dangling members of an unanchored family are two hints, and O4
    firing on the bad ``width="0"`` is a distinct defect (value typing) from
    O5's (no anchor) — both are reported for that one tag."""
    fs, c = audit('<meta property="og:video:type" content="video/mp4">',
                  '<meta property="og:video:width" content="0">')
    assert c["dangling_media_hints"] == 2
    assert sorted(f["law"] for f in fs) == ["O4", "O5", "O5"]
    assert [f["kind"] for f in fs if f["law"] == "O4"] == ["zero or negative"]


def test_o5_members_listed_in_families_cannot_be_anchors():
    """og:video:type is a member; declaring og:video:type alone must not
    satisfy the anchor requirement for og:video:duration."""
    assert len(of("O5", '<meta property="og:video:type" content="video/mp4">',
                  '<meta property="og:video:duration" content="90">')) == 2


# ------------------------------------------------------------ O6 locale

def test_o6_hyphen_locale_is_advisory_not_error():
    fs = of("O6", '<meta property="og:locale" content="en-US">')
    assert fs[0]["kind"] == "hyphen_delimiter"
    assert fs[0]["severity"] == "ADVISORY"


def test_o6_underscore_locale_is_silent():
    assert not of("O6", '<meta property="og:locale" content="en_US">')


def test_o6_bare_language_is_valid():
    assert not of("O6", '<meta property="og:locale" content="en">')


def test_o6_script_subtag_is_malformed():
    """Not a territory code. ogp.me wants language_TERRITORY, and emitting a
    script subtag as the region is a filed real-world bug (ether/etherpad
    #8771, ``zh-hans`` -> ``zh_HANS``; mehdilaruelle hugo PR #494), so it is
    flagged rather than waved through as BCP-47-shaped."""
    assert of("O6", '<meta property="og:locale" content="zh_Hans">')[0][
        "kind"] == "malformed"


def test_o6_two_letter_language_and_iso3166_territory_are_valid():
    assert not of("O6", '<meta property="og:locale" content="zh_CN">',
                  '<meta property="og:locale" content="pt_BR">')


def test_o6_garbage_locale_is_malformed():
    assert of("O6", '<meta property="og:locale" content="English_USA">')[0][
        "kind"] == "malformed"


def test_o6_alternate_locale_checked_too():
    fs = of("O6", '<meta property="og:locale" content="en_US">',
            '<meta property="og:locale:alternate" content="en-GB">')
    assert len(fs) == 1 and fs[0]["kind"] == "hyphen_delimiter"


def test_o6_locale_census_counts_declared_pages():
    _, c = audit('<meta property="og:locale" content="">')
    assert c["locale_declared_pages"] == 1


# ------------------------------------------------------------- sitename

def test_sitename_and_video_census_flags():
    _, c = audit('<meta property="og:site_name" content="Jonathon Henderson">',
                 '<meta property="og:video" content="https://x/v.mp4">')
    assert c["sitename_declared_pages"] == 1
    assert c["og_video_pages"] == 1


def test_sitename_via_wrong_attribute_does_not_count():
    """A name-carried og:site_name is invisible to OG parsers, so it must not
    be tallied as declared (and O1 fires)."""
    _, c = audit('<meta name="og:site_name" content="JH">')
    assert c["sitename_declared_pages"] == 0
    assert len(of("O1", '<meta name="og:site_name" content="JH">')) == 1


# ------------------------------------------------------------ clean tree

def test_fully_correct_page_produces_no_findings():
    fs, c = audit(*GOOD_CARD,
                  '<meta name="twitter:title" content="Eval Lead">',
                  '<meta name="twitter:label1" content="Written by">',
                  '<meta name="twitter:data1" content="Jonathon Henderson">',
                  '<meta property="og:image:width" content="1200">',
                  '<meta property="og:image:height" content="627">')
    assert fs == []
    assert (c["pages_with_social"], c["pages_with_card"]) == (1, 1)


def test_entities_in_content_are_unescaped_before_typing():
    assert not of("O4", '<meta property="og:image:width" content="&#54;0">')


def test_non_meta_tags_are_ignored():
    assert laws('<link rel="canonical" href="https://x/">',
                '<meta charset="utf-8">') == []


# ------------------------------------------------------------ CLI contract

def test_rc_zero_on_clean_tree(tmp_path):
    write_page(tmp_path, "ok.html", *GOOD_CARD)
    r = run_cli(["--root", str(tmp_path)])
    assert r.returncode == 0, r.stderr
    assert "errors=0" in r.stderr


def test_rc_one_on_error_findings(tmp_path):
    write_page(tmp_path, "bad.html",
               '<meta property="twitter:card" content="summary">')
    assert run_cli(["--root", str(tmp_path)]).returncode == 1


def test_advisory_alone_leaves_rc_zero(tmp_path):
    write_page(tmp_path, "loc.html", '<meta property="og:locale" content="en-GB">')
    assert run_cli(["--root", str(tmp_path)]).returncode == 0
    assert "advisories=1" in run_cli(["--root", str(tmp_path)]).stderr


def test_strict_promotes_advisories_to_failure(tmp_path):
    write_page(tmp_path, "loc.html", '<meta property="og:locale" content="en-GB">')
    assert run_cli(["--root", str(tmp_path), "--strict"]).returncode == 1


def test_allow_suppresses_by_law_and_is_counted(tmp_path):
    write_page(tmp_path, "mixed.html",
               '<meta property="twitter:card" content="summary">',
               '<meta property="og:locale" content="en-GB">')
    r = run_cli(["--root", str(tmp_path), "--json", "--allow", r"^O1\|"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    assert payload["counts"]["allowed_away"] == 1
    assert [f["law"] for f in payload["findings"]] == ["O6"]


def test_allow_can_target_location_and_value(tmp_path):
    write_page(tmp_path, "nested/bad.html",
               '<meta property="og:image:width" content="1200px">')
    assert run_cli(["--root", str(tmp_path),
                    "--allow", "nested/bad.*1200px"]).returncode == 0
    assert run_cli(["--root", str(tmp_path),
                    "--allow", "other/bad"]).returncode == 1


def test_bad_allow_regex_is_input_law(tmp_path):
    write_page(tmp_path, "ok.html", *GOOD_CARD)
    r = run_cli(["--root", str(tmp_path), "--allow", "("])
    assert r.returncode == 2
    assert "bad --allow regex" in r.stderr


def test_missing_root_is_input_law(tmp_path):
    r = run_cli(["--root", str(tmp_path / "nope")])
    assert r.returncode == 2
    assert "not a directory" in r.stderr


def test_multiple_roots_deduplicate_by_relative_path(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        write_page(d, "index.html", '<meta property="og:locale" content="en-GB">')
    r = run_cli(["--root", str(a), "--root", str(b), "--json"])
    payload = json.loads(r.stdout)
    assert payload["census"]["pages"] == 1
    assert payload["census"]["locale_declared_pages"] == 1


def test_findings_are_sorted_by_location(tmp_path):
    write_page(tmp_path, "z.html", '<meta name="og:title" content="T">')
    write_page(tmp_path, "a.html", '<meta name="og:image" content="x">')
    payload = json.loads(run_cli(["--root", str(tmp_path), "--json"]).stdout)
    locs = [f["location"] for f in payload["findings"]]
    assert locs == sorted(locs)
    assert locs[0].startswith("a.html")


def test_json_out_and_md_out_are_written(tmp_path):
    root = tmp_path / "src"
    write_page(root, "bad.html", '<meta property="twitter:site" content="nope">')
    jo, mo = tmp_path / "out.json", tmp_path / "out.md"
    r = run_cli(["--root", str(root), "--json-out", str(jo),
                 "--md-out", str(mo)])
    assert r.returncode == 1 and not r.stdout
    payload = json.loads(jo.read_text())
    assert payload["schema"] == M.SCHEMA
    assert payload["findings"][0]["law"] == "O1"
    assert "declaration-truth audit" in mo.read_text()


def test_census_keys_are_stable_and_complete(tmp_path):
    write_page(tmp_path, "ok.html", *GOOD_CARD)
    payload = json.loads(run_cli(["--root", str(tmp_path), "--json"]).stdout)
    assert tuple(payload["census"]) == tuple(sorted(M.CENSUS_KEYS))


def test_default_root_is_site_when_present(tmp_path):
    write_page(tmp_path / "site", "s.html",
               '<meta property="twitter:card" content="summary">')
    r = run_cli(["--json"], cwd=tmp_path)
    assert r.returncode == 1
    assert json.loads(r.stdout)["roots"] == ["site"]


def test_output_is_deterministic(tmp_path):
    root = tmp_path / "src"
    write_page(root, "b1.html", '<meta property="twitter:card" content="s">',
               '<meta property="og:locale" content="en-GB">')
    write_page(root, "b2.html", '<meta name="twitter:label1" content="L">',
               '<meta property="og:audio:duration" content="1.5">')
    a = run_cli(["--root", str(root)])
    b = run_cli(["--root", str(root)])
    assert a.stdout == b.stdout and a.stderr == b.stderr
    assert "errors=3" in a.stderr and "advisories=2" in a.stderr


def test_unreadable_page_is_input_law(tmp_path):
    p = write_page(tmp_path, "x.html", *GOOD_CARD)
    p.unlink()
    p.mkdir()  # a directory named x.html: read_text raises IsADirectoryError
    r = run_cli(["--root", str(tmp_path)])
    assert r.returncode == 2
    assert "cannot read" in r.stderr


def test_law_names_and_severities_are_declared():
    assert set(M.ERROR_LAWS) == {"O1", "O3", "O4"}
    assert set(M.ADVISORY_LAWS) == {"O5", "O6"}
    assert set(M.LAW_TEXT) == set(M.ERROR_LAWS) | set(M.ADVISORY_LAWS)
    assert "O2" not in M.LAW_TEXT  # card-token registry belongs to W343
