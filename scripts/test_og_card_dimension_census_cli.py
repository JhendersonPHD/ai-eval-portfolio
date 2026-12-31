"""Targeted pins for og_card_dimension_census_cli.py (Wave 283, mm2).

Behavioural only: each pin asserts a cross-page law fires, or deliberately
stays silent, on a synthetic tmp_path site. No source-text pins, nothing
reads the real portfolio site. STRICTLY SFW fixtures.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import og_card_dimension_census_cli as cli  # noqa: E402

CLI_PATH = str(HERE / "og_card_dimension_census_cli.py")


def png(site: Path, rel: str, w: int, h: int) -> None:
    """Minimal header a dims_of PNG probe decodes (no real image data)."""
    p = site / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
                  + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00")


def page(site: Path, rel: str, metas: list[str]) -> None:
    p = site / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<!doctype html><html><head>" + "".join(metas) +
                 "</head><body>x</body></html>", encoding="utf-8")


def meta(prop: str, content: str) -> str:
    return f'<meta property="{prop}" content="{content}">'


def laws(site: Path) -> list[tuple[str, str]]:
    payload = cli.audit(site)
    return sorted((f["law"], f["asset"]) for f in payload["findings"])


# --- C1 / C2: cross-page disagreement on ONE asset -----------------------

def test_c1_fires_when_two_pages_declare_different_widths(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200"),
                          meta("og:image:height", "630")])
    page(site, "b.html", [meta("og:image", "img/card.png"),
                          meta("og:image:width", "1234"),
                          meta("og:image:height", "630")])
    assert ("C1", "img/card.png") in laws(site)
    assert ("C2", "img/card.png") not in laws(site)


def test_c2_fires_on_height_disagreement(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:height", "630")])
    page(site, "b.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:height", "627")])
    assert ("C2", "img/card.png") in laws(site)


def test_agreeing_pages_and_distinct_assets_stay_silent(tmp_path):
    site = tmp_path
    png(site, "img/one.png", 1200, 630)
    png(site, "img/two.png", 1200, 628)  # different asset, different size
    page(site, "a.html", [meta("og:image", "/img/one.png"),
                          meta("og:image:width", "1200")])
    page(site, "b.html", [meta("og:image", "./img/one.png"),
                          meta("og:image:width", "1200")])
    page(site, "c.html", [meta("og:image", "/img/two.png"),
                          meta("og:image:width", "1200")])
    assert laws(site) == []


# --- grouping: URL normalisation + orphan handling ------------------------

def test_relative_absolute_and_sitelike_urls_group_together(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200")])
    page(site, "b.html", [meta("og:image", "https://example.org/img/card.png"),
                          meta("og:image:width", "800")])
    got = laws(site)
    assert ("C1", "img/card.png") in got
    payload = cli.audit(site)
    assert payload["unique_assets"] == 1


def test_orphan_width_without_root_is_ignored(tmp_path):
    """W393 E1's page; census must not invent an asset from an orphan."""
    site = tmp_path
    page(site, "a.html", [meta("og:image:width", "1200")])
    page(site, "b.html", [meta("og:image:width", "999")])
    assert laws(site) == []
    assert cli.audit(site)["og_image_instances"] == 0


def test_duplicate_width_first_wins(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200"),
                          meta("og:image:width", "999")])
    page(site, "b.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200")])
    assert laws(site) == []


# --- C3: hint parity drift ------------------------------------------------

def test_c3_fires_when_one_page_hints_and_another_does_not(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200"),
                          meta("og:image:height", "630")])
    page(site, "b.html", [meta("og:image", "/img/card.png")])
    assert ("C3", "img/card.png") in laws(site)


def test_c3_silent_when_no_page_hints(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png")])
    page(site, "b.html", [meta("og:image", "/img/card.png")])
    assert laws(site) == []


# --- C4: minority pixel signature -----------------------------------------

def _sig_site(tmp_path, split: list[tuple[str, int, int, int]]) -> Path:
    site = tmp_path
    for rel, w, h, uses in split:
        png(site, f"img/{rel}.png", w, h)
        for i in range(uses):
            page(site, f"{rel}{i}.html",
                 [meta("og:image", f"/img/{rel}.png")])
    return site


def test_c4_fires_on_true_minority(tmp_path):
    site = _sig_site(tmp_path, [("big", 1200, 630, 4), ("small", 800, 420, 1)])
    assert ("C4", "img/small.png") in laws(site)
    assert ("C4", "img/big.png") not in laws(site)


def test_c4_silent_on_fifty_fifty_split(tmp_path):
    site = _sig_site(tmp_path, [("one", 1200, 630, 2), ("two", 1200, 675, 2)])
    assert laws(site) == []


# --- hint_vs_pixels is DATA, never a law ----------------------------------

def test_hint_vs_pixels_reported_but_not_lawed(tmp_path):
    site = tmp_path
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1234"),   # lies (W326's)
                          meta("og:image:height", "630")])
    payload = cli.audit(site)
    usage = payload["assets"][0]["usages"][0]
    assert usage["hint_vs_pixels"] is False
    # single page: no cross-page law can exist
    assert payload["findings"] == []


# --- SFW gate, rc contract, determinism ------------------------------------

def test_sfw_violation_blocks_everything(tmp_path):
    site = tmp_path
    png(site, "img/nude-card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/nude-card.png")])
    out = site / "report.md"
    rc = cli.main(["--root", str(site), "--out", str(out)])
    assert rc == 3
    assert not out.exists()


def test_rc_zero_clean_and_one_on_error(tmp_path):
    clean = tmp_path / "clean"
    png(clean, "img/card.png", 1200, 630)
    page(clean, "a.html", [meta("og:image", "/img/card.png"),
                           meta("og:image:width", "1200")])
    assert cli.main(["--root", str(clean)]) == 0
    dirty = tmp_path / "dirty"
    png(dirty, "img/card.png", 1200, 630)
    page(dirty, "a.html", [meta("og:image", "/img/card.png"),
                           meta("og:image:width", "1200")])
    page(dirty, "b.html", [meta("og:image", "/img/card.png"),
                           meta("og:image:width", "640")])
    assert cli.main(["--root", str(dirty)]) == 1


def test_input_law_rc2(tmp_path):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2


def test_payload_is_byte_deterministic(tmp_path):
    site = _sig_site(tmp_path, [("big", 1200, 630, 2),
                                ("small", 800, 420, 1)])
    a = json.dumps(cli.audit(site), sort_keys=True, indent=1)
    b = json.dumps(cli.audit(site), sort_keys=True, indent=1)
    assert a == b


def test_cli_subprocess_writes_reports(tmp_path):
    site = tmp_path / "s"
    png(site, "img/card.png", 1200, 630)
    page(site, "a.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "1200")])
    page(site, "b.html", [meta("og:image", "/img/card.png"),
                          meta("og:image:width", "700")])
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, CLI_PATH, "--root", str(site),
                           "--out", str(md), "--json-out", str(js)],
                          capture_output=True, text=True)
    assert proc.returncode == 1
    assert "C1 declared_width_conflict" in md.read_text()
    assert json.loads(js.read_text())["schema"] == cli.SCHEMA
