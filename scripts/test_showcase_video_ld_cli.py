import json, subprocess, sys
from pathlib import Path

CLI = Path(__file__).with_name("showcase_video_ld_cli.py")
GOOD = {
    "@context": "https://schema.org",
    "@type": "VideoObject",
    "name": "Kappa agreement walkthrough",
    "description": "How two annotators were calibrated on the eval set.",
    "uploadDate": "2026-12-20T10:00:00Z",
    "duration": "PT3M30S",
    "thumbnailUrl": ["https://example.com/posters/kappa.jpg"],
    "contentUrl": "https://example.com/videos/kappa.mp4",
    "publisher": {"@type": "Organization", "name": "AI Eval Portfolio"},
}


def page(payload, *, graph=False, raw=None):
    body = raw if raw is not None else json.dumps({"@context": "https://schema.org", "@graph": [payload]} if graph else payload)
    return f'<html><head><script type="application/ld+json">{body}</script></head></html>'


def run(tmp_path, html):
    p = tmp_path / "page.html"
    p.write_text(html, encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), str(p), "--json"], capture_output=True, text=True)
    return r, json.loads(r.stdout)[0] if r.stdout else None


def test_good_videoobject_passes(tmp_path):
    r, d = run(tmp_path, page(GOOD))
    assert r.returncode == 0 and d["errors"] == [] and d["video_objects"] == 1


def test_graph_and_type_array_found(tmp_path):
    payload = dict(GOOD, **{"@type": ["VideoObject", "MediaObject"]})
    r, d = run(tmp_path, page(payload, graph=True))
    assert r.returncode == 0 and d["video_objects"] == 1


def test_missing_required_set(tmp_path):
    r, d = run(tmp_path, page({"@context": "https://schema.org", "@type": "VideoObject"}))
    laws = {e["law"] for e in d["errors"]}
    assert r.returncode == 1
    assert {"V4", "V5", "V6", "V8", "V10", "V12"} <= laws


def test_value_semantics_not_shape(tmp_path):
    bad = dict(GOOD, uploadDate="2026-13-45T99:99Z", duration="3:30",
               thumbnailUrl="https://example.com/p.jpg", contentUrl="http://example.com/v.mp4")
    r, d = run(tmp_path, page(bad))
    laws = {e["law"] for e in d["errors"]}
    assert {"V7", "V9", "V11", "V13"} <= laws
    assert "V6" not in laws and "V8" not in laws  # present, just invalid


def test_no_videoobject_bad_json_no_context(tmp_path):
    r, d = run(tmp_path, page({"@context": "https://schema.org", "@type": "Article", "name": "x"}))
    assert any(e["law"] == "V1" for e in d["errors"])
    r, d = run(tmp_path, page(None, raw="{not json"))
    assert any(e["law"] == "V2" for e in d["errors"])
    noctx = dict(GOOD)
    del noctx["@context"]
    r, d = run(tmp_path, page(noctx))
    assert any(e["law"] == "V3" for e in d["errors"])


def test_duration_zero_and_publisher_shape(tmp_path):
    r, d = run(tmp_path, page(dict(GOOD, duration="PT0S")))
    assert any(e["law"] == "V9" for e in d["errors"])
    r, d = run(tmp_path, page(dict(GOOD, publisher="AI Eval Portfolio")))
    assert any(e["law"] == "V14" for e in d["errors"])


def test_missing_file_rc2(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.html")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "error:" in r.stderr
