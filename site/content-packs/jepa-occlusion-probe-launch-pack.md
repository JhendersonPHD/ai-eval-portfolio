# Launch Content Pack: `jepa-occlusion-probe` (`v0.1.0`)

**Cadence Slot:** Roadmap Days 21–30 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/jepa-occlusion-probe/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/jepa-occlusion-probe/docs/H3-PROMO-STORYBOARD.md`  
**Verified Local Test Suite:** `46 passed in 0.05s` (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### Cosine Can Lie Under 80% Occlusion: Pairing Drift Curves with RankMe to Catch JEPA Representation Collapse

Joint-Embedding Predictive Architectures (JEPA / V-JEPA) predict masked targets in **latent representation space** instead of reconstructing raw pixels — avoiding brittle pixel-level tracking failures when an object passes behind an occluder, frames drop, or sensors blink out ([Latent Video Prediction Learns Better World Models, arXiv:2605.15618v1](https://arxiv.org/html/2605.15618v1), Section 7: *"What happens when frames are occluded or missing?"*).

Yet evaluating a JEPA or world-model encoder under occlusion has a subtle trap: **cosine similarity alone can lie.** A representation encoder can post a flattering `cos@80 = 0.92` (`drift = 0.08`) under 80% occlusion simply by **collapsing its embeddings onto a single constant direction** — a pathology actively studied across 2026 JEPA anti-collapse work ([λ-JEPA, arXiv:2609.35288](https://arxiv.org/html/2609.35288); [AVL-JEPA, arXiv:2610.03587](https://arxiv.org/abs/2610.03587); [CF-JEPA, arXiv:2610.00727](https://arxiv.org/html/2610.00727)).

To catch both directional drift **and** spectral collapse in one deterministic, zero-dependency offline CI gate, I built **`jepa-occlusion-probe`** (`v0.1.0`): a pure-Python stdlib CLI that sweeps `0–80%` occlusion probes, computes `Decimal`-quantized cosine drift (`1 - cosine`) alongside **RankMe effective rank** (Garrido et al., ICML 2023, [PMLR v202](https://proceedings.mlr.press/v202/garrido23a), `arXiv:2303.07276`), enforces a strict `PASS / WARN / BLOCK` ladder (`0 / 1 / 2 / 64`), and writes a **`9.6 KB` zero-CDN offline HTML report** plus a diffable **`3.5 KB` JSON summary**.

---

### 1. Install & 10-Second Verified Walkthrough

```bash
pip install -e .        # or once on PyPI: uv tool install jepa-occlusion-probe
jepa-occlusion-probe --version
jepa-occlusion-probe --fixture --out report.html --json-out summary.json
```

Zero-install, straight from a checkout:

```bash
PYTHONPATH=src python3 -m jepa_occlusion_probe.cli --fixture --out report.html --json-out summary.json
```

Running on the bundled 18-probe, 2-model fixture (`jepa-occlusion-demo`: `jepa-base` and `jepa-weak` across `0, 10, …, 80%` occlusion) prints this exact verified summary and exits with **`rc = 2`** (`BLOCK`):

```text
BLOCK: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [block]
```

Artifact sizes are deterministic to the byte (zero wall-clock timestamps, zero randomness):
- `report.html`: **`9,587 B`** — inline CSS, two inline SVG drift curves, RankMe bar comparison, threshold lines, and decision banner (zero CDN, zero JS, zero webfonts).
- `summary.json`: **`3,546 B`** — sorted keys with trailing newline, ready for `git diff` PR drift watches.

---

### 2. Why RankMe Matters: Catching a "Sneaky Collapse" Model via `stdin`

Now pipe a synthetic 2-probe session directly into `jepa-occlusion-probe -` where `sneaky-collapse` maintains a seemingly great **`cos@80 = 0.92`** (`drift = 0.08`, easily above `--pass-cos 0.80`), while its 8-value singular spectrum collapses onto a single dominant axis (`[1.0, 0.05, 0.01, ...]`) at `80%` occlusion:

```bash
printf '{"suite":"rank-collapse-demo","probes":[{"probe_id":"r0","model_label":"sneaky-collapse","occlusion":0,"cosine":1.0,"spectrum":[1.0,0.95,0.9,0.85,0.8,0.75,0.7,0.65]},{"probe_id":"r80","model_label":"sneaky-collapse","occlusion":80,"cosine":0.92,"spectrum":[1.0,0.05,0.01,0.01,0.01,0.01,0.01,0.01]}]}\n' \
  | jepa-occlusion-probe -
