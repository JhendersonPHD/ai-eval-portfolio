"""Wave-273 showcase battery — pins site/dom-action-replay-validator.html.

Pins the laws: dark theme, zero-CDN, census/findings/sha/verdict parity with
runs/dom-action-replay-validator/result.json, truncation banner, pill-filter
structure, Markdown-report census parity, sitemap registration, head meta,
landmarks, breakpoint, headings, og description parity, laws section, and
the CLI re-render determinism law. 17 pins, offline + deterministic.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # ops/evals
REPO = HERE.parent.parent                       # ai-eval-portfolio
PAGE = REPO / "site" / "dom-action-replay-validator.html"
RUNS = REPO / "runs" / "dom-action-replay-validator"
ENV = RUNS / "result.json"
REPORT = RUNS / "report.md"
EXAMPLE = HERE / "dom_action_replay_example.json"
CLI = HERE / "dom_action_replay_validator.py"


def _page():
    assert PAGE.exists(), "showcase page missing"
    return PAGE.read_text()


def _env():
    return json.loads(ENV.read_text())


def test_page_exists_dark_theme():
    t = _page()
    assert '<html lang="en" data-theme="dark">' in t
    assert "DOM Action Replay Validator" in t


def test_zero_cdn_law():
    t = _page()
    assert "<script src" not in t
    assert 'rel="stylesheet"' not in t
    assert "<img" not in t
    style = t.split("<style>", 1)[1].split("</style>", 1)[0]
    assert "url(" not in style
    assert "@import" not in style
    assert "fonts.googleapis" not in t


def test_findings_parity():
    t, env = _page(), _env()
    assert len(env["findings"]) == 9
    for f in env["findings"]:
        assert (f'<td>{f["order"]}</td><td>{f["step_id"]}</td>'
                f'<td>{f["timestamp"]}</td>') in t, f"finding {f['order']}"
        assert f["detail"] in t, f"detail of finding {f['order']}"
    for kind, n in (("missing_target", 1), ("duplicate_timestamp", 4),
                    ("unreachable", 4)):
        assert t.count(f'data-defect="{kind}"') == n, kind


def test_census_parity():
    t, env = _page(), _env()
    c = env["census"]
    for key in ("steps", "defects", "missing_target", "duplicate_timestamp",
                "unreachable"):
        assert f'<th scope="row">{key}</th><td>{c[key]}' in t, key
    assert t.count("bar-track") >= 4  # css class + 3 bars


def test_sha_provenance():
    t, env = _page(), _env()
    assert env["markdown_sha256"][:12] in t  # eb0e6fee7fe6
    assert env["trace_id"] in t
    assert env["schema"] in t


def test_verdict_parity():
    t, env = _page(), _env()
    assert env["census"]["verdict"] == "FAIL"
    assert "verdict: FAIL" in t
    assert "--fail-on-verdict" in t  # exit-code law documented


def test_truncation_banner():
    t, env = _page(), _env()
    assert "findings truncated: top 3 of 9 shown, 6 dropped" in t
    assert env["top_n"] == 3 and env["findings_kept"] == 3
    assert env["findings_dropped"] == 6
    assert "top_n=3" in t and "findings_kept=3" in t
    assert "findings_dropped=6" in t


def test_pill_filter_law():
    t = _page()
    for f in ("all", "missing_target", "duplicate_timestamp", "unreachable"):
        assert f'data-filter="{f}"' in t, f
    assert 'aria-pressed="true"' in t and 'aria-pressed="false"' in t
    assert "<script>" in t and 'querySelectorAll("[data-filter]")' in t


def test_rerender_sha_matches(tmp_path):
    env = _env()
    # the committed report.md was rendered WITH --top-n 3 (envelope top_n=3);
    # the re-render law reproduces it byte-for-byte.
    assert env["top_n"] == 3
    out = tmp_path / "darv-report.md"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                        "--top-n", "3", "--out", str(out), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert hashlib.sha256(out.read_bytes()).hexdigest() == env["markdown_sha256"]
    assert out.read_text(encoding="utf-8") == REPORT.read_text(encoding="utf-8")
    out.unlink()


def test_report_md_census_parity():
    t = REPORT.read_text(encoding="utf-8")
    page = _page()
    for cell in ("s3, s4, s7, s8", "s5, s6, s7, s8"):
        assert cell in t and cell in page, cell
    # the MD findings table rows (order/step/timestamp/defect) all appear on
    # the page's findings table too
    for line in t.splitlines():
        if line.startswith("| 1 |") or line.startswith("| 9 |"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            assert cells[1] in page and cells[3] in page


def test_sitemap_registered():
    sm = (REPO / "site" / "sitemap.xml").read_text()
    # census of GIT-TRACKED site html (matches every checker's pages
    # census; robust against untracked scratch files like site/page.html).
    tracked = subprocess.run(["git", "ls-files", "site"],
                             capture_output=True, text=True,
                             cwd=REPO).stdout.splitlines()
    htmls = sum(1 for f in tracked if f.endswith(".html"))
    assert "dom-action-replay-validator.html" in sm
    assert sm.count("<loc>") == htmls


def test_head_meta():
    t = _page()
    for needle in ('<meta charset="utf-8">', 'name="viewport"',
                   'name="description"', 'rel="canonical"',
                   'og:title', 'og:description', 'og:type', 'og:url',
                   'og:image', 'twitter:card', 'twitter:title',
                   'twitter:description', 'twitter:image', 'application/ld+json',
                   "<title>"):
        assert needle in t, needle


def test_landmarks():
    t = _page()
    assert '<nav aria-label="Showcase navigation">' in t
    assert "<main>" in t and "</main>" in t
    assert "<footer>" in t and "</footer>" in t
    assert (REPO / "site" / "index.html").exists()


def test_breakpoint():
    style = _page().split("<style>", 1)[1].split("</style>", 1)[0]
    assert "@media" in style


def test_headings():
    t = _page()
    assert t.count("<h1") == 1
    h1 = t.split("<h1", 1)[1].split("</h1>", 1)[0]
    assert h1.strip().strip(">").strip()
    assert t.count("<h2") >= 4


def test_og_description_parity():
    t = _page()
    meta = t.split('<meta name="description" content="', 1)[1].split('"', 1)[0]
    og = t.split('<meta property="og:description" content="', 1)[1].split('"', 1)[0]
    tw = t.split('<meta name="twitter:description" content="', 1)[1].split('"', 1)[0]
    assert meta == og == tw
    assert len(meta) > 80


def test_laws_section():
    t = _page()
    for law in ("CENSUS PARITY", "FINDINGS PARITY", "TRUNCATION BANNER",
                "PILL FILTER", "VERDICT"):
        assert law in t, law
    assert "artclick.substack.com" in t  # live citation