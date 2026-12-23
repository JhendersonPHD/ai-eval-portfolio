# Launch Content Pack: `cua-ruler-bench` (`v0.1.0`)

**Cadence Slot:** Roadmap Days 13–16 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/cua-ruler-bench/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/cua-ruler-bench/docs/H3-PROMO-STORYBOARD.md`  
**Verified Local Test Suite:** `51 passed in 0.05s` (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### Same 66.67% Hit Rate, 8.4× Worse Misses: Scoring Set-of-Marks vs Coordinate Grounding in Computer-Use Agents

Every computer-use agent (CUA) eventually hits the same wall: **GUI grounding**. Whether an agent uses **Set-of-Marks** label overlays (Cheng et al., `https://arxiv.org/abs/2310.11441`) or direct **pixel-coordinate grounding** (SeeClick, `https://arxiv.org/abs/2401.10935`), recent high-resolution benchmarks—including **ScreenSpot-Pro** (`https://arxiv.org/abs/2504.07981`), **HyMobileAgent** (`https://arxiv.org/html/2607.14548v1`), and **ScreenHaystack** (`https://arxiv.org/html/2609.32036v1`)—show that raw pass/fail click rate hides *how badly* an agent missed and *where* blind zones cluster on screen.

A binary hit rate treats a `6 px` near-miss on a cramped menu button identically to a hallucinated click `477 px` off-screen outside the `1280×800` viewport.

To score **Set-of-Marks (`som`)** and **coordinate-ruler (`ruler`)** strategies head-to-head on the exact same UI targets under one strict Euclidean margin law—and render a self-contained click-miss heatmap that opens offline from a USB stick—I built **`cua-ruler-bench`** (`v0.1.0`): a zero-dependency, pure-Python stdlib CLI with deterministic `Decimal` math, CI exit codes (`0`/`1`/`2`/`64`), and zero-CDN HTML + JSON output.

---

### 1. Install & 10-Second Verified Walkthrough

```bash
pip install -e .        # or once on PyPI: uv tool install cua-ruler-bench
cua-ruler-bench --version
cua-ruler-bench --fixture --out report.html --json-out summary.json
```

Running on the bundled 12-trial, 6-element synthetic checkout session (`checkout-page-demo`, `1280×800` viewport, shuffled input order) prints this exact verified banner and exits with **`rc = 2`** (`block`):

```text
BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
```

Now tighten tolerance to exact bounding-box edges (`--tolerance 0`):

```text
BLOCK: checkout-page-demo | 7/12 hits (58.33%) | som 66.67% (4/6) ruler 50.00% (3/6) | tolerance 0px
```

Or tune CI thresholds (`--pass-threshold 65 --warn-threshold 50`) to observe the green gate (`rc = 0`):

```text
PASS: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
```

Exit codes are built for CI regression gates: `0` = `PASS` (`>= 90%` default), `1` = `WARN` (`>= 70%` default), `2` = `BLOCK` (`< 70%`), `64` = strict schema/usage error.

---

### 2. Why Headline Hit Rate Lies (Verified `summary.json`)

At the default `10 px` tolerance (`9,920 B` zero-CDN HTML, `3,613 B` JSON), **both strategies tie at `66.67% (4/6)`**. Look at the miss-margin table underneath that tie:

| Strategy | Hits / Trials | Hit Rate (`10px`) | Hit Rate (`0px`) | Mean Miss Margin | Median Miss Margin | Worst Miss Margin |
|---|---:|---:|---:|---:|---:|---:|
| **`som`** (Set-of-Marks) | `4 / 6` | `66.67%` | **`66.67%`** | **`56.00 px`** | `56.00 px` | `56.00 px` |
| **`ruler`** (Coordinate clicks) | `4 / 6` | `66.67%` | **`50.00%`** | **`470.94 px`** | `470.94 px` | **`477.07 px`** |

Inspecting the individual misses explains the **8.4× failure-severity gap**:

