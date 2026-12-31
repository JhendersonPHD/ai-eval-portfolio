"""Offline pytest for port_ldjson_required_cli (W452). Exactly 5 tests.

Runs the CLI in-process (main() + captured stdout); fixtures are the
committed scripts/fixtures/port_ldjson_required_cli/*.html files. No
network, no wall clock, no writes outside tmp_path.
"""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path


import port_ldjson_required_cli as cli

FIX = Path(__file__).resolve().parent / "fixtures" / "port_ldjson_required_cli"


def invoke(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(argv)
    return rc, buf.getvalue()


def test_clean_fixture_exit_zero():
    rc, out = invoke(["--page", str(FIX / "01-clean.html")])
    payload = json.loads(out)
    assert rc == 0 and payload["verdict"] == "clean"
    assert payload["counts"]["errors"] == 0
    # deep walk reaches nodes W346's block-root walker never sees
    assert payload["census"]["nodes_total"] >= 6
    assert payload["census"]["types"]["VideoObject"] == 1


def test_syntax_laws_detect_trailing_comma_and_nan():
    rc, out = invoke(["--root", str(FIX)])
    s1 = [r for r in json.loads(out)["rows"]
          if r["law"] == "S1" and r["file"] == "02-syntax.html"]
    assert rc == 1 and len(s1) == 2
    causes = {r["cause"] for r in s1}
    assert {"trailing_comma_or_key", "non_rfc_constant"} <= causes
    bad = next(r for r in s1 if r["cause"] == "non_rfc_constant")
    assert bad["error_line"] >= bad["line"] and bad["error_col"] >= 1


def test_type_laws_s2_s3_and_reference_stub_exemption():
    rc, out = invoke(["--page", str(FIX / "03-types.html")])
    rows = json.loads(out)["rows"]
    laws = {(r["law"], r["path"]) for r in rows}
    assert ("S2", "$.about") in laws          # node-like dict, no @type
    assert ("S3", "$.publisher") in laws      # @type: 42 is no type
    assert not any("$" in p and ".citation" in p for _, p in laws)
    assert rc == 1


def test_substitution_and_video_gaps_w259_cannot_see():
    rc, out = invoke(["--page", str(FIX / "04-carriers.html")])
    payload = json.loads(out)
    rows = payload["rows"]
    by = {(r["law"], r["path"]) for r in rows}
    assert by == {("S4", "$.about"), ("S4", "$.mainEntity"),
                  ("S4", "$.publication"), ("S5", "$.mainEntity"),
                  ("A1", "$.author")}
    # W259 WAVE-451 finding set on this same page: Person+BlogPosting only.
    # The VideoObject substitution row is the class it structurally misses.
    video = next(r for r in rows if r["path"] == "$.mainEntity"
                 and r["law"] == "S4")
    assert "substitution" in video["detail"]
    assert payload["counts"]["advisories"] == 1


def test_strict_and_input_laws(tmp_path):
    # only an advisory -> rc 0 unless --strict
    adv = tmp_path / "adv.html"
    adv.write_text('<!doctype html><html><body>'
                   '<script type="application/ld+json">'
                   '{"@context":"https://schema.org","@type":"Person",'
                   '"name":42}</script></body></html>', encoding="utf-8")
    assert invoke(["--page", str(adv)])[0] == 0
    assert invoke(["--page", str(adv), "--strict"])[0] == 1
    # input laws -> rc 2
    assert invoke([])[0] == 2
    assert invoke(["--root", str(tmp_path / "nope")])[0] == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert invoke(["--root", str(empty)])[0] == 2
    assert invoke(["--page", str(tmp_path / "missing.html")])[0] == 2
