"""Wave 187 pins — falsification-gate pass/return walkthrough.

Loads the shipped site/maf-walkthrough.js under node (pure step builder)
and checks the 4-step claim -> checks -> verdict -> outcome shape against
real cases parsed from the generated site/maf-sim-data.js.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
JS = REPO / "site" / "maf-walkthrough.js"
HTML = REPO / "site" / "multi-agent-falsification-gates.html"


def _cases():
    t = (REPO / "site" / "maf-sim-data.js").read_text(encoding="utf-8")
    s = t.index("Object.freeze(") + len("Object.freeze(")
    return json.loads(t[s:t.rindex(")")])["cases"]


def _steps(case):
    driver = "const m=require(process.argv[2]);const c=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8'));process.stdout.write(JSON.stringify(m.walkthroughSteps(c)));"
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "driver.js").write_text(driver)
        (d / "case.json").write_text(json.dumps(case))
        proc = subprocess.run(["node", str(d / "driver.js"), str(JS), str(d / "case.json")],
                              capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_four_steps_in_order_for_every_case():
    for c in _cases():
        steps = _steps(c)
        assert [s["id"] for s in steps] == ["claim", "checks", "verdict", "outcome"]
        assert steps[0]["body"] == c["claim"]
        assert c["prose_verdict"] in steps[2]["body"]
        assert c["mechanical_verdict"] in steps[2]["body"]
        assert c["trap"] in steps[3]["body"]


def test_checks_step_shows_disk_facts_not_prose():
    c = next(x for x in _cases() if not x["on_disk"])
    steps = _steps(c)
    assert "on disk: NO" in steps[1]["body"]
    assert "disk exit code: " + str(c["disk_exit_code"]) in steps[1]["body"]


def test_markup_wires_stepper_and_deep_dives():
    text = HTML.read_text(encoding="utf-8")
    for ident in ('id="mf-walkthrough"', 'id="mf-wt-select"', 'id="mf-wt-prev"',
                  'id="mf-wt-next"', 'id="mf-wt-panel"', 'id="mf-wt-status"'):
        assert ident in text
    assert 'src="maf-walkthrough.js"' in text
    assert 'href="#deep-dive"' in text and 'href="proof-matrix.html"' in text
