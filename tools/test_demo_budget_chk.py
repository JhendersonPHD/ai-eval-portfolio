import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from demo_budget_chk import build_report, collect_files, main  # noqa: E402


def _make_demo(root):
    demo = root / "demo"
    demo.mkdir()
    (demo / "index.html").write_text("<html><body>demo</body></html>", encoding="utf-8")
    (demo / "app.js").write_text("console.log('demo');\n", encoding="utf-8")
    (demo / "style.css").write_text("body { margin: 0; }\n", encoding="utf-8")
    (demo / "notes.txt").write_text("not an asset", encoding="utf-8")
    (demo / "node_modules" / "lib.js").parent.mkdir()
    (demo / "node_modules" / "lib.js").write_text("x" * 5000, encoding="utf-8")
    return demo


def test_collect_and_within_budget(tmp_path):
    demo = _make_demo(tmp_path)
    assert {p.name for p in collect_files(demo)} == {"index.html", "app.js", "style.css"}
    report = build_report(demo)
    assert report["n_files"] == 3 and report["within_budget"] is True
    assert report["total_raw_bytes"] == sum(f["raw_bytes"] for f in report["files"])
    assert all(f["gzip_bytes"] <= f["raw_bytes"] + 64 for f in report["files"])  # gzip header overhead on tiny files


def test_violations_per_file_and_total(tmp_path):
    demo = _make_demo(tmp_path)
    (demo / "big.js").write_text("x" * 3000, encoding="utf-8")  # > 1 KiB raw, > 1 KiB? gzip small
    report = build_report(demo, max_file_kb=1, max_total_kb=1, max_file_gzip_kb=1, max_total_gzip_kb=1)
    kinds = {(v["path"].endswith("big.js"), v["kind"]) for v in report["violations"]}
    assert (True, "file_raw") in kinds and (False, "total_raw") in kinds
    assert report["within_budget"] is False


def test_single_file_and_errors(tmp_path):
    demo = _make_demo(tmp_path)
    assert main([str(demo / "app.js")]) == 0
    assert main([str(tmp_path / "missing")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main([str(empty)]) == 2
    try:
        build_report(demo, max_file_kb=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for max_file_kb=0")


def test_main_out_and_exit_codes(tmp_path):
    demo = _make_demo(tmp_path)
    dest = tmp_path / "nested" / "report.json"
    assert main([str(demo), "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["schema"] == "l3-portfolio/demo-budget/v1" and report["n_files"] == 3
    (demo / "big.js").write_text("// demo\n" + "x" * 1500, encoding="utf-8")
    assert main([str(demo), "--max-file-kb", "1"]) == 1
