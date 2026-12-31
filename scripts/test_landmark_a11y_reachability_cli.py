#!/usr/bin/env python3
"""W461 — offline tests for ``landmark_a11y_reachability_cli``.

Exactly five tests, all ``tmp_path``, no network, no clock, no repo fixtures
written. Each asserts a behaviour an incumbent landmark gate gets wrong
(W268 counts removed landmarks; W366 has no ``inert``/``dialog`` concept;
W202/W361 have no removal concept at all).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import landmark_a11y_reachability_cli as cli  # noqa: E402

HEAD = '<!doctype html><html lang="en"><head><title>t</title></head><body>'
TAIL = "</body></html>"
LIVE_BANNER = '<header><nav aria-label="Primary"><a href="/">H</a></nav></header>'
LIVE_FOOTER = "<footer><p>f</p></footer>"


def run_main(root: Path, *argv: str):
    """Run the CLI in-process, capture its JSON stdout, return (rc, payload)."""
    box: dict = {}

    class Cap:
        def write(self, text):
            box["raw"] = text

        def flush(self):
            pass

    real, sys.stdout = sys.stdout, Cap()
    try:
        rc = cli.main(["--root", str(root), "--json", *argv])
    finally:
        sys.stdout = real
    return rc, json.loads(box["raw"])


def audit(tmp_path: Path, body: str, *argv: str, shell: str = "",
          footer: str = LIVE_FOOTER):
    """Write one page from ``shell + body + footer``, audit, return (rc, payload)."""
    (tmp_path / "page.html").write_text(
        HEAD + shell + body + footer + TAIL, encoding="utf-8")
    return run_main(tmp_path, *argv)


def gate(payload: dict):
    return sorted(row["rule"] for row in payload["findings"])


def advisories(payload: dict):
    return sorted(row["rule"] for row in payload["advisories"])


def page_census(payload: dict):
    return payload["pages"][0]["census"]


def test_scriptable_causes_make_the_only_main_unreachable(tmp_path):
    """A page whose sole <main> is hidden/inert/display:none has no region.

    W268 reports ``pages_missing_main: 0`` and rc 0 for all seven of these,
    because it counts the element, not the accessibility tree.
    """
    cases = {
        '<main hidden><h1>h</h1><p>x</p></main>': "hidden",
        '<main inert><h1>h</h1><p>x</p></main>': "inert",
        '<main style="display:none"><h1>h</h1><p>x</p></main>': "display-none",
        '<main style="visibility: collapse"><h1>h</h1><p>x</p></main>':
            "visibility-hidden",
        '<main aria-hidden="true"><h1>h</h1><p>x</p></main>': "aria-hidden",
        '<main hidden="until-found"><h1>h</h1><p>x</p></main>':
            "hidden-until-found",
        # invalid value default and empty value default are both Hidden state
        '<main hidden="junk"><h1>h</h1><p>x</p></main>': "hidden",
        '<div aria-hidden="true"><main><h1>h</h1></main></div>': "aria-hidden",
    }
    for body, cause in cases.items():
        rc, payload = audit(tmp_path, body, shell=LIVE_BANNER)
        assert rc == 1, (body, rc)
        assert gate(payload) == ["R1 main_unreachable"], body
        census = page_census(payload)
        assert census["removed_by_cause"] == {cause: 1}, body
        assert census["landmarks_exposed"] == 3, body  # banner+nav+contentinfo
        # --assume-script-reveals downgrades every one of these to advisory.
        rc2, payload2 = audit(tmp_path, body, "--assume-script-reveals",
                              shell=LIVE_BANNER)
        assert rc2 == 0, (body, rc2)
        assert payload2["findings"] == [], body


def test_structural_causes_gate_even_under_assume_script_reveals(tmp_path):
    """template / noscript / closed dialog cannot be revealed by a script."""
    cases = {
        "<template><main><h1>h</h1></main></template>": "template",
        "<noscript><main><h1>h</h1></main></noscript>": "noscript",
        "<dialog><main><h1>h</h1></main></dialog>": "dialog-closed",
    }
    for body, cause in cases.items():
        rc, payload = audit(tmp_path, body, "--assume-script-reveals",
                            shell=LIVE_BANNER)
        assert rc == 1, (body, rc)
        assert gate(payload) == ["R1 main_unreachable"], body
        assert cause in page_census(payload)["removed_by_cause"], body

    # An open dialog is rendered; the main inside it is exposed.
    rc, payload = audit(tmp_path, '<dialog open><main><h1>h</h1></main></dialog>',
                        shell=LIVE_BANNER)
    assert rc == 0
    assert payload["findings"] == []
    assert page_census(payload)["landmarks_exposed"] == 4


def test_required_roles_other_than_main_can_be_unreachable(tmp_path):
    """R2 covers banner / contentinfo / navigation, which W268's L3-L5 miss."""
    main = '<main><h1>h</h1><p>x</p></main>'
    # (body, shell, footer, expected unreachable roles, in finding order)
    cases = [
        ('<header hidden><nav aria-label="Primary"><a href="/">H</a></nav>'
         "</header>", "", LIVE_FOOTER, ["banner", "navigation"]),
        ("<footer hidden><p>f</p></footer>", LIVE_BANNER, "",
         ["contentinfo"]),
    ]
    for body, shell, footer, roles in cases:
        rc, payload = audit(tmp_path, main + body, shell=shell, footer=footer)
        assert rc == 1, (body, rc)
        rows = payload["findings"]
        assert {row["rule"] for row in rows} == {
            "R2 required_landmark_unreachable"}, body
        got = [next(r for r in ("banner", "contentinfo", "navigation")
                    if r in row["detail"]) for row in rows]
        assert got == roles, (body, got)

    # A header/footer inside <main> is a section header, not a page landmark:
    # the breaker rule means these are not landmarks at all and R2 stays quiet.
    rc, payload = audit(
        tmp_path,
        "<main><header><p>art</p></header><h1>h</h1>"
        "<footer><p>art</p></footer></main>", footer="")
    assert rc == 0
    assert payload["findings"] == []
    assert "banner" not in page_census(payload)["declared_roles"]
    assert "contentinfo" not in page_census(payload)["declared_roles"]


