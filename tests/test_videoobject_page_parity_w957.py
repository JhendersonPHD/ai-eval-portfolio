"""W957: every <video poster> must have a matching VideoObject thumbnailUrl."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_videoobject_page_parity_w957 import check_page  # noqa: E402

LD = ('<script type="application/ld+json">'
      '{"@context": "https://schema.org", "@type": "VideoObject", '
      '"name": "Demo", "thumbnailUrl": "https://example.com/media/demo-30s.webp", '
      '"contentUrl": "https://example.com/media/demo-30s.mp4", '
      '"uploadDate": "2026-12-23", "duration": "PT30S"}</script>')


def test_real_site_clean():
    for p in sorted((ROOT / "site").rglob("*.html")):
        assert check_page(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name


def test_matching_poster_passes():
    page = '<video poster="media/demo-30s.webp"><source src="media/demo-30s.mp4"></video>' + LD
    assert check_page(page) == []


def test_dotdot_poster_normalized():
    page = '<video poster="../media/demo-30s.webp"></video>' + LD
    assert check_page(page) == []


def test_missing_ld_flagged():
    assert check_page('<video poster="media/demo-30s.webp"></video>') == \
        ["<video poster> media/demo-30s.webp has no VideoObject thumbnailUrl on page"]


def test_graph_node_counts():
    graph = ('<script type="application/ld+json">{"@context": "https://schema.org", '
             '"@graph": [{"@type": "VideoObject", "name": "Demo", '
             '"thumbnailUrl": "https://example.com/media/demo-30s.webp"}]}</script>')
    assert check_page('<video poster="media/demo-30s.webp"></video>' + graph) == []


def test_no_video_page_ignored():
    assert check_page("<p>no video here</p>") == []


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_videoobject_page_parity_w957.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "checked 148 pages" in r.stdout
