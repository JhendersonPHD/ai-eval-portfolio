"""Wave 396 (2026-12-23) — targeted pins for scripts/check_oss_readiness_parity.py.

The W392 Playwright test pins the RENDERED matrix; this pins the browser-free
CLI checker that CI runs: clean on the real hub+readiness pair, and each
parity law fires on a tmp_path fixture (verdict drift, row order, missing
readiness row, link count). Exit-code contract: 0 clean / 2 findings / 1 IO.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))
import check_oss_readiness_parity as parity  # noqa: E402

HUB = HERE / "site" / "oss-tools-hub.html"
READINESS = HERE / "site" / "oss-tools" / "LAUNCH-READINESS.md"

ROW = """<tr>
<th scope="row"><a class="ocm-name" href="oss-tools/{tid}/README.md">{tid}<span class="ocm-badge">featured</span></a></th>
<td class="ocm-ver">v{ver} &middot; 66 tests &middot; <span class="ocm-vwarn">{verdict}</span></td>
<td><a href="oss-tools/{tid}/docs/TUTORIAL.md">t</a></td>
<td><a href="media/hooks/{tid}-hook-12s.mp4">c</a></td>
<td><a href="site/{tid}-deepdive.html">d</a></td>
</tr>"""

RD = ("| [`{tid}`](oss-tools/{tid}/README.md) | `0.1.0` | {verdict} | x | `66 passed` |\n")


def _fixture(tmp_path: Path, tids: list[str], verdicts: dict[str, str] | None = None,
             order: list[str] | None = None) -> tuple[Path, Path, list[str]]:
    verdicts = verdicts or {t: "GO" for t in tids}
    seq = order or tids
    hub = tmp_path / "hub.html"
    hub.write_text(
        '<tbody id="ocm-body">\n' + "\n".join(
            ROW.format(tid=t, ver="0.1.0", verdict=verdicts[t]) for t in seq)
        + "\n</tbody>\n", encoding="utf-8")
    rd = tmp_path / "LAUNCH-READINESS.md"
    rd.write_text("".join(RD.format(tid=t, verdict=verdicts[t]) for t in seq),
                  encoding="utf-8")
    return hub, rd, seq

def test_real_hub_row_order_matches_expected_order():
    tools = [str(r["tool"]) for r in parity.hub_matrix_rows(HUB)]
    assert tools == parity.EXPECTED_ORDER


def test_real_site_clean_and_main_rc0():
    assert parity.check(HUB, READINESS) == []
    assert parity.main(["--hub", str(HUB), "--readiness", str(READINESS)]) == 0


def test_fixture_clean(tmp_path):
    hub, rd, seq = _fixture(tmp_path, ["a-tool", "b-tool"])
    assert parity.check(hub, rd, order=seq) == []


def test_fixture_verdict_drift(tmp_path):
    hub, rd, _ = _fixture(tmp_path, ["a-tool"], verdicts={"a-tool": "GO"})
    rd.write_text(rd.read_text(encoding="utf-8").replace(" GO ", " BLOCKED "),
                  encoding="utf-8")
    assert any("verdict drift" in f for f in parity.check(hub, rd, order=["a-tool"]))
    assert parity.main(["--hub", str(hub), "--readiness", str(rd)]) == 2


def test_fixture_order_drift(tmp_path):
    hub, rd, _ = _fixture(tmp_path, ["a-tool", "b-tool"], order=["b-tool", "a-tool"])
    assert any("row order" in f
               for f in parity.check(hub, rd, order=["a-tool", "b-tool"]))


def test_fixture_missing_readiness_row(tmp_path):
    hub, rd, seq = _fixture(tmp_path, ["a-tool", "b-tool"])
    rd.write_text(RD.format(tid="a-tool", verdict="GO"), encoding="utf-8")
    assert any("missing from LAUNCH-READINESS.md" in f
               for f in parity.check(hub, rd, order=seq))


def test_fixture_link_count(tmp_path):
    hub, rd, seq = _fixture(tmp_path, ["a-tool"])
    hub.write_text(hub.read_text(encoding="utf-8")
                   .replace('<td><a href="site/a-tool-deepdive.html">d</a></td>\n', ""),
                   encoding="utf-8")
    assert any("expected 4 links" in f for f in parity.check(hub, rd, order=seq))


def test_fixture_badge_does_not_leak_into_id(tmp_path):
    hub, _, _ = _fixture(tmp_path, ["a-tool"])
    tools = [str(r["tool"]) for r in parity.hub_matrix_rows(hub)]
    assert tools == ["a-tool"]