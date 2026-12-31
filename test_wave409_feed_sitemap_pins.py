"""Wave-409 pins: --check-sitemap cross-link audit on the feed builder.

Laws pinned: the clean tree audits rc 0 with every emitted feed URL
resolving; a dangling URL yields rc 1 + the missing list; the three
resolution classes (site page on disk, sitemap <loc>, tracked GitHub blob
file) each resolve; unknown hosts miss; video:*_loc sitemap tags are not
page locs; the CLI flag never writes feed.xml; and _feed_urls covers every
raw URL class in the committed feed.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILDER = ROOT / "scripts" / "build_walkthrough_release_feed.py"
BASE = "https://jonathonhendersonphd.com"
GITHUB = "https://github.com/JhendersonPHD/ai-eval-portfolio"


def _load():
    spec = importlib.util.spec_from_file_location("w409_feed_builder", BUILDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _load()
FEED = (ROOT / "site" / "feed.xml").read_text(encoding="utf-8")


def _tree(tmp_path: Path, *, page: str | None = None,
          locs: tuple[str, ...] = (), feed_urls: tuple[str, ...] = ()) -> Path:
    """Tiny synthetic repo tree: site/{index.html,[page],sitemap.xml,feed.xml}."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<html></html>", encoding="utf-8")
    if page:
        (site / page).write_text("<html></html>", encoding="utf-8")
    url_rows = "".join(f"  <url><loc>{u}</loc></url>" for u in locs)
    video_row = (
        "  <url><loc>https://x.test/m.mp4</loc><video:video>"
        "<video:thumbnail_loc>https://x.test/t.webp</video:thumbnail_loc>"
        "</video:video></url>"
    )
    (site / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        ' xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">\n'
        f"{url_rows}\n{video_row}\n</urlset>\n",
        encoding="utf-8",
    )
    entries = "".join(
        f"  <entry><id>{u}</id><title>t</title>"
        f'<link href="{u}" rel="alternate" type="text/html"/>'
        "<updated>2026-01-01T00:00:00Z</updated>"
        '<summary type="text">s</summary></entry>\n'
        for u in feed_urls
    )
    (site / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <id>{BASE}/feed.xml</id>\n"
        f'  <link href="{BASE}/feed.xml" rel="self" type="application/atom+xml"/>\n'
        f'  <link href="{BASE}/" rel="alternate" type="text/html"/>\n'
        "  <updated>2026-01-01T00:00:00Z</updated>\n"
        f"  <author><name>n</name><email>e@x.test</email><uri>{BASE}/</uri></author>\n"
        f"{entries}"
        "</feed>\n",
        encoding="utf-8",
    )
    return tmp_path


def test_p1_clean_tree_audits_clean():
    result = B.check_sitemap(ROOT)
    assert result["check_sitemap"] is True
    assert result["missing"] == []
    assert result["urls"] >= 45  # feed-level URLs + 45 entry ids/links


def test_p2_dangling_url_yields_missing_list(tmp_path):
    tree = _tree(tmp_path, feed_urls=(f"{BASE}/ghost.html",))
    result = B.check_sitemap(tree)
    assert result["missing"] == [f"{BASE}/ghost.html"]


def test_p3_three_resolution_classes(tmp_path):
    tree = _tree(
        tmp_path,
        page="real.html",
        locs=(f"{BASE}/sitemap-only.html",),
        feed_urls=(
            f"{BASE}/real.html",                             # site page on disk
            f"{BASE}/sitemap-only.html",                     # sitemap <loc>, no file
            f"{BASE}/",                                       # root -> index.html
            f"{GITHUB}/blob/main/site/feed.xml#anchor",       # tracked blob file
        ),
    )
    assert B.check_sitemap(tree)["missing"] == []


def test_p4_unknown_host_misses(tmp_path):
    tree = _tree(tmp_path, feed_urls=("https://cdn.other.test/x.html",))
    assert B.check_sitemap(tree)["missing"] == ["https://cdn.other.test/x.html"]


def test_p5_video_loc_tags_are_not_page_locs(tmp_path):
    tree = _tree(tmp_path, feed_urls=("https://x.test/t.webp",))
    assert B.check_sitemap(tree)["missing"] == ["https://x.test/t.webp"]


def test_p6_cli_rc0_json_and_never_writes():
    before = (ROOT / "site" / "feed.xml").read_bytes()
    p = subprocess.run(
        [sys.executable, str(BUILDER), "--check-sitemap"],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout.strip().splitlines()[-1])
    assert set(payload) == {"check_sitemap", "urls", "missing"}
    assert payload["check_sitemap"] is True
    assert payload["missing"] == []
    assert payload["urls"] >= 45
    assert (ROOT / "site" / "feed.xml").read_bytes() == before


def test_p7_cli_rc1_on_missing(tmp_path, monkeypatch):
    tree = _tree(tmp_path, feed_urls=(f"{BASE}/ghost.html",))
    monkeypatch.setattr(B, "ROOT", tree)
    assert B.main(["--check-sitemap"]) == 1


def test_p8_audit_covers_every_raw_url_class():
    collected = set(B._feed_urls(FEED))
    for pattern in (r'href="([^"]+)"', r"<id>([^<]+)</id>", r"<uri>([^<]+)</uri>"):
        for u in re.findall(pattern, FEED):
            assert u in collected, u