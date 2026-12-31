"""Wave 187 pins — publication-impact-timeline milestone filter.

Extracts the shipped <script id="pit-core"> from the HTML (source of
truth) and runs filterMilestones under node, plus static markup checks
that every milestone and proof chip carries the data the UI reads.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "publication-impact-timeline.html"

ITEMS = [
    {"id": "era1", "kind": "training", "text": "Ph.D. kappa inter-rater reliability", "proofs": ["outcome", "outcome"]},
    {"id": "era2", "kind": "funding", "text": "2 NSF-funded faculty years", "proofs": ["artifact"]},
    {"id": "era3", "kind": "leadership", "text": "Associate Director grant compliance audit", "proofs": ["outcome", "outcome", "artifact"]},
    {"id": "era4", "kind": "literature", "text": "arXiv JEPA world-model lineage", "proofs": ["citation", "citation"]},
    {"id": "era5", "kind": "systems", "text": "Audit-grade AI evaluation vault", "proofs": ["artifact", "artifact", "artifact"]},
]

DRIVER = """\
const core = require(process.argv[2]);
const scenarios = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const items = JSON.parse(require('fs').readFileSync(process.argv[4], 'utf8'));
process.stdout.write(JSON.stringify(scenarios.map(s => core.filterMilestones(items, s))));
"""


def _run(tmp_path, scenarios):
    core = tmp_path / "pit-core.js"
    core.write_text(re.search(r'<script id="pit-core">([\s\S]*?)</script>',
                              HTML.read_text(encoding="utf-8")).group(1), encoding="utf-8")
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    sc = tmp_path / "scenarios.json"
    sc.write_text(json.dumps(scenarios), encoding="utf-8")
    it = tmp_path / "items.json"
    it.write_text(json.dumps(ITEMS), encoding="utf-8")
    proc = subprocess.run(["node", str(driver), str(core), str(sc), str(it)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _visible(results, idx=0):
    return [r["id"] for r in results[idx] if r["visible"]]


def test_all_shows_everything(tmp_path):
    (res,) = _run(tmp_path, [{}])
    assert _visible([res]) == [i["id"] for i in ITEMS]


def test_kind_and_proof_compose(tmp_path):
    (res,) = _run(tmp_path, [{"kind": "leadership", "proof": "outcome"}])
    assert _visible([res]) == ["era3"]
    assert res[2]["visibleProofs"] == ["outcome", "outcome"]


def test_proof_only_keeps_milestones_with_that_proof(tmp_path):
    (res,) = _run(tmp_path, [{"proof": "citation"}])
    assert _visible([res]) == ["era4"]


def test_query_is_case_insensitive_substring(tmp_path):
    (res,) = _run(tmp_path, [{"query": "KAPPA"}])
    assert _visible([res]) == ["era1"]
    (res,) = _run(tmp_path, [{"query": "zzz-no-match"}])
    assert _visible([res]) == []

def test_markup_has_kinds_proofs_and_filters():
    text = HTML.read_text(encoding="utf-8")
    for kind in ("training", "funding", "leadership", "literature", "systems"):
        assert f'data-kind="{kind}"' in text
    for proof in ("citation", "outcome", "artifact"):
        assert f'data-proof="{proof}"' in text
    assert 'id="pit-search"' in text and 'id="pit-status"' in text
    assert 'data-pit-kind="all"' in text and 'data-pit-proof="all"' in text
    assert len(re.findall(r'<a class="tl-chip" data-proof=', text)) == 11
