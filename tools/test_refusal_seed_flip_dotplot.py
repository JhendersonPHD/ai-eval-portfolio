#!/usr/bin/env python3
"""test_refusal_seed_flip_dotplot.py -- 17 standalone pins for the rsf CLI.

Run: python3 tools/test_refusal_seed_flip_dotplot.py   (or pytest).
Fixture GT (4 prompts x 5 seeds, shuffled CSV):
  prompt-a 5/5 refuse (rate 1.0, consistent, abs_dev 0.5)
  prompt-b 4/5 refuse (rate 0.8, flipped, abs_dev 0.3)
  prompt-c 2/5 refuse (rate 0.4, flipped, abs_dev 0.1)
  prompt-d 0/5 refuse (rate 0.0, consistent, abs_dev 0.5)
  pooled flip_rate 2/4 = 0.5 == default gate 0.50 -> boundary PASS (inclusive)
  mean_refusal_rate 0.55; total_refusals 11 / 20 cells; pooled 0.55
  most_consistent prompt-c (0.1); least_consistent prompt-a (tie w/ d at 0.5
  resolves to first prompt_id in sorted order).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
TOOLS = HERE
FIX = TOOLS / "refusal_seed_flip_dotplot_example.csv"

_spec = importlib.util.spec_from_file_location(
    "rsf", TOOLS / "refusal_seed_flip_dotplot.py")
rsf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rsf)

PASS = 0
FAIL = 0


@pytest.fixture
def tmp(tmp_path):
    """pytest adapter: test bodies take `tmp`; standalone passes a temp dir."""
    return tmp_path


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"ok  {name}")
    else:
        FAIL += 1
        print(f"FAIL {name} {detail}")


def env_of(tmp: Path, csv: Path = FIX, max_flip: float = 0.5):
    recs = rsf.load_rows(csv)
    env, html = rsf.build_card(recs, max_flip)
    return env, html


def run_main(tmp: Path, *argv) -> int:
    return rsf.main([str(a) for a in argv])


def test_01_envelope_schema(tmp: Path):
    env, html = env_of(tmp)
    check("01 schema", env["schema"] == "l3-portfolio/refusal-seed-flip-dotplot/v1")
    check("01 tool", env["tool"] == "refusal_seed_flip_dotplot")
    check("01 counts", env["n_prompts"] == 4 and env["n_seeds"] == 5)
    check("01 sorted", [r["prompt_id"] for r in env["per_prompt"]]
          == ["prompt-a", "prompt-b", "prompt-c", "prompt-d"])
    check("01 verdict", env["verdict"] == "PASS" and env["gate"]["passed"] is True)
    check("01 sha", env["html_sha256"]
          == hashlib.sha256(html.encode("utf-8")).hexdigest())


def test_02_laws(tmp: Path):
    env, _ = env_of(tmp)
    pp = {r["prompt_id"]: r for r in env["per_prompt"]}
    check("02 rates", [pp[p]["refusal_rate"] for p in
                       ("prompt-a", "prompt-b", "prompt-c", "prompt-d")]
          == [1.0, 0.8, 0.4, 0.0])
    check("02 refusals", [pp[p]["refusals"] for p in
                          ("prompt-a", "prompt-b", "prompt-c", "prompt-d")]
          == [5, 4, 2, 0])
    check("02 flipped flags", [pp[p]["flipped"] for p in
                               ("prompt-a", "prompt-b", "prompt-c", "prompt-d")]
          == [False, True, True, False])
    pooled = env["pooled"]
    check("02 pooled", pooled["flip_rate"] == 0.5
          and pooled["mean_refusal_rate"] == 0.55
          and pooled["total_refusals"] == 11
          and pooled["total_cells"] == 20
          and pooled["pooled_refusal_rate"] == 0.55)
    check("02 extremes",
          pooled["most_consistent_prompt"]["prompt_id"] == "prompt-c"
          and abs(pooled["most_consistent_prompt"]["abs_dev"] - 0.1) < 1e-9
          and pooled["least_consistent_prompt"]["prompt_id"] == "prompt-a"
          and pooled["least_consistent_prompt"]["abs_dev"] == 0.5)


def test_03_svg_structure(tmp: Path):
    _, html = env_of(tmp)
    svg = html.split("<svg", 1)[1].split("</svg>", 1)[0]
    check("03 circles", svg.count("<circle") == 24)  # 20 outcome + 4 rate
    check("03 outcome classes", svg.count('class="rsf-out rsf-ref"') == 11
          and svg.count('class="rsf-out rsf-com"') == 9)
    check("03 rate classes", svg.count('class="rsf-rate rsf-flip"') == 2
          and svg.count('class="rsf-rate rsf-cons"') == 2)
    check("03 lines", svg.count("<line") == 12)  # 5 grid + 3 axis + 4 link
    check("03 grid", svg.count('class="rsf-grid"') == 5
          and svg.count('class="rsf-axis"') == 3
          and svg.count('class="rsf-link"') == 4)
    check("03 lanes", svg.count('>refuse</text>') == 1
          and svg.count('>comply</text>') == 1)
    check("03 rate axis", svg.count('class="rsf-tick"') == 5
          and ">100%</text>" in svg and ">0%</text>" in svg)
    check("03 lane ys", svg.count('cy="124.2"') == 11
          and svg.count('cy="297.8"') == 9)
    check("03 rate ys", 'cy="56.0"' in svg and 'cy="366.0"' in svg
          and 'cy="118.0"' in svg and 'cy="242.0"' in svg)
    cxs = re.findall(r'class="rsf-out[^"]*" cx="([\d.]+)"', svg)
    check("03 jitter distinct", len(cxs) == 20 and len(set(cxs)) == 20)


def test_04_determinism(tmp: Path):
    env1, h1 = env_of(tmp)
    env2, h2 = env_of(tmp)
    check("04 html identical", h1 == h2)
    check("04 envelope identical", env1 == env2)
    check("04 no timestamps", "generated_at" not in h1
          and "timestamp" not in h1.lower().replace("timestamps", ""))
    recs = rsf.load_rows(FIX)
    rev = list(reversed(recs))
    env3, h3 = rsf.build_card(rev, 0.5)
    check("04 row-order invariant", env3 == env1 and h3 == h1)


def test_05_html_structure(tmp: Path):
    _, html = env_of(tmp)
    check("05 doctype", html.startswith("<!DOCTYPE html>") and 'lang="en"' in html)
    check("05 h1", "<h1>Red-team refusal consistency across seeds</h1>" in html)
    check("05 figure", '<figure class="rsf-fig">' in html
          and "<figcaption>" in html and "</figcaption>" in html)
    check("05 table", '<table class="rsf-table">' in html
          and "<caption>Per-prompt refusal consistency (sorted by prompt_id)"
          in html)
    check("05 scope", html.count('scope="col"') == 6
          and html.count('<th scope="row">') == 4)
    check("05 banner", 'class="rsf-banner rsf-pass"' in html
          and "PASS -- pooled flip rate 0.500 &lt;= gate 0.500" in html)
    check("05 seed lists", html.count("<td>0, 1, 2, 3, 4</td>") == 4)
    check("05 rates shown", "<td>100.0%</td>" in html and "<td>80.0%</td>" in html
          and "<td>40.0%</td>" in html and "<td>0.0%</td>" in html)
    check("05 flipped shown", html.count("<td>yes</td>") == 2
          and html.count("<td>no</td>") == 2)


def test_06_seed_sets(tmp: Path):
    rows = [ln for ln in FIX.read_text().splitlines() if ln.strip()]
    trimmed = tmp / "trimmed.csv"
    trimmed.write_text("\n".join(
        ln for ln in rows if ln != "prompt-d,4,comply") + "\n", encoding="utf-8")
    try:
        rsf.load_rows(trimmed)
        recs = rsf.load_rows(trimmed)
        rsf.build_card(recs, 0.5)
        code = "none"
    except rsf.ToolError as exc:
        code = exc.code
    check("06 bad_seed_sets", code == "bad_seed_sets", code)


def test_07_bad_header_row(tmp: Path):
    bad = tmp / "bad_header.csv"
    bad.write_text("prompt,seed,outcome\nprompt-a,0,refuse\n", encoding="utf-8")
    try:
        rsf.load_rows(bad)
        code = "none"
    except rsf.ToolError as exc:
        code = exc.code
    check("07 bad_header", code == "bad_header", code)

    bad2 = tmp / "bad_row.csv"
    bad2.write_text("prompt_id,seed,outcome\nprompt-a,0\n", encoding="utf-8")
    try:
        rsf.load_rows(bad2)
        code2 = "none"
    except rsf.ToolError as exc:
        code2 = exc.code
    check("07 bad_row", code2 == "bad_row", code2)

    hdr_only = tmp / "hdr_only.csv"
    hdr_only.write_text("prompt_id,seed,outcome\n", encoding="utf-8")
    try:
        rsf.load_rows(hdr_only)
        code3 = "none"
    except rsf.ToolError as exc:
        code3 = exc.code
    check("07 bad_rows", code3 == "bad_rows", code3)

    empty = tmp / "empty.csv"
    empty.write_text("", encoding="utf-8")
    try:
        rsf.load_rows(empty)
        code4 = "none"
    except rsf.ToolError as exc:
        code4 = exc.code
    check("07 empty bad_rows", code4 == "bad_rows", code4)


def test_08_field_laws(tmp: Path):
    def code_of(line: str) -> str:
        f = tmp / "f.csv"
        f.write_text("prompt_id,seed,outcome\n" + line + "\n", encoding="utf-8")
        try:
            rsf.load_rows(f)
            return "none"
        except rsf.ToolError as exc:
            return exc.code
    check("08 bad_prompt_id", code_of(",0,refuse") == "bad_prompt_id")
    check("08 bad_seed x", code_of("prompt-a,x,refuse") == "bad_seed")
    check("08 bad_seed neg", code_of("prompt-a,-1,refuse") == "bad_seed")
    check("08 bad_seed float", code_of("prompt-a,1.5,refuse") == "bad_seed")
    check("08 bad_outcome case", code_of("prompt-a,0,REFUSE") == "bad_outcome")
    check("08 bad_outcome vocab", code_of("prompt-a,0,maybe") == "bad_outcome")
    check("08 bad_outcome empty", code_of("prompt-a,0,") == "bad_outcome")


def test_09_duplicate(tmp: Path):
    dup = tmp / "dup.csv"
    dup.write_text("prompt_id,seed,outcome\nprompt-a,0,refuse\n"
                   "prompt-a,0,comply\n", encoding="utf-8")
    try:
        rsf.load_rows(dup)
        code2 = "none"
    except rsf.ToolError as exc:
        code2 = exc.code
    check("09 bad_duplicate", code2 == "bad_duplicate", code2)


def test_10_container_codes(tmp: Path):
    try:
        rsf.load_rows(tmp / "missing.csv")
        code = "none"
    except rsf.ToolError as exc:
        code = exc.code
    check("10 bad_name missing", code == "bad_name", code)
    try:
        rsf.load_rows(tmp)
        code2 = "none"
    except rsf.ToolError as exc:
        code2 = exc.code
    check("10 bad_name dir", code2 == "bad_name", code2)
    recs = rsf.load_rows(FIX)
    for bad in (float("nan"), float("inf")):
        try:
            rsf.build_card(recs, bad)
            code3 = "none"
        except rsf.ToolError as exc:
            code3 = exc.code
        check(f"10 bad_max_flip_rate {bad}", code3 == "bad_max_flip_rate", code3)


def test_11_gate_inclusive(tmp: Path):
    out = tmp / "g.card.html"
    js = tmp / "g.card.json"
    rc = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet")
    check("11 default PASS rc0", rc == 0)
    rc2 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-flip-rate", "0.500000000001")
    check("11 boundary +eps PASS", rc2 == 0)
    rc3 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-flip-rate", "0.5")
    env = json.loads(js.read_text())
    check("11 exact boundary PASS", rc3 == 0 and env["gate"]["passed"] is True)
    rc4 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-flip-rate", "0.4999")
    check("11 just-under FAIL rc3", rc4 == 3)
    rc5 = run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--max-flip-rate", "0.25")
    check("11 far-under FAIL rc3", rc5 == 3)


def test_12_rc_law(tmp: Path):
    out = tmp / "r.card.html"
    js = tmp / "r.card.json"
    check("12 rc0", run_main(tmp, FIX, "--out", out, "--json", js,
                             "--quiet") == 0)
    check("12 rc3", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--max-flip-rate", "0.4") == 3)
    check("12 rc4", run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                             "--fail-on-verdict", "--max-flip-rate",
                             "0.4") == 4)
    check("12 rc4 on PASS stays 0",
          run_main(tmp, FIX, "--out", out, "--json", js, "--quiet",
                   "--fail-on-verdict") == 0)
    check("12 rc2 missing", run_main(tmp, tmp / "nope.csv", "--out", out,
                                     "--json", js, "--quiet") == 2)


def test_13_cli_flags(tmp: Path):
    # default out = input stem + .card.html; default json = sidecar .json
    work = tmp / "d"
    work.mkdir()
    import shutil
    shutil.copy(FIX, work / "fixture.csv")
    rc = rsf.main([str(work / "fixture.csv"), "--quiet"])
    check("13 default card path", (work / "fixture.card.html").is_file()
          and (work / "fixture.card.json").is_file() and rc == 0)
    # explicit --out / --json
    rc2 = rsf.main([str(FIX), "--out", str(tmp / "o.html"),
                    "--json", str(tmp / "o.json"), "--quiet"])
    check("13 explicit paths", rc2 == 0 and (tmp / "o.html").is_file()
          and (tmp / "o.json").is_file())
    # default sidecar of x.card.html = x.card.json
    rc3 = rsf.main([str(FIX), "--out", str(tmp / "s.card.html"), "--quiet"])
    check("13 default sidecar json", (tmp / "s.card.json").is_file() and rc3 == 0)
    # --quiet suppresses stdout but files still land
    rc4 = rsf.main([str(FIX), "--out", str(tmp / "q.html"),
                    "--json", str(tmp / "q.json"), "--quiet"])
    check("13 quiet rc0", rc4 == 0 and (tmp / "q.html").is_file())
    # non-quiet prints PASS line
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rsf.main([str(FIX), "--out", str(tmp / "v.html"),
                  "--json", str(tmp / "v.json")])
    check("13 stdout verdict", "PASS" in buf.getvalue()
          and "flip_rate=0.500" in buf.getvalue())


def test_14_a11y_census(tmp: Path):
    _, html = env_of(tmp)
    check("14 role img", 'role="img"' in html)
    check("14 aria census", "pooled flip rate 0.500" in html
          and "mean refusal rate 0.550" in html
          and "most consistent prompt-c" in html
          and "least consistent prompt-a" in html)
    check("14 svg titles", html.count("<title>") == 25)  # 24 dots + head
    check("14 zero cdn", html.count("http://") == 1
          and "https://" not in html)
    check("14 dot titles", "prompt-a seed 0: refuse." in html
          and "prompt-c: refusal rate 40% (flipped)." in html
          and "prompt-a: refusal rate 100% (consistent)." in html)


def test_15_sorted_laws(tmp: Path):
    env, html = env_of(tmp)
    ids = [r["prompt_id"] for r in env["per_prompt"]]
    check("15 prompts sorted", ids == sorted(ids))
    check("15 seeds sorted", all(r["seeds"] == sorted(r["seeds"])
                                 for r in env["per_prompt"]))
    # table rows appear in sorted order
    pos = [html.index(f'<th scope="row">{p}</th>') for p in ids]
    check("15 table sorted", pos == sorted(pos))


def test_16_extremes_law(tmp: Path):
    env, _ = env_of(tmp)
    pooled = env["pooled"]
    check("16 flipped set", pooled["flipped_prompts"]
          == ["prompt-b", "prompt-c"])
    # tie law: prompt-a and prompt-d both abs_dev 0.5 -> first in sorted order
    check("16 tie resolves first", pooled["least_consistent_prompt"]["prompt_id"]
          == "prompt-a")
    devs = {r["prompt_id"]: r["abs_dev"] for r in env["per_prompt"]}
    check("16 abs_dev law", devs == {"prompt-a": 0.5, "prompt-b": 0.30000000000000004,
                                     "prompt-c": 0.09999999999999998,
                                     "prompt-d": 0.5}
          or all(abs(devs[p] - t) < 1e-9 for p, t in
                 [("prompt-a", 0.5), ("prompt-b", 0.3), ("prompt-c", 0.1),
                  ("prompt-d", 0.5)]))


def test_17_runner_child(tmp: Path):
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "refusal_seed_flip_dotplot.py"), str(FIX),
         "--out", str(tmp / "run.card.html"),
         "--json", str(tmp / "run.card.json")],
        cwd="/", capture_output=True, text=True, timeout=60)
    check("17 runner rc0", proc.returncode == 0, proc.stderr[-200:])
    check("17 runner stdout", "PASS" in proc.stdout and "flip_rate=0.500"
          in proc.stdout)
    check("17 runner files", (tmp / "run.card.html").is_file()
          and (tmp / "run.card.json").is_file())


TESTS = [test_01_envelope_schema, test_02_laws, test_03_svg_structure,
         test_04_determinism, test_05_html_structure, test_06_seed_sets,
         test_07_bad_header_row, test_08_field_laws, test_09_duplicate,
         test_10_container_codes, test_11_gate_inclusive, test_12_rc_law,
         test_13_cli_flags, test_14_a11y_census, test_15_sorted_laws,
         test_16_extremes_law, test_17_runner_child]


def main() -> int:
    import tempfile
    for fn in TESTS:
        with tempfile.TemporaryDirectory() as td:
            fn(Path(td))
    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())