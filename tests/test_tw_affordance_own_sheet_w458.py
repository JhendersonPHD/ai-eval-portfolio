"""Wave 458 — lab/tool pages cue scroll in their OWN sheet, not style.css.

Six pages (4 labs, kv-slo-simulator, print-checklist) never link the shared
style.css, so the canonical W404 `.tw` scrolling-shadows pair living there
was dead code for them: the outer wrapper was the only scroll path
(overflow-x:auto) and showed no affordance at all. Fix: each page's own
sheet (or inline <style>) now carries a top-level `.tw` rule with the
`no-repeat local` + `no-repeat scroll` pair (https://lea.verou.me/blog/2012/04/background-attachment-local/)
and its wrapper rule switched `overflow-x:auto` -> `clip`, leaving exactly
one scroll path — the cued `.tw`. This test pins both halves per source so
a future refactor cannot silently re-inert the cue or re-add a double
scrollport, and asserts the W439 gate resolver sees the cue on every real
page.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_tw_affordance_media_safe as gate  # noqa: E402

SITE = ROOT / "site"

# page html -> stylesheet sources that define .tw / the wrapper for it
SOURCES = {
    "benchmark-seed-delta-h3-lra-pacing-lab": "site/benchmark-seed-delta-h3-lra-pacing-lab.css",
    "img-policy-budget-canonical-csp-videoobject-lab": "site/img-policy-budget-canonical-csp-videoobject-lab.css",
    "landmark-font-og-print-anchor-governance-lab": "site/landmark-font-og-print-anchor-governance-lab.css",
    "table-wrap-grid-lazy-button-type-lab": "site/table-wrap-grid-lazy-button-type-lab.css",
    "kv-slo-simulator": "site/kv-slo-sim.css",
    "print-checklist": "site/print-checklist.html",
}

WRAPPER_CLASSES = {
    "benchmark-seed-delta-h3-lra-pacing-lab": "bsd-table-wrap",
    "img-policy-budget-canonical-csp-videoobject-lab": "ipb-table-wrap",
    "landmark-font-og-print-anchor-governance-lab": "lfp-table-wrap",
    "table-wrap-grid-lazy-button-type-lab": "twg-table-wrap",
    "kv-slo-simulator": "kvs-tablewrap",
    "print-checklist": "lab-table-scroll",
}


def _text(slug: str) -> str:
    return (ROOT / SOURCES[slug]).read_text()


def _top_level_tw_blocks(text: str) -> list[str]:
    """Bodies of top-level exact-`.tw` rules (outside @media blocks)."""
    depth = 0
    i = 0
    out = []
    while i < len(text):
        ch = text[i]
        if ch == "{":
            if depth == 0:
                head = text[:i]
                last_brace = max(head.rfind("}"), head.rfind(";"))
                selector = head[last_brace + 1:]
                sel = re.sub(r"/\*.*?\*/", "", selector, flags=re.S).strip()
                if sel == ".tw":
                    # find matching close brace
                    j, d = i, 0
                    while j < len(text):
                        if text[j] == "{":
                            d += 1
                        elif text[j] == "}":
                            d -= 1
                            if d == 0:
                                break
                        j += 1
                    out.append(text[i + 1:j])
            depth += 1
        elif ch == "}":
            depth -= 1
        i += 1
    return out


@pytest.mark.parametrize("slug", sorted(SOURCES))
def test_own_sheet_carries_local_scroll_pair(slug):
    blocks = _top_level_tw_blocks(_text(slug))
    assert blocks, f"{slug}: no top-level .tw rule in its own sheet"
    joined = "".join(blocks)
    assert "no-repeat local" in joined and "no-repeat scroll" in joined, (
        f"{slug}: .tw rule lacks the W404 local/scroll shadow pair")
    assert re.search(r"overflow-x\s*:\s*auto", joined), (
        f"{slug}: .tw must be the scroll path")


@pytest.mark.parametrize("slug", sorted(WRAPPER_CLASSES))
def test_wrapper_rule_clips_not_scrolls(slug):
    cls = WRAPPER_CLASSES[slug]
    text = _text(slug)
    m = re.search(r"\." + re.escape(cls) + r"\s*\{([^}]*)\}", text)
    assert m, f"{slug}: wrapper .{cls} rule missing"
    body = m.group(1)
    assert not re.search(r"overflow(?:-x)?\s*:\s*(auto|scroll)", body), (
        f"{slug}: .{cls} still a second scrollpath (gate N2 / W439 affordance)")
    assert re.search(r"overflow-x\s*:\s*clip", body) or re.search(
        r"overflow\s*:\s*clip", body), f"{slug}: .{cls} must clip"


@pytest.mark.parametrize("slug", sorted(SOURCES))
def test_gate_resolver_sees_cue_on_real_page(slug):
    page = SITE / f"{slug}.html"
    assert page.exists()
    cues = [c for c in gate.resolve(gate.css_sources(page)) if c is not None]
    assert cues and all(cues), f"{slug}: W439 gate does not see a renderable cue"
