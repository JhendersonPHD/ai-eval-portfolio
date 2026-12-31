"""Wave 456: tools/check_relative_path_depth.py — recursive path depth.

Fixtures pin ../ resolution from nested pages, root-escape detection,
missing files, dir_no_index, and scheme/fragment skipping. Real-site
test asserts all 147 pages are scanned at depths {0:139, 1:7, 2:1}
with no missing or escapes_root issues.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "check_relative_path_depth.py"

_spec = importlib.util.spec_from_file_location("check_relative_path_depth", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    (root / "sub" / "deep").mkdir(parents=True)
    (root / "style.css").write_bytes(b"")
    (root / "index.html").write_text(
        '<a href="sub/page.html">ok</a><a href="gone.html">bad</a>'
        '<a href="https://x.test/">ext</a><a href="#frag">frag</a>')
    (root / "sub" / "page.html").write_text(
        '<link href="../style.css"><a href="../../escape.html">esc</a>'
        '<a href="deep/">dir</a>')
    return root


def test_resolve_ref_from_nested_page(tmp_path):
    root = _tree(tmp_path)
    page = root / "sub" / "page.html"
    assert mod.resolve_ref(page, root, "../style.css") == "style.css"
    assert mod.resolve_ref(page, root, "deep/") == "sub/deep"
    assert mod.resolve_ref(page, root, "https://x.test/a") is None
    assert mod.resolve_ref(page, root, "#only") is None
    try:
        mod.resolve_ref(page, root, "../../escape.html")
    except ValueError:
        pass
    else:
        raise AssertionError("expected escapes_root")


def test_audit_page_flags_missing_escape_and_dir(tmp_path):
    root = _tree(tmp_path)
    issues = mod.audit_page(root / "sub" / "page.html", root)
    assert {(i["reason"], i["ref"]) for i in issues} == {
        ("escapes_root", "../../escape.html"),
        ("dir_no_index", "deep/"),
    }
    root_issues = mod.audit_page(root / "index.html", root)
    assert root_issues == [{"ref": "gone.html", "reason": "missing",
                            "target": "gone.html"}]


def test_cli_reports_depths(tmp_path):
    root = _tree(tmp_path)
    result = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "depths {0: 1, 1: 1}" in result.stdout


def test_real_site_depths_and_no_missing(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", "site", "--json"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    data = __import__("json").loads(result.stdout)
    assert data["pages"] == 147
    assert data["depths"] == {"0": 139, "1": 7, "2": 1}
    reasons = {i["reason"] for issues in data["issues"].values() for i in issues}
    assert reasons == {"dir_no_index"}  # no missing, no escapes_root