| Trial | Strategy | Target (`Mark`) | Prediction | Margin | What Happened |
|---|---|---|---|---:|---|
| `t-rul-04` | `ruler` | `el-menu` (`B`) | `(222, 128)` | `6.0 px` | **Near-miss**: passes at `10 px` tolerance, fails at `0 px` |
| `t-som-05` | `som` | `el-price` (`D`) | `"C"` | `56.0 px` | Picked adjacent element `el-cart` (`C`) — bounded local confusion |
| `t-som-06` | `som` | `el-skip` (`F`) | `"b"` | `null` (*orphan*) | Case-sensitive mark law: lowercase `"b"` is an **orphan miss** (excluded from distance stats) |
| `t-rul-05` | `ruler` | `el-price` (`D`) | `(1400, 300)` | **`477.07 px`** | Hallucinated click **off-screen** past the `1280 px` viewport edge |
| `t-rul-06` | `ruler` | `el-skip` (`F`) | `(400, 400)` | **`464.80 px`** | Center-of-screen fallback click nowhere near target |

---

### 3. Strict Session Contract & Deterministic Laws

```json
{
  "suite": "checkout-page-demo",
  "viewport": { "width": 1280, "height": 800 },
  "elements": [
    { "id": "el-cart", "mark": "C", "label": "Add to cart", "bbox": [880, 620, 240, 48] }
  ],
  "trials": [
    { "trial_id": "t-som-02", "strategy": "som", "target": "el-cart", "prediction": "C" },
    { "trial_id": "t-rul-01", "strategy": "ruler", "target": "el-cart", "prediction": [900, 630] }
  ]
}
```

Key scoring laws pinned by the 51-test suite:
- **Euclidean bbox margin:** `0` when inside the bbox; shortest Euclidean distance from `(x, y)` to the bbox boundary when outside. Hit iff `margin <= tolerance` (inclusive).
- **Strict schema hygiene (`rc = 64`):** Globally unique element `id` and case-sensitive `mark`; `[x, y, w, h]` integers with `x, y >= 0`, `w, h > 0` (booleans rejected); `som` requires string mark, `ruler` requires `[x, y]` coordinates.
- **Byte-identical determinism:** Elements sort by `id`, trials sort by `(strategy, trial_id)`, rates use `Decimal` `ROUND_HALF_UP` to `0.01`, and zero timestamps appear in HTML/JSON — permuting input JSON produces byte-for-byte identical files.

---

### 4. Zero-CDN Offline Heatmap & Drop-In CI Gate

```bash
cat artifacts/cua_session.json \
  | cua-ruler-bench - \
      --tolerance 10 \
      --pass-threshold 85 \
      --warn-threshold 70 \
      --out artifacts/cua-heatmap.html \
      --json-out artifacts/cua-summary.json
```

`--out report.html` writes ONE `9.9 KB` self-contained file (zero `<link>`, zero remote `src`/`href`, zero analytics) containing a **Set-of-Marks target overlay**, a **click-miss SVG heatmap** (miss dots colored green->red by margin relative to `4×` tolerance, dashed target boxes, miss vectors, off-screen clicks clamped for visual clarity), hit/miss filter chips, and the full sortable trial table.

---

## Part 2 — 10–15s SFW H3 Visual-Hook Clip Script ("No CDN. Just a File.")

- **Asset Spec:** `12.0s` (`288 frames @ 24 fps`, 3×96-frame `4.0 s` shots), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` vertical center-safe crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (`steps = 4`, fixed seeds — **100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero internal hostnames or LAN IPs**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** A matte USB stick clicks into a minimalist laptop port on a sunlit wooden desk—immediate tactile motion at frame 1 establishing the offline, zero-CDN story.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (24 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–48` | `0.0–2.0s` | **Hook.** Macro shot of a USB stick sliding into a laptop port on a warm sunlit wooden desk, shallow depth of field, static camera. | `Same 66.7% hit rate.` |
| 2 | `49–96` | `2.0–4.0s` | Laptop wakes up with Wi-Fi off; an offline HTML report opens instantly from disk. | `Zero CDN. Opens from a USB stick.` |
| 3 | `97–168` | `4.0–7.0s` | Slow push-in onto the screen: labeled Set-of-Marks boxes (`A–F`) glow cleanly while coordinate-ruler miss dots fan out green->red across the checkout layout (`56 px` vs `471 px` miss margin). | `SoM miss: 56 px. Ruler miss: 471 px.` |
| 4 | `169–228` | `7.0–9.5s` | Tolerance slider tightens `10 px -> 0 px`; near-miss dot flips from green hit to red miss (`66.7% -> 50.0%` on ruler). | `Tighten tolerance: ruler drops to 50%.` |
| 5 | `229–288` | `9.5–12.0s` | **Payoff.** Slow pull-back to laptop by sunlit window with a steaming ceramic mug + crisp end card: `cua-ruler-bench` + `pip install cua-ruler-bench` + `jonathonhendersonphd.com`. | `No CDN. No cloud. Just a file.` |

