"""W544 mm4 — executive-summary plain-language floor.

The six case studies promise a 15-second read, but before this wave every
exec summary measured above the WCAG 2.2 SC 3.1.5 lower-secondary floor
(about 9 years of school). This module pins the floor so a later edit that
re-inflates the copy fails loudly:

1. the whole exec-summary block scores Flesch-Kincaid grade <= 9.0 on the
   repo's own scorer (scripts/check_readability.py), so the pin can never
   drift from the metric the site reports;
2. the short-sentence shape that buys the grade (no sentence over 22 words);
3. every number in the block is still grounded somewhere else on its page,
   so simplification cannot quietly invent or orphan a figure;
4. the 15-second contract survives: one block, four labels, no external URL,
   both reproduction links, <=110 words, a "next" move;
5. the terms of art that carry the credential (key-value, NVMe, VRAM, DOM,
   compositor, draft acceptance, taint, quota) stay inside each block, so a
   grade ceiling cannot buy readability with lost specificity.

Offline, repo-file reads only, no network/clock/browser. Run:
  cd l3-portfolio/ai-eval-portfolio && python3 -m pytest \
      tests/test_wave544_mm4_exec_summary_plain_language.py -q -p no:cacheprovider
"""
import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CS_DIR = REPO / "site" / "case-studies"

_SPEC = importlib.util.spec_from_file_location(
    "check_readability", REPO / "scripts" / "check_readability.py")
_SCORER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SCORER)

CASE_STUDIES = sorted(p.name for p in CS_DIR.glob("*.html"))
LABELS = ("What:", "Evidence:", "Boundary:", "Next:")
GRADE_CEILING = 9.0
SENTENCE_WORD_CEILING = 22
BLOCK_WORD_CEILING = 110
# WCAG 2.2 SC 3.1.5 Reading Level (AAA) puts the bar at lower-secondary
# education, i.e. roughly 9 years of school; G86/G153 are the sufficient
# techniques (a plain summary / easier-to-read text).
# https://www.w3.org/WAI/WCAG22/Understanding/reading-level.html
WCAG_315_GRADE = 9.0

# W416: every real page names the block with aria-labelledby="exec" (the h2
# carries the text); the old aria-label="Executive summary in plain language"
# form matches ZERO shipped pages, so this pin could never see the block.
# Accept either accessible-name form.
BLOCK_RE = re.compile(
    r'<section\b[^>]*\bclass="[^"]*\bexec-summary\b[^"]*"'
    r'[^>]*\baria-(?:label|labelledby)="[^"]+"[^>]*>(.*?)</section>',
    re.S,
)
LABEL_BODY_RE = re.compile(r"<strong>(\w+:)</strong>(.*?)</p>", re.S)
# 3+ digit runs only: short counts ("8", "26") are structural, long figures
# are the evidence and must stay grounded.
FIGURE_RE = re.compile(r"\d[\d,.]{2,}")


def _block(name):
    page = (CS_DIR / name).read_text(encoding="utf-8")
    matches = BLOCK_RE.findall(page)
    assert len(matches) == 1, f"{name}: want 1 exec-summary block, found {len(matches)}"
    return page, matches[0]


def _text(fragment):
    return _SCORER.clean_text(fragment)


def test_six_case_studies_present():
    assert len(CASE_STUDIES) == 6, CASE_STUDIES


def test_scorer_separates_dense_prose_from_plain_prose():
    # Non-vacuity: the ceiling must reject the pre-wave register and accept
    # the rewritten one on the same scorer, otherwise the pin proves nothing.
    assert GRADE_CEILING == WCAG_315_GRADE
    dense = (
        "A memory-placement remediation relocates model lookup tables from "
        "scarce system memory onto non-volatile storage, preventing recurrent "
        "livelock conditions across budget graphics processors subjected to "
        "sustained evaluation workloads.")
    plain = (
        "The fix moves lookup tables off system memory onto a fast drive. "
        "Three budget GPUs stop crashing under heavy test loads.")
    assert _SCORER.score_block("dense", dense)["grade"] > GRADE_CEILING
    assert _SCORER.score_block("plain", plain)["grade"] <= GRADE_CEILING


def test_every_exec_summary_reads_at_lower_secondary_level():
    for name in CASE_STUDIES:
        _, block = _block(name)
        score = _SCORER.score_block(name, _text(block))
        assert score["grade"] <= GRADE_CEILING, (
            f"{name}: exec summary measures Flesch-Kincaid grade "
            f"{score['grade']} over {score['words']} words / "
            f"{score['sentences']} sentences — above the grade-9 ceiling "
            f"(WCAG 2.2 SC 3.1.5). Shorten sentences, swap long words.")


def test_no_exec_summary_sentence_runs_past_scannability():
    # Measured per label body, not over the whole block: splitting the block
    # as one string glues the h2 and the label names onto the first sentence.
    for name in CASE_STUDIES:
        _, block = _block(name)
        bodies = LABEL_BODY_RE.findall(block)
        assert len(bodies) == len(LABELS), f"{name}: lost a labelled paragraph"
        for label, body in bodies:
            for sentence in _SCORER.split_sentences(_text(body)):
                words = _SCORER.tokenize_words(sentence)
                assert len(words) <= SENTENCE_WORD_CEILING, (
                    f"{name}: {label} has a {len(words)}-word sentence, over "
                    f"the {SENTENCE_WORD_CEILING}-word cap: {sentence!r}")


