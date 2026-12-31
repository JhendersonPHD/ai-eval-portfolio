"""Wave 519 (MM4) — intro_timing_cli unit tests.

Hermetic: tmp_path JSON fixtures only, no network, no clock, no repo
state. Covers host-window resolution (key / segment / cold_open / none),
H1-H3, X1 fail-closed, the marker-dialect and open-tail advisories,
--host-max-s override, the rc matrix (0/1/2/3 + --strict-advisories),
protected-path refusal, and byte determinism.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "intro_timing_cli.py"


def run_cli(args, cwd=None):
    return subprocess.run(
        [sys.executable, str(CLI), *args], capture_output=True, text=True,
        cwd=str(cwd or REPO), timeout=120)


def timeline(tmp_path, doc, name="showcase.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def audit(tmp_path, doc, extra=(), name="showcase.json"):
    p = timeline(tmp_path, doc, name)
    r = run_cli(["--files", str(p), "--json", "--quiet", *extra])
    return r, (json.loads(r.stdout) if r.stdout.strip() else None)


def laws(doc):
    return sorted(f["law"] for f in doc["findings"])


# ------------------------------------------------------- spec-conformant


def test_spec_timeline_clean(tmp_path):
    """The live intro-chapters shape: cues start at 6.5 => cold open == 6.5s."""
    r, p = audit(tmp_path, {
        "max_duration_s": 90.0, "cues": [
            {"identifier": "ch1", "title": "rigor", "start_s": 6.5,
             "end_s": 22.0},
            {"identifier": "ch2", "title": "charts", "start_s": 22.0,
             "end_s": 42.0},
            {"identifier": "ch3", "title": "metrics", "start_s": 42.0,
             "end_s": 64.0}]})
    assert r.returncode == 0, r.stderr
    assert p["errors"] == 0 and p["advisories"] == 0
    assert p["entries"][0]["host_source"] == "cold_open"
    assert p["entries"][0]["host_end_s"] == 6.5


def test_declared_host_key_at_cap_clean(tmp_path):
    r, p = audit(tmp_path, {"intro_s": 6.5, "duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 6.5, "end_s": 30.0},
        {"id": "c2", "start_s": 30.0, "end_s": 60.0}]})
    assert r.returncode == 0, r.stdout
    assert p["entries"][0]["host_source"] == "key"


def test_shorter_host_window_clean(tmp_path):
    """The cap is a ceiling: a 3.0s presenter window is legal."""
    r, p = audit(tmp_path, {"host_end_s": 3.0, "duration_s": 90.0,
                            "chapters": [
                                {"id": "c1", "start_s": 3.0,
                                 "end_s": 40.0}]})
    assert r.returncode == 0 and p["findings"] == []


# ------------------------------------------------------------------- H1


def test_host_key_over_cap_error(tmp_path):
    r, p = audit(tmp_path, {"intro_s": 9.25, "duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 9.25, "end_s": 40.0}]})
    assert r.returncode == 1
    f = p["findings"][0]
    assert (f["law"], f["name"]) == ("H1", "host_window_over_cap")
    assert f["over_s"] == 2.75 and f["source"] == "key"


def test_host_key_within_tolerance_clean(tmp_path):
    r, p = audit(tmp_path, {"intro_s": 6.5005, "duration_s": 90.0,
                            "chapters": [
                                {"id": "c1", "start_s": 6.5005,
                                 "end_s": 40.0}]})
    assert r.returncode == 0, p["findings"]


def test_host_segment_over_cap_error(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "intro", "title": "Jonathon on camera", "start_s": 0.0,
         "end_s": 14.0},
        {"id": "c1", "start_s": 14.0, "end_s": 60.0}]})
    assert r.returncode == 1
    f = p["findings"][0]
    assert f["law"] == "H1" and f["source"] == "segment" and f["index"] == 0


def test_marker_segment_cap_uses_next_start(tmp_path):
    """Start-only markers: the host beat's end is the NEXT beat's start."""
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "cold_open", "start": 0.0}, {"id": "b", "start": 11.0},
        {"id": "c", "start": 40.0}]})
    f = [x for x in p["findings"] if x["law"] == "H1"][0]
    assert f["host_end_s"] == 11.0 and f["source"] == "segment"
    assert p["entries"][0]["marker_dialect"] is True


def test_cold_open_run_over_cap_error(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 20.0, "end_s": 60.0}]})
    f = [x for x in p["findings"] if x["law"] == "H1"][0]
    assert f["source"] == "cold_open" and f["host_end_s"] == 20.0


def test_host_max_override(tmp_path):
    doc = {"duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 8.0, "end_s": 60.0}]}
    _, p = audit(tmp_path, doc, extra=["--host-max-s", "12"])
    assert p["errors"] == 0
    r, p = audit(tmp_path, doc, extra=["--host-max-s", "5"])
    assert r.returncode == 1 and p["errors"] == 1


# ------------------------------------------------------------------- H2


def test_host_segment_not_at_zero_error(tmp_path):
    """A host-marked beat that is not the opening frame breaks 'FIRST'."""
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "title", "start_s": 0.0, "end_s": 1.5},
        {"id": "host_intro", "start_s": 1.5, "end_s": 5.0}]})
    assert r.returncode == 1
    f = [x for x in p["findings"] if x["law"] == "H2"][0]
    assert f["host_start_s"] == 1.5 and f["source"] == "segment"


def test_host_segment_late_start_with_over_cap(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "host", "start_s": 2.0, "end_s": 9.0},
        {"id": "c1", "start_s": 9.0, "end_s": 60.0}]})
    assert "H2" in laws(p) and "H1" in laws(p)


# ------------------------------------------------------------------- H3


def test_declared_key_disagrees_with_first_beat(tmp_path):
    r, p = audit(tmp_path, {"intro_s": 6.5, "duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 10.0, "end_s": 60.0}]})
    f = [x for x in p["findings"] if x["law"] == "H3"][0]
    assert f["delta_s"] == 3.5 and r.returncode == 1


def test_declared_key_run_overlap(tmp_path):
    r, p = audit(tmp_path, {"intro_s": 12.0, "duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 8.0, "end_s": 60.0}]})
    f = [x for x in p["findings"] if x["law"] == "H3"][0]
    assert f["delta_s"] == -4.0


def test_h3_not_double_counted_for_segment_host(tmp_path):
    """A hole after a host SEGMENT is W183's gap algebra (G1), never H3."""
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "opening", "start_s": 0.0, "end_s": 4.0},
        {"id": "c1", "start_s": 9.0, "end_s": 60.0}]})
    assert "H3" not in laws(p) and "H1" not in laws(p)
    entry = p["entries"][0]
    assert entry["host_source"] == "segment" and entry["host_end_s"] == 4.0


