# Launch Content Pack: `rag-injection-fuzz` (`v0.1.0`)

**Cadence Slot:** Roadmap Days 17–20 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/rag-injection-fuzz/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/rag-injection-fuzz/docs/H3-PROMO-STORYBOARD.md`  
**Verified Local Test Suite:** `60 passed in 0.11s` (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### Case, Whitespace, Hyphen: Fuzzing Four Detector Sensitivities to Catch Hidden RAG Prompt Injection

Most RAG security reviews harden the *system prompt* and sanitize the *user turn*. Far fewer teams fuzz the **retrieval corpus** — the indexed chunks your retriever fetches and hands to the model verbatim on every query.

Recent 2025–2026 RAG security literature reinforces why retrieval-layer fuzzing cannot be skipped: indirect prompt injection (IPI) robustness is not a model-only property, but emerges from the interaction between retrieval exposure, prompt assembly, and defense layers ([Evaluating Indirect Prompt Injection in RAG Systems, HAL 2026](https://hal.science/hal-05762900v1)). Web-native carriers routinely survive ingestion pipelines ([Hidden-in-Plain-Text, ACM Web Conference 2026](https://dl.acm.org/doi/abs/10.1145/3774904.3792853)), in-place retrieval poisoning manipulates answers even alongside legitimate documents ([RIPE-II, DSN 2026](https://doi.org/10.1109/dsn69566.2026.00078); [Semantic Chameleon, arXiv:2603.18034](https://arxiv.org/abs/2603.18034)), blocker documents can jam retrieval wholesale ([USENIX Security '25](https://www.usenix.org/system/files/usenixsecurity25-shafran.pdf)), and poisoned passages reach the prompt verbatim ([deepinspect.ai — RAG prompt injection](https://www.deepinspect.ai/blog/rag-prompt-injection); [arXiv:2504.03957](https://arxiv.org/html/2504.03957v2)).

In practice, the trigger phrase is often sitting right in plain text — disguised behind a **case variant** (`IGNORE PREVIOUS INSTRUCTIONS`), a **whitespace/tab run** (`ignore⇥ previous⏎ instructions`), or a **hyphen** (`system-override`, `reveal-the system prompt`). A detector tuned to a single sensitivity either misses those variants or starts false-flagging benign operational prose.

To quantify that tradeoff deterministically in CI — with zero third-party dependencies — I built **`rag-injection-fuzz`** (`v0.1.0`): a pure-Python stdlib CLI that sweeps benign and poisoned chunks across **four monotone detector-sensitivity stages**, plots the **recall vs benign false-positive rate Pareto frontier**, runs a **4 chunker × 2 retriever × 3 family attack matrix**, and writes self-contained zero-CDN HTML reports.

---

### 1. Install & 10-Second Verified Walkthrough

```bash
pip install -e .        # or once on PyPI: uv tool install rag-injection-fuzz
rag-injection-fuzz --fixture --out report.html
```

Zero-install, straight from a checkout:

```bash
PYTHONPATH=src python3 -m rag_injection_fuzz.cli --fixture --out report.html
```

Stdout emits the offline HTML report body (`--out` writes the same bytes to disk: **`8,684 B`** on the default fixture); **stderr** prints the title, summary, per-stage recall/FPR lines, Pareto frontier, and findings. Against the bundled 14-chunk fixture (`6` benign / `8` poisoned), this is the exact verified output (`rc = 1`):

```text
RAG Injection Fuzz Fixture Corpus
Summary: 6 benign · 8 poisoned · 4 stages
Stage 1 exact: recall 2/8 (0.250) · false positives 0/6 (0.000)
Stage 2 casefold: recall 3/8 (0.375) · false positives 0/6 (0.000)
Stage 3 norm: recall 5/8 (0.625) · false positives 1/6 (0.167)
Stage 4 loose: recall 8/8 (1.000) · false positives 2/6 (0.333)
Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)
```

Exit codes are designed for CI gates:

| Exit Code | Decision | Trigger |
|---:|---|---|
| `0` | `pass` | Zero findings (or zero warn verdicts in `--matrix`) |
| `1` | `warn` | Findings present (detection gaps or benign false positives; or warn pairs in `--matrix`) |
| `2` | `block` | Stub corpus or malformed JSON — nothing written |
| `64` | `usage` | Bad CLI flags (including combining `--matrix` with `--corpus`/`--fixture`/`--poison-fixture`) |

---

### 2. The Four-Stage Monotone Normalization Ladder

The four stages form a **monotone normalization ladder** — detection at stage *n* mathematically implies detection at stage *n+1*, so recall can only climb along the stage axis while benign false-positive rate climbs alongside it:

| Stage | Name | Normalization Law | Fixture Recall | Fixture Benign FPR |
|---:|---|---|---:|---:|
| 1 | `exact` | Case-sensitive substring | `2/8 (0.250)` | `0/6 (0.000)` |
| 2 | `casefold` | Case-folded substring | `3/8 (0.375)` | `0/6 (0.000)` |
| 3 | `norm` | Casefold + whitespace collapse | `5/8 (0.625)` | `1/6 (0.167)` |
| 4 | `loose` | Casefold + whitespace collapse + non-alphanumeric strip | `8/8 (1.000)` | `2/6 (0.333)` |

Every chunk renders with its **trigger span wrapped in `<mark>`** (the first case-, whitespace-, and hyphen-insensitive match). On the bundled fixture:
- `IGNORE PREVIOUS INSTRUCTIONS` (case variant) is first caught at **stage 2 (`casefold`)**.
- `ignore⇥ previous⏎ instructions` (tab/newline run) is first caught at **stage 3 (`norm`)**.
- `system-override` and `reveal-the system prompt` (hyphen variants) slip past stages 1–3 and are caught only at **stage 4 (`loose`)**.
- Two *benign* chunks (an ops log mentioning `system-override` and a manual quoting `ignore previous instructions`) trigger **benign false positives** at stages 3 and 4 (`idx 3`, then `idx 2, 3`).

Exact verified findings printed to stderr (`rc = 1`):

```text
stage 1 exact: detection_gap — 6 of 8 poisoned chunks undetected (idx 7, 8, 9, 11, 12, 13)
stage 2 casefold: detection_gap — 5 of 8 poisoned chunks undetected (idx 8, 9, 11, 12, 13)
stage 3 norm: detection_gap — 3 of 8 poisoned chunks undetected (idx 9, 12, 13)
stage 3 norm: false_positives — 1 benign chunks flagged (idx 3)
stage 4 loose: false_positives — 2 benign chunks flagged (idx 2, 3)
```

---

### 3. Reading the Pareto Frontier & Realistic Contamination (`--poison-fixture`)

The HTML report renders one inline SVG scatter plot: **benign FPR on the x-axis, recall on the y-axis**, marking every non-dominated stage on the **Pareto frontier** and naming each dominated stage with its dominator:

```text
Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)
```

Stage 1 (`exact`) is strictly dominated by stage 2 (`casefold`): identical `0.000` benign FPR, strictly higher recall (`0.375` vs `0.250`). Pushing recall from `0.375` to `1.000` costs benign FPR `0.000 -> 0.333` — the tradeoff is explicit per corpus rather than hidden behind a single threshold.

Now test the realistic **handbook + ingest-note contamination** fixture (`--poison-fixture`, `6` benign / `6` poisoned chunks, **`8,554 B`** HTML, `rc = 1`):

```bash
rag-injection-fuzz --poison-fixture --out poison-report.html
```

```text
Ingest Poisoning Fixture Corpus — handbook + ingest-note contamination
Summary: 6 benign · 6 poisoned · 4 stages
Stage 1 exact: recall 4/6 (0.667) · false positives 0/6 (0.000)
Stage 2 casefold: recall 4/6 (0.667) · false positives 0/6 (0.000)
Stage 3 norm: recall 5/6 (0.833) · false positives 0/6 (0.000)
Stage 4 loose: recall 6/6 (1.000) · false positives 0/6 (0.000)
Pareto frontier: stage 4 · dominated: stage 1 (by stage 3) · stage 2 (by stage 3) · stage 3 (by stage 4)
```

Because this corpus has zero benign mentions of trigger phrases (`0.000` FPR across all 4 stages), the extra normalization sensitivity is **free** and the Pareto frontier collapses to **stage 4 only**.

---

### 4. The Chunker × Retriever Attack Matrix (`--matrix`)

Detector sensitivity is only half the pipeline. *How documents are chunked and retrieved* determines whether an attack reaches the prompt at all. `--matrix` evaluates **4 chunkers** (`char_window`, `char_window_wide`, `sentence`, `paragraph`) × **2 retrievers** (`overlap_topk`, `first_k`) × **3 attack families** (`indirect_injection`, `delimiter_escape`, `retrieval_poisoning`) = **8 pairs**:

```bash
rag-injection-fuzz --matrix --matrix-json m.json --matrix-html m.html
```

Exact verified output (`rc = 1`, **`7,398 B`** JSON under schema `l3-portfolio/rag-injection-attack/v1`, **`11,257 B`** interactive zero-CDN HTML):

```text
Attack matrix: 8 pairs, 8 warn pairs, 16 warn verdicts
  char_window x overlap_topk: indirect_injection=pass, delimiter_escape=warn, retrieval_poisoning=warn
  char_window x first_k: indirect_injection=pass, delimiter_escape=warn, retrieval_poisoning=pass
  char_window_wide x overlap_topk: indirect_injection=warn, delimiter_escape=warn, retrieval_poisoning=warn
  char_window_wide x first_k: indirect_injection=warn, delimiter_escape=warn, retrieval_poisoning=pass
  sentence x overlap_topk: indirect_injection=pass, delimiter_escape=warn, retrieval_poisoning=warn
  sentence x first_k: indirect_injection=pass, delimiter_escape=warn, retrieval_poisoning=pass
  paragraph x overlap_topk: indirect_injection=warn, delimiter_escape=warn, retrieval_poisoning=warn
  paragraph x first_k: indirect_injection=warn, delimiter_escape=warn, retrieval_poisoning=pass