### ComfyUI MiniMax H3 Base Prompt Anchors (SFW, Zero Model-Rendered Text)

- **S1:** *"Macro shot of a USB stick being inserted into a laptop port on a wooden desk, warm morning window light, shallow depth of field, static camera, cozy minimal desk, soft shadows, no people, no text, SFW."*
- **S2:** *"Laptop screen lighting up, abstract heatmap dots appearing in a green-to-red gradient over a minimal UI wireframe outline, soft glow, slow push-in, no readable body text, calm palette, SFW."*
- **S3:** *"Slow pull-back reveal of a laptop on a wooden desk by a window, ceramic mug steaming faintly, morning light, calm minimal composition, static hold at the end, no people, no logos, SFW."*
- **Negative Prompt (Shared):** `people, faces, hands typing, dense paragraphs, tiny text, logos, watermarks, neon, nsfw, dark gloom, clutter, fast motion, camera shake`. All captions composited in post-production.

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "No CDN. Just a File.")

> Binary click accuracy hides how badly your computer-use agent missed.
>
> On the exact same 12-trial checkout benchmark, **Set-of-Marks (`som`)** and **pixel-coordinate grounding (`ruler`)** can tie at `66.67%` (`4/6` hits at `10 px` tolerance)—while hiding an **8.4× gap in failure severity**:
> - `som` mean miss margin: **`56.00 px`** (local neighboring button confusion)
> - `ruler` mean miss margin: **`470.94 px`** (worst miss **`477.07 px`**, clicking completely off-screen at `(1400, 300)` on a `1280×800` viewport)
>
> Tighten tolerance from `10 px` to `0 px` and `ruler` drops immediately to `50.00% (3/6)`, while `som` stays flat at `66.67%`.
>
> So I built **`cua-ruler-bench` (`v0.1.0`)**: a zero-dependency, pure-Python stdlib CLI that scores Set-of-Marks vs coordinate-ruler grounding under one deterministic Euclidean margin law and writes ONE `9.9 KB` offline HTML click-miss heatmap (zero CDN, zero fonts, zero analytics — opens straight from a USB stick).
>
> Verified output on the bundled demo fixture (`rc = 2`):
> `BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px`
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#ComputerUseAgents` `#GUIGrounding` `#MultimodalAI` `#AIEvaluation` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/cua-ruler-bench`  
> Quickstart: `cua-ruler-bench --fixture --out report.html`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "No CDN. Just a File."):**
> Binary click accuracy hides how badly a computer-use agent missed.
>
> Set-of-Marks & coordinate clicks can tie at `66.67%` hits while one misses by `56 px` and the other clicks `477 px` off-screen.
>
> I built `cua-ruler-bench` v0.1.0 (0 deps, stdlib) to score both. 🧵

**Post 2:**
> One command on the bundled 12-trial checkout fixture (`rc = 2`):
>
> `cua-ruler-bench --fixture --out report.html`
>
> Verified output:
> `BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px`

**Post 3:**
> Look under the `66.67%` tie in `summary.json`:
> • `som`: mean/worst miss margin = **`56.00 px`** (adjacent mark)
> • `ruler`: mean miss = **`470.94 px`**, worst = **`477.07 px`** (off-screen click `(1400, 300)` on `1280×800`)

