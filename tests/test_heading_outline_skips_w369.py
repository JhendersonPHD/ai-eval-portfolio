"""Wave 369 — heading-outline skip detector."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_heading_outline_skips_w369 import check_dir, check_text, main  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_heading_outline_skips_w369.py"


def test_h1_to_h3_flagged_h2_to_h2_ok():
    assert check_text("x.html", "<h1>A</h1><h3>B</h3>") == ["x.html:HEADING_SKIP:h1->h3"]
    assert check_text("x.html", "<h1>") == []
    assert check_text("x.html", "<h1>A</h1><h2>B</h2><h3>C</h3>") == []


def test_shallower_and_first_heading_never_flagged():
    assert check_text("x.html", "<h3>A</h3><h1>B</h1>") == []
    assert check_text("x.html", "<h2>A</h2><h1>B</h1><h2>C</h2>") == []


def test_script_style_and_comment_headings_ignored():
    html = ("<h1>A</h1><script>var s='<h4>x</h4>';</script>"
            "<!-- <h5>hidden</h5> --><style>/* <h6> */</style><h2>B</h2>")
    assert check_text("x.html", html) == []


def test_check_dir_and_cli(tmp_path):
    (tmp_path / "bad.html").write_text("<h1>A</h1><h4>B</h4>", encoding="utf-8")
    (tmp_path / "good.html").write_text("<h1>A</h1><h2>B</h2>", encoding="utf-8")
    assert check_dir(tmp_path) == ["bad.html:HEADING_SKIP:h1->h4"]
    assert main(["--dir", str(tmp_path)]) == 1
    assert main(["--dir", str(tmp_path / "missing")]) == 2


def test_real_site_has_no_skips():
    site = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(site) == []
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0 and "HEADING_OUTLINE_OK" in r.stdout