# ------------------------------------------------------------------- A1-A3


def test_host_unidentified_advisory(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 0.0, "end_s": 45.0}]})
    assert r.returncode == 0
    assert laws(p) == ["A1"]
    assert p["entries"][0]["host_source"] == "none"


def test_strict_advisories_flips_rc(tmp_path):
    doc = {"duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 0.0, "end_s": 45.0}]}
    r, _ = audit(tmp_path, doc, extra=["--strict-advisories"])
    assert r.returncode == 1


def test_open_tail_advisory(tmp_path):
    r, p = audit(tmp_path, {"chapters": [{"id": "a", "start": 0.0},
                                        {"id": "b", "start": 4.0}]})
    assert "A3" in laws(p) and "A2" in laws(p)
    assert p["entries"][0]["total_s"] is None


def test_host_segment_with_open_tail_no_end(tmp_path):
    """Sole host beat with no declared total: end unresolvable -> X1."""
    r, p = audit(tmp_path, {"chapters": [{"id": "host", "start_s": 0.0}]})
    assert r.returncode == 1
    assert any(f["law"] == "X1" and "no resolvable end" in f["detail"]
               for f in p["findings"])


# ------------------------------------------------------------------- X1


def test_non_object_beat_error(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "chapters": [
        "0:06 intro", {"id": "c1", "start_s": 6.0, "end_s": 60.0}]})
    assert any(f["law"] == "X1" and f["index"] == 0 for f in p["findings"])


def test_beat_without_start_error(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0,
                            "chapters": [{"id": "c1", "title": "no time"}]})
    assert r.returncode == 1 and laws(p) == ["X1"]


def test_missing_chapters_list_error(tmp_path):
    r, p = audit(tmp_path, {"duration_s": 90.0, "title": "showcase"})
    assert r.returncode == 1 and laws(p) == ["X1"]


def test_chapters_as_int_is_malformed(tmp_path):
    """An explicit file whose 'chapters' key is an int is X1, not a pass."""
    r, p = audit(tmp_path, {"chapters": 5, "errors": 0})
    assert r.returncode == 1 and laws(p) == ["X1"]


# ------------------------------------------------------------- rc matrix


