# css_theme_fallback_parity_cli.py — theme fallback parity report

schema `l3-portfolio/css-theme-fallback-parity/v1` · rc **1** · 99 error(s), 2 advisory(es)

| law | severity | count |
|---|---|---|
| TF1 | error | 97 |
| TF2 | error | 2 |
| A1 | advisory | 2 |
| A2 | advisory | 0 |

## Census

- `files`: 230
- `decl_tokens`: 1404
- `theme_driven_tokens`: 80
- `lightdark_bases`: 0
- `var_sites`: 14263
- `nofallback_sites`: 13876
- `chain_sites`: 21
- `keyword_fallbacks`: 0
- `color_fallbacks`: 187
- `equal_fallbacks`: 86
- `noncolor_fallbacks`: 76
- `baseless_refs`: 124

## Findings

- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:49` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/agent-zombie-trace-walkthrough.html:49` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:52` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:54` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/agent-zombie-trace-walkthrough.html:54` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:56` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:58` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:60` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:62` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:66` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:73` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:75` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/agent-zombie-trace-walkthrough.html:79` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:49` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/cua-ruler-bench-walkthrough.html:49` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:52` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:55` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/cua-ruler-bench-walkthrough.html:55` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:57` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:59` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:61` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:63` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:67` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:73` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/cua-ruler-bench-walkthrough.html:76` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:49` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/h3-video-eval-walkthrough.html:49` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:52` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:54` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/h3-video-eval-walkthrough.html:54` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:56` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:58` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:60` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:62` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:66` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:72` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/h3-video-eval-walkthrough.html:75` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:62` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/jepa-occlusion-probe-walkthrough.html:62` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:65` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:67` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/jepa-occlusion-probe-walkthrough.html:67` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:69` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:71` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:73` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:75` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:79` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:90` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:92` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/jepa-occlusion-probe-walkthrough.html:95` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line` at `site/joc.css:7` — consumer scope `base`, fallback `#d8d4cc` → `#d8d4cc`; declared: `#0f172a24`, `#242c38`, `#26313f`, `#26324d`, `#2a4763`, `#30363d`, `#33475f`, `#94a3b829`, `#b9c7d6`, `#cbd5e1`, `#e3e8f0`
- **TF1** `--line` at `site/joc.css:22` — consumer scope `base`, fallback `#d8d4cc` → `#d8d4cc`; declared: `#0f172a24`, `#242c38`, `#26313f`, `#26324d`, `#2a4763`, `#30363d`, `#33475f`, `#94a3b829`, `#b9c7d6`, `#cbd5e1`, `#e3e8f0`
- **TF1** `--line` at `site/joc.css:32` — consumer scope `base`, fallback `#d8d4cc` → `#d8d4cc`; declared: `#0f172a24`, `#242c38`, `#26313f`, `#26324d`, `#2a4763`, `#30363d`, `#33475f`, `#94a3b829`, `#b9c7d6`, `#cbd5e1`, `#e3e8f0`
- **TF1** `--line` at `site/joc.css:43` — consumer scope `base`, fallback `#d8d4cc` → `#d8d4cc`; declared: `#0f172a24`, `#242c38`, `#26313f`, `#26324d`, `#2a4763`, `#30363d`, `#33475f`, `#94a3b829`, `#b9c7d6`, `#cbd5e1`, `#e3e8f0`
- **TF1** `--line` at `site/joc.css:50` — consumer scope `base`, fallback `#d8d4cc` → `#d8d4cc`; declared: `#0f172a24`, `#242c38`, `#26313f`, `#26324d`, `#2a4763`, `#30363d`, `#33475f`, `#94a3b829`, `#b9c7d6`, `#cbd5e1`, `#e3e8f0`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:50` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/judge-drift-check-walkthrough.html:50` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:53` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:55` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/judge-drift-check-walkthrough.html:55` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:57` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:59` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:61` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:63` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:67` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:78` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:80` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/judge-drift-check-walkthrough.html:83` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/kv-slo-cliff.css:49` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel2` at `site/kv-slo-cliff.css:50` — consumer scope `base`, fallback `#161a22` → `#161a22`; declared: `#1a2029`, `#1a2f4a`, `#1b3149`, `#eef3f8`, `#f2f5fa`, `#f8fafc`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:61` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/mcp-firewall-scan-walkthrough.html:61` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:64` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:66` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/mcp-firewall-scan-walkthrough.html:66` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:68` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:70` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:72` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:74` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:78` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:87` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:89` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/mcp-firewall-scan-walkthrough.html:93` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--warn` at `site/rag-attack-matrix.html:42` — consumer scope `base`, fallback `#e5534b` → `#e5534b`; declared: `#8a4b00`, `#92400e`, `#9a5a00`, `#f0a04b`, `#f5c542`, `#f5c74d`, `#f7b955`, `#ffb454`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:49` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/rag-injection-fuzz-walkthrough.html:49` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:52` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:54` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--panel` at `site/rag-injection-fuzz-walkthrough.html:54` — consumer scope `base`, fallback `#12151c` → `#12151c`; declared: `#121a2e`, `#12233a`, `#141922`, `#141a24`, `#161b22`, `#16283c`, `#ffffff`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:56` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:58` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:60` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:62` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:66` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:69` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:71` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF1** `--line2` at `site/rag-injection-fuzz-walkthrough.html:75` — consumer scope `base`, fallback `#2a2f3a` → `#2a2f3a`; declared: `#2f3947`, `#94a3b8`, `#d3dae6`
- **TF2** `--csr-bg` at `site/csr-tier.css:21` — consumer scope `base`, fallback `#0b0d12` → `#0b0d12`; declared: `#07090e`, `#0b0d12`, `#f6f7fb`
- **TF2** `--csr-bg` at `site/csr-tier.css:73` — consumer scope `base`, fallback `#0b0d12` → `#0b0d12`; declared: `#07090e`, `#0b0d12`, `#f6f7fb`
- **A1** `--bad` at `site/gf-atk.css:43` — consumer scope `base`, fallback `#f778ba` → `#f778ba`; declared: `#ff6b6b`, `#ff6b81`
- **A1** `--bad` at `site/gf-atk.css:43` — consumer scope `base`, fallback `#f778ba` → `#f778ba`; declared: `#ff6b6b`, `#ff6b81`
