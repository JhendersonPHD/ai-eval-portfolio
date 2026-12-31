"""Wave 1027: per-type required-field checks in check_anchor_jsonld.

Walkthrough pages carry @graph entries of type SoftwareApplication,
VideoObject and BreadcrumbList. The pre-1027 checker only verified
@type presence; these tests pin the required-field contract.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_anchor_jsonld as caj  # noqa: E402


def _site(tmp_path, doc):
    site = tmp_path / "site"
    site.mkdir()
    (site / "walk.html").write_text(
        '<script type="application/ld+json">%s</script>' % json.dumps(doc),
        encoding="utf-8")
    return site


def _graph(*entries):
    return {"@context": "https://schema.org", "@graph": list(entries)}


def test_valid_walkthrough_graph_clean(tmp_path):
    site = _site(tmp_path, _graph(
        {"@type": "SoftwareApplication", "name": "Demo App"},
        {"@type": "VideoObject", "name": "Walkthrough", "contentUrl": "https://x/v.mp4"},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "item": {"@id": "https://x/"}},
            {"@type": "ListItem", "position": 2, "item": "https://x/walk.html"},
        ]},
    ))
    assert caj.check_jsonld(site)["findings"] == []


def test_video_missing_content_url_flagged(tmp_path):
    site = _site(tmp_path, _graph({"@type": "VideoObject", "name": "V"}))
    codes = [(f[2], f[3]) for f in caj.check_jsonld(site)["findings"]]
    assert ("missing-field", "graph[0].contentUrl") in codes


def test_app_missing_name_flagged(tmp_path):
    site = _site(tmp_path, {"@type": "SoftwareApplication", "applicationCategory": "Dev"})
    assert ("missing-field", "node.name") in [(f[2], f[3]) for f in caj.check_jsonld(site)["findings"]]


def test_breadcrumb_positions_must_be_1_to_n(tmp_path):
    site = _site(tmp_path, _graph({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 2, "item": "https://x/"},
    ]}))
    assert ("bad-position", "graph[0].itemListElement[0].position") in \
        [(f[2], f[3]) for f in caj.check_jsonld(site)["findings"]]


def test_graph_container_bad_type_now_checked(tmp_path):
    doc = {"@context": "https://schema.org", "@type": "", "@graph": []}
    site = _site(tmp_path, doc)
    assert ("bad-type", "''") in [(f[2], f[3]) for f in caj.check_jsonld(site)["findings"]]


def test_howto_steps_required(tmp_path):
    site = _site(tmp_path, {"@type": "HowTo", "name": "Do it", "step": [
        {"@type": "HowToStep", "position": 1, "name": "First"},
        {"@type": "HowToStep", "position": 2},
    ]})
    assert ("missing-field", "node.step[1].name/text") in \
        [(f[2], f[3]) for f in caj.check_jsonld(site)["findings"]]