def test_r3_counts_exposed_mains_only(tmp_path):
    """One live + one hidden main is clean here and a false L2 in W268."""
    rc, payload = audit(
        tmp_path,
        '<main><h1>h</h1><p>x</p></main><main hidden><h1>alt</h1></main>',
        shell=LIVE_BANNER)
    assert rc == 0
    assert payload["findings"] == []
    census = page_census(payload)
    assert census["declared_roles"]["main"] == 2
    assert census["exposed_roles"]["main"] == 1

    rc, payload = audit(
        tmp_path,
        '<main><h1>h</h1><p>x</p></main>'
        '<div role="main"><h1>alt</h1></div>',
        shell=LIVE_BANNER)
    assert rc == 1
    assert gate(payload) == ["R3 main_multiple_exposed"]

    # A non-landmark explicit role suppresses the implicit landmark role, so
    # the element is not a landmark AT ALL: the page then declares zero mains,
    # which is W268's L1 main_missing and deliberately not re-owned here.
    rc, payload = audit(
        tmp_path, '<main role="presentation"><h1>h</h1><p>x</p></main>',
        shell=LIVE_BANNER)
    assert rc == 0
    assert payload["findings"] == []
    assert "main" not in page_census(payload)["declared_roles"]


def test_removed_twin_is_not_a_duplicate_label_and_fail_closed(tmp_path):
    """A2 fires only when fewer than 2 same-name landmarks are exposed."""
    rc, payload = audit(
        tmp_path,
        '<main><h1>h</h1><p>x</p></main>'
        '<nav aria-label="Secondary" hidden><a href="/a">a</a></nav>'
        '<nav aria-label="Secondary"><a href="/b">b</a></nav>',
        shell=LIVE_BANNER)
    assert rc == 0
    assert payload["findings"] == []
    assert "A2 duplicate_label_over_removed" in advisories(payload)

    # Two EXPOSED same-name landmarks are a real collision: W268 L7 / W202 E1.
    rc, payload = audit(
        tmp_path,
        '<main><h1>h</h1><p>x</p></main>'
        '<nav aria-label="Secondary"><a href="/a">a</a></nav>'
        '<nav aria-label="Secondary"><a href="/b">b</a></nav>',
        shell=LIVE_BANNER)
    assert "A2 duplicate_label_over_removed" not in advisories(payload)

    # An open <dialog> between the landmark and the inert ancestor escapes.
    rc, payload = audit(
        tmp_path,
        '<div inert><dialog open><main><h1>h</h1><p>x</p></main></dialog>'
        "</div>", shell=LIVE_BANNER)
    assert rc == 0
    assert advisories(payload) == ["A3 inert_escape_unknown"]
    assert page_census(payload)["inert_escape_unknown"] == 1

    # Fail-closed: an undecodable page forces rc 2, never a silent pass.
    lonely = tmp_path / "lonely"
    lonely.mkdir()
    (lonely / "bad.html").write_bytes(b"\xff\xfe\x00bad")
    rc, payload = run_main(lonely)
    assert rc == 2
    assert payload["verdict"] == "UNREADABLE"
    assert advisories(payload) == ["A4 page_unreadable"]
    assert payload["census"]["pages_unreadable"] == 1

    # --page accepts an absolute path OUTSIDE --root and still labels the row
    # (the W461 dogfood hit a raw ValueError traceback on exactly this call).
    base = tmp_path / "root"
    base.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    page = outside / "only.html"
    page.write_text(HEAD + LIVE_BANNER + '<main hidden><h1>h</h1></main>'
                    + LIVE_FOOTER + TAIL, encoding="utf-8")
    rc, payload = run_main(base, "--page", str(page))
    assert rc == 1
    assert [row["rule"] for row in payload["findings"]] == ["R1 main_unreachable"]
    assert [row["page"] for row in payload["findings"]] == ["only.html"]
