"""Wave 209 pins — tools/check_csp_hardening.py (CSP hardening scorer).

44 targeted pins: parsing, F1-F4 laws, A1/A2 advisories, score math,
grade bands, rc family, structural errors, schema, Markdown renderability,
determinism, --root discovery, --out sidecar, --quiet.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))

import check_csp_hardening as csp  # noqa: E402

HARDENED_FIX = HERE / "tools" / "feed_csp_hardened_example.txt"
LOOSE_FIX = HERE / "tools" / "feed_csp_loose_example.txt"

F1, F2, F3, F4 = csp.F1, csp.F2, csp.F3, csp.F4
A1, A2 = csp.A1, csp.A2

CLEAN = ("default-src 'self'; script-src 'self'; style-src 'self'; "
         "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; "
         "object-src 'none'")
LOOSE = ("default-src *; script-src * 'unsafe-inline' 'unsafe-eval' https:; "
         "style-src * 'unsafe-inline'; img-src * data: *.assets.example.com; "
         "connect-src 'self' https://api.example.com")


def write_policy(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def audit_text(tmp_path, name, text):
    return csp.audit([write_policy(tmp_path, name, text)])


def laws_of(env, law, source=None):
    pool = env["findings"] + env["advisories"] if source == "all" \
        else env["findings"]
    return [f for f in pool if f["law"] == law]


# ---------- fixture smoke ----------

def test_hardened_fixture_clean(tmp_path):
    env = csp.audit([str(HARDENED_FIX)])
    f = env["files"][0]
    assert f["score"] == 100 and f["grade"] == "A"
    assert env["counts"]["findings"] == 0
    assert env["counts"]["advisories"] == 0


def test_hardened_fixture_directives():
    env = csp.audit([str(HARDENED_FIX)])
    names = env["files"][0]["directive_names"]
    assert "frame-ancestors" in names and "object-src" in names
    assert names == sorted(names) and len(names) == len(set(names))
    assert env["files"][0]["counts"]["directives"] == 9


def test_loose_fixture_counts(tmp_path):
    env = csp.audit([str(LOOSE_FIX)])
    assert len(laws_of(env, F1)) == 1
    assert len(laws_of(env, F2)) == 1
    assert len(laws_of(env, F3)) == 1
    assert len(laws_of(env, F4)) == 1
    assert len(laws_of(env, A1, "all")) == 0  # default-src present
    assert len(laws_of(env, A2, "all")) == 1


def test_loose_fixture_score(tmp_path):
    env = csp.audit([str(LOOSE_FIX)])
    f = env["files"][0]
    assert f["score"] == 20 and f["grade"] == "D"  # 100-20-20-15-25


def test_combined_counts(tmp_path):
    rc = csp.main([str(HARDENED_FIX), str(LOOSE_FIX), "--quiet"])
    assert rc == 2
    env = csp.audit([str(HARDENED_FIX), str(LOOSE_FIX)])
    assert env["counts"] == {"files": 2, "policies": 2,
                             "findings": 4, "advisories": 1}


def test_score_summary(tmp_path):
    env = csp.audit([str(HARDENED_FIX), str(LOOSE_FIX)])
    assert env["score_summary"] == {"min": 20, "max": 100, "mean": 60.0}


# ---------- parsing ----------

def test_parse_splits_on_semicolons(tmp_path):
    d = csp.parse_policy("default-src 'self'; script-src 'self'")
    assert [name for name, _ in d] == ["default-src", "script-src"]
    assert d[0][1] == ["'self'".strip("'")]


def test_parse_strips_one_quote_layer(tmp_path):
    d = csp.parse_policy("script-src 'unsafe-inline'")
    assert d[0][1] == ["unsafe-inline"]


def test_parse_lowercases_directive_name(tmp_path):
    d = csp.parse_policy("DEFAULT-SRC 'self'")
    assert d[0][0] == "default-src"


def test_parse_skips_blank_chunks(tmp_path):
    d = csp.parse_policy("default-src 'self'; ; script-src 'self';")
    assert [name for name, _ in d] == ["default-src", "script-src"]


# ---------- F1 unsafe-inline ----------

def test_f1_detected_with_directive_attribution(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    f1 = laws_of(env, F1)[0]
    assert sorted(f1["directives"]) == ["script-src", "style-src"]
    assert "script-src" in f1["detail"]


def test_f1_keyword_case_insensitive(tmp_path):
    env = audit_text(tmp_path, "p.txt",
                     "default-src 'self'; style-src 'Unsafe-Inline'; "
                     "frame-ancestors 'none'")
    assert len(laws_of(env, F1)) == 1


def test_f1_no_false_positive_on_self(tmp_path):
    env = audit_text(tmp_path, "p.txt", CLEAN)
    assert len(laws_of(env, F1)) == 0


# ---------- F2 unsafe-eval ----------

def test_f2_detected(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    assert laws_of(env, F2)[0]["directives"] == ["script-src"]


def test_f2_absent_clean(tmp_path):
    env = audit_text(tmp_path, "p.txt", CLEAN)
    assert len(laws_of(env, F2)) == 0


# ---------- F3 wildcards ----------

def test_f3_bare_star_detected(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    f3 = laws_of(env, F3)[0]
    assert sorted(f3["directives"]) == [
        "default-src", "img-src", "script-src", "style-src"]


def test_f3_subdomain_wildcard_is_advisory_not_finding(tmp_path):
    env = audit_text(tmp_path, "p.txt",
                     "default-src 'self'; img-src 'self' *.cdn.example.com; "
                     "frame-ancestors 'none'")
    assert len(laws_of(env, F3)) == 0
    assert len(laws_of(env, A2, "all")) == 1


def test_f3_scheme_wildcard_no_finding(tmp_path):
    env = audit_text(tmp_path, "p.txt",
                     "default-src 'self'; script-src https: 'self'; "
                     "frame-ancestors 'none'")
    assert len(laws_of(env, F3)) == 0


# ---------- F4 frame-ancestors ----------

def test_f4_missing_detected(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    f4 = laws_of(env, F4)[0]
    assert f4["directives"] == []
    assert "frame-ancestors" in f4["detail"]


def test_f4_none_passes(tmp_path):
    env = audit_text(tmp_path, "p.txt", CLEAN)
    assert len(laws_of(env, F4)) == 0


def test_f4_star_is_f3_not_f4(tmp_path):
    env = audit_text(tmp_path, "p.txt",
                     "default-src 'self'; frame-ancestors *")
    assert len(laws_of(env, F4)) == 0
    assert len(laws_of(env, F3)) == 1


# ---------- advisories ----------

def test_a1_missing_default_src(tmp_path):
    env = audit_text(tmp_path, "p.txt",
                     "script-src 'self'; style-src 'self'; "
                     "frame-ancestors 'none'")
    assert len(laws_of(env, A1, "all")) == 1


def test_a2_directive_attribution(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    a2 = laws_of(env, A2, "all")[0]
    assert a2["directives"] == ["img-src"]


# ---------- score + grades ----------

def test_score_deduction_math(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    assert csp.score_of([F1, F2, F3, F4]) == 20
    assert env["files"][0]["score"] == 20


def test_score_floor_zero(tmp_path):
    assert csp.score_of([F1, F1, F1, F1, F1]) == 0


@pytest.mark.parametrize("score,want", [
    (100, "A"), (90, "A"), (89, "B"), (75, "B"), (74, "C"), (50, "C"),
    (49, "D"), (20, "D"), (0, "D"),
])
def test_grade_bands(score, want):
    assert csp.grade(score) == want


# ---------- rc family + structural ----------

def test_rc_clean(tmp_path):
    assert csp.main([write_policy(tmp_path, "p.txt", CLEAN),
                     "--quiet"]) == 0


def test_rc_advisories_alone_do_not_move_rc(tmp_path):
    policy = ("script-src 'self'; style-src 'self'; "
              "frame-ancestors 'none'")  # A1 only
    assert csp.main([write_policy(tmp_path, "p.txt", policy),
                     "--quiet"]) == 0


def test_rc_structural_error(tmp_path):
    assert csp.main([write_policy(tmp_path, "p.txt", "   ;  ; "),
                     "--quiet"]) == 1


def test_structural_beats_findings(tmp_path):
    ok = write_policy(tmp_path, "a.txt", LOOSE)
    bad = write_policy(tmp_path, "b.txt", "")
    assert csp.main([ok, bad, "--quiet"]) == 1
    env = csp.audit([ok, bad])
    assert env["files"][1]["status"] == "structural_error"


def test_empty_file_structural_error(tmp_path):
    with pytest.raises(csp.CspError):
        csp.check_policy("")


# ---------- schema / renderability ----------

def test_schema_and_tool_constants():
    assert csp.SCHEMA == "l3-portfolio/csp-hardening-score/v1"
    assert csp.TOOL_NAME == "tools/check_csp_hardening.py"


def test_json_has_required_keys(tmp_path):
    env = csp.audit([str(LOOSE_FIX)])
    for key in ("schema", "tool", "counts", "score_summary", "files",
                "findings", "advisories"):
        assert key in env


def test_finding_carries_path(tmp_path):
    env = audit_text(tmp_path, "p.txt", LOOSE)
    assert all("path" in f for f in env["findings"])


def test_md_renderability(tmp_path):
    env = csp.audit([str(HARDENED_FIX), str(LOOSE_FIX)])
    md = csp.render_markdown(env)
    for needle in ("## Score table", F1, F2, F3, F4, A2,
                   "Score range", "hardened_example.txt",
                   "loose_example.txt"):
        assert needle in md


def test_md_structural_row(tmp_path):
    env = csp.audit([str(HARDENED_FIX), write_policy(tmp_path, "b.txt", "")])
    md = csp.render_markdown(env)
    assert "structural error" in md


def test_json_sidecar_and_quiet(tmp_path):
    out = tmp_path / "rep" / "csp.md"
    rc = csp.main([str(LOOSE_FIX), "--out", str(out), "--json", "--quiet"])
    assert rc == 2
    assert out.exists()
    sidecar = out.with_suffix(".json")
    assert sidecar.exists()
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    assert data["schema"] == csp.SCHEMA


def test_determinism(tmp_path):
    a = csp.audit([str(HARDENED_FIX), str(LOOSE_FIX)])
    b = csp.audit([str(HARDENED_FIX), str(LOOSE_FIX)])
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_root_discovery_txt_only(tmp_path):
    (tmp_path / "b.txt").write_text(CLEAN, encoding="utf-8")
    (tmp_path / "a.txt").write_text(LOOSE, encoding="utf-8")
    (tmp_path / "ignore.md").write_text("x", encoding="utf-8")
    (tmp_path / "ignore.xml").write_text("<x/>", encoding="utf-8")
    env = csp.audit(sorted(str(p) for p in tmp_path.glob("*.txt")))
    assert env["counts"]["files"] == 2
    assert env["files"][0]["path"].endswith("a.txt")


def test_title_flag(tmp_path, capsys):
    rc = csp.main([str(LOOSE_FIX), "--title", "My CSP audit", "--md"])
    out = capsys.readouterr().out
    assert rc == 2 and "# My CSP audit" in out