"""W338 pins for scripts/check_md_link_rel.py (markdown link rel/scheme audit).

Six behavioral pins: P1 live-clean census over the real repo corpus,
P2 negative control with planted M1/M2/M3 findings (exact per-kind counts,
including unquoted target=_blank and data-target boundary), P3 law
primitives (scheme classification, rel token logic, fenced-code skip),
P4 determinism (byte-stable json + md), P5 CLI exit codes 0/2 + both
reports written, P6 md shape (schema line, census, table rows, headline).
ROOT-anchored, cwd-independent, offline, stdlib-only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_md_link_rel as mlr  # noqa: E402

BAD_MD = """# planted corpus

<a href="https://x.example/" target="_blank">a</a>
<a href="https://y.example/" target="_blank" rel="nofollow">b</a>
<a href="https://z.example/" target="_blank" rel="noopener noreferrer">c</a>
<a href="javascript:void(0)" target=_blank>d</a>

[e](http://plain.example/)
[f](javascript:alert(1))
![g](http://img.example/x.png)
[h](https://ok.example/)
[i](mailto:a@b.example)
[j](./rel.md)
[k](#frag)
"""

CLEAN_MD = """# clean corpus

<a href="https://x.example/" target="_blank" rel="noopener">a</a>
<a href="https://y.example/" target="_blank" rel="noreferrer">b</a>
<a data-target="blank" href="https://z.example/">c</a>
[d](https://ok.example/)
[e](mailto:x@y.example)
[f](./rel.md)
[g](#frag)
[h](//protocol-relative.example/)

```
[planted-in-fence](http://in-fence.example/)
<a href="javascript:void(0)" target="_blank">fenced</a>
```
"""


def _write(root: Path, name: str, text: str) -> Path:
    (root / name).write_text(text, encoding="utf-8")
    return root / name


def test_p1_live_clean_census():
    result = mlr.audit(ROOT)
    assert result["schema"] == "l3-portfolio/md-link-rel/v1"
    assert result["files_scanned"] >= 199
    assert result["markdown_links"] >= 1000
    assert result["findings"] == []
    assert result["counts_by_kind"] == {"M1": 0, "M2": 0, "M3": 0}


def test_p2_negative_control_exact_counts(tmp_path):
    _write(tmp_path, "bad.md", BAD_MD)
    result = mlr.audit(tmp_path)
    assert result["counts_by_kind"] == {"M1": 3, "M2": 2, "M3": 2}
    assert result["html_anchors"] == 4
    assert result["markdown_links"] == 7
    m2_lines = sorted(f["line"] for f in result["findings"] if f["kind"] == "M2")
    assert m2_lines == [6, 9]  # d-anchor line 6 (javascript: href), f-md line 9
    assert len(result["findings"]) == 7
    m1_details = sorted(f["detail"] for f in result["findings"] if f["kind"] == "M1")
    assert all('target="_blank" without rel' in d for d in m1_details)


def test_p3_law_primitives(tmp_path):
    # scheme classification
    assert mlr.classify_scheme("  JAVASCRIPT:x") == "javascript"
    assert mlr.classify_scheme("HTTP://x") == "http"
    for safe in ("https://x", "mailto:a@b", "tel:+1", "data:image/png;x",
                 "//rel.example", "./rel.md", "#frag", ""):
        assert mlr.classify_scheme(safe) is None, safe
    # rel token logic
    assert mlr.rel_has_noopener(None) is False
    assert mlr.rel_has_noopener("") is False
    assert mlr.rel_has_noopener("nofollow") is False
    assert mlr.rel_has_noopener("noopener") is True
    assert mlr.rel_has_noopener("noreferrer") is True
    assert mlr.rel_has_noopener("Noopener external") is True
    assert mlr.rel_has_noopener("noopener noreferrer") is True
    # fenced-code skip + unterminated fence swallow
    fenced = (
        "```\n[bad](http://in.example/)\n```\n[ok](https://out.example/)\n"
    )
    links = [l for l in mlr.iter_links(fenced) if l[1] == "md"]
    assert [l[2] for l in links] == ["https://out.example/"]
    unterminated = "```md\n[bad](http://in.example/)\n"
    assert [l for l in mlr.iter_links(unterminated) if l[1] == "md"] == []
    # attribute boundary: data-target must NOT register as target
    _write(tmp_path, "boundary.md",
           '<a data-target="blank" xrel="noopener" href="https://x/">t</a>\n')
    result = mlr.audit(tmp_path)
    assert result["findings"] == []
    assert result["html_anchors"] == 1


def test_p4_determinism(tmp_path):
    _write(tmp_path, "bad.md", BAD_MD)
    r1 = mlr.audit(tmp_path)
    r2 = mlr.audit(tmp_path)
    assert r1 == r2
    md1 = mlr.render_md(r1)
    md2 = mlr.render_md(r2)
    assert md1 == md2
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    # findings sorted by (file, line, kind, detail)
    keys = [(f["file"], f["line"], f["kind"], f["detail"]) for f in r1["findings"]]
    assert keys == sorted(keys)


def test_p5_cli_exit_codes_and_reports(tmp_path):
    bad_root = tmp_path / "bad"
    bad_root.mkdir()
    _write(bad_root, "bad.md", BAD_MD)
    md = tmp_path / "out.md"
    js = tmp_path / "out.json"
    rc = mlr.main(["--root", str(bad_root), "--md", str(md),
                   "--json", str(js), "--quiet"])
    assert rc == 2
    assert md.exists() and js.exists()
    payload = json.loads(js.read_text())
    assert payload["schema"] == "l3-portfolio/md-link-rel/v1"
    assert payload["counts_by_kind"] == {"M1": 3, "M2": 2, "M3": 2}
    clean_root = tmp_path / "clean"
    clean_root.mkdir()
    _write(clean_root, "clean.md", CLEAN_MD)
    rc0 = mlr.main(["--root", str(clean_root), "--md", str(tmp_path / "c.md"),
                    "--json", str(tmp_path / "c.json"), "--quiet"])
    assert rc0 == 0
    assert json.loads((tmp_path / "c.json").read_text())["findings"] == []


def test_p6_md_shape(tmp_path):
    _write(tmp_path, "bad.md", BAD_MD)
    md = mlr.render_md(mlr.audit(tmp_path))
    assert "- schema: `l3-portfolio/md-link-rel/v1`" in md
    assert "- files_scanned: 1" in md
    assert "- findings: 7 (M1 blank_missing_noopener x3, " \
           "M2 unsafe_javascript_scheme x2, M3 unsafe_http_scheme x2)" in md
    assert "|file|line|kind|detail|" in md
    assert md.count("|M1|") == 3 and md.count("|M2|") == 2 and md.count("|M3|") == 2
    assert "HEADLINE: NOT-CLEAN" in md
    clean_root = tmp_path / "clean"
    clean_root.mkdir()
    _write(clean_root, "clean.md", CLEAN_MD)
    md0 = mlr.render_md(mlr.audit(clean_root))
    assert "- none" in md0
    assert "HEADLINE: CLEAN" in md0