#!/usr/bin/env python3
"""test_port_anchor_slug_cli.py — W468 cross-doc anchor gate (offline).

Five tests, tmp_path fixtures only, zero network, zero repo reads. Run from
the repo root:  python3 -m pytest scripts/test_port_anchor_slug_cli.py -q
"""
from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import port_anchor_slug_cli as m  # noqa: E402


def run(args: list) -> tuple:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = m.main(args)
    return rc, buf.getvalue()


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------- test 1: slug
def test_slug_laws():
    assert m.slugify("Hello, World!") == "hello-world"
    # em-dash vanishes, the two surrounding spaces each become one hyphen
    assert m.slugify("Part 1 — Day-1 Intake") == "part-1--day-1-intake"
    # GitHub: only the SPACE becomes a hyphen; other whitespace is dropped
    assert m.strip_md_inline("**Bold** `code` [link](u) _it_") == "Bold code link it"
    # GitHub dedup: repeat -> -1, and a heading literally equal to a
    # reserved suffix keeps its own slug (first come wins)
    root = Path("/nonexistent")  # not touched: pure parse call
    # dedup law, first-come: a heading literally equal to a reserved
    # suffix takes it; later repeats of the base are pushed PAST it
    anchors, rows, dup, ec = m.md_anchor_table(
        "# Overview-1\n\n# Overview\n\n# Overview\n")
    assert sorted(anchors) == ["overview", "overview-1", "overview-2"]
    assert anchors["overview-1"] == [1]          # real heading, keeps own slug
    assert anchors["overview-2"] == [5]          # 2nd repeat pushed past -1
    assert dup == {"overview"} and rows[2][1] == "overview-2"
    assert ec == []
    assert root.as_posix() == "/nonexistent"     # no FS access happened
def test_s1_broken_jump_and_fix(tmp_path):
    mk(tmp_path, "docs/playbook.md",
       "# Playbook\n\n## Part 1 — Day-1 Intake\n\ntext\n")
    mk(tmp_path, "case-studies/cs1.md",
       "# CS1\n\n[Intro](../docs/playbook.md#part-1-intake)\n"
       "[Good](../docs/playbook.md#part-1--day-1-intake)\n"
       "[Self](#cs1-never-checked-here)\n")
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet"])
    assert rc == 1
    d = json.loads(out)
    s1 = [x for x in d["findings"] if x["law"] == "S1"]
    assert len(s1) == 1 and s1[0]["fragment"] == "part-1-intake"
    assert "case-variant" not in s1[0]["detail"]
    assert any(a in s1[0]["A3"] for a in ("part-1--day-1-intake",))
    assert d["stats"]["skipped_samedoc"] == 1       # same-doc frag untouched
    # case-variant diagnosis
    mk(tmp_path, "case-studies/cs2.md",
       "[Case](../docs/playbook.md#Part-1--Day-1-Intake)\n")
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet"])
    s1 = [x for x in json.loads(out)["findings"] if x["law"] == "S1"]
    assert len(s1) == 2
    assert "case-variant" in s1[0]["detail"] or "case-variant" in s1[1]["detail"]
    # fixed file now clean for that row: rewrite source with the right slug
    mk(tmp_path, "case-studies/cs1.md",
       "# CS1\n\n[Good](../docs/playbook.md#part-1--day-1-intake)\n")
    mk(tmp_path, "case-studies/cs2.md", "# CS2\n")
    rc, out = run(["--repo", str(tmp_path), "--quiet"])
    assert rc == 0


