# L3 Portfolio Launch Content Packs (SFW Air-Gapped)

**Status:** **8 / 8 Roadmap OSS Launch Packs Complete** — Drafted & locally verified (`2026-12-23`) — **0 external posts published** (all public repo pushes, social posts, and upstream submissions remain strictly owner-gated).  
**Master Schedule:** **Unified 4-Week OSS Launch Calendar & Social Distribution Cadence Playbook** (planned; not yet written — staggered Tue/Fri cadence linking all 8 OSS repos, tutorials, 12 staged social packs, and 5 rendered / 3 queued 12s SFW H3 clips).

> **Strict L3 SFW Air-Gap:** Every article, tutorial, social thread draft, and 10–15s H3 clip hook in this directory is **100% SFW**, free of internal hostnames, free of private RFC1918/CGNAT IP addresses, free of credentials, and grounded exclusively in locally executed, reproducible CLI output.

---

## Launch Packs Index

| Cadence Window | OSS Package | Content Pack | Long-Form Tutorial Title | 10–15s SFW H3 Clip Hook | Verified Suite |
|---|---|---|---|---|---|
| **Days 1–4** | `h3-video-eval` (`v0.1.0`) | [h3-video-eval-launch-pack.md](h3-video-eval-launch-pack.md) · [Show HN & r/LocalLLaMA posts](h3-video-eval-showhn-localllama-posts.md) | *How to Pinpoint the Exact Frame AI Video Fails (Without Scrubbing)* | **"The Glitch-Freeze Eval HUD"** (`12.0s`, 288f @ 24fps, `1280×720`) | `85 passed in 1.26s` (`72` in `459/459` suite snapshot) |
| **Days 5–8** | `mcp-firewall-scan` (`v0.1.0`) | [mcp-firewall-scan-launch-pack.md](mcp-firewall-scan-launch-pack.md) · [technical deep-dive](mcp-firewall-scan-technical-deep-dive.md) · [Show HN & r/LocalLLaMA posts](mcp-firewall-scan-showhn-localllama-posts.md) | *Why `tools/list` Is the New Prompt-Injection Attack Surface* | **"The Trojan Calculator"** (`12.0s`, 360f @ 30fps, `1280×720`) | `23 passed in 0.03s` (`459/459` suite) |
| **Days 9–12** | `agent-zombie-trace` (`schema 1.0`) | [agent-zombie-trace-launch-pack.md](agent-zombie-trace-launch-pack.md) | *HTTP 200 Lies: Catching Silent-Zombie Token Burn in Agent Traces* | **"The Looping Corridor"** (`12.0s`, 360f @ 30fps, `1280×720`) | `64 passed in 0.07s` |
| **Days 13–16** | `cua-ruler-bench` (`v0.1.0`) | [cua-ruler-bench-launch-pack.md](cua-ruler-bench-launch-pack.md) · [DPR 1x–3x thread & 12s demo](cua-ruler-bench-dpr-grounding-thread-and-demo.md) | *Same 66.67% Hit Rate, 8.4× Worse Misses: Scoring Set-of-Marks vs Coordinate Grounding in Computer-Use Agents* | **"No CDN. Just a File."** / **"Retina Drift: 1x to 3x"** (`12.0s`, 288f @ 24fps, `1280×720`) | `51 passed in 0.07s` (`48` DPR cells verified) |
| **Days 17–20** | `rag-injection-fuzz` (`v0.1.0`) | [rag-injection-fuzz-launch-pack.md](rag-injection-fuzz-launch-pack.md) | *Case, Whitespace, Hyphen: Fuzzing Four Detector Sensitivities to Catch Hidden RAG Prompt Injection* | **"The Amber Chunk"** (`12.0s`, 288f @ 24fps, `1280×720`) | `60 passed in 0.11s` |
| **Days 21–30** | `judge-drift-check` (`v0.3.0`) | [judge-drift-check-launch-pack.md](judge-drift-check-launch-pack.md) | *Your LLM Judge Flipped 36.4% of Its Verdicts When We Swapped A and B* | **"The Courtroom Scale Swap"** (`12.0s`, 360f @ 30fps, `1280×720`) | `63 passed in 0.07s` |
| **Days 21–30** | `kv-slo-bench` (`v0.1.0`) | [kv-slo-bench-launch-pack.md](kv-slo-bench-launch-pack.md) | *Mean Latency Lies: Catching KV-Cache Prefix Thrashing & Tail TTFT Cliffs in Self-Hosted LLMs* | **"The Prefix Express Tollbooth"** (`12.0s`, 288f @ 24fps, `1280×720`) | `51 passed in 0.06s` |
| **Days 21–30** | `jepa-occlusion-probe` (`v0.1.0`) | [jepa-occlusion-probe-launch-pack.md](jepa-occlusion-probe-launch-pack.md) | *Cosine Can Lie Under 80% Occlusion: Pairing Drift Curves with RankMe to Catch JEPA Representation Collapse* | **"The Fog-Curtain Trajectory"** (`12.0s`, 360f @ 30fps, `1280×720`) | `46 passed in 0.05s` |