```

Exact verified output (`rc = 2`, **`BLOCK`**):

```text
BLOCK: rank-collapse-demo | 1 models, 2 probes | sneaky-collapse cos@80=0.92 drift=0.08 rank-ratio=0.13 [block]
```

Because `rank_ratio = eff_rank(80%) / eff_rank(0%) = 0.13` falls far below `--warn-ratio 0.35`, the RankMe collapse law overrides the flattering cosine score and blocks the model immediately.

---

### 3. The Two Mathematical Laws & Verified Fixture Table

Every model is judged at its **worst observed occlusion rate** under two scale-invariant laws:
1. **Directional Drift:** `drift = 1 - cosine`, quantized with Python `Decimal` `ROUND_HALF_UP` to `0.01` so float representation quirks never flip a boundary verdict.
2. **RankMe Effective Rank:** `RankMe = exp(H(p))` where `p` is the normalized *squared* singular-value spectrum and `H` is Shannon entropy in nats (Garrido et al. 2023). A flat spectrum of length *n* scores *n*; a collapsed spectrum approaches `1.0`. `rank_ratio = eff_rank(worst occlusion) / eff_rank(0)`.

Verified numbers from `summary.json` on `jepa-occlusion-demo`:

| Model | `cos@0` | `cos@80` | `drift_worst` | `eff_rank_base` | `eff_rank_end` | `rank_ratio` | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **`jepa-base`** | `0.99` | **`0.86`** | `0.14` | `5.09` | `4.71` | **`0.93`** | **`pass`** |
| **`jepa-weak`** | `0.98` | **`0.41`** | **`0.59`** | `5.09` | `3.29` | `0.65` | **`block`** |

And the three-tier decision ladder (defaults: `--pass-cos 0.80`, `--warn-cos 0.60`, `--pass-ratio 0.60`, `--warn-ratio 0.35`):

| Exit Code | Session Verdict | Per-Model Rule (both cosine AND rank ratio must hold) |
|---:|---|---|
| `0` | `PASS` | `cos_end >= pass_cos` **and** (`rank_ratio is None` or `rank_ratio >= pass_ratio`) |
| `1` | `WARN` | `cos_end >= warn_cos` **and** (`rank_ratio is None` or `rank_ratio >= warn_ratio`) |
| `2` | `BLOCK` | Otherwise (worst model governs the session exit code) |
| `64` | Usage / schema error | Bad flags, `warn > pass`, missing file, or invalid session JSON |

Verified threshold sweeps on the exact same fixture:

```bash
# WARN (rc = 1)
jepa-occlusion-probe --fixture --pass-cos 0.42 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2
# -> WARN: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [warn]

# PASS (rc = 0)
jepa-occlusion-probe --fixture --pass-cos 0.40 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2
# -> PASS: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [pass]
```

---

### 4. Session Contract, CI Drift Watch & Honest Scope Boundary

```json
{
  "suite": "my-jepa-eval",
  "probes": [
    {
      "probe_id": "p-base-40",
      "model_label": "jepa-base",
      "occlusion": 40,
      "cosine": 0.93,
      "spectrum": [1.0, 0.85, 0.7, 0.55, 0.42, 0.3, 0.2, 0.12]
    }
  ]
}
```

Fail-closed validation (`rc = 64`) rejects duplicate `probe_id` or `(model_label, occlusion)`, booleans masquerading as ints/floats, out-of-set occlusion steps (must be integers in `{0, 10, …, 80}`), non-finite cosines outside `[-1, 1]`, rising spectra (any step increase `> 1e-12`), and inverted thresholds (`warn > pass`). Input order never changes output bytes.

Drop-in GitHub Actions gate + PR drift watch:

```yaml
- name: JEPA occlusion & RankMe collapse gate
  run: |
    pip install .
    jepa-occlusion-probe eval/occlusion_session.json \
      --out artifacts/jepa-occlusion-report.html \
      --json-out artifacts/jepa-occlusion-summary.json
