"""W950: five-way snippet alignment — commands, Expect proximity, JSON footnote."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card_five_way_snippets import check_page  # noqa: E402

CARD = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
C1, C2, C3 = CARD["commands"]
E1, E2, E3 = CARD["expect"]
fn = CARD["footnote"]
# W437: derived, not the frozen literal "(6,171 in tests/ + 5 ...)". The
# sanctioned updater rewrites the JSON footnote with the pages every re-stamp;
# a literal here turns red on every census bump (sibling drift law).
FOOT = (f"({fn['tests_collected']:,} in tests/ + {fn['matcher_bench_collected']} "
        f"in matcher-bench/tests, measured {fn['measured_date']})")


def _combined():
    return (f"<pre><code>{C1}\n{C2}\n{C3}</code></pre>"
            f"<p>Expect: <code>{E1}</code> <code>{E2}</code> <code>{E3}</code></p>"
            f"<p>Footnote: {FOOT}</p>")


def _split():
    return "".join(
        f'<pre class="audit90-cmd"><code>{c.replace("&", "&amp;")}</code></pre>'
        f'<div class="audit90-out">Expect: {e}</div>' for c, e in zip(CARD["commands"], CARD["expect"])
    ) + f"<p>Footnote: {FOOT}</p>"


def test_real_site_clean():
    for name in ["index.html", "proof-matrix.html", "recruiter-pack.html",
                 "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]:
        assert check_page((ROOT / "site" / name).read_text(), CARD) == [], name


def test_combined_and_split_blocks_both_pass():
    assert check_page(_combined(), CARD) == []
    assert check_page(_split(), CARD) == []


def test_reordered_and_duplicate_commands_flagged():
    bad = _combined().replace(C1 + "\n" + C2, C2 + "\n" + C1)
    assert any("command sequence" in i for i in check_page(bad, CARD))
    dup = _combined().replace("</code></pre>", f"\n{C1}</code></pre>", 1)
    assert any("command sequence" in i for i in check_page(dup, CARD))


def test_expect_beyond_proximity_flagged():
    far = (f"<pre><code>{C1}</code></pre>" + "x" * 1300 +
           f"<p>Expect: {E1}</p><p>Footnote: {FOOT}</p>")
    assert any("within 1200" in i for i in check_page(far, CARD))


def test_stale_second_footnote_flagged():
    stale = _combined() + "<p>Also: (6,000 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31)</p>"
    assert any("collect mention" in i for i in check_page(stale, CARD))


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_five_way_snippets.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK  ") == 5
