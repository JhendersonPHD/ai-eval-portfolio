"""Wave 188 pins — h3-social-gallery filter tabs + poster hygiene.

Extracts <script id="sg-core"> from the shipped HTML and runs
filterCards under node against the real card data parsed from the
markup; static checks pin counts, eager/lazy split, and tab wiring.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "h3-social-gallery.html"


def _cards_from_markup():
    text = HTML.read_text(encoding="utf-8")
    cards = []
    for m in re.finditer(r'<article class="sg-card"[^>]*data-slug="([^"]+)"[^>]*data-playable="([01])"', text):
        cards.append({"slug": m.group(1), "playable": m.group(2) == "1"})
    return cards


def _run(tmp_path, tabs):
    core = tmp_path / "sg-core.js"
    core.write_text(re.search(r'<script id="sg-core">([\s\S]*?)</script>',
                              HTML.read_text(encoding="utf-8")).group(1), encoding="utf-8")
    driver = tmp_path / "driver.js"
    driver.write_text(
        "const core=require(process.argv[2]);const cards=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8'));"
        "const tabs=JSON.parse(require('fs').readFileSync(process.argv[4],'utf8'));"
        "process.stdout.write(JSON.stringify(tabs.map(t=>core.filterCards(cards,t).map(c=>c.slug))));",
        encoding="utf-8")
    (tmp_path / "cards.json").write_text(json.dumps(_cards_from_markup()), encoding="utf-8")
    (tmp_path / "tabs.json").write_text(json.dumps(tabs), encoding="utf-8")
    proc = subprocess.run(["node", str(driver), str(core), str(tmp_path / "cards.json"), str(tmp_path / "tabs.json")],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_tabs_partition_real_cards(tmp_path):
    all_, playable, poster, captions = _run(tmp_path, ["all", "playable", "poster", "captions"])
    assert len(all_) == 13 and len(playable) == 10 and len(poster) == 3
    assert set(playable).isdisjoint(poster) and set(playable) | set(poster) == set(all_)
    assert captions and all(s.endswith("_captions") for s in captions)
    assert set(captions) <= set(all_)


def test_poster_hygiene_and_tab_wiring():
    text = HTML.read_text(encoding="utf-8")
    imgs = re.findall(r'<img[^>]*>', text)
    assert len(imgs) == 13
    assert all('width="1280" height="704"' in i and 'decoding="async"' in i and 'alt="Poster frame:' in i for i in imgs)
    assert text.count('loading="eager"') == 2 and text.count('loading="lazy"') == 11
    assert imgs[0].count('loading="eager"') == 1 and imgs[1].count('loading="eager"') == 1
    for tab in ("all", "playable", "poster", "captions"):
        assert f'data-sg-tab="{tab}"' in text
    assert 'id="sg-status"' in text and '.sg-card[hidden]' in text
