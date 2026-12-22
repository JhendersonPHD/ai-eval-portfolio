#!/usr/bin/env python3
"""test_grounding_confusion_gallery_pins.py — 24 pins for
grounding_confusion_gallery.py (wave 207).

Law-side pins (schema/title, zero-CDN/offline, determinism, envelope counts,
per-card IoU/verdict exactness, card/badge/box counts, a11y aria labels,
escape law, IoU display law, print law, summary law, grid law, threshold
boundary law, FN law, bytes/sha, snippet, quiet, receipt, dogfood drift,
footer) + fail-closed validation pins. Harness mirrors the w204/w205/w206
pin suites.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "grounding_confusion_gallery.py"
EXAMPLE = ROOT / "tools" / "grounding_confusion_gallery_example.json"
RUNS = ROOT / "runs" / "grounding-confusion-gallery"


def _tool():
    spec = importlib.util.spec_from_file_location("gcf_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def doc():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _mut(d, **kw):
    d2 = json.loads(json.dumps(d))
    d2.update(kw)
    return d2


def _tmp(tmp_path, d):
    p = tmp_path / "doc.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def run(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args),
                          capture_output=True, text=True, cwd=str(ROOT))


def page_of(d=None):
    dd = d if d is not None else doc()
    return _tool().render_page(dd)


def env_of(d=None):
    dd = d if d is not None else doc()
    parsed, err = _tool().parse_doc(dd)
    assert err is None, err
    return _tool().build_envelope(parsed)


# ---------------------------------------------------------------- law pins

def test_pin01_schema_and_title():
    env = env_of()
    page = page_of()
    assert env["schema"] == "l3-portfolio/grounding-confusion-gallery/v1"
    assert ("<title>Grounding Confusion Gallery &amp; Cards"
            " &lt;v1&gt;</title>") in page


def test_pin02_zero_cdn_offline_law():
    page = page_of()
    for law in ("<link", "src=", "@import", "http", "<img", "url("):
        assert law not in page, law
    assert "xmlns" not in page


def test_pin03_determinism_law():
    assert page_of() == page_of()
    assert _tool().render_grid(doc()) == _tool().render_grid(doc())


def test_pin04_envelope_counts():
    env = env_of()
    assert env["n_cards"] == 4
    assert env["counts"] == {"tp": 2, "fp": 1, "fn": 1}
    assert env["iou_threshold"] == 0.5


def test_pin05_per_card_iou_verdict_law():
    env = env_of()
    got = [(c["id"], c["iou"], c["verdict"]) for c in env["cards"]]
    assert got == [("card-a", 0.849, "TP"), ("card-b", 0.28, "FP"),
                   ("card-c", 0.0, "FN"), ("card-d", 1.0, "TP")]


def test_pin06_card_count_law():
    page = page_of()
    assert page.count('class="gcf-card"') == 4
    for k in range(4):
        assert 'id="gcf-card-%d"' % k in page


def test_pin07_badge_law():
    page = page_of()
    # CSS defines .gcf-badge once; count the 4 markup occurrences only
    assert page.count('class="gcf-badge gcf-') == 4
    assert page.count('class="gcf-badge gcf-tp"') == 2
    assert page.count('class="gcf-badge gcf-fp"') == 1
    assert page.count('class="gcf-badge gcf-fn"') == 1
    # badge TEXT carries identity (color never alone)
    assert '>TP</span>' in page and '>FP</span>' in page \
        and '>FN</span>' in page


def test_pin08_box_count_law():
    page = page_of()
    assert page.count('class="gcf-gt"') == 4
    assert page.count('class="gcf-pred"') == 3   # card-c has no pred


def test_pin09_a11y_aria_law():
    page = page_of()
    assert page.count('role="img"') == 4
    assert 'aria-label="Card card-a: TP. IoU 0.849. Dog &lt;b&gt; on couch' \
        in page
    assert "Card card-c: FN. IoU 0.0." in page


def test_pin10_escape_law():
    page = page_of()
    assert "Dog &lt;b&gt; on couch" in page
    assert "Dog <b> on couch" not in page
    assert "Cat &amp; hat" in page and "Cat & hat" not in page


def test_pin11_iou_display_law():
    page = page_of()
    assert "IoU 0.849 &ge; 0.5" in page
    assert "IoU 0.28 &lt; 0.5" in page
    assert "IoU 1.0 &ge; 0.5" in page
    assert "IoU 0.0 (no prediction)" in page


def test_pin12_print_law():
    page = page_of()
    assert "@media print" in page
    assert "background:#fff" in page


def test_pin13_summary_law():
    page = page_of()
    assert "4 cards: 2 TP, 1 FP, 1 FN @ IoU &ge; 0.5." in page


def test_pin14_grid_law():
    page = page_of()
    assert page.count('class="gcf-grid"') == 1
    assert page.count("<figure") == 4
    assert page.count("</figure>") == 4


def test_pin15_error_law(tmp_path):
    cases = [
        ([], "bad_schema"),
        (_mut(doc(), cards=[]), "no_cards"),
        (_mut(doc(), iou_threshold=1.5), "bad_threshold"),
        (_mut(doc(), iou_threshold="x"), "bad_threshold"),
        (_mut(doc(), cards=[{"id": "z", "caption": "c",
                             "boxes": [{"kind": "pred", "x": 0, "y": 0,
                                        "w": 5, "h": 5}]}]), "no_gt"),
        (_mut(doc(), cards=[{"id": "z", "caption": "c",
                             "boxes": [{"kind": "gt", "x": 0, "y": 0,
                                        "w": 5, "h": 5},
                                       {"kind": "gt", "x": 1, "y": 1,
                                        "w": 5, "h": 5}]}]), "dup_kind"),
        (_mut(doc(), iou_threshold=-0.5), "bad_threshold"),
        (_mut(doc(), cards=[{"id": "dup", "caption": "c",
                             "boxes": [{"kind": "gt", "x": 0, "y": 0,
                                        "w": 5, "h": 5}]},
                            {"id": "dup", "caption": "c",
                             "boxes": [{"kind": "gt", "x": 0, "y": 0,
                                        "w": 5, "h": 5}]}]), "dup_id"),
        (_mut(doc(), cards=[{"id": "z", "caption": "c",
                             "boxes": [{"kind": "gt", "x": 0, "y": 0,
                                        "w": 0, "h": 5}]}]), "bad_coords"),
        (_mut(doc(), cards=[{"id": "z", "caption": "c",
                             "boxes": [{"kind": "maybe", "x": 0, "y": 0,
                                        "w": 5, "h": 5}]}]), "bad_boxes"),
    ]
    for d, want in cases:
        r = run(str(_tmp(tmp_path, d)))
        assert r.returncode == 3, want
        assert want in r.stderr, (want, r.stderr)


def test_pin16_bytes_sha_law():
    r = run(str(EXAMPLE), "--json")
    env = json.loads(r.stdout)
    page = page_of()
    blob = page.encode("utf-8")
    assert env["html_bytes"] == len(blob)
    assert env["html_sha256"] == hashlib.sha256(blob).hexdigest()


def test_pin17_threshold_boundary_law():
    d = _mut(doc(), iou_threshold=0.9)
    env = env_of(d)
    assert env["counts"] == {"tp": 1, "fp": 2, "fn": 1}
    got = [(c["id"], c["verdict"]) for c in env["cards"]]
    assert got == [("card-a", "FP"), ("card-b", "FP"), ("card-c", "FN"),
                   ("card-d", "TP")]
    page = page_of(d)
    assert "1 TP, 2 FP, 1 FN" in page


def test_pin18_fn_law():
    page = page_of()
    # card-c figure block has no pred rect
    fig = page.split('id="gcf-card-2"')[1].split("</figure>")[0]
    assert "gcf-pred" not in fig
    assert "gcf-fn" in fig and ">FN</span>" in fig
    assert "no prediction" in fig


def test_pin19_snippet_law():
    r = run(str(EXAMPLE), "--snippet")
    assert r.returncode == 0
    assert '<div class="gcf-grid">' in r.stdout
    assert "<!doctype" not in r.stdout
    assert "<footer>" not in r.stdout


def test_pin20_quiet_law():
    r = run(str(EXAMPLE), "--quiet")
    assert r.returncode == 0
    assert r.stdout == ""


def test_pin21_receipt_law(tmp_path):
    r = run(str(EXAMPLE), "--out", str(tmp_path / "o"), "--json")
    assert r.returncode == 0
    assert "gcf: wrote" in r.stderr
    assert (tmp_path / "o" / "preview.html").exists()
    assert (tmp_path / "o" / "results.json").exists()
    env = json.loads((tmp_path / "o" / "results.json").read_text())
    assert env["counts"] == {"tp": 2, "fp": 1, "fn": 1}


@pytest.mark.skipif(not (RUNS / "preview.html").exists(),
                    reason="dogfood not run yet")
def test_pin22_dogfood_drift_law():
    on_disk = (RUNS / "preview.html").read_text(encoding="utf-8")
    assert on_disk == page_of()


def test_pin23_footer_law():
    page = page_of()
    assert "grounding-confusion-gallery v1" in page
    assert "zero-CDN" in page and "offline-printable" in page


def test_pin24_iou_math_law():
    t = _tool()
    gt = {"kind": "gt", "x": 0, "y": 0, "w": 10, "h": 10}
    b = {"kind": "pred", "x": 5, "y": 0, "w": 10, "h": 10}
    assert abs(t.iou(gt, b) - (50.0 / 150.0)) < 1e-9
    far = {"kind": "pred", "x": 20, "y": 0, "w": 10, "h": 10}
    assert t.iou(gt, far) == 0.0
    assert t.classify({"boxes": [gt]}, 0.5) == ("FN", 0.0)
    assert t.classify({"boxes": [gt, dict(gt, kind="pred")]}, 0.5) \
        == ("TP", 1.0)