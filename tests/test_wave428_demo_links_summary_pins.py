"""Wave 428 — check_demo_links_summary.py law pins (<=6 tests).

Pins the four laws of the case-study demo/repo href health summary CLI:
REPO_FORMAT_LAW / REPO_DISK_LAW / DEMO_FORMAT_LAW / DEMO_DISK_LAW, plus the
InputLaw rc-2 family and a live-tree smoke (census, determinism, sheets,
sorted findings). Fixture trees are tiny tmp_path repos (no heavy media).
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "cdls", ROOT / "scripts" / "check_demo_links_summary.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CANON = "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md"


def _fixture(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "site" / "case-studies").mkdir(parents=True)
    (repo / "case-studies").mkdir(parents=True)
    (repo / "site" / "case-studies" / "playground.html").write_text("<html></html>\n", encoding="utf-8")
    (repo / "index.html").write_text("<html></html>\n", encoding="utf-8")
    (repo / "playground.html").write_text("<html></html>\n", encoding="utf-8")
    (repo / "docs").mkdir()
    (repo / "docs" / "INDEX.md").write_text("# index\n", encoding="utf-8")
    (repo / "site" / "index.html").write_text("<html></html>\n", encoding="utf-8")
    (repo / "site" / "playground.html").write_text("<html></html>\n", encoding="utf-8")
    return repo


def _html(repo: Path, name: str, hrefs) -> Path:
    p = repo / "site" / "case-studies" / name
    body = "\n".join(f'<li><a href="{h}">x</a></li>' for h in hrefs)
    p.write_text(f"<html><body>\n{body}\n</body></html>\n", encoding="utf-8")
    return p


def _md(repo: Path, name: str, links) -> Path:
    p = repo / "case-studies" / name
    body = "\n".join(f"- {l}" for l in links)
    p.write_text(f"# study\n{body}\n", encoding="utf-8")
    return p


def _kinds(page: Path, surface: str, repo: Path):
    findings, _n_anchors, _n_repo = mod.check_page(page, surface, repo)
    return [f["kind"] for f in findings]


def test_1_inputlaw_family(tmp_path):
    repo = _fixture(tmp_path)
    # repo root missing
    assert mod.main(["--repo", str(tmp_path / "nope")]) == 2
    # repo root is a file, not a dir
    afile = tmp_path / "afile"
    afile.write_text("x", encoding="utf-8")
    assert mod.main(["--repo", str(afile)]) == 2
    # explicit page missing
    ghost = repo / "site" / "case-studies" / "ghost.html"
    assert mod.main(["--repo", str(repo), "--html", str(ghost)]) == 2
    # explicit page is a directory
    assert mod.main(["--repo", str(repo), "--html",
                     str(repo / "site" / "case-studies")]) == 2
    # zero pages on both surfaces
    empty = tmp_path / "empty"
    empty.mkdir()
    assert mod.main(["--repo", str(empty)]) == 2


def test_2_repo_format_law(tmp_path):
    repo = _fixture(tmp_path)
    # canonical + on disk -> clean
    assert mod.check_repo(CANON, repo) == []
    http = CANON.replace("https://", "http://", 1)
    assert [f["kind"] for f in mod.check_repo(http, repo)] == ["repo_scheme"]
    www = CANON.replace("github.com", "www.github.com", 1)
    assert [f["kind"] for f in mod.check_repo(www, repo)] == ["repo_host"]
    other = CANON.replace("JhendersonPHD/ai-eval-portfolio", "other/repo", 1)
    assert [f["kind"] for f in mod.check_repo(other, repo)] == ["repo_owner"]
    dev = CANON.replace("/blob/main/", "/blob/dev/", 1)
    assert [f["kind"] for f in mod.check_repo(dev, repo)] == ["repo_branch"]
    releases = "https://github.com/JhendersonPHD/ai-eval-portfolio/releases"
    assert [f["kind"] for f in mod.check_repo(releases, repo)] == ["repo_shape"]
    bare = "https://github.com/JhendersonPHD/ai-eval-portfolio"
    assert [f["kind"] for f in mod.check_repo(bare, repo)] == ["repo_shape"]


def test_3_repo_disk_law(tmp_path):
    repo = _fixture(tmp_path)
    ghost = CANON.replace("INDEX.md", "GHOST.md", 1)
    assert [f["kind"] for f in mod.check_repo(ghost, repo)] == ["repo_asset_missing"]
    # fragment + query stripped before the disk mapping
    assert mod.check_repo(CANON + "#case-study-matrix?x=1", repo) == []
    tree_dir = "https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/docs"
    assert mod.check_repo(tree_dir, repo) == []
    tree_ghost = "https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/ghostdir"
    assert [f["kind"] for f in mod.check_repo(tree_ghost, repo)] == ["repo_asset_missing"]


def test_4_demo_format_law(tmp_path):
    repo = _fixture(tmp_path)
    page = _html(repo, "p.html", ["../index.html"])

    def k(href):
        return [f["kind"] for f in mod.check_demo(href, page)]

    assert k("/abs.html") == ["demo_absolute"]
    assert k("./rel.html") == ["demo_dot_slash"]
    assert k("https://example.com/x.html") == ["demo_scheme"]
    assert k("mailto:a@b.example") == ["demo_scheme"]
    assert k("//cdn.example.com/x") == ["demo_scheme"]
    assert k("") == ["demo_empty"]
    assert k("   ") == ["demo_empty"]
    # canonical bare relatives + query + pure in-page fragment: clean
    assert k("../index.html") == []
    assert k("playground.html?case=cs26") == []
    assert k("#main") == []


def test_5_demo_disk_law(tmp_path):
    repo = _fixture(tmp_path)
    page = _html(repo, "p.html",
                 ["../ghost.html", "../playground.html?case=cs26",
                  "../playground.html#cs22-x", "#in-page"])
    findings, n_anchors, n_repo = mod.check_page(page, "html", repo)
    assert n_anchors == 4 and n_repo == 0
    assert [(f["href"], f["kind"]) for f in findings] == [
        ("../ghost.html", "demo_asset_missing")]
    # MD surface: inline links + images + link titles + line numbers
    md = _md(repo, "m.md", [
        "[x](../index.html)",
        "![img](../ghost.png)",
        '[t](../playground.html "title")',
    ])
    findings2, n2, _nr2 = mod.check_page(md, "md", repo)
    assert n2 == 3
    assert [(f["href"], f["kind"], f["line"]) for f in findings2] == [
        ("../ghost.png", "demo_asset_missing", 3)]


def test_6_live_smoke_and_sheets(tmp_path):
    repo = mod.REPO
    html_pages = sorted(repo.glob(mod.DEFAULT_HTML_GLOB), key=str)
    md_pages = sorted(repo.glob(mod.DEFAULT_MD_GLOB), key=str)
    assert html_pages and md_pages
    rc = mod.main([])
    assert rc in (0, 1)
    results, census = mod.scan(html_pages, md_pages, repo)
    assert census["html_pages"] == len(html_pages)
    assert census["md_pages"] == len(md_pages)
    assert census["anchors_total"] == census["anchors_repo"] + census["anchors_demo"]
    assert census["anchors_repo"] > 0  # the live corpus links its GitHub repo
    pages = html_pages + md_pages
    doc = json.loads(mod.render_json(results, pages, census))
    assert doc["schema"] == mod.OUT_SCHEMA
    assert doc["counts"]["pages"] == len(pages)
    kinds = {f["kind"] for r in results for f in r}
    assert kinds <= set(mod._KINDS)
    # determinism: a second scan renders byte-identical output
    results2, census2 = mod.scan(html_pages, md_pages, repo)
    assert mod.render_json(results2, pages, census2) == mod.render_json(results, pages, census)
    # sorted-findings law
    for r in results:
        keys = [(f["page"], f["line"], f["href"], f["kind"]) for f in r]
        assert keys == sorted(keys)
    sheet = mod.render_md(results, pages, census)
    assert "Demo-link health summary" in sheet and "REPO_FORMAT_LAW" in sheet
    out = tmp_path / "sheet.md"
    jout = tmp_path / "sheet.json"
    assert mod.main(["--md-out", str(out), "--json-out", str(jout)]) == rc
    assert "Demo-link health summary" in out.read_text(encoding="utf-8")
    assert json.loads(jout.read_text(encoding="utf-8"))["schema"] == mod.OUT_SCHEMA