```

```bash
# Track per-PR representation drift cleanly in git:
git diff HEAD~1 -- summary.json | grep -E "cos_end|drift_worst|rank_ratio"
```

**Honest scope boundary:** As 2026 SSL diagnostics emphasize ([Three Necessary Principles for Self-Supervised Visual Representation Learning, arXiv:2608.08309](https://arxiv.org/html/2608.08309)), **effective rank is a necessary collapse diagnostic, not a sufficient predictor of downstream task accuracy.** `jepa-occlusion-probe` guarantees your encoder is neither drifting wildly nor collapsing into a low-rank constant under `0–80%` occlusion; downstream linear-probe / control benchmarks still belong one layer above it.

| Capability | Covered in `v0.1.0`? | Why |
|---|---|---|
| `0–80%` occlusion cosine drift (`Decimal` `ROUND_HALF_UP`) | **Yes** | Deterministic per-model trajectory scoring |
| RankMe effective rank (`exp(H(p))`) & `rank_ratio` collapse gate | **Yes** | Catches high-cosine dimensional collapse |
| Zero-CDN offline HTML (`9.6 KB`) + sorted JSON (`3.5 KB`) + `stdin` | **Yes** | Pure stdlib, zero numpy/torch/network (`46` tests in `0.05s`) |
| **Raw video/tensor forward-pass extraction** | **No** | Consumes pre-extracted cosine + singular-value session JSON |
| **Downstream linear-probe / control accuracy** | **No** | Collapse + occlusion stability gate, not a task benchmark |

---

## Part 2 — 12.0s SFW H3 Visual-Hook Clip Script ("The Fog-Curtain Trajectory")

Grounded in `l3-portfolio/oss-tools/jepa-occlusion-probe/docs/H3-PROMO-STORYBOARD.md` (strictly SFW, zero people, zero internal hostnames, zero LAN IPs).

- **Asset Spec:** `12.0s` (`360 frames @ 30 fps`, or `288 frames @ 24 fps` fallback), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` center-safe vertical crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (**100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero people, zero internal hostnames or LAN IPs**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** A polished brass sphere is already rolling across a dark walnut workbench track as frosted-glass fog curtains slide down to occlude up to `80%` of the frame.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (30 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–45` | `0.0–1.5s` | **Hook.** Polished brass sphere rolls left-to-right along a walnut track while frosted glass fog curtains slide down (`0% -> 40%` occlusion). Static wide, subtle push-in. | `Hide 80% of the frame.` |
| 2 | `46–105` | `1.5–3.5s` | Fog curtains drop to `80%` coverage. Left-side pixel monitor dissolves into gray static snow (`cos@80 = 0.41`). Tight 2-shot. | `Pixel trackers go blind.` |
| 3 | `106–165` | `3.5–5.5s` | Pan right to dark-glass latent scope: a glowing teal wireframe arc keeps tracking the hidden sphere smoothly (`cos@80 = 0.86`). | `Latent trajectories keep tracking.` |
| 4 | `166–225` | `5.5–7.5s` | **The RankMe twist.** Red-tinted spectral display shows 8 bars collapsing into a single sharp spike (`cos@80 = 0.92`, `rank-ratio = 0.13`) as a red `BLOCK` bracket stamps down. | `Cosine can lie. RankMe catches collapse.` |
| 5 | `226–285` | `7.5–9.5s` | Overhead flat-lay morph onto the zero-CDN SVG report: flat teal curve (`jepa-base 0.86 [pass]`) vs dropping red curve (`jepa-weak 0.41 [block]`) + RankMe bars (`0.93` vs `0.65`). | `0–80% sweep · Cosine + RankMe.` |
| 6 | `286–330` | `9.5–11.0s` | Report banner frames cleanly: `BLOCK: jepa-occlusion-demo | 2 models, 18 probes | rc 2` (`9.6 KB` offline HTML, pure stdlib). | `One command. Exit 0 / 1 / 2.` |
| 7 | `331–360` | `11.0–12.0s` | **Payoff.** Static end card on dark walnut desk: `jepa-occlusion-probe` + `pip install jepa-occlusion-probe` + `jonathonhendersonphd.com`. | `Test your world model before it collapses.` |

### ComfyUI MiniMax H3 Base Prompt Anchors (SFW, Zero Model-Rendered Text)

- **Shot 1:** *"Studio tabletop still life in motion: a polished brass sphere rolling smoothly left to right along a grooved dark walnut workbench track while translucent frosted-glass fog curtains descend from above, warm amber rim light, muted teal ambient bounce, no people, no hands, no text, SFW."*
- **Shot 3:** *"Clean technical tabletop close-up: frosted glass fog panels hide eighty percent of a walnut desk track while a crisp glowing teal wireframe arc and geometric position ring glide smoothly tracking the hidden brass sphere, muted teal and warm amber palette, no people, SFW."*
- **Shot 4:** *"Macro overhead shot of a dark-glass spectral bar display on dark wood: eight vertical teal bars suddenly collapse down into one sharp red spike on the left as a crisp red rectangular bracket stamps over it, no legible text, no people, SFW."*
- **Style Anchor (all shots):** `consistent dark walnut workbench and studio lighting across shots, muted teal and warm amber palette, clean geometric industrial design, 1280x720, SFW, no watermark`. All captions composited cleanly in post-production for muted mobile viewing (`375×812`).

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Fog-Curtain Trajectory")

> Cosine similarity can lie when you evaluate a JEPA or world-model encoder under heavy occlusion.
>
> Hide `80%` of the frame and an encoder can still post **`cos@80 = 0.92`** (`drift = 0.08`) by quietly collapsing its representations onto a single constant direction — a classic dimensional-collapse trap in joint-embedding self-supervised learning.
>
> So I built **`jepa-occlusion-probe` (`v0.1.0`)**: a zero-dependency, pure-Python stdlib CLI that pairs **`0–80%` occlusion cosine drift** with **RankMe effective rank** (`exp(H(p))`, Garrido et al. ICML 2023) in one deterministic offline CI gate.
>
> Verified output on the bundled 2-model, 18-probe fixture (`rc = 2`):
> `BLOCK: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [block]`
>
> And when a synthetic `sneaky-collapse` model keeps `cos@80 = 0.92` while its spectrum collapses (`rank-ratio = 0.13`), piping it via `stdin` still exits **`rc = 2`** (`BLOCK`):
> `BLOCK: rank-collapse-demo | 1 models, 2 probes | sneaky-collapse cos@80=0.92 drift=0.08 rank-ratio=0.13 [block]`
>
> What it ships in `0` runtime dependencies (`46` offline tests in `0.05s`):
> - **Both laws required to `PASS`:** directional cosine stability AND RankMe retention at worst observed occlusion
> - **Deterministic `Decimal` `ROUND_HALF_UP` scoring** + fail-closed schema validation (`rc = 64`)
> - **One `9.6 KB` zero-CDN HTML report** (inline SVG drift curves + RankMe bars, zero JS/webfonts) + **`3.5 KB` diffable JSON** for per-PR `git diff` drift watches
> - **CI exit ladder:** `0` (`PASS`), `1` (`WARN`), `2` (`BLOCK`), `64` (usage/schema error)
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#JEPA` `#WorldModels` `#SelfSupervisedLearning` `#ComputerVision` `#AIEvaluation` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/jepa-occlusion-probe`  
> Quickstart: `jepa-occlusion-probe --fixture --out report.html --json-out summary.json`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Fog-Curtain Trajectory"):**
> Cosine similarity can lie when you test a JEPA world model under 80% occlusion.
>
> An encoder can score `cos@80 = 0.92` simply by collapsing onto one constant vector.
>
> I built `jepa-occlusion-probe` v0.1.0 (0 deps, stdlib) to pair drift with RankMe. 🧵

**Post 2:**
> One command on the bundled 2-model, 18-probe fixture (`rc = 2`):
>
> `jepa-occlusion-probe --fixture --out report.html --json-out summary.json`
>
> • `jepa-base`: `cos@80=0.86`, `rank-ratio=0.93` `[pass]`
> • `jepa-weak`: `cos@80=0.41`, `rank-ratio=0.65` `[block]`

**Post 3:**
> Why RankMe (`exp(H(p))`, Garrido et al. 2023) is load-bearing:
>
> Pipe a `sneaky-collapse` session via `stdin`: `cos@80 = 0.92` (`drift = 0.08`), but its 8 singular values collapse to 1 spike (`rank-ratio = 0.13`).
>
> Verdict: **`BLOCK` (`rc = 2`)**. Cosine alone missed it.

**Post 4:**
> Every model must clear BOTH laws at its worst observed occlusion rate:
> • `PASS` (`rc 0`): `cos >= 0.80` AND `rank_ratio >= 0.60`
> • `WARN` (`rc 1`): `cos >= 0.60` AND `rank_ratio >= 0.35`
> • `BLOCK` (`rc 2`): otherwise
> • `rc 64`: schema / flag / `warn > pass` error.

**Post 5:**
> Built for clean CI drift watches:
> • `9.6 KB` zero-CDN HTML (inline SVG drift curves + RankMe bars, zero JS/fonts)
> • `3.5 KB` sorted-key `summary.json` (byte-identical across input order)
> • `git diff HEAD~1 -- summary.json` spots rank decay per PR.

**Post 6:**
> Honest scope note: RankMe is a necessary collapse diagnostic, not a sufficient predictor of downstream task accuracy (`arXiv:2608.08309`). Pair this gate with linear probes.
>
> MIT · Python >=3.9 · stdlib only · 46 tests in 0.05s: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: jepa-occlusion-probe – Zero-dependency occlusion drift & RankMe collapse probe for JEPA models

**Maker Comment:**
> Hi HN—I built `jepa-occlusion-probe` to turn two recurring JEPA / world-model evaluation checks into a single deterministic offline CI gate: `0–80%` occlusion cosine drift and **RankMe effective rank** (Garrido et al., ICML 2023, `arXiv:2303.07276`).
>
> Cosine similarity alone has a known blind spot under heavy occlusion: an encoder can maintain `cos@80 = 0.92` (`drift = 0.08`) while collapsing its feature spectrum onto a single dominant direction. `jepa-occlusion-probe` (`v0.1.0`, MIT, Python >= 3.9, stdlib only, zero numpy/torch, 46 tests in 0.05s) computes both `Decimal`-quantized drift (`1 - cosine`) and `rank_ratio = eff_rank(worst occlusion) / eff_rank(0)` over the normalized squared singular-value spectrum, and only emits `PASS` (`rc = 0`) when both hold.
>
> On the bundled 2-model, 18-probe fixture (`jepa-occlusion-probe --fixture --out report.html --json-out summary.json`), `jepa-base` passes (`cos@80=0.86`, `rank-ratio=0.93`) while `jepa-weak` blocks (`cos@80=0.41`, `rank-ratio=0.65`, session `rc = 2`). Piping a synthetic `sneaky-collapse` session (`cos@80=0.92`, `rank-ratio=0.13`) via `stdin` also exits `2` (`BLOCK`).
>
> Output is a byte-deterministic `9,587 B` zero-CDN HTML report (inline SVG drift curves + RankMe bars, zero JS/webfonts) plus a `3,546 B` sorted-key JSON summary meant to be `git diff`-ed per PR. Honest scope note: effective rank is a necessary collapse diagnostic, not a sufficient predictor of downstream accuracy, so this sits beneath linear-probe or control evals rather than replacing them. Curious what embedding-dump formats (`.npz`, PyTorch `.pt`, safetensors SVD summaries) would be most useful as an optional helper adapter in v0.2.

---

### D. Reddit Launch Draft (`r/MachineLearning` / `r/LocalLLaMA` / `r/computervision`)

**Title:**
> Built a zero-dependency Python CLI (`jepa-occlusion-probe`) to check JEPA / world-model encoders for 0–80% occlusion drift and RankMe dimensional collapse in CI

**Body:**
> When probing JEPA / V-JEPA or self-supervised vision encoders under heavy occlusion, watching cosine similarity alone misses spectral collapse: a model can keep `cos@80 = 0.92` while its effective rank drops toward `1`.
>
> **`jepa-occlusion-probe` (`v0.1.0`)** is a pure-Python stdlib CLI (zero numpy/torch/network deps, MIT, 46 tests in 0.05s) that evaluates `0–80%` occlusion sessions on both directional drift (`1 - cosine`, `Decimal` `ROUND_HALF_UP`) and **RankMe effective rank** (`exp(H(p))`, Garrido et al. 2023), outputting a `9.6 KB` zero-CDN HTML report (inline SVG drift curves + RankMe bars) and a `3.5 KB` diffable JSON summary.
>
> Verified 10-second smoke test on the bundled fixture (`rc = 2`):
>
> ```bash
> jepa-occlusion-probe --fixture --out report.html --json-out summary.json
> # -> BLOCK: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [block]
>
> # Sneaky collapse via stdin (high cosine 0.92, collapsed spectrum rank-ratio 0.13 -> BLOCK rc=2):
> printf '{"suite":"rank-collapse-demo","probes":[{"probe_id":"r0","model_label":"sneaky-collapse","occlusion":0,"cosine":1.0,"spectrum":[1.0,0.95,0.9,0.85,0.8,0.75,0.7,0.65]},{"probe_id":"r80","model_label":"sneaky-collapse","occlusion":80,"cosine":0.92,"spectrum":[1.0,0.05,0.01,0.01,0.01,0.01,0.01,0.01]}]}\n' \
>   | jepa-occlusion-probe -
> ```
>
> Both laws must hold for `PASS` (`rc = 0`); `WARN` is `rc = 1`, `BLOCK` is `rc = 2`, and strict schema/threshold errors exit `64`. Explicitly scoped as a collapse & occlusion-stability gate (not a replacement for downstream linear-probe/control tasks). Happy to hear what occlusion paradigms (moving block, temporal dropout, spatiotemporal patch masking) or `.npz`/safetensors exporter helpers people want in v0.2.
