"""Wave 397: site-root flagship exec-summary sentence ceiling (<=28 words),
needle preservation across the punctuation-only splits, the tablet-band
(641-900px) table-scroll CSS law, and FK no-regression floors.

W856 polices site/case-studies/ only; the site-root flagship pages had no
ceiling — W258/W255 pinned 35 words on a subset. This wave splits every
remaining >28-word exec sentence on the 12 flagship pages and pins it.
"""
import html
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
CSS = (SITE / "style.css").read_text(encoding="utf-8")
MAX_SENTENCE_WORDS = 28

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)

# Pages whose exec sentences were split this wave (punctuation-only).
EDITED = {
    "test-time-compute-memory-eval.html": [
        "307 live", "559,927", "ci_replay_fixture.json", "bit-for-bit",
        "12/12", "4,982 → 1,512", "-69.6%", "3.29×",
    ],
    "citation-entailment-pareto.html": [
        "4 cached queries (32 passages)", "24 claims (16 gold, 8 planted)",
        "d=1..8", "5f1caeabc62c09663bda5f7327c2038c", "Pareto frontier",
    ],
    "videos.html": [
        "47 local, captioned explainers", "24 thirty-second",
        "22 twelve-second", "90-second-plus", "WebP posters", "no CDN",
    ],
    "pass-at-k-confidence-bands.html": [
        "84.6285", "95.91", "98.9941", "99.7096", "99.9534", "k*=4",
        "alpha4", "zeta20 15/20", "results.json",
    ],
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html": [
        "40/40", "91.7%", "45.8%", "0.7843", "0.6·T2 + 0.4·T1",
        "(≥ 2.0)", "directive group",
    ],
    "coding-rl-verifiable-rewards-eval.html": [
        "81.1%", "196 non-equivalent mutants", "99.0%",
        "boundary constants", "off-by-one reward hacks",
    ],
    "test-time-compute-verifier-eval.html": [
        "N=64", "84.17%", "43.83%", "+40.34 pp", "52.00%", "+8.17 pp",
        "ECE over 10 score bins", "Brier score",
    ],
    "grounding-pareto-frontier.html": [
        "6 synthetic grounding configs", "400 trials", "3 sit on the Pareto",
        "310 ms", "47%",
    ],
}
# Already-clean flagship pages held to the same ceiling (no split needed).
CLEAN = [
    "live-search-eval-explainer.html",
    "adversarial-guardrail-rag-eval.html",
    "jepa-world-model-latent-prediction-eval.html",
    "dom-action-replay-validator.html",
]

# FK grade measured with scripts/check_readability on the h2-stripped exec
# text, recorded at Wave 397 commit. Each ceiling is the pre-split value
# (splits can only lower it) + 0.5 slack, so no page may regress to worse
# than what shipped before this wave.
FK_CEILING = {
    "test-time-compute-memory-eval.html": 13.85,
    "citation-entailment-pareto.html": 11.61,
    "videos.html": 11.85,
    "pass-at-k-confidence-bands.html": 11.18,
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html": 13.07,
    "coding-rl-verifiable-rewards-eval.html": 13.23,
    "test-time-compute-verifier-eval.html": 13.10,
}


def _spec(name):
    p = SITE / name
    m = EXEC_RE.search(p.read_text(encoding="utf-8"))
    assert m, f"{name}: exec-summary block lost"
    return m.group(0)


def _exec_text(name):
    body = re.sub(r"<h2[^>]*>.*?</h2>", " ", _spec(name), flags=re.S)
    x = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return re.sub(r"\s+", " ", x).strip()


def _fk(name):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "cr", root / "scripts" / "check_readability.py")
    assert spec and spec.loader
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    x = _exec_text(name)
    words = cr.tokenize_words(x)
    syl = sum(cr.count_syllables(w) for w in words)
    return cr.flesch_kincaid_grade(
        len(words), len(cr.split_sentences(x)), syl)


def test_no_exec_sentence_over_28_words():
    for name in list(EDITED) + CLEAN:
        overs = [
            (len(s.split()), s[:80])
            for s in re.split(r"(?<=[.!?])\s+", _exec_text(name))
            if len(s.split()) > MAX_SENTENCE_WORDS
        ]
        assert not overs, f"{name}: sentences over {MAX_SENTENCE_WORDS}: {overs}"


def test_splits_preserved_every_number_needle():
    for name, needles in EDITED.items():
        text = _exec_text(name)
        for n in needles:
            assert n in text, f"{name}: needle lost by split: {n!r}"


def test_tablet_band_scroll_law_exists():
    q = "@media (min-width:641px) and (max-width:900px){"
    assert q in CSS, "Wave 397 tablet-band block missing"
    block = CSS[CSS.index(q):CSS.index(q) + 1200]
    block = block[: block.index("}") + 1]
    assert "main :is(" in block
    for sel in ('div:has(> table)', 'section:has(> table)',
                'class$="-table-scroll"', '.tw', '.oc-wrap'):
        assert sel in block, f"tablet band lost selector {sel}"
    for decl in ("overflow-x:auto", "-webkit-overflow-scrolling:touch",
                 "overscroll-behavior-x:contain"):
        assert decl in block, f"tablet band lost declaration {decl}"
    assert "display:block" not in block, (
        "tablet band must NOT blockify tables: that breaks layout at 641-900px; "
        "overflow goes to the nearest receiving ancestor instead")


def test_mobile_fallback_and_clip_premise_intact():
    assert "body{" in CSS and re.search(r"body\{[^}]*overflow-x:hidden", CSS), (
        "premise changed: body no longer clips page-wide overflow")
    assert "main table:not(.tw table):not(.oc-wrap table):not(.ar-scroll table):not(.ck-table-wrap table){display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky;top:0" in CSS


def test_breakpoint_cli_reports_no_unsatisfiable_band():
    cli = Path(__file__).resolve().parents[1] / "scripts" / "css_media_range_coverage_cli.py"
    r = subprocess.run([sys.executable, str(cli), "--root", str(SITE), "--json"],
                       capture_output=True, text=True, timeout=60)
    import json
    assert r.returncode in (0, 1), r.stderr
    codes = {f["code"] for f in json.loads(r.stdout)["findings"]}
    assert "E1" not in codes, "new media query created an unsatisfiable range"

def test_fk_floors_no_regression():
    for name, ceiling in FK_CEILING.items():
        fk = _fk(name)
        assert fk <= ceiling, f"{name}: FK {fk:.2f} regressed past {ceiling}"
