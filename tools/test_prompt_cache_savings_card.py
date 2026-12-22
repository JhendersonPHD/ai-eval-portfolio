#!/usr/bin/env python3
"""17 pins for tools/prompt_cache_savings_card.py (pcsc).

Runs standalone (child-per-pin, "N passed, M failed") and under pytest.
Fixture GT (hand-computed, tools/prompt_cache_savings_card_example.jsonl,
shuffled file order, models sorted for output):

  m-a h=0.90 800->200ms  red 75.0%  blended 260.0   10000 req/d  6000 s/d
  m-b h=0.50 600->450ms  red 25.0%  blended 525.0   20000 req/d  3000 s/d
  m-c h=0.25 900->765ms  red 15.0%  blended 866.25   5000 req/d   675 s/d
  m-d h=0.75 500->475ms  red  5.0%  blended 481.25  15000 req/d   375 s/d

  pooled mean reduction = (75+25+15+5)/4 = 30.0  = EXACT gate boundary
  (default --min-reduction 30.0, inclusive 1e-12) -> PASS.
  total daily saved = 6000+3000+675+375 = 10050 s.
  LSQ fit of reduction vs hit ratio: x̄=0.6 ȳ=30 Sxx=0.245 Sxy=15.5
  Syy=2900 -> slope=15.5/0.245, intercept=30-slope*0.6, R2=240.25/710.5.
  m-d (high hit, low reduction) keeps R2 < 1 deliberately.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "prompt_cache_savings_card.py"
FIXTURE = HERE / "prompt_cache_savings_card_example.jsonl"

_spec = importlib.util.spec_from_file_location("pcsc_mod", TOOL)
pcsc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pcsc)

MODELS = ["m-a", "m-b", "m-c", "m-d"]
GT = {
    "m-a": {"hit": 0.90, "u": 800.0, "c": 200.0, "q": 10000,
            "red": 75.0, "blend": 260.0, "daily": 6000.0},
    "m-b": {"hit": 0.50, "u": 600.0, "c": 450.0, "q": 20000,
            "red": 25.0, "blend": 525.0, "daily": 3000.0},
    "m-c": {"hit": 0.25, "u": 900.0, "c": 765.0, "q": 5000,
            "red": 15.0, "blend": 866.25, "daily": 675.0},
    "m-d": {"hit": 0.75, "u": 500.0, "c": 475.0, "q": 15000,
            "red": 5.0, "blend": 481.25, "daily": 375.0},
}
SLOPE = 15.5 / 0.245
INTERCEPT = 30.0 - SLOPE * 0.6
R2 = 240.25 / 710.5
MEAN_RED = 30.0
TOTAL_SAVED = 10050.0
TOL = 1e-9


def run_tool(*argv, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *[str(a) for a in argv]],
                          capture_output=True, text=True, cwd=cwd)


def rec(model, hit, u, c, q=1000):
    return json.dumps({"model": model, "cache_hit_ratio": hit,
                       "ttft_ms_uncached": u, "ttft_ms_cached": c,
                       "requests_per_day": q})


def write_jsonl(td: Path, lines) -> Path:
    p = td / "in.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def run_fixture(td: Path, *extra):
    out = td / "card.html"
    js = td / "result.json"
    p = run_tool(FIXTURE, "--out", out, "--json", js, *extra)
    env = json.loads(js.read_text(encoding="utf-8")) if js.is_file() else None
    html = out.read_text(encoding="utf-8") if out.is_file() else None
    return p, env, html


def close(a, b, tol=TOL):
    return abs(a - b) <= tol


def test_01_fixture_envelope():
    with tempfile.TemporaryDirectory() as t:
        p, env, html = run_fixture(Path(t))
        assert p.returncode == 0, p.stderr
        assert env["schema"] == "l3-portfolio/prompt-cache-savings-card/v1"
        assert env["tool"] == "pcsc"
        assert env["n_records"] == 4
        assert env["models"] == MODELS
        assert env["verdict"] == "PASS"
        assert env["gate"] == {"min_reduction": 30.0, "passed": True}
        assert env["html_sha256"] == hashlib.sha256(
            html.encode("utf-8")).hexdigest()
        assert set(env["per_model"][0]) >= {
            "model", "cache_hit_ratio", "ttft_ms_uncached", "ttft_ms_cached",
            "requests_per_day", "ttft_reduction_pct", "blended_ttft_ms",
            "daily_saved_s"}


def test_02_reduction_law():
    with tempfile.TemporaryDirectory() as t:
        _, env, _ = run_fixture(Path(t))
        by_model = {r["model"]: r for r in env["per_model"]}
        assert list(by_model) == MODELS
        for m, g in GT.items():
            r = by_model[m]
            assert close(r["cache_hit_ratio"], g["hit"])
            assert close(r["ttft_reduction_pct"], g["red"])
            assert close(r["blended_ttft_ms"], g["blend"])
            assert close(r["daily_saved_s"], g["daily"])
        assert close(env["pooled"]["total_daily_saved_s"], TOTAL_SAVED)


def test_03_fit_law():
    with tempfile.TemporaryDirectory() as t:
        _, env, _ = run_fixture(Path(t))
        pooled = env["pooled"]
        assert close(pooled["slope_pp_per_hit"], SLOPE)
        assert close(pooled["slope_pp_per_10pp_hit"], SLOPE / 10.0)
        assert close(pooled["intercept_pct"], INTERCEPT)
        assert close(pooled["r2"], R2)
        assert close(pooled["mean_reduction_pct"], MEAN_RED)
        assert pooled["r2"] < 1.0  # m-d keeps the fit honest


def test_04_extremes():
    with tempfile.TemporaryDirectory() as t:
        _, env, _ = run_fixture(Path(t))
        ex = env["extremes"]
        assert ex["best_model"] == "m-a"
        assert close(ex["best_reduction_pct"], 75.0)
        assert ex["worst_model"] == "m-d"
        assert close(ex["worst_reduction_pct"], 5.0)


def test_05_svg_structure():
    with tempfile.TemporaryDirectory() as t:
        _, _, html = run_fixture(Path(t))
        assert 'role="img"' in html
        assert 'aria-label="Scatter plot of TTFT reduction' in html
        assert html.count("<circle") == 4
        assert html.count('class="pcsc-pt"') == 4
        assert 'class="pcsc-fit"' in html
        assert html.count('class="pcsc-grid"') == 10  # 5 vertical + 5 horizontal
        assert html.count("<title>") == 5  # 4 circle titles + 1 head title
        assert "<script" not in html and "<link" not in html
        assert "<img" not in html and "src=" not in html and "href=" not in html
        for m in MODELS:
            assert f">{m}</text>" in html


def test_06_determinism():
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        p1, e1, h1 = run_fixture(Path(t1))
        p2, e2, h2 = run_fixture(Path(t2))
        assert p1.returncode == p2.returncode == 0
        assert h1 == h2
        assert e1 == e2
        assert e1["html_sha256"] == e2["html_sha256"]
        # pure function of input: no clock keys anywhere
        assert "generated_at" not in e1 and "timestamp" not in json.dumps(e1)


def test_07_html_structure():
    with tempfile.TemporaryDirectory() as t:
        _, _, html = run_fixture(Path(t))
        assert '<!doctype html>' in html
        assert 'lang="en"' in html
        assert "<h1>" in html and "Prompt-cache savings card" in html
        assert "pcsc-pass" in html  # fixture PASSes the boundary gate
        assert "<figure>" in html and "<figcaption>" in html
        assert "<table>" in html and "<caption>" in html
        assert html.count('scope="col"') == 8
        assert html.count('<th scope="row">') == 4  # CSS selector excluded
        assert "total saved 10050 s/day" in html


def test_08_bad_jsonl_rows():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = run_tool(write_jsonl(t, ["{oops"]), "--out", t / "c.html")
        assert p.returncode == 2 and "bad_jsonl" in p.stderr
        p = run_tool(write_jsonl(t, ["[1, 2]"]), "--out", t / "c.html")
        assert p.returncode == 2 and "bad_row" in p.stderr
        p = run_tool(write_jsonl(t, ["", "  "]), "--out", t / "c.html")
        assert p.returncode == 2 and "bad_rows" in p.stderr


def test_09_field_laws():
    cases = [
        (rec("", 0.5, 100, 50), "bad_model"),
        (rec("  ", 0.5, 100, 50), "bad_model"),
        (rec("m", -0.1, 100, 50), "bad_hit_ratio"),
        (rec("m", 1.5, 100, 50), "bad_hit_ratio"),
        (rec("m", "0.5", 100, 50), "bad_hit_ratio"),
        (rec("m", True, 100, 50), "bad_hit_ratio"),
        (rec("m", 0.5, 0, 50), "bad_ttft"),
        (rec("m", 0.5, -5, 50), "bad_ttft"),
        (rec("m", 0.5, 100, 0), "bad_ttft"),
        (rec("m", 0.5, 100, 150), "bad_ttft"),  # cached > uncached
        (rec("m", 0.5, 100, "x"), "bad_ttft"),
        (rec("m", 0.5, 100, 50, -1), "bad_requests"),
        (rec("m", 0.5, 100, 50, 1.5), "bad_requests"),
        (rec("m", 0.5, 100, 50, True), "bad_requests"),
    ]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for line, code in cases:
            p = run_tool(write_jsonl(t, [line]), "--out", t / "c.html")
            assert p.returncode == 2 and code in p.stderr, (line, p.stderr)


def test_10_duplicate_and_sort():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = run_tool(write_jsonl(t, [rec("m-a", 0.5, 100, 50),
                                     rec("m-a", 0.6, 100, 40)]),
                     "--out", t / "c.html")
        assert p.returncode == 2 and "bad_duplicate" in p.stderr
    with tempfile.TemporaryDirectory() as t:
        _, env, _ = run_fixture(Path(t))  # fixture file order is shuffled
        assert env["models"] == MODELS
        assert [r["model"] for r in env["per_model"]] == MODELS


def test_11_container_codes():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = run_tool(t / "missing.jsonl", "--out", t / "c.html")
        assert p.returncode == 2 and "bad_name" in p.stderr
        p = run_tool(t, "--out", t / "c.html")
        assert p.returncode == 2 and "bad_name" in p.stderr
        for bad in ("nan", "inf"):
            p = run_tool(FIXTURE, "--out", t / "c.html",
                         "--min-reduction", bad)
            assert p.returncode == 2 and "bad_min_reduction" in p.stderr


def test_12_gate_inclusive():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p, env, _ = run_fixture(t, "--min-reduction", "30.0")
        assert p.returncode == 0 and env["gate"]["passed"] is True
        p, env, _ = run_fixture(t, "--min-reduction", "30.000000000001")
        assert p.returncode == 0 and env["gate"]["passed"] is True
        p, env, _ = run_fixture(t, "--min-reduction", "30.0001")
        assert p.returncode == 3 and env["gate"]["passed"] is False
        assert env["verdict"] == "FAIL"


def test_13_rc_law():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p, _, _ = run_fixture(t)
        assert p.returncode == 0
        p = run_tool(write_jsonl(t, ["{oops"]), "--out", t / "c.html")
        assert p.returncode == 2
        p, _, _ = run_fixture(t, "--min-reduction", "40")
        assert p.returncode == 3
        p, _, _ = run_fixture(t, "--min-reduction", "40", "--fail-on-verdict")
        assert p.returncode == 4


def test_14_cli_flags():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        out = t / "deep" / "card.html"
        p = run_tool(FIXTURE, "--out", out)
        assert p.returncode == 0 and out.is_file()
        assert (t / "deep" / "card.json").is_file()  # default sidecar
        env2 = t / "env.json"
        p = run_tool(FIXTURE, "--out", out, "--json", env2)
        assert p.returncode == 0 and env2.is_file()
        q = run_tool(FIXTURE, "--out", out, "--quiet")
        assert q.returncode == 0 and q.stdout == ""
        # default --out: <input stem>.card.html next to the input
        src = t / "x.jsonl"
        src.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
        p = run_tool(src)
        assert p.returncode == 0
        assert (t / "x.card.html").is_file() and (t / "x.card.json").is_file()
        assert "PASS" in p.stdout and "pcsc:" in p.stdout


def test_15_a11y_census():
    with tempfile.TemporaryDirectory() as t:
        _, _, html = run_fixture(Path(t))
        # exactly one http string: the SVG xmlns namespace (zero CDN)
        assert html.count("http://") == 1
        assert 'xmlns="http://www.w3.org/2000/svg"' in html
        assert "<title>pcsc — prompt-cache savings card</title>" in html
        import re
        m = re.search(r'aria-label="([^"]+)"', html)
        assert m and "R squared" in m.group(1)
        assert "<caption>" in html and "</caption>" in html
        thead = html.split("<thead>")[1].split("</thead>")[0]
        assert thead.count("<th ") == thead.count('scope="col"') == 8
        for cell in ("hit ratio", "TTFT uncached (ms)", "reduction (%)",
                     "blended (ms)", "req/day", "saved (s/day)"):
            assert cell in thead


def test_16_fit_degenerate():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = run_tool(write_jsonl(t, [rec("only", 0.5, 100, 50)]),
                     "--out", t / "c.html")
        assert p.returncode == 2 and "bad_fit" in p.stderr
        p = run_tool(write_jsonl(t, [rec("a", 0.5, 100, 50),
                                     rec("b", 0.5, 100, 90)]),
                     "--out", t / "c.html")
        assert p.returncode == 2 and "bad_fit" in p.stderr
        # flat reduction with distinct hits: slope 0, intercept 10, R2 = 1
        p = run_tool(write_jsonl(t, [rec("a", 0.2, 100, 90),
                                     rec("b", 0.8, 100, 90)]),
                     "--out", t / "c.html", "--json", t / "e.json",
                     "--min-reduction", "10")
        assert p.returncode == 0, p.stderr
        env = json.loads((t / "e.json").read_text(encoding="utf-8"))
        assert close(env["pooled"]["slope_pp_per_hit"], 0.0)
        assert close(env["pooled"]["intercept_pct"], 10.0)
        assert close(env["pooled"]["r2"], 1.0)


def test_17_runner_child():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = run_tool(FIXTURE, "--out", t / "card.html", cwd="/")
        assert p.returncode == 0, p.stderr
        assert "PASS" in p.stdout and "pcsc:" in p.stdout
        assert "mean_reduction=30%" in p.stdout
        assert (t / "card.html").is_file() and (t / "card.json").is_file()


def _all():
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    fails = 0
    for name, fn in tests:
        try:
            fn()
            print(f"ok   {name}")
        except AssertionError as e:
            fails += 1
            print(f"FAIL {name}: {e}")
        except Exception as e:  # noqa: BLE001
            fails += 1
            print(f"ERR  {name}: {type(e).__name__}: {e}")
    print(f"{len(tests) - fails} passed, {fails} failed")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(_all())