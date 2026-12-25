/* ===========================================================================
   rag-grounding-lab.js — Zero-CDN interactive controllers for
   site/rag-grounding-lab.html (PF-12 / W29-1).
   No external requests, no inline click handlers, accessible inline SVGs & tables.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.RAG_GROUNDING_LAB_DATA;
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

  var state = {
    tab: "abstention-sweeper",
    absTau: 0.40,
    absKind: "all",
    absSelectedQid: "c4",
    ccSeries: "all",
    ccMetric: "recall",
    ccSizeIdx: 3,
    ccShowPareto: true,
    ccShowAnchors: true,
    csStatus: "all",
    csAnswer: "all",
    csStackMode: "pct",
    csSeverity: "all",
    csTmCat: "all",
    odmFilter: "all",
    odmSelectedBucket: "ocr_garbled",
    odmSelectedSource: "ocr_box",
    gftIou: 0.50,
    gftModels: { "model-alpha": true, "model-beta": true, "model-gamma": true }
  };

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
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function kpiHtml(label, value, tone) {
    var cls = tone ? " rgl-kpi--" + tone : "";
    return '<div class="rgl-kpi' + cls + '"><strong>' + esc(value) + "</strong><span>" + esc(label) + "</span></div>";
  }

  function setPressed(container, attr, value) {
    if (!container) {
      return;
    }
    var btns = container.querySelectorAll("[" + attr + "]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", btns[i].getAttribute(attr) === value ? "true" : "false");
    }
  }

  // ==================== LAB 01: RAG Abstention Sweeper ====================
  function getAbsOp(tau) {
    var ops = DATA.rag_abstention.operating_points;
    var best = ops[0];
    var bestDiff = Math.abs(best.tau - tau);
    for (var i = 1; i < ops.length; i++) {
      var d = Math.abs(ops[i].tau - tau);
      if (d < bestDiff) {
        best = ops[i];
        bestDiff = d;
      }
    }
    return best;
  }

  function getAbsQuestion(qid) {
    var qs = DATA.rag_abstention.questions;
    for (var i = 0; i < qs.length; i++) {
      if (qs[i].qid === qid) {
        return qs[i];
      }
    }
    return qs[0];
  }

  function renderAbstentionCurve(activeOp) {
    var ops = DATA.rag_abstention.operating_points;
    var w = 680, h = 290;
    var pad = { l: 52, r: 22, t: 22, b: 44 };
    var pw = w - pad.l - pad.r;
    var ph = h - pad.t - pad.b;

    function sx(tau) { return pad.l + tau * pw; }
    function sy(v) { return pad.t + (1 - v) * ph; }

    var s = svgOpen(
      "abs-curve-svg", w, h,
      "RAG abstention precision, recall, F1, and overall accuracy vs threshold tau",
      "Line chart across 21 tau thresholds from 0.00 to 1.00 showing best F1 of 1.00 and overall accuracy 93.3% at tau 0.40."
    );

    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (tick) {
      var y = sy(tick).toFixed(1);
      s += '<line x1="' + pad.l + '" y1="' + y + '" x2="' + (w - pad.r) + '" y2="' + y + '" stroke="' + COL.grid + '" stroke-width="1"/>';
      s += '<text x="' + (pad.l - 8) + '" y="' + (Number(y) + 4) + '" text-anchor="end" fill="' + COL.fg3 + '" font-size="11" font-family="ui-monospace,monospace">' + tick.toFixed(2) + "</text>";
    });

    [0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach(function (tick) {
      var x = sx(tick).toFixed(1);
      s += '<line x1="' + x + '" y1="' + pad.t + '" x2="' + x + '" y2="' + (h - pad.b) + '" stroke="' + COL.grid + '" stroke-width="1" stroke-dasharray="2 3"/>';
      s += '<text x="' + x + '" y="' + (h - pad.b + 18) + '" text-anchor="middle" fill="' + COL.fg3 + '" font-size="11" font-family="ui-monospace,monospace">' + tick.toFixed(2) + "</text>";
    });

    s += '<line x1="' + pad.l + '" y1="' + (h - pad.b) + '" x2="' + (w - pad.r) + '" y2="' + (h - pad.b) + '" stroke="' + COL.axis + '"/>';
    s += '<line x1="' + pad.l + '" y1="' + pad.t + '" x2="' + pad.l + '" y2="' + (h - pad.b) + '" stroke="' + COL.axis + '"/>';

    function linePath(key, color, dash) {
      var pts = ops.map(function (op) {
        return sx(op.tau).toFixed(1) + "," + sy(op[key]).toFixed(1);
      }).join(" ");
      return '<polyline fill="none" stroke="' + color + '" stroke-width="2.5" stroke-linejoin="round"' +
        (dash ? ' stroke-dasharray="' + dash + '"' : "") + ' points="' + pts + '"/>';
    }

    s += linePath("abstention_precision", COL.cy, "");
    s += linePath("abstention_recall", COL.pu, "5 3");
    s += linePath("overall_accuracy", COL.am, "");
    s += linePath("abstention_f1", COL.em, "");

    var bestTau = DATA.rag_abstention.headline.best_tau;
    var bx = sx(bestTau).toFixed(1);
    s += '<line x1="' + bx + '" y1="' + pad.t + '" x2="' + bx + '" y2="' + (h - pad.b) + '" stroke="' + COL.em + '" stroke-opacity="0.4" stroke-dasharray="4 4"/>';
    s += '<text x="' + (Number(bx) + 6) + '" y="' + (pad.t + 12) + '" fill="' + COL.em + '" font-size="10" font-family="ui-monospace,monospace">best &tau;=' + bestTau.toFixed(2) + "</text>";

    var ax = sx(activeOp.tau).toFixed(1);
    s += '<line x1="' + ax + '" y1="' + pad.t + '" x2="' + ax + '" y2="' + (h - pad.b) + '" stroke="' + COL.fg + '" stroke-width="1.5" stroke-dasharray="3 2"/>';

    [
      ["abstention_f1", COL.em],
      ["abstention_precision", COL.cy],
      ["abstention_recall", COL.pu],
      ["overall_accuracy", COL.am]
    ].forEach(function (pair) {
      s += '<circle cx="' + ax + '" cy="' + sy(activeOp[pair[0]]).toFixed(1) + '" r="4.5" fill="' + pair[1] + '" stroke="' + COL.bg + '" stroke-width="1.5"/>';
    });

    s += '<text x="' + (pad.l + pw / 2) + '" y="' + (h - 8) + '" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5">Abstention coverage threshold (&tau;)</text>';
    s += '<text transform="translate(14 ' + (pad.t + ph / 2) + ') rotate(-90)" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5">Score (0.00&ndash;1.00)</text>';
    s += "</svg>";
    document.getElementById("abs-curve-chart").innerHTML = s;
  }

  function renderAbstentionStrip(activeOp) {
    var rows = activeOp.rows.filter(function (r) {
      return state.absKind === "all" || r.kind === state.absKind;
    });
    var rowH = 22;
    var pad = { l: 86, r: 92, t: 26, b: 36 };
    var w = 900;
    var h = pad.t + pad.b + Math.max(rows.length, 1) * rowH;
    var pw = w - pad.l - pad.r;
    function sx(v) { return pad.l + v * pw; }

    var s = svgOpen(
      "abs-strip-svg", w, h,
      "Per-question document coverage versus active tau threshold",
      "Horizontal bar chart showing coverage score, action (answer or abstain), and correctness for filtered questions at tau " + activeOp.tau.toFixed(2)
    );

    [0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach(function (tick) {
      var x = sx(tick).toFixed(1);
      s += '<line x1="' + x + '" y1="' + pad.t + '" x2="' + x + '" y2="' + (h - pad.b) + '" stroke="' + COL.grid + '"/>';
      s += '<text x="' + x + '" y="' + (h - pad.b + 16) + '" text-anchor="middle" fill="' + COL.fg3 + '" font-size="10.5" font-family="ui-monospace,monospace">' + tick.toFixed(2) + "</text>";
    });

    rows.forEach(function (r, idx) {
      var y = pad.t + idx * rowH;
      var barColor = r.correct ? COL.em : COL.rd;
      var isSel = r.qid === state.absSelectedQid;
      var bw = Math.max(2, r.best_coverage * pw);
      s += '<g data-abs-q="' + esc(r.qid) + '" role="button" tabindex="0" aria-label="Inspect ' + esc(r.qid) + " (" + esc(r.kind) + ')">';
      s += '<rect x="0" y="' + y + '" width="' + w + '" height="' + (rowH - 2) + '" fill="' + (isSel ? "#182436" : "transparent") + '"/>';
      s += '<text x="' + (pad.l - 8) + '" y="' + (y + 14) + '" text-anchor="end" fill="' + (isSel ? COL.cy : COL.fg2) + '" font-size="11" font-family="ui-monospace,monospace">' + esc(r.qid) + " &middot; " + esc(r.kind.slice(0, 4)) + "</text>";
      s += '<rect x="' + pad.l + '" y="' + (y + 4) + '" width="' + bw.toFixed(1) + '" height="12" rx="3" fill="' + barColor + '" fill-opacity="0.88"/>';
      s += '<text x="' + (w - pad.r + 8) + '" y="' + (y + 14) + '" fill="' + barColor + '" font-size="10.5" font-family="ui-monospace,monospace">' + num(r.best_coverage, 2) + " " + esc(r.action) + "</text>";
      s += "</g>";
    });

    var tx = sx(activeOp.tau).toFixed(1);
    s += '<line x1="' + tx + '" y1="' + (pad.t - 6) + '" x2="' + tx + '" y2="' + (h - pad.b + 4) + '" stroke="' + COL.am + '" stroke-width="2" stroke-dasharray="4 3"/>';
    s += '<text x="' + tx + '" y="' + (pad.t - 10) + '" text-anchor="middle" fill="' + COL.am + '" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">&tau;=' + activeOp.tau.toFixed(2) + "</text>";
    s += '<text x="' + (pad.l + pw / 2) + '" y="' + (h - 6) + '" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11">Top-1 document content-token coverage</text>';
    s += "</svg>";

    var wrap = document.getElementById("abs-strip-chart");
    wrap.innerHTML = s;
    var items = wrap.querySelectorAll("[data-abs-q]");
    for (var i = 0; i < items.length; i++) {
      items[i].addEventListener("click", function () {
        state.absSelectedQid = this.getAttribute("data-abs-q");
        renderAbstention();
      });
      items[i].addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          state.absSelectedQid = this.getAttribute("data-abs-q");
          renderAbstention();
        }
      });
    }
  }

  function renderAbstention() {
    var op = getAbsOp(state.absTau);
    document.getElementById("abs-tau-val").textContent = op.tau.toFixed(2);
    var badge = document.getElementById("abs-op-badge");
    badge.textContent = "F1 = " + num(op.abstention_f1, 2) + " (\u03c4 = " + op.tau.toFixed(2) + ")";
    badge.className = "rgl-badge " + (op.abstention_f1 >= 0.9 ? "rgl-badge--pass" : op.abstention_f1 >= 0.5 ? "rgl-badge--synthetic" : "rgl-badge--fail");

    document.getElementById("abs-kpis").innerHTML =
      kpiHtml("Abstention P", pct(op.abstention_precision, 1), op.abstention_precision >= 0.9 ? "em" : "cy") +
      kpiHtml("Abstention R", pct(op.abstention_recall, 1), op.abstention_recall >= 0.9 ? "em" : "pu") +
      kpiHtml("Abstention F1", num(op.abstention_f1, 3), op.abstention_f1 >= 0.9 ? "em" : "am") +
      kpiHtml("Overall Acc", pct(op.overall_accuracy, 1), op.overall_accuracy >= 0.9 ? "em" : "am") +
      kpiHtml("Grounding Rate", pct(op.citation_grounding_rate, 1), "cy") +
      kpiHtml("Ans / Abst", op.answered + " / " + op.abstained, "");

    var selRow = op.rows.filter(function (r) { return r.qid === state.absSelectedQid; })[0] || op.rows[0];
    var selQ = getAbsQuestion(selRow.qid);
    var det =
      "<strong>" + esc(selRow.qid) + " (" + esc(selRow.kind) + ")</strong>: " + esc(selQ.question) +
      "<br>Coverage: <code>" + num(selRow.best_coverage, 4) + "</code> &middot; Action at &tau;=" + op.tau.toFixed(2) +
      ": <code>" + esc(selRow.action) + "</code> &middot; Cited: <code>" +
      esc(selRow.cited.length ? selRow.cited.join(", ") : "none") + "</code> &middot; Gold: <code>" +
      esc(selQ.gold_docs.length ? selQ.gold_docs.join(", ") : "none") + "</code> &middot; Correct: <strong>" +
      (selRow.correct ? "YES" : "NO") + "</strong>";
    if (selQ.premise) {
      det += "<br>False premise: <em>&ldquo;" + esc(selQ.premise) + "&rdquo;</em> (premise_entailed=<code>" + esc(String(selRow.premise_entailed)) + "</code>)";
    }
    document.getElementById("abs-detail").innerHTML = det;

    renderAbstentionCurve(op);
    renderAbstentionStrip(op);

    var filtered = op.rows.filter(function (r) {
      return state.absKind === "all" || r.kind === state.absKind;
    });
    var tbl = '<table class="rgl-table"><caption>Meridian RAG abstention outcomes at &tau; = ' + op.tau.toFixed(2) + " (" + filtered.length + " of 15 shown)</caption>" +
      '<thead><tr><th scope="col">QID</th><th scope="col">Kind</th><th scope="col">Question</th><th scope="col">Coverage</th><th scope="col">Action</th><th scope="col">Cited</th><th scope="col">Grounded</th><th scope="col">Correct</th></tr></thead><tbody>';
    filtered.forEach(function (r) {
      var q = getAbsQuestion(r.qid);
      var cls = r.qid === state.absSelectedQid ? ' class="is-selected"' : (!r.correct ? ' class="is-warn"' : "");
      tbl += "<tr" + cls + '><th scope="row">' + esc(r.qid) + "</th><td>" + esc(r.kind) + '</td><td class="wrap-cell">' + esc(q.question) +
        '</td><td class="num">' + num(r.best_coverage, 4) + "</td><td>" + esc(r.action) + "</td><td>" +
        esc(r.cited.length ? r.cited.join(", ") : "—") + "</td><td>" +
        esc(r.grounded === null ? "n/a" : (r.grounded ? "yes" : "no")) + "</td><td>" +
        (r.correct ? "yes" : "no") + "</td></tr>";
    });
    tbl += "</tbody></table>";
    document.getElementById("abs-table").innerHTML = tbl;
  }

  // ==================== LAB 02: Chunk-Size vs. Recall Curve ====================
  function renderChunkCurve() {
    var cc = DATA.rag_chunk_curve;
    var isEff = state.ccMetric === "efficiency";
    var selectedSize = cc.chunk_sizes[state.ccSizeIdx];
    document.getElementById("cc-size-val").textContent = selectedSize + " tokens";
    document.getElementById("cc-chart-title").textContent = isEff
      ? "Recall@5 per 1k Query Tokens vs. Chunk Size (Log2 Tokens)"
      : "Recall@5 (%) vs. Chunk Size (Log2 Tokens)";

    var w = 680, h = 300;
    var pad = { l: 58, r: 22, t: 22, b: 46 };
    var pw = w - pad.l - pad.r;
    var ph = h - pad.t - pad.b;

    var minLog = Math.log2(110), maxLog = Math.log2(2400);
    function sx(sz) { return pad.l + ((Math.log2(sz) - minLog) / (maxLog - minLog)) * pw; }
    var yMin = isEff ? 0 : 64;
    var yMax = isEff ? 128 : 92;
    function sy(v) { return pad.t + ((yMax - v) / (yMax - yMin)) * ph; }

    var seriesColors = { "0%": COL.cy, "10%": COL.pu, "25%": COL.am };
    var yTicks = isEff ? [0, 30, 60, 90, 120] : [65, 70, 75, 80, 85, 90];

    var s = svgOpen(
      "cc-curve-svg", w, h,
      isEff ? "Chunk size versus recall per 1k query tokens" : "Chunk size versus recall@5 curve",
      "Log2-scaled chunk size sweep from 128 to 2048 tokens across 0%, 10%, and 25% overlap."
    );

    yTicks.forEach(function (t) {
      var y = sy(t).toFixed(1);
      s += '<line x1="' + pad.l + '" y1="' + y + '" x2="' + (w - pad.r) + '" y2="' + y + '" stroke="' + COL.grid + '"/>';
      s += '<text x="' + (pad.l - 8) + '" y="' + (Number(y) + 4) + '" text-anchor="end" fill="' + COL.fg3 + '" font-size="11" font-family="ui-monospace,monospace">' + t + (isEff ? "" : "%") + "</text>";
    });

    cc.chunk_sizes.forEach(function (sz) {
      var x = sx(sz).toFixed(1);
      s += '<line x1="' + x + '" y1="' + pad.t + '" x2="' + x + '" y2="' + (h - pad.b) + '" stroke="' + COL.grid + '" stroke-dasharray="2 3"/>';
      s += '<text x="' + x + '" y="' + (h - pad.b + 18) + '" text-anchor="middle" fill="' + (sz === selectedSize ? COL.cy : COL.fg3) + '" font-size="10.5" font-family="ui-monospace,monospace">' + sz + "</text>";
    });

    s += '<line x1="' + sx(selectedSize).toFixed(1) + '" y1="' + pad.t + '" x2="' + sx(selectedSize).toFixed(1) + '" y2="' + (h - pad.b) + '" stroke="' + COL.cy + '" stroke-opacity="0.45" stroke-width="1.5" stroke-dasharray="4 3"/>';
    s += '<line x1="' + pad.l + '" y1="' + (h - pad.b) + '" x2="' + (w - pad.r) + '" y2="' + (h - pad.b) + '" stroke="' + COL.axis + '"/>';
    s += '<line x1="' + pad.l + '" y1="' + pad.t + '" x2="' + pad.l + '" y2="' + (h - pad.b) + '" stroke="' + COL.axis + '"/>';

    cc.series.forEach(function (ser) {
      if (state.ccSeries !== "all" && state.ccSeries !== ser) {
        return;
      }
      var pts = cc.records.filter(function (r) { return r.series === ser; });
      var poly = pts.map(function (r) {
        return sx(r.chunk_size).toFixed(1) + "," + sy(isEff ? r.recall_per_k_query_token : r.recall_at5_pct).toFixed(1);
      }).join(" ");
      s += '<polyline fill="none" stroke="' + seriesColors[ser] + '" stroke-width="2.4" points="' + poly + '"/>';

      pts.forEach(function (r) {
        var cx = sx(r.chunk_size).toFixed(1);
        var cy = sy(isEff ? r.recall_per_k_query_token : r.recall_at5_pct).toFixed(1);
        var rad = 3.5 + (r.index_token_multiplier - 1.0) * 10;
        if (state.ccShowPareto && r.pareto) {
          s += '<circle cx="' + cx + '" cy="' + cy + '" r="' + (rad + 3.2).toFixed(1) + '" fill="none" stroke="' + COL.em + '" stroke-width="1.6"/>';
        }
        s += '<circle cx="' + cx + '" cy="' + cy + '" r="' + rad.toFixed(1) + '" fill="' + seriesColors[ser] + '" stroke="' + COL.bg + '" stroke-width="1.2"/>';
      });
    });

    if (!isEff && state.ccShowAnchors) {
      cc.anchor_table.forEach(function (a) {
        var x = sx(a.size_tokens);
        var y = sy(a.recall_pct);
        s += '<polygon points="' + x.toFixed(1) + "," + (y - 6).toFixed(1) + " " + (x + 6).toFixed(1) + "," + y.toFixed(1) + " " + x.toFixed(1) + "," + (y + 6).toFixed(1) + " " + (x - 6).toFixed(1) + "," + y.toFixed(1) + '" fill="' + COL.rd + '" fill-opacity="0.85" stroke="' + COL.fg + '" stroke-width="0.8"/>';
      });
    }

    s += '<text x="' + (pad.l + pw / 2) + '" y="' + (h - 8) + '" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5">Chunk size (tokens, log2 scale)</text>';
    s += '<text transform="translate(15 ' + (pad.t + ph / 2) + ') rotate(-90)" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5">' + (isEff ? "Recall@5 / 1k query tokens" : "Recall@5 (%)") + "</text>";
    s += "</svg>";
    document.getElementById("cc-curve-chart").innerHTML = s;

    // Sensitivity stacked bar SVG
    var dist = cc.sensitivity.peak_size_distribution;
    var sw = 880, sh = 148;
    var spad = { l: 74, r: 28, t: 22, b: 36 };
    var spw = sw - spad.l - spad.r;
    var totalCombos = cc.sensitivity.n_combos;
    var ss = svgOpen(
      "cc-sens-svg", sw, sh,
      "Peak chunk-size distribution across 750 sensitivity parameter combinations",
      "Stacked horizontal bar chart comparing peak chunk size frequencies for 0%, 10%, and 25% overlap."
    );
    var sizeCol = { "400": COL.em, "512": COL.cy, "800": COL.am };
    cc.series.forEach(function (ser, idx) {
      var y = spad.t + idx * 30;
      var entry = dist[ser];
      var cursor = spad.l;
      ss += '<text x="' + (spad.l - 10) + '" y="' + (y + 15) + '" text-anchor="end" fill="' + COL.fg2 + '" font-size="11.5" font-family="ui-monospace,monospace">' + esc(ser) + " ov</text>";
      ["400", "512", "800"].forEach(function (sz) {
        var c = entry[sz] || 0;
        if (!c) { return; }
        var bw = (c / totalCombos) * spw;
        ss += '<rect x="' + cursor.toFixed(1) + '" y="' + y + '" width="' + bw.toFixed(1) + '" height="20" fill="' + sizeCol[sz] + '" stroke="' + COL.bg + '" stroke-width="1"/>';
        if (bw > 56) {
          ss += '<text x="' + (cursor + bw / 2).toFixed(1) + '" y="' + (y + 14) + '" text-anchor="middle" fill="' + COL.bg + '" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">' + sz + " tok (" + c + ")</text>";
        }
        cursor += bw;
      });
    });
    ss += '<text x="' + spad.l + '" y="' + (sh - 10) + '" fill="' + COL.fg3 + '" font-size="10.5" font-family="ui-monospace,monospace">Green: 400 tok &middot; Cyan: 512 tok &middot; Amber: 800 tok (interior peak: ' + pct(cc.sensitivity.interior_peak_frac, 0) + " of 750 combos)</text>";
    ss += "</svg>";
    document.getElementById("cc-sens-chart").innerHTML = ss;

    document.getElementById("cc-kpis").innerHTML =
      kpiHtml("Best Recall@5", "84.86% (400@25%)", "em") +
      kpiHtml("Best Efficiency", "128 tok @ 25%", "cy") +
      kpiHtml("Pareto Points", cc.anchors.n_pareto + " / " + cc.anchors.n_points, "pu") +
      kpiHtml("Query Spread", cc.anchors.query_token_spread_x.toFixed(1) + "\u00d7", "am") +
      kpiHtml("Max Index Mult", cc.anchors.index_multiplier_max.toFixed(4) + "\u00d7", "");

    var sizeRows = cc.records.filter(function (r) { return r.chunk_size === selectedSize; });
    var lines = sizeRows.map(function (r) {
      return esc(r.series) + " overlap (" + r.overlap_tokens + " tok): Recall@5 = <strong>" +
        r.recall_at5_pct.toFixed(2) + "%</strong>, index mult <code>" + r.index_token_multiplier.toFixed(3) +
        "&times;</code>, eff <code>" + r.recall_per_k_query_token.toFixed(2) + "</code>" +
        (r.pareto ? " <strong>[Pareto]</strong>" : "");
    }).join("<br>");
    document.getElementById("cc-detail").innerHTML =
      "<strong>Chunk size " + selectedSize + " tokens</strong> (query context: <code>" +
      sizeRows[0].query_context_tokens + " tokens</code> @ top_k=" + cc.top_k + "):<br>" + lines;

    var gridRows = cc.records.filter(function (r) {
      return state.ccSeries === "all" || r.series === state.ccSeries;
    });
    var tbl = '<table class="rgl-table"><caption>Synthetic chunk-size sweep (N = ' + gridRows.length + " shown of 24)</caption>" +
      '<thead><tr><th scope="col">Chunk Size</th><th scope="col">Overlap</th><th scope="col">Overlap Tok</th><th scope="col">Recall@5</th><th scope="col">Index Mult</th><th scope="col">Query Context</th><th scope="col">Recall/1k QTok</th><th scope="col">Pareto</th></tr></thead><tbody>';
    gridRows.forEach(function (r) {
      var cls = r.chunk_size === selectedSize ? ' class="is-selected"' : (r.pareto ? ' class="is-highlight"' : "");
      tbl += "<tr" + cls + '><th scope="row">' + r.chunk_size + "</th><td>" + esc(r.series) + '</td><td class="num">' + r.overlap_tokens +
        '</td><td class="num">' + r.recall_at5_pct.toFixed(2) + '%</td><td class="num">' + r.index_token_multiplier.toFixed(4) +
        '</td><td class="num">' + r.query_context_tokens + '</td><td class="num">' + r.recall_per_k_query_token.toFixed(2) +
        "</td><td>" + (r.pareto ? "yes" : "no") + "</td></tr>";
    });
    tbl += "</tbody></table>";
    tbl += '<table class="rgl-table"><caption>Reference literature anchor table (N = 5)</caption>' +
      '<thead><tr><th scope="col">Splitter</th><th scope="col">Size (tok)</th><th scope="col">Overlap (tok)</th><th scope="col">Recall (%)</th><th scope="col">IoU (%)</th></tr></thead><tbody>';
    cc.anchor_table.forEach(function (a) {
      tbl += '<tr><th scope="row">' + esc(a.splitter) + '</th><td class="num">' + a.size_tokens + '</td><td class="num">' + a.overlap_tokens +
        '</td><td class="num">' + a.recall_pct.toFixed(1) + '%</td><td class="num">' + a.iou_pct.toFixed(1) + "%</td></tr>";
    });
    tbl += "</tbody></table>";
    document.getElementById("cc-table").innerHTML = tbl;
  }

  // ==================== LAB 03: Citation Entailment & Severity ====================
  function renderCitationSeverity() {
    var cg = DATA.citation_grounding;
    var hs = DATA.hallucination_severity;
    var et = DATA.error_taxonomy;

    document.getElementById("cs-kpis").innerHTML =
      kpiHtml("Pooled Citation F1", num(cg.pooled.f1, 3), "em") +
      kpiHtml("Macro Citation F1", num(cg.macro.f1, 3), "cy") +
      kpiHtml("Unsupported Rate", pct(cg.unsupported_claim_rate, 1), "am") +
      kpiHtml("Fabricated Claims", String(cg.fabricated_claims), "rd") +
      kpiHtml("Worst Critical", hs.worst_critical.category + " (" + hs.worst_critical.pct + "%)", "rd") +
      kpiHtml("Taxonomy Total", et.n_total.toLocaleString() + " errors", "pu");

    // 1. Citation matrix SVG
    var claims = cg.claims.filter(function (c) {
      var okS = state.csStatus === "all" || c.status === state.csStatus;
      var okA = state.csAnswer === "all" || c.answer === state.csAnswer;
      return okS && okA;
    });
    var passages = cg.passages;
    var mw = 560, cellW = 54, rowH = 22, mPadL = 104, mPadT = 30, mPadR = 112;
    var mh = mPadT + 20 + Math.max(claims.length, 1) * rowH;

    var ms = svgOpen(
      "cs-matrix-svg", mw, mh,
      "Claim by passage citation grounding matrix",
      "Color-coded matrix showing supported, unsupported, and missing citations across filtered claims and passages P1 to P6."
    );

    passages.forEach(function (p, j) {
      var x = mPadL + j * cellW + cellW / 2;
      ms += '<text x="' + x + '" y="20" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11" font-weight="700" font-family="ui-monospace,monospace">' + esc(p) + "</text>";
    });

    claims.forEach(function (c, i) {
      var y = mPadT + i * rowH;
      var cellMap = {};
      c.cells.forEach(function (cell) { cellMap[cell.passage] = cell.kind; });
      ms += '<text x="' + (mPadL - 8) + '" y="' + (y + 15) + '" text-anchor="end" fill="' + COL.fg2 + '" font-size="10.5" font-family="ui-monospace,monospace">' + esc(c.answer + " " + c.id) + (c.fabricated ? " !" : "") + "</text>";
      passages.forEach(function (p, j) {
        var x = mPadL + j * cellW + 3;
        var kind = cellMap[p];
        var fill = kind === "supported" ? COL.em : kind === "unsupported" ? COL.rd : kind === "missing" ? COL.am : "#131b29";
        var label = kind === "supported" ? "S" : kind === "unsupported" ? "U" : kind === "missing" ? "M" : "";
        ms += '<rect x="' + x + '" y="' + (y + 2) + '" width="' + (cellW - 6) + '" height="' + (rowH - 4) + '" rx="3" fill="' + fill + '" fill-opacity="' + (kind ? "0.88" : "0.6") + '"/>';
        if (label) {
          ms += '<text x="' + (x + (cellW - 6) / 2) + '" y="' + (y + 14) + '" text-anchor="middle" fill="' + COL.bg + '" font-size="10" font-weight="700" font-family="ui-monospace,monospace">' + label + "</text>";
        }
      });
      ms += '<text x="' + (mPadL + passages.length * cellW + 8) + '" y="' + (y + 15) + '" fill="' + (c.status === "supported" ? COL.em : c.status === "missing" ? COL.am : COL.rd) + '" font-size="10" font-family="ui-monospace,monospace">' + esc(c.status) + "</text>";
    });
    ms += "</svg>";
    document.getElementById("cs-matrix-chart").innerHTML = ms;

    // 2. Hallucination severity stacked horizontal bar chart
    var sw = 560, sh = 278;
    var sPadL = 152, sPadR = 54, sPadT = 22, sPadB = 34;
    var spw = sw - sPadL - sPadR;
    var sevColors = { minor: COL.em, moderate: COL.cy, major: COL.am, critical: COL.rd };
    var maxCatTotal = Math.max.apply(null, hs.categories.map(function (c) { return c.total; }));
    var isPct = state.csStackMode === "pct";

    var hsSvg = svgOpen(
      "cs-sev-svg", sw, sh,
      isPct ? "Hallucination severity 100 percent stacked breakdown" : "Hallucination severity raw counts",
      "Horizontal stacked bar chart across 6 hallucination categories and 4 severity levels totaling 85 events."
    );

    hs.categories.forEach(function (cat, i) {
      var y = sPadT + i * 36;
      hsSvg += '<text x="' + (sPadL - 8) + '" y="' + (y + 17) + '" text-anchor="end" fill="' + COL.fg2 + '" font-size="10.5" font-family="ui-monospace,monospace">' + esc(cat.category) + "</text>";
      var cursor = sPadL;
      cat.segments.forEach(function (seg) {
        if (seg.count === 0) { return; }
        var bw = isPct ? (Number(seg.pct) / 100) * spw : (seg.count / maxCatTotal) * spw;
        var dimmed = state.csSeverity !== "all" && state.csSeverity !== seg.severity;
        hsSvg += '<rect x="' + cursor.toFixed(1) + '" y="' + y + '" width="' + Math.max(bw, 2).toFixed(1) + '" height="24" fill="' + sevColors[seg.severity] + '" fill-opacity="' + (dimmed ? "0.2" : "0.9") + '" stroke="' + COL.bg + '" stroke-width="1"/>';
        if (bw > 30 && !dimmed) {
          var txt = isPct ? Math.round(Number(seg.pct)) + "%" : String(seg.count);
          hsSvg += '<text x="' + (cursor + bw / 2).toFixed(1) + '" y="' + (y + 16) + '" text-anchor="middle" fill="' + COL.bg + '" font-size="10" font-weight="700" font-family="ui-monospace,monospace">' + txt + "</text>";
        }
        cursor += bw;
      });
      hsSvg += '<text x="' + (cursor + 6).toFixed(1) + '" y="' + (y + 16) + '" fill="' + COL.fg3 + '" font-size="10" font-family="ui-monospace,monospace">n=' + cat.total + "</text>";
    });

    hsSvg += '<text x="' + (sPadL + spw / 2) + '" y="' + (sh - 10) + '" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11">' + (isPct ? "Share of category events (0\u2013100%)" : "Event count (max category n=" + maxCatTotal + ")") + "</text>";
    hsSvg += "</svg>";
    document.getElementById("cs-severity-chart").innerHTML = hsSvg;

    // 3. Error Taxonomy Squarified Treemap SVG (exact verified coords from results.json)
    var tw = et.width, th = 696;
    var ts = svgOpen(
      "cs-tm-svg", tw, th,
      "RAG eval error taxonomy treemap across 1200 failed assertions",
      "Squarified treemap with 8 categories and 15 leaves; area is proportional to error count with zero overlap."
    );
    ts += '<text x="20" y="34" fill="' + COL.fg + '" font-size="20" font-weight="700">RAG eval error taxonomy &mdash; ' + et.n_total + ' failed assertions</text>';
    ts += '<text x="20" y="56" fill="' + COL.fg3 + '" font-size="13">8 categories &middot; 15 leaves &middot; worst_overlap_px2 = 0.0 &middot; click a category to inspect</text>';

    et.categories.forEach(function (cat) {
      var isSel = state.csTmCat === cat.name;
      var dim = state.csTmCat !== "all" && !isSel;
      var rx = cat.rect[0], ry = cat.rect[1], rw = cat.rect[2], rh = cat.rect[3];
      ts += '<g data-tm-cat="' + esc(cat.name) + '" role="button" tabindex="0" aria-label="Filter error category ' + esc(cat.name) + ' (' + cat.count + ' errors)">';
      ts += '<rect x="' + rx + '" y="' + ry + '" width="' + rw + '" height="' + rh + '" rx="4" fill="' + cat.fill + '" fill-opacity="' + (dim ? "0.28" : "0.95") + '" stroke="' + (isSel ? COL.fg : cat.stroke) + '" stroke-width="' + (isSel ? "2.5" : "1.5") + '"/>';
      if (cat.has_children) {
        ts += '<text x="' + (rx + 8) + '" y="' + (ry + 16) + '" fill="' + COL.fg + '" font-size="12.5" font-weight="700">' + esc(cat.name) + " (" + cat.count + ", " + cat.share_pct + "%)</text>";
      }
      cat.children.forEach(function (ch) {
        var lx = ch.rect[0], ly = ch.rect[1], lw = ch.rect[2], lh = ch.rect[3];
        ts += '<rect x="' + lx + '" y="' + ly + '" width="' + lw + '" height="' + lh + '" rx="3" fill="' + ch.fill + '" fill-opacity="' + (dim ? "0.25" : "0.92") + '" stroke="' + COL.bg + '" stroke-width="1.2"/>';
        if (lw > 88 && lh > 44) {
          ts += '<text x="' + (lx + 8) + '" y="' + (ly + 20) + '" fill="' + COL.fg + '" font-size="12" font-weight="600">' + esc(ch.name) + "</text>";
          ts += '<text x="' + (lx + 8) + '" y="' + (ly + 37) + '" fill="' + COL.fg2 + '" font-size="11" font-family="ui-monospace,monospace">' + ch.count + " (" + ch.share_pct + "%)</text>";
        }
      });
      ts += "</g>";
    });
    ts += "</svg>";

    var tmWrap = document.getElementById("cs-treemap-chart");
    tmWrap.innerHTML = ts;
    var tmNodes = tmWrap.querySelectorAll("[data-tm-cat]");
    for (var t = 0; t < tmNodes.length; t++) {
      tmNodes[t].addEventListener("click", function () {
        var name = this.getAttribute("data-tm-cat");
        state.csTmCat = state.csTmCat === name ? "all" : name;
        renderCitationSeverity();
      });
      tmNodes[t].addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          var name = this.getAttribute("data-tm-cat");
          state.csTmCat = state.csTmCat === name ? "all" : name;
          renderCitationSeverity();
        }
      });
    }

    if (state.csTmCat === "all") {
      document.getElementById("cs-treemap-detail").innerHTML =
        "<strong>All 8 categories (1,200 failed assertions)</strong> &middot; Top category: <code>" +
        esc(et.top_category.name) + "</code> (" + et.top_category.count + ", " + et.top_category.share_pct +
        "%) &middot; Largest leaf: <code>" + esc(et.largest_leaf.name) + "</code> (" +
        et.largest_leaf.count + ", " + et.largest_leaf.share_pct + "%). Click any tile to isolate its leaves.";
    } else {
      var catObj = et.categories.filter(function (c) { return c.name === state.csTmCat; })[0];
      document.getElementById("cs-treemap-detail").innerHTML =
        "<strong>Category: " + esc(catObj.name) + "</strong> (rank #" + catObj.rank + ", " +
        catObj.count + " errors, " + catObj.share_pct + "% of total) &mdash; Leaves: " +
        catObj.children.map(function (ch) {
          return "<code>" + esc(ch.name) + "</code> " + ch.count + " (" + ch.share_pct + "%)";
        }).join(" &middot; ") + " (click tile again to clear filter).";
    }

    // Accessible table twins
    var tbl = '<table class="rgl-table"><caption>Citation grounding claims (' + claims.length + " of 16 shown)</caption>" +
      '<thead><tr><th scope="col">ID</th><th scope="col">Answer</th><th scope="col">Claim</th><th scope="col">Gold</th><th scope="col">Cited</th><th scope="col">Status</th><th scope="col">Flags</th></tr></thead><tbody>';
    claims.forEach(function (c) {
      var flags = [];
      if (c.fabricated) { flags.push("fabricated"); }
      if (c.uncited) { flags.push("uncited"); }
      tbl += "<tr" + (c.fabricated ? ' class="is-warn"' : "") + '><th scope="row">' + esc(c.id) + "</th><td>" + esc(c.answer) +
        '</td><td class="wrap-cell">' + esc(c.text) + "</td><td>" + esc(c.gold.join(", ") || "—") +
        "</td><td>" + esc(c.cited.join(", ") || "—") + "</td><td>" + esc(c.status) + "</td><td>" +
        esc(flags.join(", ") || "—") + "</td></tr>";
    });
    tbl += "</tbody></table>";

    tbl += '<table class="rgl-table"><caption>Hallucination severity by category (N = 85 events)</caption>' +
      '<thead><tr><th scope="col">Category</th><th scope="col">Total</th><th scope="col">Minor</th><th scope="col">Moderate</th><th scope="col">Major</th><th scope="col">Critical</th></tr></thead><tbody>';
    hs.categories.forEach(function (cat) {
      tbl += '<tr><th scope="row">' + esc(cat.category) + '</th><td class="num">' + cat.total + '</td>' +
        '<td class="num">' + cat.segments[0].count + " (" + cat.shares.minor + "%)</td>" +
        '<td class="num">' + cat.segments[1].count + " (" + cat.shares.moderate + "%)</td>" +
        '<td class="num">' + cat.segments[2].count + " (" + cat.shares.major + "%)</td>" +
        '<td class="num">' + cat.segments[3].count + " (" + cat.shares.critical + "%)</td></tr>";
    });
    tbl += "</tbody></table>";

    tbl += '<table class="rgl-table"><caption>Error taxonomy leaves (N = 1,200 assertions)</caption>' +
      '<thead><tr><th scope="col">Rank</th><th scope="col">Leaf</th><th scope="col">Parent</th><th scope="col">Count</th><th scope="col">Share</th></tr></thead><tbody>';
    et.categories.forEach(function (cat) {
      if (state.csTmCat !== "all" && state.csTmCat !== cat.name) { return; }
      cat.children.forEach(function (ch) {
        tbl += '<tr><th scope="row">' + esc(ch.rank) + "</th><td>" + esc(ch.name) + "</td><td>" + esc(cat.name) +
          '</td><td class="num">' + ch.count + '</td><td class="num">' + ch.share_pct.toFixed(2) + "%</td></tr>";
      });
    });
    tbl += "</tbody></table>";
    document.getElementById("cs-table").innerHTML = tbl;
  }

  // ==================== LAB 04: OCR-vs-DOM & Grounding Filter ====================
  function bandColor(band) {
    if (band === "band_a") { return COL.rd; }
    if (band === "band_b") { return COL.am; }
    if (band === "band_c") { return COL.em; }
    return COL.muted;
  }

  function renderOcrGrounding() {
    var odm = DATA.ocr_dom_mismatch;
    var gft = DATA.grounding_filter;
    document.getElementById("gft-iou-val").textContent = state.gftIou.toFixed(2);

    // 1. OCR-vs-DOM heatmap SVG
    var mw = 540, mPadL = 148, mPadT = 36, colW = 180, rowH = 34;
    var mh = mPadT + odm.matrix.length * rowH + 22;
    var ms = svgOpen(
      "odm-matrix-svg", mw, mh,
      "OCR box versus DOM selector mismatch matrix across 7 buckets",
      "Heatmap of hit rate and band classification for 15 synthetic grounding pairs."
    );
    ms += '<text x="' + (mPadL + colW * 0.5) + '" y="22" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5" font-weight="700" font-family="ui-monospace,monospace">ocr_box (28.6%)</text>';
    ms += '<text x="' + (mPadL + colW * 1.5) + '" y="22" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11.5" font-weight="700" font-family="ui-monospace,monospace">dom_selector (87.5%)</text>';

    var selectedCell = null;
    odm.matrix.forEach(function (row, i) {
      var y = mPadT + i * rowH;
      ms += '<text x="' + (mPadL - 10) + '" y="' + (y + 21) + '" text-anchor="end" fill="' + COL.fg2 + '" font-size="11" font-family="ui-monospace,monospace">' + esc(row.bucket) + "</text>";
      row.cells.forEach(function (cell, j) {
        var x = mPadL + j * colW + 4;
        var isSel = row.bucket === state.odmSelectedBucket && cell.source === state.odmSelectedSource;
        if (isSel) { selectedCell = { bucket: row.bucket, cell: cell }; }
        var label = cell.pairs === 0 ? "n/a (0/0)" : Math.round(cell.hit_rate * 100) + "% (" + cell.hits + "/" + cell.pairs + ")";
        ms += '<g data-odm-cell="' + esc(row.bucket + "|" + cell.source) + '" role="button" tabindex="0" aria-label="' + esc(row.bucket + " " + cell.source + " " + label) + '">';
        ms += '<rect x="' + x + '" y="' + (y + 3) + '" width="' + (colW - 8) + '" height="' + (rowH - 6) + '" rx="5" fill="' + bandColor(cell.band) + '" fill-opacity="0.88" stroke="' + (isSel ? COL.fg : COL.bg) + '" stroke-width="' + (isSel ? "2.2" : "1") + '"/>';
        ms += '<text x="' + (x + (colW - 8) / 2) + '" y="' + (y + 21) + '" text-anchor="middle" fill="' + COL.bg + '" font-size="11" font-weight="700" font-family="ui-monospace,monospace">' + esc(label) + "</text>";
        ms += "</g>";
      });
    });
    ms += "</svg>";

    var odmWrap = document.getElementById("odm-matrix-chart");
    odmWrap.innerHTML = ms;
    var cells = odmWrap.querySelectorAll("[data-odm-cell]");
    for (var i = 0; i < cells.length; i++) {
      cells[i].addEventListener("click", function () {
        var parts = this.getAttribute("data-odm-cell").split("|");
        state.odmSelectedBucket = parts[0];
        state.odmSelectedSource = parts[1];
        renderOcrGrounding();
      });
      cells[i].addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          var parts = this.getAttribute("data-odm-cell").split("|");
          state.odmSelectedBucket = parts[0];
          state.odmSelectedSource = parts[1];
          renderOcrGrounding();
        }
      });
    }

    if (selectedCell) {
      document.getElementById("odm-detail").innerHTML =
        "<strong>" + esc(selectedCell.bucket) + " &times; " + esc(selectedCell.cell.source) + "</strong> &mdash; band: <code>" +
        esc(selectedCell.cell.band) + "</code>, hits: <code>" + selectedCell.cell.hits + "/" + selectedCell.cell.pairs +
        "</code><br>Fix hint: " + esc(selectedCell.cell.fix_hint);
    }

    // 2. Grounding IoU strip/scatter SVG
    var visibleTasks = gft.tasks.filter(function (t) { return !!state.gftModels[t.model]; });
    var passingTasks = visibleTasks.filter(function (t) { return t.iou >= state.gftIou; });
    var meanVisible = visibleTasks.length
      ? visibleTasks.reduce(function (acc, t) { return acc + t.iou; }, 0) / visibleTasks.length
      : 0;

    var gw = 540, gh = 228;
    var gPad = { l: 108, r: 24, t: 28, b: 38 };
    var gpw = gw - gPad.l - gPad.r;
    var gph = gh - gPad.t - gPad.b;
    function gsx(v) { return gPad.l + v * gpw; }

    var gs = svgOpen(
      "gft-iou-svg", gw, gh,
      "Grounding benchmark task IoU scores by model against threshold",
      "Strip plot of IoU scores for selected models with live vertical threshold line at " + state.gftIou.toFixed(2)
    );
    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (tick) {
      var x = gsx(tick).toFixed(1);
      gs += '<line x1="' + x + '" y1="' + gPad.t + '" x2="' + x + '" y2="' + (gh - gPad.b) + '" stroke="' + COL.grid + '"/>';
      gs += '<text x="' + x + '" y="' + (gh - gPad.b + 16) + '" text-anchor="middle" fill="' + COL.fg3 + '" font-size="10.5" font-family="ui-monospace,monospace">' + tick.toFixed(2) + "</text>";
    });

    var modelNames = ["model-alpha", "model-beta", "model-gamma"];
    modelNames.forEach(function (m, idx) {
      var cy = gPad.t + 26 + idx * 52;
      var active = !!state.gftModels[m];
      gs += '<line x1="' + gPad.l + '" y1="' + cy + '" x2="' + (gw - gPad.r) + '" y2="' + cy + '" stroke="' + COL.grid + '" stroke-width="1"/>';
      gs += '<text x="' + (gPad.l - 10) + '" y="' + (cy + 4) + '" text-anchor="end" fill="' + (active ? COL.fg2 : COL.muted) + '" font-size="11" font-family="ui-monospace,monospace">' + esc(m) + "</text>";
      if (!active) { return; }
      gft.tasks.filter(function (t) { return t.model === m; }).forEach(function (t, j) {
        var pass = t.iou >= state.gftIou;
        var jy = cy + ((j % 3) - 1) * 9;
        gs += '<circle cx="' + gsx(t.iou).toFixed(1) + '" cy="' + jy + '" r="6" fill="' + (pass ? COL.em : COL.rd) + '" fill-opacity="0.88" stroke="' + COL.bg + '" stroke-width="1"/>';
      });
    });

    var tx = gsx(state.gftIou).toFixed(1);
    gs += '<line x1="' + tx + '" y1="' + (gPad.t - 6) + '" x2="' + tx + '" y2="' + (gh - gPad.b + 4) + '" stroke="' + COL.am + '" stroke-width="2" stroke-dasharray="4 3"/>';
    gs += '<text x="' + tx + '" y="' + (gPad.t - 10) + '" text-anchor="middle" fill="' + COL.am + '" font-size="10.5" font-weight="700" font-family="ui-monospace,monospace">IoU&ge;' + state.gftIou.toFixed(2) + "</text>";
    gs += '<text x="' + (gPad.l + gpw / 2) + '" y="' + (gh - 6) + '" text-anchor="middle" fill="' + COL.fg2 + '" font-size="11">Task IoU (green = pass, red = fail)</text>';
    gs += "</svg>";
    document.getElementById("gft-iou-chart").innerHTML = gs;

    document.getElementById("og-kpis").innerHTML =
      kpiHtml("OCR Box Rate", pct(odm.sources[0].hit_rate, 1), "rd") +
      kpiHtml("DOM Sel Rate", pct(odm.sources[1].hit_rate, 1), "em") +
      kpiHtml("Shown Tasks", visibleTasks.length + " / " + gft.n, "cy") +
      kpiHtml("Pass @ " + state.gftIou.toFixed(2), passingTasks.length + " / " + visibleTasks.length, passingTasks.length > visibleTasks.length / 2 ? "em" : "am") +
      kpiHtml("Mean IoU (shown)", meanVisible.toFixed(4), "pu") +
      kpiHtml("Verdict", odm.verdict, "rd");

    // Table twins
    var findings = odm.findings.filter(function (f) {
      if (state.odmFilter === "all") { return true; }
      if (state.odmFilter === "miss") { return f.outcome === "miss"; }
      return f.clicked_via === state.odmFilter;
    });

    var tbl = '<table class="rgl-table"><caption>OCR-vs-DOM mismatch findings (' + findings.length + " of 11 shown)</caption>" +
      '<thead><tr><th scope="col">Pair ID</th><th scope="col">Bucket</th><th scope="col">Clicked Via</th><th scope="col">DOM Text</th><th scope="col">OCR Text</th><th scope="col">Outcome</th></tr></thead><tbody>';
    findings.forEach(function (f) {
      tbl += "<tr" + (f.outcome === "miss" ? ' class="is-warn"' : "") + '><th scope="row">' + esc(f.pair_id) + "</th><td>" + esc(f.bucket) +
        "</td><td>" + esc(f.clicked_via) + "</td><td>" + esc(f.dom_text) + "</td><td>" +
        esc(f.ocr_text || "(empty)") + "</td><td>" + esc(f.outcome) + "</td></tr>";
    });
    tbl += "</tbody></table>";

    tbl += '<table class="rgl-table"><caption>Grounding benchmark tasks (' + visibleTasks.length + " of 24 shown, threshold &ge; " + state.gftIou.toFixed(2) + ")</caption>" +
      '<thead><tr><th scope="col">Task</th><th scope="col">Model</th><th scope="col">Prompt</th><th scope="col">IoU</th><th scope="col">Pass</th></tr></thead><tbody>';
    visibleTasks.forEach(function (t) {
      var pass = t.iou >= state.gftIou;
      tbl += "<tr" + (pass ? ' class="is-highlight"' : ' class="is-warn"') + '><th scope="row">' + esc(t.id) + "</th><td>" + esc(t.model) +
        '</td><td class="wrap-cell">' + esc(t.prompt) + '</td><td class="num">' + t.iou.toFixed(4) +
        "</td><td>" + (pass ? "yes" : "no") + "</td></tr>";
    });
    tbl += "</tbody></table>";
    document.getElementById("og-table").innerHTML = tbl;
  }

  // ==================== Export Handlers ====================
  function exportLab(lab, format) {
    var filename = "rag-grounding-lab-" + lab + "." + format;
    if (lab === "abstention-sweeper") {
      var op = getAbsOp(state.absTau);
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({ schema: DATA.rag_abstention.schema_version, provenance: "synthetic", tau: op.tau, metrics: op }, null, 2), "application/json");
      } else {
        var rows = op.rows.map(function (r) {
          var q = getAbsQuestion(r.qid);
          return [op.tau, r.qid, r.kind, q.question, r.best_coverage, r.action, r.cited.join(";"), r.grounded === null ? "na" : r.grounded, r.correct];
        });
        downloadBlob(filename, toCsv(["tau", "qid", "kind", "question", "best_coverage", "action", "cited", "grounded", "correct"], rows), "text/csv;charset=utf-8");
      }
      setStatus("abs-status", "Exported " + filename);
    } else if (lab === "chunk-curve") {
      if (format === "json") {
        downloadBlob(filename, JSON.stringify(DATA.rag_chunk_curve, null, 2), "application/json");
      } else {
        var cRows = DATA.rag_chunk_curve.records.map(function (r) {
          return [r.chunk_size, r.series, r.overlap_tokens, r.recall_at5_pct, r.index_token_multiplier, r.query_context_tokens, r.recall_per_k_query_token, r.pareto];
        });
        downloadBlob(filename, toCsv(["chunk_size", "overlap", "overlap_tokens", "recall_at5_pct", "index_token_multiplier", "query_context_tokens", "recall_per_k_query_token", "pareto"], cRows), "text/csv;charset=utf-8");
      }
      setStatus("cc-status", "Exported " + filename);
    } else if (lab === "citation-severity") {
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({
          provenance: "synthetic",
          citation_grounding: DATA.citation_grounding,
          hallucination_severity: DATA.hallucination_severity,
          error_taxonomy: DATA.error_taxonomy
        }, null, 2), "application/json");
      } else {
        var sRows = DATA.citation_grounding.claims.map(function (c) {
          return [c.id, c.answer, c.text, c.gold.join(";"), c.cited.join(";"), c.status, c.fabricated, c.uncited];
        });
        downloadBlob(filename, toCsv(["id", "answer", "text", "gold", "cited", "status", "fabricated", "uncited"], sRows), "text/csv;charset=utf-8");
      }
      setStatus("cs-status", "Exported " + filename);
    } else if (lab === "ocr-grounding") {
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({
          provenance: "synthetic",
          iou_threshold: state.gftIou,
          ocr_dom_mismatch: DATA.ocr_dom_mismatch,
          grounding_filter: DATA.grounding_filter
        }, null, 2), "application/json");
      } else {
        var oRows = DATA.grounding_filter.tasks.map(function (t) {
          return [t.id, t.model, t.prompt, t.iou, state.gftIou, t.iou >= state.gftIou];
        });
        downloadBlob(filename, toCsv(["task_id", "model", "prompt", "iou", "threshold", "pass"], oRows), "text/csv;charset=utf-8");
      }
      setStatus("og-status", "Exported " + filename);
    }
  }

  // ==================== Tabs & Keyboard Navigation ====================
  var tabButtons = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function activateTab(id, moveFocus) {
    state.tab = id;
    tabButtons.forEach(function (btn) {
      var active = btn.getAttribute("data-tab") === id;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.tabIndex = active ? 0 : -1;
      var panel = document.getElementById("panel-" + btn.getAttribute("data-tab"));
      if (panel) {
        panel.hidden = !active;
      }
      if (active && moveFocus) {
        btn.focus();
      }
    });
  }

  tabButtons.forEach(function (btn, idx) {
    btn.addEventListener("click", function () {
      activateTab(btn.getAttribute("data-tab"), false);
    });
    btn.addEventListener("keydown", function (ev) {
      var nextIdx = -1;
      if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % tabButtons.length; }
      else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + tabButtons.length) % tabButtons.length; }
      else if (ev.key === "Home") { nextIdx = 0; }
      else if (ev.key === "End") { nextIdx = tabButtons.length - 1; }
      if (nextIdx >= 0) {
        ev.preventDefault();
        activateTab(tabButtons[nextIdx].getAttribute("data-tab"), true);
      }
    });
  });

  // ==================== Wire Controls ====================
  document.getElementById("abs-tau").addEventListener("input", function () {
    state.absTau = parseFloat(this.value);
    renderAbstention();
  });
  document.getElementById("abs-kind-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-abs-kind]");
    if (!btn) { return; }
    state.absKind = btn.getAttribute("data-abs-kind");
    setPressed(this, "data-abs-kind", state.absKind);
    renderAbstention();
  });

  document.getElementById("cc-overlap-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cc-series]");
    if (!btn) { return; }
    state.ccSeries = btn.getAttribute("data-cc-series");
    setPressed(this, "data-cc-series", state.ccSeries);
    renderChunkCurve();
  });
  document.getElementById("cc-metric-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cc-metric]");
    if (!btn) { return; }
    state.ccMetric = btn.getAttribute("data-cc-metric");
    setPressed(this, "data-cc-metric", state.ccMetric);
    renderChunkCurve();
  });
  document.getElementById("cc-size-idx").addEventListener("input", function () {
    state.ccSizeIdx = parseInt(this.value, 10);
    renderChunkCurve();
  });
  document.getElementById("cc-show-pareto").addEventListener("change", function () {
    state.ccShowPareto = this.checked;
    renderChunkCurve();
  });
  document.getElementById("cc-show-anchors").addEventListener("change", function () {
    state.ccShowAnchors = this.checked;
    renderChunkCurve();
  });

  document.getElementById("cs-claim-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cs-status]");
    if (!btn) { return; }
    state.csStatus = btn.getAttribute("data-cs-status");
    setPressed(this, "data-cs-status", state.csStatus);
    renderCitationSeverity();
  });
  document.getElementById("cs-answer-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cs-answer]");
    if (!btn) { return; }
    state.csAnswer = btn.getAttribute("data-cs-answer");
    setPressed(this, "data-cs-answer", state.csAnswer);
    renderCitationSeverity();
  });
  document.getElementById("cs-stack-mode").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cs-mode]");
    if (!btn) { return; }
    state.csStackMode = btn.getAttribute("data-cs-mode");
    setPressed(this, "data-cs-mode", state.csStackMode);
    renderCitationSeverity();
  });
  document.getElementById("cs-sev-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-cs-sev]");
    if (!btn) { return; }
    state.csSeverity = btn.getAttribute("data-cs-sev");
    setPressed(this, "data-cs-sev", state.csSeverity);
    renderCitationSeverity();
  });

  document.getElementById("odm-source-chips").addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-odm-filter]");
    if (!btn) { return; }
    state.odmFilter = btn.getAttribute("data-odm-filter");
    setPressed(this, "data-odm-filter", state.odmFilter);
    renderOcrGrounding();
  });
  document.getElementById("gft-iou").addEventListener("input", function () {
    state.gftIou = parseFloat(this.value);
    renderOcrGrounding();
  });
  ["gft-model-alpha", "gft-model-beta", "gft-model-gamma"].forEach(function (id) {
    document.getElementById(id).addEventListener("change", function () {
      state.gftModels[this.value] = this.checked;
      renderOcrGrounding();
    });
  });

  var exportBtns = document.querySelectorAll("[data-export]");
  for (var e = 0; e < exportBtns.length; e++) {
    exportBtns[e].addEventListener("click", function () {
      exportLab(this.getAttribute("data-lab"), this.getAttribute("data-export"));
    });
  }

  var copyBtns = document.querySelectorAll("[data-copy-target]");
  for (var c = 0; c < copyBtns.length; c++) {
    copyBtns[c].addEventListener("click", function () {
      var target = document.getElementById(this.getAttribute("data-copy-target"));
      var btn = this;
      if (!target) { return; }
      var text = target.textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = "Copy CLI"; }, 1400);
        }).catch(function () {
          btn.textContent = "Copy failed";
        });
      } else {
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); btn.textContent = "Copied"; } catch (_) { btn.textContent = "Copy failed"; }
        document.body.removeChild(ta);
        setTimeout(function () { btn.textContent = "Copy CLI"; }, 1400);
      }
    });
  }

  // Initial render for all 4 tabs
  renderAbstention();
  renderChunkCurve();
  renderCitationSeverity();
  renderOcrGrounding();
})();