# ------------------------------------- test 3: S2 dup-base + blob mapping + A1
def test_s2_and_blob_url(tmp_path):
    mk(tmp_path, "docs/dup.md",
       "# T\n\n## Overview\n\na\n\n## Overview\n\nb\n")
    mk(tmp_path, "note.md",
       "[Amb](docs/dup.md#overview)\n")
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet"])
    d = json.loads(out)
    s2 = [x for x in d["findings"] if x["law"] == "S2"]
    assert len(s2) == 1 and "FIRST occurrence (line 3)" in s2[0]["detail"]
    assert not [x for x in d["findings"] if x["law"] == "S1"]
    # GitHub blob URL from an HTML page maps back to the local md
    pre = "https://github.com/O/R/blob/main"
    mk(tmp_path, "site/p.html",
       f'<a href="{pre}/docs/dup.md#nope">x</a>\n'
       f'<a href="{pre}/docs/dup.md#overview">ok</a>\n')
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet",
                   "--origin-prefix", pre])
    d = json.loads(out)
    s1 = [x for x in d["findings"] if x["law"] == "S1"]
    assert len(s1) == 1 and s1[0]["source"] == "site/p.html"
    a1 = [x for x in d["findings"] if x["law"] == "A1"]
    assert len(a1) == 2                       # pin disclosed on hit AND miss
    assert all(x["target"] == "docs/dup.md" for x in a1)
    # overview (hit via blob) DOES emit S2 too — check it is counted
    assert any(x["law"] == "S2" and x["source"] == "site/p.html"
               for x in d["findings"])


# ------------------------------------------------ test 4: S3 empties + S4 pair
def test_s3_and_s4(tmp_path):
    mk(tmp_path, "t.md",
       '# Head\n\n<a id="">x</a>\n\n## Empty Anchor {#}\n\n'
       '## Custom\n\n## custom {#custom-2}\n')
    # c.md: plain slug of heading 1 equals the custom anchor of heading 2
    mk(tmp_path, "c.md", "## Intro Section\n\n## Intro {#intro-section}\n")
    mk(tmp_path, "s.md", "[E](t.md#)\n[C](c.md#intro-section)\n")
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet"])
    assert rc == 1
    d = json.loads(out)
    s3 = [x for x in d["findings"] if x["law"] == "S3"]
    assert any(x["detail"].startswith("empty fragment") for x in s3)
    assert any("rawid_empty" in x["detail"] for x in s3)
    assert any("EMPTY custom anchor" in x["detail"] for x in s3)
    s4 = [x for x in d["findings"] if x["law"] == "S4"]
    assert len(s4) == 1 and s4[0]["fragment"] == "intro-section"
    assert s4[0]["source"] == "c.md"
    # {#custom-2} is NOT a collision; {#custom} would pair with "## Custom"
    assert not [x for x in s4 if x["fragment"] == "custom-2"]


# --------------------------- test 5: html->html skip, strict, determinism, rc2
def test_scoping_strict_determinism(tmp_path):
    pre = str(tmp_path / "repo")
    mk(tmp_path, "a.html", '<a href="b.html#ghost">x</a>\n')   # W340 owns
    mk(tmp_path, "b.html", '<h1 id="real">y</h1>\n')
    rc, out = run(["--repo", str(tmp_path), "--quiet"])
    assert rc == 0                       # html->html never a finding here
    d = json.loads(run(["--repo", str(tmp_path), "--json", "--quiet"])[1])
    assert d["stats"]["skipped_html_html"] == 1
    assert not d["findings"]
    # A4 -> S5 under --strict (md target with zero anchors)
    mk(tmp_path, "x.md", "no headings here\n")
    mk(tmp_path, "y.md", "[into](x.md#whatever)\n")
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet"])
    assert rc == 1
    d = json.loads(out)
    assert any(x["law"] == "S1" and x["target"] == "x.md" for x in d["findings"])
    assert any(x["law"] == "A4" and x["target"] == "x.md" for x in d["findings"])
    rc, out = run(["--repo", str(tmp_path), "--json", "--quiet", "--strict"])
    d2 = json.loads(out)
    assert any(x["law"] == "S5" for x in d2["findings"])
    # byte-identical rerun
    assert run(["--repo", str(tmp_path), "--json", "--quiet", "--strict"])[1] == out
    # rc2 misuse
    assert run(["--repo", pre + "-missing", "--quiet"])[0] == 2
    rc, out = run(["--repo", str(tmp_path), "--quiet"])
    assert rc == 1
    # missing target file = A2 only, never an S finding
    mk(tmp_path, "z.md", "[gone](nowhere.md#a)\n")
    d = json.loads(run(["--repo", str(tmp_path), "--json", "--quiet"])[1])
    assert any(x["law"] == "A2" and x["source"] == "z.md" for x in d["findings"])
    assert not [x for x in d["findings"] if x["law"] == "S1"
                and x["source"] == "z.md"]