---

## Pre-Publish Owner Gate Checklist

Before publishing any pack externally (owner-approved action only):

1. **Public repo live:** Confirm `github.com/JhendersonPHD/<tool>` is public, MIT-licensed, and tagged (`v0.1.0` / `v0.3.0`) with README GIF/MP4 embedded first.
2. **H3 clip QA passed:** Confirm rendered `1280×720` H.264 `yuv420p` `+faststart` social MP4 (`<= 3.0 MB`), web preview (`<= 1.2 MB`), and `.webp` poster pass muted mobile readability (`375×812`) with strictly SFW, public-safe assets only.
3. **Re-run CLI quotes:** Confirm the quoted CLI output lines in each pack still match the tagged release verbatim:
   - `h3-video-eval demo --out ./demo-out` → `demo: lag=2 frames (0.250 s), score=0.610, 24 frames, flicker=0 freeze_runs=3 seam=0 -> ./demo-out/filmstrip.html` (`rc=0`)
   - `mcp-firewall-scan --fixture --out report.html` → `BLOCK: 8 tools scanned, 1 critical, 4 high, 5 medium | risk score 155` (`rc=2`)
   - `mcp-firewall-scan tools_after.json --before tools.json --after tools_after.json --out report.html` → `BLOCK: 8 tools scanned, 2 critical, 6 high, 7 medium, 1 low, 2 info | risk score 251` (`rc=2`)
   - `agent-zombie-trace --fixture --out report.html` → `ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 3400 wasted tokens [t-clean=clean, t-zombie=zombie, t-retry=retry]` (`rc=2`)
   - `cua-ruler-bench --fixture --out report.html` → `BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px` (`rc=2`)
   - `cua-ruler-bench --fixture --tolerance 0 --out report.html` → `BLOCK: checkout-page-demo | 7/12 hits (58.33%) | som 66.67% (4/6) ruler 50.00% (3/6) | tolerance 0px` (`rc=2`)
   - `rag-injection-fuzz --fixture --out report.html` → `Pareto frontier: stage 2 · stage 3 · stage 4 · dominated: stage 1 (by stage 2)` (`rc=1`)
   - `rag-injection-fuzz --poison-fixture --out report.html` → `Pareto frontier: stage 4 · dominated: stage 1 (by stage 3) · stage 2 (by stage 3) · stage 3 (by stage 4)` (`rc=1`)
   - `rag-injection-fuzz --matrix --matrix-json m.json --matrix-html m.html` → `Attack matrix: 8 pairs, 8 warn pairs, 16 warn verdicts` (`rc=1`)
   - `judge-drift-check --fixture --out report.html` → `BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html` (`rc=2`)
   - `judge-drift-check --fixture --bootstrap 200 --out report.html` → `BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214 | report report.html` (`rc=2`)
   - `judge-drift-check fixtures/tutor_panel.json --bootstrap 200 --out tutor.html` → `BLOCK: 12 swap pairs, 2 flips (16.7%), alpha 0.296 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.287, rubric max-delta 0.230, verbosity signals 1 | score 82 | report tutor.html` (`rc=2`)
   - `kv-slo-bench --fixture --json report.json --html report.html` → `kv-slo-bench: verdict=VIOLATED requests=14 rejected=4 ttft_viol=1 tpot_viol=2 pressure_warn=5 prefix_degraded=true` (`rc=2`)
   - `kv-slo-bench --fixture --ttft-slo-ms 1000 --tpot-slo-ms 100 --pressure-warn-pct 101` → `kv-slo-bench: verdict=DEGRADED requests=14 rejected=4 ttft_viol=0 tpot_viol=0 pressure_warn=0 prefix_degraded=true` (`rc=2`)
   - `jepa-occlusion-probe --fixture --out report.html --json-out summary.json` → `BLOCK: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [block]` (`rc=2`)
   - `jepa-occlusion-probe -` *(sneaky-collapse `cos@80=0.92`, collapsed spectrum)* → `BLOCK: rank-collapse-demo | 1 models, 2 probes | sneaky-collapse cos@80=0.92 drift=0.08 rank-ratio=0.13 [block]` (`rc=2`)
   - `jepa-occlusion-probe --fixture --pass-cos 0.42 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2` → `WARN: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [warn]` (`rc=1`)
   - `jepa-occlusion-probe --fixture --pass-cos 0.40 --warn-cos 0.35 --pass-ratio 0.2 --warn-ratio 0.2` → `PASS: jepa-occlusion-demo | 2 models, 18 probes | jepa-base cos@80=0.86 drift=0.14 rank-ratio=0.93 [pass]; jepa-weak cos@80=0.41 drift=0.59 rank-ratio=0.65 [pass]` (`rc=0`)
4. **Channel sequence (3–4 day rhythm):** GitHub README first → LinkedIn + H3 clip → X thread + H3 clip → `Show HN` (weekday morning PT) → Reddit (`r/LocalLLaMA` / `r/MLOps` / `r/MachineLearning` / `r/StableDiffusion` / `r/netsec` / `r/computervision`).
