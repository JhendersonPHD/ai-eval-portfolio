"""W330 — chapter-cue-audit SWEEP wiring: 11 pins.

Laws under test (scripts/check_chapter_cue_audit.py, W330 wiring):
  S1 discovery: every **/*.vtt under --root, .git excluded, sorted.
  S2 sweep payload: schema l3-portfolio/chapter-cue-audit-sweep/v2 + mode
     field + per-file payloads + totals (n_files/n_clean/n_findings/
     total_cues).
  S3 rc law: 0 only when sources exist AND zero findings; 2 otherwise;
     zero sources = fail-closed no_vtt_sources finding.
  S4 report surfaces: default <root>/reports/chapter-cue-audit.{md,json};
     MD = totals header + one DEMOTED section per source; explicit
     --md/--json override; two runs byte-identical (determinism).
  S5 single-file mode unchanged (W328 back-compat: positional source,
     stdout MD, rc law, unreadable fail-closed, no reports side effect).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI_PATH = HERE / "scripts" / "check_chapter_cue_audit.py"

_spec = importlib.util.spec_from_file_location(
    "check_chapter_cue_audit_w330", CLI_PATH)
cca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cca)

CLEAN_VTT = ("WEBVTT\n\n"
             "00:00:00.000 --> 00:00:10.000\nAlpha\n\n"
             "00:00:10.000 --> 00:00:20.000\nBeta\n")
DIRTY_VTT = ("WEBVTT\n\n"
             "00:00:00.000 --> 00:00:10.000\nX\n\n"
             "00:00:05.000 --> 00:00:15.000\nY\n")


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "sweep"
    _write(root, "a.vtt", CLEAN_VTT)
    _write(root, "sub/b.vtt", DIRTY_VTT)
    _write(root, ".git/c.vtt", CLEAN_VTT)  # discovery must exclude
    _write(root, "d.txt", "not a vtt")
    return root


# Pin 1 — S1 discovery: recursive, sorted, .git excluded, non-vtt ignored.
def test_discovery_law(tmp_path):
    root = _tree(tmp_path)
    srcs = cca.discover_vtt_sources(root)
    rels = [str(s.relative_to(root)) for s in srcs]
    assert rels == ["a.vtt", "sub/b.vtt"]
    assert srcs == sorted(srcs)


# Pin 2 — S2 payload contract: schema/mode/root/totals over a mixed tree.
def test_sweep_payload_totals(tmp_path):
    root = _tree(tmp_path)
    srcs = cca.discover_vtt_sources(root)
    pl = cca.build_sweep_payload(root, srcs)
    assert pl["schema"] == "l3-portfolio/chapter-cue-audit-sweep/v2"
    assert pl["mode"] == "sweep" and pl["root"] == str(root)
    assert pl["n_files"] == 2 and pl["n_clean"] == 1
    assert pl["n_findings"] == sum(len(f["findings"]) for f in pl["files"])
    dirty = [f for f in pl["files"] if not f["clean"]]
    assert len(dirty) == 1 and dirty[0]["findings"]
    assert pl["total_cues"] == 4
    assert [f["source"] for f in pl["files"]] == [str(s) for s in srcs]


# Pin 3 — S3 rc law: mixed tree (one dirty) -> 2.
def test_rc_mixed_is_two(tmp_path):
    root = _tree(tmp_path)
    assert cca.main(["--root", str(root)]) == 2


# Pin 4 — S3 rc law: all-clean tree -> 0.
def test_rc_all_clean_is_zero(tmp_path):
    root = tmp_path / "clean"
    _write(root, "a.vtt", CLEAN_VTT)
    _write(root, "b.vtt", CLEAN_VTT)
    assert cca.main(["--root", str(root)]) == 0


# Pin 5 — S3 zero sources fail closed: no_vtt_sources + rc 2.
def test_rc_no_sources(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    pl = cca.build_sweep_payload(root, [])
    assert pl["n_files"] == 0 and pl["n_clean"] == 0
    assert pl["findings"][0]["kind"] == "no_vtt_sources"
    assert cca.main(["--root", str(root)]) == 2


# Pin 6 — S4 default report paths + MD surface law.
def test_default_report_paths(tmp_path):
    root = _tree(tmp_path)
    cca.main(["--root", str(root)])
    md_p = root / "reports" / "chapter-cue-audit.md"
    js_p = root / "reports" / "chapter-cue-audit.json"
    assert md_p.exists() and js_p.exists()
    md = md_p.read_text(encoding="utf-8")
    assert md.startswith("# Chapter cue audit sweep")
    assert "- Files: 2 | clean: 1 |" in md
    assert "### Cue timeline" in md       # per-file sections demoted
    assert "\n# Chapter cue audit — " not in md  # no level-1 per-file heads
    pl = json.loads(js_p.read_text(encoding="utf-8"))
    assert pl["mode"] == "sweep" and pl["n_files"] == 2


# Pin 7 — S4 explicit --md/--json override the sweep defaults.
def test_explicit_outputs(tmp_path):
    root = _tree(tmp_path)
    md_p, js_p = tmp_path / "out.md", tmp_path / "out.json"
    rc = cca.main(["--root", str(root), "--md", str(md_p),
                   "--json", str(js_p)])
    assert rc == 2 and md_p.exists() and js_p.exists()
    assert not (root / "reports" / "chapter-cue-audit.md").exists()


# Pin 8 — S4 determinism: two sweeps are byte-identical (md + json).
def test_determinism(tmp_path):
    root = _tree(tmp_path)
    cca.main(["--root", str(root)])
    md_p = root / "reports" / "chapter-cue-audit.md"
    js_p = root / "reports" / "chapter-cue-audit.json"
    b1 = (md_p.read_bytes(), js_p.read_bytes())
    cca.main(["--root", str(root)])
    assert (md_p.read_bytes(), js_p.read_bytes()) == b1


# Pin 9 — S5 single-file back-compat: rc law + no reports side effect.
def test_single_file_compat(tmp_path):
    src = _write(tmp_path, "solo.vtt", CLEAN_VTT)
    out = tmp_path / "solo.md"
    assert cca.main([str(src), "--md", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith(
        "# Chapter cue audit — ")
    bad = _write(tmp_path, "bad.vtt", DIRTY_VTT)
    assert cca.main([str(bad)]) == 2  # stdout path, rc 2
    assert not (tmp_path / "reports").exists()


# Pin 10 — S5 unreadable source fails closed in the shared audit law.
def test_unreadable_source(tmp_path):
    pl = cca.audit_source(tmp_path / "nope.vtt")
    assert pl["clean"] is False
    assert pl["findings"][0]["kind"] == "source_unreadable"
    d = tmp_path / "d.vtt"
    d.mkdir()  # a directory where a file is expected -> OSError
    pl2 = cca.audit_source(d)
    assert pl2["clean"] is False
    assert pl2["findings"][0]["kind"] == "source_unreadable"


# Pin 11 — dogfood parity: the real repo sweep discovers every portfolio
# VTT and the on-disk reports equal a fresh run (dynamic count law).
def test_dogfood_parity(tmp_path):
    srcs = cca.discover_vtt_sources(HERE)
    assert len(srcs) >= 6  # good/bad fixtures, intro-chapters, 3 transcripts
    md_out = tmp_path / "chapter-cue-audit.md"
    js_out = tmp_path / "chapter-cue-audit.json"
    rc = cca.main(["--root", str(HERE), "--md", str(md_out), "--json", str(js_out)])
    assert rc in (0, 2)
    js = json.loads(js_out.read_text(encoding="utf-8"))
    assert js["n_files"] == len(srcs)
    assert [f["source"] for f in js["files"]] == [str(s) for s in srcs]
    md = md_out.read_text(encoding="utf-8")
    assert md.startswith("# Chapter cue audit sweep")
