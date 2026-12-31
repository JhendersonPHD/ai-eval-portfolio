import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("index.html", "proof-matrix.html", "recruiter-pack.html")}
CMDS = ("python3 run_all_benchmarks.py --summary",
        "pytest -q && pytest -q matcher-bench/tests",
        "python3 ../build/preflight_publish_audit.py --dry-run")


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0, "audit-90s block missing"
    return html[i:i + 12000]


def test_index_has_audit90_block_like_proof_matrix():
    seg = _audit90(PAGES["index.html"])
    assert 'class="audit90 audit90-compact"' in seg
    assert 'id="audit-90s-copy-all"' in seg


def test_all_three_pages_share_copy_cmd_and_expect():
    copies = set()
    for name, html in PAGES.items():
        seg = _audit90(html)
        m = re.search(r'data-copy-cmd="([^"]+)"', seg)
        assert m, name
        copies.add(m.group(1).replace("&#10;", "\n").replace("&amp;", "&"))
        for cmd in CMDS[:2]:
            assert cmd.replace("&", "&amp;") in seg, (name, cmd)
        assert "build/preflight_publish_audit.py --dry-run" in seg or "scripts/check_leak_hygiene.py --json" in seg, name
        assert "3 not-reproducible" in seg and "14 reproduced" in seg, name
        assert "498 passed" in seg and "PREFLIGHT AUDIT: findings listed" in seg, name
    assert len(copies) == 1 and copies.pop().splitlines() == list(CMDS)


def test_index_block_is_before_demo_and_air_gapped():
    html = PAGES["index.html"]
    assert html.find('id="audit-90s"') < html.find('<section id="demo">')
    seg = _audit90(html)
    assert "GlassThorn" not in seg and "ZWork" not in seg
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", seg)
