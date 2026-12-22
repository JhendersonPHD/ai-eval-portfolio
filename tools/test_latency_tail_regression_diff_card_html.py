#!/usr/bin/env python3
"""test_latency_tail_regression_diff_card_html.py — battery + pytest suite.

Standalone:  python3 tools/test_latency_tail_regression_diff_card_html.py
Pytest:      python3 -m pytest tools/test_latency_tail_regression_diff_card_html.py -q

Pins the wave-261 laws of the tool-latency tail-regression diff card CLI:
exact-Fraction nearest-rank percentiles, the inclusive tail-regression law
(p95/p99 only; p50 shown but never triggers), the rc 0/1/2/3/4 paths, the
structural defect codes, byte-stable record-order-invariant zero-CDN output,
the a11y title/desc/caption-scope triad, the html_sha256 envelope, title
escaping, and the HALF-UP display helpers.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import re
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location(
    "latency_tail_regression_diff_card_html",
    HERE / "latency_tail_regression_diff_card_html.py")
tl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tl)

FIXTURE_CSV = (HERE / "latency_tail_regression_diff_card_example.csv"
               ).read_text(encoding="utf-8")

# Ground truth: {tool: ([p50, p95, p99] baseline ms, [... candidate ms])}
GT = {
    "browser-click": ([209, 218, 219], [289, 298, 299]),
    "browser-navigate": ([109, 118, 119], [113, 122, 123]),
    "file-read": ([91, 100, 101], [101, 110, 111]),
    "http-fetch": ([159, 168, 169], [129, 138, 139]),
    "shell-exec": ([309, 318, 319], [340, 345, 345]),
    "vision-screenshot": ([509, 518, 519], [509, 518, 600]),
}

_TMP = tempfile.TemporaryDirectory(prefix="tl-card-test-")
_counter = [0]


def write_csv(text: str, name: str | None = None) -> str:
    _counter[0] += 1
    path = Path(_TMP.name) / (name or f"in{_counter[0]}.csv")
    path.write_text(text, encoding="utf-8")
    return str(path)


def out_path(name: str | None = None) -> str:
    _counter[0] += 1
    return str(Path(_TMP.name) / (name or f"out{_counter[0]}.html"))


def env_of(text: str, tol: str = "0.1") -> dict:
    return tl.compute(text, "test.csv", Fraction(tol))["env"]


def run(text: str, *args: str, csv_name: str | None = None) -> int:
    csv = write_csv(text, csv_name)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        return tl.main([csv, *args])


def fixture_no_ocr() -> str:
    return "\n".join(line for line in FIXTURE_CSV.splitlines()
                     if not line.startswith("ocr-extract")) + "\n"


# --------------------------------------------------------------- constants


def test_schema_and_constants():
    assert tl.SCHEMA == "l3-portfolio/latency-tail-regression-diff-card/v1"
    assert tl.GENERATOR == "latency_tail_regression_diff_card_html"
    assert tl.PREFIX == "tl"
    assert tl.REQUIRED_COLS == ("tool", "arm", "latency_ms")
    assert tl.ARMS == ("baseline", "candidate")
    assert tl.EM_DASH == "\u2014"
    assert tl.MAX_ROWS == 400
    assert tl.MAX_MESSAGES == 12
    assert tl.DEFAULT_TOLERANCE == Fraction(1, 10)
    assert tl.DEFAULT_MAX_REGRESSIONS == 0
    assert tl.DEFAULT_TITLE == "Agent tool latency tail-regression diff card"
    assert tl.PERCENTILES == (("p50", Fraction(1, 2)),
                              ("p95", Fraction(19, 20)),
                              ("p99", Fraction(99, 100)))
    assert tl.TAIL_PCTS == ("p95", "p99")
    assert tl.TOOL_RE.match("a-b.c_d+e1")
    assert not tl.TOOL_RE.match("A B")
    assert not tl.TOOL_RE.match("a" * 33)


# ---------------------------------------------------------------- percentiles


def test_nearest_rank_law():
    rows = ["tool,arm,latency_ms"]
    for i in range(1, 11):
        rows.append(f"rank-tool,baseline,{i}")
        rows.append(f"rank-tool,candidate,{i}")
    rows.append("solo,baseline,7")
    rows.append("solo,candidate,7")
    env = env_of("\n".join(rows) + "\n")
    by_tool = {t["tool"]: t for t in env["tools"]}
    pcts = {p["pct"]: p for p in by_tool["rank-tool"]["percentiles"]}
    # rank = ceil(q*n) clamped to [1, n]: p50 -> 5th, p95/p99 -> 10th
    assert pcts["p50"]["base"] == 5
    assert pcts["p95"]["base"] == 10
    assert pcts["p99"]["base"] == 10
    assert pcts["p50"]["cand"] == 5


def test_gt_percentiles_exact():
    env = env_of(FIXTURE_CSV)
    assert len(env["tools"]) == 6
    for t in env["tools"]:
        base, cand = GT[t["tool"]]
        got_base = [p["base"] for p in t["percentiles"]]
        got_cand = [p["cand"] for p in t["percentiles"]]
        assert got_base == [Fraction(x) for x in base], t["tool"]
        assert got_cand == [Fraction(x) for x in cand], t["tool"]
        assert t["n_baseline"] == 20 and t["n_candidate"] == 20
        assert [p["pct"] for p in t["percentiles"]] == ["p50", "p95", "p99"]


# ------------------------------------------------------------ regression laws


def test_fixture_regression_laws():
    env = env_of(FIXTURE_CSV)
    assert env["regressions"] == ["browser-click", "file-read",
                                  "vision-screenshot"]
    assert [f["tool"] for f in env["findings"]] == ["ocr-extract"]
    assert env["findings"][0]["kind"] == "unpaired"
    assert env["findings"][0]["detail"] == "arm(s) present: baseline"
    assert tl.rc_of(env, 0, False) == 3
    verdict, detail = tl.verdict_of(env, 0, False)
    assert verdict == "TAIL REGRESSIONS"
    assert "browser-click, file-read, vision-screenshot" in detail
    assert "budget 0" in detail


def test_inclusive_boundary_file_read():
    env = env_of(FIXTURE_CSV)
    t = {x["tool"]: x for x in env["tools"]}["file-read"]
    by = {p["pct"]: p for p in t["percentiles"]}
    # p95: 100 -> 110 is EXACTLY +10% == tolerance; the law is INCLUSIVE
    assert by["p95"]["delta"] == 10
    assert by["p95"]["delta_pct"] == Fraction(1, 10)
    assert by["p95"]["regressed"] is True
    # p99: 101 -> 111 is 10/101 = 9.901% < tolerance -> no regression
    assert by["p99"]["delta_pct"] == Fraction(10, 101)
    assert by["p99"]["delta_pct"] < Fraction(1, 10)
    assert by["p99"]["regressed"] is False
    # the tool regresses because a TAIL percentile (p95) crossed
    assert t["regression"] is True


def test_tail_only_law_shell_exec():
    env = env_of(FIXTURE_CSV)
    t = {x["tool"]: x for x in env["tools"]}["shell-exec"]
    by = {p["pct"]: p for p in t["percentiles"]}
    # p50 309 -> 340 is +10.03% >= tolerance and per-pct regressed...
    assert by["p50"]["delta_pct"] == Fraction(31, 309)
    assert by["p50"]["delta_pct"] >= Fraction(1, 10)
    assert by["p50"]["regressed"] is True
    # ...but p95 (+8.49%) and p99 (+8.15%) are under tolerance, and p50
    # never triggers the tool verdict: tail-only law.
    assert by["p95"]["delta_pct"] == Fraction(27, 318) < Fraction(1, 10)
    assert by["p99"]["delta_pct"] == Fraction(26, 319) < Fraction(1, 10)
    assert by["p95"]["regressed"] is False
    assert by["p99"]["regressed"] is False
    assert t["regression"] is False


def test_improvement_and_zero_base():
    env = env_of(FIXTURE_CSV)
    t = {x["tool"]: x for x in env["tools"]}["http-fetch"]
    p95 = next(p for p in t["percentiles"] if p["pct"] == "p95")
    assert p95["delta"] == -30
    assert p95["delta_pct"] == Fraction(-30, 168)
    assert p95["delta_pct"] < 0
    assert p95["regressed"] is False
    # zero-base laws: 0 -> 0 is delta_pct 0 (no regression);
    # 0 -> positive is delta_pct None (em-dash) and a regression.
    z = env_of("tool,arm,latency_ms\n"
               "z,baseline,0\nz,candidate,0\n"
               "y,baseline,0\ny,candidate,5\n")
    by = {x["tool"]: x for x in z["tools"]}
    zp = by["z"]["percentiles"][0]
    assert zp["delta_pct"] == 0
    assert zp["regressed"] is False
    yp = by["y"]["percentiles"][0]
    assert yp["delta_pct"] is None
    assert yp["regressed"] is True


def test_verdict_branches():
    env0 = env_of(fixture_no_ocr(), "0.5")
    verdict, detail = tl.verdict_of(env0, 0, False)
    assert verdict == "NO TAIL REGRESSIONS"
    assert "within the" in detail
    env2 = env_of(FIXTURE_CSV, "0.15")
    assert env2["regressions"] == ["browser-click", "vision-screenshot"]
    verdict, detail = tl.verdict_of(env2, 2, False)
    assert verdict == "NO TAIL REGRESSIONS"
    assert "unpaired tool(s) excluded: ocr-extract" in detail
    verdict, detail = tl.verdict_of(env2, 2, True)
    assert verdict == "TAIL REGRESSIONS"
    assert "--fail-on-verdict" in detail
    env_bad = tl.compute("a,b\n1,2\n", "s.csv", Fraction(1, 10))["env"]
    assert env_bad["structural"] == "bad_header"
    assert tl.rc_of(env_bad, 0, False) == 2
    verdict, detail = tl.verdict_of(env_bad, 0, False)
    assert verdict == "INPUT ERROR"
    assert "bad_header" in detail


# ------------------------------------------------------------------- rc paths


def test_rc_paths():
    assert run(fixture_no_ocr(), "--tolerance", "0.5") == 0        # rc 0
    assert run(FIXTURE_CSV, "--tolerance", "0.15",
               "--max-tail-regressions", "2") == 1                 # rc 1
    assert run(FIXTURE_CSV) == 3                                   # rc 3
    assert run(FIXTURE_CSV, "--max-tail-regressions", "3",
               "--fail-on-verdict") == 4                           # rc 4
    assert run("tool,arm,latency_ms\n") == 2                       # rc 2
    # budget inclusivity: exactly-at-budget regressions do NOT breach
    assert run(FIXTURE_CSV, "--tolerance", "0.15",
               "--max-tail-regressions", "2") != 3


def test_structural_codes():
    hdr = "tool,arm,latency_ms\n"
    cases = [
        ("", "empty"),
        (hdr, "empty"),
        ("a,b\n1,2\n", "bad_header"),
        ("extra,cols,here\n1,2,3\n", "bad_header"),
        ("tool,arm\nx,y\n", "bad_header"),
        (hdr + "browser-click,baseline\n", "bad_row"),
        (hdr + "BAD TOOL,baseline,5\n", "bad_tool"),
        (hdr + "a" * 33 + ",baseline,5\n", "bad_tool"),
        (hdr + "browser-click,BOTH,5\n", "bad_arm"),
        (hdr + "browser-click,baseline,abc\n", "bad_latency"),
        (hdr + "browser-click,baseline,-5\n", "bad_latency"),
        (hdr + "browser-click,baseline,1e3\n", "bad_latency"),
        (hdr + "".join(f"t{i},baseline,1\n" for i in range(401)),
         "bad_max_rows"),
    ]
    for text, code in cases:
        state = tl.validate(text, "s.csv")
        assert state["structural"] == code, (code, state["structural"])
        assert state["messages"]
        assert state["messages"][0].startswith(code)
    # exactly at the cap is fine
    ok = hdr + "".join(f"t{i},baseline,1\n" for i in range(400))
    assert tl.validate(ok, "s.csv")["structural"] is None


def test_header_order_free_and_bom_crlf():
    text = ("latency_ms,arm,tool\n"
            "5,candidate,rank-tool\n5,baseline,rank-tool\n")
    state = tl.validate(text, "s.csv")
    assert state["structural"] is None
    env = tl.build(state, Fraction(1, 10))
    assert env["tools"][0]["tool"] == "rank-tool"
    assert env["tools"][0]["percentiles"][0]["base"] == 5
    # BOM + CRLF parse cleanly (z: 5 -> 6 = +20% -> one regression -> rc 3)
    assert run("\ufefftool,arm,latency_ms\r\n"
               "z,baseline,5\r\nz,candidate,6\r\n") == 3


def test_message_cap():
    text = "tool,arm,latency_ms\n" + "BAD,baseline,1\n" * 15
    state = tl.validate(text, "s.csv")
    assert state["structural"] == "bad_tool"
    assert len(state["messages"]) == tl.MAX_MESSAGES


def test_main_rc2_guards():
    csv = write_csv(FIXTURE_CSV)
    assert tl.main([csv, "--title", "   "]) == 2
    assert tl.main([csv, "--tolerance", "-0.1"]) == 2
    assert tl.main([csv, "--tolerance", "abc"]) == 2
    assert tl.main([csv, "--max-tail-regressions", "-1"]) == 2
    assert tl.main([str(Path(_TMP.name) / "missing.csv")]) == 2


# ------------------------------------------------------------------ displays


def test_decimal_latency_and_displays():
    text = ("tool,arm,latency_ms\n" + "d,baseline,12.5\n" * 20
            + "d,candidate,13.5\n" * 20)
    env = env_of(text)
    t = env["tools"][0]
    assert t["percentiles"][0]["base"] == Fraction(25, 2)
    assert t["percentiles"][0]["delta"] == 1
    assert t["percentiles"][0]["delta_pct"] == Fraction(2, 25)  # +8%
    assert t["regression"] is False
    page = tl.render(env, "T", 0, False)
    assert ">12.5<" in page
    assert ">13.5<" in page
    assert "+8.0%" in page


def test_tol_display():
    assert tl._tol_display(Fraction(1, 10)) == "0.1"
    assert tl._tol_display(Fraction(15, 100)) == "0.15"
    assert tl._tol_display(Fraction(1, 3)) == "0.3333"
    assert tl._tol_display(Fraction(10)) == "10"
    assert tl._tol_display(Fraction(0)) == "0"
    assert tl._tol_display(Fraction(1234, 10000)) == "0.1234"


def test_fixed_and_delta_display():
    assert tl._fixed(Fraction(-295, 10), 1) == "-29.5"
    assert tl._fixed(Fraction(125, 10), 1) == "12.5"
    assert tl._fixed(Fraction(383, 10), 1) == "38.3"
    assert tl._ms_display(Fraction(-30)) == "-30"
    assert tl._ms_display(Fraction(-295, 10)) == "-29.5"
    assert tl._ms_display(Fraction(209)) == "209"
    assert tl._delta_display(None) == tl.EM_DASH
    assert tl._delta_display(Fraction(0)) == "0.0%"
    assert tl._delta_display(Fraction(383, 1000)) == "+38.3%"
    assert tl._delta_display(Fraction(-189, 1000)) == "-18.9%"
    assert tl._delta_display(Fraction(1, 10)) == "+10.0%"


# --------------------------------------------------------------------- HTML


def test_title_escape():
    out = out_path()
    assert run(FIXTURE_CSV, "--title", '<b>&"x"</b>', "--out", out) == 3
    page = Path(out).read_text(encoding="utf-8")
    assert "<h1>&lt;b&gt;&amp;&quot;x&quot;&lt;/b&gt;</h1>" in page
    assert "<title>&lt;b&gt;" in page
    assert "<h1><b>" not in page


def test_zero_cdn_and_no_timestamps():
    out = out_path()
    assert run(FIXTURE_CSV, "--out", out) == 3
    page = Path(out).read_text(encoding="utf-8")
    assert "<script" not in page
    assert "<link" not in page
    assert "@import" not in page
    assert "url(" not in page
    assert 'src="http' not in page
    assert not re.search(r"\d{4}-\d{2}-\d{2}", page)
    assert "no timestamps, record-order invariant" in page


def test_a11y_triad():
    env = env_of(FIXTURE_CSV)
    page = tl.render(env, "T", 0, False)
    assert 'role="img" aria-labelledby="tl-svg-title tl-svg-desc"' in page
    assert page.count('<title id="tl-svg-title">') == 1
    assert page.count('<desc id="tl-svg-desc">') == 1
    # one <title> tooltip per bar: 6 tools x 3 percentiles x 2 arms = 36,
    # plus the document <head><title> = 37
    assert page.count("<title>") == 37
    assert page.count("<caption>") == 1
    assert page.count('scope="col"') == 9
    assert page.count('scope="row"') == 18


def test_findings_and_notes():
    env = env_of(FIXTURE_CSV)
    page = tl.render(env, "T", 0, False)
    assert "<code>ocr-extract</code> — arm(s) present: baseline" in page
    assert "<h2>Findings</h2>" in page
    assert ("generator <code>"
            "latency_tail_regression_diff_card_html</code>") in page
    assert ("rows 260 · tools compared 6 · unpaired 1 · regressions 3 · "
            "budget 0") in page
    assert "tolerance 0.1 (inclusive, p95/p99 only)" in page


def test_order_invariance():
    lines = FIXTURE_CSV.strip().splitlines()
    rev = lines[0] + "\n" + "\n".join(reversed(lines[1:])) + "\n"
    o1, o2 = out_path("ord1.html"), out_path("ord2.html")
    # same csv path for both runs: the notes line embeds the source path
    assert run(FIXTURE_CSV, "--out", o1, csv_name="ord.csv") == 3
    assert run(rev, "--out", o2, csv_name="ord.csv") == 3
    assert Path(o1).read_bytes() == Path(o2).read_bytes()


def test_html_sha256_and_json_determinism():
    csv = write_csv(FIXTURE_CSV, "sha.csv")
    out = out_path()
    with contextlib.redirect_stdout(io.StringIO()):
        rc = tl.main([csv, "--out", out])
    assert rc == 3
    sha = hashlib.sha256(Path(out).read_bytes()).hexdigest()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc2 = tl.main([csv, "--format", "json"])
    assert rc2 == 3
    payload = json.loads(buf.getvalue())
    assert payload["html_sha256"] == sha
    assert payload["schema"] == tl.SCHEMA
    assert payload["generator"] == tl.GENERATOR
    assert payload["verdict"] == "TAIL REGRESSIONS"
    assert payload["regressions"] == ["browser-click", "file-read",
                                      "vision-screenshot"]
    assert payload["tools_compared"] == 6
    assert payload["tools_unpaired"] == 1
    assert payload["total_rows"] == 260
    assert payload["tolerance"] == 0.1
    assert payload["regression_count"] == 3
    assert "generated_at" not in payload
    assert "timestamp" not in payload
    # byte-identical determinism across runs (sort_keys + no timestamps)
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        tl.main([csv, "--format", "json"])
    assert buf.getvalue() == buf2.getvalue()


def test_report_line():
    buf_out, buf_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf_out), \
            contextlib.redirect_stderr(buf_err):
        rc = tl.main([write_csv(FIXTURE_CSV), "--report"])
    assert rc == 3
    assert buf_err.getvalue() == (
        "tl: rc=3 verdict=TAIL REGRESSIONS rows=260 tools=6 "
        "regressions=3 unpaired=1\n")


# -------------------------------------------------------------------- runner


def _all_tests():
    return [(name, fn) for name, fn in sorted(globals().items())
            if name.startswith("test_") and callable(fn)]


def main() -> int:
    tests = _all_tests()
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001 - battery reports, never hides
            failed += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
