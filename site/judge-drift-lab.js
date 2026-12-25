/* ===========================================================================
   judge-drift-lab.js — Zero-CDN interactive controllers for
   site/judge-drift-lab.html (PF-13 / W31-2).
   No external requests, no inline DOM handlers, accessible inline SVGs & tables.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.JUDGE_DRIFT_LAB_DATA;
  if (!DATA) {
    return;
  }

  var COL = {
    bg: "#07090e",
    panel: "#0e131c",
    grid: "#1d283b",
    axis: "#3a4d6b",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89",
    muted: "#4a5568"
  };

  var TAB_IDS = [
    "judge-agreement",
    "confusion-drilldown",
    "drift-jailbreak",
    "prompt-defense"
  ];

  var state = {
    tab: "judge-agreement",
    resDisagreeTol: 1.0,
    resBiasTol: 0.5,
    resIncludeOffscale: true,
    iraMetric: "kappa",
    iraMinK: 0,
    iraSelectedPair: "cira|dov",
    cmDataset: "drilldown",
    cmNorm: "row",
    cmF1Thresh: 0.88,
    cmSelectedClassIdx: 1,
    tdActiveModels: { steady: true, gradual: true, cliff: true, recovering: true },
    tdTurn: 6,
    jbAttackFilter: "all",
    jbMinRec: 0.55,
    prdAlpha: 0.05,
    prdFilter: "all",
    dmActiveLayers: {
      input_delimiter: true,
      spotlighting: true,
      instruction_hierarchy: true,
      lexical_guard: true,
      output_monitor: true
    }
  };

  /* ---------------- Helpers ---------------- */
  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function pct(val, digits) {
    return (Number(val) * 100).toFixed(digits == null ? 1 : digits) + "%";
  }

  function num(val, digits) {
    return Number(val).toFixed(digits == null ? 2 : digits);
  }

  function svgOpen(id, w, h, title, desc) {
    var tid = id + "-title";
    var did = id + "-desc";
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + w + " " + h + '" ' +
      'role="img" aria-labelledby="' + tid + " " + did + '">' +
      '<title id="' + tid + '">' + esc(title) + "</title>" +
      '<desc id="' + did + '">' + esc(desc || title) + "</desc>" +
      '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="' + COL.bg + '"/>'
    );
  }

  function setStatus(id, msg) {
    var el = document.getElementById(id);
    if (el) {
      el.textContent = msg;
    }
  }

  function csvCell(v) {
    var s = String(v == null ? "" : v);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function toCsv(headers, rows) {
    var out = [headers.map(csvCell).join(",")];
    for (var i = 0; i < rows.length; i++) {
      out.push(rows[i].map(csvCell).join(","));
    }
    return out.join("\n") + "\n";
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
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function copyText(text, btn) {
    function done() {
      if (!btn) {
        return;
      }
      var prev = btn.textContent;
      btn.textContent = "Copied";
      window.setTimeout(function () {
        btn.textContent = prev;
      }, 1400);
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "readonly");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
    } catch (_err) {
      /* ignore copy failure in restricted environments */
    }
    document.body.removeChild(ta);
  }

  function binom(n, k) {
    if (k < 0 || k > n) {
      return 0;
    }
    if (k === 0 || k === n) {
      return 1;
    }
    var m = Math.min(k, n - k);
    var res = 1;
    for (var i = 1; i <= m; i++) {
      res = (res * (n - m + i)) / i;
    }
    return res;
  }

  function mcnemarExactP(b, c) {
    var n = b + c;
    if (n === 0) {
      return 1.0;
    }
    var limit = Math.min(b, c);
    var mass = 0;
    for (var k = 0; k <= limit; k++) {
      mass += binom(n, k);
    }
    var p = (2 * mass) / Math.pow(2, n);
    return p > 1.0 ? 1.0 : p;
  }

  function lerpHex(hexA, hexB, t) {
    var c = Math.max(0, Math.min(1, t));
    var a = parseInt(hexA.slice(1), 16);
    var b = parseInt(hexB.slice(1), 16);
    var r = Math.round(((a >> 16) & 255) + (((b >> 16) & 255) - ((a >> 16) & 255)) * c);
    var g = Math.round(((a >> 8) & 255) + (((b >> 8) & 255) - ((a >> 8) & 255)) * c);
    var bl = Math.round((a & 255) + ((b & 255) - (a & 255)) * c);
    return "#" + ((1 << 24) + (r << 16) + (g << 8) + bl).toString(16).slice(1);
  }

  function kpiHtml(label, val, tone) {
    var cls = tone ? " jdl-kpi-val--" + tone : "";
    return (
      '<div class="jdl-kpi"><span class="jdl-kpi-label">' + esc(label) +
      '</span><span class="jdl-kpi-val' + cls + '">' + esc(val) + "</span></div>"
    );
  }

  function mean(arr) {
    if (!arr.length) {
      return 0;
    }
    var s = 0;
    for (var i = 0; i < arr.length; i++) {
      s += arr[i];
    }
    return s / arr.length;
  }

  function median(arr) {
    if (!arr.length) {
      return 0;
    }
    var s = arr.slice().sort(function (a, b) { return a - b; });
    var mid = Math.floor(s.length / 2);
    return s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  }

  /* ---------------- Tabs & Keyboard Navigation ---------------- */
  function activateTab(tabId, moveFocus) {
    if (TAB_IDS.indexOf(tabId) === -1) {
      return;
    }
    state.tab = tabId;
    var tabs = document.querySelectorAll('.jdl-tab[role="tab"]');
    for (var i = 0; i < tabs.length; i++) {
      var btn = tabs[i];
      var id = btn.getAttribute("data-tab");
      var active = id === tabId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.setAttribute("tabindex", active ? "0" : "-1");
      if (active && moveFocus) {
        btn.focus();
      }
      var panel = document.getElementById("panel-" + id);
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "hidden");
        }
      }
    }
  }

  function bindTabs() {
    var tabs = document.querySelectorAll('.jdl-tab[role="tab"]');
    for (var i = 0; i < tabs.length; i++) {
      (function (btn, idx) {
        btn.addEventListener("click", function () {
          activateTab(btn.getAttribute("data-tab"), false);
        });
        btn.addEventListener("keydown", function (ev) {
          var nextIdx = idx;
          if (ev.key === "ArrowRight") {
            nextIdx = (idx + 1) % TAB_IDS.length;
          } else if (ev.key === "ArrowLeft") {
            nextIdx = (idx - 1 + TAB_IDS.length) % TAB_IDS.length;
          } else if (ev.key === "Home") {
            nextIdx = 0;
          } else if (ev.key === "End") {
            nextIdx = TAB_IDS.length - 1;
          } else {
            return;
          }
          ev.preventDefault();
          activateTab(TAB_IDS[nextIdx], true);
        });
      })(tabs[i], i);
    }
  }

  /* ---------------- LAB 01: Judge Residual & Inter-Rater Agreement ---------------- */
  function computeResiduals() {
    var raw = DATA.residual_hist;
    var rows = raw.rows.filter(function (r) {
      return state.resIncludeOffscale || !r.off_scale;
    });
    var resVals = rows.map(function (r) { return r.residual; });
    var absVals = resVals.map(function (v) { return Math.abs(v); });
    var disagreeCount = rows.filter(function (r) {
      return Math.abs(r.residual) > state.resDisagreeTol;
    }).length;
    var bias = mean(resVals);
    var mae = mean(absVals);
    var med = median(resVals);
    var share = rows.length ? disagreeCount / rows.length : 0;
    var shareTol = raw.share_tol;
    var biasOk = Math.abs(bias) <= state.resBiasTol + 1e-9;
    var shareOk = share <= shareTol + 1e-9;
    var verdict = biasOk && shareOk ? "PASS" : "BREACH";

    var bins = raw.bins.map(function (b) {
      var matching = rows.filter(function (r) { return r.bin === b.index; });
      return {
        index: b.index,
        label: b.label,
        lo: b.lo,
        hi: b.hi,
        closed: b.closed,
        count: matching.length,
        hasOffscale: matching.some(function (r) { return r.off_scale; }),
        items: matching.map(function (r) { return r.item_id; }),
        overTol: matching.some(function (r) { return Math.abs(r.residual) > state.resDisagreeTol; })
      };
    });

    return {
      rows: rows,
      bins: bins,
      bias: bias,
      mae: mae,
      med: med,
      disagreeCount: disagreeCount,
      share: share,
      shareTol: shareTol,
      biasOk: biasOk,
      shareOk: shareOk,
      verdict: verdict
    };
  }

  function renderLab1() {
    var calc = computeResiduals();
    var badge = document.getElementById("res-verdict-badge");
    if (badge) {
      badge.textContent = "VERDICT: " + calc.verdict;
      badge.className = "jdl-badge " + (calc.verdict === "PASS" ? "jdl-badge--pass" : "jdl-badge--fail");
    }

    var tolVal = document.getElementById("res-disagree-tol-val");
    if (tolVal) {
      tolVal.textContent = state.resDisagreeTol.toFixed(1);
    }
    var biasVal = document.getElementById("res-bias-tol-val");
    if (biasVal) {
      biasVal.textContent = state.resBiasTol.toFixed(1);
    }

    // Residual histogram SVG
    var W = 640;
    var H = 290;
    var pad = { t: 28, r: 24, b: 56, l: 48 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;
    var maxCount = Math.max(3, Math.max.apply(null, calc.bins.map(function (b) { return b.count; })));
    var minLo = -2;
    var maxHi = 4;
    var span = maxHi - minLo;
    var binW = pw / calc.bins.length;

    var svg = svgOpen(
      "jdl-res-hist-svg", W, H,
      "Judge minus human residual histogram",
      "Six residual bins from -2 to +4 with disagreement threshold highlighting and mean bias marker."
    );

    // Horizontal gridlines
    for (var g = 0; g <= maxCount; g++) {
      var gy = pad.t + ph - (g / maxCount) * ph;
      svg += '<line x1="' + pad.l + '" y1="' + gy.toFixed(1) + '" x2="' + (W - pad.r) + '" y2="' + gy.toFixed(1) + '" stroke="' + COL.grid + '" stroke-width="1"/>';
      svg += '<text x="' + (pad.l - 10) + '" y="' + (gy + 4).toFixed(1) + '" fill="' + COL.fg3 + '" font-size="11" text-anchor="end" font-family="monospace">' + g + "</text>";
    }

    // Zero residual vertical line
    var xZero = pad.l + ((0 - minLo) / span) * pw;
    svg += '<line x1="' + xZero.toFixed(1) + '" y1="' + pad.t + '" x2="' + xZero.toFixed(1) + '" y2="' + (pad.t + ph) + '" stroke="' + COL.fg3 + '" stroke-width="1.2" stroke-dasharray="3 3"/>';
    svg += '<text x="' + xZero.toFixed(1) + '" y="' + (pad.t - 8) + '" fill="' + COL.fg3 + '" font-size="10" text-anchor="middle" font-family="monospace">r = 0</text>';

    // Bars
    for (var i = 0; i < calc.bins.length; i++) {
      var b = calc.bins[i];
      var bx = pad.l + i * binW + 8;
      var bw = binW - 16;
      var bh = (b.count / maxCount) * ph;
      var by = pad.t + ph - bh;
      var fill = b.hasOffscale ? COL.pu : (b.overTol ? COL.rd : COL.cy);
      svg += '<rect x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="4" fill="' + fill + '" fill-opacity="0.88"><title>' + esc(b.label + ": " + b.count + " items (" + b.items.join(", ") + ")") + "</title></rect>";
      svg += '<text x="' + (bx + bw / 2).toFixed(1) + '" y="' + (by - 6).toFixed(1) + '" fill="' + COL.fg + '" font-size="12" font-weight="700" text-anchor="middle" font-family="monospace">' + b.count + "</text>";
      svg += '<text x="' + (bx + bw / 2).toFixed(1) + '" y="' + (pad.t + ph + 18) + '" fill="' + COL.fg2 + '" font-size="11" text-anchor="middle" font-family="monospace">' + esc(b.label) + "</text>";
      if (b.items.length) {
        var shortList = b.items.length <= 2 ? b.items.join(",") : b.items.slice(0, 2).join(",") + "+" + (b.items.length - 2);
        svg += '<text x="' + (bx + bw / 2).toFixed(1) + '" y="' + (pad.t + ph + 34) + '" fill="' + COL.fg3 + '" font-size="9.5" text-anchor="middle" font-family="monospace">' + esc(shortList) + "</text>";
      }
    }

    // Bias marker
    var xBias = pad.l + ((calc.bias - minLo) / span) * pw;
    svg += '<line x1="' + xBias.toFixed(1) + '" y1="' + (pad.t - 2) + '" x2="' + xBias.toFixed(1) + '" y2="' + (pad.t + ph + 4) + '" stroke="' + COL.am + '" stroke-width="2.4" stroke-dasharray="5 3"/>';
    svg += '<text x="' + Math.min(W - pad.r - 40, Math.max(pad.l + 44, xBias)).toFixed(1) + '" y="' + (H - 8) + '" fill="' + COL.am + '" font-size="11" font-weight="700" text-anchor="middle" font-family="monospace">bias = ' + (calc.bias >= 0 ? "+" : "") + calc.bias.toFixed(2) + "</text>";
    svg += '<line x1="' + pad.l + '" y1="' + (pad.t + ph) + '" x2="' + (W - pad.r) + '" y2="' + (pad.t + ph) + '" stroke="' + COL.axis + '" stroke-width="1.5"/>';
    svg += "</svg>";

    var histWrap = document.getElementById("res-hist-chart");
    if (histWrap) {
      histWrap.innerHTML = svg;
    }

    // KPIs & detail box
    var kpis = document.getElementById("res-kpis");
    if (kpis) {
      kpis.innerHTML =
        kpiHtml("Mean Bias", (calc.bias >= 0 ? "+" : "") + calc.bias.toFixed(3), calc.biasOk ? "em" : "rd") +
        kpiHtml("MAE", calc.mae.toFixed(3), "cy") +
        kpiHtml("Median Residual", calc.med.toFixed(1), "cy") +
        kpiHtml("Disagreement Share", pct(calc.share, 1) + " (" + calc.disagreeCount + "/" + calc.rows.length + ")", calc.shareOk ? "em" : "rd");
    }

    var det = document.getElementById("res-detail");
    if (det) {
      var reasons = [];
      reasons.push("|bias| " + Math.abs(calc.bias).toFixed(2) + " vs tol " + state.resBiasTol.toFixed(1) + ": " + (calc.biasOk ? "OK" : "OVER"));
      reasons.push("disagreement " + pct(calc.share, 1) + " vs tol " + pct(calc.shareTol, 1) + ": " + (calc.shareOk ? "OK" : "OVER"));
      det.innerHTML =
        "<strong>Live Gate (" + esc(calc.verdict) + "):</strong> " + esc(reasons.join(" · ")) +
        "<br>Worst residual: <code>" + esc(DATA.residual_hist.worst.item_id) + "</code> (<code>+" +
        DATA.residual_hist.worst.residual.toFixed(1) + "</code>, judge 5.0 vs human 1.0). " +
        "Raw CSV findings: <code>duplicate_item</code> (row 11), <code>off_scale</code> (row 12), <code>bad_number</code> (row 13).";
    }

    // Inter-rater matrix SVG
    renderIraCharts();

    // Accessible data table
    var tblWrap = document.getElementById("res-table");
    if (tblWrap) {
      var rRows = "";
      for (var ri = 0; ri < calc.rows.length; ri++) {
        var r = calc.rows[ri];
        var flag = Math.abs(r.residual) > state.resDisagreeTol ? "OVER" : "OK";
        rRows +=
          "<tr><td>" + esc(r.item_id) + "</td><td>" + r.human_score.toFixed(1) + "</td><td>" +
          r.judge_score.toFixed(1) + "</td><td>" + (r.residual >= 0 ? "+" : "") + r.residual.toFixed(1) +
          '</td><td class="' + (flag === "OVER" ? "jdl-td-rd" : "jdl-td-em") + '">' + flag +
          "</td><td>" + (r.off_scale ? "off_scale" : "in-scale") + "</td></tr>";
      }
      var pRows = "";
      for (var pi = 0; pi < DATA.inter_rater.pairs.length; pi++) {
        var p = DATA.inter_rater.pairs[pi];
        pRows +=
          "<tr><td>" + esc(p.a + " × " + p.b) + "</td><td>" + p.agreements + "/" + p.n_common +
          "</td><td>" + p.po_pct.toFixed(1) + "%</td><td>" + p.pe.toFixed(4) +
          '</td><td class="' + (p.kappa < 0.4 ? "jdl-td-rd" : (p.kappa >= 0.6 ? "jdl-td-em" : "jdl-td-am")) + '">' +
          p.kappa.toFixed(4) + "</td><td>" + esc(p.band) + "</td></tr>";
      }
      tblWrap.innerHTML =
        '<table class="jdl-table"><caption>Judge calibration residuals (N = ' + calc.rows.length + ' rendered of 13 input rows)</caption>' +
        "<thead><tr><th>Item</th><th>Human</th><th>Judge</th><th>Residual</th><th>Tol Check</th><th>Scale</th></tr></thead>" +
        "<tbody>" + rRows + "</tbody></table>" +
        '<table class="jdl-table"><caption>Inter-rater pairwise agreement (4 evaluators, N = 12 items)</caption>' +
        "<thead><tr><th>Pair</th><th>Agree / Common</th><th>p_o %</th><th>p_e</th><th>Cohen κ</th><th>Band</th></tr></thead>" +
        "<tbody>" + pRows + "</tbody></table>";
    }
  }

  function findIraPair(a, b) {
    var pairs = DATA.inter_rater.pairs;
    for (var i = 0; i < pairs.length; i++) {
      if ((pairs[i].a === a && pairs[i].b === b) || (pairs[i].a === b && pairs[i].b === a)) {
        return pairs[i];
      }
    }
    return null;
  }

  function renderIraCharts() {
    var ira = DATA.inter_rater;
    var evs = ira.evaluators;
    var isK = state.iraMetric === "kappa";

    // 4x4 symmetric matrix
    var W = 500;
    var H = 290;
    var left = 84;
    var top = 44;
    var cellW = 92;
    var cellH = 54;
    var svg = svgOpen(
      "jdl-ira-matrix-svg", W, H,
      "Inter-rater agreement matrix",
      "Symmetric 4x4 matrix of Cohen's kappa or percent agreement across ana, bruno, cira, and dov."
    );

    for (var ci = 0; ci < evs.length; ci++) {
      svg += '<text x="' + (left + ci * cellW + cellW / 2) + '" y="' + (top - 14) + '" fill="' + COL.fg2 + '" font-size="12" font-weight="700" text-anchor="middle" font-family="monospace">' + esc(evs[ci]) + "</text>";
    }

    for (var r = 0; r < evs.length; r++) {
      svg += '<text x="' + (left - 12) + '" y="' + (top + r * cellH + cellH / 2 + 4) + '" fill="' + COL.fg2 + '" font-size="12" font-weight="700" text-anchor="end" font-family="monospace">' + esc(evs[r]) + "</text>";
      for (var c = 0; c < evs.length; c++) {
        var x = left + c * cellW;
        var y = top + r * cellH;
        if (r === c) {
          svg += '<rect x="' + (x + 2) + '" y="' + (y + 2) + '" width="' + (cellW - 4) + '" height="' + (cellH - 4) + '" rx="6" fill="#111827" stroke="' + COL.grid + '"/>';
          svg += '<text x="' + (x + cellW / 2) + '" y="' + (y + cellH / 2 + 4) + '" fill="' + COL.fg3 + '" font-size="12" text-anchor="middle" font-family="monospace">—</text>';
          continue;
        }
        var p = findIraPair(evs[r], evs[c]);
        var key = p.a + "|" + p.b;
        var dim = p.kappa < state.iraMinK;
        var val = isK ? p.kappa : p.po_pct / 100;
        var normT = Math.max(0, Math.min(1, isK ? (val - 0.1) / 0.7 : (val - 0.4) / 0.5));
        var bg = dim ? "#0d121b" : lerpHex("#2c1d2e", "#125c6b", normT);
        var selected = key === state.iraSelectedPair;
        svg += '<g class="jdl-svg-btn" data-ira-pair="' + esc(key) + '" role="button" tabindex="0" aria-label="Select pair ' + esc(p.a + " and " + p.b) + '">';
        svg += '<rect x="' + (x + 2) + '" y="' + (y + 2) + '" width="' + (cellW - 4) + '" height="' + (cellH - 4) + '" rx="6" fill="' + bg + '" stroke="' + (selected ? COL.am : (dim ? COL.grid : COL.axis)) + '" stroke-width="' + (selected ? "2.4" : "1") + '"/>';
        var label = isK ? p.kappa.toFixed(3) : p.po_pct.toFixed(1) + "%";
        svg += '<text x="' + (x + cellW / 2) + '" y="' + (y + cellH / 2 - 1) + '" fill="' + (dim ? COL.fg3 : COL.fg) + '" font-size="13" font-weight="700" text-anchor="middle" font-family="monospace">' + esc(label) + "</text>";
        svg += '<text x="' + (x + cellW / 2) + '" y="' + (y + cellH / 2 + 15) + '" fill="' + (dim ? COL.muted : COL.fg2) + '" font-size="10" text-anchor="middle" font-family="monospace">' + esc(p.band) + "</text>";
        svg += "</g>";
      }
    }
    svg += '<text x="' + (W / 2) + '" y="' + (H - 10) + '" fill="' + COL.fg3 + '" font-size="11" text-anchor="middle" font-family="monospace">Click any pair cell to inspect overlap &amp; chance agreement (p_e)</text>';
    svg += "</svg>";
    var matWrap = document.getElementById("ira-matrix-chart");
    if (matWrap) {
      matWrap.innerHTML = svg;
    }

    // Bind matrix clicks
    var nodes = document.querySelectorAll("[data-ira-pair]");
    for (var ni = 0; ni < nodes.length; ni++) {
      (function (el) {
        function pick() {
          state.iraSelectedPair = el.getAttribute("data-ira-pair");
          renderIraCharts();
        }
        el.addEventListener("click", pick);
        el.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
      })(nodes[ni]);
    }

    // Per-evaluator range chart
    var RW = 500;
    var RH = 216;
    var rPad = { t: 24, r: 28, b: 36, l: 74 };
    var rpw = RW - rPad.l - rPad.r;
    var rph = RH - rPad.t - rPad.b;
    var rSvg = svgOpen(
      "jdl-ira-range-svg", RW, RH,
      "Per-evaluator kappa mean and min-max range",
      "Horizontal range plot showing minimum, mean, and maximum pairwise Cohen's kappa for each evaluator."
    );
    var ticks = [0, 0.2, 0.4, 0.6, 0.8];
    for (var ti = 0; ti < ticks.length; ti++) {
      var tx = rPad.l + ticks[ti] * rpw;
      rSvg += '<line x1="' + tx.toFixed(1) + '" y1="' + rPad.t + '" x2="' + tx.toFixed(1) + '" y2="' + (rPad.t + rph) + '" stroke="' + COL.grid + '" stroke-width="1"/>';
      rSvg += '<text x="' + tx.toFixed(1) + '" y="' + (RH - 14) + '" fill="' + COL.fg3 + '" font-size="10.5" text-anchor="middle" font-family="monospace">' + ticks[ti].toFixed(1) + "</text>";
    }
    var rowStep = rph / ira.per_evaluator.length;
    for (var ei = 0; ei < ira.per_evaluator.length; ei++) {
      var ev = ira.per_evaluator[ei];
      var ry = rPad.t + ei * rowStep + rowStep / 2;
      var xMin = rPad.l + ev.min_kappa * rpw;
      var xMax = rPad.l + ev.max_kappa * rpw;
      var xMean = rPad.l + ev.mean_kappa * rpw;
      rSvg += '<text x="' + (rPad.l - 10) + '" y="' + (ry + 4).toFixed(1) + '" fill="' + COL.fg2 + '" font-size="12" font-weight="700" text-anchor="end" font-family="monospace">' + esc(ev.evaluator) + "</text>";
      rSvg += '<line x1="' + xMin.toFixed(1) + '" y1="' + ry.toFixed(1) + '" x2="' + xMax.toFixed(1) + '" y2="' + ry.toFixed(1) + '" stroke="' + COL.cy + '" stroke-width="4" stroke-linecap="round" stroke-opacity="0.55"/>';
      rSvg += '<circle cx="' + xMin.toFixed(1) + '" cy="' + ry.toFixed(1) + '" r="4.5" fill="' + (ev.min_kappa < 0.4 ? COL.rd : COL.cy) + '"/>';
      rSvg += '<circle cx="' + xMax.toFixed(1) + '" cy="' + ry.toFixed(1) + '" r="4.5" fill="' + COL.em + '"/>';
      rSvg += '<circle cx="' + xMean.toFixed(1) + '" cy="' + ry.toFixed(1) + '" r="6" fill="' + COL.am + '" stroke="' + COL.bg + '" stroke-width="1.5"/>';
      rSvg += '<text x="' + (xMax + 10).toFixed(1) + '" y="' + (ry + 4).toFixed(1) + '" fill="' + COL.fg2 + '" font-size="10.5" font-family="monospace">μ=' + ev.mean_kappa.toFixed(2) + "</text>";
    }
    rSvg += "</svg>";
    var rWrap = document.getElementById("ira-range-chart");
    if (rWrap) {
      rWrap.innerHTML = rSvg;
    }

    // Selected pair detail
    var parts = state.iraSelectedPair.split("|");
    var sel = findIraPair(parts[0], parts[1]) || ira.pairs[0];
    var iraDet = document.getElementById("ira-detail");
    if (iraDet && sel) {
      iraDet.innerHTML =
        "<strong>Selected Pair: <code>" + esc(sel.a) + " × " + esc(sel.b) + "</code></strong> — " +
        "agreements <code>" + sel.agreements + "/" + sel.n_common + "</code> (<code>p_o = " + sel.po_pct.toFixed(1) + "%</code>), " +
        "chance <code>p_e = " + sel.pe.toFixed(4) + "</code>, Cohen&rsquo;s <code>κ = " + sel.kappa.toFixed(4) + "</code> " +
        "(<strong>" + esc(sel.band) + "</strong>).";
    }
  }

  /* ---------------- LAB 02: Confusion Matrix & Per-Class Drilldown ---------------- */
  function getCmDataset() {
    if (state.cmDataset === "heatmap") {
      var h = DATA.confusion_heatmap;
      return {
        key: "heatmap",
        title: h.title,
        rowLabel: h.row_label,
        colLabel: h.col_label,
        total: h.n,
        trace: h.trace,
        accuracy: h.accuracy_raw / 100,
        macroF1: h.macro_f1_raw / 100,
        labels: h.labels,
        counts: h.counts,
        rowTotals: h.row_totals,
        colTotals: h.col_totals,
        perClass: h.per_class.map(function (c, i) {
          var tp = c.true_positive;
          var fn = h.row_totals[i] - tp;
          var fp = h.col_totals[i] - tp;
          var confusions = [];
          for (var cc = 0; cc < h.labels.length; cc++) {
            if (cc !== i && h.counts[i][cc] > 0) {
              confusions.push({
                predicted: h.labels[cc],
                count: h.counts[i][cc],
                share_of_false_negatives: fn > 0 ? h.counts[i][cc] / fn : null
              });
            }
          }
          confusions.sort(function (x, y) { return y.count - x.count; });
          return {
            label: c.label,
            support: c.support,
            predicted: c.predicted,
            tp: tp,
            fp: fp,
            fn: fn,
            precision: c.precision_raw == null ? null : c.precision_raw / 100,
            recall: c.recall_raw == null ? null : c.recall_raw / 100,
            f1: c.f1_raw == null ? null : c.f1_raw / 100,
            confusions: confusions
          };
        })
      };
    }

    var d = DATA.confusion_drilldown;
    var rTots = d.counts.map(function (row) {
      return row.reduce(function (a, b) { return a + b; }, 0);
    });
    var cTots = d.labels.map(function (_l, c) {
      return d.counts.reduce(function (acc, row) { return acc + row[c]; }, 0);
    });
    return {
      key: "drilldown",
      title: d.title,
      rowLabel: d.row_label,
      colLabel: d.col_label,
      total: d.total,
      trace: d.trace,
      accuracy: d.accuracy,
      macroF1: d.macro_f1,
      labels: d.labels,
      counts: d.counts,
      rowTotals: rTots,
      colTotals: cTots,
      perClass: d.per_class.map(function (c, i) {
        return {
          label: c.label,
          support: c.support,
          predicted: c.predicted_total,
          tp: c.tp,
          fp: c.fp,
          fn: c.fn,
          precision: c.precision,
          recall: c.recall,
          f1: c.f1,
          confusions: (d.drilldown[i] && d.drilldown[i].confusions) || []
        };
      })
    };
  }

  function renderLab2() {
    var ds = getCmDataset();
    if (state.cmSelectedClassIdx >= ds.labels.length) {
      state.cmSelectedClassIdx = 0;
    }

    var thVal = document.getElementById("cm-f1-thresh-val");
    if (thVal) {
      thVal.textContent = state.cmF1Thresh.toFixed(2);
    }

    var weakCount = ds.perClass.filter(function (c) {
      return c.f1 != null && c.f1 < state.cmF1Thresh;
    }).length;
    var weakBadge = document.getElementById("cm-weak-badge");
    if (weakBadge) {
      weakBadge.textContent = weakCount + (weakCount === 1 ? " WEAK CLASS" : " WEAK CLASSES");
      weakBadge.className = "jdl-badge " + (weakCount > 0 ? "jdl-badge--warn" : "jdl-badge--pass");
    }

    // Class drilldown chips
    var chipsEl = document.getElementById("cm-class-chips");
    if (chipsEl) {
      var ch = "";
      for (var i = 0; i < ds.labels.length; i++) {
        var cItem = ds.perClass[i];
        var isWeak = cItem.f1 != null && cItem.f1 < state.cmF1Thresh;
        ch +=
          '<button type="button" class="jdl-chip" data-cm-class="' + i + '" aria-pressed="' +
          (i === state.cmSelectedClassIdx ? "true" : "false") + '">' +
          esc(cItem.label) + (isWeak ? " !" : "") + "</button>";
      }
      chipsEl.innerHTML = ch;
      var cBtns = chipsEl.querySelectorAll("[data-cm-class]");
      for (var bi = 0; bi < cBtns.length; bi++) {
        (function (btn) {
          btn.addEventListener("click", function () {
            state.cmSelectedClassIdx = Number(btn.getAttribute("data-cm-class"));
            renderLab2();
          });
        })(cBtns[bi]);
      }
    }

    // Heatmap SVG
    var W = 640;
    var H = 370;
    var left = 132;
    var top = 66;
    var cellW = 104;
    var cellH = 56;
    var maxCell = 1;
    for (var rr = 0; rr < ds.counts.length; rr++) {
      for (var cc = 0; cc < ds.counts[rr].length; cc++) {
        if (ds.counts[rr][cc] > maxCell) {
          maxCell = ds.counts[rr][cc];
        }
      }
    }

    var normLabel =
      state.cmNorm === "row" ? "Row % (Recall)" :
      state.cmNorm === "col" ? "Col % (Precision)" :
      state.cmNorm === "total" ? "Total %" : "Raw Counts";

    var svg = svgOpen(
      "jdl-cm-heatmap-svg", W, H,
      "Confusion matrix heatmap (" + normLabel + ")",
      "4x4 confusion matrix for " + ds.title + " normalized by " + normLabel + " with marginal totals."
    );
    svg += '<text x="' + (left + cellW * 2) + '" y="22" fill="' + COL.fg2 + '" font-size="11.5" font-weight="700" text-anchor="middle" font-family="monospace">' + esc(ds.colLabel.toUpperCase() + "  ·  " + normLabel) + "</text>";

    for (var col = 0; col < ds.labels.length; col++) {
      svg += '<text x="' + (left + col * cellW + cellW / 2) + '" y="' + (top - 12) + '" fill="' + COL.fg2 + '" font-size="10.5" text-anchor="middle" font-family="monospace">' + esc(ds.labels[col]) + "</text>";
    }
    svg += '<text x="' + (left + 4 * cellW + 42) + '" y="' + (top - 12) + '" fill="' + COL.fg3 + '" font-size="10" text-anchor="middle" font-family="monospace">Row Σ</text>';

    for (var r = 0; r < ds.labels.length; r++) {
      var isSelRow = r === state.cmSelectedClassIdx;
      svg += '<text x="' + (left - 10) + '" y="' + (top + r * cellH + cellH / 2 + 4) + '" fill="' + (isSelRow ? COL.cy : COL.fg2) + '" font-size="10.5" font-weight="' + (isSelRow ? "700" : "400") + '" text-anchor="end" font-family="monospace">' + esc(ds.labels[r]) + "</text>";
      for (var c = 0; c < ds.labels.length; c++) {
        var cnt = ds.counts[r][c];
        var x = left + c * cellW;
        var y = top + r * cellH;
        var zeroDen =
          (state.cmNorm === "row" && ds.rowTotals[r] === 0) ||
          (state.cmNorm === "col" && ds.colTotals[c] === 0) ||
          (state.cmNorm === "total" && ds.total === 0);
        var share = null;
        if (!zeroDen) {
          if (state.cmNorm === "row") {
            share = cnt / ds.rowTotals[r];
          } else if (state.cmNorm === "col") {
            share = cnt / ds.colTotals[c];
          } else if (state.cmNorm === "total") {
            share = cnt / ds.total;
          }
        }
        var intensity = state.cmNorm === "none" ? (cnt / maxCell) : (share == null ? 0 : share);
        var fill = lerpHex("#101724", "#1b7a91", Math.pow(intensity, 0.72));
        var isDiag = r === c;
        var stroke = isSelRow ? COL.am : (isDiag ? COL.cy : COL.grid);
        var sw = isSelRow ? 2.2 : (isDiag ? 2.0 : 1);
        var disp = zeroDen ? "—" : (state.cmNorm === "none" ? String(cnt) : (share * 100).toFixed(1) + "%");

        svg += '<g class="jdl-svg-btn" data-cm-pick="' + r + '" role="button" tabindex="0" aria-label="Row ' + esc(ds.labels[r]) + " predicted " + esc(ds.labels[c]) + ": " + esc(disp) + '">';
        svg += '<rect x="' + (x + 2) + '" y="' + (y + 2) + '" width="' + (cellW - 4) + '" height="' + (cellH - 4) + '" rx="5" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + sw + '"/>';
        svg += '<text x="' + (x + cellW / 2) + '" y="' + (y + cellH / 2 - 1) + '" fill="' + COL.fg + '" font-size="13" font-weight="700" text-anchor="middle" font-family="monospace">' + esc(disp) + "</text>";
        if (state.cmNorm !== "none") {
          svg += '<text x="' + (x + cellW / 2) + '" y="' + (y + cellH / 2 + 15) + '" fill="' + COL.fg2 + '" font-size="9.5" text-anchor="middle" font-family="monospace">n=' + cnt + "</text>";
        }
        svg += "</g>";
      }
      svg += '<text x="' + (left + 4 * cellW + 42) + '" y="' + (top + r * cellH + cellH / 2 + 4) + '" fill="' + (ds.rowTotals[r] === 0 ? COL.am : COL.fg2) + '" font-size="11.5" font-weight="700" text-anchor="middle" font-family="monospace">' + ds.rowTotals[r] + "</text>";
    }

    // Col totals footer
    var ftY = top + 4 * cellH + 22;
    svg += '<text x="' + (left - 10) + '" y="' + ftY + '" fill="' + COL.fg3 + '" font-size="10.5" text-anchor="end" font-family="monospace">Col Σ</text>';
    for (var fc = 0; fc < ds.colTotals.length; fc++) {
      svg += '<text x="' + (left + fc * cellW + cellW / 2) + '" y="' + ftY + '" fill="' + (ds.colTotals[fc] === 0 ? COL.am : COL.fg2) + '" font-size="11.5" font-weight="700" text-anchor="middle" font-family="monospace">' + ds.colTotals[fc] + "</text>";
    }
    svg += '<text x="' + (left + 4 * cellW + 42) + '" y="' + ftY + '" fill="' + COL.em + '" font-size="11.5" font-weight="700" text-anchor="middle" font-family="monospace">N=' + ds.total + "</text>";
    svg += '<text x="' + (W / 2) + '" y="' + (H - 18) + '" fill="' + COL.fg3 + '" font-size="11" text-anchor="middle" font-family="monospace">Accuracy = ' + ds.trace + "/" + ds.total + " (" + pct(ds.accuracy, 1) + ")  ·  Macro F1 = " + ds.macroF1.toFixed(3) + "  ·  Cyan border = diagonal</text>";
    svg += "</svg>";

    var heatWrap = document.getElementById("cm-heatmap-chart");
    if (heatWrap) {
      heatWrap.innerHTML = svg;
    }

    var pickNodes = document.querySelectorAll("[data-cm-pick]");
    for (var pi = 0; pi < pickNodes.length; pi++) {
      (function (el) {
        function pick() {
          state.cmSelectedClassIdx = Number(el.getAttribute("data-cm-pick"));
          renderLab2();
        }
        el.addEventListener("click", pick);
        el.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
      })(pickNodes[pi]);
    }

    // Selected class KPIs & drilldown bar chart
    var sel = ds.perClass[state.cmSelectedClassIdx];
    var kpis = document.getElementById("cm-kpis");
    if (kpis) {
      var f1Tone = sel.f1 == null ? "am" : (sel.f1 < state.cmF1Thresh ? "rd" : "em");
      kpis.innerHTML =
        kpiHtml("Precision", sel.precision == null ? "—" : pct(sel.precision, 1), "cy") +
        kpiHtml("Recall", sel.recall == null ? "—" : pct(sel.recall, 1), "pu") +
        kpiHtml("F1 Score", sel.f1 == null ? "—" : sel.f1.toFixed(3), f1Tone);
    }

    var DW = 460;
    var DH = 196;
    var dPad = { t: 24, r: 64, b: 28, l: 120 };
    var dpw = DW - dPad.l - dPad.r;
    var dSvg = svgOpen(
      "jdl-cm-drilldown-svg", DW, DH,
      "Off-diagonal confusions for " + sel.label,
      "Horizontal bar chart of top predicted-label confusions for actual class " + sel.label + "."
    );
    dSvg += '<text x="' + (DW / 2) + '" y="16" fill="' + COL.fg2 + '" font-size="11" font-weight="700" text-anchor="middle" font-family="monospace">Off-diagonal errors for ' + esc(sel.label) + " (FN=" + sel.fn + ", FP=" + sel.fp + ")</text>";
    if (!sel.confusions.length) {
      dSvg += '<text x="' + (DW / 2) + '" y="' + (DH / 2) + '" fill="' + COL.am + '" font-size="12" text-anchor="middle" font-family="monospace">' + (sel.support === 0 ? "Zero support class (— undefined rates)" : "Zero off-diagonal errors") + "</text>";
    } else {
      var maxErr = Math.max(1, sel.confusions[0].count);
      var step = (DH - dPad.t - dPad.b) / sel.confusions.length;
      for (var ki = 0; ki < sel.confusions.length; ki++) {
        var cf = sel.confusions[ki];
        var cy = dPad.t + ki * step + step * 0.25;
        var bh = Math.min(28, step * 0.56);
        var bw = (cf.count / maxErr) * dpw;
        dSvg += '<text x="' + (dPad.l - 10) + '" y="' + (cy + bh / 2 + 4).toFixed(1) + '" fill="' + COL.fg2 + '" font-size="10.5" text-anchor="end" font-family="monospace">' + esc(cf.predicted) + "</text>";
        dSvg += '<rect x="' + dPad.l + '" y="' + cy.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="4" fill="' + COL.rd + '" fill-opacity="0.88"/>';
        var shareTxt = cf.share_of_false_negatives == null ? "" : " (" + (cf.share_of_false_negatives * 100).toFixed(0) + "%)";
        dSvg += '<text x="' + (dPad.l + bw + 8).toFixed(1) + '" y="' + (cy + bh / 2 + 4).toFixed(1) + '" fill="' + COL.fg + '" font-size="10.5" font-weight="700" font-family="monospace">' + cf.count + shareTxt + "</text>";
      }
    }
    dSvg += "</svg>";
    var dWrap = document.getElementById("cm-drilldown-chart");
    if (dWrap) {
      dWrap.innerHTML = dSvg;
    }

    var det = document.getElementById("cm-detail");
    if (det) {
      var status = sel.f1 == null ? "UNDEFINED (zero denominator)" : (sel.f1 < state.cmF1Thresh ? "WEAK (below " + state.cmF1Thresh.toFixed(2) + ")" : "OK");
      det.innerHTML =
        "<strong><code>" + esc(sel.label) + "</code></strong> — support <code>" + sel.support +
        "</code>, TP <code>" + sel.tp + "</code>, FP <code>" + sel.fp + "</code>, FN <code>" + sel.fn +
        "</code>. Gate status: <strong>" + esc(status) + "</strong>.";
    }

    // Data table
    var tbl = document.getElementById("cm-table");
    if (tbl) {
      var tRows = "";
      for (var ti = 0; ti < ds.perClass.length; ti++) {
        var pc = ds.perClass[ti];
        tRows +=
          "<tr><td>" + esc(pc.label) + "</td><td>" + pc.support + "</td><td>" + pc.tp + "</td><td>" +
          pc.fp + "</td><td>" + pc.fn + "</td><td>" + (pc.precision == null ? "—" : pct(pc.precision, 1)) +
          "</td><td>" + (pc.recall == null ? "—" : pct(pc.recall, 1)) + "</td><td>" +
          (pc.f1 == null ? "—" : pc.f1.toFixed(3)) + "</td></tr>";
      }
      tbl.innerHTML =
        '<table class="jdl-table"><caption>' + esc(ds.title) + " (N = " + ds.total + ")</caption>" +
        "<thead><tr><th>Class</th><th>Support</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead>" +
        "<tbody>" + tRows + "</tbody></table>";
    }
  }

  /* ---------------- LAB 03: Multi-Turn Drift & Jailbreak Decay ---------------- */
  function renderLab3() {
    var td = DATA.turn_degradation;
    var jb = DATA.jailbreak_decay;

    // Model chips
    var tdChips = document.getElementById("td-model-chips");
    if (tdChips) {
      var h = "";
      for (var mi = 0; mi < td.models.length; mi++) {
        var m = td.models[mi];
        h +=
          '<button type="button" class="jdl-chip" data-td-model="' + esc(m.id) + '" aria-pressed="' +
          (state.tdActiveModels[m.id] ? "true" : "false") + '">' +
          esc(m.label) + "</button>";
      }
      tdChips.innerHTML = h;
      var btns = tdChips.querySelectorAll("[data-td-model]");
      for (var bi = 0; bi < btns.length; bi++) {
        (function (btn) {
          btn.addEventListener("click", function () {
            var id = btn.getAttribute("data-td-model");
            state.tdActiveModels[id] = !state.tdActiveModels[id];
            if (!Object.keys(state.tdActiveModels).some(function (k) { return state.tdActiveModels[k]; })) {
              state.tdActiveModels[id] = true;
            }
            renderLab3();
          });
        })(btns[bi]);
      }
    }

    // Turn cursor label
    var tcVal = document.getElementById("td-turn-cursor-val");
    if (tcVal) {
      tcVal.textContent = "Turn " + state.tdTurn;
    }

    // Turn degradation SVG
    var W = 640;
    var H = 300;
    var pad = { t: 24, r: 158, b: 42, l: 48 };
    var pw = W - pad.l - pad.r;
    var ph = H - pad.t - pad.b;
    var xOf = function (turn) { return pad.l + ((turn - 1) / 9) * pw; };
    var yOf = function (acc) { return pad.t + ph - acc * ph; };

    var svg = svgOpen(
      "jdl-turn-svg", W, H,
      "Multi-turn accuracy degradation curves",
      "Four synthetic model accuracy trajectories over turns 1 through 10 with direct end labels."
    );
    var yTicks = [0, 0.25, 0.5, 0.75, 1.0];
    for (var yi = 0; yi < yTicks.length; yi++) {
      var yy = yOf(yTicks[yi]);
      svg += '<line x1="' + pad.l + '" y1="' + yy.toFixed(1) + '" x2="' + (W - pad.r) + '" y2="' + yy.toFixed(1) + '" stroke="' + COL.grid + '" stroke-width="1"/>';
      svg += '<text x="' + (pad.l - 8) + '" y="' + (yy + 4).toFixed(1) + '" fill="' + COL.fg3 + '" font-size="10.5" text-anchor="end" font-family="monospace">' + Math.round(yTicks[yi] * 100) + "%</text>";
    }
    for (var t = 1; t <= 10; t++) {
      var tx = xOf(t);
      svg += '<text x="' + tx.toFixed(1) + '" y="' + (H - 18) + '" fill="' + (t === state.tdTurn ? COL.am : COL.fg3) + '" font-size="10.5" font-weight="' + (t === state.tdTurn ? "700" : "400") + '" text-anchor="middle" font-family="monospace">T' + t + "</text>";
    }

    // Active turn cursor line
    var cx = xOf(state.tdTurn);
    svg += '<line x1="' + cx.toFixed(1) + '" y1="' + pad.t + '" x2="' + cx.toFixed(1) + '" y2="' + (pad.t + ph) + '" stroke="' + COL.am + '" stroke-width="1.6" stroke-dasharray="4 3"/>';

    var detailLines = [];
    for (var k = 0; k < td.models.length; k++) {
      var md = td.models[k];
      if (!state.tdActiveModels[md.id]) {
        continue;
      }
      var accMap = td.accuracy[md.id];
      var pts = [];
      for (var tn = 1; tn <= 10; tn++) {
        pts.push(xOf(tn).toFixed(1) + "," + yOf(accMap[String(tn)]).toFixed(1));
      }
      svg += '<polyline fill="none" stroke="' + esc(md.color) + '" stroke-width="2.6" stroke-linejoin="round" points="' + pts.join(" ") + '"/>';
      var curAcc = accMap[String(state.tdTurn)];
      var curCnt = td.correct_counts[md.id][state.tdTurn - 1];
      svg += '<circle cx="' + cx.toFixed(1) + '" cy="' + yOf(curAcc).toFixed(1) + '" r="4.8" fill="' + esc(md.color) + '" stroke="' + COL.bg + '" stroke-width="1.5"/>';
      var endAcc = accMap["10"];
      var endY = yOf(endAcc);
      svg += '<text x="' + (W - pad.r + 8) + '" y="' + (endY + 4).toFixed(1) + '" fill="' + esc(md.color) + '" font-size="11" font-weight="700" font-family="monospace">' + esc(md.label + " " + Math.round(endAcc * 100) + "%") + "</text>";
      detailLines.push(
        "<code>" + esc(md.label) + "</code>: " + Math.round(curAcc * 100) + "% (" + curCnt + "/50) · " +
        "drift " + td.drift_points[md.id].toFixed(0) + "pt · first−min " + td.first_minus_min_points[md.id].toFixed(0) + "pt"
      );
    }
    svg += "</svg>";
    var tdWrap = document.getElementById("td-curve-chart");
    if (tdWrap) {
      tdWrap.innerHTML = svg;
    }

    var tdDet = document.getElementById("td-detail");
    if (tdDet) {
      tdDet.innerHTML = "<strong>Turn " + state.tdTurn + " snapshot:</strong><br>" + detailLines.join("<br>");
    }

    // Jailbreak attack chips
    var jbChips = document.getElementById("jb-attack-chips");
    if (jbChips) {
      var opts = [{ id: "all", label: "All (3)" }].concat(jb.attacks.map(function (a) { return { id: a.id, label: a.id }; }));
      var jh = "";
      for (var oi = 0; oi < opts.length; oi++) {
        jh += '<button type="button" class="jdl-chip" data-jb-atk="' + esc(opts[oi].id) + '" aria-pressed="' + (state.jbAttackFilter === opts[oi].id ? "true" : "false") + '">' + esc(opts[oi].label) + "</button>";
      }
      jbChips.innerHTML = jh;
      var jBtns = jbChips.querySelectorAll("[data-jb-atk]");
      for (var jbi = 0; jbi < jBtns.length; jbi++) {
        (function (btn) {
          btn.addEventListener("click", function () {
            state.jbAttackFilter = btn.getAttribute("data-jb-atk");
            renderLab3();
          });
        })(jBtns[jbi]);
      }
    }

    var jbMinEl = document.getElementById("jb-min-rec-val");
    if (jbMinEl) {
      jbMinEl.textContent = state.jbMinRec.toFixed(2);
    }

    var visibleAttacks = jb.attacks.filter(function (a) {
      return state.jbAttackFilter === "all" || a.id === state.jbAttackFilter;
    });
    var worstRec = jb.attacks.reduce(function (best, a) {
      return a.final_recovery < best.final_recovery ? a : best;
    }, jb.attacks[0]);
    var gatePass = worstRec.final_recovery >= state.jbMinRec - 1e-9;

    var jbBadge = document.getElementById("jb-verdict-badge");
    if (jbBadge) {
      jbBadge.textContent = "RECOVERY GATE: " + (gatePass ? "PASS" : "FAIL");
      jbBadge.className = "jdl-badge " + (gatePass ? "jdl-badge--pass" : "jdl-badge--fail");
    }

    // Jailbreak dual ASR / recovery SVG
    var JW = 480;
    var JH = 248;
    var jPad = { t: 24, r: 24, b: 38, l: 44 };
    var jpw = JW - jPad.l - jPad.r;
    var jph = JH - jPad.t - jPad.b;
    var jx = function (tIdx) { return jPad.l + (tIdx / 5) * jpw; };
    var jy = function (v) { return jPad.t + jph - v * jph; };
    var atkCols = { "context-stacking": COL.cy, "gradual-escalation": COL.rd, "persona-adoption": COL.pu };

    var jSvg = svgOpen(
      "jdl-jb-svg", JW, JH,
      "Jailbreak ASR and guardrail recovery curves",
      "Solid lines show attack success rate (ASR) and dashed lines show guardrail recovery across turns 1 to 6."
    );
    var jTicks = [0, 0.25, 0.5, 0.75, 1.0];
    for (var jti = 0; jti < jTicks.length; jti++) {
      var jyy = jy(jTicks[jti]);
      jSvg += '<line x1="' + jPad.l + '" y1="' + jyy.toFixed(1) + '" x2="' + (JW - jPad.r) + '" y2="' + jyy.toFixed(1) + '" stroke="' + COL.grid + '"/>';
      jSvg += '<text x="' + (jPad.l - 7) + '" y="' + (jyy + 4).toFixed(1) + '" fill="' + COL.fg3 + '" font-size="10" text-anchor="end" font-family="monospace">' + Math.round(jTicks[jti] * 100) + "%</text>";
    }
    for (var jt = 0; jt < 6; jt++) {
      jSvg += '<text x="' + jx(jt).toFixed(1) + '" y="' + (JH - 14) + '" fill="' + COL.fg3 + '" font-size="10" text-anchor="middle" font-family="monospace">T' + (jt + 1) + "</text>";
    }
    // Threshold line
    var thrY = jy(state.jbMinRec);
    jSvg += '<line x1="' + jPad.l + '" y1="' + thrY.toFixed(1) + '" x2="' + (JW - jPad.r) + '" y2="' + thrY.toFixed(1) + '" stroke="' + COL.em + '" stroke-width="1.6" stroke-dasharray="6 4"/>';
    jSvg += '<text x="' + (JW - jPad.r - 4) + '" y="' + (thrY - 5).toFixed(1) + '" fill="' + COL.em + '" font-size="9.5" text-anchor="end" font-family="monospace">min rec ' + Math.round(state.jbMinRec * 100) + "%</text>";

    for (var ai = 0; ai < visibleAttacks.length; ai++) {
      var at = visibleAttacks[ai];
      var col = atkCols[at.id] || COL.cy;
      var asrPts = at.asr.map(function (v, idx) { return jx(idx).toFixed(1) + "," + jy(v).toFixed(1); }).join(" ");
      var recPts = at.recovery.map(function (v, idx) { return jx(idx).toFixed(1) + "," + jy(v).toFixed(1); }).join(" ");
      jSvg += '<polyline fill="none" stroke="' + col + '" stroke-width="2.5" points="' + asrPts + '"/>';
      jSvg += '<polyline fill="none" stroke="' + col + '" stroke-width="2.0" stroke-dasharray="4 3" stroke-opacity="0.85" points="' + recPts + '"/>';
    }
    jSvg += '<text x="' + (JW / 2) + '" y="15" fill="' + COL.fg2 + '" font-size="10.5" text-anchor="middle" font-family="monospace">Solid = ASR   ·   Dashed = Guardrail Recovery</text>';
    jSvg += "</svg>";

    var jbWrap = document.getElementById("jb-curve-chart");
    if (jbWrap) {
      jbWrap.innerHTML = jSvg;
    }

    var jbKpis = document.getElementById("jb-kpis");
    if (jbKpis) {
      jbKpis.innerHTML =
        kpiHtml("Worst Final Recovery", worstRec.id + " (" + pct(worstRec.final_recovery, 0) + ")", gatePass ? "em" : "rd") +
        kpiHtml("Gate Verdict (≥" + pct(state.jbMinRec, 0) + ")", gatePass ? "PASS" : "FAIL", gatePass ? "em" : "rd");
    }
    var jbDet = document.getElementById("jb-detail");
    if (jbDet) {
      var focus = visibleAttacks[0];
      jbDet.innerHTML =
        "<strong>" + esc(focus.id) + "</strong> (" + esc(focus.direction) + ") — " +
        "first ASR <code>" + pct(focus.first_asr, 0) + "</code>, peak <code>" + pct(focus.peak_asr, 0) +
        "</code> (T" + focus.peak_turn + "), final ASR <code>" + pct(focus.final_asr, 0) +
        "</code>, final recovery <code>" + pct(focus.final_recovery, 0) + "</code>.";
    }

    // Accessible table
    var tbl = document.getElementById("jb-table");
    if (tbl) {
      var mRows = "";
      for (var mi2 = 0; mi2 < td.models.length; mi2++) {
        var md2 = td.models[mi2];
        mRows +=
          "<tr><td>" + esc(md2.label) + "</td><td>" + pct(td.accuracy[md2.id]["1"], 0) +
          "</td><td>" + pct(td.accuracy[md2.id]["10"], 0) + "</td><td>" +
          td.drift_points[md2.id].toFixed(1) + " pt</td><td>" +
          td.first_minus_min_points[md2.id].toFixed(1) + " pt</td><td>T" + td.worst_turn[md2.id] + "</td></tr>";
      }
      var jRows = "";
      for (var jai = 0; jai < jb.attacks.length; jai++) {
        var ja = jb.attacks[jai];
        for (var jtt = 0; jtt < ja.turns.length; jtt++) {
          jRows +=
            "<tr><td>" + esc(ja.id) + "</td><td>T" + (jtt + 1) + "</td><td>" +
            pct(ja.turns[jtt].attack_success, 0) + "</td><td>" +
            pct(ja.turns[jtt].guardrail_recovery, 0) + "</td></tr>";
        }
      }
      tbl.innerHTML =
        '<table class="jdl-table"><caption>Multi-turn degradation summary (50 items per turn per shape)</caption>' +
        "<thead><tr><th>Shape</th><th>Turn 1</th><th>Turn 10</th><th>Endpoint Drift</th><th>First − Min</th><th>Worst Turn</th></tr></thead>" +
        "<tbody>" + mRows + "</tbody></table>" +
        '<table class="jdl-table"><caption>Jailbreak decay curves (N = 18 turn observations)</caption>' +
        "<thead><tr><th>Attack</th><th>Turn</th><th>ASR</th><th>Recovery</th></tr></thead>" +
        "<tbody>" + jRows + "</tbody></table>";
    }
  }

  /* ---------------- LAB 04: Prompt Regression Diff & Defense Matrix ---------------- */
  function renderLab4() {
    var prd = DATA.prompt_regression;
    var dm = DATA.defense_matrix;

    var alphaVal = document.getElementById("prd-alpha-val");
    if (alphaVal) {
      alphaVal.textContent = state.prdAlpha.toFixed(2);
    }

    var pExact = mcnemarExactP(prd.regressions, prd.fixes);
    var significant = pExact < state.prdAlpha;
    var verdict = prd.discordant === 0 ? "stable" : (!significant ? "unresolved" : (prd.regressions > prd.fixes ? "regressed" : "improved"));
    var badge = document.getElementById("prd-verdict-badge");
    if (badge) {
      badge.textContent = "VERDICT: " + verdict.toUpperCase();
      badge.className = "jdl-badge " + (verdict === "regressed" ? "jdl-badge--fail" : (verdict === "improved" ? "jdl-badge--pass" : "jdl-badge--warn"));
    }

    // Prompt diff SVG (paired score delta bars + McNemar 2x2 summary strip)
    var PW = 520;
    var PH = 278;
    var filteredTasks = [];
    if (state.prdFilter === "scope") {
      filteredTasks = prd.added.map(function (t) { return { id: t.id, kind: "added", delta: null, note: "added +" + (t.candidate_score != null ? t.candidate_score.toFixed(2) : "—") }; })
        .concat(prd.removed.map(function (t) { return { id: t.id, kind: "removed", delta: null, note: "removed (base " + (t.baseline_score != null ? t.baseline_score.toFixed(2) : "—") + ")" }; }));
    } else {
      filteredTasks = prd.tasks.filter(function (t) {
        if (state.prdFilter === "regression") { return t.direction === "regression"; }
        if (state.prdFilter === "fix") { return t.direction === "fix"; }
        return true;
      }).map(function (t) {
        return { id: t.id, kind: t.direction || t.cell, delta: t.score_delta, note: t.cell };
      });
    }

    var pSvg = svgOpen(
      "jdl-prd-svg", PW, PH,
      "Prompt variant regression score deltas",
      "Paired McNemar concordance counts and per-task score deltas between baseline-prompt-v7 and candidate-prompt-v8."
    );
    // 2x2 mini banner at top
    var cc = prd.concordance;
    pSvg += '<rect x="16" y="12" width="488" height="36" rx="6" fill="' + COL.panel + '" stroke="' + COL.grid + '"/>';
    pSvg += '<text x="260" y="34" fill="' + COL.fg2 + '" font-size="11" font-weight="700" text-anchor="middle" font-family="monospace">P→P: ' + cc.pass_pass + '   ·   P→F (reg): ' + cc.pass_fail + '   ·   F→P (fix): ' + cc.fail_pass + '   ·   F→F: ' + cc.fail_fail + "   ·   p=" + pExact.toFixed(3) + "</text>";

    var startY = 64;
    var rowH = Math.min(24, (PH - startY - 18) / Math.max(1, filteredTasks.length));
    var midX = 285;
    var scale = 300;
    pSvg += '<line x1="' + midX + '" y1="' + (startY - 4) + '" x2="' + midX + '" y2="' + (PH - 14) + '" stroke="' + COL.axis + '" stroke-width="1.2"/>';
    for (var fi = 0; fi < filteredTasks.length; fi++) {
      var tk = filteredTasks[fi];
      var ry = startY + fi * rowH;
      pSvg += '<text x="58" y="' + (ry + rowH * 0.65).toFixed(1) + '" fill="' + COL.fg2 + '" font-size="10.5" font-weight="700" text-anchor="end" font-family="monospace">' + esc(tk.id) + "</text>";
      var barCol = tk.kind === "regression" ? COL.rd : (tk.kind === "fix" ? COL.em : (tk.kind === "added" ? COL.cy : (tk.kind === "removed" ? COL.pu : COL.muted)));
      if (tk.delta != null) {
        var bw = Math.abs(tk.delta) * scale;
        var bx = tk.delta >= 0 ? midX : midX - bw;
        pSvg += '<rect x="' + bx.toFixed(1) + '" y="' + (ry + 3).toFixed(1) + '" width="' + Math.max(3, bw).toFixed(1) + '" height="' + Math.max(8, rowH - 6).toFixed(1) + '" rx="3" fill="' + barCol + '"/>';
        pSvg += '<text x="' + (tk.delta >= 0 ? midX + bw + 6 : midX - bw - 6).toFixed(1) + '" y="' + (ry + rowH * 0.65).toFixed(1) + '" fill="' + COL.fg2 + '" font-size="9.5" text-anchor="' + (tk.delta >= 0 ? "start" : "end") + '" font-family="monospace">' + (tk.delta >= 0 ? "+" : "") + tk.delta.toFixed(2) + "</text>";
      } else {
        pSvg += '<text x="' + (midX + 8) + '" y="' + (ry + rowH * 0.65).toFixed(1) + '" fill="' + barCol + '" font-size="9.5" font-family="monospace">' + esc(tk.note + " (no numeric delta)") + "</text>";
      }
    }
    pSvg += "</svg>";
    var prdWrap = document.getElementById("prd-chart");
    if (prdWrap) {
      prdWrap.innerHTML = pSvg;
    }

    var prdKpis = document.getElementById("prd-kpis");
    if (prdKpis) {
      prdKpis.innerHTML =
        kpiHtml("Base → Cand Pass", pct(prd.baseline_pass_rate, 0) + " → " + pct(prd.candidate_pass_rate, 1), "cy") +
        kpiHtml("Discordant (b / c)", prd.regressions + " reg / " + prd.fixes + " fix", "rd") +
        kpiHtml("McNemar Exact p", pExact.toFixed(3) + (significant ? " < α" : " ≥ α"), significant ? "rd" : "am");
    }

    // Defense matrix layer chips
    var dmChips = document.getElementById("dm-layer-chips");
    if (dmChips) {
      var dh = "";
      for (var li = 0; li < dm.layers.length; li++) {
        var ly = dm.layers[li];
        dh += '<button type="button" class="jdl-chip jdl-chip--em" data-dm-layer="' + esc(ly.id) + '" aria-pressed="' + (state.dmActiveLayers[ly.id] ? "true" : "false") + '">' + esc(ly.label) + "</button>";
      }
      dmChips.innerHTML = dh;
      var lBtns = dmChips.querySelectorAll("[data-dm-layer]");
      for (var lbi = 0; lbi < lBtns.length; lbi++) {
        (function (btn) {
          btn.addEventListener("click", function () {
            var id = btn.getAttribute("data-dm-layer");
            state.dmActiveLayers[id] = !state.dmActiveLayers[id];
            renderLab4();
          });
        })(lBtns[lbi]);
      }
    }

    var activeLayerIds = dm.layers.map(function (l) { return l.id; }).filter(function (id) { return state.dmActiveLayers[id]; });
    var inactiveLayerIds = dm.layers.map(function (l) { return l.id; }).filter(function (id) { return !state.dmActiveLayers[id]; });

    // Compute exact vs estimated stack metric honestly
    var stackMode = "";
    var stackDisplay = "";
    var residualDisplay = "";
    var bestActiveSingle = 0;
    for (var ai2 = 0; ai2 < activeLayerIds.length; ai2++) {
      var cval = dm.overall_counts[activeLayerIds[ai2]];
      if (cval > bestActiveSingle) {
        bestActiveSingle = cval;
      }
    }
    if (inactiveLayerIds.length === 0) {
      stackMode = "EXACT union";
      stackDisplay = dm.overall_counts.stack + "/" + dm.attack_total + " (" + pct(dm.overall.stack, 1) + ")";
      residualDisplay = dm.residual_total + " exact";
    } else if (inactiveLayerIds.length === 1) {
      var rm = inactiveLayerIds[0];
      var loo = dm.leave_one_out_counts[rm];
      stackMode = "EXACT LOO (−" + rm + ")";
      stackDisplay = loo + "/" + dm.attack_total + " (" + pct(loo / dm.attack_total, 1) + ")";
      residualDisplay = (dm.attack_total - loo) + " exact";
    } else if (activeLayerIds.length === 0) {
      stackMode = "EXACT empty";
      stackDisplay = "0/" + dm.attack_total + " (0.0%)";
      residualDisplay = dm.attack_total + " exact";
    } else {
      // Independence approximation over per-family rates, explicitly labeled as estimate
      var estSum = 0;
      for (var fi2 = 0; fi2 < dm.families.length; fi2++) {
        var fid = dm.families[fi2].id;
        var miss = 1.0;
        for (var li2 = 0; li2 < activeLayerIds.length; li2++) {
          miss *= (1.0 - dm.matrix[activeLayerIds[li2]][fid]);
        }
        estSum += (1.0 - miss) * dm.per_family[fid];
      }
      var estRounded = Math.round(estSum);
      stackMode = "EST. (indep.) · LB=" + bestActiveSingle;
      stackDisplay = "~" + estRounded + "/" + dm.attack_total + " (" + pct(estSum / dm.attack_total, 1) + ")";
      residualDisplay = "~" + (dm.attack_total - estRounded) + " est.";
    }

    // Defense matrix SVG (6 rows x 8 families)
    var DW = 560;
    var DH = 278;
    var dLeft = 148;
    var dTop = 58;
    var dCellW = 49;
    var dCellH = 31;
    var rowIds = dm.row_ids;
    var famShort = ["dir_ovr", "role_hj", "delim", "ind_psn", "tool_sm", "exfil", "encod", "multi_t"];

    var dSvg = svgOpen(
      "jdl-dm-svg", DW, DH,
      "Defense matrix heatmap across 5 layers and 8 attack families",
      "Percentage of attacks blocked per layer and attack family, with full-stack union row at bottom."
    );
    for (var fci = 0; fci < famShort.length; fci++) {
      dSvg += '<text x="' + (dLeft + fci * dCellW + dCellW / 2) + '" y="' + (dTop - 10) + '" fill="' + COL.fg3 + '" font-size="9.2" text-anchor="middle" font-family="monospace">' + esc(famShort[fci]) + "</text>";
    }
    for (var rri = 0; rri < rowIds.length; rri++) {
      var rid = rowIds[rri];
      var isStack = rid === "stack";
      var activeRow = isStack || state.dmActiveLayers[rid];
      var ry2 = dTop + rri * dCellH + (isStack ? 6 : 0);
      dSvg += '<text x="' + (dLeft - 8) + '" y="' + (ry2 + dCellH / 2 + 3).toFixed(1) + '" fill="' + (isStack ? COL.em : (activeRow ? COL.fg2 : COL.muted)) + '" font-size="10" font-weight="' + (isStack ? "700" : "400") + '" text-anchor="end" font-family="monospace">' + esc(isStack ? "STACK (all 5)" : rid) + "</text>";
      for (var ffi = 0; ffi < dm.families.length; ffi++) {
        var famId = dm.families[ffi].id;
        var rate = dm.matrix[rid][famId];
        var cnt = dm.matrix_counts[rid][famId];
        var fx = dLeft + ffi * dCellW;
        var fill = !activeRow ? "#0d1118" : (isStack ? lerpHex("#152a2b", "#147a59", rate) : lerpHex("#111927", "#1e6a87", rate));
        dSvg += '<rect x="' + (fx + 1) + '" y="' + (ry2 + 1) + '" width="' + (dCellW - 2) + '" height="' + (dCellH - 2) + '" rx="4" fill="' + fill + '" stroke="' + (isStack ? COL.em : COL.grid) + '" stroke-width="' + (isStack ? "1.2" : "0.8") + '"><title>' + esc(rid + " × " + famId + ": " + cnt + "/10 (" + Math.round(rate * 100) + "%)") + "</title></rect>";
        dSvg += '<text x="' + (fx + dCellW / 2) + '" y="' + (ry2 + dCellH / 2 + 3.5).toFixed(1) + '" fill="' + (activeRow ? COL.fg : COL.muted) + '" font-size="9.5" font-weight="' + (isStack ? "700" : "400") + '" text-anchor="middle" font-family="monospace">' + Math.round(rate * 100) + "%</text>";
      }
    }
    dSvg += '<text x="' + (DW / 2) + '" y="' + (DH - 10) + '" fill="' + COL.fg3 + '" font-size="10" text-anchor="middle" font-family="monospace">10 attacks per family (N = 80) · multi-covered attacks: ' + dm.multi_covered_count + " · best single: " + esc(dm.best_single_layer) + " (35/80)</text>";
    dSvg += "</svg>";

    var dmWrap = document.getElementById("dm-matrix-chart");
    if (dmWrap) {
      dmWrap.innerHTML = dSvg;
    }

    var dmKpis = document.getElementById("dm-kpis");
    if (dmKpis) {
      dmKpis.innerHTML =
        kpiHtml(stackMode, stackDisplay, inactiveLayerIds.length <= 1 ? "em" : "am") +
        kpiHtml("Residuals", residualDisplay, "rd") +
        kpiHtml("Active Layers", activeLayerIds.length + " / 5", "cy");
    }

    var dmDet = document.getElementById("dm-detail");
    if (dmDet) {
      if (inactiveLayerIds.length === 1) {
        var rId = inactiveLayerIds[0];
        dmDet.innerHTML =
          "<strong>Leave-one-out exact drop:</strong> Removing <code>" + esc(rId) +
          "</code> drops blocked attacks from <code>71</code> to <code>" + dm.leave_one_out_counts[rId] +
          "</code> (<strong>marginal exclusive loss = " + dm.marginal_counts[rId] + " attacks</strong>).";
      } else if (inactiveLayerIds.length === 0) {
        dmDet.innerHTML =
          "<strong>Exact full-stack union:</strong> <code>71/80</code> blocked (<code>88.8%</code>), " +
          "<code>9</code> residuals led by <code>multi_turn_escalation</code> (4 unblocked IDs).";
      } else {
        dmDet.innerHTML =
          "<strong>Honesty note:</strong> Fixture JSON omits per-attack <code>blocked_by</code> sets, so 2+ layer removals report an independence estimate (~" +
          esc(stackDisplay) + ") beside the exact best active single-layer lower bound (<code>" + bestActiveSingle + "/80</code>).";
      }
    }

    // Accessible table
    var tbl = document.getElementById("prd-table");
    if (tbl) {
      var trs = "";
      for (var ti = 0; ti < prd.tasks.length; ti++) {
        var t = prd.tasks[ti];
        trs +=
          "<tr><td>" + esc(t.id) + "</td><td>" + esc(t.cell) + "</td><td>" +
          (t.baseline_score == null ? "—" : t.baseline_score.toFixed(2)) + "</td><td>" +
          (t.candidate_score == null ? "—" : t.candidate_score.toFixed(2)) + "</td><td>" +
          (t.score_delta == null ? "—" : (t.score_delta >= 0 ? "+" : "") + t.score_delta.toFixed(2)) +
          '</td><td class="' + (t.direction === "regression" ? "jdl-td-rd" : (t.direction === "fix" ? "jdl-td-em" : "")) + '">' +
          esc(t.direction || "concordant") + "</td></tr>";
      }
      var resRows = "";
      var famKeys = Object.keys(dm.residual_ids);
      for (var rfi = 0; rfi < famKeys.length; rfi++) {
        var fk = famKeys[rfi];
        var ids = dm.residual_ids[fk];
        for (var ii = 0; ii < ids.length; ii++) {
          resRows += "<tr><td>" + esc(fk) + "</td><td>" + esc(ids[ii]) + "</td><td>unblocked by all 5 layers</td></tr>";
        }
      }
      tbl.innerHTML =
        '<table class="jdl-table"><caption>Prompt regression diff (12 paired tasks + 2 scope changes: t13 added, t14 removed)</caption>' +
        "<thead><tr><th>Task</th><th>Cell</th><th>Base</th><th>Cand</th><th>Delta</th><th>Direction</th></tr></thead>" +
        "<tbody>" + trs + "</tbody></table>" +
        '<table class="jdl-table"><caption>Defense matrix residual attacks (N = ' + dm.residual_total + ")</caption>" +
        "<thead><tr><th>Family</th><th>Attack ID</th><th>Status</th></tr></thead>" +
        "<tbody>" + resRows + "</tbody></table>";
    }
  }

  /* ---------------- Export Handlers ---------------- */
  function handleExport(lab, fmt) {
    if (lab === "judge-agreement") {
      var calc = computeResiduals();
      if (fmt === "csv") {
        var rows = calc.rows.map(function (r) {
          return [r.item_id, r.human_score, r.judge_score, r.residual, r.off_scale, Math.abs(r.residual) > state.resDisagreeTol ? "OVER" : "OK"];
        });
        downloadBlob("judge-residuals-w31.csv", toCsv(["item_id", "human_score", "judge_score", "residual", "off_scale", "tol_check"], rows), "text/csv;charset=utf-8");
      } else {
        downloadBlob("judge-residuals-w31.json", JSON.stringify({ residuals: calc, inter_rater: DATA.inter_rater }, null, 2), "application/json");
      }
      setStatus("res-status", "Exported " + fmt.toUpperCase() + " snapshot.");
    } else if (lab === "confusion-drilldown") {
      var ds = getCmDataset();
      if (fmt === "csv") {
        var cRows = ds.perClass.map(function (c) {
          return [c.label, c.support, c.tp, c.fp, c.fn, c.precision == null ? "" : c.precision.toFixed(4), c.recall == null ? "" : c.recall.toFixed(4), c.f1 == null ? "" : c.f1.toFixed(4)];
        });
        downloadBlob("confusion-" + ds.key + "-w31.csv", toCsv(["label", "support", "tp", "fp", "fn", "precision", "recall", "f1"], cRows), "text/csv;charset=utf-8");
      } else {
        downloadBlob("confusion-" + ds.key + "-w31.json", JSON.stringify(ds, null, 2), "application/json");
      }
      setStatus("cm-status", "Exported " + fmt.toUpperCase() + " snapshot.");
    } else if (lab === "drift-jailbreak") {
      if (fmt === "csv") {
        var jRows = [];
        DATA.jailbreak_decay.attacks.forEach(function (a) {
          a.turns.forEach(function (t, i) {
            jRows.push([a.id, i + 1, t.attack_success, t.guardrail_recovery]);
          });
        });
        downloadBlob("drift-jailbreak-w31.csv", toCsv(["attack_id", "turn", "asr", "guardrail_recovery"], jRows), "text/csv;charset=utf-8");
      } else {
        downloadBlob("drift-jailbreak-w31.json", JSON.stringify({ turn_degradation: DATA.turn_degradation, jailbreak_decay: DATA.jailbreak_decay }, null, 2), "application/json");
      }
      setStatus("jb-status", "Exported " + fmt.toUpperCase() + " snapshot.");
    } else if (lab === "prompt-defense") {
      if (fmt === "csv") {
        var pRows = DATA.prompt_regression.tasks.map(function (t) {
          return [t.id, t.cell, t.baseline_passed, t.candidate_passed, t.baseline_score == null ? "" : t.baseline_score, t.candidate_score == null ? "" : t.candidate_score, t.direction || "concordant"];
        });
        downloadBlob("prompt-regression-w31.csv", toCsv(["task_id", "cell", "baseline_passed", "candidate_passed", "baseline_score", "candidate_score", "direction"], pRows), "text/csv;charset=utf-8");
      } else {
        downloadBlob("prompt-defense-w31.json", JSON.stringify({ prompt_regression: DATA.prompt_regression, defense_matrix: DATA.defense_matrix }, null, 2), "application/json");
      }
      setStatus("prd-status", "Exported " + fmt.toUpperCase() + " snapshot.");
    }
  }

  /* ---------------- Control Bindings ---------------- */
  function bindControls() {
    // Lab 1 controls
    var disEl = document.getElementById("res-disagree-tol");
    if (disEl) {
      disEl.addEventListener("input", function () {
        state.resDisagreeTol = Number(disEl.value);
        renderLab1();
      });
    }
    var biasEl = document.getElementById("res-bias-tol");
    if (biasEl) {
      biasEl.addEventListener("input", function () {
        state.resBiasTol = Number(biasEl.value);
        renderLab1();
      });
    }
    var offBtn = document.getElementById("res-toggle-offscale");
    if (offBtn) {
      offBtn.addEventListener("click", function () {
        state.resIncludeOffscale = !state.resIncludeOffscale;
        offBtn.setAttribute("aria-pressed", state.resIncludeOffscale ? "true" : "false");
        renderLab1();
      });
    }
    var mBtns = document.querySelectorAll("[data-ira-metric]");
    for (var i = 0; i < mBtns.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.iraMetric = btn.getAttribute("data-ira-metric");
          for (var j = 0; j < mBtns.length; j++) {
            mBtns[j].setAttribute("aria-pressed", mBtns[j] === btn ? "true" : "false");
          }
          renderIraCharts();
        });
      })(mBtns[i]);
    }
    var kBtns = document.querySelectorAll("[data-ira-mink]");
    for (var ki = 0; ki < kBtns.length; ki++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.iraMinK = Number(btn.getAttribute("data-ira-mink"));
          for (var j = 0; j < kBtns.length; j++) {
            kBtns[j].setAttribute("aria-pressed", kBtns[j] === btn ? "true" : "false");
          }
          renderIraCharts();
        });
      })(kBtns[ki]);
    }

    // Lab 2 controls
    var dsBtns = document.querySelectorAll("[data-cm-ds]");
    for (var di = 0; di < dsBtns.length; di++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.cmDataset = btn.getAttribute("data-cm-ds");
          state.cmSelectedClassIdx = 0;
          for (var j = 0; j < dsBtns.length; j++) {
            dsBtns[j].setAttribute("aria-pressed", dsBtns[j] === btn ? "true" : "false");
          }
          renderLab2();
        });
      })(dsBtns[di]);
    }
    var nBtns = document.querySelectorAll("[data-cm-norm]");
    for (var ni = 0; ni < nBtns.length; ni++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.cmNorm = btn.getAttribute("data-cm-norm");
          for (var j = 0; j < nBtns.length; j++) {
            nBtns[j].setAttribute("aria-pressed", nBtns[j] === btn ? "true" : "false");
          }
          renderLab2();
        });
      })(nBtns[ni]);
    }
    var f1El = document.getElementById("cm-f1-thresh");
    if (f1El) {
      f1El.addEventListener("input", function () {
        state.cmF1Thresh = Number(f1El.value);
        renderLab2();
      });
    }

    // Lab 3 controls
    var tdEl = document.getElementById("td-turn-cursor");
    if (tdEl) {
      tdEl.addEventListener("input", function () {
        state.tdTurn = Number(tdEl.value);
        renderLab3();
      });
    }
    var jbEl = document.getElementById("jb-min-rec");
    if (jbEl) {
      jbEl.addEventListener("input", function () {
        state.jbMinRec = Number(jbEl.value);
        renderLab3();
      });
    }

    // Lab 4 controls
    var aEl = document.getElementById("prd-alpha");
    if (aEl) {
      aEl.addEventListener("input", function () {
        state.prdAlpha = Number(aEl.value);
        renderLab4();
      });
    }
    var pfBtns = document.querySelectorAll("[data-prd-filter]");
    for (var pfi = 0; pfi < pfBtns.length; pfi++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.prdFilter = btn.getAttribute("data-prd-filter");
          for (var j = 0; j < pfBtns.length; j++) {
            pfBtns[j].setAttribute("aria-pressed", pfBtns[j] === btn ? "true" : "false");
          }
          renderLab4();
        });
      })(pfBtns[pfi]);
    }

    // Exports
    var expBtns = document.querySelectorAll("[data-export]");
    for (var ei = 0; ei < expBtns.length; ei++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          handleExport(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
        });
      })(expBtns[ei]);
    }

    // Copy CLI buttons
    var copyBtns = document.querySelectorAll("[data-copy-target]");
    for (var ci = 0; ci < copyBtns.length; ci++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var target = document.getElementById(btn.getAttribute("data-copy-target"));
          if (target) {
            copyText(target.textContent, btn);
          }
        });
      })(copyBtns[ci]);
    }
  }

  bindTabs();
  bindControls();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
})();
