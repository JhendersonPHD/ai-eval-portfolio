/* CS 31 kv-slo-bench interactive SLO-cliff preview card (zero CDN, vanilla).
 * Verdict + metric laws mirrored from oss-tools/kv-slo-bench (metrics.py,
 * report.py, model.py): strict ">" SLO violations, ">=" pressure warnings,
 * rank-quartile prefix degradation, VIOLATED > DEGRADED > OK.
 * Data: window.KVSloCliffData (site/kv-slo-cliff-data.js, builder-generated). */
(function () {
  "use strict";
  var D = window.KVSloCliffData;
  var root = document.getElementById("ksl-root");
  if (!D || !root) { return; }

  var rows = D.rows;
  var state = {
    ttftSlo: D.slo_defaults.ttft_slo_ms,
    tpotSlo: D.slo_defaults.tpot_slo_ms,
    selected: null
  };

  var els = {
    ttft: document.getElementById("ksl-ttft-slo"),
    ttftVal: document.getElementById("ksl-ttft-slo-val"),
    tpot: document.getElementById("ksl-tpot-slo"),
    tpotVal: document.getElementById("ksl-tpot-slo-val"),
    verdict: document.getElementById("ksl-verdict"),
    chart: document.getElementById("ksl-chart"),
    tableWrap: document.getElementById("ksl-table-wrap"),
    detail: document.getElementById("ksl-detail"),
    zoo: document.getElementById("ksl-zoo"),
    status: document.getElementById("ksl-status")
  };

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function fmt(n, d) { return n == null ? "n/a" : Number(n).toFixed(d); }

  function flags(row) {
    return {
      ttft: row.ttft_ms > state.ttftSlo,
      tpot: row.tpot_ms != null && row.tpot_ms > state.tpotSlo,
      warn: row.kv_pressure_pct >= D.slo_defaults.pressure_warn_pct
    };
  }

  function computeVerdict() {
    var tv = [], pv = [], wn = [];
    rows.forEach(function (r) {
      var f = flags(r);
      if (f.ttft) { tv.push(r.request_id); }
      if (f.tpot) { pv.push(r.request_id); }
      if (f.warn) { wn.push(r.request_id); }
    });
    var verdict;
    if (tv.length || pv.length) { verdict = "VIOLATED"; }
    else if (wn.length || D.prefix_degraded) { verdict = "DEGRADED"; }
    else { verdict = "OK"; }
    return { verdict: verdict, ttft: tv, tpot: pv, warn: wn };
  }

  /* ---------------- chart ---------------- */

  var W = 720, H = 320, ML = 52, MR = 14, MT = 16, MB = 42;
  var maxTok = 0;
  rows.forEach(function (r) { if (r.prompt_tokens > maxTok) { maxTok = r.prompt_tokens; } });
  var xMax = Math.ceil((maxTok * 1.06) / 1024) * 1024;

  function x(px) { return ML + (px / xMax) * (W - ML - MR); }
  function y(pct) { return MT + (1 - pct / 100) * (H - MT - MB); }

  function dotClass(f) {
    if (f.ttft || f.tpot) { return "ksl-bad"; }
    if (f.warn) { return "ksl-warn"; }
    return "ksl-ok";
  }

  function renderChart() {
    var parts = [];
    parts.push('<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Prefix-hit rate versus prompt tokens for ' + rows.length + ' trace requests, with the rank-quartile bucket-mean cliff line. Hit rate falls from the first bucket to the last as prompts grow past the warm-prefix cache window.">');
    /* gridlines + y axis */
    [0, 25, 50, 75, 100].forEach(function (p) {
      parts.push('<line x1="' + ML + '" y1="' + y(p).toFixed(1) + '" x2="' + (W - MR) + '" y2="' + y(p).toFixed(1) + '" stroke="currentColor" stroke-opacity="0.14"/>');
      parts.push('<text x="' + (ML - 7) + '" y="' + (y(p) + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="currentColor" fill-opacity="0.8">' + p + "</text>");
    });
    /* x ticks */
    for (var t = 0; t <= xMax; t += 4096) {
      parts.push('<text x="' + x(t).toFixed(1) + '" y="' + (H - MB + 18) + '" text-anchor="middle" font-size="11" fill="currentColor" fill-opacity="0.8">' + (t >= 1024 ? t / 1024 + "k" : t) + "</text>");
    }
    parts.push('<text x="' + ((ML + W - MR) / 2) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="12" fill="currentColor" fill-opacity="0.85">prompt tokens</text>');
    parts.push('<text x="14" y="' + ((MT + H - MB) / 2) + '" text-anchor="middle" font-size="12" fill="currentColor" fill-opacity="0.85" transform="rotate(-90 14 ' + ((MT + H - MB) / 2) + ')">prefix-hit %</text>');
    /* bucket-mean cliff line */
    var bpts = [];
    D.buckets.forEach(function (b) {
      if (b.mean_hit_rate != null && b.mean_prompt_tokens != null) {
        bpts.push([x(b.mean_prompt_tokens), y(b.mean_hit_rate * 100), b]);
      }
    });
    if (bpts.length > 1) {
      var d = "M" + bpts.map(function (p) { return p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" L");
      parts.push('<path d="' + d + '" fill="none" stroke="currentColor" stroke-opacity="0.55" stroke-width="2" stroke-dasharray="6 4"/>');
      bpts.forEach(function (p) {
        parts.push('<text x="' + p[0].toFixed(1) + '" y="' + (p[1] - 9).toFixed(1) + '" text-anchor="middle" font-size="10.5" fill="currentColor" fill-opacity="0.75">B' + p[2].bucket + " " + fmt(p[2].mean_hit_rate * 100, 1) + "%</text>");
      });
    }
    /* request dots */
    rows.forEach(function (r) {
      var f = flags(r);
      var cx = x(r.prompt_tokens).toFixed(1), cy = y(r.prefix_hit_rate * 100).toFixed(1);
      var sel = state.selected === r.request_id ? " ksl-dot-sel" : "";
      var ring = (f.ttft || f.tpot) ? '<circle cx="' + cx + '" cy="' + cy + '" r="10" fill="none" stroke="var(--ksl-bad)" stroke-width="2"/>' : "";
      parts.push(ring + '<circle class="ksl-dot' + sel + '" data-rid="' + esc(r.request_id) + '" cx="' + cx + '" cy="' + cy + '" r="6" fill="var(--' + dotClass(f) + ')"><title>' + esc(r.request_id) + " · " + esc(r.host) + " · " + r.prompt_tokens + " tok · hit " + fmt(r.prefix_hit_rate * 100, 1) + "% · TTFT " + fmt(r.ttft_ms, 1) + " ms · TPOT " + fmt(r.tpot_ms, 2) + " ms</title></circle>");
    });
    parts.push("</svg>");
    parts.push('<div class="ksl-legend"><span><i class="ksl-swatch ksl-sw-ok"></i>within SLOs</span><span><i class="ksl-swatch ksl-sw-warn"></i>KV pressure &ge; ' + D.slo_defaults.pressure_warn_pct + '%</span><span><i class="ksl-swatch ksl-sw-bad"></i>SLO violation (ringed)</span><span>--- bucket-mean prefix-hit cliff (rank quartiles B1&rarr;B4)</span></div>');
    els.chart.innerHTML = parts.join("");
  }

  /* ---------------- table ---------------- */

  function flagChips(f, row) {
    var out = [];
    out.push('<span class="ksl-flag ' + (f.ttft ? "ksl-flag-bad" : "ksl-flag-ok") + '">TTFT ' + fmt(row.ttft_ms, 1) + (f.ttft ? " ✗" : " ✓") + "</span>");
    if (row.tpot_ms == null) {
      out.push('<span class="ksl-flag ksl-flag-na">TPOT n/a</span>');
    } else {
      out.push('<span class="ksl-flag ' + (f.tpot ? "ksl-flag-bad" : "ksl-flag-ok") + '">TPOT ' + fmt(row.tpot_ms, 2) + (f.tpot ? " ✗" : " ✓") + "</span>");
    }
    out.push('<span class="ksl-flag ' + (f.warn ? "ksl-flag-warn" : "ksl-flag-ok") + '">KV ' + fmt(row.kv_pressure_pct, 1) + "%" + (f.warn ? " ⚠" : "") + "</span>");
    return out.join("");
  }

  function renderTable() {
    var html = ['<table class="ksl-table"><caption class="ksl-note">kv-slo-bench trace rows at the current SLO settings — click a request id to inspect it on the chart.</caption>'];
    html.push("<thead><tr><th scope=\"col\">Request</th><th scope=\"col\">Host</th><th scope=\"col\">Prompt tok</th><th scope=\"col\">Hit %</th><th scope=\"col\">Flags</th></tr></thead><tbody>");
    rows.forEach(function (r) {
      var f = flags(r);
      var sel = state.selected === r.request_id ? " ksl-sel-row" : "";
      html.push('<tr class="' + sel.trim() + '"><td><button type="button" class="ksl-rowbtn" data-rid="' + esc(r.request_id) + '" aria-pressed="' + (state.selected === r.request_id ? "true" : "false") + '">' + esc(r.request_id) + "</button></td>");
      html.push("<td>" + esc(r.host) + "</td><td>" + r.prompt_tokens + "</td><td>" + fmt(r.prefix_hit_rate * 100, 1) + "</td><td>" + flagChips(f, r) + "</td></tr>");
    });
    html.push("</tbody></table>");
    els.tableWrap.innerHTML = html.join("");
  }

  /* ---------------- detail ---------------- */

  function renderDetail() {
    if (!state.selected) { els.detail.hidden = true; els.detail.innerHTML = ""; return; }
    var r = null;
    rows.forEach(function (row) { if (row.request_id === state.selected) { r = row; } });
    if (!r) { els.detail.hidden = true; return; }
    var f = flags(r);
    var h = ["<h3>" + esc(r.request_id) + " — " + esc(r.host) + " · " + esc(r.model) + "</h3>", "<dl>"];
    var fields = [
      ["prompt tokens", String(r.prompt_tokens)],
      ["output tokens", String(r.output_tokens)],
      ["cached tokens", String(r.cached_tokens)],
      ["TTFT (ms)", fmt(r.ttft_ms, 1) + (f.ttft ? "  ✗ > " + state.ttftSlo : "  ✓ ≤ " + state.ttftSlo)],
      ["latency (ms)", fmt(r.latency_ms, 1)],
      ["TPOT (ms)", r.tpot_ms == null ? "n/a (output_tokens < 2)" : fmt(r.tpot_ms, 2) + (f.tpot ? "  ✗ > " + state.tpotSlo : "  ✓ ≤ " + state.tpotSlo)],
      ["prefix-hit rate", fmt(r.prefix_hit_rate * 100, 2) + "%"],
      ["KV pressure", fmt(r.kv_pressure_pct, 1) + "%" + (f.warn ? "  ⚠ ≥ " + D.slo_defaults.pressure_warn_pct : "")]
    ];
    fields.forEach(function (pair) {
      h.push("<dt>" + esc(pair[0]) + "</dt><dd>" + esc(pair[1]) + "</dd>");
    });
    h.push("</dl>");
    els.detail.innerHTML = h.join("");
    els.detail.hidden = false;
  }

  /* ---------------- verdict + status ---------------- */

  function renderVerdict() {
    var v = computeVerdict();
    var cls = v.verdict === "OK" ? "ksl-v-ok" : v.verdict === "DEGRADED" ? "ksl-v-degraded" : "ksl-v-violated";
    els.verdict.innerHTML = "Verdict at TTFT SLO " + state.ttftSlo + " ms / TPOT SLO " + state.tpotSlo + " ms: <strong class=\"" + cls + "\">" + v.verdict + "</strong>" +
      (v.ttft.length ? " — TTFT breaches: " + v.ttft.join(", ") : "") +
      (v.tpot.length ? " — TPOT breaches: " + v.tpot.join(", ") : "");
    els.status.textContent = rows.length + " accepted requests · " + D.zoo.length + " rejection-zoo lines · prefix-degraded " + (D.prefix_degraded ? "yes" : "no") +
      " · KV pressure warnings: " + (v.warn.length ? v.warn.join(", ") : "none") +
      " · default-SLO verdict was " + D.summary.verdict_default + ".";
  }

  function renderZoo() {
    if (!D.zoo.length) { els.zoo.textContent = ""; return; }
    var parts = D.zoo.map(function (z) { return "line " + z.line + " (" + z.reason + ")"; });
    els.zoo.textContent = "Rejection zoo: " + parts.join(", ") + " rejected instead of failing the run; " + D.blank_lines + " blank line(s) skipped (kv-slo-bench trace law).";
  }

  function renderAll() {
    renderChart();
    renderTable();
    renderDetail();
    renderVerdict();
  }

  /* ---------------- events ---------------- */

  els.ttft.addEventListener("input", function () {
    state.ttftSlo = Number(els.ttft.value);
    els.ttftVal.textContent = els.ttft.value;
    renderAll();
  });
  els.tpot.addEventListener("input", function () {
    state.tpotSlo = Number(els.tpot.value);
    els.tpotVal.textContent = els.tpot.value;
    renderAll();
  });

  function onSelect(rid) {
    state.selected = state.selected === rid ? null : rid;
    renderAll();
  }
  root.addEventListener("click", function (ev) {
    var t = ev.target.closest("[data-rid]");
    if (t) { onSelect(t.getAttribute("data-rid")); }
  });

  els.ttftVal.textContent = String(state.ttftSlo);
  els.tpotVal.textContent = String(state.tpotSlo);
  renderZoo();
  renderAll();
})();