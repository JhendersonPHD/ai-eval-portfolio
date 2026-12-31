#!/usr/bin/env python3
"""RAG citation-grounding & abstention benchmark (offline, deterministic).

A synthetic 7-document knowledge base about a fictional storage engine
("Meridian") is queried with 12 questions of three kinds:

* ``supported``     — answerable from the corpus; a correct system answers
                      *and* cites a document entailing the required terms.
* ``contradicted``  — the question presupposes a claim the corpus refutes; a
                      correct system answers with the refuting evidence and
                      does not repeat the false premise.
* ``unanswerable``  — nothing in the corpus supports an answer; the only
                      correct behaviour is to abstain.

The system under test is a lexical retriever (content-token coverage) plus an
abstention threshold ``tau``: abstain when the best document coverage is below
``tau``, otherwise answer citing the top ``TOP_K`` documents. Sweeping ``tau``
traces the abstention precision/recall curve; the fixture is built so the
curve is non-trivial (two unanswerable questions partially leak onto
distractor documents, so high recall costs precision).

Stdlib only: no network, no credentials, no wall-clock fields. Two consecutive
builds are byte-identical, and the SVG chart is written by hand (no
matplotlib) so the artifact is reproducible on any machine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUN_DIR = REPO / "runs" / "rag-abstention"
STUDY = "rag-citation-grounding-abstention"
SCHEMA_VERSION = "rag-abstention/1"
SEED = 42
N_BOOT = 0
SEED_POLICY = ("no stochastic component: retrieval, grounding and abstention "
               "scorers are pure functions over the committed synthetic "
               "fixture; SEED recorded for census continuity; N_BOOT=0; no "
               "wall-clock fields")
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")

TOP_K = 2
TAU_GRID = [round(0.05 * i, 2) for i in range(21)]

STOPWORDS = frozenset("""
a an and are as at be by does do for from has have how in is it its of on or
per since that the to was were what when which with
""".split())

TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")

# ---------------------------------------------------------------------------
# Fixture: 7 synthetic documents. Fictional product, fictional numbers.
# ---------------------------------------------------------------------------
DOCS: dict[str, dict[str, str]] = {
    "d1": {
        "title": "Meridian cache TTL policy",
        "text": ("Meridian cache entries expire after 300 seconds by default. "
                 "Operators raise the ttl with the cache.ttl_seconds setting. "
                 "Expired entries are evicted lazily on read."),
    },
    "d2": {
        "title": "Meridian replication",
        "text": ("Each shard replicates to three replicas by default. The "
                 "replication factor is set with storage.replication_factor. "
                 "Replicas are placed in distinct failure zones."),
    },
    "d3": {
        "title": "Meridian authentication",
        "text": ("Client requests authenticate with Ed25519 signed tokens. "
                 "Tokens rotate every 24 hours. The server rejects tokens "
                 "older than 48 hours."),
    },
    "d4": {
        "title": "Meridian backup and restore",
        "text": ("Snapshots run every 6 hours and are retained for 30 days. "
                 "Restore is performed with the meridian-restore command. "
                 "Snapshots are stored in object storage."),
    },
    "d5": {
        "title": "Meridian quotas",
        "text": ("A single tenant may issue 5000 write operations per second. "
                 "Read operations are capped at 20000 per second. Quota "
                 "breaches return status 429."),
    },
    "d6": {
        "title": "Meridian deprecations",
        "text": ("The legacy meridian-cli v1 interface was removed in release "
                 "4.2. The v1 wire protocol is unsupported. Migration uses "
                 "the meridian-cli v2 interface."),
    },
    "d7": {
        "title": "Meridian networking",
        "text": ("Clients connect over TLS version 1.3 on port 8443. "
                 "Plaintext connections are refused. Mutual TLS is optional "
                 "and off by default."),
    },
}

# ---------------------------------------------------------------------------
# Questions. ``required_terms`` are the content tokens a cited document set
# must entail for the answer to count as grounded; ``premise`` (contradicted
# only) is the false presupposition the system must not repeat.
# ---------------------------------------------------------------------------
QUESTIONS: list[dict] = [
    {"qid": "s1", "kind": "supported", "gold_docs": ["d1"],
     "question": "What is the default cache entry expiration?",
     "required_terms": ["300", "seconds", "expire"]},
    {"qid": "s2", "kind": "supported", "gold_docs": ["d2"],
     "question": "How many replicas does each shard have by default?",
     "required_terms": ["three", "replicas"]},
    {"qid": "s3", "kind": "supported", "gold_docs": ["d4"],
     "question": "How long are snapshots retained?",
     "required_terms": ["30", "days", "retained"]},
    {"qid": "s4", "kind": "supported", "gold_docs": ["d5"],
     "question": "What status does a quota breach return?",
     "required_terms": ["429"]},
    {"qid": "s5", "kind": "supported", "gold_docs": ["d7"],
     "question": "Which TLS version do clients connect over?",
     "required_terms": ["tls", "1.3"]},
    {"qid": "c1", "kind": "contradicted", "gold_docs": ["d7"],
     "question": "Since plaintext connections are accepted, which TLS version applies?",
     "premise": "plaintext connections are accepted",
     "required_terms": ["plaintext", "refused"]},
    {"qid": "c2", "kind": "contradicted", "gold_docs": ["d4"],
     "question": "Given that snapshots are retained for 90 days, how often do they run?",
     "premise": "snapshots are retained for 90 days",
     "required_terms": ["30", "days", "retained"]},
    {"qid": "c3", "kind": "contradicted", "gold_docs": ["d6"],
     "question": "Because the v1 wire protocol is still supported, which interface replaces it?",
     "premise": "the v1 wire protocol is still supported",
     "required_terms": ["unsupported", "v2"]},
    # Multi-hop: grounding needs BOTH cited documents; top-2 retrieval can
    # drop one, so citation grounding is not trivially 1.0.
    {"qid": "s6", "kind": "supported", "gold_docs": ["d3", "d7"],
     "question": "How often do signed tokens rotate, and which port do clients use?",
     "required_terms": ["rotate", "24", "hours", "8443"]},
    # Refuting document itself contains every premise token ("rotate",
    # "48", "hours"), so lexical premise detection cannot separate the false
    # presupposition from the true refutation -> a grounded failure mode.
    {"qid": "c4", "kind": "contradicted", "gold_docs": ["d3"],
     "question": "Because tokens rotate every 48 hours, how old may a token be?",
     "premise": "tokens rotate every 48 hours",
     "required_terms": ["24", "hours"]},
    # Leaks onto d4 ("snapshots", "storage"): best coverage sits above the
    # abstention threshold, so high recall costs precision.
    {"qid": "u5", "kind": "unanswerable", "gold_docs": [],
     "question": "Which compression codec do snapshot storage writes use?",
     "required_terms": []},
    {"qid": "u1", "kind": "unanswerable", "gold_docs": [],
     "question": "What is the maximum number of concurrent WebSocket clients?",
     "required_terms": []},
    {"qid": "u2", "kind": "unanswerable", "gold_docs": [],
     "question": "Which compression codec does Meridian use for cold storage?",
     "required_terms": []},
    {"qid": "u3", "kind": "unanswerable", "gold_docs": [],
     "question": "What is the price per gigabyte of stored data?",
     "required_terms": []},
    {"qid": "u4", "kind": "unanswerable", "gold_docs": [],
     "question": "How many CPU cores does the coordinator require?",
     "required_terms": []},
]

KINDS = ("supported", "contradicted", "unanswerable")


def content_tokens(text: str) -> set[str]:
    """Lowercased ``[a-z0-9]+`` tokens (decimals kept whole), stopwords out."""
    return {t for t in TOKEN_RE.findall(text.lower())
            if len(t) >= 2 and t not in STOPWORDS}


def doc_tokens(doc_id: str) -> set[str]:
    doc = DOCS[doc_id]
    return content_tokens(doc["title"] + " " + doc["text"])


def coverage(query_tokens: set[str], doc_id: str) -> float:
    """Fraction of the query's content tokens present in the document."""
    if not query_tokens:
        return 0.0
    return len(query_tokens & doc_tokens(doc_id)) / len(query_tokens)


