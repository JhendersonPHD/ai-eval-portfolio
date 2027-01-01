import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from explainer_hygiene_gate import BAD_HTML, GOOD_HTML, check_html, load_dir  # noqa: E402

HERE = Path(__file__).resolve().parent

def run(*args):
    return subprocess.run([sys.executable, str(HERE / "explainer_hygiene_gate.py"), *args],
                          capture_output=True, text=True)

def test_good_page_clean():
    r = check_html(GOOD_HTML)
    assert r["flags"] == [] and r["counts"] == {"videos": 1, "video_objects": 1, "tables": 1, "flags": 0}

def test_bad_page_flags_all_axes():
    checks = {f["check"] for f in check_html(BAD_HTML)["flags"]}
    assert checks == {"POSTER_MISSING", "PRELOAD_NOT_NONE", "PLAYSINLINE_MISSING",
                      "DIMENSIONS_MISSING", "ASPECT_RATIO_MISSING", "VIDEOOBJECT_MISSING",
                      "TABLE_NO_SCROLL_WRAPPER", "EXTERNAL_URL"}

def test_jsonld_parity_and_duration():
    html = GOOD_HTML.replace("x-30s.webp", "other.webp", 1).replace('"duration":"PT30S"', '"duration":"PT12S"')
    checks = {f["check"] for f in check_html(html)["flags"]}
    assert checks == {"THUMBNAIL_MISMATCH", "DURATION_MISMATCH"}
    html2 = GOOD_HTML.replace("x-30s.mp4", "other.mp4", 1)
    assert {f["check"] for f in check_html(html2)["flags"]} == {"CONTENTURL_MISMATCH"}

def test_byte_budget_and_no_video():
    assert [f["check"] for f in check_html(GOOD_HTML, max_bytes=10)["flags"]] == ["HTML_OVER_BUDGET"]
    assert [f["check"] for f in check_html("<html><body>hi</body></html>")["flags"]] == ["NO_VIDEO"]

def test_sample_and_dir_cli(tmp_path):
    p = run("--sample", "--json")
    assert p.returncode == 1, p.stderr
    r = json.loads(p.stdout)
    assert r["pages"][0]["flags"] == [] and r["pages"][1]["counts"]["flags"] == 8
    (tmp_path / "good.html").write_text(GOOD_HTML)
    (tmp_path / "plain.html").write_text("<html><body>no video</body></html>")
    assert load_dir(tmp_path)["counts"] == {"pages": 1, "flags": 0}
    assert run("--dir", str(tmp_path)).returncode == 0
    assert run("--dir", str(tmp_path / "nope")).returncode == 2
    assert run("--input", str(tmp_path / "missing.html")).returncode == 2
