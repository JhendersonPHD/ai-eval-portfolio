"""W588: the cap law is closed over the whole site, and the exec BLUF ceiling
holds on the six pages this wave trimmed.

Two defects this wave fixed, neither judged by an incumbent gate:

1. NESTED SCROLLPORTS. Ten long tables had no vertical cap, so W588 added the
   `max-h` token to their `.tw` wrapper. On six of those pages the flagged
   wrapper was ALREADY inside an outer `.tw` / `*-table-wrap` that held
   nothing else, so capping the inner one produced two stacked scroll
   regions: two tab stops, two `role="region"` announcements, and a vertical
   scroll chain for a box that can never overflow. `check_table_scroll_ancestry`
   reports the shape but no gate forbade the cap from landing on an inner
   wrapper. The law pinned here: a capped `.tw` must not sit directly inside
   another `.tw` with nothing between them, site-wide.

2. CAP WITHOUT PRINT UNCUP. `scripts/check_scrollport_print_pairing_w586`
   pairs a cap with a print uncap only where it can see both in one sheet.
   The cap W588 added reaches a page through whichever sheet it links, so the
   pairing has to be resolved per PAGE: for every page carrying a capped
   `.tw`, at least one of its own stylesheets (linked or inline) must declare
   the `min(480px,70vh)` cap OUTSIDE `@media print`, and at least one must
   declare `max-height:none` INSIDE `@media print`. Without the uncap, paper
   prints only the first screenful of rows and silently drops the rest
   (MDN, overflow_value: "Printers may still print overflowing content").

Accessibility basis for keeping one focusable, named scrollport rather than
two: axe `scrollable-region-focusable` (WCAG 2.1.1) requires the scrollport to
be keyboard focusable, and a `role="region"` + `aria-label` makes it
announceable; a redundant outer wrapper adds a second announcement and a
second tab stop for no reachable scroll.
https://dequeuniversity.com/rules/axe/4.0/scrollable-region-focusable
https://accessibilityinsights.io/info-examples/web/scrollable-region-focusable/
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

# Any-quote `class` attribute: vlm-computer-use-grounding.html ships class='tw'.
TW_TAG = re.compile(
    r"""<div\b[^>]*\bclass\s*=\s*((['"])(?:(?!\2).)*\btw\b(?:(?!\2).)*\2)[^>]*>""")
EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)
COMMENT = re.compile(r"/\*.*?\*/", re.S)
LINK = re.compile(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"')
INLINE = re.compile(r"<style[^>]*>(.*?)</style>", re.S)

CAP_DECL = ("max-height:min(480px,70vh)", "overflow-y:auto")
MAX_SENTENCE_WORDS = 28

# The six pages W588 trimmed (exec-summary clarity bucket).
TRIMMED = [
    "test-time-compute-memory-eval.html",
    "test-time-compute-verifier-eval.html",
    "coding-rl-verifiable-rewards-eval.html",
    "pass-at-k-confidence-bands.html",
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    "adversarial-guardrail-rag-eval.html",
]


def _capped(tag: str) -> bool:
    return "max-h" in tag or "data-long-table" in tag


def _rules(css: str):
    """Yield (media_chain, selector, declarations) for every style rule.

    Brace-aware and recursive so a one-line `@media print{.tw...{...}}` in a
    lab sheet resolves the same way as style.css's multi-line block. Comments
    are stripped first: the W560 print-uncap comment contains a literal
    `.tw.max-h` selector that a naive regex reads as a rule.
    """
    out = []

    def walk(text, media):
        i, n = 0, len(text)
        while i < n:
            b = text.find("{", i)
            if b < 0:
                return
            head = text[i:b].strip()
            depth, j = 1, b + 1
            while j < n and depth:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
            body = text[b + 1:j - 1]
            if head.startswith("@media"):
                walk(body, f"{media} {head}".strip())
            elif not head.startswith("@"):
                out.append((media, head, body.strip()))
            i = j

    walk(COMMENT.sub(" ", css), "")
    return out


def _sheets(page: Path, text: str):
    """(name, css) for every stylesheet the page can reach, linked or inline."""
    for href in LINK.findall(text):
        target = (page.parent / href.split("?")[0]).resolve()
        if target.exists():
            yield href, target.read_text(encoding="utf-8", errors="ignore")
    for block in INLINE.findall(text):
        yield "inline", block


def _capped_pages():
    for page in sorted(SITE.rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="ignore")
        tags = [m.group(0) for m in TW_TAG.finditer(text)]
        if any(_capped(t) for t in tags):
            yield page, text, tags


def _cap_and_uncap(page, text):
    """(caps_outside_print, uncaps_inside_print) reachable from this page."""
    cap = uncap = 0
    for _name, css in _sheets(page, text):
        for media, sel, decl in _rules(css):
            if not ("max-h" in sel or "data-long-table" in sel):
                continue
            flat = decl.replace(" ", "")
            in_print = "print" in media
            if all(d.replace(" ", "") in flat for d in CAP_DECL) and not in_print:
                cap += 1
            if "max-height:none" in flat and in_print:
                uncap += 1
    return cap, uncap


def test_capped_pages_exist():
    """Non-vacuity for the two laws below: the scan must actually find pages."""
    pages = list(_capped_pages())
    assert len(pages) >= 20, f"scan found only {len(pages)} capped pages"
    assert sum(len([t for t in tags if _capped(t)]) for _p, _t, tags in pages) >= 36


def test_every_capped_page_resolves_cap_and_print_uncap():
    """A cap with no reachable print uncap silently truncates the printed
    table to its first screenful."""
    broken = []
    for page, text, _tags in _capped_pages():
        cap, uncap = _cap_and_uncap(page, text)
        if cap == 0 or uncap == 0:
            broken.append((page.relative_to(SITE).as_posix(), cap, uncap))
    assert not broken, f"cap/print-uncap not both reachable: {broken}"


def test_no_redundant_outer_tw_around_a_capped_tw():
    """A capped `.tw` directly inside another `.tw` with nothing between them
    stacks two scrollports for one table."""
    offenders = []
    for page, text, _tags in _capped_pages():
        spans = [(m.start(), m.end(), m.group(0)) for m in TW_TAG.finditer(text)]
        for i, (_s, e, outer) in enumerate(spans[:-1]):
            s2, _e2, inner = spans[i + 1]
            if _capped(inner) and "<" not in text[e:s2]:
                offenders.append((page.relative_to(SITE).as_posix(),
                                  outer[:70], inner[:70]))
    assert not offenders, f"redundant outer wrapper: {offenders}"


def test_cap_law_detects_a_missing_print_uncap(tmp_path):
    """Non-vacuity: a capped page whose sheet caps but never uncaps for print
    must be reported by _cap_and_uncap."""
    css = (".tw.max-h{max-height:min(480px,70vh);overflow-y:auto}\n")
    page = tmp_path / "bad.html"
    page.write_text(
        '<link rel="stylesheet" href="bad.css">'
        '<div class="tw max-h" tabindex="0" role="region" aria-label="T">'
        "<table><caption>c</caption></table></div>", encoding="utf-8")
    (tmp_path / "bad.css").write_text(css, encoding="utf-8")
    text = page.read_text(encoding="utf-8")
    cap, uncap = _cap_and_uncap(page, text)
    assert cap == 1 and uncap == 0, (cap, uncap)
    assert any(_capped(m.group(0)) for m in TW_TAG.finditer(text))


def test_cap_law_accepts_a_one_line_print_uncap(tmp_path):
    """Non-vacuity for the brace-aware parser: a lab-sheet style one-liner
    `@media print{.tw.max-h{...}}` must count as a print uncap."""
    (tmp_path / "ok.css").write_text(
        ".tw.max-h{max-height:min(480px,70vh);overflow-y:auto}\n"
        "@media print{.tw.max-h{max-height:none;overflow:visible}}\n",
        encoding="utf-8")
    page = tmp_path / "ok.html"
    page.write_text(
        '<link rel="stylesheet" href="ok.css">'
        '<div class="tw max-h" tabindex="0" role="region" aria-label="T">'
        "<table><caption>c</caption></table></div>", encoding="utf-8")
    assert _cap_and_uncap(page, page.read_text(encoding="utf-8")) == (1, 1)


def test_no_exec_sentence_over_28_words_on_trimmed_pages():
    """W588 trimmed these six; the ceiling must not regress."""
    overs = []
    for name in TRIMMED:
        text = (SITE / name).read_text(encoding="utf-8")
        m = EXEC_RE.search(text)
        assert m, f"{name}: exec-summary block lost"
        body = re.sub(r"<h2[^>]*>.*?</h2>", " ", m.group(0), flags=re.S)
        flat = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip()
        for sent in re.split(r"(?<=[.!?])\s+", flat):
            if len(sent.split()) > MAX_SENTENCE_WORDS:
                overs.append((name, len(sent.split()), sent[:70]))
    assert not overs, f"exec sentences over {MAX_SENTENCE_WORDS} words: {overs}"
