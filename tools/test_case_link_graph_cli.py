import json
import subprocess
import sys
from pathlib import Path

from tools.case_link_graph_cli import InputError, build_graph

CLI = Path(__file__).with_name("case_link_graph_cli.py")


def _site(tmp_path, files):
    root = tmp_path / "site"
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def test_clean_linked_site(tmp_path):
    root = _site(tmp_path, {
        "index.html": '<a href="a.md">A</a> <a href="https://example.com">ext</a>',
        "a.md": "[home](index.html) [b](sub/b.html)",
        "sub/b.html": '<a href="../index.html">home</a>',
    })
    findings, adjacency, summary = build_graph(root)
    assert findings == [] and summary["clean"] is True
    assert adjacency["index.html"] == ["a.md"]
    assert adjacency["a.md"] == ["index.html", "sub/b.html"]


def test_broken_and_orphan(tmp_path):
    root = _site(tmp_path, {
        "index.html": '<a href="missing.md">gone</a>',
        "lonely.md": "# Lonely\n",
    })
    findings, _, summary = build_graph(root)
    assert [(f["page"], f["kind"]) for f in findings] == [
        ("index.html", "broken"), ("lonely.md", "orphan")]
    assert summary["pages"] == 2 and summary["edges"] == 0


def test_self_link_not_inbound_and_root_exempt(tmp_path):
    root = _site(tmp_path, {"index.md": "[self](index.md)", "other.md": "# Other\n"})
    findings, _, _ = build_graph(root)
    assert [(f["page"], f["kind"]) for f in findings] == [("other.md", "orphan")]


def test_validation(tmp_path):
    try:
        build_graph(tmp_path)
        assert False
    except InputError:
        pass


def test_cli_exit_codes_and_json(tmp_path):
    root = _site(tmp_path, {"index.html": '<a href="a.md">A</a>', "a.md": "# A\n"})
    r = subprocess.run([sys.executable, str(CLI), str(root)], capture_output=True, text=True)
    assert r.returncode == 0 and "0 findings" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(root), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["adjacency"]["index.html"] == ["a.md"]
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope")], capture_output=True, text=True)
    assert r.returncode == 2