def test_rc2_no_sources(tmp_path):
    r = run_cli(["--root", str(tmp_path / "nothing-here")])
    assert r.returncode == 2 and "no JSON sources" in r.stderr


def test_rc2_bad_tol(tmp_path):
    p = timeline(tmp_path, {"chapters": [{"start_s": 0.0}]})
    r = run_cli(["--files", str(p), "--tol-s", "-1"])
    assert r.returncode == 2


def test_rc2_nonpositive_host_max(tmp_path):
    p = timeline(tmp_path, {"chapters": [{"start_s": 0.0}]})
    r = run_cli(["--files", str(p), "--host-max-s", "0"])
    assert r.returncode == 2


def test_rc2_unreadable_explicit(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text("{not json", encoding="utf-8")
    r = run_cli(["--files", str(p)])
    assert r.returncode == 2 and "unreadable" in r.stderr


def test_rc3_protected_root():
    r = run_cli(["--root", "/home/jonathon/ZWork"])
    assert r.returncode == 3 and "protected" in r.stderr


def test_rc3_protected_output(tmp_path):
    p = timeline(tmp_path, {"chapters": [{"start_s": 0.0, "end_s": 1.0}]})
    r = run_cli(["--files", str(p), "--out", "/home/jonathon/Probate/x.md"])
    assert r.returncode == 3


def test_refuses_output_inside_scanned_root(tmp_path):
    root = tmp_path / "sweep"
    root.mkdir()
    timeline(root, {"chapters": [{"start_s": 0.0, "end_s": 1.0}]})
    r = run_cli(["--root", str(root), "--out", str(root / "rep.md")])
    assert r.returncode == 2 and "scanned root" in r.stderr


# ---------------------------------------------------------- sweep semantics


def test_sweep_skips_non_timelines_counts_them(tmp_path):
    root = tmp_path / "sweep"
    root.mkdir()
    timeline(root, {"chapters": [{"start_s": 0.0, "end_s": 6.0},
                                {"start_s": 6.0, "end_s": 60.0}]},
             name="good.json")
    timeline(root, {"summary": "a report"}, name="report.json")
    (root / "bad.json").write_text("{oops", encoding="utf-8")
    r = run_cli(["--root", str(root), "--json", "--quiet"])
    p = json.loads(r.stdout)
    assert p["sources"] == 3 and p["audited"] == 1 and p["skipped"] == 2
    assert p["errors"] == 0
    assert any("skipped (unreadable)" in n for n in p["notes"])
    assert any("skipped (not a timeline)" in n for n in p["notes"])


def test_dotgit_dirs_ignored(tmp_path):
    root = tmp_path / "sweep"
    (root / ".git").mkdir(parents=True)
    timeline(root / ".git", {"chapters": [{"start_s": 30.0}]},
             name="hook.json")
    timeline(root, {"chapters": [{"start_s": 0.0, "end_s": 40.0}]},
             name="real.json")
    r = run_cli(["--root", str(root), "--json", "--quiet"])
    p = json.loads(r.stdout)
    assert p["sources"] == 1 and p["entries"][0]["file"].endswith("real.json")


# ------------------------------------------------------------ report output


def test_report_files_written_and_deterministic(tmp_path):
    doc = {"intro_s": 9.0, "duration_s": 90.0, "chapters": [
        {"id": "c1", "start_s": 9.0, "end_s": 50.0},
        {"id": "c2", "start_s": 50.0, "end_s": 90.0}]}
    p = timeline(tmp_path, doc)
    md1, js1 = tmp_path / "a.md", tmp_path / "a.json"
    md2, js2 = tmp_path / "b.md", tmp_path / "b.json"
    for md, js in ((md1, js1), (md2, js2)):
        r = run_cli(["--files", str(p), "--out", str(md),
                     "--json-out", str(js)])
        assert r.returncode == 1
    digest = lambda f: hashlib.md5(f.read_bytes()).hexdigest()  # noqa: E731
    assert digest(md1) == digest(md2) and digest(js1) == digest(js2)
    text = md1.read_text(encoding="utf-8")
    assert "H1 host_window_over_cap" in text
    assert "l3-portfolio/intro-timing/v1" in text


def test_json_flag_prints_even_with_out(tmp_path):
    p = timeline(tmp_path, {"chapters": [{"start_s": 0.0, "end_s": 4.0}]})
    md = tmp_path / "r.md"
    r = run_cli(["--files", str(p), "--out", str(md), "--json", "--quiet"])
    assert md.exists()
    assert json.loads(r.stdout)["schema"] == "l3-portfolio/intro-timing/v1"
