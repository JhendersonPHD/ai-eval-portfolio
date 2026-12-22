"""Wave 329 pins — scripts/check_benchmark_citation_coverage.py (MD->MD).

19 pins / 20 tests: claim + citation extraction laws, coverage window,
fixture good/bad behavior, fail-closed findings, determinism, MD surface,
CLI rc law, and dogfood parity against the real case-studies/ corpus.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "bcc_w329", ROOT / "scripts" / "check_benchmark_citation_coverage.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bcc = _load()
GOOD = ROOT / "fixtures" / "citation_cov" / "good"
BAD = ROOT / "fixtures" / "citation_cov" / "bad"
CASE_STUDIES = ROOT / "case-studies"


def _payload(root, window=3):
    return bcc.build_payload(root, window)


def _row(payload, name):
    for f in payload["files"]:
        if Path(f["path"]).name == name:
            return f
    raise AssertionError("missing file row: " + name)


# --- pin 1: schema + default root law -----------------------------------
def test_schema_and_default_root():
    assert bcc.SCHEMA == "l3-portfolio/benchmark-citation-coverage/v1"
    assert bcc.DEFAULT_ROOT == CASE_STUDIES
    assert CASE_STUDIES.is_dir()
    assert len(list(CASE_STUDIES.glob("*.md"))) >= 30


# --- pin 2: claim law — exact kinds/texts --------------------------------
def test_claim_extraction_exact():
    claims = bcc.extract_claims(
        "FPR 91.7% recall 40/40 speedup 19.5× and 29x precision 0.7843.")
    got = [(c["kind"], c["text"]) for c in claims]
    assert ("pct", "91.7%") in got
    assert ("fraction", "40/40") in got
    assert ("multiplier", "19.5×") in got
    assert ("multiplier", "29x") in got
    assert ("decimal", "0.7843") in got
    assert len(claims) == 5, got


# --- pin 3: claim law — documented exclusions ----------------------------
def test_claim_exclusions_bare_int_one_decimal_dates():
    assert bcc.extract_claims("64 items on 2026-12-19 scoring 1.0 AUC.") == []


# --- pin 4: span dedup — richer match wins --------------------------------
def test_claim_dedup_pct_wins_over_decimal():
    claims = bcc.extract_claims("score 91.75% only")
    assert len(claims) == 1
    assert claims[0]["kind"] == "pct" and claims[0]["text"] == "91.75%"


# --- pin 5: link extraction laws ------------------------------------------
def test_link_extraction_styles_and_dedup():
    links = bcc.extract_links(
        '[a](b.json "title") and https://ex.com/x. trailing, plus '
        "[c](https://ex.com/y)")
    targets = sorted(l["target"] for l in links)
    assert targets == ["b.json", "https://ex.com/x", "https://ex.com/y"]
    assert {l["style"] for l in links if l["target"] == "https://ex.com/y"} \
        == {"markdown"}  # bare-URL regex must not double-count inside []()


# --- pin 6: classification law --------------------------------------------
def test_target_classification():
    assert bcc._classify("#frag") == "anchor"
    assert bcc._classify("https://ex.com") == "external"
    assert bcc._classify("http://ex.com") == "external"
    assert bcc._classify("../runs/x/results.json") == "internal"


# --- pin 7: coverage window law (tmp fixture, real asserts) ----------------
def test_coverage_window_law(tmp_path):
    d = tmp_path / "cs"
    d.mkdir()
    (d / "a.md").write_text("claim 0.7843 here\n\n\nsee [s](x.json)\n",
                            encoding="utf-8")
    (d / "x.json").write_text("{}", encoding="utf-8")
    p3 = bcc.audit_file(d / "a.md", d, 3)   # |4-1| = 3 -> covered
    p0 = bcc.audit_file(d / "a.md", d, 0)   # same-line only -> uncovered
    assert p3["covered"] == 1 and p3["coverage_pct"] == 100.0
    assert p0["covered"] == 0 and p0["coverage_pct"] == 0.0


# --- pin 8: good fixture — rc 0, clean, 100% coverage ----------------------
def test_good_fixture_clean_full_coverage():
    p = _payload(GOOD)
    assert p["clean"] is True
    assert p["findings"] == []
    row = _row(p, "good.md")
    assert row["claims"] == 4  # 0.7843, 40/40, 0%, 19.5× (URL version-suffix excluded)
    assert row["covered"] == 4
    assert row["coverage_pct"] == 100.0
    assert row["internal_links"] == 2
    assert row["external_links"] == 1
    assert row["anchor_links"] == 1
    assert row["artifact_path"] == "target-results.json"
    assert row["broken_internal"] == []


# --- pin 9: window 0 degrades coverage deterministically -------------------
def test_window_zero_coverage_law():
    p = _payload(GOOD, 0)
    row = _row(p, "good.md")
    # only same-line citations count: the L13 pair (0% + 19.5×) = 2/4
    assert row["coverage_pct"] == 50.0
    assert p["clean"] is True  # findings are window-independent


# --- pin 10: bad fixture — rc 2, exactly 4 findings, one per kind ----------
def test_bad_fixture_four_findings_one_per_kind():
    p = _payload(BAD)
    assert p["clean"] is False
    kinds = sorted(f["kind"] for f in p["findings"])
    assert kinds == ["artifact_path_missing", "broken_internal_link",
                     "no_citations", "zero_claims"]
    for name in ("no-citations.md", "broken-link.md", "zero-claims.md",
                 "stale-artifact.md"):
        assert len(_row(p, name)["findings"]) == 1


# --- pin 11: broken internal resolution is file-dir relative ---------------
def test_broken_internal_relative_resolution():
    p = _payload(BAD)
    row = _row(p, "broken-link.md")
    assert row["broken_internal"] == ["missing-target.json"]
    assert row["covered"] == row["claims"]  # the broken link still cites


# --- pin 12: artifact_path_missing finding + captured path ------------------
def test_artifact_findings():
    p = _payload(BAD)
    row = _row(p, "stale-artifact.md")
    assert row["artifact_path"] == "runs/ghost-run/"
    assert [f["kind"] for f in row["findings"]] == ["artifact_path_missing"]


# --- pin 13: root_missing fail-closed --------------------------------------
def test_root_missing():
    p = _payload(GOOD.parent / "no-such-dir")
    assert p["clean"] is False
    assert [f["kind"] for f in p["findings"]] == ["root_missing"]
    assert p["files"] == []


# --- pin 14: determinism — byte-identical payloads, sorted findings --------
def test_determinism():
    a = json.dumps(_payload(BAD), indent=2, sort_keys=False)
    b = json.dumps(_payload(BAD), indent=2, sort_keys=False)
    assert a == b
    f = _payload(BAD)["findings"]
    assert f == sorted(f, key=lambda x: (x["kind"], x["file"], x["line"]))


# --- pin 15: coverage invariant on dogfood ---------------------------------
def test_dogfood_invariants():
    p = _payload(CASE_STUDIES)
    for row in p["files"]:
        assert row["covered"] <= row["claims"]
        if row["claims"]:
            assert row["coverage_pct"] == round(
                100.0 * row["covered"] / row["claims"], 6)
    s = p["summary"]
    assert s["claim_count"] > 0 and s["citation_count"] > 0
    assert s["file_count"] == len(list(CASE_STUDIES.glob("*.md")))


# --- pin 16: dogfood reports on disk ---------------------------------------
def test_dogfood_reports_exist_and_parity():
    md = (ROOT / "reports" / "benchmark-citation-coverage.md").read_text()
    payload = json.loads(
        (ROOT / "reports" / "benchmark-citation-coverage.json").read_text())
    assert payload["schema"] == bcc.SCHEMA
    assert payload["summary"]["file_count"] == \
        len(list(CASE_STUDIES.glob("*.md")))
    assert payload["clean"] == (payload["findings"] == [])
    row33 = next(f for f in payload["files"]
                 if "case-study-33" in f["path"])
    assert row33["claims"] > 0 and row33["citations"] > 0
    assert "# Benchmark citation coverage" in md


# --- pin 17: MD surface law --------------------------------------------------
def test_render_md_surface():
    good_md = bcc.render_md(_payload(GOOD))
    assert "CLEAN" in good_md
    assert "| file | claims | citations | covered | cov% |" in good_md
    assert "## Per-file coverage table" in good_md
    bad_md = bcc.render_md(_payload(BAD))
    assert "- **no_citations** @ no-citations.md:" in bad_md
    assert "- **zero_claims** @ zero-claims.md:" in bad_md


# --- pin 18: CLI rc law + file outputs ---------------------------------------
def test_cli_rc_and_outputs(tmp_path):
    md_out = tmp_path / "cov.md"
    json_out = tmp_path / "cov.json"
    rc_good = bcc.main(["--root", str(GOOD), "--md", str(md_out),
                        "--json", str(json_out)])
    assert rc_good == 0
    assert "CLEAN" in md_out.read_text()
    assert json.loads(json_out.read_text())["schema"] == bcc.SCHEMA
    rc_bad = bcc.main(["--root", str(BAD), "--md", str(tmp_path / "b.md")])
    assert rc_bad == 2


# --- pin 19: CLI window flag end-to-end --------------------------------------
def test_cli_window_flag(tmp_path):
    out = tmp_path / "w.md"
    rc = bcc.main(["--root", str(GOOD), "--citation-window", "0",
                   "--md", str(out)])
    assert rc == 0
    assert "50.00" in out.read_text()  # 2/4 covered at window 0 (L13 pair)


# --- pin 20: URL version-suffix exclusion law (organic, \b-driven) ----------
def test_url_numeric_claim_version_suffix_law():
    # "2608.22322v3": the trailing 'v' breaks the decimal \b boundary, so
    # version-suffixed URL numbers are EXCLUDED; a bare decimal counts.
    assert bcc.extract_claims(
        "Source: https://arxiv.org/html/2608.22322v3") == []
    assert any(c["kind"] == "decimal" and c["text"] == "2608.22322"
               for c in bcc.extract_claims("bare 2608.22322 number"))
