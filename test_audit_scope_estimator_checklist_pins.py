"""Wave 186 pins — audit-scope-estimator deliverable checklist.

Same ase-core extraction harness as test_audit_scope_estimator_pins.py:
the shipped HTML is the source of truth. Asserts deliverables =
tier included (first, in order) + per-track deliverables in
DEPTH_TRACKS order, deduped, and that prices/tiers are unchanged.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "audit-scope-estimator.html"

DRIVER = """\
const core = require(process.argv[2]);
const scenarios = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
process.stdout.write(JSON.stringify(scenarios.map(s => core.estimateScope(s))));
"""


def _run(tmp_path, scenarios):
    core = tmp_path / "ase-core.js"
    core.write_text(re.search(r'<script id="ase-core">([\s\S]*?)</script>',
                              HTML.read_text(encoding="utf-8")).group(1), encoding="utf-8")
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    sc = tmp_path / "scenarios.json"
    sc.write_text(json.dumps(scenarios), encoding="utf-8")
    proc = subprocess.run(["node", str(driver), str(core), str(sc)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_deliverables_start_with_tier_included_and_add_track_items(tmp_path):
    (r,) = _run(tmp_path, [{"pages": 6, "depth": ["ux"], "cadence": "once"}])
    assert r["tierId"] == "starter" and r["price"] == 550
    assert r["deliverables"][:len(r["included"])] == r["included"]
    assert r["deliverables"][len(r["included"]):] == [
        "User-flow friction map with severity-ranked issues",
        "Information-architecture recommendations",
    ]


def test_track_order_is_canonical_not_input_order(tmp_path):
    (r,) = _run(tmp_path, [{"pages": 12, "depth": ["seo", "ux"], "cadence": "monthly"}])
    tail = r["deliverables"][len(r["included"]):]
    assert tail.index("User-flow friction map with severity-ranked issues") < \
        tail.index("Crawl and metadata audit (titles, canonicals, sitemaps)")


def test_all_tracks_yield_ten_deliverables_and_no_dupes(tmp_path):
    (r,) = _run(tmp_path, [{"pages": 8, "depth": ["surface", "ux", "perf", "a11y", "seo"], "cadence": "once"}])
    assert len(r["deliverables"]) == len(r["included"]) + 10
    assert len(r["deliverables"]) == len(set(r["deliverables"]))


def test_checklist_markup_and_summary_hooks_present():
    text = HTML.read_text(encoding="utf-8")
    assert 'id="ase-checklist"' in text and 'id="ase-checklist-progress"' in text
    assert "Deliverable checklist" in text
    assert "checkedDeliverables" in text and "Deliverable checklist:" in text
