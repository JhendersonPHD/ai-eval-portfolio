"""W847: videos.html exec-summary claims == catalog == JSON-LD VideoObjects.

Guards the W843 exec-summary numbers (47 / 24 thirty-second / 22 twelve-second)
against silent drift in the #videos-catalog JSON and the ld+json @graph.
"""
import json
import re
from collections import Counter
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
HTML = (SITE / "videos.html").read_text(encoding="utf-8")


def _catalog():
    return json.loads(re.search(
        r'<script type="application/json" id="videos-catalog">(.*?)</script>',
        HTML, re.S).group(1))


def _video_objects():
    ld = json.loads(re.search(
        r'<script type="application/ld\+json">(.*?)</script>', HTML, re.S).group(1))
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("@type") == "VideoObject":
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(ld)
    return out


def test_exec_summary_counts_match_catalog():
    m = re.search(r'<section class="exec-summary".*?</section>', HTML, re.S)
    assert m, "exec-summary missing"
    assert "47" in m.group(0) and "24 thirty-second" in m.group(0) \
        and "22 twelve-second" in m.group(0)
    cat = _catalog()
    assert len(cat) == 47
    counts = Counter(c for it in cat for c in it.get("categories", []))
    assert counts["explainer-30s"] == 24, counts
    assert counts["hook-12s"] == 22, counts


def test_jsonld_videoobjects_match_catalog():
    cat, vos = _catalog(), _video_objects()
    assert len(vos) == len(cat) == 47
    for vo in vos:
        assert vo.get("duration") and vo.get("uploadDate") and vo.get("contentUrl"), vo
    for it in cat:
        assert it.get("mp4") and it.get("poster") and it.get("duration_s"), it["slug"]


def test_chip_counts_match_catalog():
    counts = Counter(c for it in _catalog() for c in it.get("categories", []))
    for key, label in (("explainer-30s", "30s Explainers"),
                       ("hook-12s", "12s Hooks"),
                       ("social-captioned", "Social Captioned"),
                       ("flagship", "Flagship Systems")):
        m = re.search(rf'data-filter="{key}"[^>]*>([^<]*)<span class="vh-chip-count">(\d+)</span>',
                      HTML)
        assert m, key
        assert int(m.group(2)) == counts[key], (key, m.group(2), counts[key])
