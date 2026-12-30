# W198 — portfolio figure-caption placement / clarity / length audit

Generated 2026-12-26T01:27:22Z · `scripts/check_figcaption_bounds.py` · offline stdlib-only · rc law 0/1/2/3 + SFW fail-closed

## Axes

|axis|laws|live result|
|---|---|---|
|placement (content model)|F1 parent, F2 multiplicity, F3 first-or-last, F4 empty|**0 breaches across 287 figures**|
|clarity|C1 glued element boundary, C2 in-page duplicate|**55 C1 errors** across 15 pages|
|length (editorial bounds)|L1 over `--max-chars 300`, L2 under `--min-chars 20`|5 L1 errors, 0 L2|
|unnamed figure|A1|1 advisory|

## Live census

140 html files · 287 `<figure>` · 286 `<figcaption>` · caption length min 44 / p50 99 / p90 165 / max 495 chars

**The bounds are ours, not the spec's.** No HTML or accessibility standard fixes a caption length; 300/20 are chosen against the distribution above and are both flags. Placement and glued-word laws are the defensible half: the content model allows at most one `<figcaption>` as the first or last child of `<figure>`, and `textContent` is what assistive tech announces.

## C1 — the live defect

- `index.html` — 24 glued boundaries
- `architecture-map.html` — 18 glued boundaries
- `agent-zombie-trace-walkthrough.html` — 1 glued boundaries
- `coordinate-ruler-perceptual-gate.html` — 1 glued boundaries
- `cua-ruler-bench-walkthrough.html` — 1 glued boundaries
- `h3-video-eval-walkthrough.html` — 1 glued boundaries

Worst instance: `site/index.html` (24) and `site/architecture-map.html` (18) build captions as `<a>slug</a><span>meta</span><button>Play in the diagram player</button>` with no whitespace between elements, so the accessible name runs `agent-zombie-trace-hook-12s12s · 1280x720 · 235 KiB clip, 31 KiB posterPlay in the diagram player`. `site/agent-zombie-trace-walkthrough.html:109` is the same shape in the case-study template.

## L1 — over the ceiling

- `case-studies/qwen4-3toad-mtp-cache-agent914.html:139` — 475 chars
- `case-studies/qwen4-3toad-mtp-cache-agent914.html:255` — 426 chars
- `case-studies/qwen4-3toad-mtp-cache-agent914.html:330` — 495 chars
- `case-studies/rdna4-moe-speculative-inference-failover.html:193` — 348 chars
- `case-studies/zero-flicker-viseme-motion-graph-avatar.html:210` — 328 chars

## Verification

- 5 pins pass in 0.66s; 25 pass with W129 img-alt, W197 srcset-sizes, srcset-coverage, W128 svg-viewbox (0.78s)
- ruff clean on both files
- `--json-out`/`--md-out` byte-equal across runs
- SFW scan on page path AND caption text aborts with rc 3 before any artifact is written
- `--max-chars 500 --min-chars 0` → `{A1: 1, C1: 55}`: length findings are flag-driven
- pin 5 asserts the live corpus has **zero** F1/F2/F3/F4 breaches

## Locks

0 git push · 0 external jobs · $0.00 · `site/page.html` untouched · tmp_path fixtures only · no clone/worktree/archive · no protected-archive writes · SFW vocabulary imported from `check_srcset_width_audit.py` (no third copy)
