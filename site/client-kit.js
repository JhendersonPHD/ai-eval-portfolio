/* ===========================================================================
   client-kit.js — Interactive Persona & Failure-Mode Playlist Builder,
   8-Point Eval-Readiness Diagnostic, reproducer/OSS-tool links, and live
   2-page @media print brief sync.
   Zero external dependencies, zero network fetches, deterministic #role&risk.
   =========================================================================== */
(function () {
  "use strict";

  var BASE_URL = "https://jonathonhendersonphd.com/";

  var ROLES = [
    {
      id: "hiring-manager",
      label: "Hiring Manager / AI Eval",
      short: "Rubric rigor, κ & CI gates",
      angle: "Prioritize methodological rigor, negative-class audits, and byte-exact offline repro harnesses."
    },
    {
      id: "vp-eng",
      label: "VP Eng / CTO",
      short: "SLOs, cost & reliability ROI",
      angle: "Focus on production blast-radius reduction, silent-failure elimination, and fixed-scope payback."
    },
    {
      id: "safety-lead",
      label: "Safety / Red-Team Lead",
      short: "Injections, taint & FPR bounds",
      angle: "Highlight adversarial recall vs hard-negative FPR, provenance guards, and disclosed limits."
    },
    {
      id: "startup",
      label: "Founding Startup",
      short: "Fast Day-5 gate, $0 bloat",
      angle: "Jump straight to compact, zero-overhead eval gates you can run in CI without hiring a team."
    }
  ];

  var RISKS = [
    {
      id: "judge-drift",
      label: "Judge Calibration & Drift",
      short: "CS 05–09 · κ paradox",
      sowPreset: "regulated-rag",
      pain: "LLM-judge rubric variance, degenerate prevalence, and silent eval false-passes"
    },
    {
      id: "injection-rag",
      label: "Prompt Injection & RAG Truth",
      short: "CS 10, 33–35 · guardrails",
      sowPreset: "regulated-rag",
      pain: "prompt/tool-schema injection recall gaps and unsupported multi-hop RAG citations"
    },
    {
      id: "cua-grounding",
      label: "CUA Grounding & Visual QA",
      short: "CS 13, 16 · pixel clicks",
      sowPreset: "cua-coding",
      pain: "computer-use grounding drift, truncation clicks, and post-click verification false accepts"
    },
    {
      id: "routing-latency",
      label: "Quota Rot, SLOs & Stalls",
      short: "CS 14, 19, 31–32 · SLOs",
      sowPreset: "multi-router",
      pain: "silent HTTP-200 quota/alias rot, queue-wait TTFT inflation, and silent-zombie stalls"
    },
    {
      id: "reward-hacking",
      label: "Reward Hacking & Ledger Leaks",
      short: "CS 11, 20, 30 · CI integrity",
      sowPreset: "support-triage",
      pain: "plausible-wrong reward hacking, prose-only supervision drift, and test-state pollution"
    }
  ];

  // Every case-study filename and metric matches site/llms.txt and files on disk.
  var CASE_STUDIES = {
    cs01: {
      id: "CS 01",
      title: "Reproducing Public Eval Benchmarks",
      href: "eval-benchmark-reproducibility.html",
      summary: "Fixed 100-example seed-42 subsets with Wilson 95% CIs exposed two harness bugs that moved a headline score by 17 points.",
      metric: "17-pt swing traced to harness bugs · Wilson 95% CI"
    },
    cs05: {
      id: "CS 05",
      title: "Auditing a Production Gate Against Negatives",
      href: "eval-pipeline-production.html",
      summary: "A gate accepting 646/646 positives hid a 100% false-accept rate (20/20) on rejects; prompt fix hit 0% and priced the true-accept trade.",
      metric: "100% → 0% false accepts · 23/23 → 20/23 true accepts"
    },
    cs06: {
      id: "CS 06",
      title: "Negative-Enriched Golden Set & Gate",
      href: "golden-set-construction.html",
      summary: "45-case golden set (23 positive / 21 reject) validated independently by ArcFace cosine and wired to a variance-derived 0.1611 threshold.",
      metric: "45 golden cases · threshold 0.1611 (measured)"
    },
    cs07: {
      id: "CS 07",
      title: "Judge Inter-Run Stability & Degeneracy",
      href: "judge-inter-run-consistency.html",
      summary: "36 run-pairs showed 0% exact agreement on free-text fields and a binary field with p_o = 1.000 that rejected 0 of 48 bad pairs.",
      metric: "p_o = 1.000 yet κ = 0.0 · 0/48 rejects caught"
    },
    cs09: {
      id: "CS 09",
      title: "2×2 Prompt × Model Matrix & Cluster Bootstrap",
      href: "judge-prompt-variant-matrix.html",
      summary: "Tag gains tracked prompt shape (+15–37 pts) while binary stability tracked model; cluster bootstrap reversed two item-level verdicts.",
      metric: "2×2 matrix · 2 item-level verdicts reversed"
    },
    cs10: {
      id: "CS 10",
      title: "Meta-MCP Tool Discovery & Firewall",
      href: "meta-mcp-tool-discovery-firewall.html",
      summary: "23-server / 292-tool gateway scored on 60 adversarial and control cases: regex firewall limits disclosed honestly beside live token savings.",
      metric: "60/60 (100% attack recall) · 3.76 ms p95 · −92.47% tokens"
    },
    cs11: {
      id: "CS 11",
      title: "Multi-Agent Falsification Gates & Ledger",
      href: "multi-agent-falsification-gates.html",
      summary: "Replaced prose-only supervision (23 straight false rejects) with a mechanical disk verifier and 5,522-event hash-chained ledger.",
      metric: "48/48 verifier · 5/5 tamper controls · 42.14% UNKNOWN"
    },
    cs13: {
      id: "CS 13",
      title: "VLM Computer-Use Grounding & Refusal",
      href: "vlm-computer-use-grounding.html",
      summary: "240 cases against the production parser found truncated responses turning into confident wrong clicks up to 1,903 px off target.",
      metric: "85.42% accuracy · 100% absent refusal · 1,903 px bug"
    },
    cs14: {
      id: "CS 14",
      title: "Multi-Provider Routing Under Quota Windows",
      href: "multi-provider-quota-routing.html",
      summary: "Production probe classifier separated busy queues from dead endpoints across 9 pools instead of burning 18 rungs on naive timeouts.",
      metric: "63/63 decisions · 18 → 0 rungs burned"
    },
    cs16: {
      id: "CS 16",
      title: "Coordinate-Ruler + ROI Perceptual Gate",
      href: "coordinate-ruler-perceptual-gate.html",
      summary: "120 UI targets + 96 post-click episodes: 0..1000 ruler + Set-of-Marks and ROI perceptual diff shut down ambient-noise false accepts.",
      metric: "44.2% → 98.3% hits · 100% → 0% ambient false accepts"
    },
    cs17: {
      id: "CS 17",
      title: "Memory Split-Brain & Fact-Drift Gate",
      href: "memory-split-brain-and-fact-drift-gate.html",
      summary: "Dual-recall + canonical write routing plus schema/invariant gates closed silent retrieval misses and cross-lane fact drift.",
      metric: "41.7% → 100% recall@5 · 16.7% → 100% drift catch"
    },
    cs19: {
      id: "CS 19",
      title: "Silent HTTP-200 Quota-Rot & Canary Failover",
      href: "silent-gateway-quota-rot-and-canary-failover.html",
      summary: "Blind /health HTTP 200 probes missed 60/80 upstream faults; a 1-tool synthetic canary closed zero-finding autonomous jobs.",
      metric: "25% → 100% fault recall · 60 → 0 dead jobs"
    },
    cs20: {
      id: "CS 20",
      title: "Test-Suite Production-Ledger Pollution Gate",
      href: "test-suite-production-ledger-pollution-gate.html",
      summary: "Autouse scratch-path redirect plus cold byte-delta gate stopped tests from mutating live approval queues and ghosting replays.",
      metric: "36 → 0 live pollutions · 66.7% → 100% replay fidelity"
    },
    cs30: {
      id: "CS 30",
      title: "Coding RL Verifiable Rewards (V0–V3)",
      href: "coding-rl-verifiable-rewards-eval.html",
      summary: "13 sandboxed environments, 208 AST mutants, 64 plausible-wrong solutions: public tests rewarded 85.9% hacks; V3 closed to 0.0%.",
      metric: "85.9% → 0.0% reward hacks (V0 vs V3)"
    },
    cs31: {
      id: "CS 31",
      title: "Live 3-Node Sparse-MoE KV-Cache SLOs",
      href: "live-3toad-moe-kv-slo.html",
      summary: "Measured Prometheus histograms across 3 live nodes (197k+ TTFT samples), publishing the 1 missed SLO honestly beside 17 passes.",
      metric: "17/18 SLOs · 10.7× turn-2 prefix speedup"
    },
    cs32: {
      id: "CS 32",
      title: "OTel GenAI Traces & Silent-Zombie Detector",
      href: "otel-genai-trace-silent-zombie.html",
      summary: "296 wave spans across 563 fleet commits showed 99.5% of e2e TTFT p95 is dispatch queue wait; 5-rule detector caught every injected stall.",
      metric: "8/8 injected stalls caught · 99.5% queue wait"
    },
    cs33: {
      id: "CS 33",
      title: "Adversarial Prompt & Multimodal Guardrails",
      href: "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
      summary: "Three detector tiers scored on 40 adversarial injections plus 24 benign controls (12 hard negatives) with ROC-AUC and bootstrap CIs.",
      metric: "64 cases · 12 hard negatives · PR/ROC bootstrap CI"
    },
    cs34: {
      id: "CS 34",
      title: "Multi-Hop RAG Citation Entailment Pareto",
      href: "citation-entailment-pareto.html",
      summary: "Citation precision, recall, and unsupported-claim hallucination scored across retrieval depths d=1..8 with explicit latency-token frontier.",
      metric: "d=1..8 Pareto · 32 passages / 24 claims"
    },
    cs35: {
      id: "CS 35",
      title: "Five-Channel Guardrail & RAG Conflict Suite",
      href: "adversarial-guardrail-rag-eval.html",
      summary: "30-case five-channel taxonomy, multi-hop conflict entailment scorer, and frozen 12-prompt probe catching quoted-refusal false positives.",
      metric: "P/R/F1 1.000 (offline) · 6/9 conflict sentences"
    },
    cs36: {
      id: "CS 36",
      title: "Test-Time Compute & Memory Decay",
      href: "test-time-compute-memory-eval.html",
      summary: "307 live completions (559,927 tokens, $0.00 spend) measuring verifier Best-of-N vs majority@k, 2k–32k context rot, and error compression.",
      metric: "3.29× error-recovery compression · $0.00 spend"
    }
  };

  var PLAYGROUNDS = {
    "judge-drift": {
      title: "Cohen's κ Calculator & Paradox Lab",
      href: "kappa-calculator.html",
      tag: "Interactive Lab · CS 07",
      desc: "Paste CSV/TSV label pairs or edit a 2×2 matrix to compute exact κ, seeded bootstrap 95% CIs, and trigger the p_o = 1.0, κ = 0 degeneracy paradox."
    },
    "injection-rag": {
      title: "RAG Injection Attack Matrix & Playground",
      href: "rag-fuzz-playground.html",
      tag: "Interactive Lab · CS 33/35",
      desc: "Explore benign vs poisoned RAG chunks across four detector-sensitivity stages and inspect the recall vs benign-FPR Pareto frontier offline."
    },
    "cua-grounding": {
      title: "CUA DPR & Sticky-Header Offset Explorer",
      href: "cua-dpr-sticky-explorer.html",
      tag: "Interactive Lab · CS 16",
      desc: "Simulate Retina DPR 1×/1.5×/2×/3× scaling offsets and sticky-header coordinate drift to see why raw VLM clicks miss compact UI targets."
    },
    "routing-latency": {
      title: "OTel GenAI Silent-Zombie Waterfall Demo",
      href: "agent-zombie-trace-waterfall-demo.html",
      tag: "Interactive Lab · CS 32",
      desc: "Inspect OpenTelemetry GenAI span waterfalls showing queue wait vs generation TTFT and trigger the five-rule silent-zombie stall detector."
    },
    "reward-hacking": {
      title: "Live Case-Study Benchmark Playgrounds",
      href: "benchmark-playgrounds.html",
      tag: "4 Inline-SVG Labs · PF-7",
      desc: "Sweep Pass@k Wilson bands, Cost-Quality Pareto dominance, Calibration & Abstention thresholds, and RAG overlap + failure taxonomy treemaps."
    }
  };

  var VIDEOS = {
    "judge-drift": {
      slug: "eval-pipeline-production-30s",
      title: "Auditing a Production Gate Against Negatives",
      poster: "media/videos/eval-pipeline-production-30s.webp",
      duration: "0:30",
      desc: "CS 05 in 30 seconds: 646/646 positives hid a 100% negative false-accept rate — fixed to 0% with the true-accept trade priced."
    },
    "injection-rag": {
      slug: "adversarial-guardrail-rag-eval-30s",
      title: "Five-Channel Guardrails, Multi-Hop RAG Conflict Truth",
      poster: "media/videos/adversarial-guardrail-rag-eval-30s.webp",
      duration: "0:30",
      desc: "CS 35 in 30 seconds: five-channel injection taxonomy, conflict entailment scoring, and quoted-refusal false-positive probes."
    },
    "cua-grounding": {
      slug: "cs16-cua-grounding-30s",
      title: "Stopping AI Agents From Clicking the Wrong Button",
      poster: "media/videos/cs16-cua-grounding-30s.webp",
      duration: "0:30",
      desc: "CS 16 in 30 seconds: coordinate-ruler perceptual gating that lifts UI grounding precision and filters ambient noise."
    },
    "routing-latency": {
      slug: "otel-genai-trace-silent-zombie-30s",
      title: "OTel GenAI Traces & the Silent-Zombie Stall Detector",
      poster: "media/videos/otel-genai-trace-silent-zombie-30s.webp",
      duration: "0:30",
      desc: "CS 32 in 30 seconds: component-split latency SLOs proving 99.5% of e2e TTFT p95 is queue wait, plus 8/8 fault recall."
    },
    "reward-hacking": {
      slug: "coding-rl-verifiable-rewards-eval-30s",
      title: "How Much Reward Hacking Survives Each Verifier Tier?",
      poster: "media/videos/coding-rl-verifiable-rewards-eval-30s.webp",
      duration: "0:30",
      desc: "CS 30 in 30 seconds: 13 coding-RL environments showing V0 public tests paying 85.9% hacks vs V3 closing to 0.0%."
    }
  };

  // Curated top-3 case studies per (role, risk) pair.
  var PLAYLIST_CASES = {
    "judge-drift": {
      "hiring-manager": ["cs07", "cs09", "cs05"],
      "vp-eng": ["cs05", "cs01", "cs07"],
      "safety-lead": ["cs05", "cs07", "cs06"],
      "startup": ["cs06", "cs05", "cs07"]
    },
    "injection-rag": {
      "hiring-manager": ["cs35", "cs33", "cs10"],
      "vp-eng": ["cs10", "cs34", "cs35"],
      "safety-lead": ["cs33", "cs35", "cs10"],
      "startup": ["cs10", "cs35", "cs34"]
    },
    "cua-grounding": {
      "hiring-manager": ["cs16", "cs13", "cs05"],
      "vp-eng": ["cs16", "cs13", "cs31"],
      "safety-lead": ["cs13", "cs16", "cs33"],
      "startup": ["cs16", "cs13", "cs06"]
    },
    "routing-latency": {
      "hiring-manager": ["cs32", "cs14", "cs31"],
      "vp-eng": ["cs14", "cs19", "cs31"],
      "safety-lead": ["cs19", "cs32", "cs17"],
      "startup": ["cs14", "cs19", "cs32"]
    },
    "reward-hacking": {
      "hiring-manager": ["cs30", "cs11", "cs20"],
      "vp-eng": ["cs11", "cs20", "cs36"],
      "safety-lead": ["cs30", "cs11", "cs35"],
      "startup": ["cs20", "cs11", "cs30"]
    }
  };

  var DIAGNOSTIC_ITEMS = [
    {
      id: "golden-neg",
      title: "Negative-enriched golden set",
      cs: "CS 05 / CS 06",
      href: "golden-set-construction.html",
      desc: "Independent reject / hard-negative class scored alongside positives before any prompt or model ships.",
      action: "Day 1: Build 20+ hard-negative & reject cases labeled independently of the judge."
    },
    {
      id: "judge-kappa",
      title: "Judge inter-run stability & κ check",
      cs: "CS 07–CS 09",
      href: "judge-inter-run-consistency.html",
      desc: "Track κ beside raw agreement (p_o) to catch degenerate all-pass judges and prompt-shape swings.",
      action: "Day 2: Re-run judge 3× on 36+ pairs; block release if κ collapses despite high p_o."
    },
    {
      id: "wilson-ci",
      title: "Wilson / bootstrap confidence bands",
      cs: "CS 01 / CS 09",
      href: "eval-benchmark-reproducibility.html",
      desc: "Report 95% Wilson or cluster-bootstrap CIs instead of bare averages on small or grouped eval sets.",
      action: "Day 2: Wrap pass rates in Wilson 95% CIs and cluster-bootstrap repeated entities."
    },
    {
      id: "guardrails",
      title: "Injection & taint guardrails",
      cs: "CS 10 / CS 33 / CS 35",
      href: "adversarial-guardrail-rag-eval.html",
      desc: "Test prompt, tool-schema, and multimodal injection recall against benign hard negatives (FPR).",
      action: "Day 3: Run 40+ multi-channel attacks plus 20+ benign hard negatives; publish FPR upper bound."
    },
    {
      id: "grounding",
      title: "Grounding / post-click verification",
      cs: "CS 13 / CS 16",
      href: "coordinate-ruler-perceptual-gate.html",
      desc: "Validate parser refusal on absent targets and verify action effect via DOM or ROI perceptual diff.",
      action: "Day 3: Add truncation refusal checks and post-action ROI verification on compact targets."
    },
    {
      id: "canary-failover",
      title: "Active canary & failover routing",
      cs: "CS 14 / CS 19",
      href: "silent-gateway-quota-rot-and-canary-failover.html",
      desc: "Run a 1-tool synthetic canary that catches HTTP-200 quota rot and busy-vs-dead timeout confusion.",
      action: "Day 4: Replace bare /health pings with a synthetic tool-call canary + retry ladder."
    },
    {
      id: "trace-slo",
      title: "Trace correlation & stall alarms",
      cs: "CS 31 / CS 32",
      href: "otel-genai-trace-silent-zombie.html",
      desc: "Split TTFT into queue wait vs generation, measure TPOT p95, and alert on silent-zombie stalls.",
      action: "Day 4: Emit OTel GenAI span IDs and add a stall detector separating queue vs decode."
    },
    {
      id: "ci-repro",
      title: "Isolated, deterministic CI repro",
      cs: "CS 11 / CS 20",
      href: "test-suite-production-ledger-pollution-gate.html",
      desc: "Seed-pinned offline regression tests isolated from production state, queues, and append-only ledgers.",
      action: "Day 5: Redirect test paths to temp dirs and pin seed/fixtures for byte-exact CI replay."
    }
  ];

  var TRI_LABELS = [
    { val: 0, text: "Not yet" },
    { val: 1, text: "Partial" },
    { val: 2, text: "Verified" }
  ];

  var state = {
    role: "hiring-manager",
    risk: "judge-drift",
    scores: [0, 0, 0, 0, 0, 0, 0, 0]
  };

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "className") node.className = attrs[k];
        else if (k === "textContent") node.textContent = attrs[k];
        else node.setAttribute(k, attrs[k]);
      });
    }
    if (children) {
      children.forEach(function (c) {
        if (typeof c === "string") node.appendChild(document.createTextNode(c));
        else if (c) node.appendChild(c);
      });
    }
    return node;
  }

  function findById(list, id) {
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) return list[i];
    }
    return null;
  }

  function parseHash() {
    var raw = (window.location.hash || "").replace(/^#/, "");
    if (!raw) return;
    var parts = raw.split("&");
    var nextRole = null;
    var nextRisk = null;
    parts.forEach(function (p) {
      var eq = p.indexOf("=");
      if (eq === -1) return;
      var k = decodeURIComponent(p.slice(0, eq)).trim().toLowerCase();
      var v = decodeURIComponent(p.slice(eq + 1)).trim().toLowerCase();
      if (k === "role" && findById(ROLES, v)) nextRole = v;
      if (k === "risk" && findById(RISKS, v)) nextRisk = v;
    });
    if (nextRole) state.role = nextRole;
    if (nextRisk) state.risk = nextRisk;
  }

  function buildShareHash() {
    return "#role=" + encodeURIComponent(state.role) + "&risk=" + encodeURIComponent(state.risk);
  }

  function buildShareUrl() {
    var base = window.location.href.split("#")[0];
    return base + buildShareHash();
  }

  function syncHash() {
    var h = buildShareHash();
    try {
      if (window.location.hash !== h) {
        history.replaceState(null, "", h);
      }
    } catch (_e) {
      window.location.hash = h;
    }
  }

  function computeDiagnostic() {
    var raw = 0;
    for (var i = 0; i < state.scores.length; i++) {
      raw += state.scores[i] * 6.25;
    }
    var score = Math.round(raw);
    var band, desc, cls, estTier, colorHex;
    if (score < 30) {
      band = "Ad-Hoc / Blind Spots";
      desc = "High risk of silent false-passes, unmeasured drift, or blind HTTP-200 outages. Start with a negative-enriched baseline and isolated CI replay.";
      cls = "ck-band-pill";
      estTier = "Baseline negative-control & CI gate";
      colorHex = "#ff7b89";
    } else if (score < 60) {
      band = "Emerging / Uncalibrated";
      desc = "Spot checks exist, but release gates lack κ degeneracy checks, confidence intervals, or active fault canaries.";
      cls = "ck-band-pill ck-band-pill--emerging";
      estTier = "Production gate calibration";
      colorHex = "#f7b955";
    } else if (score < 85) {
      band = "Measured / Hardening";
      desc = "Core harnesses are in place; close remaining adversarial, grounding, or stall-detection gaps before scaling autonomous traffic.";
      cls = "ck-band-pill ck-band-pill--measured";
      estTier = "Hardening & adversarial coverage";
      colorHex = "#3ad6f2";
    } else {
      band = "Audit-Grade / Gate-Ready";
      desc = "Controls are reproducible, negative-tested, and drift-monitored. Shift focus to scheduled drift audits and new frontier failure modes.";
      cls = "ck-band-pill ck-band-pill--audit";
      estTier = "Continuous drift & frontier monitoring";
      colorHex = "#3ee0a8";
    }

    var sortedGaps = DIAGNOSTIC_ITEMS.map(function (item, idx) {
      return { item: item, val: state.scores[idx], idx: idx };
    }).sort(function (a, b) {
      if (a.val !== b.val) return a.val - b.val;
      return a.idx - b.idx;
    });

    return {
      score: score,
      band: band,
      desc: desc,
      cls: cls,
      estTier: estTier,
      colorHex: colorHex,
      sortedGaps: sortedGaps
    };
  }

  function renderMeterSvg(score, band, colorHex) {
    var host = document.getElementById("ck-meter-host");
    if (!host) return;
    var barX = 16;
    var barY = 24;
    var barW = 608;
    var barH = 16;
    var fillW = Math.max(0, Math.min(barW, Math.round((score / 100) * barW)));
    var svg =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 62" class="ck-meter-svg" role="img" aria-labelledby="ck-meter-title">' +
      '<title id="ck-meter-title">Eval-readiness maturity score ' + score + ' out of 100 (' + band + ')</title>' +
      '<rect x="' + barX + '" y="' + barY + '" width="' + barW + '" height="' + barH + '" rx="8" fill="#07090e" stroke="#233046" stroke-width="1.5"/>' +
      '<rect x="' + barX + '" y="' + barY + '" width="' + fillW + '" height="' + barH + '" rx="8" fill="' + colorHex + '"/>' +
      '<line x1="198" y1="20" x2="198" y2="44" stroke="#31425e" stroke-width="1.5"/>' +
      '<line x1="381" y1="20" x2="381" y2="44" stroke="#31425e" stroke-width="1.5"/>' +
      '<line x1="533" y1="20" x2="533" y2="44" stroke="#31425e" stroke-width="1.5"/>' +
      '<text x="16" y="57" fill="#95a5bd" font-family="ui-monospace,Menlo,monospace" font-size="11">0 Ad-Hoc</text>' +
      '<text x="198" y="57" fill="#95a5bd" font-family="ui-monospace,Menlo,monospace" font-size="11">30 Emerging</text>' +
      '<text x="381" y="57" fill="#95a5bd" font-family="ui-monospace,Menlo,monospace" font-size="11">60 Measured</text>' +
      '<text x="533" y="57" fill="#95a5bd" font-family="ui-monospace,Menlo,monospace" font-size="11">85 Audit-Grade</text>' +
      '<text x="624" y="15" text-anchor="end" fill="#eef2f8" font-family="ui-monospace,Menlo,monospace" font-size="12" font-weight="700">' + score + '/100</text>' +
      '</svg>';
    host.innerHTML = svg;
  }

  function renderSelectors() {
    var roleBtns = document.querySelectorAll("[data-role-id]");
    Array.prototype.forEach.call(roleBtns, function (btn) {
      var active = btn.getAttribute("data-role-id") === state.role;
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    var riskBtns = document.querySelectorAll("[data-risk-id]");
    Array.prototype.forEach.call(riskBtns, function (btn) {
      var active = btn.getAttribute("data-risk-id") === state.risk;
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function renderPlaylist() {
    var role = findById(ROLES, state.role) || ROLES[0];
    var risk = findById(RISKS, state.risk) || RISKS[0];
    var caseKeys = PLAYLIST_CASES[risk.id][role.id];
    var cases = caseKeys.map(function (k) { return CASE_STUDIES[k]; });
    var pg = PLAYGROUNDS[risk.id];
    var vid = VIDEOS[risk.id];

    var shareInput = document.getElementById("ck-share-url");
    if (shareInput) shareInput.value = buildShareUrl();

    var thesis = document.getElementById("ck-thesis");
    if (thesis) {
      thesis.textContent =
        role.label + " × " + risk.label + " — " + role.angle +
        " Recommended path: 3 verified case studies, 1 interactive lab, and 1 thirty-second explainer.";
    }

    var casesHost = document.getElementById("ck-playlist-cases");
    if (casesHost) {
      casesHost.innerHTML = "";
      cases.forEach(function (cs, idx) {
        casesHost.appendChild(
          el("article", { className: "ck-case-card" }, [
            el("div", { className: "ck-case-top" }, [
              el("span", { className: "ck-case-id", textContent: cs.id }),
              el("span", { className: "ck-case-rank", textContent: "Pick #" + (idx + 1) })
            ]),
            el("h3", { textContent: cs.title }),
            el("p", { textContent: cs.summary }),
            el("div", { className: "ck-case-metric", textContent: cs.metric }),
            el("a", { className: "ck-case-link", href: cs.href, textContent: "Read " + cs.id + " →" })
          ])
        );
      });
    }

    var extrasHost = document.getElementById("ck-playlist-extras");
    if (extrasHost) {
      extrasHost.innerHTML = "";
      extrasHost.appendChild(
        el("article", { className: "ck-extra-card" }, [
          el("span", { className: "ck-extra-tag", textContent: pg.tag }),
          el("h3", { textContent: pg.title }),
          el("p", { textContent: pg.desc }),
          el("div", { className: "ck-extra-links" }, [
            el("a", { className: "ck-btn ck-btn--cyan", href: pg.href, textContent: "Open Interactive Lab →" }),
            el("a", { className: "ck-btn", href: "benchmark-playgrounds.html", textContent: "All 4 SVG Labs" })
          ])
        ])
      );
      extrasHost.appendChild(
        el("article", { className: "ck-extra-card" }, [
          el("span", { className: "ck-extra-tag ck-extra-tag--am", textContent: "30s Explainer Video · " + vid.duration }),
          el("div", { className: "ck-video-row" }, [
            el("img", {
              className: "ck-video-thumb",
              src: vid.poster,
              width: "144",
              height: "81",
              loading: "lazy",
              alt: "Poster frame for 30-second explainer: " + vid.title
            }),
            el("div", null, [
              el("h3", { textContent: vid.title }),
              el("p", { textContent: vid.desc })
            ])
          ]),
          el("div", { className: "ck-extra-links" }, [
            el("a", { className: "ck-btn ck-btn--primary", href: "videos.html#" + vid.slug, textContent: "Watch on Video Hub →" }),
            el("a", { className: "ck-btn", href: "videos.html", textContent: "Browse 47 Videos" })
          ])
        ])
      );
    }

    // Sync Print Page 1
    var pRole = document.getElementById("ck-p-role");
    var pRisk = document.getElementById("ck-p-risk");
    var pThesis = document.getElementById("ck-p-thesis");
    var pUrl = document.getElementById("ck-p-share-url");
    var pCases = document.getElementById("ck-p-cases");
    var pPg = document.getElementById("ck-p-playground");
    var pVid = document.getElementById("ck-p-video");

    if (pRole) pRole.textContent = role.label;
    if (pRisk) pRisk.textContent = risk.label;
    if (pThesis) pThesis.textContent = role.angle + " Focus: " + risk.pain + ".";
    if (pUrl) pUrl.textContent = BASE_URL + "client-kit.html" + buildShareHash();
    if (pCases) {
      pCases.innerHTML = "";
      cases.forEach(function (cs, idx) {
        pCases.appendChild(
          el("tr", null, [
            el("td", { textContent: String(idx + 1) + ". " + cs.id }),
            el("td", { textContent: cs.title + " — " + cs.summary }),
            el("td", { textContent: cs.metric }),
            el("td", { textContent: cs.href })
          ])
        );
      });
    }
    if (pPg) {
      pPg.innerHTML = "";
      pPg.appendChild(el("strong", { textContent: "Interactive Playground: " + pg.title }));
      pPg.appendChild(el("div", { textContent: pg.desc }));
      pPg.appendChild(el("code", { textContent: BASE_URL + pg.href }));
    }
    if (pVid) {
      pVid.innerHTML = "";
      pVid.appendChild(el("strong", { textContent: "30s Explainer Video: " + vid.title + " (" + vid.duration + ")" }));
      pVid.appendChild(el("div", { textContent: vid.desc }));
      pVid.appendChild(el("code", { textContent: BASE_URL + "videos.html#" + vid.slug }));
    }
  }

  function renderDiagnostic() {
    var role = findById(ROLES, state.role) || ROLES[0];
    var risk = findById(RISKS, state.risk) || RISKS[0];
    var res = computeDiagnostic();

    var numEl = document.getElementById("ck-score-num");
    var bandEl = document.getElementById("ck-band-pill");
    var descEl = document.getElementById("ck-band-desc");
    var tierEl = document.getElementById("ck-est-tier");
    if (numEl) numEl.textContent = res.score + " / 100";
    if (bandEl) {
      bandEl.textContent = res.band;
      bandEl.className = res.cls;
    }
    if (descEl) descEl.textContent = res.desc;
    if (tierEl) tierEl.textContent = res.estTier;

    renderMeterSvg(res.score, res.band, res.colorHex);

    // Update tri-state buttons
    var triBtns = document.querySelectorAll("[data-diag-idx]");
    Array.prototype.forEach.call(triBtns, function (btn) {
      var idx = parseInt(btn.getAttribute("data-diag-idx"), 10);
      var val = parseInt(btn.getAttribute("data-val"), 10);
      btn.setAttribute("aria-pressed", state.scores[idx] === val ? "true" : "false");
    });

    // Build context-aware links to offline reproduction guide and MIT OSS tools
    var openGaps = res.sortedGaps.filter(function (g) { return g.val < 2; });
    var topGapNames = openGaps.slice(0, 2).map(function (g) { return g.item.title; });
    var painText = topGapNames.length > 0
      ? topGapNames.join(" & ") + " (" + risk.pain + ")"
      : risk.pain;
    var reproParams = new URLSearchParams();
    reproParams.set("focus", risk.sowPreset);
    reproParams.set("role", role.label);
    reproParams.set("gap", painText.slice(0, 175));
    var sowHref = "eval-reproduction-guide.html?" + reproParams.toString();

    var estParams = new URLSearchParams();
    estParams.set("source", "client-kit");
    estParams.set("score", String(res.score));
    var estHref = "oss-tools-hub.html#" + estParams.toString();

    var sowLink = document.getElementById("ck-sow-handoff");
    if (sowLink) sowLink.setAttribute("href", sowHref);
    var estLink = document.getElementById("ck-est-handoff");
    if (estLink) estLink.setAttribute("href", estHref);

    // Screen Week-1 remediation table
    var remBody = document.getElementById("ck-rem-body");
    if (remBody) {
      remBody.innerHTML = "";
      res.sortedGaps.slice(0, 6).forEach(function (entry) {
        var prioLabel, prioCls, statusLabel;
        if (entry.val === 0) {
          prioLabel = "P0 · Gap";
          prioCls = "ck-prio ck-prio--high";
          statusLabel = "Not yet";
        } else if (entry.val === 1) {
          prioLabel = "P1 · Tighten";
          prioCls = "ck-prio ck-prio--med";
          statusLabel = "Partial";
        } else {
          prioLabel = "Maintain";
          prioCls = "ck-prio ck-prio--ok";
          statusLabel = "Verified";
        }
        remBody.appendChild(
          el("tr", null, [
            el("td", null, [el("span", { className: prioCls, textContent: prioLabel })]),
            el("td", { textContent: entry.item.title + " (" + statusLabel + ")" }),
            el("td", { textContent: entry.val === 2 ? "Keep regression gate pinned in CI; review quarterly." : entry.item.action }),
            el("td", null, [el("a", { href: entry.item.href, textContent: entry.item.cs })])
          ])
        );
      });
    }

    // Sync Print Page 2
    var pScore = document.getElementById("ck-p-score");
    var pBand = document.getElementById("ck-p-band");
    var pTier = document.getElementById("ck-p-tier");
    var pDiag = document.getElementById("ck-p-diag-body");
    var pRem = document.getElementById("ck-p-rem-body");
    var pSow = document.getElementById("ck-p-sow-url");

    if (pScore) pScore.textContent = res.score + " / 100";
    if (pBand) pBand.textContent = res.band + " — " + res.desc;
    if (pTier) pTier.textContent = res.estTier;
    if (pSow) pSow.textContent = BASE_URL + sowHref;

    if (pDiag) {
      pDiag.innerHTML = "";
      DIAGNOSTIC_ITEMS.forEach(function (item, idx) {
        var v = state.scores[idx];
        var label = v === 2 ? "Verified (12.5)" : (v === 1 ? "Partial (6.25)" : "Not yet (0)");
        pDiag.appendChild(
          el("tr", null, [
            el("td", { textContent: String(idx + 1) + ". " + item.title }),
            el("td", { textContent: item.cs }),
            el("td", { textContent: label }),
            el("td", { textContent: v === 2 ? "Control verified — maintain in CI" : item.action })
          ])
        );
      });
    }

    if (pRem) {
      pRem.innerHTML = "";
      var topWeek1 = (openGaps.length > 0 ? openGaps : res.sortedGaps).slice(0, 5);
      topWeek1.forEach(function (entry, i) {
        pRem.appendChild(
          el("li", {
            textContent: "Day " + (i + 1) + ": [" + entry.item.cs + "] " + entry.item.title + " — " +
              (entry.val === 2 ? "Audit regression drift & pin seed." : entry.item.action.replace(/^Day \d:\s*/, ""))
          })
        );
      });
    }
  }

  function buildDiagnosticCards() {
    var host = document.getElementById("ck-diag-list");
    if (!host) return;
    host.innerHTML = "";
    DIAGNOSTIC_ITEMS.forEach(function (item, idx) {
      var group = el("div", { className: "ck-tri-group", role: "group", "aria-label": item.title + " readiness status" });
      TRI_LABELS.forEach(function (opt) {
        var btn = el("button", {
          type: "button",
          className: "ck-tri-btn",
          "data-diag-idx": String(idx),
          "data-val": String(opt.val),
          "aria-pressed": state.scores[idx] === opt.val ? "true" : "false",
          textContent: opt.text
        });
        btn.addEventListener("click", function () {
          state.scores[idx] = opt.val;
          renderDiagnostic();
        });
        group.appendChild(btn);
      });
      host.appendChild(
        el("article", { className: "ck-diag-item" }, [
          el("div", { className: "ck-diag-item-head" }, [
            el("h3", { className: "ck-diag-item-title", textContent: (idx + 1) + ". " + item.title }),
            el("a", { className: "ck-diag-cs", href: item.href, textContent: item.cs })
          ]),
          el("p", { textContent: item.desc }),
          group
        ])
      );
    });
  }

  function wireArrowGroup(buttons, onPick) {
    Array.prototype.forEach.call(buttons, function (btn, idx) {
      btn.addEventListener("click", function () {
        onPick(btn);
      });
      btn.addEventListener("keydown", function (e) {
        var next = -1;
        if (e.key === "ArrowRight" || e.key === "ArrowDown") next = (idx + 1) % buttons.length;
        else if (e.key === "ArrowLeft" || e.key === "ArrowUp") next = (idx - 1 + buttons.length) % buttons.length;
        else if (e.key === "Home") next = 0;
        else if (e.key === "End") next = buttons.length - 1;
        if (next >= 0) {
          e.preventDefault();
          buttons[next].focus();
          onPick(buttons[next]);
        }
      });
    });
  }

  function announce(id, msg) {
    var elMsg = document.getElementById(id);
    if (elMsg) elMsg.textContent = msg;
  }

  function copyText(text, statusId, label) {
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand("copy");
        announce(statusId, "Copied " + label + ".");
      } catch (_e) {
        announce(statusId, "Select and copy the URL manually.");
      }
      document.body.removeChild(ta);
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(text).then(function () {
        announce(statusId, "Copied " + label + ".");
      }, fallback);
    } else {
      fallback();
    }
  }

  function init() {
    parseHash();
    buildDiagnosticCards();

    var roleBtns = document.querySelectorAll("[data-role-id]");
    wireArrowGroup(roleBtns, function (btn) {
      var id = btn.getAttribute("data-role-id");
      if (!findById(ROLES, id)) return;
      state.role = id;
      syncHash();
      renderSelectors();
      renderPlaylist();
      renderDiagnostic();
    });

    var riskBtns = document.querySelectorAll("[data-risk-id]");
    wireArrowGroup(riskBtns, function (btn) {
      var id = btn.getAttribute("data-risk-id");
      if (!findById(RISKS, id)) return;
      state.risk = id;
      syncHash();
      renderSelectors();
      renderPlaylist();
      renderDiagnostic();
    });

    var copyBtn = document.getElementById("ck-copy-share");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        copyText(buildShareUrl(), "ck-share-status", "share link (" + buildShareHash() + ")");
      });
    }

    var printBtns = document.querySelectorAll("[data-action='print']");
    Array.prototype.forEach.call(printBtns, function (pb) {
      pb.addEventListener("click", function () {
        window.print();
      });
    });

    var presetEarly = document.getElementById("ck-preset-early");
    if (presetEarly) {
      presetEarly.addEventListener("click", function () {
        state.scores = [1, 0, 0, 1, 0, 0, 1, 1];
        renderDiagnostic();
        announce("ck-diag-status", "Loaded sample: Early Pilot (25/100).");
      });
    }

    var presetPre = document.getElementById("ck-preset-prelaunch");
    if (presetPre) {
      presetPre.addEventListener("click", function () {
        state.scores = [2, 1, 1, 2, 1, 1, 1, 1];
        renderDiagnostic();
        announce("ck-diag-status", "Loaded sample: Pre-Launch Team (63/100).");
      });
    }

    var presetReset = document.getElementById("ck-preset-reset");
    if (presetReset) {
      presetReset.addEventListener("click", function () {
        state.scores = [0, 0, 0, 0, 0, 0, 0, 0];
        renderDiagnostic();
        announce("ck-diag-status", "Reset diagnostic to 0/100.");
      });
    }

    window.addEventListener("hashchange", function () {
      parseHash();
      renderSelectors();
      renderPlaylist();
      renderDiagnostic();
    });

    renderSelectors();
    renderPlaylist();
    renderDiagnostic();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
