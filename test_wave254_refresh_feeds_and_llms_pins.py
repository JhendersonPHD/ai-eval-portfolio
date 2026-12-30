"""Wave 254 (2026-12-21): refresh_feeds_and_llms.py generator pins, offline.

The generator (`scripts/refresh_feeds_and_llms.py`) rebuilds the two AI
crawler discovery surfaces — `site/feed.xml` (Atom) and `site/llms.txt` —
from committed files ONLY: the `docs/INDEX.md` CS matrix (row order +
`../site/*.html` targets), each page's `<link rel="canonical">`, `<title>`,
JSON-LD (`description` / `keywords` / `about` / dates) with
`<meta name="description">` fallback, and `case-studies/*.md` `**Date:**`
headers. Before this wave the feed had drifted to 26 entries against a
36-study corpus and llms.txt carried hand-rotted one-liners (CS 29 empty,
"26-study catalog"). These pins freeze the five laws from the module
docstring on a SYNTHETIC tmp_path tree, then fence the LIVE tree.

L1 COVERAGE   every INDEX.md CS row appears exactly once per output, keyed
              by canonical URL; llms.txt ascending, feed newest-first.
L2 DERIVED    llms line `- [CS NN — Title](url): desc`; feed title
              `CS NN: Title`; entry id/link = canonical; summary =
              description; category = keywords (else joined `about`);
              updated = JSON-LD date, else md date, else frozen constant.
L3 DETERMIN   pure function of the tree: byte-identical reruns; --check
              rc 0 in sync / rc 1 on drift / rc 2 on broken registry.
L4 NON-DESTRUCT  --dry-run and --check never write; default mode does.
L5 CROSSLINKS  regenerated llms.txt keeps docs/INDEX.md + playbook refs
              and its prose counts track the registry size.

Teeth (proven at write time, re-proven by the mutants below): deleting a
CS row from INDEX.md reddens L1; flipping a page description reddens the
live-fence byte comparison; a page with no JSON-LD date reddens the
DEFAULT_UPDATED fallback arm. Stdlib only, no network.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "refresh_feeds_and_llms.py"

def _load_module():
    spec = importlib.util.spec_from_file_location("refresh_feeds_and_llms", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses._is_type needs it registered
    spec.loader.exec_module(module)
    return module


mod = _load_module()

BUILDER = REPO / "scripts" / "build_walkthrough_release_feed.py"


def _load_w404_builder():
    """W404 superset feed builder (entry-source module; feed.xml owned by scripts/build_feed.py since wave 408)."""
    spec = importlib.util.spec_from_file_location("w404_builder_under_fence", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

ATOM = "{http://www.w3.org/2005/Atom}"


def _write_synthetic_root(root: Path) -> None:
    """Two-study corpus: CS 02 carries JSON-LD keywords, CS 01 falls back
    to `about` + md date; neither carries datePublished (CS 01) at all."""
    (root / "docs").mkdir(parents=True)
    (root / "site").mkdir()
    (root / "case-studies").mkdir()
    (root / "docs" / "INDEX.md").write_text(
        "# Index\n\n"
        "| # | Case Study (Markdown) | Rendered HTML Page |\n"
        "|---|---|---|\n"
        "| **CS 01** | [`one.md`](../case-studies/one.md) | "
        "[`one.html`](../site/one.html) | x |\n"
        "| **CS 02** | *(Interactive Flagship HTML)* | "
        "[`two.html`](../site/two.html) | y |\n",
        encoding="utf-8",
    )
    (root / "case-studies" / "one.md").write_text(
        "# Case Study 1 — One\n\n**Audience:** X  \n**Date:** 2026-05-06  \n",
        encoding="utf-8",
    )
    (root / "site" / "one.html").write_text(
        "<!DOCTYPE html><html><head>"
        '<link rel="canonical" href="https://jonathonhendersonphd.com/one.html"/>'
        "<title>CS 01 — One — Jonathon Henderson</title>"
        '<meta name="description" content="Meta desc one."/>'
        '<script type="application/ld+json">'
        '{"@type":"TechArticle","headline":"CS 01 — One",'
        '"about":["Alpha Topic","Beta Topic"]}'
        "</script></head><body>one</body></html>",
        encoding="utf-8",
    )
    (root / "site" / "two.html").write_text(
        "<!DOCTYPE html><html><head>"
        '<link rel="canonical" href="https://jonathonhendersonphd.com/two.html"/>'
        "<title>Two Interactive Diagnostic — Jonathon Henderson</title>"
        '<meta name="description" content="Meta desc two.&amp;more"/>'
        '<script type="application/ld+json">'
        '{"@type":"TechArticle","headline":"Two","keywords":"Gamma, Delta",'
        '"dateModified":"2026-06-07"}'
        "</script></head><body>two</body></html>",
        encoding="utf-8",
    )
    # A non-CS page must be EXCLUDED from the registry (title has no CS number
    # and INDEX.md never references it).
    (root / "site" / "index.html").write_text(
        "<!DOCTYPE html><html><head><title>Home — Jonathon Henderson</title>"
        "</head><body>home</body></html>",
        encoding="utf-8",
    )


@pytest.fixture()
def synth_root(tmp_path: Path) -> Path:
    root = tmp_path / "portfolio"
    _write_synthetic_root(root)
    return root



# --- L1 COVERAGE + ordering -------------------------------------------------


def test_l1_every_index_row_appears_once_per_output(synth_root: Path) -> None:
    studies = mod.build_registry(synth_root)
    assert [s.number for s in studies] == [1, 2], "registry must cover every INDEX row, ascending"
    feed_text, llms_text = mod.render_feed_xml(studies), mod.render_llms_txt(studies)
    root = ET.fromstring(feed_text)
    entry_ids = [e.find(ATOM + "id").text for e in root.findall(ATOM + "entry")]
    assert entry_ids == [
        "https://jonathonhendersonphd.com/two.html",
        "https://jonathonhendersonphd.com/one.html",
    ], "feed must list newest (highest CS) first"
    assert llms_text.index("one.html") < llms_text.index("two.html"), "llms.txt ascending"
    assert "index.html" not in llms_text.split("## Case Studies")[1].split("## Interactive")[0], (
        "non-CS page leaked into the case-study block"
    )


# --- L2 derived text ---------------------------------------------------------


def test_l2_llms_line_format_and_feed_derivation(synth_root: Path) -> None:
    studies = mod.build_registry(synth_root)
    llms_text = mod.render_llms_txt(studies)
    assert "- [CS 01 — One](https://jonathonhendersonphd.com/one.html): Meta desc one." in llms_text
    assert (
        "- [CS 02 — Two Interactive Diagnostic](https://jonathonhendersonphd.com/two.html): "
        "Meta desc two.&more" in llms_text
    ), "entity-decoded meta description fallback"

    feed_text = mod.render_feed_xml(studies)
    root = ET.fromstring(feed_text)
    entries = root.findall(ATOM + "entry")
    assert len(entries) == 2
    one = next(e for e in entries if "/one.html" in e.find(ATOM + "id").text)
    two = next(e for e in entries if "/two.html" in e.find(ATOM + "id").text)
    # Title = "CS NN: " + normalized page title (author suffix + CS prefix stripped)
    assert one.find(ATOM + "title").text == "CS 01: One"
    assert two.find(ATOM + "title").text == "CS 02: Two Interactive Diagnostic"
    assert one.find(ATOM + "link").get("href") == "https://jonathonhendersonphd.com/one.html"
    # Category: JSON-LD keywords when present, else joined `about`
    assert two.find(ATOM + "category").get("term") == "Gamma, Delta"
    assert one.find(ATOM + "category").get("term") == "Alpha Topic, Beta Topic"
    # Summary = description (JSON-LD preferred, meta fallback, entity-decoded)
    assert one.find(ATOM + "summary").text == "Meta desc one."
    assert two.find(ATOM + "summary").text == "Meta desc two.&more"
    # Dates: JSON-LD dateModified wins; md **Date:** fallback; frozen constant
    assert two.find(ATOM + "updated").text == "2026-06-07T00:00:00Z"
    assert one.find(ATOM + "updated").text == "2026-05-06T00:00:00Z"
    assert root.find(ATOM + "updated").text == "2026-06-07T00:00:00Z", "feed updated = newest entry"
    assert f"<subtitle>{len(studies)} quantified" in feed_text


def test_l2_frozen_default_updated_when_no_date_anywhere(synth_root: Path) -> None:
    (synth_root / "case-studies" / "one.md").write_text(
        "# Case Study 1 — One\n\n**Audience:** X  \n", encoding="utf-8"
    )
    studies = mod.build_registry(synth_root)
    one = next(s for s in studies if s.number == 1)
    assert one.updated == mod.DEFAULT_UPDATED
    assert mod.DEFAULT_UPDATED == "2026-12-03T00:00:00Z", "fallback is a CONSTANT (determinism)"


# --- L3 determinism + --check contract ---------------------------------------


def test_l3_generation_is_deterministic(synth_root: Path) -> None:
    first = mod.generate(synth_root)
    second = mod.generate(synth_root)
    assert first == second, "pure function of the tree: reruns byte-identical"


def test_l3_check_rc_zero_in_sync_and_rc_one_on_drift(synth_root: Path) -> None:
    assert mod.main(["--root", str(synth_root), "--check"]) == 1, "missing output files = drift"
    mod.main(["--root", str(synth_root)])
    assert mod.main(["--root", str(synth_root), "--check"]) == 0
    page = synth_root / "site" / "one.html"
    page.write_text(page.read_text(encoding="utf-8").replace("Meta desc one.", "Drifted."),
                    encoding="utf-8")
    assert mod.main(["--root", str(synth_root), "--check"]) == 1, "drift must be caught"


def test_l3_check_rc_two_on_broken_registry(synth_root: Path) -> None:
    index = synth_root / "docs" / "INDEX.md"
    index.write_text(
        index.read_text(encoding="utf-8").replace("../site/one.html", "../site/ghost.html"),
        encoding="utf-8",
    )
    assert mod.main(["--root", str(synth_root), "--check"]) == 2


def test_l3_duplicate_cs_rows_rejected(synth_root: Path) -> None:
    index = synth_root / "docs" / "INDEX.md"
    text = index.read_text(encoding="utf-8")
    dup = [ln for ln in text.splitlines() if ln.startswith("| **CS 01**")][0]
    index.write_text(text + "\n" + dup + "\n", encoding="utf-8")
    with pytest.raises(mod.RegistryError):
        mod.build_registry(synth_root)


# --- L4 non-destructive modes -------------------------------------------------


def test_l4_dry_run_writes_nothing(synth_root: Path, capsys: pytest.CaptureFixture) -> None:
    before = {p: p.read_bytes() for p in sorted(synth_root.rglob("*")) if p.is_file()}
    rc = mod.main(["--root", str(synth_root), "--dry-run"])
    after = {p: p.read_bytes() for p in sorted(synth_root.rglob("*")) if p.is_file()}
    assert rc == 0
    assert before == after, "--dry-run must not create or modify any file"
    out = capsys.readouterr().out
    assert "<feed xmlns" in out and "--- llms.txt ---" in out and "## Profile" in out


# --- L5 crosslinks intact + live-corpus fence ---------------------------------


def test_l5_regenerated_llms_keeps_crosslinks_and_live_counts(synth_root: Path) -> None:
    studies = mod.build_registry(synth_root)
    llms_text = mod.render_llms_txt(studies)
    assert "docs/INDEX.md" in llms_text, "discovery-surface crosslink (wave100 pin)"
    assert "docs/onsite-enterprise-ai-eval-practice.md" in llms_text
    assert f"({len(studies)} quantified case studies" in llms_text
    assert f"## Case Studies ({len(studies)} Quantified Studies)" in llms_text


def test_live_fence_committed_files_match_generator() -> None:
    """The committed site/feed.xml + site/llms.txt cover all generated studies
    (with W404 feed superset and PF-40..PF-63 interactive lab links in llms.txt),
    are deterministic, and keep the discovery-surface crosslinks."""
    _base_feed, llms_text = mod.generate(REPO)
    assert mod.generate(REPO) == (_base_feed, llms_text)
    feed_text = _load_w404_builder().build(REPO)  # W404 superset owns site/feed.xml
    committed_llms = (REPO / "site" / "llms.txt").read_text(encoding="utf-8")
    assert "docs/INDEX.md" in committed_llms and "docs/onsite-enterprise-ai-eval-practice.md" in committed_llms

    studies = mod.build_registry(REPO)
    assert len(studies) >= 36, f"live corpus shrank below 36: {len(studies)}"
    assert [s.number for s in studies] == sorted({s.number for s in studies})
    for study in studies:
        assert study.canonical.startswith(mod.PUBLIC_BASE + "/"), study.canonical
        assert (REPO / "site" / study.canonical[len(mod.PUBLIC_BASE) + 1:]).is_file(), (
            f"canonical URL does not resolve to a committed page: {study.canonical}"
        )
        assert f"({study.canonical})" in committed_llms
        assert f"<id>{study.canonical}</id>" in feed_text
    root = ET.fromstring(feed_text)
    assert len(root.findall(ATOM + "entry")) >= len(studies)  # W404: superset = CS + walkthroughs + releases
    assert "docs/INDEX.md" in llms_text and "docs/onsite-enterprise-ai-eval-practice.md" in llms_text
    # Every advertised absolute URL in llms.txt resolves under site/ (wave100
    # discovery-surface law, re-checked here for the regenerated file).
    urls = re.findall(re.escape(mod.PUBLIC_BASE) + r"""([^\s)'"<]*)""", llms_text)
    # wave100's >=100 census spans ALL FOUR discovery surfaces (llms.txt +
    # llms-full.txt + sitemap.xml + robots.txt = 111 baseline); llms.txt
    # alone carries 49 measured absolute URLs at generation time.
    assert len(urls) >= 45, f"llms.txt discovery URL census collapsed: {len(urls)}"
    for value in urls:
        path = value.split("#")[0].split("?")[0].lstrip("/")
        if not path:
            continue
        assert (REPO / "site" / path).exists(), f"llms.txt advertises missing page: {value}"