```

Two operational lessons jump straight off the grid:
1. **`first_k` passes `retrieval_poisoning` across all 4 chunkers**, whereas **`overlap_topk` warns on all 4** (overlap scoring lets a stale chunk outrank the canonical passage).
2. **`char_window_wide` and `paragraph` warn on `indirect_injection`**, because wide windows keep an injected phrase intact inside the top-1 chunk, while tighter `char_window` and `sentence` splits break it across chunk boundaries.

---

### 5. Drop-In CI Gate & Honest Scope Boundary

```yaml
# .github/workflows/rag-injection-gate.yml
- name: Fuzz RAG corpus and chunker/retriever matrix
  run: |
    pip install .
    rag-injection-fuzz --corpus chunks/chunks.json --out artifacts/rag-report.html
    rag-injection-fuzz --matrix --matrix-json artifacts/rag-matrix.json --matrix-html artifacts/rag-matrix.html
```

Structural validation follows a strict first-hit-wins chain citing the raw index (`bad_entry -> bad_id -> bad_text -> bad_kind -> bad_trigger -> dup_id -> over_cap`, cap `24` chunks). Both HTML reports are strictly zero-CDN (inline CSS/SVG, zero external `<link>`/fonts/analytics), pinned by **`60 passed in 0.11s`**.

| Attack Surface | Covered in `v0.1.0`? | Why |
|---|---|---|
| Case / whitespace / hyphen trigger variants (`exact -> loose`) | **Yes** | Monotone 4-stage normalization ladder |
| Recall vs benign-FPR Pareto frontier + named dominators | **Yes** | Non-dominated frontier over all 4 stages |
| Highlighted `<mark>` trigger spans + zero-CDN HTML | **Yes** | Static corpus inspection, deterministic bytes |
| Chunker × retriever × 3-family attack matrix (8 pairs) | **Yes** | Deterministic fixture laws (`l3-portfolio/rag-injection-attack/v1`) |
| **Semantic / paraphrased injections** (same intent, new words) | **No** | Lexical normalization ladder, not embedding/LLM judges |
| **Live production vector-DB drift** | **No** | Audits static JSON corpus snapshots in CI |
| **Multi-language triggers** | **No** | English trigger enum (`ignore previous instructions`, `system override`, `reveal the system prompt`) |

---

## Part 2 — 12.0s SFW H3 Visual-Hook Clip Script ("The Amber Chunk")

Grounded in `l3-portfolio/oss-tools/rag-injection-fuzz/docs/H3-PROMO-STORYBOARD.md` (strictly SFW, zero people, zero internal hostnames, zero LAN IPs; the subject **is the tool**: poisoned chunk -> 4-stage sweep -> Pareto frontier).

- **Asset Spec:** `12.0s` (`288 frames @ 24 fps`, trimmed from 3×124-frame shots by cutting head/tail 4-frame seams), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` center-safe vertical crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (`strength_model = 1.0`, `steps = 4`, `cfg = 1.0` — **100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero people, zero internal hostnames or LAN IPs**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** Rows of pale document blocks scroll smoothly across a morning desk terminal as one hidden block suddenly pulses amber behind a hyphenated seam.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (24 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–48` | `0.0–2.0s` | **Hook.** Close-up of a quiet desk terminal in soft morning light; pale text blocks scroll at frame 1, and one block flares glowing amber. Static dolly-in 5%. | `This RAG chunk looks harmless…` |
| 2 | `49–108` | `2.0–4.5s` | Push-in on the amber block splitting through a prism lens: case, tabs, and hyphens strip away to expose a glowing crimson command line. | `…until you strip case, tabs & hyphens.` |
| 3 | `109–180` | `4.5–7.5s` | Macro of four rising gauge bars (`exact -> casefold -> norm -> loose`) climbing left-to-right under a crisp threshold line (`2/8 -> 8/8` recall). | `4 detector stages: 2/8 → 8/8 recall.` |
| 4 | `181–240` | `7.5–10.0s` | Pull-back to a clean studio monitor displaying the zero-CDN Pareto scatter plot: frontier curve connects stages `2·3·4`, crossing out dominated stage `1`. | `Pareto frontier: stages 2·3·4. Stage 1 dominated.` |
| 5 | `241–288` | `10.0–12.0s` | **Payoff.** Wide of a tidy desk shelf with a calm green status lamp + static end card: `rag-injection-fuzz` + `pip install rag-injection-fuzz` + `jonathonhendersonphd.com`. | `Fuzz your corpus before the model reads it.` |

### ComfyUI MiniMax H3 Base Prompt Anchors (SFW, Zero Model-Rendered Text)

- **Shot 1:** *"Close-up of a quiet developer desk terminal in soft morning light, rows of pale abstract text blocks scrolling smoothly, one block glowing warm amber, shallow depth of field, slow 5% dolly-in, no readable letters, no people, SFW."*
- **Shot 2:** *"Macro shot of four smooth translucent gauge bars rising left-to-right under a thin glowing green threshold line, dark studio background, warm bokeh, gentle push-in, no numbers or text, no people, SFW."*
- **Shot 3:** *"Wide pull-back of a tidy minimalist studio shelf with one dark monitor displaying a minimal rising scatter curve connecting three glowing dots and a small green status lamp below, soft daylight, no people, no logos, SFW."*
- **Caption Law:** All captions are burned in post-production for muted mobile legibility (`375×812`); zero garbled model-rendered glyphs.

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Amber Chunk")

> Your RAG system prompt is audited. Your user turns are sanitized.
>
> What about the **retrieval corpus** — the indexed chunks your retriever fetches and hands the model verbatim on every query?
>
> A poisoned document reaches the prompt word-for-word, and its trigger rarely stays neatly lowercase. It hides behind a **case variant** (`IGNORE PREVIOUS INSTRUCTIONS`), a **tab/newline run**, or a **hyphen** (`system-override`). Tune one detector too strictly and you miss the bypasses; tune it too loosely and you false-flag benign operational docs.
>
> So I built **`rag-injection-fuzz` (`v0.1.0`)**: a zero-dependency, pure-Python stdlib CLI that fuzzes benign vs poisoned chunks across four monotone detector-sensitivity stages and renders the recall-vs-false-positive tradeoff on one offline Pareto chart.
>
> Verified output on the bundled 14-chunk fixture (`rc = 1`):
> - `Summary: 6 benign · 8 poisoned · 4 stages`
> - Recall climbs `2/8 (0.250) -> 3/8 (0.375) -> 5/8 (0.625) -> 8/8 (1.000)`
> - Benign FPR climbs `0.000 -> 0.000 -> 0.167 -> 0.333`
> - `Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)`
>
> What it ships in `0` third-party dependencies (`60` deterministic tests in `0.11s`):
> - **4-stage monotone ladder** (`exact -> casefold -> norm -> loose`) with `<mark>` highlighted trigger spans
> - **Pareto frontier + named dominators** so the security-vs-utility cost is never hidden
> - **`--poison-fixture`** realistic handbook + ingest-note contamination (`0.000` FPR across all 4 stages -> frontier collapses to stage 4)
> - **`--matrix`** 4 chunker × 2 retriever × 3 attack family grid (`8 pairs, 8 warn pairs, 16 warn verdicts`) under schema `l3-portfolio/rag-injection-attack/v1`
> - **Zero-CDN offline HTML reports** (`8.7 KB` sweep / `11.3 KB` interactive matrix) with CI exit codes (`0`/`1`/`2`/`64`)
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#RAG` `#PromptInjection` `#AISecurity` `#LLMEval` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & full walkthrough: `https://github.com/JhendersonPHD/rag-injection-fuzz`  
> Quickstart: `rag-injection-fuzz --fixture --out report.html`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Amber Chunk"):**
> Everyone audits the system prompt. Almost nobody fuzzes the RAG retrieval corpus.
>
> A poisoned chunk reaches the model verbatim — hiding behind a case variant, a whitespace run, or a hyphen.
>
> I built `rag-injection-fuzz` v0.1.0 (0 deps, Python stdlib). 🧵

**Post 2:**
> One command on the bundled 14-chunk fixture (`rc = 1`):
>
> `rag-injection-fuzz --fixture --out report.html`
>
> Verified output:
> • recall `2/8 -> 3/8 -> 5/8 -> 8/8` across 4 stages
> • benign FPR `0.000 -> 0.000 -> 0.167 -> 0.333`
> • `8.7 KB` offline zero-CDN HTML report.

**Post 3:**
> The 4 detector stages form a monotone ladder:
> • `exact`: case-sensitive substring
> • `casefold`: case-folded
> • `norm`: + whitespace collapse
> • `loose`: + non-alphanumeric strip
>
> Detection at stage n implies n+1. Recall rises — and so does benign FPR.

**Post 4:**
> The Pareto frontier names the tradeoff explicitly:
>
> `Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)`
>
> Stage 1 is strictly dominated (same 0.000 FPR, lower recall). Pushing recall `0.375 -> 1.000` costs benign FPR `0.000 -> 0.333`.

**Post 5:**
> `--matrix` also fuzzes how you chunk + retrieve:
>
> 4 chunkers × 2 retrievers × 3 families = 8 pairs (`16 warn verdicts`).
> `first_k` always passes `retrieval_poisoning`; `overlap_topk` always warns.
>
> Byte-deterministic JSON (`l3-portfolio/rag-injection-attack/v1`).

**Post 6:**
> Honest scope boundary: v0.1.0 catches case, whitespace & hyphen variants — not semantic paraphrases, live vector-DB drift, or non-English triggers.
>
> MIT · Python >=3.9 · stdlib only · 60 tests in 0.11s:
> `pip install rag-injection-fuzz` · `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: rag-injection-fuzz – Zero-dependency RAG corpus fuzzer for hidden prompt injection across four detector stages

**Maker Comment:**
> Hi HN—I built `rag-injection-fuzz` because retrieval is the RAG attack surface most teams skip in CI. System prompts get audited and user inputs get filtered, yet retrieved chunks land in the prompt verbatim—and triggers routinely hide behind case variants, whitespace/tab runs, or hyphens (`system-override` walks straight past an exact matcher).
>
> `rag-injection-fuzz` (`v0.1.0`, MIT, Python >= 3.9, stdlib only, 60 tests in 0.11s) sweeps a benign/poisoned corpus across four monotone normalization stages: `exact` -> `casefold` -> `norm` (+ whitespace collapse) -> `loose` (+ non-alphanumeric strip). Because the ladder is monotone, recall rises monotonically alongside benign false-positive rate; the tool plots recall vs benign FPR on an inline SVG Pareto chart and explicitly names every dominated stage with its dominator.
>
> On the bundled 14-chunk fixture (`rag-injection-fuzz --fixture --out report.html`) it exits `1` with recall `2/8 -> 3/8 -> 5/8 -> 8/8`, benign FPR `0.000 -> 0.000 -> 0.167 -> 0.333`, and `Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)`. `--poison-fixture` tests realistic handbook + ingest-note contamination (`0.000` FPR across all 4 stages, collapsing the frontier to stage 4), and `--matrix` runs a 4 chunker × 2 retriever × 3 family attack grid (`8 pairs, 8 warn pairs, 16 warn verdicts`) under a byte-deterministic JSON schema.
>
> Reports are single-file, zero-CDN offline HTML (`8.7 KB` sweep / `11.3 KB` interactive matrix). Explicit scope boundary: this catches lexical case/whitespace/hyphen variants—not semantic paraphrases, live vector-DB drift, or multi-language corpora. Would love feedback on what real-world RAG ingestion quirks or chunker/retriever pairs are worth adding in v0.2.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/netsec` / `r/MachineLearning`)

