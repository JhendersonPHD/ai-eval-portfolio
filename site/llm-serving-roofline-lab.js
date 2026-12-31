/* ===========================================================================
   llm-serving-roofline-lab.js — Zero-CDN interactive NVFP4 / DFlash-2 /
   R9700 / DGX-class inference roofline & KV-cache simulator.
   Exact equation parity with tools/llm_serving_roofline.py.
   =========================================================================== */
(function () {
  "use strict";

  var GIB = Math.pow(1024, 3);

  var PROFILES = [
    {
      id: "r9700_dflash2",
      name: "R9700 + DFlash-2 (RDNA4 32 GB MoE)",
      shortLabel: "R9700 + DFlash-2",
      stackTag: "RDNA4 · Q4/FP8 MoE · DFlash-2",
      color: "#3ee0a8",
      vramGib: 32.0,
      bandwidthGbps: 640.0,
      peakTflops: 192.0,
      activeParamsB: 3.0,
      weightDtypeBytes: 0.55,
      activeWeightsGib: 17.5,
      runtimeOverheadGib: 1.2,
      numLayers: 40,
      numQHeads: 32,
      numKvHeads: 8,
      headDim: 128,
      kvDtypeBytes: 1.0,
      specDecodeMaxBoost: 1.85,
      prefillEfficiency: 0.58,
      decodeEfficiency: 0.72,
      baseDispatchMs: 14.0,
      notes: "35B-A3B sparse MoE with NVMe PLE offload, unified FP8 KV pool, and DFlash-2 speculative decoding."
    },
    {
      id: "nvfp4_workstation",
      name: "NVFP4 Workstation (32 GB · 1.79 TB/s)",
      shortLabel: "NVFP4 32 GB",
      stackTag: "Blackwell · NVFP4 · FP8 KV",
      color: "#3ad6f2",
      vramGib: 32.0,
      bandwidthGbps: 1792.0,
      peakTflops: 838.0,
      activeParamsB: 8.0,
      weightDtypeBytes: 0.55,
      activeWeightsGib: 18.2,
      runtimeOverheadGib: 1.4,
      numLayers: 36,
      numQHeads: 32,
      numKvHeads: 8,
      headDim: 128,
      kvDtypeBytes: 1.0,
      specDecodeMaxBoost: 1.45,
      prefillEfficiency: 0.66,
      decodeEfficiency: 0.76,
      baseDispatchMs: 9.5,
      notes: "High-bandwidth 32 GB Blackwell-class workstation running NVFP4 weights with FP8 paged KV cache."
    },
    {
      id: "dgx_spark_nvfp4",
      name: "DGX Spark-Class Unified NVFP4 (128 GB)",
      shortLabel: "DGX Spark NVFP4",
      stackTag: "Unified 128 GB · NVFP4 · Long-Ctx",
      color: "#f7b955",
      vramGib: 128.0,
      bandwidthGbps: 273.0,
      peakTflops: 500.0,
      activeParamsB: 8.0,
      weightDtypeBytes: 0.55,
      activeWeightsGib: 42.0,
      runtimeOverheadGib: 4.0,
      numLayers: 64,
      numQHeads: 64,
      numKvHeads: 8,
      headDim: 128,
      kvDtypeBytes: 1.0,
      specDecodeMaxBoost: 1.35,
      prefillEfficiency: 0.60,
      decodeEfficiency: 0.74,
      baseDispatchMs: 16.0,
      notes: "128 GB coherent unified-memory desktop supercomputer: huge KV headroom, lower memory bandwidth ceiling."
    },
    {
      id: "dgx_b200_nvfp4",
      name: "DGX B200-Class NVFP4 Server (180 GB · 8 TB/s)",
      shortLabel: "DGX B200 NVFP4",
      stackTag: "HBM3e · NVFP4 Tensor · High-Batch",
      color: "#95a5bd",
      vramGib: 180.0,
      bandwidthGbps: 8000.0,
      peakTflops: 4480.0,
      activeParamsB: 14.0,
      weightDtypeBytes: 0.55,
      activeWeightsGib: 54.0,
      runtimeOverheadGib: 6.0,
      numLayers: 64,
      numQHeads: 64,
      numKvHeads: 8,
      headDim: 128,
      kvDtypeBytes: 1.0,
      specDecodeMaxBoost: 1.30,
      prefillEfficiency: 0.70,
      decodeEfficiency: 0.78,
      baseDispatchMs: 6.0,
      notes: "Datacenter HBM3e NVFP4 node built for high-concurrency serving with deep prefix-cache headroom."
    }
  ];

  var SWEEP_CONCURRENCIES = [1, 2, 4, 6, 8, 12, 16, 24, 32];

  var state = {
    presetId: "r9700_dflash2",
    contextTokens: 32768,
    concurrency: 4,
    prefixHitPct: 85,
    outputTokens: 512,
    decodeShare: 0.70
  };

  function kvBytesPerToken(p) {
    return 2.0 * p.numLayers * p.numKvHeads * p.headDim * p.kvDtypeBytes;
  }

  function rooflineKnee(p) {
    return (p.peakTflops * 1e12) / (p.bandwidthGbps * 1e9);
  }

  function evaluatePoint(p, ctx, conc, hitPct, outTok, decShare) {
    var hitFrac = Math.max(0.0, Math.min(0.99, hitPct / 100.0));
    var kvBpt = kvBytesPerToken(p);
    var sharedPrefix = ctx * hitFrac;
    var unsharedPrompt = ctx * (1.0 - hitFrac);
    var perStreamUnshared = unsharedPrompt + outTok;

    var sharedKvGib = (sharedPrefix * kvBpt) / GIB;
    var unsharedKvGib = (conc * perStreamUnshared * kvBpt) / GIB;
    var kvTotalGib = sharedKvGib + unsharedKvGib;
    var totalVramGib = p.activeWeightsGib + kvTotalGib + p.runtimeOverheadGib;
    var headroomGib = p.vramGib - totalVramGib;

    var vramStatus = headroomGib < 0 ? "OOM_EVICTION_RISK" : (headroomGib < 2.0 ? "TIGHT_HEADROOM" : "HEALTHY");
    var knee = rooflineKnee(p);

    var meanSeqLen = ctx + 0.5 * outTok;
    var weightBytesRead = p.activeParamsB * 1e9 * p.weightDtypeBytes;
    var kvBytesRead = conc * meanSeqLen * kvBpt;
    var totalBytesStep = weightBytesRead + kvBytesRead;

    var projFlops = 2.0 * p.activeParamsB * 1e9 * conc;
    var attnFlops = 4.0 * p.numLayers * p.numQHeads * p.headDim * conc * meanSeqLen;
    var decodeFlopsStep = projFlops + attnFlops;

    var ai = decodeFlopsStep / Math.max(1.0, totalBytesStep);
    var regime = ai >= knee ? "COMPUTE_BOUND" : "MEMORY_BOUND";

    var bwBytesS = p.bandwidthGbps * 1e9 * p.decodeEfficiency;
    var compFlopsS = p.peakTflops * 1e12 * p.decodeEfficiency;
    var baseStepsS = Math.min(bwBytesS / Math.max(1.0, totalBytesStep), compFlopsS / Math.max(1.0, decodeFlopsStep));

    var specTaper = 1.0 / (1.0 + 0.18 * (conc - 1));
    var effSpecBoost = 1.0 + (p.specDecodeMaxBoost - 1.0) * specTaper;
    var batchFactor = 0.55 + 0.45 * decShare;
    var rawAggTokS = baseStepsS * conc * effSpecBoost * batchFactor;

    var evictionPenalty = 1.0;
    if (headroomGib < 0.0) {
      var overflowRatio = Math.abs(headroomGib) / Math.max(1.0, p.vramGib);
      evictionPenalty = Math.max(0.18, 1.0 / (1.0 + 4.5 * overflowRatio));
    }

    var steadyAggTokS = rawAggTokS * evictionPenalty;
    var perStreamTokS = steadyAggTokS / conc;

    var uncachedPrefill = Math.max(1.0, unsharedPrompt);
    var prefillFlops =
      2.0 * p.activeParamsB * 1e9 * uncachedPrefill +
      4.0 * p.numLayers * p.numQHeads * p.headDim * uncachedPrefill * (0.5 * ctx);
    var prefillMs = (prefillFlops / (p.peakTflops * 1e12 * p.prefillEfficiency)) * 1000.0;
    var queueContention = 1.0 + 0.12 * (conc - 1) * decShare;
    var evictionTtftMult = headroomGib < 0.0 ? (1.0 / evictionPenalty) : 1.0;
    var ttftMs = (p.baseDispatchMs + prefillMs * queueContention) * evictionTtftMult;

    var decodeTimeS = outTok / Math.max(0.1, perStreamTokS);
    var turnServiceS = ttftMs / 1000.0 + decodeTimeS;
    var turnsPerHr = (3600.0 * conc) / Math.max(0.01, turnServiceS);
    var attainableTflops = Math.min(
      p.peakTflops,
      (decodeFlopsStep * baseStepsS * effSpecBoost * batchFactor * evictionPenalty) / 1e12
    );

    return {
      profile: p,
      sharedKvGib: sharedKvGib,
      unsharedKvGib: unsharedKvGib,
      kvTotalGib: kvTotalGib,
      totalVramGib: totalVramGib,
      headroomGib: headroomGib,
      vramStatus: vramStatus,
      kvKibPerTok: kvBpt / 1024.0,
      knee: knee,
      ai: ai,
      regime: regime,
      effSpecBoost: effSpecBoost,
      steadyAggTokS: steadyAggTokS,
      perStreamTokS: perStreamTokS,
      ttftMs: ttftMs,
      turnServiceS: turnServiceS,
      turnsPerHr: turnsPerHr,
      evictionPenalty: evictionPenalty,
      attainableTflops: attainableTflops
    };
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtInt(n) {
    return Math.round(n).toLocaleString("en-US");
  }

  function fmtNum(n, d) {
    return Number(n).toFixed(d == null ? 1 : d);
  }

  function getActiveProfile() {
    for (var i = 0; i < PROFILES.length; i++) {
      if (PROFILES[i].id === state.presetId) return PROFILES[i];
    }
    return PROFILES[0];
  }

  function renderRooflineSvg(results, activeRes) {
    var W = 580;
    var H = 310;
    var pad = { l: 58, r: 22, t: 22, b: 44 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var minLogX = Math.log10(0.5);
    var maxLogX = Math.log10(4096);
    var minLogY = Math.log10(1.0);
    var maxLogY = Math.log10(6000);

    function mapX(ai) {
      var lx = Math.log10(Math.max(0.5, Math.min(4096, ai)));
      return pad.l + ((lx - minLogX) / (maxLogX - minLogX)) * pw;
    }

    function mapY(tf) {
      var ly = Math.log10(Math.max(1.0, Math.min(6000, tf)));
      return pad.t + ph - ((ly - minLogY) / (maxLogY - minLogY)) * ph;
    }

    var parts = [];
    parts.push('<svg id="rf-roofline-svg" viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Log-log compute versus memory-bandwidth roofline across all four hardware profiles with current decode operating point">');
    parts.push('<rect x="' + pad.l + '" y="' + pad.t + '" width="' + pw + '" height="' + ph + '" fill="#0b1018" rx="6"/>');

    var xTicks = [1, 4, 16, 64, 256, 1024, 4096];
    for (var xi = 0; xi < xTicks.length; xi++) {
      var x = mapX(xTicks[xi]);
      parts.push('<line x1="' + x.toFixed(1) + '" y1="' + pad.t + '" x2="' + x.toFixed(1) + '" y2="' + (pad.t + ph) + '" stroke="#1e2a3d" stroke-width="1"/>');
      parts.push('<text x="' + x.toFixed(1) + '" y="' + (H - 22) + '" text-anchor="middle" fill="#95a5bd" font-size="10.5" font-family="ui-monospace,monospace">' + xTicks[xi] + '</text>');
    }
    var yTicks = [1, 10, 100, 1000, 5000];
    for (var yi = 0; yi < yTicks.length; yi++) {
      var y = mapY(yTicks[yi]);
      parts.push('<line x1="' + pad.l + '" y1="' + y.toFixed(1) + '" x2="' + (pad.l + pw) + '" y2="' + y.toFixed(1) + '" stroke="#1e2a3d" stroke-width="1"/>');
      parts.push('<text x="' + (pad.l - 8) + '" y="' + (y + 3.5).toFixed(1) + '" text-anchor="end" fill="#95a5bd" font-size="10.5" font-family="ui-monospace,monospace">' + yTicks[yi] + '</text>');
    }

    // Plot roofline ceilings for all 4 profiles
    for (var pi = 0; pi < PROFILES.length; pi++) {
      var p = PROFILES[pi];
      var isAct = p.id === activeRes.profile.id;
      var k = rooflineKnee(p);
      var x0 = mapX(0.5);
      var y0 = mapY((0.5 * p.bandwidthGbps) / 1000.0);
      var xk = mapX(k);
      var yk = mapY(p.peakTflops);
      var x1 = mapX(4096);
      var pathD = "M " + x0.toFixed(1) + " " + y0.toFixed(1) + " L " + xk.toFixed(1) + " " + yk.toFixed(1) + " L " + x1.toFixed(1) + " " + yk.toFixed(1);
      parts.push('<path d="' + pathD + '" fill="none" stroke="' + p.color + '" stroke-width="' + (isAct ? "2.8" : "1.5") + '" stroke-opacity="' + (isAct ? "1" : "0.45") + '"/>');
      if (isAct) {
        parts.push('<line x1="' + xk.toFixed(1) + '" y1="' + yk.toFixed(1) + '" x2="' + xk.toFixed(1) + '" y2="' + (pad.t + ph) + '" stroke="' + p.color + '" stroke-dasharray="4 4" stroke-width="1.2" stroke-opacity="0.7"/>');
        parts.push('<circle cx="' + xk.toFixed(1) + '" cy="' + yk.toFixed(1) + '" r="4.5" fill="#07090e" stroke="' + p.color + '" stroke-width="2"/>');
        parts.push('<text x="' + Math.min(pad.l + pw - 8, xk + 6).toFixed(1) + '" y="' + Math.max(pad.t + 14, yk - 7).toFixed(1) + '" fill="' + p.color + '" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">Knee ' + fmtNum(k, 0) + ' F/B</text>');
      }
    }

    // Active operating point marker
    var opX = mapX(activeRes.ai);
    var opY = mapY(Math.max(1.0, activeRes.attainableTflops));
    parts.push('<circle cx="' + opX.toFixed(1) + '" cy="' + opY.toFixed(1) + '" r="7" fill="rgba(62,224,168,0.22)" stroke="#eef2f8" stroke-width="2"/>');
    parts.push('<circle cx="' + opX.toFixed(1) + '" cy="' + opY.toFixed(1) + '" r="3" fill="#eef2f8"/>');
    var labelAnchor = opX > pad.l + pw * 0.65 ? "end" : "start";
    var labelDx = labelAnchor === "end" ? -11 : 11;
    parts.push('<text x="' + (opX + labelDx).toFixed(1) + '" y="' + (opY - 8).toFixed(1) + '" text-anchor="' + labelAnchor + '" fill="#eef2f8" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">Decode (' + fmtNum(activeRes.ai, 1) + ' F/B · ' + fmtNum(activeRes.attainableTflops, 1) + ' TF)</text>');

    parts.push('<text x="' + (pad.l + pw / 2).toFixed(1) + '" y="' + (H - 5) + '" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="ui-monospace,monospace">Arithmetic Intensity (FLOP / Byte, log10)</text>');
    parts.push('<text x="15" y="' + (pad.t + ph / 2).toFixed(1) + '" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="ui-monospace,monospace" transform="rotate(-90 15 ' + (pad.t + ph / 2).toFixed(1) + ')">Attainable TFLOP/s (log10)</text>');
    parts.push('</svg>');
    return parts.join("");
  }

  function renderSweepSvg(activeProfile) {
    var W = 580;
    var H = 310;
    var pad = { l: 58, r: 58, t: 24, b: 44 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;

    var pts = SWEEP_CONCURRENCIES.map(function (c) {
      return {
        c: c,
        res: evaluatePoint(activeProfile, state.contextTokens, c, state.prefixHitPct, state.outputTokens, state.decodeShare)
      };
    });

    var maxTok = 10;
    var maxTtft = 50;
    var oomStartC = null;
    for (var i = 0; i < pts.length; i++) {
      if (pts[i].res.steadyAggTokS > maxTok) maxTok = pts[i].res.steadyAggTokS;
      if (pts[i].res.ttftMs > maxTtft) maxTtft = pts[i].res.ttftMs;
      if (oomStartC === null && pts[i].res.headroomGib < 0) oomStartC = pts[i].c;
    }
    maxTok *= 1.12;
    maxTtft *= 1.15;

    function mapX(c) {
      return pad.l + ((c - 1) / 31.0) * pw;
    }

    function mapYTok(v) {
      return pad.t + ph - (v / maxTok) * ph;
    }

    function mapYTtft(v) {
      return pad.t + ph - (v / maxTtft) * ph;
    }

    var parts = [];
    parts.push('<svg id="rf-sweep-svg" viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Concurrency sweep from 1 to 32 streams comparing aggregate steady-state tokens per second against time-to-first-token latency">');
    parts.push('<rect x="' + pad.l + '" y="' + pad.t + '" width="' + pw + '" height="' + ph + '" fill="#0b1018" rx="6"/>');

    if (oomStartC !== null) {
      var oomX = mapX(oomStartC);
      parts.push('<rect x="' + oomX.toFixed(1) + '" y="' + pad.t + '" width="' + (pad.l + pw - oomX).toFixed(1) + '" height="' + ph + '" fill="rgba(255,123,137,0.12)"/>');
      parts.push('<text x="' + (pad.l + pw - 8).toFixed(1) + '" y="' + (pad.t + 15) + '" text-anchor="end" fill="#ff7b89" font-size="10" font-weight="700" font-family="ui-monospace,monospace">VRAM OOM Zone</text>');
    }

    for (var g = 0; g <= 4; g++) {
      var gy = pad.t + (ph * g) / 4;
      var tokLabel = Math.round(maxTok * (1 - g / 4));
      var ttftLabel = Math.round(maxTtft * (1 - g / 4));
      parts.push('<line x1="' + pad.l + '" y1="' + gy.toFixed(1) + '" x2="' + (pad.l + pw) + '" y2="' + gy.toFixed(1) + '" stroke="#1e2a3d" stroke-width="1"/>');
      parts.push('<text x="' + (pad.l - 7) + '" y="' + (gy + 3.5).toFixed(1) + '" text-anchor="end" fill="#3ee0a8" font-size="10" font-family="ui-monospace,monospace">' + fmtInt(tokLabel) + '</text>');
      parts.push('<text x="' + (pad.l + pw + 7) + '" y="' + (gy + 3.5).toFixed(1) + '" text-anchor="start" fill="#f7b955" font-size="10" font-family="ui-monospace,monospace">' + fmtInt(ttftLabel) + '</text>');
    }

    var xLabels = [1, 4, 8, 16, 24, 32];
    for (var xi = 0; xi < xLabels.length; xi++) {
      var cx = mapX(xLabels[xi]);
      parts.push('<text x="' + cx.toFixed(1) + '" y="' + (H - 22) + '" text-anchor="middle" fill="#95a5bd" font-size="10.5" font-family="ui-monospace,monospace">' + xLabels[xi] + '</text>');
    }

    var tokPath = [];
    var ttftPath = [];
    for (var j = 0; j < pts.length; j++) {
      var px = mapX(pts[j].c);
      var pyTok = mapYTok(pts[j].res.steadyAggTokS);
      var pyTtft = mapYTtft(pts[j].res.ttftMs);
      tokPath.push((j === 0 ? "M " : "L ") + px.toFixed(1) + " " + pyTok.toFixed(1));
      ttftPath.push((j === 0 ? "M " : "L ") + px.toFixed(1) + " " + pyTtft.toFixed(1));
    }

    parts.push('<path d="' + tokPath.join(" ") + '" fill="none" stroke="#3ee0a8" stroke-width="2.6"/>');
    parts.push('<path d="' + ttftPath.join(" ") + '" fill="none" stroke="#f7b955" stroke-width="2.2" stroke-dasharray="6 4"/>');

    // Vertical cursor at active concurrency
    var curX = mapX(state.concurrency);
    var curRes = evaluatePoint(activeProfile, state.contextTokens, state.concurrency, state.prefixHitPct, state.outputTokens, state.decodeShare);
    parts.push('<line x1="' + curX.toFixed(1) + '" y1="' + pad.t + '" x2="' + curX.toFixed(1) + '" y2="' + (pad.t + ph) + '" stroke="#3ad6f2" stroke-width="1.4" stroke-dasharray="3 3"/>');
    parts.push('<circle cx="' + curX.toFixed(1) + '" cy="' + mapYTok(curRes.steadyAggTokS).toFixed(1) + '" r="5" fill="#3ee0a8" stroke="#07090e" stroke-width="1.8"/>');
    parts.push('<circle cx="' + curX.toFixed(1) + '" cy="' + mapYTtft(curRes.ttftMs).toFixed(1) + '" r="5" fill="#f7b955" stroke="#07090e" stroke-width="1.8"/>');

    parts.push('<text x="' + (pad.l + pw / 2).toFixed(1) + '" y="' + (H - 5) + '" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="ui-monospace,monospace">Active Concurrency (Simultaneous Streams 1..32)</text>');
    parts.push('<text x="14" y="' + (pad.t + ph / 2).toFixed(1) + '" text-anchor="middle" fill="#3ee0a8" font-size="10.5" font-family="ui-monospace,monospace" transform="rotate(-90 14 ' + (pad.t + ph / 2).toFixed(1) + ')">Aggregate tok/s</text>');
    parts.push('<text x="' + (W - 12) + '" y="' + (pad.t + ph / 2).toFixed(1) + '" text-anchor="middle" fill="#f7b955" font-size="10.5" font-family="ui-monospace,monospace" transform="rotate(90 ' + (W - 12) + ' ' + (pad.t + ph / 2).toFixed(1) + ')">TTFT (ms)</text>');
    parts.push('</svg>');
    return parts.join("");
  }

  function renderVramBarSvg(res) {
    var W = 580;
    var H = 92;
    var pad = { l: 14, r: 14, t: 18, b: 26 };
    var bw = W - pad.l - pad.r;
    var barH = 30;
    var scaleMax = Math.max(res.profile.vramGib, res.totalVramGib * 1.05);

    function px(gib) {
      return (gib / scaleMax) * bw;
    }

    var wWeights = px(res.profile.activeWeightsGib);
    var wShared = px(res.sharedKvGib);
    var wUnshared = px(res.unsharedKvGib);
    var wOver = px(res.profile.runtimeOverheadGib);
    var capX = pad.l + px(res.profile.vramGib);

    var parts = [];
    parts.push('<svg id="rf-vram-svg" viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="VRAM footprint breakdown showing weights, shared prefix KV cache, unshared stream KV cache, and runtime overhead versus hardware capacity">');
    parts.push('<rect x="' + pad.l + '" y="' + pad.t + '" width="' + bw + '" height="' + barH + '" rx="6" fill="#0b1018" stroke="#233046"/>');
    var x = pad.l;
    parts.push('<rect x="' + x.toFixed(1) + '" y="' + pad.t + '" width="' + wWeights.toFixed(1) + '" height="' + barH + '" fill="#3ad6f2" rx="4"/>');
    x += wWeights;
    parts.push('<rect x="' + x.toFixed(1) + '" y="' + pad.t + '" width="' + wShared.toFixed(1) + '" height="' + barH + '" fill="#3ee0a8"/>');
    x += wShared;
    parts.push('<rect x="' + x.toFixed(1) + '" y="' + pad.t + '" width="' + wUnshared.toFixed(1) + '" height="' + barH + '" fill="#f7b955"/>');
    x += wUnshared;
    parts.push('<rect x="' + x.toFixed(1) + '" y="' + pad.t + '" width="' + wOver.toFixed(1) + '" height="' + barH + '" fill="#95a5bd"/>');

    parts.push('<line x1="' + capX.toFixed(1) + '" y1="' + (pad.t - 5) + '" x2="' + capX.toFixed(1) + '" y2="' + (pad.t + barH + 5) + '" stroke="' + (res.headroomGib < 0 ? "#ff7b89" : "#eef2f8") + '" stroke-width="2" stroke-dasharray="3 2"/>');
    parts.push('<text x="' + Math.min(W - 8, capX).toFixed(1) + '" y="' + (H - 7) + '" text-anchor="' + (capX > W * 0.72 ? "end" : "middle") + '" fill="' + (res.headroomGib < 0 ? "#ff7b89" : "#eef2f8") + '" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">Capacity: ' + fmtNum(res.profile.vramGib, 0) + ' GiB · Used: ' + fmtNum(res.totalVramGib, 2) + ' GiB (' + (res.headroomGib >= 0 ? "+" : "") + fmtNum(res.headroomGib, 2) + ' GiB)</text>');
    parts.push('</svg>');
    return parts.join("");
  }

  function renderAll() {
    var activeProfile = getActiveProfile();
    var comparisons = PROFILES.map(function (p) {
      return evaluatePoint(p, state.contextTokens, state.concurrency, state.prefixHitPct, state.outputTokens, state.decodeShare);
    });
    var activeRes = comparisons.filter(function (r) { return r.profile.id === activeProfile.id; })[0];

    // Update slider readouts
    document.getElementById("rf-ctx-val").textContent = fmtInt(state.contextTokens) + " tok";
    document.getElementById("rf-conc-val").textContent = state.concurrency + (state.concurrency === 1 ? " stream" : " streams");
    document.getElementById("rf-hit-val").textContent = state.prefixHitPct + "%";
    document.getElementById("rf-out-val").textContent = fmtInt(state.outputTokens) + " tok";
    document.getElementById("rf-decode-val").textContent = Math.round(state.decodeShare * 100) + "%";

    // Update preset buttons
    var btns = document.querySelectorAll("[data-rf-preset]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", btns[i].getAttribute("data-rf-preset") === state.presetId ? "true" : "false");
    }

    // Update badges
    var regimeBadge = document.getElementById("rf-regime-badge");
    regimeBadge.textContent = activeRes.regime === "COMPUTE_BOUND" ? "COMPUTE-BOUND" : "MEMORY-BOUND";
    regimeBadge.className = "rf-badge " + (activeRes.regime === "COMPUTE_BOUND" ? "rf-badge--info" : "rf-badge--warn");

    var vramBadge = document.getElementById("rf-vram-badge");
    if (activeRes.vramStatus === "OOM_EVICTION_RISK") {
      vramBadge.textContent = "OOM / EVICTION RISK";
      vramBadge.className = "rf-badge rf-badge--danger";
    } else if (activeRes.vramStatus === "TIGHT_HEADROOM") {
      vramBadge.textContent = "TIGHT VRAM (<2 GiB)";
      vramBadge.className = "rf-badge rf-badge--warn";
    } else {
      vramBadge.textContent = "VRAM HEALTHY";
      vramBadge.className = "rf-badge rf-badge--ok";
    }

    document.getElementById("rf-profile-notes").textContent = activeProfile.notes;

    // Update KPI cards
    var vramValClass = activeRes.headroomGib < 0 ? "rf-kpi-val rf-kpi-val--rd" : (activeRes.headroomGib < 2 ? "rf-kpi-val rf-kpi-val--am" : "rf-kpi-val rf-kpi-val--em");
    var kpiHtml = [
      '<div class="rf-kpi"><span class="rf-kpi-label">KV Cache Footprint</span><span class="' + vramValClass + '">' + fmtNum(activeRes.kvTotalGib, 2) + ' GiB</span><span class="rf-kpi-note">Total ' + fmtNum(activeRes.totalVramGib, 2) + ' / ' + fmtNum(activeProfile.vramGib, 0) + ' GiB (' + fmtNum(activeRes.kvKibPerTok, 1) + ' KiB/tok)</span></div>',
      '<div class="rf-kpi"><span class="rf-kpi-label">Roofline Knee</span><span class="rf-kpi-val rf-kpi-val--cy">' + fmtNum(activeRes.knee, 1) + ' F/B</span><span class="rf-kpi-note">Active AI: ' + fmtNum(activeRes.ai, 1) + ' F/B (' + fmtNum(activeRes.effSpecBoost, 2) + '&times; spec)</span></div>',
      '<div class="rf-kpi"><span class="rf-kpi-label">Steady-State tok/s</span><span class="rf-kpi-val rf-kpi-val--em">' + fmtNum(activeRes.steadyAggTokS, 1) + '</span><span class="rf-kpi-note">' + fmtNum(activeRes.perStreamTokS, 1) + ' tok/s per stream</span></div>',
      '<div class="rf-kpi"><span class="rf-kpi-label">Time to First Token</span><span class="rf-kpi-val rf-kpi-val--am">' + fmtNum(activeRes.ttftMs, 1) + ' ms</span><span class="rf-kpi-note">Uncached: ' + fmtInt(state.contextTokens * (1 - state.prefixHitPct / 100)) + ' tok</span></div>',
      '<div class="rf-kpi"><span class="rf-kpi-label">Throughput Capacity</span><span class="rf-kpi-val">' + fmtInt(activeRes.turnsPerHr) + ' /hr</span><span class="rf-kpi-note">' + fmtNum(activeRes.turnServiceS, 2) + ' s avg turn service</span></div>'
    ].join("");
    document.getElementById("rf-kpis").innerHTML = kpiHtml;

    // Render SVG charts
    document.getElementById("rf-roofline-chart").innerHTML = renderRooflineSvg(comparisons, activeRes);
    document.getElementById("rf-sweep-chart").innerHTML = renderSweepSvg(activeProfile);
    document.getElementById("rf-vram-chart").innerHTML = renderVramBarSvg(activeRes);

    // Render accessible table
    var rows = comparisons.map(function (r) {
      var cls = r.profile.id === activeProfile.id ? ' class="is-active"' : "";
      return "<tr" + cls + ">" +
        "<td><strong>" + esc(r.profile.shortLabel) + "</strong><br><small>" + esc(r.profile.stackTag) + "</small></td>" +
        "<td>" + fmtNum(r.kvTotalGib, 2) + " GiB</td>" +
        "<td>" + (r.headroomGib >= 0 ? "+" : "") + fmtNum(r.headroomGib, 2) + " GiB</td>" +
        "<td>" + fmtNum(r.knee, 1) + " F/B</td>" +
        "<td>" + fmtNum(r.ai, 1) + " (" + (r.regime === "COMPUTE_BOUND" ? "Compute" : "Memory") + ")</td>" +
        "<td>" + fmtNum(r.steadyAggTokS, 1) + "</td>" +
        "<td>" + fmtNum(r.perStreamTokS, 1) + "</td>" +
        "<td>" + fmtNum(r.ttftMs, 1) + " ms</td>" +
        "<td>" + fmtInt(r.turnsPerHr) + "</td>" +
        "</tr>";
    }).join("");

    document.getElementById("rf-table-wrap").innerHTML =
      '<table class="rf-table"><caption>All four analytical hardware presets evaluated at the active slider configuration</caption>' +
      '<thead><tr><th scope="col">Preset</th><th scope="col">KV Cache</th><th scope="col">VRAM Headroom</th><th scope="col">Knee</th><th scope="col">Active AI</th><th scope="col">Agg tok/s</th><th scope="col">Per-Stream</th><th scope="col">TTFT</th><th scope="col">Turns/hr</th></tr></thead>' +
      "<tbody>" + rows + "</tbody></table>";

    // Update reproducible CLI command
    var cliCmd = "python3 tools/llm_serving_roofline.py --preset " + state.presetId +
      " --context " + state.contextTokens +
      " --concurrency " + state.concurrency +
      " --prefix-hit " + state.prefixHitPct +
      " --output-tokens " + state.outputTokens +
      " --decode-share " + state.decodeShare.toFixed(2) +
      " --format markdown";
    document.getElementById("rf-cli").textContent = cliCmd;

    window.__ROOFLINE_SNAPSHOT__ = {
      schema: "l3-portfolio/llm-serving-roofline/v1",
      provenance: "ANALYTICAL_MODEL",
      inputs: Object.assign({}, state),
      comparisons: comparisons.map(function (r) {
        return {
          profile_id: r.profile.id,
          short_label: r.profile.shortLabel,
          kv_total_gib: Number(r.kvTotalGib.toFixed(3)),
          headroom_gib: Number(r.headroomGib.toFixed(3)),
          vram_status: r.vramStatus,
          knee_flops_per_byte: Number(r.knee.toFixed(2)),
          arithmetic_intensity: Number(r.ai.toFixed(2)),
          regime: r.regime,
          steady_agg_tok_s: Number(r.steadyAggTokS.toFixed(2)),
          per_stream_tok_s: Number(r.perStreamTokS.toFixed(2)),
          ttft_ms: Number(r.ttftMs.toFixed(2)),
          turns_per_hr: Number(r.turnsPerHr.toFixed(1))
        };
      })
    };
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function setStatus(msg) {
    var el = document.getElementById("rf-status");
    if (el) el.textContent = msg;
  }

  function init() {
    var presets = document.querySelectorAll("[data-rf-preset]");
    for (var i = 0; i < presets.length; i++) {
      presets[i].addEventListener("click", function (ev) {
        state.presetId = ev.currentTarget.getAttribute("data-rf-preset");
        renderAll();
      });
    }

    document.getElementById("rf-ctx").addEventListener("input", function (e) {
      state.contextTokens = parseInt(e.target.value, 10);
      renderAll();
    });
    document.getElementById("rf-conc").addEventListener("input", function (e) {
      state.concurrency = parseInt(e.target.value, 10);
      renderAll();
    });
    document.getElementById("rf-hit").addEventListener("input", function (e) {
      state.prefixHitPct = parseInt(e.target.value, 10);
      renderAll();
    });
    document.getElementById("rf-out").addEventListener("input", function (e) {
      state.outputTokens = parseInt(e.target.value, 10);
      renderAll();
    });
    document.getElementById("rf-decode").addEventListener("input", function (e) {
      state.decodeShare = parseInt(e.target.value, 10) / 100.0;
      renderAll();
    });

    document.getElementById("rf-reset-btn").addEventListener("click", function () {
      state.presetId = "r9700_dflash2";
      state.contextTokens = 32768;
      state.concurrency = 4;
      state.prefixHitPct = 85;
      state.outputTokens = 512;
      state.decodeShare = 0.70;
      document.getElementById("rf-ctx").value = "32768";
      document.getElementById("rf-conc").value = "4";
      document.getElementById("rf-hit").value = "85";
      document.getElementById("rf-out").value = "512";
      document.getElementById("rf-decode").value = "70";
      renderAll();
      setStatus("Reset to baseline R9700 + DFlash-2 workload.");
    });

    document.getElementById("rf-export-json").addEventListener("click", function () {
      downloadBlob("llm-serving-roofline-snapshot.json", JSON.stringify(window.__ROOFLINE_SNAPSHOT__, null, 2) + "\n", "application/json");
      setStatus("Exported roofline JSON snapshot.");
    });

    document.getElementById("rf-export-csv").addEventListener("click", function () {
      var rows = window.__ROOFLINE_SNAPSHOT__.comparisons;
      var header = "profile_id,short_label,kv_total_gib,headroom_gib,vram_status,knee_flops_per_byte,arithmetic_intensity,regime,steady_agg_tok_s,per_stream_tok_s,ttft_ms,turns_per_hr";
      var body = rows.map(function (r) {
        return [
          r.profile_id, '"' + r.short_label + '"', r.kv_total_gib, r.headroom_gib, r.vram_status,
          r.knee_flops_per_byte, r.arithmetic_intensity, r.regime, r.steady_agg_tok_s,
          r.per_stream_tok_s, r.ttft_ms, r.turns_per_hr
        ].join(",");
      }).join("\n");
      downloadBlob("llm-serving-roofline-comparison.csv", header + "\n" + body + "\n", "text/csv");
      setStatus("Exported 4-preset CSV comparison.");
    });

    document.getElementById("rf-copy-cli").addEventListener("click", function () {
      var text = document.getElementById("rf-cli").textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          setStatus("Copied reproducible CLI command.");
        });
      } else {
        setStatus("CLI ready to copy from box below.");
      }
    });

    renderAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