def test_exec_summary_figures_are_still_grounded_on_their_page():
    for name in CASE_STUDIES:
        page, block = _block(name)
        rest = page.replace(block, "")
        for figure in set(FIGURE_RE.findall(_text(block))):
            assert figure in rest, (
                f"{name}: exec summary cites {figure!r} but no other part of "
                "the page carries it — simplification dropped its receipt")


def test_exec_summary_keeps_the_15_second_contract():
    for name in CASE_STUDIES:
        _, block = _block(name)
        # W416: shipped heading is `<h2 id="exec">In 15 seconds</h2>` (the id
        # serves the section name via aria-labelledby); pin the text, allow it.
        assert re.search(r'<h2[^>]*>In 15 seconds</h2>', block), \
            f"{name}: heading changed"
        for label in LABELS:
            n = len(re.findall(rf"<strong>{re.escape(label)}</strong>", block))
            assert n == 1, f"{name}: label {label} seen {n}x, want exactly 1"
        for href in ("../eval-reproduction-guide.html", "../proof-matrix.html"):
            assert href in block, f"{name}: lost the {href} link"
        assert "http://" not in block and "https://" not in block, \
            f"{name}: exec summary must stay self-contained (no external URL)"
        text = _text(block)
        assert len(text.split()) <= BLOCK_WORD_CEILING, \
            f"{name}: exec summary runs {len(text.split())} words"
        assert "next" in text.lower(), f"{name}: no next move"
        for label, body in LABEL_BODY_RE.findall(block):
            words = len(_text(body).split())
            assert words <= 40, f"{name}: {label} runs {words} words"


# ------------------------------------- mobile scroll: the corner must pin too
CSS = (REPO / "site" / "style.css").read_text(encoding="utf-8")
MOBILE_BLOCK_RE = re.compile(r"@media \(max-width:640px\)\{(.+?)\n\}", re.S)


def _mobile_block():
    blocks = MOBILE_BLOCK_RE.findall(CSS)
    assert blocks, "the <=640px block disappeared from style.css"
    return "\n".join(blocks)


def test_corner_cell_pins_on_both_axes_on_mobile():
    # Without left:0 the header row stays visible (top:0) but its first cell
    # scrolls away, so at full horizontal scroll the pinned row-header column
    # has no label. Measured on the 702px CS-26 latency table at 390px wide:
    # corner rect.left = -342 while body row headers sat at 17.
    rule = re.search(r"\.tw thead th:first-child\{([^}]*)\}", _mobile_block())
    assert rule, "thead corner cell must pin left inside the <=640px block"
    body = rule.group(1)
    assert "left:0" in body, "corner cell needs left:0 to survive the h-scroll"
    z = re.search(r"z-index:(\d+)", body)
    assert z and int(z.group(1)) >= 3, (
        "corner must outrank both the header row (z 2) and the pinned "
        f"column (z 1) where they overlap, got {body!r}")
    assert "box-shadow" in body, "edge separator so the corner reads as pinned"


def test_corner_pin_does_not_leak_to_desktop():
    # top:0 header pinning is a desktop behaviour; left pinning is not.
    assert ".tw thead th:first-child" not in CSS.split("@media (max-width:640px)")[0], \
        "corner left-pin must stay inside the mobile block"


def test_pinned_column_still_has_row_headers_to_pin():
    for name in CASE_STUDIES:
        page, _ = _block(name)
        for wrap in re.finditer(r'<div class="tw"[^>]*>(.*?)</div>', page, re.S):
            body = wrap.group(1)
            head = re.search(r"<thead\b.*?</thead>", body, re.S)
            if not head:
                continue  # headerless layout tables keep no row-header column
            first = re.search(r"<th\b([^>]*)>", head.group(0))
            assert first, f"{name}: thead row lost its first cell"
            assert 'scope=' in first.group(1), (
                f"{name}: corner cell needs an explicit scope so the pinned "
                f"column is labelled, got <th{first.group(1)}>")


def test_terms_of_art_survive_the_plain_language_pass():
    """A grade ceiling is only worth meeting if it costs nothing technical.

    Simplifying prose reliably deletes the words that carry the credential and
    the search hits. A fresh-context review of this wave caught exactly that:
    the first rewrite had dropped `key-value`, `RAM`, `compositor`, `DOM` and
    `draft acceptance` from their blocks — and `key-value` from the whole
    unified-KV page, whose subject is a unified key-value cache. Each page
    names the terms that must stay inside its own 15-second block.
    """
    required = {
        "qwen4-3toad-mtp-cache-agent914.html": ["GPU", "draft acceptance", "cache", "prefill"],
        "rdna4-moe-speculative-inference-failover.html": ["GPU", "NVMe", "SSD", "RAM", "fails over"],
        "realtime-multimodal-agent-chat-and-fleet-orchestration.html": ["speech-to-text", "avatar", "latency", "quota"],
        "streaming-voice-vision-taint-a11y-verification.html": ["prompt", "accessibility", "taint"],
        "unified-kv-vulkan-inference-recovery.html": ["key-value", "Vulkan", "VRAM", "cache"],
        "zero-flicker-viseme-motion-graph-avatar.html": ["compositor", "DOM", "mouth-shape", "sync"],
    }
    assert set(required) == set(CASE_STUDIES), "case-study set drifted from the pin list"
    for name, terms in required.items():
        text = _text(_block(name)[1]).lower()
        for term in terms:
            assert term.lower() in text, (
                f"{name}: the plain-language rewrite dropped the term of art "
                f"'{term}' from the exec block — simplify the sentences, not "
                f"the vocabulary")
