import json
import subprocess
import sys
from pathlib import Path

from tools.card_summary_len_cli import InputError, active_verbs, audit_cards, main

CLI = Path(__file__).with_name("card_summary_len_cli.py")
GOOD = ("Audits eval runs, flags regressions, and renders contrast-checked "
        "badges for results.")
LONG = "Measures " + ("latency across every model and slice. " * 12)  # > desktop cap


def test_clean_card_passes():
    rows, summary = audit_cards({"cards": [{"id": "badge-demo", "summary": GOOD}]})
    assert summary["pass"] == 1 and rows[0]["ok"] and rows[0]["active_verbs"]
    assert rows[0]["mobile_ok"] and rows[0]["desktop_ok"]


def test_length_caps_and_previews():
    rows, _ = audit_cards([{"id": "long", "summary": LONG}])
    assert not rows[0]["mobile_ok"] and not rows[0]["desktop_ok"]
    assert rows[0]["mobile_preview"].endswith("…") and len(rows[0]["mobile_preview"]) <= 121
    assert rows[0]["desktop_preview"].endswith("…")
    assert {i["kind"] for i in rows[0]["issues"]} >= {"over_mobile", "over_desktop"}
    rows, _ = audit_cards([{"id": "short", "summary": "Measures things."}])
    assert any(i["kind"] == "too_short" for i in rows[0]["issues"])


def test_verb_and_voice_rules():
    assert active_verbs("This audits and measures results") == ["audits", "measures"]
    assert active_verbs("The results are shown here") == []
    rows, _ = audit_cards([{"id": "passive", "summary":
        "The results are measured by the harness and then published on the site."}])
    assert any(i["kind"] == "passive_voice" for i in rows[0]["issues"])
    rows, _ = audit_cards([{"id": "weak", "summary":
        "This page contains information about evaluation results and their history."}])
    assert any(i["kind"] == "no_active_verb" for i in rows[0]["issues"])


def test_aliases_and_content_rules():
    rows, _ = audit_cards([{"title": "alias-card", "blurb": GOOD}])
    assert rows[0]["id"] == "alias-card" and rows[0]["ok"]
    for summary, kind in [("Measures L2 results for the showcase page today.", "air_gap"),
                          ("Lorem ipsum placeholder text measures nothing here.", "placeholder")]:
        rows, _ = audit_cards([{"id": "x", "summary": summary}])
        assert any(i["kind"] == kind for i in rows[0]["issues"]), summary


def test_validation():
    for bad in ([], {"cards": []}, [{"summary": GOOD}], [{"id": "x"}],
                [{"id": "x", "summary": "   "}]):
        try:
            audit_cards(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    try:
        audit_cards([{"id": "x", "summary": GOOD}], mobile_max=300, desktop_max=120)
        raise AssertionError("expected InputError for cap ordering")
    except InputError:
        pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "cards.json"
    src.write_text(json.dumps({"cards": [{"id": "badge-demo", "summary": GOOD}]}))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/card-summary-len/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src), "--mobile-max", "50", "--min-chars", "10"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "over_mobile" not in r.stdout  # text mode
