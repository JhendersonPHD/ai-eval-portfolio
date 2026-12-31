"""Wave 380 — exactly one non-empty h1, first heading."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_single_h1_w380 import check_text, check_dir  # noqa: E402

CLEAN = "<html><body><h1>Real title</h1><h2>Section</h2><p>x</p></body></html>"


def test_real_site_ok():
    root = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(root) == []


def test_clean_fixture_passes():
    assert check_text("x.html", CLEAN) == []


def test_no_h1_flagged():
    assert check_text("x.html", "<html><body><h2>Section</h2></body></html>") == [
        "x.html:FIRST_HEADING_NOT_H1:h2", "x.html:NO_H1"]


def test_multiple_h1_flagged():
    bad = "<html><body><h1>One</h1><h2>S</h2><h1>Two</h1></body></html>"
    assert check_text("x.html", bad) == ["x.html:MULTIPLE_H1:2"]


def test_empty_h1_flagged():
    assert check_text("x.html", "<html><body><h1>  </h1></body></html>") == ["x.html:EMPTY_H1"]


def test_h1_in_script_and_comment_ignored():
    ok = ("<html><head><script>var s='<h1>fake</h1>';</script></head>"
          "<body><!-- <h1>also fake</h1> --><h1>Real</h1></body></html>")
    assert check_text("x.html", ok) == []
