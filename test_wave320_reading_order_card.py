"""Wave 320 — role-targeted reading-order card generator pins.

5 laws for scripts/reading_order_card.py + fixtures/reading-order-cards.json:
  L1 live dogfood: rendering the live spec emits 3 dark-theme cards (one per
     role) with rc=0; every card carries @media print + print-color-adjust
     (the dark theme survives paper) + the site dark bg #07090e.
  L2 machine payload: --json emits schema l3-portfolio/reading-order-card/v1,
     clean=true, findings=[], and one card record per role with entry counts
     equal to the spec (6/4/7).
  L3 finding laws: each validator kind fires on a synthetic tmp spec —
     broken_href (href not under site/), rank_gap (ranks != 1..N), air_gap
     (glassthorn/adult/nsfw token), bad_kind (kind outside the closed set),
     empty_role (zero entries) — and rc=2 whenever any finding exists.
  L4 curation coverage: all 6 case-study pages are referenced by >=1 role;
     every role has >=3 entries; every live-spec href resolves on disk.
  L5 render laws: ranks appear 1..N in document order, every rendered href
     carries the ../../site/ prefix, kind chips carry data-kind, and the
     renderer is deterministic (same role -> byte-identical cards).
"""

from __future__ import annotations

import importlib.util
import io
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

NESTED = Path(__file__).resolve().parent
CLI_PATH = NESTED / "scripts" / "reading_order_card.py"
SPEC_PATH = NESTED / "fixtures" / "reading-order-cards.json"
CASE_STUDIES = sorted((NESTED / "site" / "case-studies").glob("*.html"))

_spec = importlib.util.spec_from_file_location("reading_order_card_w320", CLI_PATH)
roc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(roc)


def _live_spec():
    return json.loads(SPEC_PATH.read_text())


def _run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = roc.main(argv)
    return rc, buf.getvalue()


def test_l1_live_dogfood_renders_three_dark_print_cards(tmp_path):
    rc, out = _run(["--spec", str(SPEC_PATH), "--out", str(tmp_path), "--json"])
    assert rc == 0, out
    cards = sorted(tmp_path.glob("reading-order-*.html"))
    assert [c.name for c in cards] == [
        "reading-order-agent-infra.html",
        "reading-order-ai-eval.html",
        "reading-order-red-team.html",
    ]
    for c in cards:
        t = c.read_text()
        assert "@media print" in t
        assert "print-color-adjust: exact" in t
        assert "#07090e" in t  # site dark bg
        assert roc.SCHEMA in t  # provenance footer


def test_l2_machine_payload_schema_and_counts(tmp_path):
    rc, out = _run(["--spec", str(SPEC_PATH), "--out", str(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["schema"] == "l3-portfolio/reading-order-card/v1"
    assert payload["clean"] is True and payload["findings"] == []
    counts = {c["role"]: c["entries"] for c in payload["cards"]}
    assert counts == {"ai-eval": 6, "red-team": 4, "agent-infra": 7}, counts
    spec_counts = {r["role"]: len(r["entries"]) for r in _live_spec()["roles"]}
    assert counts == spec_counts


def test_l3_finding_kinds_fire(tmp_path):
    good = _live_spec()

    def with_role(mutate):
        spec = json.loads(json.dumps(good))
        mutate(spec["roles"][0])
        p = tmp_path / "spec.json"
        p.write_text(json.dumps(spec))
        rc, out = _run(["--spec", str(p), "--out", str(tmp_path / "out"), "--json"])
        return rc, json.loads(out)

    rc, payload = with_role(lambda r: r["entries"][0].update(href="media/videos/nope-30s.mp4"))
    assert rc == 2 and any(f["kind"] == "broken_href" for f in payload["findings"])

    rc, payload = with_role(lambda r: r["entries"][1].update(rank=9))
    assert rc == 2 and any(f["kind"] == "rank_gap" for f in payload["findings"])

    rc, payload = with_role(lambda r: r["entries"][0].update(why="glassthorn crossover link"))
    assert rc == 2 and any(f["kind"] == "air_gap" for f in payload["findings"])

    rc, payload = with_role(lambda r: r["entries"][0].update(kind="podcast"))
    assert rc == 2 and any(f["kind"] == "bad_kind" for f in payload["findings"])

    rc, payload = with_role(lambda r: r.update(entries=[]))
    assert rc == 2 and any(f["kind"] == "empty_role" for f in payload["findings"])

    rc, out = _run(["--spec", str(SPEC_PATH), "--out", str(tmp_path / "out"), "--json"])
    payload = json.loads(out)
    assert rc == 0 and payload["clean"] is True


def test_l4_curation_coverage():
    spec = _live_spec()
    roles = {r["role"]: r for r in spec["roles"]}
    assert set(roles) == {"ai-eval", "red-team", "agent-infra"}
    for name, role in roles.items():
        assert len(role["entries"]) >= 3, name
    referenced = {e["href"] for r in roles.values() for e in r["entries"] if e["kind"] == "case-study"}
    study_rel = {f"case-studies/{p.name}" for p in CASE_STUDIES}
    assert len(CASE_STUDIES) == 6
    assert study_rel <= referenced, study_rel - referenced
    base = NESTED / "site"
    for r in roles.values():
        for e in r["entries"]:
            assert (base / e["href"]).is_file(), e["href"]


def test_l5_render_laws(tmp_path):
    spec = _live_spec()
    role = spec["roles"][0]
    card = roc.render_card(role)
    ranks = [int(m) for m in re.findall(r'<span class="ro-rank">(\d+)</span>', card)]
    n = len(role["entries"])
    assert ranks == list(range(1, n + 1)), ranks
    hrefs = re.findall(r'href="([^"]+)"', card)
    assert all(h.startswith(roc.HREF_PREFIX) for h in hrefs)
    assert len(hrefs) == n
    kinds = re.findall(r'<span class="ro-kind" data-kind="([^"]+)"', card)
    assert kinds == [e["kind"] for e in sorted(role["entries"], key=lambda x: x["rank"])]
    # determinism: rendering the same role twice is byte-identical
    assert roc.render_card(role) == card
    # validate() over the live spec is clean
    assert roc.validate(spec) == []
