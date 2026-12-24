"""tests for scripts/docs_link_heading_audit.py (mm4 wave 255) — 6 pins."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "docs_link_heading_audit.py"

sys.path.insert(0, str(SCRIPT.parent))
import docs_link_heading_audit as dha  # noqa: E402


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=60)


def test_scan_skips_fences_and_classifies_dests() -> None:
    text = "\n".join([
        "[ok](notes.md)",             # 1 file link
        "```",                        # 2 open fence
        "[faked](missing.md)",        # 3 inside fence -> excluded
        "# not a heading",            # 4 inside fence -> excluded
        "```",                        # 5 close fence
        "[ext](https://example.com/x)",  # 6 external
        "[mail](mailto:a@b.co)",      # 7 external scheme
        "[jump](#sec)",               # 8 anchor
        "![img](pic.png)",            # 9 image -> not a link
        "[ref-style][lbl]",           # 10 ref usage, not inline
        "[lbl]: elsewhere.md",        # 11 ref definition -> skipped
    ])
    links, headings = dha.scan_markdown(text)
    dests = [d for _, d in links]
    assert "missing.md" not in dests          # fenced link excluded
    assert "pic.png" not in dests             # image, not link
    assert "elsewhere.md" not in dests        # ref definition line skipped
    assert "https://example.com/x" in dests
    assert (4, 1) not in headings             # fenced heading ignored
    assert dha.classify_dest("notes.md") == "file"
    assert dha.classify_dest("#sec") == "anchor"
    assert dha.classify_dest("mailto:a@b.co") == "external"
    assert dha.classify_dest("") == "empty"


def test_link_resolution_and_dir_targets(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "real.md").write_text("# t\n", encoding="utf-8")
    (tmp_path.parent / "outside.md").write_text("# o\n", encoding="utf-8")
    page = tmp_path / "index.md"
    page.write_text(
        "[a](sub/real.md)\n"        # page-relative hit
        "[b](missing.md)\n"         # L1
        "[c](sub/real.md#sec)\n"    # fragment on existing file -> ok
        "[d](sub/)\n"               # directory target -> skipped
        "[f](sub/real.md?case=cs25)\n"  # query stripped -> ok
        "[e](../outside.md)\n",     # escapes root -> L2
        encoding="utf-8")
    findings = dha.check_file(page, tmp_path)
    codes = {(f["code"], f["line"]) for f in findings}
    assert ("L1_broken_relative_link", 2) in codes
    assert ("L2_escapes_root", 6) in codes
    assert not any(ln in (1, 3, 4, 5) for _, ln in codes)


def test_heading_jump_and_fence_safe_levels(tmp_path: Path) -> None:
    p = tmp_path / "h.md"
    p.write_text("# top\n\n### skipped two\n\n```\n##### in code\n```\n\n## fine\n",
                 encoding="utf-8")
    findings = dha.check_headings(p, tmp_path)
    jumps = [f for f in findings if f["code"] == "L3_heading_jump"]
    assert len(jumps) == 1 and jumps[0]["from"] == 1 and jumps[0]["to"] == 3
    assert not any(f.get("from") == 5 for f in jumps)  # fenced heading ignored
    q = tmp_path / "g.md"
    q.write_text("## starts at two\n### ok\n", encoding="utf-8")
    adv = [f for f in dha.check_headings(q, tmp_path) if f["code"] == "A1_no_h1"]
    assert len(adv) == 1 and adv[0]["_advisory"] is True


def test_cli_rc0_clean_tree_and_rc1_findings(tmp_path: Path) -> None:
    good = tmp_path / "good"
    good.mkdir()
    (good / "target.md").write_text("# T\n", encoding="utf-8")
    (good / "page.md").write_text("[ok](target.md)\n\n## sub\n", encoding="utf-8")
    r0 = run([str(good), "--root", str(good)])
    assert r0.returncode == 0 and "findings=0" in r0.stdout

    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "page.md").write_text("[gone](nope.md)\n\n# h1\n\n#### h4\n",
                                 encoding="utf-8")
    r1 = run([str(bad), "--root", str(bad), "--json"])
    assert r1.returncode == 1
    doc = json.loads(r1.stdout)
    assert doc["schema_version"] == "l3-portfolio/docs-link-heading-audit/v1"
    assert {f["code"] for f in doc["findings"]} == {
        "L1_broken_relative_link", "L3_heading_jump"}


def test_strict_advisories_promotes_a1(tmp_path: Path) -> None:
    d = tmp_path / "a1"
    d.mkdir()
    (d / "page.md").write_text("## no top heading\n", encoding="utf-8")
    loose = run([str(d), "--root", str(d), "--json"])
    assert loose.returncode == 0
    doc = json.loads(loose.stdout)
    assert [a["code"] for a in doc["advisories"]] == ["A1_no_h1"]
    strict = run([str(d), "--root", str(d), "--strict-advisories"])
    assert strict.returncode == 1 and "A1_no_h1" in strict.stdout


def test_missing_input_rc2_and_out_json(tmp_path: Path) -> None:
    assert run([str(tmp_path / "nope.md")]).returncode == 2
    assert run(["--root", str(tmp_path / "nodir")]).returncode == 2
    d = tmp_path / "ok"
    d.mkdir()
    (d / "p.md").write_text("[x](y.md)\n", encoding="utf-8")
    out = tmp_path / "report.json"
    r = run([str(d), "--root", str(d), "--out-json", str(out)])
    assert r.returncode == 1 and out.exists()
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["findings"][0]["code"] == "L1_broken_relative_link"
    assert doc["files"] == 1 and doc["file_relative_links"] == 1
