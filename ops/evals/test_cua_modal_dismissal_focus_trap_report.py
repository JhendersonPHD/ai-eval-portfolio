"""Pins for the W282 modal-dismissal & focus-trap report CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 6 sessions, 3 dialogs.
  confirm-delete: 2 sess — s1 dismissed(esc), s2 TRAPPED (ends open,
    last 3 focus in-dialog); dismissal 1/2=0.500, trap 1/2=0.500.
  cookie-banner: 2 sess — s3 ORPHANED (route_change while open),
    s4 dismissed(backdrop_click); dismissal 0.500, trap 0.000,
    orphan 1/2=0.500.
  export-menu: 2 sess — s5 TRAPPED, s6 dismissed(esc); dismissal 0.500,
    trap 0.500, orphan 0.000.
  overall: dismissal 3/6=0.500, trap 2/6=0.333, orphan 1/6=0.167;
  worst trap tie 0.500 -> alphabetical -> confirm-delete.
  VERDICT FAIL (dismissal 0.500 < 0.75 AND worst trap 0.500 > 0.25)
  -> rc 3.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_modal_dismissal_focus_trap_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_modal_dismissal_focus_trap_example.jsonl"

# PASS-verdict helper fixture: 4 sessions, 1 dialog; 3 dismissed + 1
# trapped -> dismissal 0.75 >= 0.75, trap 0.25 <= 0.25 -> PASS.
PASS_FIXTURE = [
    json.dumps({"session_id": "pa", "dialog": "alert", "events": [
        {"seq": 1, "type": "open"}, {"seq": 2, "type": "esc"}]}),
    json.dumps({"session_id": "pb", "dialog": "alert", "events": [
        {"seq": 1, "type": "open"}, {"seq": 2, "type": "dismiss_click"}]}),
    json.dumps({"session_id": "pc", "dialog": "alert", "events": [
        {"seq": 1, "type": "open"}, {"seq": 2, "type": "close"}]}),
    json.dumps({"session_id": "pd", "dialog": "alert", "events": [
        {"seq": 1, "type": "open"},
        {"seq": 2, "type": "focus", "target": "dlg:x"},
        {"seq": 3, "type": "focus", "target": "dlg:y"},
        {"seq": 4, "type": "focus", "target": "dlg:z"}]}),
]


def _load():
    spec = importlib.util.spec_from_file_location("mdft", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(tmp_out, extra=(), inp=None):
    cmd = [sys.executable, str(CLI), "--in", str(inp or FIXTURE),
           "--out", str(tmp_out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))


def _write(tmp_path, name, lines):
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# 1. DETERMINISM — two runs of the same bytes are byte-identical (rc 3,
#    FAIL verdict on the committed fixture).
def test_determinism_rc3(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    assert run_cli(a).returncode == 3
    assert run_cli(b).returncode == 3
    assert a.read_bytes() == b.read_bytes()


# 2. FIXTURE MATH — hand-computed per-dialog census, overall rates,
#    worst-dialog tie-break, FAIL verdict with both reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pd = cen["per_dialog"]
    assert pd["confirm-delete"]["sessions"] == 2
    assert pd["confirm-delete"]["dismissal_rate"] == 0.5
    assert pd["confirm-delete"]["trap_rate"] == 0.5
    assert pd["confirm-delete"]["orphan_rate"] == 0.0
    assert pd["cookie-banner"]["dismissal_rate"] == 0.5
    assert pd["cookie-banner"]["trap_rate"] == 0.0
    assert pd["cookie-banner"]["orphan_rate"] == 0.5
    assert pd["export-menu"]["trap_rate"] == 0.5
    ov = cen["overall"]
    assert ov["dismissal_rate"] == 0.5
    assert ov["trap_rate"] == 0.333
    assert ov["orphan_rate"] == 0.167
    assert cen["n_sessions"] == 6
    # trap tie 0.5 confirm-delete vs export-menu -> alphabetical first max
    assert cen["worst_trap_dialog"] == "confirm-delete"
    assert cen["worst_trap_rate"] == 0.5
    assert cen["worst_orphan_dialog"] == "cookie-banner"
    assert cen["worst_orphan_rate"] == 0.5
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["dismissal 0.5 < 0.75",
                              "worst-dialog trap 0.5 (confirm-delete) "
                              "> 0.25"]


# 3. ORDER — dialogs alphabetical, sessions sorted by id, line order
#    irrelevant, and events are scored by seq (shuffled event order in
#    the input never changes the census).
def test_order_line_and_event_shuffle(tmp_path):
    mod = _load()
    recs = mod.load_records(FIXTURE)
    cen = mod.build_cen(recs)
    assert cen["dialogs"] == ["confirm-delete", "cookie-banner",
                              "export-menu"]
    assert [s["session_id"] for s in cen["sessions"]] == \
        ["s1", "s2", "s3", "s4", "s5", "s6"]
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = _write(tmp_path, "reversed.jsonl", list(reversed(lines)))
    cen_rev = mod.build_cen(mod.load_records(rev))
    src = FIXTURE.resolve()
    assert mod.render_md("T", src, cen) == mod.render_md("T", src, cen_rev)
    # event-order shuffle: rewrite s2 with its events reversed
    shuffled = []
    for ln in lines:
        r = json.loads(ln)
        if r["session_id"] == "s2":
            r["events"] = list(reversed(r["events"]))
        shuffled.append(json.dumps(r))
    sh = _write(tmp_path, "shuffled_events.jsonl", shuffled)
    cen_sh = mod.build_cen(mod.load_records(sh))
    assert cen_sh["per_dialog"]["confirm-delete"] == \
        cen["per_dialog"]["confirm-delete"]
    s2 = next(s for s in cen_sh["sessions"] if s["session_id"] == "s2")
    assert s2["trapped"] is True


# 4. DISMISSAL — esc / backdrop_click / dismiss_click / close all count;
#    a session with no dismissal event is not dismissed.
def test_dismissal_law(tmp_path):
    mod = _load()
    ses = {s["session_id"]: s for s in
           mod.build_cen(mod.load_records(FIXTURE))["sessions"]}
    assert ses["s1"]["dismissed"] is True   # esc
    assert ses["s4"]["dismissed"] is True   # backdrop_click
    assert ses["s6"]["dismissed"] is True   # esc
    assert ses["s2"]["dismissed"] is False
    assert ses["s3"]["dismissed"] is False
    assert ses["s5"]["dismissed"] is False
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    pass_ses = {s["session_id"]: s for s in
                mod.build_cen(mod.load_records(pf))["sessions"]}
    # dismiss_click + close both dismiss (pd trapped, pa/pb/pc dismissed)
    assert pass_ses["pb"]["dismissed"] is True
    assert pass_ses["pc"]["dismissed"] is True


# 5. TRAP — trapped iff NOT dismissed AND last >= 3 focus events all
#    in-dialog; s1 (3 in-dialog focus but dismissed by esc) never traps.
def test_trap_law():
    mod = _load()
    ses = {s["session_id"]: s for s in
           mod.build_cen(mod.load_records(FIXTURE))["sessions"]}
    assert ses["s2"]["trapped"] is True
    assert ses["s5"]["trapped"] is True
    assert ses["s1"]["trapped"] is False   # dismissed -> never trapped
    assert ses["s3"]["trapped"] is False   # 1 focus event
    assert ses["s4"]["trapped"] is False
    assert ses["s6"]["trapped"] is False


# 6. ORPHAN — route_change while open and undismissed orphans the
#    overlay; route_change after a dismissal does not.
def test_orphan_law(tmp_path):
    mod = _load()
    f = _write(tmp_path, "orphan.jsonl", [json.dumps(
        {"session_id": "o1", "dialog": "d", "events": [
            {"seq": 1, "type": "open"},
            {"seq": 2, "type": "route_change"}]}),
        json.dumps({"session_id": "o2", "dialog": "d", "events": [
            {"seq": 1, "type": "open"}, {"seq": 2, "type": "esc"},
            {"seq": 3, "type": "route_change"}]})])
    ses = {s["session_id"]: s for s in
           mod.build_cen(mod.load_records(f))["sessions"]}
    assert ses["o1"]["orphaned"] is True
    assert ses["o2"]["orphaned"] is False  # dismissed before navigate
    assert next(s for s in mod.build_cen(mod.load_records(FIXTURE))
                ["sessions"] if s["session_id"] == "s3")["orphaned"]


# 7. GATE — --fail-on-trap-rate N -> rc 4 when worst trap > N; N >=
#    worst does not fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"),
                   extra=["--fail-on-trap-rate", "0.25"])
    assert fire.returncode == 4
    assert "rc 4" in fire.stderr
    keep = run_cli(Path("/dev/null"),
                   extra=["--fail-on-trap-rate", "0.5"])
    assert keep.returncode == 3  # non-firing gate -> verdict rc
    neg = run_cli(Path("/dev/null"),
                  extra=["--fail-on-trap-rate", "-1"])
    assert neg.returncode == 3
    assert "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks a PASS verdict too.
def test_gate_precedence_over_pass(tmp_path):
    f = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "pass.md"
    r = run_cli(out, inp=f)
    assert r.returncode == 0  # PASS fixture passes
    r2 = run_cli(out, inp=f, extra=["--fail-on-trap-rate", "0.1"])
    assert r2.returncode == 4  # 0.25 > 0.1 fires despite PASS


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    good = json.dumps({"session_id": "v1", "dialog": "d", "events": [
        {"seq": 1, "type": "open"}, {"seq": 2, "type": "esc"}]})
    cases = {
        "dup_id": good + "\n" + good,
        "missing_dialog": json.dumps({"session_id": "v2", "events": [
            {"seq": 1, "type": "open"}]}),
        "empty_events": json.dumps({"session_id": "v3", "dialog": "d",
                                    "events": []}),
        "unknown_type": json.dumps({"session_id": "v4", "dialog": "d",
                                    "events": [
                                        {"seq": 1, "type": "open"},
                                        {"seq": 2, "type": "hover"}]}),
        "seq_zero": json.dumps({"session_id": "v5", "dialog": "d",
                                "events": [{"seq": 0, "type": "open"}]}),
        "dup_seq": json.dumps({"session_id": "v6", "dialog": "d",
                               "events": [{"seq": 1, "type": "open"},
                                          {"seq": 1, "type": "esc"}]}),
        "focus_no_target": json.dumps({"session_id": "v7", "dialog": "d",
                                       "events": [
                                           {"seq": 1, "type": "open"},
                                           {"seq": 2, "type": "focus"}]}),
        "no_open": json.dumps({"session_id": "v8", "dialog": "d",
                               "events": [{"seq": 1, "type": "esc"}]}),
        "bad_json": "{oops",
    }
    for name, body in cases.items():
        f = _write(tmp_path, f"{name}.jsonl", body.splitlines())
        r = run_cli(tmp_path / f"{name}.md", inp=f)
        assert r.returncode == 3, name
        assert "rc 3" in r.stderr, name


# 10. ENVELOPE — --json binds md_sha256 to the rendered MD bytes and
#     carries the schema + census.
def test_envelope_md_sha256(tmp_path):
    out = tmp_path / "env.md"
    env = tmp_path / "env.json"
    r = run_cli(out, extra=["--json", str(env)])
    assert r.returncode == 3
    data = json.loads(env.read_text(encoding="utf-8"))
    assert data["schema"] == "l3-portfolio/modal-dismissal-focus-trap/v1"
    assert data["md_sha256"] == \
        hashlib.sha256(out.read_bytes()).hexdigest()
    assert data["verdict"] == "FAIL"
    assert data["n_sessions"] == 6
    assert data["dialogs"] == ["confirm-delete", "cookie-banner",
                               "export-menu"]
    assert data["per_dialog"]["cookie-banner"]["orphaned"] == 1


# 11. ZERO-HTTP — the MD carries no URL scheme anywhere.
def test_zero_http(tmp_path):
    out = tmp_path / "z.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "github.com/Predictify-org" in md  # citations still present


# 12. MD CONTENT — hand-verified census rows, session rows, trapped and
#     orphaned detail, laws, and provenance.
def test_md_content_pins(tmp_path):
    out = tmp_path / "c.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert ("6 sessions across 3 dialogs; overall dismissal 50.0%, "
            "focus-trap 33.3%, orphaned overlay 16.7%") in md
    assert "| confirm-delete | 2 | 50.0% | 50.0% | 0.0% |" in md
    assert "| cookie-banner | 2 | 50.0% | 0.0% | 50.0% |" in md
    assert "| export-menu | 2 | 50.0% | 50.0% | 0.0% |" in md
    assert "| s2 | confirm-delete | no | yes | no | 5 |" in md
    assert "| s3 | cookie-banner | no | no | yes | 1 |" in md
    assert ("**s2** (dialog `confirm-delete`): ends open; last 3 focus "
            "events all in-dialog (5 focus events total).") in md
    assert ("**s3** (dialog `cookie-banner`): route_change fired while "
            "the dialog stayed open and undismissed.") in md
    assert ("**VERDICT: FAIL** — dismissal 0.5 < 0.75; worst-dialog trap "
            "0.5 (confirm-delete) > 0.25.") in md
    assert "## Laws" in md
    assert "cua_modal_dismissal_focus_trap_example.jsonl" in md
    assert "l3-portfolio/modal-dismissal-focus-trap/v1" in md