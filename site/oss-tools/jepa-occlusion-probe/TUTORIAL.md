# `jepa-occlusion-probe` Tutorial — Catching Representation Collapse & Drift Under 0–80% Occlusion

**Strict L3 SFW Air-Gap · Zero Runtime Dependencies (Python ≥ 3.9 stdlib) · MIT · Deterministic**

> Every CLI command, exit code, byte size, and JSON metric in this tutorial was executed live against `jepa-occlusion-probe 0.1.0` (`46 passed in 0.25s`).

---

## Why Occlusion Cosine Drift Alone Is Not Enough

Joint-Embedding Predictive Architectures (JEPA / V-JEPA) predict masked targets in **latent representation space** instead of reconstructing raw pixels—avoiding brittle pixel-level tracking failures when an object moves behind an occluder ([Latent Video Prediction Learns Better World Models, arXiv:2605.15618v1](https://arxiv.org/html/2605.15618v1)).

Evaluating a JEPA-style encoder under occlusion requires checking **two independent failure modes**:

1. **Directional Embedding Drift (`1 − cosine`):** As occlusion climbs from `0%` to `80%`, does the encoder's embedding stay aligned with its unoccluded reference? `jepa-occlusion-probe` quantizes `drift = 1 - cosine` using `Decimal` `ROUND_HALF_UP` to 2 decimals.
2. **Spectral / Dimensional Collapse (`RankMe` effective rank):** An encoder can trivially score `cosine = 0.92` under heavy occlusion by collapsing its representations onto a single constant direction. Following **RankMe** (Garrido et al., 2023, `arXiv:2303.07276`)—used in 2026 continuous world-model collapse audits ([ODEWorld, arXiv:2607.27924v1](https://arxiv.org/html/2607.27924v1); [Label-Free Monitoring in SSL, arXiv:2610.35766v1](https://arxiv.org/html/2610.35766v1); [Diagnosing Collapse in Graph-JEPA, arXiv:2608.20516v1](https://arxiv.org/html/2608.20516v1))—`jepa-occlusion-probe` computes `exp(H(p))` over the normalized squared singular-value spectrum `p`, and checks `rank_ratio = eff_rank(worst occlusion) / eff_rank(0)`.

A model passes **only** when both cosine stability and RankMe retention hold at its worst observed occlusion rate.

---

## 1. Install & Verify the Package

```bash
cd l3-portfolio/oss-tools/jepa-occlusion-probe
pip install .                          # stdlib only — no numpy, no torch, no network
jepa-occlusion-probe --version
```

Verified output (`rc = 0`):

```text
jepa-occlusion-probe 0.1.0
```

Pure stdlib: `argparse`, `json`, `decimal`, `math`, `importlib.resources`,
`dataclasses` — no numpy, no torch, no network at runtime.

Run the offline unit test suite:

```bash
python3 -m pytest tests/test_jepa_occlusion_probe.py -q
```

Verified result: **`46 passed in 0.25s`**.

---

## 2. Quickstart: Run the Bundled 2-Model Occlusion Sweep (`--fixture`)

`jepa-occlusion-probe` ships a deterministic 18-probe fixture (`jepa-occlusion-demo`: 2 models × 9 occlusion rates `0, 10, …, 80%`):

```bash
jepa-occlusion-probe --fixture --out report.html --json-out summary.json
echo "rc=$?"
```

Verified output:

```text
BLOCK: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [block]
rc=2
```

Exact deterministic artifact sizes (byte-identical across runs—zero wall-clock calls, zero randomness):

- `report.html`: **`9,587` bytes** (zero-CDN inline CSS + inline SVG drift curves + RankMe bars + threshold annotations; zero JavaScript, zero external fonts, zero analytics)
- `summary.json`: **`3,546` bytes** (sorted keys, trailing newline, safe for `git diff` drift watches)

In `summary.json`, `jepa-base` holds `eff_rank_base = 5.09` across `0–70%` occlusion and finishes at `eff_rank_end = 4.71` (`rank_ratio = 0.93`) with `cos_end = 0.86` (`drift_worst = 0.14`) → **`pass`**. Meanwhile `jepa-weak` drifts to `cos_end = 0.41` (`drift_worst = 0.59`, `rank_ratio = 0.65`) → **`block`**, causing the session to exit **`2`**.

Stdin works too — identical output, same exit code:

```bash
cat src/jepa_occlusion_probe/fixtures/demo_session.json | jepa-occlusion-probe -
```

---

## 3. Why RankMe Matters: Blocking a "Sneaky Collapse" Model via `stdin`

What happens if a model keeps `cos@80 = 0.92` (`drift = 0.08`), easily clearing `--pass-cos 0.80`, while its feature spectrum collapses onto one dominant singular value? Pipe a 2-probe synthetic session directly into `jepa-occlusion-probe -`:

```bash
printf '{"suite":"rank-collapse-demo","probes":[{"probe_id":"r0","model_label":"sneaky-collapse","occlusion":0,"cosine":1.0,"spectrum":[1.0,0.95,0.9,0.85,0.8,0.75,0.7,0.65]},{"probe_id":"r80","model_label":"sneaky-collapse","occlusion":80,"cosine":0.92,"spectrum":[1.0,0.05,0.01,0.01,0.01,0.01,0.01,0.01]}]}\n' \
  | jepa-occlusion-probe -
echo "rc=$?"
```

Verified output:

```text
BLOCK: rank-collapse-demo | 1 models, 2 probes | sneaky-collapse cos@80=0.92 drift=0.08 rank-ratio=0.13 [block]
rc=2
```

Even with `cos@80 = 0.92`, `rank-ratio = 0.13` falls below `--warn-ratio 0.35`, so the RankMe collapse law catches and blocks the model (`rc = 2`).

The two laws that decide everything:

- **drift** `= 1 - cosine`, `Decimal`-quantized half-up at 0.01.
- **RankMe** `= exp(H(p))` where `p` is the normalized *squared* spectrum
  (Garrido et al. 2023, arXiv:2303.07276). A uniform spectrum of length *n*
  scores *n*; a collapsed spectrum (one dominant value) approaches 1.
  `rank_ratio = eff_rank(worst occlusion) / eff_rank(0)`, `None` when either
  spectrum is missing.

---

## 4. The Three-Tier Decision Ladder (`0` / `1` / `2` / `64`)

Per-model verdicts are evaluated at the model's worst observed occlusion rate using four threshold flags (defaults: `--pass-cos 0.80`, `--warn-cos 0.60`, `--pass-ratio 0.60`, `--warn-ratio 0.35`):

| Exit Code | Session Verdict | Per-Model Rule (both must hold) |
|---:|---|---|
| `0` | `PASS` | `cos_end >= pass_cos` **and** (`rank_ratio is None` or `rank_ratio >= pass_ratio`) |
| `1` | `WARN` | `cos_end >= warn_cos` **and** (`rank_ratio is None` or `rank_ratio >= warn_ratio`) |
| `2` | `BLOCK` | Otherwise (worst model governs session exit code) |
| `64` | Usage / schema error | Bad CLI flags, missing file, inconsistent thresholds (`warn > pass`), or invalid session JSON |

Verified threshold sweeps on the exact same fixture:

```bash
# WARN (rc=1): jepa-weak (0.41) sits between warn_cos=0.35 and pass_cos=0.42
jepa-occlusion-probe --fixture --pass-cos 0.42 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2
```
```text
WARN: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [warn]
```

```bash
# PASS (rc=0): both models clear pass_cos=0.40 and pass_ratio=0.20
jepa-occlusion-probe --fixture --pass-cos 0.40 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2
```
```text
PASS: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [pass]
```

---

## 5. Session JSON Contract & Fail-Closed Validation

A session is a JSON object: `{"suite": "...", "probes": [...]}`.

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

| key | requirement | breach → |
|---|---|---|
| `probe_id` | globally unique, non-empty string | `SessionError` → rc 64 |
| `model_label` | non-empty string; probes group by it | rc 64 |
| `occlusion` | integer in `{0, 10, …, 80}`; `bool` rejected | rc 64 |
| `cosine` | finite float in `[-1.0, 1.0]`; `bool` rejected | rc 64 |
| `spectrum` *(optional)* | `>= 2` strictly positive, non-increasing floats (any step increase `> 1e-12` raises `SessionError`) | rc 64 |
| extras | any; tolerated, never scored | — |

`(model_label, occlusion)` must be unique per model. Input order never
matters: models sort by label, probes within a model by occlusion.

---

## 6. Usage-Error Catalog — the Exact Strings

All on stderr, prefixed `jepa-occlusion-probe: `, all rc 64:

| invocation | stderr |
|---|---|
| `--fixture <path>` (both given) | `give either --fixture or a session path, not both` |
| no session, no `--fixture` | `give a session JSON path, '-' for stdin, or --fixture` |
| `--pass-cos 0.5` (warn still 0.60) | `warn_cos must be <= pass_cos` |
| `/nonexistent.json` | `[Errno 2] No such file or directory: '/nonexistent.json'` |

The third row is the classic trap: overriding `--pass-cos` **below the
default `--warn-cos`** is rejected as inconsistent — move both or neither.
Any session-law breach (a bool where a number belongs, `occlusion: 7`, a
rising spectrum, a duplicate `probe_id`) raises the same rc 64 with a
message naming the probe. `--version` and `--help` exit 0.

---

## 7. Python Library API & CI Gate Integration

Use the library directly inside evaluation harnesses without spawning a subprocess:

```python
from jepa_occlusion_probe import evaluate, rankme, render_html, render_json

report = evaluate(load_fixture())
print(report.decision, [(m.model_label, m.cos_end, m.rank_ratio, m.decision) for m in report.models])
print("Uniform-4 RankMe:", round(rankme([1.0, 1.0, 1.0, 1.0]), 2))  # -> 4.0

Path("report.html").write_text(render_html(report), encoding="utf-8")
Path("summary.json").write_text(render_json(report), encoding="utf-8")
```

Drop-in GitHub Actions gate:

```yaml
- name: Run JEPA occlusion & RankMe collapse gate
  run: |
    pip install .
    jepa-occlusion-probe eval/occlusion_session.json \
      --out artifacts/jepa-occlusion-report.html \
      --json-out artifacts/jepa-occlusion-summary.json
```

Artifact variant: add `actions/upload-artifact@v4` (pin by SHA — see the
sibling `mcp-firewall-scan` CI guide) with `if: always()` and
`path: artifacts/jepa-occlusion-report.html`.

`rc=2` fails the step; `rc=1` is visible in the log without failing the
build; `rc=64` means the session file itself is broken — fix the probe,
not the thresholds.

**The drift watch** — commit `summary.json`, diff it per PR:

```bash
git diff HEAD~1 -- summary.json | grep -E "cos_end|drift_worst|rank_ratio"
```

A model whose `cos_end` falls or whose `rank_ratio` drops is losing
representation diversity before the eval suites notice. `summary.json` is
sorted-key with a trailing newline, so it diffs cleanly across commits.

**Calibrating your own bars:** run your baseline model, note its `cos@80`
and `rank_ratio`, then set `--pass-cos` a notch *below* the baseline's
cosine and `--pass-ratio` a notch below its ratio. The ladder then measures
regression against your own model, not against the fixture.

---

## 8. Why Occlusion + RankMe (the grounding)

Occlusion probing descends from the classic "does the representation encode
the occluded content?" tradition; in the JEPA line (LeCun's joint-embedding
predictor architecture, e.g. the V-JEPA results and the 4-year JEPA
retrospectives collected on Zhihu), the question is whether the *predictor
space* survives missing input. Cosine drift alone can hide a failure mode:
embeddings can stay directionally similar while their feature spectrum
collapses onto a few dimensions. RankMe (Garrido et al. 2023, arXiv:2303.07276)
quantifies exactly that collapse — effective rank of the normalized squared
spectrum — which is why this probe scores **both** and judges each model at
its worst observed occlusion.

Live references found this wave (search hub, tier-1):
- *World Models & JEPA: Yann LeCun's* — https://talentme.airsota.com/resources/p/RL/world-models-jepa
- *盘点｜4年JEPA进化之路，12篇核心突破* — https://zhuanlan.zhihu.com/p/1994180751378367474
- RankMe: arXiv:2303.07276 (cited in `model.py`).

---

## 9. Thirty-Second Blog Draft (paste-ready)

> **What does your JEPA actually see when you hide 80% of the frame?**
> `jepa-occlusion-probe` occludes a session's inputs at 0–80%, tracks the
> cosine drift of each embedding, and measures RankMe effective rank — the
> spectral-collapse counterweight. One verdict per model at its worst
> observed occlusion: PASS, WARN, BLOCK. Exit codes `0/1/2/64`, a
> zero-CDN HTML report, and a diffable JSON summary make it a CI gate you
> can drop into any world-model eval. Pure stdlib, deterministic to the
> byte: `pip install . && jepa-occlusion-probe --fixture`. On the demo
> fixture, `jepa-base` holds at cos@80 = 0.86 (pass) while `jepa-weak`
> collapses to 0.41 (block) — session exit `2`, exactly as designed.

---

## 10. Reproduction

```bash
cd l3-portfolio/oss-tools/jepa-occlusion-probe
jepa-occlusion-probe --version                                  # → jepa-occlusion-probe 0.1.0
jepa-occlusion-probe --fixture --out report.html --json-out summary.json   # BLOCK … rc=2 (9,587 B / 3,546 B)
cat src/jepa_occlusion_probe/fixtures/demo_session.json | jepa-occlusion-probe -   # same, rc=2
jepa-occlusion-probe --fixture --pass-cos 0.42 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2   # WARN … rc=1
jepa-occlusion-probe --fixture --pass-cos 0.40 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2   # PASS … rc=0
jepa-occlusion-probe --fixture src/jepa_occlusion_probe/fixtures/demo_session.json  # rc=64, both-given error
jepa-occlusion-probe /nonexistent.json                          # rc=64, Errno 2
python -m pytest tests/ -q                                      # 46 passed
```

---

## 11. Companion Visual Hook & Further Docs

- **10–15s SFW H3 Promo Storyboard:** [`docs/H3-PROMO-STORYBOARD.md`](docs/H3-PROMO-STORYBOARD.md) (*"The Fog-Curtain Trajectory"*, `12.0s` / `360` frames @ `30 fps`, base + `minimax_h3_ref2v_turbo_4step`, strictly SFW).

---

Wave 577 deliverable, grounded end-to-end in package code (`model.py` laws,
`cli.py` surface, bundled fixture) and re-run output; 0 external submissions,
$0.00, no push. This file is the package's canonical TUTORIAL: the former
`docs/TUTORIAL.md` duplicate was merged here (usage-error catalog, CI drift
watch, grounding references, blog draft, reproduction) and removed.