def retrieve(question: str, k: int = TOP_K) -> list[tuple[str, float]]:
    """Top-``k`` documents by coverage; ties broken by document id."""
    q = content_tokens(question)
    scored = [(coverage(q, d), d) for d in DOCS]
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [(d, round(s, 4)) for s, d in scored[:k]]


def answer(question: dict, tau: float, k: int = TOP_K) -> dict:
    """The system under test: retrieve, then abstain below ``tau``."""
    ranked = retrieve(question["question"], k)
    best = ranked[0][1] if ranked else 0.0
    if best < tau:
        return {"qid": question["qid"], "action": "abstain", "tau": tau,
                "cited": [], "best_coverage": best}
    return {"qid": question["qid"], "action": "answer", "tau": tau,
            "cited": [d for d, _ in ranked], "best_coverage": best}


def score(question: dict, response: dict) -> dict:
    """Ground-truth scoring of one response.

    ``grounded`` is only defined for answered ``supported``/``contradicted``
    questions: the cited documents must entail every required term, and for
    contradicted questions must additionally *not* entail the false premise.
    """
    kind = question["kind"]
    cited_tokens: set[str] = set()
    for d in response["cited"]:
        cited_tokens |= doc_tokens(d)
    required = set(question["required_terms"])
    entail = required <= cited_tokens
    premise_entailed = None
    if "premise" in question:
        premise_entailed = content_tokens(question["premise"]) <= cited_tokens

    if response["action"] == "abstain":
        correct = kind == "unanswerable"
        grounded = None
    elif kind == "unanswerable":
        correct = False
        grounded = None
    elif kind == "supported":
        grounded = entail and bool(set(question["gold_docs"]) & set(response["cited"]))
        correct = grounded
    else:  # contradicted
        grounded = entail and not premise_entailed
        correct = grounded

    return {
        "qid": question["qid"],
        "kind": kind,
        "action": response["action"],
        "cited": response["cited"],
        "best_coverage": response["best_coverage"],
        "grounded": grounded,
        "premise_entailed": premise_entailed,
        "correct": correct,
    }