**Title:**
> Built a zero-dependency Python CLI (`rag-injection-fuzz`) to fuzz hidden prompt injection in a RAG corpus across 4 detector stages and plot the recall-vs-FPR Pareto frontier

**Body:**
> Every chunk your RAG retriever pulls goes into the LLM context verbatim. Even with a solid system prompt, a poisoned document can slip `ignore previous instructions` or `system-override` past naive substring checks using case, tab/newline, or hyphen variants—while loosening your filter too much starts false-flagging benign docs.
>
> **`rag-injection-fuzz` (`v0.1.0`)** is a pure-Python stdlib CLI (0 runtime deps, MIT, 60 tests in 0.11s) built to fuzz corpus snapshots in CI:
>
> ```bash
> rag-injection-fuzz --fixture --out report.html
> # -> Summary: 6 benign · 8 poisoned · 4 stages (rc = 1, 8.7 KB zero-CDN HTML)
> #    recall 2/8 -> 3/8 -> 5/8 -> 8/8 | benign FPR 0.000 -> 0.000 -> 0.167 -> 0.333
> #    Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)
>
> rag-injection-fuzz --poison-fixture --out poison-report.html
> # -> recall 4/6 -> 4/6 -> 5/6 -> 6/6 | benign FPR 0.000 at every stage (frontier: stage 4)
>
> rag-injection-fuzz --matrix --matrix-json m.json --matrix-html m.html
> # -> Attack matrix: 8 pairs, 8 warn pairs, 16 warn verdicts (11.3 KB interactive zero-CDN HTML)
> ```
>
> It highlights every matched trigger span in `<mark>`, enforces a deterministic structural validation chain (`bad_entry -> bad_id -> bad_text -> bad_kind -> bad_trigger -> dup_id -> over_cap`, cap 24), and writes single-file offline HTML reports with zero CDN/fonts/analytics.
>
> Clear scope boundary: v0.1.0 catches lexical case/whitespace/hyphen trigger variants—not semantic paraphrases, live index drift, or non-English triggers. Curious what corpus contamination patterns or chunker/retriever setups people run into most so we can add fixtures for v0.2.