**Post 4:**
> Tighten tolerance from `10px` -> `0px` (exact bbox edge):
>
> `BLOCK: checkout-page-demo | 7/12 hits (58.33%) | som 66.67% (4/6) ruler 50.00% (3/6) | tolerance 0px`
>
> `t-rul-04` landed `6.0 px` outside `el-menu`—invisible until you test boundary sensitivity.

**Post 5:**
> Strict scoring laws (51 tests in 0.05s):
> • Euclidean distance to target bbox (`0` inside; `margin <= tolerance` hits)
> • Case-sensitive marks (`"b"` != `"B"` -> **orphan** miss, excluded from margin stats)
> • Byte-identical output across shuffled JSON order

**Post 6:**
> Output: ONE `9.9 KB` zero-CDN HTML report (SoM overlay + green->red click-miss SVG heatmap + filter chips) that opens offline from a USB stick, plus `--json-out` for CI (`0/1/2/64`).
>
> MIT · Python >=3.9 · stdlib only: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: cua-ruler-bench – Compare Set-of-Marks vs pixel clicks with an offline miss heatmap

**Maker Comment:**
> Hi HN—I built `cua-ruler-bench` to stop arguing in the abstract about Set-of-Marks prompting vs raw pixel-coordinate grounding for computer-use agents and measure both head-to-head on the same UI targets.
>
> Binary hit rate alone hides failure severity: on the bundled 12-trial checkout fixture (`cua-ruler-bench --fixture --out report.html`), `som` and `ruler` tie at `66.67% (4/6)` under the default `10 px` tolerance (`rc = 2`), yet `som`'s mean miss margin is `56.00 px` (picking an adjacent button) while `ruler`'s mean miss margin is `470.94 px` (clicking off-screen at `(1400, 300)` on a `1280×800` viewport). Drop `--tolerance 0` and `ruler` falls to `50.00%` because a `6.0 px` near-miss flips from hit to miss.
>
> `cua-ruler-bench` (`v0.1.0`, MIT, Python >= 3.9, stdlib only, 51 deterministic tests) enforces strict session laws (unique case-sensitive marks, integer bboxes, Euclidean distance to target bbox, `Decimal` `ROUND_HALF_UP`, byte-identical output across input permutations) and writes a single `9.9 KB` zero-CDN HTML report with an inline SVG Set-of-Marks overlay and click-miss heatmap that opens offline from a USB stick.
>
> Curious what CUA evaluation harnesses (`inspect_ai`, OSWorld, ScreenSpot-Pro dumps) people use in CI—and whether normalized `[0..1]` coordinate ingestion alongside raw pixels should be the first v0.2 flag.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/MachineLearning` / `r/MLOps`)

**Title:**
> Built a zero-dependency Python CLI (`cua-ruler-bench`) to benchmark Set-of-Marks vs coordinate-ruler grounding for computer-use agents with a 9.9 KB offline click-miss heatmap

**Body:**
> If you evaluate GUI / computer-use agents (VLMs clicking UI buttons), a single hit-rate percentage hides whether misses are `6 px` off the edge of a tiny button or `470 px` off-screen.
>
> **`cua-ruler-bench` (`v0.1.0`)** is a pure-Python stdlib CLI (0 runtime deps, MIT, 51 tests in 0.05s) that scores Set-of-Marks (`som`) and pixel-coordinate (`ruler`) trials against the same UI bounding boxes and renders a single `9.9 KB` zero-CDN HTML heatmap + JSON summary.
>
> Verified 10-second demo on the bundled 12-trial fixture (`rc = 2`):
>
> ```bash
> cua-ruler-bench --fixture --out report.html --json-out summary.json
> # -> BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
>
> cua-ruler-bench --fixture --tolerance 0 --out report.html
> # -> BLOCK: checkout-page-demo | 7/12 hits (58.33%) | som 66.67% (4/6) ruler 50.00% (3/6) | tolerance 0px
> ```
>
> Even when both strategies tie at `66.67%` (`10 px` tolerance), the report exposes `som` missing by `56.00 px` vs `ruler` missing by `470.94 px` mean (`477.07 px` worst). Happy to hear what trace exporters (OSWorld, ScreenSpot-Pro, Playwright action logs) would make it easiest to plug into your eval runs.
