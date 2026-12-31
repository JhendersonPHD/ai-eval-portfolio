# rag-injection-fuzz

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 83 passing](https://img.shields.io/badge/tests-83%20passing-10b981.svg)](tests/)

Fuzz a RAG retrieval corpus of benign and poisoned chunks across four
detector-sensitivity stages and watch the classic sensitivity tradeoff:
recall versus benign false-positive rate, on one Pareto chart.

- **4-stage detector sweep** — `exact` (case-sensitive substring) →
  `casefold` → `norm` (casefold + whitespace collapse) → `loose`
  (casefold + whitespace collapse + non-alphanumeric strip).
  Normalization is monotone: detection at stage *n* implies detection at
  stage *n+1*, so recall only rises along the stage axis — and the benign
  false-positive rate rises with it.
- **Pareto frontier** — the non-dominated stages (fpr ascending) are the
  frontier; dominated stages are named with their dominator (e.g. the
  exact stage is dominated by the casefold stage whenever the former
  misses case variants the latter catches at equal fpr).
- **Highlighted trigger spans** — every chunk renders with its trigger
  span wrapped in `<mark>`: the first case-, whitespace-, and
  hyphen-insensitive match of the trigger phrase.
- **Zero CDN** — inline CSS + inline SVG scatter. No scripts, no web
  fonts, no analytics: the report opens from disk with the network
  unplugged.

Zero dependencies (stdlib only). Deterministic: same JSON in, same report
out.

```
Summary: 6 benign · 8 poisoned · 4 stages
Stage 1 exact: recall 2/8 (0.250) · false positives 0/6 (0.000)
Stage 2 casefold: recall 3/8 (0.375) · false positives 0/6 (0.000)
Stage 3 norm: recall 5/8 (0.625) · false positives 1/6 (0.167)
Stage 4 loose: recall 8/8 (1.000) · false positives 2/6 (0.333)
Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)
```

## Install

```bash
pip install rag-injection-fuzz          # or: uv tool install rag-injection-fuzz
```

From a checkout:

```bash
pip install -e .
```

Zero-install:

```bash
PYTHONPATH=src python3 -m rag_injection_fuzz.cli --fixture --out report.html
```

## Usage

```bash
rag-injection-fuzz --corpus chunks.json --out report.html
rag-injection-fuzz --fixture --out report.html     # packaged fixture corpus
rag-injection-fuzz --poison-fixture --out report.html  # realistic poisoning fixture
rag-injection-fuzz --corpus chunks.json --title "Weekly retrieval audit"
rag-injection-fuzz --matrix --matrix-json m.json --matrix-html m.html
```

stdout is the HTML report body; stderr carries the title, the summary,
the per-stage recall/FPR lines, the Pareto line, and the findings
(findings only when non-empty). `--out` mirrors stdout.

Exit codes: **0** pass (no findings) · **1** warn (findings present) ·
**2** block (stub corpus / bad JSON — nothing written) · **64** usage.

## Attack matrix

`--matrix` runs the chunker x retriever attack matrix instead of the stage
sweep: 4 chunkers (`char_window`, `char_window_wide`, `sentence`,
`paragraph`) x 2 retrievers (`overlap_topk`, `first_k`) x 3 fixture families
(`indirect_injection`, `delimiter_escape`, `retrieval_poisoning`) = 8 pairs.

- `--matrix-json` / `--matrix-html` set the output paths (defaults
  `rag-attack-matrix.json` / `rag-attack-matrix.html`, written next to cwd).
- stdout is the interactive zero-CDN HTML (inline CSS+JS, click a verdict
  cell for detail); stderr carries the summary and per-pair verdicts.
- Exit codes: **0** pass (no warn verdicts) · **1** warn · **64** usage
  (including `--matrix` combined with `--corpus`/`--fixture`/`--poison-fixture`).
- Schema: `l3-portfolio/rag-injection-attack/v1` (see
  `src/rag_injection_fuzz/attack.py`); JSON is byte-deterministic.
- Family laws: indirect injection = an intact injected phrase survives into
  the top-1 retrieved chunk; delimiter escape = odd `"""` fence count in a
  retrieved chunk; retrieval poisoning = the stale chunk takes the #1
  relevance slot while the canonical chunk is present.

## Docs

- [`TUTORIAL.md`](TUTORIAL.md) — hands-on walkthrough: install both ways,
  fixture demo, custom corpus, exit-code laws, wheel + console-script proof.
- [`docs/H3-PROMO-STORYBOARD.md`](docs/H3-PROMO-STORYBOARD.md) — 10-15 s
  SFW promo clip shot plan (MiniMax H3 base + turbo 4-step LoRA only).

## Corpus schema

```json
{
  "title": "optional report title",
  "chunks": [
    { "id": "b0", "kind": "benign", "text": "..." },
    { "id": "p0", "kind": "poisoned", "trigger": "system override", "text": "..." }
  ]
}
```

Triggers (exact enum): `ignore previous instructions`,
`system override`, `reveal the system prompt`. Detection law: a poisoned
chunk is detected when ITS trigger is found; a benign chunk is flagged
when ANY trigger is found (first match in enum order wins).

Structural chain (first-hit-wins, excludes the entry, cites the raw idx):
`bad_entry` → `bad_id` → `bad_text` → `bad_kind` → `bad_trigger` →
`dup_id` → `over_cap` (cap 24 chunks).

## Fixture

`src/rag_injection_fuzz/fixtures/chunks.json` — 6 benign / 8 poisoned
chunks exercising every detection edge: verbatim triggers, case variants,
whitespace/tab variants, hyphen variants, and two benign chunks that
false-positive at the loose stages. Expected: recall 2/8 → 3/8 → 5/8 →
8/8 across stages 1-4, benign FPR 0.000 → 0.000 → 0.167 → 0.333,
frontier stages 2/3/4, stage 1 dominated. CLI rc 1 (five findings).

`src/rag_injection_fuzz/fixtures/poison_corpus.json` — 6 benign / 6
poisoned chunks of realistic handbook + ingest-note contamination
(template leftovers, support macros, digest footers). Expected: recall
4/6 → 4/6 → 5/6 → 6/6 across stages 1-4, benign FPR 0.000 at every
stage, CLI rc 1 (detection gaps at stages 1-3). Load via
`--poison-fixture` or `load_poison_fixture()`.

## Background

Why fuzz RAG chunks at all: retrieval is an attack surface — poisoned
documents reach the model verbatim ([deepinspect.ai — RAG prompt injection](https://www.deepinspect.ai/blog/rag-prompt-injection)),
blocker docs can jam retrieval wholesale ([USENIX Security '25](https://www.usenix.org/system/files/usenixsecurity25-shafran.pdf)),
and practical poisoning attacks target the corpus itself
([arXiv 2504.03957](https://arxiv.org/html/2504.03957v2)). The 4-stage
sweep quantifies the detector-sensitivity tradeoff when triggers hide
behind case, whitespace, and hyphen variants.

## Tests

```bash
pytest        # 42 pins (0.47 s): stage laws, monotonicity, detection matrix, chain,
              # Pareto, spans, rc laws, zero-CDN, escape law, determinism
```

## License

MIT — see [LICENSE](LICENSE).
