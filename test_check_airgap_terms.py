import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cat", pathlib.Path(__file__).parent / "scripts" / "check_airgap_terms.py")
CAT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAT)


def _scan(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return CAT.scan_file(p, tmp_path)


def test_clean_file(tmp_path):
    assert _scan(tmp_path, "ok.html", "<h1>Public</h1><p>8.8.8.8</p>") == []


def test_all_kinds_with_lines(tmp_path):
    findings = _scan(tmp_path, "bad.html",
                     "<p>192.168.1.20</p>\n<p>bowser</p>\n<p>ZWork</p>\n"
                     "<p>Glass Thorn</p>\n<p>10.0.0.1 172.16.0.5</p>")
    kinds = [(k, ln) for k, ln, _ in findings]
    assert kinds == [("archive", 3), ("brand", 4), ("host", 2),
                     ("ip", 1), ("ip", 5), ("ip", 5)]


def test_allowlisted_kind_suppressed(tmp_path):
    assert _scan(tmp_path, "site/videos.html", "<p>koopa</p>") == []
    assert _scan(tmp_path, "site/videos.html", "<p>192.168.1.1</p>") != []


def test_main_live_repo():
    assert CAT.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
