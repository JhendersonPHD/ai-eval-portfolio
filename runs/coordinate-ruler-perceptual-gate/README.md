# coordinate-ruler-perceptual-gate — CS 16

Offline deterministic evaluation of **Coordinate-Ruler + Set-of-Marks (SoM) Grounding** and the **Post-Click ROI Perceptual-Diff Verification Gate** (based on `Work2027/ops/computer_use/jev_controller.py`).

## Reproduce

```bash
python3 eval_ruler_perceptual.py              # writes results.json + raw/ (<0.5s, stdlib only)
pytest test_ruler_perceptual.py -v            # 7 regression tests (offline)
```

No API key, no network, no GPU. Runs in `<0.5 s` on any fresh `git clone`.

## Key Findings

1. **Spatial Grounding (`120` UI targets on `1920×1080`):**
   - Raw pixel VLM: **`44.17%`** hit rate (`53/120`, median error `23.55 px`; collapses to **`16.67%`** on compact `<=28 px` icons/checkboxes).
   - `0..1000` Coordinate-Ruler overlay: **`79.17%`** hit rate (`95/120`, median error `10.34 px`; compact `60.00%`).
   - `0..1000` Coordinate-Ruler + Set-of-Marks (SoM): **`98.33%`** hit rate (`118/120`, median error `2.29 px`; compact **`96.67%`**) — **`+54.16 pp`** overall gain and **`10.3×`** lower median click error.
2. **Post-Click Perceptual-Diff Gate (`96` episodes):**
   - Full-frame diff only (`delta_full >= 0.2`): **`50.0%`** accuracy (`0/24` small-toggle recall, `24/24` ambient-noise false accepts).
   - Shipped v1 OR gate (`delta_roi >= 0.5 or delta_full >= 0.2`): **`75.0%`** accuracy (`24/24` small-toggle recall, **still `24/24` ambient-noise false accepts**).
   - ROI-Primary v2 gate (`delta_roi >= 0.5 or delta_full >= 2.5`): **`100.0%`** accuracy (`96/96`), **`100.0%`** small-toggle recall, **`0.0%`** ambient-noise false accepts.

`raw_sha256: 7df7f5b3f382`