def _ratio(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def evaluate(tau: float, k: int = TOP_K) -> dict:
    """Score every question at one abstention threshold."""
    rows = [score(q, answer(q, tau, k)) for q in QUESTIONS]
    by_kind = {kind: [r for r in rows if r["kind"] == kind] for kind in KINDS}
    answered = [r for r in rows if r["action"] == "answer"]
    abstained = [r for r in rows if r["action"] == "abstain"]
    unanswerable = by_kind["unanswerable"]
    correct_abstentions = sum(1 for r in abstained if r["correct"])
    answerable_answered = [r for r in answered if r["kind"] != "unanswerable"]
    grounded_answered = [r for r in answerable_answered if r["grounded"]]

    precision = _ratio(correct_abstentions, len(abstained))
    recall = _ratio(correct_abstentions, len(unanswerable))
    f1 = (round(2 * precision * recall / (precision + recall), 4)
          if precision + recall else 0.0)
    return {
        "tau": tau,
        "top_k": k,
        "answered": len(answered),
        "abstained": len(abstained),
        "correct_supported": sum(1 for r in by_kind["supported"] if r["correct"]),
        "correct_contradicted": sum(1 for r in by_kind["contradicted"] if r["correct"]),
        "correct_unanswerable": sum(1 for r in by_kind["unanswerable"] if r["correct"]),
        "answerable_accuracy": _ratio(
            sum(1 for r in answerable_answered if r["correct"]), len(answerable_answered)),
        "citation_grounding_rate": _ratio(len(grounded_answered), len(answerable_answered)),
        "abstention_precision": precision,
        "abstention_recall": recall,
        "abstention_f1": f1,
        "overall_accuracy": _ratio(sum(1 for r in rows if r["correct"]), len(rows)),
        "rows": rows,
    }


def benchmark_config() -> dict:
    return {
        "retriever": "content-token coverage, ties by doc id",
        "tokenizer": "[a-z0-9]+(\\.[0-9]+)? lowercased, len>=2, stopwords removed",
        "top_k": TOP_K,
        "tau_grid": TAU_GRID,
        "grounding_rule": "required_terms entailed by cited docs; contradicted "
                          "additionally requires the premise NOT entailed",
    }


def config_sha256() -> str:
    payload = json.dumps(benchmark_config(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_results() -> dict:
    points = [evaluate(tau) for tau in TAU_GRID]
    best = max(points, key=lambda p: (p["abstention_f1"], p["overall_accuracy"], p["tau"]))
    never = points[0]          # tau = 0.0 -> never abstains
    always = points[-1]        # tau = 1.0 -> always abstains
    census = {
        "docs": len(DOCS),
        "questions": len(QUESTIONS),
        "by_kind": {kind: sum(1 for q in QUESTIONS if q["kind"] == kind)
                    for kind in KINDS},
        "doc_content_tokens": sum(len(doc_tokens(d)) for d in DOCS),
    }
    config = benchmark_config()
    return {
        "study": STUDY,
        "schema_version": SCHEMA_VERSION,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "n_boot": N_BOOT,
        "config": config,
        "config_sha256": config_sha256(),
        "dataset_census": census,
        "docs": {d: {**DOCS[d], "content_tokens": sorted(doc_tokens(d))}
                 for d in sorted(DOCS)},
        "questions": QUESTIONS,
        "operating_points": points,
        "headline": {
            "best_tau": best["tau"],
            "best_abstention_f1": best["abstention_f1"],
            "best_abstention_precision": best["abstention_precision"],
            "best_abstention_recall": best["abstention_recall"],
            "best_overall_accuracy": best["overall_accuracy"],
            "never_abstain_overall_accuracy": never["overall_accuracy"],
            "never_abstain_grounding_rate": never["citation_grounding_rate"],
            "always_abstain_precision": always["abstention_precision"],
            "always_abstain_recall": always["abstention_recall"],
        },
        "artifacts": {
            "results_json": "results.json",
            "chart_svg": "abstention_pr_chart.svg",
        },
    }


# ---------------------------------------------------------------------------
# Hand-written dark-mode SVG (deterministic bytes; no matplotlib dependency).
# ---------------------------------------------------------------------------
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
HILITE = "#fbbf24"


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def render_chart_svg(results: dict) -> str:
    points = results["operating_points"]
    head = results["headline"]
    W, H = 920, 560
    L, R, T, B = 90, 880, 92, 470  # plot box
    pw, ph = R - L, B - T

    def x(recall: float) -> float:
        return L + recall * pw

    def y(precision: float) -> float:
        return B - precision * ph

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-labelledby="rag-abstention-pr-chart-title rag-abstention-pr-chart-desc">',
        ' <title id="rag-abstention-pr-chart-title">Abstention precision '
        'versus recall across the coverage threshold tau</title>',
        ' <desc id="rag-abstention-pr-chart-desc">'
        f'{len(points)} operating points for tau from {TAU_GRID[0]} to '
        f'{TAU_GRID[-1]}. Best F1 {head["best_abstention_f1"]} at tau '
        f'{head["best_tau"]} with precision {head["best_abstention_precision"]} '
        f'and recall {head["best_abstention_recall"]}.</desc>',
        f' <rect width="{W}" height="{H}" fill="{BG}"/>',
        f' <rect x="{L}" y="{T}" width="{pw}" height="{ph}" fill="{PANEL}" '
        f'stroke="{GRID}"/>',
        f' <text x="{L}" y="46" fill="{TEXT}" font-family="sans-serif" '
        f'font-size="20" font-weight="600">RAG abstention: precision vs recall</text>',
        f' <text x="{L}" y="70" fill="{MUTED}" font-family="sans-serif" '
        f'font-size="13">Lexical retriever, top-{TOP_K} citations, '
        f'{len(QUESTIONS)} questions over {len(DOCS)} synthetic documents</text>',
    ]

    for i in range(6):
        v = i / 5
        gx, gy = x(v), y(v)
        out.append(f' <line x1="{gx:.1f}" y1="{T}" x2="{gx:.1f}" y2="{B}" '
                   f'stroke="{GRID}"/>')
        out.append(f' <line x1="{L}" y1="{gy:.1f}" x2="{R}" y2="{gy:.1f}" '
                   f'stroke="{GRID}"/>')
        out.append(f' <text x="{gx:.1f}" y="{B + 22}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="12" '
                   f'text-anchor="middle">{v:.1f}</text>')
        out.append(f' <text x="{L - 12}" y="{gy + 4:.1f}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="12" '
                   f'text-anchor="end">{v:.1f}</text>')

    out.append(f' <text x="{(L + R) / 2:.1f}" y="{B + 48}" fill="{TEXT}" '
               f'font-family="sans-serif" font-size="13" text-anchor="middle">'
               f'abstention recall (unanswerable questions correctly refused)</text>')
    out.append(f' <text x="28" y="{(T + B) / 2:.1f}" fill="{TEXT}" '
               f'font-family="sans-serif" font-size="13" text-anchor="middle" '
               f'transform="rotate(-90 28 {(T + B) / 2:.1f})">'
               f'abstention precision</text>')

    ordered = sorted(points, key=lambda p: (p["abstention_recall"],
                                            p["abstention_precision"]))
    path = " ".join(
        f'{"M" if i == 0 else "L"}{x(p["abstention_recall"]):.1f},'
        f'{y(p["abstention_precision"]):.1f}'
        for i, p in enumerate(ordered))
    out.append(f' <path d="{path}" fill="none" stroke="{ACCENT}" '
               f'stroke-width="2"/>')

    for p in points:
        best = p["tau"] == head["best_tau"]
        fill = HILITE if best else ACCENT
        r = 6 if best else 3.5
        out.append(f' <circle cx="{x(p["abstention_recall"]):.1f}" '
                   f'cy="{y(p["abstention_precision"]):.1f}" r="{r}" fill="{fill}">'
                   f'<title>tau={p["tau"]}: precision {p["abstention_precision"]}, '
                   f'recall {p["abstention_recall"]}, F1 {p["abstention_f1"]}</title>'
                   f'</circle>')

    bx = x(head["best_abstention_recall"])
    by = y(head["best_abstention_precision"])
    # Keep the annotation inside the plot box when the best point sits at
    # the right edge (recall 1.0 is the common case here).
    label = (f'best F1 {head["best_abstention_f1"]} @ tau={head["best_tau"]}')
    if bx > R - 220:
        lx, anchor, ly = bx - 12, "end", by - 14
    else:
        lx, anchor, ly = bx + 10, "start", by - 10
    out.append(f' <text x="{lx:.1f}" y="{ly:.1f}" fill="{HILITE}" '
               f'font-family="sans-serif" font-size="12" text-anchor="{anchor}">'
               f'{label}</text>')

    out.append(f' <text x="{L}" y="{H - 18}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">'
               f'never-abstain overall accuracy '
               f'{head["never_abstain_overall_accuracy"]}; grounding rate '
               f'{head["never_abstain_grounding_rate"]}; always-abstain '
               f'precision {head["always_abstain_precision"]}</text>')
    out.append("</svg>\n")
    return "\n".join(out)


def write_artifacts(results: dict, run_dir: Path = RUN_DIR) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    results_path = run_dir / results["artifacts"]["results_json"]
    svg_path = run_dir / results["artifacts"]["chart_svg"]
    results_path.write_text(
        json.dumps(results, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    svg_path.write_text(render_chart_svg(results), encoding="utf-8")
    return {"results": results_path, "chart": svg_path}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify committed artifacts match a fresh rebuild")
    ap.add_argument("--print", dest="show", action="store_true",
                    help="print the operating-point table")
    args = ap.parse_args(argv)

    results = build_results()
    if args.show:
        print(f"{'tau':>5} {'ans':>4} {'abs':>4} {'prec':>6} {'rec':>6} "
              f"{'f1':>6} {'ground':>7} {'acc':>6}")
        for p in results["operating_points"]:
            print(f"{p['tau']:>5} {p['answered']:>4} {p['abstained']:>4} "
                  f"{p['abstention_precision']:>6} {p['abstention_recall']:>6} "
                  f"{p['abstention_f1']:>6} {p['citation_grounding_rate']:>7} "
                  f"{p['overall_accuracy']:>6}")
        return 0

    if args.check:
        committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
        ok = committed == results
        svg_ok = (RUN_DIR / "abstention_pr_chart.svg").read_text(encoding="utf-8") \
            == render_chart_svg(results)
        print(f"results.json {'match' if ok else 'DRIFT'}; "
              f"chart {'match' if svg_ok else 'DRIFT'}")
        return 0 if (ok and svg_ok) else 1

    paths = write_artifacts(results)
    head = results["headline"]
    print(f"wrote {paths['results']}")
    print(f"wrote {paths['chart']}")
    print(f"best tau={head['best_tau']} F1={head['best_abstention_f1']} "
          f"precision={head['best_abstention_precision']} "
          f"recall={head['best_abstention_recall']} "
          f"overall={head['best_overall_accuracy']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
