/* Wave 75 (mm2) — kv-slo-bench Live KV-Cache Pressure & Tail-Latency Simulator.
   Zero-CDN vanilla JS. Anchored to the committed 12-request
   toad_moe_prefix_hit_trace.jsonl fixture via window.KVSloCliffData
   (site/kv-slo-cliff-data.js). Deterministic client-side approximation:
   confluence/tail latency from KV pressure, context, prefix hit and decode
   tokens, with verdict laws mirroring oss-tools/kv-slo-bench. */
(function () {
  "use strict";

  var D = window.KVSloCliffData || {};
  var S = D.summary || {};
  var cal = {
    meanHit: typeof S.prefix_hit_mean === "number" ? S.prefix_hit_mean : 0.4491,
    ttftP50: S.ttft_summary && typeof S.ttft_summary.p50 === "number" ? S.ttft_summary.p50 : 63.1,
    ttftP95: S.ttft_summary && typeof S.ttft_summary.p95 === "number" ? S.ttft_summary.p95 : 612.4,
    tpotP50: S.tpot_summary && typeof S.tpot_summary.p50 === "number" ? S.tpot_summary.p50 : 21.5,
    tpotP95: S.tpot_summary && typeof S.tpot_summary.p95 === "number" ? S.tpot_summary.p95 : 61.8,
    n: S.n || 12
  };

  /* Model constants: 0.5 MB KV per token, 96 decode tokens per request. */
  var KV_MB_PER_TOKEN = 0.5;
  var OUT_TOKENS = 96;
  var PRESSURE_WARN_PCT = 80;
  var XMIN = 1, XMAX = 48;
  var W = 720, H = 300, ML = 54, MR = 18, MT = 18, MB = 40;

  var els = {
    conc: document.getElementById("kvs-conc"),
    ctx: document.getElementById("kvs-ctx"),
    cap: document.getElementById("kvs-cap"),
    hit: document.getElementById("kvs-hit"),
    floor: document.getElementById("kvs-floor"),
    ttft: document.getElementById("kvs-ttft"),
    tpot: document.getElementById("kvs-tpot"),
    concOut: document.getElementById("kvs-conc-out"),
    ctxOut: document.getElementById("kvs-ctx-out"),
    capOut: document.getElementById("kvs-cap-out"),
    hitOut: document.getElementById("kvs-hit-out"),
    floorOut: document.getElementById("kvs-floor-out"),
    ttftOut: document.getElementById("kvs-ttft-out"),
    tpotOut: document.getElementById("kvs-tpot-out"),
    verdict: document.getElementById("kvs-verdict"),
    reason: document.getElementById("kvs-reason"),
    p50: document.getElementById("kvs-p50"),
    p95: document.getElementById("kvs-p95"),
    p99: document.getElementById("kvs-p99"),
    p50s: document.getElementById("kvs-p50-s"),
    p95s: document.getElementById("kvs-p95-s"),
    p99s: document.getElementById("kvs-p99-s"),
    head: document.getElementById("kvs-head"),
    heads: document.getElementById("kvs-head-s"),
    detail: document.getElementById("kvs-detail"),
    headChart: document.getElementById("kvs-head-chart"),
    latChart: document.getElementById("kvs-lat-chart")
  };
  if (!els.conc || !els.verdict) { return; }

  /* Sync defaults from the fixture summary, when present. */
  if (D.slo_defaults) {
    if (typeof D.slo_defaults.ttft_slo_ms === "number") { els.ttft.value = String(D.slo_defaults.ttft_slo_ms); }
    if (typeof D.slo_defaults.tpot_slo_ms === "number") { els.tpot.value = String(D.slo_defaults.tpot_slo_ms); }
  }
  els.hit.value = String(Math.round(cal.meanHit * 100));

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function round1(v) { return Math.round(v * 10) / 10; }
  function fmtInt(v) { return Math.round(v).toLocaleString("en-US"); }
  function fmtTick(v) {
    if (v >= 1000000) { return (v / 1000000).toFixed(1) + "M"; }
    if (v >= 1000) { return (v / 1000).toFixed(v >= 10000 ? 0 : 1) + "k"; }
    return String(Math.round(v));
  }
  function niceMax(v) {
    if (!(v > 0)) { return 100; }
    var p = Math.pow(10, Math.floor(Math.log(v) / Math.LN10));
    var m = v / p;
    var f = m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10;
    return f * p;
  }
  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function readParams() {
    return {
      conc: parseInt(els.conc.value, 10),
      ctx: parseInt(els.ctx.value, 10),
      cap: parseInt(els.cap.value, 10),
      hit: parseInt(els.hit.value, 10),
      floor: parseInt(els.floor.value, 10),
      ttftSlo: parseInt(els.ttft.value, 10),
      tpotSlo: parseInt(els.tpot.value, 10)
    };
  }

  function compute(p, concOverride) {
    var c = typeof concOverride === "number" ? concOverride : p.conc;
    var usedGb = c * p.ctx * KV_MB_PER_TOKEN / 1024;
    var usedPct = usedGb / p.cap * 100;
    var headroom = Math.max(0, 100 - usedPct);
    var oversub = Math.max(0, (usedPct - 100) / 100);
    var ratio = usedPct / 100;
    var warnCliff = clamp((ratio - 0.80) / 0.20, 0, 1.5);
    var pressureMul = 1 + 5.5 * warnCliff * warnCliff + 10 * Math.min(3, oversub);
    var hit = p.hit / 100;
    var prefillBase = 10 + 0.006 * p.ctx * (1 - 0.55 * hit);
    var ttftMean = (prefillBase + 0.35 * c + 0.15 * Math.max(0, p.ctx - 8192) / 1024) * pressureMul;
    var tpotMean = (17.12 + 0.0004 * p.ctx * (1 - 0.3 * hit) + 0.18 * c) * pressureMul;
    var totalMean = ttftMean + OUT_TOKENS * tpotMean;
    var p50 = totalMean * 0.94;
    var p95 = totalMean * (1.25 + 0.015 * c + 0.6 * warnCliff);
    var p99 = totalMean * (1.45 + 0.025 * c + 1.5 * warnCliff + 2.5 * oversub);
    var ttftP50 = ttftMean * 0.93;
    var ttftP95 = ttftMean * (1.3 + 0.02 * c + 1.0 * warnCliff);
    var ttftP99 = ttftMean * (1.5 + 0.03 * c + 2.0 * warnCliff + 3 * oversub);
    var tpotP50 = tpotMean * 0.94;
    var tpotP95 = tpotMean * (1.25 + 0.015 * c + 0.8 * warnCliff);
    var tpotP99 = tpotMean * (1.45 + 0.025 * c + 1.5 * warnCliff + 2.5 * oversub);
    var violated = ttftP99 > p.ttftSlo || tpotP99 > p.tpotSlo;
    var degraded = headroom < p.floor || usedPct >= PRESSURE_WARN_PCT;
    var verdict = violated ? "VIOLATED" : (degraded ? "DEGRADED" : "OK");
    return {
      conc: c, usedGb: usedGb, usedPct: usedPct, headroom: headroom,
      warnCliff: warnCliff, pressureMul: pressureMul,
      ttftMean: ttftMean, tpotMean: tpotMean, totalMean: totalMean,
      p50: p50, p95: p95, p99: p99,
      ttftP50: ttftP50, ttftP95: ttftP95, ttftP99: ttftP99,
      tpotP50: tpotP50, tpotP95: tpotP95, tpotP99: tpotP99,
      violated: violated, degraded: degraded, verdict: verdict
    };
  }

  function sx(c) {
    return ML + (c - XMIN) / (XMAX - XMIN) * (W - ML - MR);
  }
  function xAxis() {
    var out = [];
    [1, 12, 24, 36, 48].forEach(function (t) {
      out.push('<text x="' + sx(t).toFixed(1) + '" y="' + (H - MB + 16) + '" text-anchor="middle" font-size="10.5" class="kvs-axis">' + t + "</text>");
    });
    out.push('<text x="' + ((ML + W - MR) / 2).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="11" class="kvs-axis">concurrency (active requests)</text>');
    return out.join("");
  }

  function renderHeadChart(p, r) {
    var yHead = function (v) { return MT + (1 - clamp(v, 0, 100) / 100) * (H - MT - MB); };
    var parts = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="KV headroom curve across concurrency 1 to 48: current concurrency ' + p.conc + " has " + round1(r.headroom) + "% headroom; warning floor " + p.floor + '%.">'];
    [0, 25, 50, 75, 100].forEach(function (t) {
      var y = yHead(t).toFixed(1);
      parts.push('<line class="kvs-grid" x1="' + ML + '" y1="' + y + '" x2="' + (W - MR) + '" y2="' + y + '"/>');
      parts.push('<text x="' + (ML - 6) + '" y="' + (parseFloat(y) + 3.5).toFixed(1) + '" text-anchor="end" font-size="10.5" class="kvs-axis">' + t + "%</text>");
    });
    var pts = [];
    for (var c = XMIN; c <= XMAX; c++) {
      pts.push([sx(c), yHead(compute(p, c).headroom)]);
    }
    var d = "M" + pts.map(function (q) { return q[0].toFixed(1) + " " + q[1].toFixed(1); }).join(" L");
    var bottom = (H - MB).toFixed(1);
    var area = "M" + pts[0][0].toFixed(1) + " " + bottom + " L" + pts.map(function (q) { return q[0].toFixed(1) + " " + q[1].toFixed(1); }).join(" L") + " L" + pts[pts.length - 1][0].toFixed(1) + " " + bottom + " Z";
    parts.push('<path class="kvs-area-head" d="' + area + '"/>');
    parts.push('<path class="kvs-line-head" d="' + d + '"/>');
    var yf = yHead(p.floor);
    parts.push('<line class="kvs-floor" x1="' + ML + '" y1="' + yf.toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yf.toFixed(1) + '"/>');
    parts.push('<text x="' + (ML + 4) + '" y="' + Math.max(MT + 24, yf - 4).toFixed(1) + '" font-size="10.5" class="kvs-axis">floor ' + p.floor + "%</text>");
    parts.push('<text x="' + (ML + 4) + '" y="' + (MT + 11) + '" font-size="10.5" class="kvs-axis">headroom %</text>');
    var xc = sx(p.conc);
    parts.push('<line class="kvs-cur" x1="' + xc.toFixed(1) + '" y1="' + MT + '" x2="' + xc.toFixed(1) + '" y2="' + (H - MB) + '"/>');
    var dotCls = r.violated ? "kvs-dot-bad" : (r.degraded ? "kvs-dot-warn" : "kvs-dot-ok");
    parts.push('<circle class="' + dotCls + '" cx="' + xc.toFixed(1) + '" cy="' + yHead(r.headroom).toFixed(1) + '" r="5.5"/>');
    parts.push(xAxis());
    parts.push("</svg>");
    els.headChart.innerHTML = parts.join("");
  }

  function renderLatChart(p, r) {
    var series = { p50: [], p95: [], p99: [] };
    var maxV = 0;
    for (var c = XMIN; c <= XMAX; c++) {
      var q = compute(p, c);
      series.p50.push([sx(c), q.p50]);
      series.p95.push([sx(c), q.p95]);
      series.p99.push([sx(c), q.p99]);
      if (q.p99 > maxV) { maxV = q.p99; }
    }
    var yMax = niceMax(maxV * 1.05);
    var yLat = function (v) { return MT + (1 - v / yMax) * (H - MT - MB); };
    var parts = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="End-to-end latency percentiles across concurrency 1 to 48: current P50 ' + fmtInt(r.p50) + " ms, P95 " + fmtInt(r.p95) + " ms, P99 " + fmtInt(r.p99) + ' ms.">'];
    for (var i = 0; i <= 4; i++) {
      var v = yMax * i / 4;
      var y = yLat(v).toFixed(1);
      parts.push('<line class="kvs-grid" x1="' + ML + '" y1="' + y + '" x2="' + (W - MR) + '" y2="' + y + '"/>');
      parts.push('<text x="' + (ML - 6) + '" y="' + (parseFloat(y) + 3.5).toFixed(1) + '" text-anchor="end" font-size="10.5" class="kvs-axis">' + fmtTick(v) + "</text>");
    }
    ["p50", "p95", "p99"].forEach(function (key) {
      var d = "M" + series[key].map(function (q) { return q[0].toFixed(1) + " " + yLat(q[1]).toFixed(1); }).join(" L");
      parts.push('<path class="kvs-line-' + key + '" d="' + d + '"/>');
    });
    parts.push('<text x="' + (ML + 4) + '" y="' + (MT + 11) + '" font-size="10.5" class="kvs-axis">latency (ms)</text>');
    var xc = sx(p.conc);
    parts.push('<line class="kvs-cur" x1="' + xc.toFixed(1) + '" y1="' + MT + '" x2="' + xc.toFixed(1) + '" y2="' + (H - MB) + '"/>');
    ["p50", "p95", "p99"].forEach(function (key) {
      parts.push('<circle class="kvs-dot-' + key + '" cx="' + xc.toFixed(1) + '" cy="' + yLat(r[key]).toFixed(1) + '" r="4.5"/>');
    });
    parts.push(xAxis());
    parts.push("</svg>");
    els.latChart.innerHTML = parts.join("");
  }

  function setOutputs(p) {
    els.concOut.textContent = String(p.conc);
    els.ctxOut.textContent = String(p.ctx);
    els.capOut.textContent = String(p.cap) + " GiB";
    els.hitOut.textContent = String(p.hit) + "%";
    els.floorOut.textContent = String(p.floor) + "%";
    els.ttftOut.textContent = String(p.ttftSlo) + " ms";
    els.tpotOut.textContent = String(p.tpotSlo) + " ms";
    els.conc.setAttribute("aria-valuetext", p.conc + " active requests");
    els.ctx.setAttribute("aria-valuetext", p.ctx + " tokens");
    els.cap.setAttribute("aria-valuetext", p.cap + " GiB KV cache");
    els.hit.setAttribute("aria-valuetext", p.hit + " percent prefix hit");
    els.floor.setAttribute("aria-valuetext", p.floor + " percent headroom floor");
    els.ttft.setAttribute("aria-valuetext", p.ttftSlo + " milliseconds TTFT SLO");
    els.tpot.setAttribute("aria-valuetext", p.tpotSlo + " milliseconds TPOT SLO");
  }

  function render() {
    var p = readParams();
    var r = compute(p);
    setOutputs(p);

    els.p50.textContent = fmtInt(r.p50) + " ms";
    els.p95.textContent = fmtInt(r.p95) + " ms";
    els.p99.textContent = fmtInt(r.p99) + " ms";
    els.p50s.textContent = "end-to-end \u00b7 TTFT P99 " + fmtInt(r.ttftP99) + " ms";
    els.p95s.textContent = "end-to-end \u00b7 TPOT P99 " + fmtInt(r.tpotP99) + " ms";
    els.p99s.textContent = "end-to-end \u00b7 " + p.conc + " active requests";
    els.head.textContent = round1(r.headroom) + "%";
    els.heads.textContent = "used " + round1(r.usedGb) + " / " + p.cap + " GiB \u00b7 " + round1(r.usedPct) + "% pressure";

    els.verdict.textContent = r.verdict;
    els.verdict.className = "kvs-badge kvs-badge-" + r.verdict.toLowerCase();
    els.verdict.setAttribute("data-verdict", r.verdict);

    var reasons = [];
    if (r.ttftP99 > p.ttftSlo) {
      reasons.push("TTFT P99 " + fmtInt(r.ttftP99) + " ms > SLO " + p.ttftSlo + " ms");
    }
    if (r.tpotP99 > p.tpotSlo) {
      reasons.push("TPOT P99 " + fmtInt(r.tpotP99) + " ms > SLO " + p.tpotSlo + " ms");
    }
    if (r.headroom < p.floor) {
      reasons.push("headroom " + round1(r.headroom) + "% < floor " + p.floor + "%");
    }
    if (r.usedPct >= PRESSURE_WARN_PCT) {
      reasons.push("KV pressure " + round1(r.usedPct) + "% \u2265 " + PRESSURE_WARN_PCT + "%");
    }
    if (reasons.length === 0) {
      reasons.push("within TTFT/TPOT SLOs at P99 and above KV-headroom floor");
    }
    els.reason.textContent = r.verdict + " \u2014 " + reasons.join(" \u00b7 ");

    els.detail.textContent =
      "TTFT p50/p95/p99 " + fmtInt(r.ttftP50) + " / " + fmtInt(r.ttftP95) + " / " + fmtInt(r.ttftP99) + " ms" +
      " \u00b7 TPOT p50/p95/p99 " + round1(r.tpotP50) + " / " + round1(r.tpotP95) + " / " + round1(r.tpotP99) + " ms" +
      " \u00b7 end-to-end p50/p95/p99 " + fmtInt(r.p50) + " / " + fmtInt(r.p95) + " / " + fmtInt(r.p99) + " ms" +
      " \u00b7 KV used " + round1(r.usedGb) + " / " + p.cap + " GiB (" + round1(r.usedPct) + "% pressure, " + round1(r.pressureMul) + "\u00d7 cliff)" +
      " \u00b7 fixture anchors n=" + cal.n + " TTFT p50/p95 " + cal.ttftP50 + "/" + cal.ttftP95 + " ms TPOT p50/p95 " + cal.tpotP50 + "/" + cal.tpotP95 + " ms mean hit " + round1(cal.meanHit * 100) + "%";

    renderHeadChart(p, r);
    renderLatChart(p, r);
  }

  function bindChart(el) {
    if (!el) { return; }
    el.addEventListener("click", function (e) {
      var svg = e.target && e.target.closest ? e.target.closest("svg") : null;
      if (!svg) { return; }
      var rect = svg.getBoundingClientRect();
      if (!rect.width) { return; }
      var px = (e.clientX - rect.left) / rect.width * W;
      var frac = clamp((px - ML) / (W - ML - MR), 0, 1);
      var c = Math.round(XMIN + frac * (XMAX - XMIN));
      els.conc.value = String(c);
      render();
    });
  }
  bindChart(els.headChart);
  bindChart(els.latChart);

  [els.conc, els.ctx, els.cap, els.hit, els.floor, els.ttft, els.tpot].forEach(function (el) {
    el.addEventListener("input", render);
    el.addEventListener("change", render);
  });

  /* Presets (W347): real <button>s, so Tab/Enter/Space work natively.
     Values mirror the preset-values table in the HTML. */
  var PRESETS = {
    defaults: { conc: 8, ctx: 4096, cap: 32, hit: 45, floor: 20, ttft: 500, tpot: 50 },
    pressure: { conc: 48, ctx: 16384, cap: 4, hit: 0, floor: 20, ttft: 500, tpot: 50 },
    safe: { conc: 1, ctx: 1024, cap: 64, hit: 100, floor: 5, ttft: 1200, tpot: 90 },
    reset: { conc: 8, ctx: 4096, cap: 32, hit: 45, floor: 20, ttft: 500, tpot: 50 }
  };
  var presetBtns = Array.prototype.slice.call(document.querySelectorAll(".kvs-preset"));
  function setPressed(name) {
    presetBtns.forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-preset") === name ? "true" : "false");
    });
  }
  presetBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var p = PRESETS[btn.getAttribute("data-preset")];
      if (!p) { return; }
      els.conc.value = String(p.conc);
      els.ctx.value = String(p.ctx);
      els.cap.value = String(p.cap);
      els.hit.value = String(p.hit);
      els.floor.value = String(p.floor);
      els.ttft.value = String(p.ttft);
      els.tpot.value = String(p.tpot);
      setPressed(btn.getAttribute("data-preset"));
      render();
    });
  });
  /* Manual slider moves clear the pressed state: no preset describes them. */
  [els.conc, els.ctx, els.cap, els.hit, els.floor, els.ttft, els.tpot].forEach(function (el) {
    el.addEventListener("input", function () { setPressed(null); });
  });

  render();
})();
