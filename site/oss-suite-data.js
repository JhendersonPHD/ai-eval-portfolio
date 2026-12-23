window.__OSS_SUITE__={
 "measured": "2026-12-23",
 "schema": "mm2.oss_suite_launcher/1",
 "source": "oss-tools/SUITE-VERIFICATION-MATRIX.md",
 "tools": [
  {
   "cat": "security",
   "cat_label": "Security",
   "desc": "Scans an MCP server's tools/list schemas for hidden prompt injection, tool shadowing and rug-pull drift.",
   "explorers": [
    {
     "href": "meta-mcp-tool-discovery-firewall.html#gw-sim",
     "label": "Firewall simulator"
    },
    {
     "href": "mcp-firewall-scan-walkthrough.html",
     "label": "Interactive rule-family walkthrough"
    }
   ],
   "failed": 0,
   "id": "mcp-firewall-scan",
   "passed": 23,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "tracing",
   "cat_label": "Tracing",
   "desc": "Reads OTel GenAI spans and flags silent-zombie loops that burn tokens without producing output.",
   "explorers": [
    {
     "href": "agent-zombie-trace-waterfall-demo.html",
     "label": "Span-waterfall demo"
    },
    {
     "href": "otel-genai-trace-silent-zombie.html#ot-sim",
     "label": "Stall-detector explorer"
    }
   ],
   "failed": 0,
   "id": "agent-zombie-trace",
   "passed": 93,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "grounding",
   "cat_label": "Grounding",
   "desc": "Scores computer-use grounding: coordinate-ruler + Set-of-Marks pixel clicks, hit-margin statistics and a post-click ROI gate.",
   "explorers": [
    {
     "href": "coordinate-ruler-perceptual-gate.html",
     "label": "Grounding gate study"
    }
   ],
   "failed": 0,
   "id": "cua-ruler-bench",
   "passed": 51,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "video",
   "cat_label": "Video",
   "desc": "WAV energy-envelope vs mouth-region motion-lag detector for avatar speech clips with an annotated filmstrip.",
   "explorers": [
    {
     "href": "#g-hglt",
     "label": "Frame-glitch & lip-sync explorer"
    },
    {
     "href": "h3-clip-showcase.html",
     "label": "H3 clip showcase + 12s hook player"
    }
   ],
   "failed": 0,
   "id": "h3-video-eval",
   "passed": 72,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "judge",
   "cat_label": "Judge",
   "desc": "Swaps judge prompt variants and measures decision flips plus verbosity drift on a fixed pair corpus.",
   "explorers": [
    {
     "href": "eval-drift-judge-bias-explorer.html",
     "label": "Judge-bias explorer"
    },
    {
     "href": "judge-drift-check-walkthrough.html",
     "label": "Interactive drift walkthrough"
    }
   ],
   "failed": 0,
   "id": "judge-drift-check",
   "passed": 91,
   "verdict": "launch_ready",
   "version": "0.3.0"
  },
  {
   "cat": "performance",
   "cat_label": "Performance",
   "desc": "Benchmarks TTFT, TPOT, KV-cache pressure, prefix-hit degradation and SLO violations on any OpenAI-shaped endpoint.",
   "explorers": [
    {
     "href": "live-3toad-moe-kv-slo.html#ksl-root",
     "label": "KV-SLO cliff explorer"
    }
   ],
   "failed": 0,
   "id": "kv-slo-bench",
   "passed": 51,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "world-model",
   "cat_label": "World model",
   "desc": "Occlusion-cosine drift plus RankMe effective-rank collapse probe for JEPA-style representation encoders.",
   "explorers": [
    {
     "href": "#g-joc",
     "label": "Occlusion & latent-collapse explorer"
    },
    {
     "href": "jepa-occlusion-probe-walkthrough.html",
     "label": "Interactive occlusion walkthrough"
    }
   ],
   "failed": 0,
   "id": "jepa-occlusion-probe",
   "passed": 79,
   "verdict": "launch_ready",
   "version": "0.1.0"
  },
  {
   "cat": "security",
   "cat_label": "Security",
   "desc": "Fuzzes benign vs poisoned RAG chunks across four detector-sensitivity stages; recall vs benign-FPR Pareto.",
   "explorers": [
    {
     "href": "rag-attack-matrix.html#mx-grid",
     "label": "RAG attack matrix"
    },
    {
     "href": "adversarial-guardrail-rag-eval.html#gfa-explorer",
     "label": "Attack-tree explorer"
    }
   ],
   "failed": 0,
   "id": "rag-injection-fuzz",
   "passed": 60,
   "verdict": "launch_ready",
   "version": "0.1.0"
  }
 ],
 "totals": {
  "blocked_hygiene": 0,
  "failed": 0,
  "launch_ready": 8,
  "packages": 8,
  "passed": 520
 },
 "wave": null
};
