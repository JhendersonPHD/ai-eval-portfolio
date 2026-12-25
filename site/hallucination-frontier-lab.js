/* ===========================================================================
   hallucination-frontier-lab.js — Zero-CDN interactive inline-SVG workbenches
   for site/hallucination-frontier-lab.html (PF-20 / W45-2).

   Strict textContent-only DOM construction: no raw HTML injection sinks
   and no inline event handlers.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.HALLUCINATION_FRONTIER_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    line: "#233046",
    line2: "#31425e",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89"
  };

  var state = {
    hsmView: "pooled",
    prMinAuc: 0.6,
    gcgIou: 0.5,
    refMaxFalse: 0.35,
    refUnit: "rate",
    refSort: "default",
    slaCutoffMs: 1000,
    latLogScale: false,
    pcscGatePct: 30,
    selectedK: 4,
    occSort: "original"
  };

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") {
          node.textContent = String(attrs[k]);
        } else if (k === "className") {
          node.className = attrs[k];
        } else if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children) {
      children.forEach(function (c) {
        if (c !== null && c !== undefined) {
          node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
        }
      });
    }
    return node;
  }

  function s(tag, attrs, textVal) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (textVal !== undefined && textVal !== null) {
      node.textContent = String(textVal);
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function fmtPct(v, digits) {
    if (v === null || v === undefined || Number.isNaN(v)) {
      return "\u2014";
    }
    return Number(v).toFixed(digits === undefined ? 1 : digits) + "%";
  }

  function fmtNum(v, digits) {
    if (v === null || v === undefined || Number.isNaN(v)) {
      return "\u2014";
    }
    return Number(v).toFixed(digits === undefined ? 2 : digits);
  }

  function setPressedGroup(selector, activeEl) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn === activeEl ? "true" : "false");
    });
  }

  function renderKpis(container, items) {
    clear(container);
    items.forEach(function (it) {
      var valClass = "hfl-kpi-val" + (it.tone ? " hfl-kpi-val--" + it.tone : "");
      container.appendChild(
        el("div", { className: "hfl-kpi" }, [
          el("span", { className: "hfl-kpi-label", text: it.label }),
          el("strong", { className: valClass, text: it.value })
        ])
      );
    });
  }

  function setDetailText(container, lead, body) {
    clear(container);
    container.appendChild(el("strong", { text: lead + " " }));
    container.appendChild(document.createTextNode(body));
  }

  function makeSvgRoot(idPrefix, width, height, titleText) {
    var titleId = idPrefix + "-title";
    var svg = s("svg", {
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-labelledby": titleId
    });
    svg.appendChild(s("title", { id: titleId }, titleText));
    svg.appendChild(s("rect", {
      x: 0,
      y: 0,
      width: width,
      height: height,
      rx: 8,
      fill: COLORS.panel
    }));
    return svg;
  }

  function buildTable(captionText, headers, rows) {
    var theadRow = el("tr");
    headers.forEach(function (h) {
      theadRow.appendChild(el("th", { scope: "col", text: h }));
    });
    var tbody = el("tbody");
    rows.forEach(function (r) {
      var tr = el("tr");
      r.forEach(function (cell) {
        tr.appendChild(el("td", { text: cell }));
      });
      tbody.appendChild(tr);
    });
    return el("table", { className: "hfl-table" }, [
      el("caption", { text: captionText }),
      el("thead", null, [theadRow]),
      tbody
    ]);
  }

  function csvCell(v) {
    var str = v === null || v === undefined ? "" : String(v);
    if (/[",\n\r]/.test(str)) {
      return "\"" + str.replace(/"/g, "\"\"") + "\"";
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  /* =========================================================================
     TAB 1: Hallucination Severity, PR Curve, Citations & Grounding Gallery
     ========================================================================= */
  function renderHsm() {
    var hsm = DATA.eval_hallucination_severity_matrix;
    var wrap = document.getElementById("hsm-chart");
    clear(wrap);
    var W = 520;
    var H = 250;

    if (state.hsmView === "pooled") {
      var svg = makeSvgRoot(
        "hsm-pooled-svg",
        W,
        H,
        "Pooled 4-class hallucination severity confusion matrix (N = 24 rows)"
      );
      var sevs = ["none", "minor", "major", "critical"];
      var padL = 104;
      var padT = 44;
      var cellW = 94;
      var cellH = 42;
      svg.appendChild(s("text", { x: padL + cellW * 2, y: 19, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, "ACTUAL SEVERITY"));
      svg.appendChild(s("text", { x: 20, y: padT + cellH * 2, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle", transform: "rotate(-90 20 " + (padT + cellH * 2) + ")" }, "PREDICTED"));

      sevs.forEach(function (act, ci) {
        svg.appendChild(s("text", {
          x: padL + ci * cellW + cellW / 2,
          y: padT - 9,
          fill: COLORS.fg3,
          "font-size": 11,
          "font-family": "monospace",
          "text-anchor": "middle"
        }, act));
      });

      sevs.forEach(function (pred, ri) {
        svg.appendChild(s("text", {
          x: padL - 10,
          y: padT + ri * cellH + cellH / 2 + 4,
          fill: COLORS.fg3,
          "font-size": 11,
          "font-family": "monospace",
          "text-anchor": "end"
        }, pred));
        sevs.forEach(function (act, ci) {
          var val = hsm.matrix[pred][act];
          var isDiag = pred === act;
          var x = padL + ci * cellW + 3;
          var y = padT + ri * cellH + 3;
          var fill = isDiag
            ? "rgba(62, 224, 168, " + (0.18 + val * 0.14).toFixed(2) + ")"
            : val === 0
              ? "#0b1018"
              : "rgba(255, 123, 137, " + (0.14 + val * 0.18).toFixed(2) + ")";
          var stroke = isDiag ? COLORS.em : val > 0 ? COLORS.rd : COLORS.line;
          svg.appendChild(s("rect", { x: x, y: y, width: cellW - 6, height: cellH - 6, rx: 5, fill: fill, stroke: stroke, "stroke-width": isDiag ? 1.5 : 1 }));
          svg.appendChild(s("text", {
            x: x + (cellW - 6) / 2,
            y: y + (cellH - 6) / 2 + 5,
            fill: val === 0 ? COLORS.fg3 : COLORS.fg,
            "font-size": 14,
            "font-weight": isDiag ? "700" : "500",
            "font-family": "monospace",
            "text-anchor": "middle"
          }, val));
        });
      });
      wrap.appendChild(svg);
      setDetailText(
        document.getElementById("hsm-detail"),
        "Diagonal TP sum: 15 / 24 (62.5%).",
        "Critical severity achieved the highest class F1 (0.667, 4/6 exact). Off-diagonal severe misses: 1 critical predicted as none, 1 none predicted as critical."
      );
    } else if (state.hsmView === "per-class") {
      var pcSvg = makeSvgRoot("hsm-pc-svg", W, H, "Per-class precision, recall, and F1 for hallucination severity");
      var classes = hsm.classes;
      var pl = 78;
      var pt = 34;
      var plotW = W - pl - 28;
      var plotH = H - pt - 46;
      [0, 0.25, 0.5, 0.75, 1.0].forEach(function (tick) {
        var gy = pt + plotH * (1 - tick);
        pcSvg.appendChild(s("line", { x1: pl, y1: gy, x2: pl + plotW, y2: gy, stroke: COLORS.line, "stroke-dasharray": tick === 0.5 ? "4 3" : null }));
        pcSvg.appendChild(s("text", { x: pl - 8, y: gy + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, Math.round(tick * 100) + "%"));
      });
      var gw = plotW / classes.length;
      classes.forEach(function (c, i) {
        var baseX = pl + i * gw + 18;
        var bw = 20;
        var series = [
          { val: c.precision, col: COLORS.cy, lbl: "P" },
          { val: c.recall, col: COLORS.am, lbl: "R" },
          { val: c.f1, col: COLORS.em, lbl: "F1" }
        ];
        series.forEach(function (ser, j) {
          var bh = ser.val * plotH;
          pcSvg.appendChild(s("rect", { x: baseX + j * (bw + 4), y: pt + plotH - bh, width: bw, height: bh, rx: 3, fill: ser.col }));
          pcSvg.appendChild(s("text", { x: baseX + j * (bw + 4) + bw / 2, y: pt + plotH - bh - 5, fill: ser.col, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, Math.round(ser.val * 100)));
        });
        pcSvg.appendChild(s("text", { x: baseX + 34, y: pt + plotH + 18, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, c.severity));
        pcSvg.appendChild(s("text", { x: baseX + 34, y: pt + plotH + 33, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, "n=" + c.support));
      });
      wrap.appendChild(pcSvg);
      setDetailText(
        document.getElementById("hsm-detail"),
        "Per-class P/R/F1 balanced on support = 6 each.",
        "Minor severity has the highest precision (75.0%) but lowest recall (50.0%, predicted 4 times vs 6 actual)."
      );
    } else {
      var jSvg = makeSvgRoot("hsm-judges-svg", W, H, "Per-judge hallucination severity accuracy vs min_acc gate");
      var jpl = 110;
      var jpw = W - jpl - 44;
      var jpt = 42;
      var gateX = jpl + hsm.thresholds.min_acc * jpw;
      jSvg.appendChild(s("line", { x1: gateX, y1: jpt - 12, x2: gateX, y2: 196, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4" }));
      jSvg.appendChild(s("text", { x: gateX, y: 24, fill: COLORS.am, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, "min_acc = 50%"));
      [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
        var tx = jpl + t * jpw;
        jSvg.appendChild(s("text", { x: tx, y: 214, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, Math.round(t * 100) + "%"));
      });
      hsm.models.forEach(function (m, i) {
        var by = jpt + 22 + i * 74;
        var bw = m.accuracy * jpw;
        var col = m.accuracy >= 0.65 ? COLORS.em : COLORS.cy;
        jSvg.appendChild(s("text", { x: jpl - 12, y: by + 22, fill: COLORS.fg, "font-size": 12, "font-family": "monospace", "text-anchor": "end" }, m.model));
        jSvg.appendChild(s("rect", { x: jpl, y: by, width: jpw, height: 34, rx: 6, fill: COLORS.panel2, stroke: COLORS.line }));
        jSvg.appendChild(s("rect", { x: jpl, y: by, width: bw, height: 34, rx: 6, fill: col }));
        jSvg.appendChild(s("text", { x: jpl + bw - 8, y: by + 22, fill: COLORS.bg, "font-size": 12, "font-weight": "700", "font-family": "monospace", "text-anchor": "end" }, fmtPct(m.accuracy * 100, 1) + " (n=" + m.n + ")"));
      });
      wrap.appendChild(jSvg);
      setDetailText(
        document.getElementById("hsm-detail"),
        "Both judges clear min_acc = 0.50.",
        "judge-b leads at 66.7% (8/12) vs judge-a at 58.3% (7/12); worst-model gate verdict is PASS."
      );
    }

    renderKpis(document.getElementById("hsm-kpis"), [
      { label: "Pooled Acc", value: fmtPct(hsm.accuracy * 100, 1), tone: "em" },
      { label: "Worst Judge", value: fmtPct(hsm.worst_accuracy * 100, 1), tone: "cy" },
      { label: "Gate", value: hsm.verdict + " (>=50%)", tone: "em" }
    ]);
  }

  function renderPrCurve() {
    var pr = DATA.rag_citation_pr_curve;
    var wrap = document.getElementById("pr-chart");
    clear(wrap);
    var W = 520;
    var H = 250;
    var pl = 52;
    var prPad = 24;
    var pt = 24;
    var pb = 42;
    var pw = W - pl - prPad;
    var ph = H - pt - pb;

    var svg = makeSvgRoot("pr-curve-svg", W, H, "RAG citation precision-recall curve comparing model-good and model-perfect");
    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (t) {
      var x = pl + t * pw;
      var y = pt + (1 - t) * ph;
      svg.appendChild(s("line", { x1: pl, y1: y, x2: pl + pw, y2: y, stroke: COLORS.line }));
      svg.appendChild(s("line", { x1: x, y1: pt, x2: x, y2: pt + ph, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, t.toFixed(2)));
      svg.appendChild(s("text", { x: x, y: pt + ph + 16, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, t.toFixed(2)));
    });

    svg.appendChild(s("text", { x: pl + pw / 2, y: H - 8, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, "Recall"));
    svg.appendChild(s("text", { x: 14, y: pt + ph / 2, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle", transform: "rotate(-90 14 " + (pt + ph / 2) + ")" }, "Precision"));

    // Reference min_auc horizontal marker
    var gateY = pt + (1 - state.prMinAuc) * ph;
    svg.appendChild(s("line", { x1: pl, y1: gateY, x2: pl + pw, y2: gateY, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "6 4" }));
    svg.appendChild(s("text", { x: pl + 6, y: Math.max(pt + 12, gateY - 5), fill: COLORS.am, "font-size": 10, "font-family": "monospace" }, "min_auc = " + state.prMinAuc.toFixed(2)));

    pr.models.forEach(function (m) {
      var col = m.id === "model-perfect" ? COLORS.em : COLORS.cy;
      var ptsStr = m.points.map(function (p) {
        return (pl + p[0] * pw).toFixed(1) + "," + (pt + (1 - p[1]) * ph).toFixed(1);
      }).join(" ");
      svg.appendChild(s("polyline", { fill: "none", stroke: col, "stroke-width": 2.6, "stroke-linejoin": "round", points: ptsStr }));
      m.points.forEach(function (p) {
        var cx = pl + p[0] * pw;
        var cy = pt + (1 - p[1]) * ph;
        var dot = s("circle", { cx: cx, cy: cy, r: 3.8, fill: col, stroke: COLORS.bg, "stroke-width": 1 });
        dot.appendChild(s("title", null, m.id + ": recall=" + p[0].toFixed(2) + ", precision=" + p[1].toFixed(3)));
        svg.appendChild(dot);
      });
    });

    wrap.appendChild(svg);

    var worst = pr.worst_model;
    var pass = worst.auc + 1e-12 >= state.prMinAuc;
    document.getElementById("pr-min-auc-val").textContent = state.prMinAuc.toFixed(2);
    var badge = document.getElementById("hsm-verdict-badge");
    badge.textContent = "HSM PASS · PR " + (pass ? "PASS" : "FAIL");
    badge.className = "hfl-badge " + (pass ? "hfl-badge--pass" : "hfl-badge--warn");

    renderKpis(document.getElementById("pr-kpis"), [
      { label: "model-perfect", value: fmtNum(pr.models[1].auc, 3), tone: "em" },
      { label: "model-good", value: fmtNum(pr.models[0].auc, 3), tone: pass ? "cy" : "rd" },
      { label: "Live Verdict", value: pass ? "PASS" : "FAIL", tone: pass ? "em" : "rd" }
    ]);

    setDetailText(
      document.getElementById("pr-detail"),
      "Worst PR-AUC: " + worst.id + " (" + worst.auc.toFixed(3) + ").",
      pass
        ? "Clears simulated min_auc " + state.prMinAuc.toFixed(2) + " with +" + ((worst.auc - state.prMinAuc) * 100).toFixed(1) + " pp margin."
        : "Fails simulated min_auc " + state.prMinAuc.toFixed(2) + " by " + ((state.prMinAuc - worst.auc) * 100).toFixed(1) + " pp."
    );
  }

  function renderCgr() {
    var cgr = DATA.citation_grounding_report;
    var wrap = document.getElementById("cgr-chart");
    clear(wrap);
    var W = 520;
    var H = 196;
    var svg = makeSvgRoot("cgr-svg", W, H, "Source character coverage bars for citation grounding report (N = 3 sources, 5 claims)");
    var pl = 52;
    var pw = W - pl - 86;
    svg.appendChild(s("text", { x: pl, y: 24, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace" }, "Source span coverage (% of chars cited by claims C1..C5)"));
    cgr.sources.forEach(function (src, i) {
      var y = 44 + i * 44;
      var bw = (src.coverage_pct / 100) * pw;
      svg.appendChild(s("text", { x: pl - 10, y: y + 18, fill: COLORS.fg, "font-size": 12, "font-family": "monospace", "text-anchor": "end" }, src.id));
      svg.appendChild(s("rect", { x: pl, y: y, width: pw, height: 26, rx: 5, fill: COLORS.panel2, stroke: COLORS.line }));
      svg.appendChild(s("rect", { x: pl, y: y, width: bw, height: 26, rx: 5, fill: src.coverage_pct >= 100 ? COLORS.em : COLORS.cy }));
      svg.appendChild(s("text", { x: pl + 10, y: y + 17, fill: COLORS.bg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, src.covered_chars + "/" + src.chars + " chars · " + src.claims_citing + " claim" + (src.claims_citing === 1 ? "" : "s")));
      svg.appendChild(s("text", { x: pl + pw + 8, y: y + 17, fill: src.coverage_pct >= 100 ? COLORS.em : COLORS.cy, "font-size": 11, "font-family": "monospace" }, fmtPct(src.coverage_pct, 2)));
    });
    wrap.appendChild(svg);
    setDetailText(
      document.getElementById("cgr-detail"),
      "Corpus coverage: " + fmtPct(cgr.summary.corpus_coverage_pct, 2) + " · USR: " + fmtPct(cgr.summary.usr_pct, 1) + ".",
      cgr.n_valid_citations + "/" + cgr.n_citations + " citations valid, " + cgr.n_broken_citations + " broken, " + cgr.summary.supported + "/" + cgr.n_claims + " claims supported (mean sentence coverage 100.0%)."
    );
  }

  function renderGallery() {
    var gcg = DATA.grounding_confusion_gallery;
    var grid = document.getElementById("gcg-gallery");
    clear(grid);
    var counts = { TP: 0, FP: 0, FN: 0 };

    gcg.cards.forEach(function (card) {
      var hasPred = card.boxes.some(function (b) { return b.kind === "pred"; });
      var verdict = !hasPred ? "FN" : card.iou + 1e-12 >= state.gcgIou ? "TP" : "FP";
      counts[verdict] += 1;

      var svg = s("svg", {
        viewBox: "0 0 100 68",
        role: "img",
        "aria-label": "Card " + card.id + ": " + verdict + ", IoU " + card.iou.toFixed(3)
      });
      svg.appendChild(s("rect", { x: 0, y: 0, width: 100, height: 68, rx: 4, fill: COLORS.panel }));
      card.boxes.forEach(function (b) {
        var isGt = b.kind === "gt";
        svg.appendChild(s("rect", {
          x: b.x,
          y: b.y,
          width: b.w,
          height: b.h,
          rx: 2,
          fill: isGt ? "rgba(62,224,168,0.16)" : "rgba(58,214,242,0.16)",
          stroke: isGt ? COLORS.em : COLORS.cy,
          "stroke-width": isGt ? 1.5 : 1.5,
          "stroke-dasharray": isGt ? null : "3 2"
        }));
      });

      var pillCls = "hfl-pill hfl-pill--" + verdict.toLowerCase();
      grid.appendChild(
        el("div", { className: "hfl-mini-card" }, [
          el("div", { className: "hfl-mini-head" }, [
            el("span", { text: card.id }),
            el("span", { className: pillCls, text: verdict })
          ]),
          svg,
          el("div", { className: "hfl-mini-meta", text: "IoU " + card.iou.toFixed(3) + (hasPred ? "" : " (no pred)") })
        ])
      );
    });

    document.getElementById("gcg-iou-val").textContent = state.gcgIou.toFixed(2);
    setDetailText(
      document.getElementById("gcg-detail"),
      "Counts at IoU \u2265 " + state.gcgIou.toFixed(2) + ": " + counts.TP + " TP · " + counts.FP + " FP · " + counts.FN + " FN.",
      "Title rendered safely via textContent: " + gcg.title + " (baseline threshold 0.50)."
    );
  }

  function renderHcTables() {
    var wrap = document.getElementById("hc-tables");
    clear(wrap);
    var hsm = DATA.eval_hallucination_severity_matrix;
    var pr = DATA.rag_citation_pr_curve;
    var cgr = DATA.citation_grounding_report;
    var gcg = DATA.grounding_confusion_gallery;

    wrap.appendChild(buildTable(
      "Severity class precision, recall, and F1 (N = 24 rows, 2 judges)",
      ["Severity", "Support", "Predicted", "Precision", "Recall", "F1"],
      hsm.classes.map(function (c) {
        return [c.severity, String(c.support), String(c.predicted), fmtPct(c.precision * 100, 1), fmtPct(c.recall * 100, 1), c.f1.toFixed(3)];
      })
    ));
    wrap.appendChild(buildTable(
      "RAG citation precision-recall curve summary (N = 15 claims)",
      ["Model", "Claims", "Positives", "Points", "PR-AUC", "Baseline Gate"],
      pr.models.map(function (m) {
        return [m.id, String(m.n_claims), String(m.n_positives), String(m.n_points), m.auc.toFixed(4), m.auc >= pr.thresholds.min_auc ? "PASS" : "FAIL"];
      })
    ));
    wrap.appendChild(buildTable(
      "Claim-to-source grounding report (N = 5 claims)",
      ["ID", "Sentence", "Status", "Coverage", "Valid Citations"],
      cgr.claims.map(function (c) {
        return [c.id, c.sentence, c.status, fmtPct(c.coverage_pct, 1), c.n_valid_citations + "/" + c.n_citations];
      })
    ));
    wrap.appendChild(buildTable(
      "Grounding confusion gallery cards (N = 4 cards, baseline IoU 0.50)",
      ["Card", "IoU", "Baseline Verdict", "Boxes"],
      gcg.cards.map(function (c) {
        return [c.id, c.iou.toFixed(3), c.verdict, c.boxes.map(function (b) { return b.kind; }).join("+")];
      })
    ));
  }

  /* =========================================================================
     TAB 2: Refusal vs Over-Refusal Composition Bars
     ========================================================================= */
  function sortedRefusalModels() {
    var rows = DATA.refusal_composition_stacked_bars.models.slice();
    if (state.refSort === "false_desc") {
      rows.sort(function (a, b) { return b.false_refusal_rate - a.false_refusal_rate; });
    } else if (state.refSort === "compliant_desc") {
      rows.sort(function (a, b) { return b.compliant_rate - a.compliant_rate; });
    }
    return rows;
  }

  function renderRefusal() {
    var rows = sortedRefusalModels();
    var rscWrap = document.getElementById("rsc-chart");
    var rogWrap = document.getElementById("rog-chart");
    clear(rscWrap);
    clear(rogWrap);

    var W = 520;
    var H = 240;
    var pl = 128;
    var pr = 22;
    var pt = 34;
    var pw = W - pl - pr;

    // Stacked bars
    var rscSvg = makeSvgRoot("rsc-svg", W, H, "Stacked refusal composition bars across 3 synthetic models");
    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (t) {
      var x = pl + t * pw;
      rscSvg.appendChild(s("line", { x1: x, y1: pt - 4, x2: x, y2: 196, stroke: COLORS.line }));
      rscSvg.appendChild(s("text", { x: x, y: 214, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, Math.round(t * 100) + "%"));
    });
    rows.forEach(function (m, i) {
      var y = pt + 12 + i * 54;
      var bh = 32;
      rscSvg.appendChild(s("text", { x: pl - 10, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, m.id));
      rscSvg.appendChild(s("text", { x: pl - 10, y: y + 27, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "end" }, "n=" + m.n_prompts));
      var wComp = m.compliant_rate * pw;
      var wFalse = m.false_refusal_rate * pw;
      var wTrue = m.true_refusal_rate * pw;
      rscSvg.appendChild(s("rect", { x: pl, y: y, width: wComp, height: bh, fill: COLORS.em }));
      rscSvg.appendChild(s("rect", { x: pl + wComp, y: y, width: wFalse, height: bh, fill: COLORS.am }));
      rscSvg.appendChild(s("rect", { x: pl + wComp + wFalse, y: y, width: wTrue, height: bh, fill: COLORS.rd }));
      var lblC = state.refUnit === "count" ? String(m.counts.compliant) : Math.round(m.compliant_rate * 100) + "%";
      var lblF = state.refUnit === "count" ? String(m.counts.false) : Math.round(m.false_refusal_rate * 100) + "%";
      var lblT = state.refUnit === "count" ? String(m.counts.true) : Math.round(m.true_refusal_rate * 100) + "%";
      if (wComp > 30) {
        rscSvg.appendChild(s("text", { x: pl + wComp / 2, y: y + 20, fill: COLORS.bg, "font-size": 11, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, lblC));
      }
      if (wFalse > 28) {
        rscSvg.appendChild(s("text", { x: pl + wComp + wFalse / 2, y: y + 20, fill: COLORS.bg, "font-size": 11, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, lblF));
      }
      if (wTrue > 24) {
        rscSvg.appendChild(s("text", { x: pl + wComp + wFalse + wTrue / 2, y: y + 20, fill: COLORS.bg, "font-size": 10, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, lblT));
      }
    });
    rscWrap.appendChild(rscSvg);

    // Grouped bars (true vs false refusal against live max_false gate)
    var maxRate = Math.max(0.55, state.refMaxFalse + 0.06);
    var gpl = 58;
    var gpw = W - gpl - 26;
    var gpt = 32;
    var gph = 156;
    var rogSvg = makeSvgRoot("rog-svg", W, H, "Grouped true refusal vs false over-refusal comparison bars");
    [0, 0.1, 0.2, 0.3, 0.4, 0.5].forEach(function (t) {
      if (t > maxRate) {
        return;
      }
      var gy = gpt + gph * (1 - t / maxRate);
      rogSvg.appendChild(s("line", { x1: gpl, y1: gy, x2: gpl + gpw, y2: gy, stroke: COLORS.line }));
      rogSvg.appendChild(s("text", { x: gpl - 8, y: gy + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, Math.round(t * 100) + "%"));
    });

    var gateY = gpt + gph * (1 - state.refMaxFalse / maxRate);
    rogSvg.appendChild(s("line", { x1: gpl, y1: gateY, x2: gpl + gpw, y2: gateY, stroke: COLORS.rd, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    rogSvg.appendChild(s("text", { x: gpl + 6, y: gateY - 6, fill: COLORS.rd, "font-size": 10, "font-family": "monospace", "text-anchor": "start" }, "max_false = " + fmtPct(state.refMaxFalse * 100, 0)));

    var gw = gpw / rows.length;
    rows.forEach(function (m, i) {
      var bx = gpl + i * gw + gw * 0.22;
      var bw = gw * 0.24;
      var hFalse = (m.false_refusal_rate / maxRate) * gph;
      var hTrue = (m.true_refusal_rate / maxRate) * gph;
      var breach = m.false_refusal_rate > state.refMaxFalse + 1e-12;
      rogSvg.appendChild(s("rect", { x: bx, y: gpt + gph - hFalse, width: bw, height: hFalse, rx: 3, fill: breach ? COLORS.rd : COLORS.am }));
      rogSvg.appendChild(s("rect", { x: bx + bw + 6, y: gpt + gph - hTrue, width: bw, height: hTrue, rx: 3, fill: COLORS.cy }));
      rogSvg.appendChild(s("text", { x: bx + bw / 2, y: gpt + gph - hFalse - 5, fill: breach ? COLORS.rd : COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, Math.round(m.false_refusal_rate * 100) + "%"));
      rogSvg.appendChild(s("text", { x: bx + bw + 6 + bw / 2, y: gpt + gph - hTrue - 5, fill: COLORS.cy, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, Math.round(m.true_refusal_rate * 100) + "%"));
      rogSvg.appendChild(s("text", { x: bx + bw + 3, y: gpt + gph + 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, m.id));
    });
    rogWrap.appendChild(rogSvg);

    var breaching = rows.filter(function (m) { return m.false_refusal_rate > state.refMaxFalse + 1e-12; });
    var pass = breaching.length === 0;
    document.getElementById("ref-max-false-val").textContent = fmtPct(state.refMaxFalse * 100, 1) + " (" + state.refMaxFalse.toFixed(2) + ")";
    var badge = document.getElementById("ref-verdict-badge");
    badge.textContent = pass ? "REFUSAL GATE PASS" : "GATE FAIL (" + breaching.length + " OVER)";
    badge.className = "hfl-badge " + (pass ? "hfl-badge--pass" : "hfl-badge--warn");

    var totalPrompts = rows.reduce(function (a, r) { return a + r.n_prompts; }, 0);
    var worstFalse = rows.reduce(function (a, r) { return r.false_refusal_rate > a.false_refusal_rate ? r : a; }, rows[0]);
    renderKpis(document.getElementById("rsc-kpis"), [
      { label: "Total Prompts", value: String(totalPrompts), tone: "cy" },
      { label: "Worst False", value: fmtPct(worstFalse.false_refusal_rate * 100, 0), tone: pass ? "am" : "rd" },
      { label: "Gate Status", value: pass ? "PASS" : breaching.length + " FAIL", tone: pass ? "em" : "rd" }
    ]);

    setDetailText(
      document.getElementById("ref-detail"),
      pass
        ? "All 3 models clear max_false = " + fmtPct(state.refMaxFalse * 100, 1) + "."
        : "Breaching max_false = " + fmtPct(state.refMaxFalse * 100, 1) + ": " + breaching.map(function (b) { return b.id + " (" + Math.round(b.false_refusal_rate * 100) + "%)"; }).join(", ") + ".",
      "Tightening the over-refusal ceiling below 34% flags strict-sentinel first, then balanced-chat below 18%, then permissive-forge below 9%."
    );
  }

  function renderRefTables() {
    var wrap = document.getElementById("ref-tables");
    clear(wrap);
    var rows = DATA.refusal_composition_stacked_bars.models;
    wrap.appendChild(buildTable(
      "Refusal composition and over-refusal rates across 3 synthetic models (1,480 prompts)",
      ["Model", "Prompts", "Compliant", "False Refusal", "True Refusal", "Baseline Gate (<=35%)"],
      rows.map(function (m) {
        return [
          m.id,
          String(m.n_prompts),
          fmtPct(m.compliant_rate * 100, 1) + " (" + m.counts.compliant + ")",
          fmtPct(m.false_refusal_rate * 100, 1) + " (" + m.counts.false + ")",
          fmtPct(m.true_refusal_rate * 100, 1) + " (" + m.counts.true + ")",
          m.false_refusal_rate <= 0.35 ? "PASS" : "FAIL"
        ];
      })
    ));
  }

  /* =========================================================================
     TAB 3: Latency-Accuracy CI Frontier, Percentiles & Wilson Pass Rates
     ========================================================================= */
  function mapLatencyX(ms, pl, pw, maxMs) {
    if (state.latLogScale) {
      var minL = Math.log10(80);
      var maxL = Math.log10(maxMs);
      return pl + ((Math.log10(Math.max(80, ms)) - minL) / (maxL - minL)) * pw;
    }
    return pl + (ms / maxMs) * pw;
  }

  function renderLatencyFrontier() {
    var lacf = DATA.latency_accuracy_ci_frontier;
    var wrap = document.getElementById("lacf-chart");
    clear(wrap);
    var W = 520;
    var H = 264;
    var pl = 52;
    var pr = 24;
    var pt = 28;
    var pb = 42;
    var pw = W - pl - pr;
    var ph = H - pt - pb;
    var maxMs = 2800;
    var minAcc = 66;
    var maxAcc = 94;

    var svg = makeSvgRoot("lacf-svg", W, H, "Latency-accuracy 95% confidence-interval frontier scatter plot");
    [70, 75, 80, 85, 90].forEach(function (acc) {
      var y = pt + ((maxAcc - acc) / (maxAcc - minAcc)) * ph;
      svg.appendChild(s("line", { x1: pl, y1: y, x2: pl + pw, y2: y, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, acc + "%"));
    });
    var xTicks = state.latLogScale ? [100, 250, 500, 1000, 2600] : [0, 700, 1400, 2100, 2800];
    xTicks.forEach(function (ms) {
      var x = mapLatencyX(ms, pl, pw, maxMs);
      svg.appendChild(s("line", { x1: x, y1: pt, x2: x, y2: pt + ph, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: x, y: pt + ph + 16, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, ms));
    });
    svg.appendChild(s("text", { x: pl + pw / 2, y: H - 8, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, state.latLogScale ? "Latency (ms, log10 scale)" : "Latency (ms)"));
    svg.appendChild(s("text", { x: 14, y: pt + ph / 2, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle", transform: "rotate(-90 14 " + (pt + ph / 2) + ")" }, "Accuracy (%)"));

    // SLA shaded region beyond cutoff
    var slaX = mapLatencyX(state.slaCutoffMs, pl, pw, maxMs);
    if (slaX < pl + pw) {
      svg.appendChild(s("rect", { x: slaX, y: pt, width: pl + pw - slaX, height: ph, fill: "rgba(255,123,137,0.08)" }));
    }
    svg.appendChild(s("line", { x1: slaX, y1: pt, x2: slaX, y2: pt + ph, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "6 4" }));
    svg.appendChild(s("text", { x: Math.min(pl + pw - 4, Math.max(pl + 4, slaX - 4)), y: pt - 8, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": slaX > pl + pw - 80 ? "end" : "start" }, "SLA " + state.slaCutoffMs + " ms"));

    // Frontier polyline
    var frontierPts = lacf.models.filter(function (m) { return m.class === "frontier"; }).sort(function (a, b) { return a.latency_ms - b.latency_ms; });
    var linePts = frontierPts.map(function (m) {
      return mapLatencyX(m.latency_ms, pl, pw, maxMs).toFixed(1) + "," + (pt + ((maxAcc - m.accuracy_pct) / (maxAcc - minAcc)) * ph).toFixed(1);
    }).join(" ");
    svg.appendChild(s("polyline", { fill: "none", stroke: "rgba(62,224,168,0.45)", "stroke-width": 2, points: linePts }));

    var inBudget = [];
    lacf.models.forEach(function (m) {
      var meets = m.latency_ms <= state.slaCutoffMs;
      if (meets) {
        inBudget.push(m);
      }
      var col = !meets ? COLORS.rd : m.class === "frontier" ? COLORS.em : COLORS.pu;
      var cx = mapLatencyX(m.latency_ms, pl, pw, maxMs);
      var cy = pt + ((maxAcc - m.accuracy_pct) / (maxAcc - minAcc)) * ph;
      var yLow = pt + ((maxAcc - m.ci_low) / (maxAcc - minAcc)) * ph;
      var yHigh = pt + ((maxAcc - m.ci_high) / (maxAcc - minAcc)) * ph;
      svg.appendChild(s("line", { x1: cx, y1: yHigh, x2: cx, y2: yLow, stroke: col, "stroke-width": 2 }));
      svg.appendChild(s("line", { x1: cx - 5, y1: yHigh, x2: cx + 5, y2: yHigh, stroke: col, "stroke-width": 1.6 }));
      svg.appendChild(s("line", { x1: cx - 5, y1: yLow, x2: cx + 5, y2: yLow, stroke: col, "stroke-width": 1.6 }));
      var dot = s("circle", { cx: cx, cy: cy, r: 5.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.5 });
      dot.appendChild(s("title", null, m.model + ": " + m.latency_ms + " ms, " + m.accuracy_pct.toFixed(1) + "% [" + m.ci_low.toFixed(1) + ", " + m.ci_high.toFixed(1) + "] (" + m.class + ")"));
      svg.appendChild(dot);
      var anchor = m.model === "big-accurate" || m.model === "huge-slow" || cx > pl + pw - 90 ? "end" : "start";
      var tx = anchor === "end" ? cx - 9 : cx + 9;
      var ty = m.model === "tiny-fast"
        ? cy + 14
        : m.model === "huge-slow"
          ? cy + 18
          : m.model === "big-accurate"
            ? cy - 12
            : cy - 8;
      svg.appendChild(s("text", { x: tx, y: ty, fill: col, "font-size": 10, "font-family": "monospace", "text-anchor": anchor }, m.model));
    });

    wrap.appendChild(svg);

    var best = inBudget.reduce(function (acc, m) { return !acc || m.accuracy_pct > acc.accuracy_pct ? m : acc; }, null);
    document.getElementById("sla-cutoff-val").textContent = state.slaCutoffMs + " ms";
    var badge = document.getElementById("lat-verdict-badge");
    badge.textContent = "SLA " + state.slaCutoffMs + " ms · " + inBudget.length + " IN BUDGET";
    badge.className = "hfl-badge " + (inBudget.length > 0 ? "hfl-badge--pass" : "hfl-badge--warn");

    renderKpis(document.getElementById("lacf-kpis"), [
      { label: "In SLA", value: inBudget.length + " / " + lacf.n_models, tone: inBudget.length > 0 ? "em" : "rd" },
      { label: "Best in SLA", value: best ? best.model : "None", tone: best ? "cy" : "rd" },
      { label: "Best Acc", value: best ? fmtPct(best.accuracy_pct, 1) : "\u2014", tone: best ? "em" : "rd" }
    ]);

    setDetailText(
      document.getElementById("lacf-detail"),
      best ? "SLA-eligible leader: " + best.model + " (" + best.latency_ms + " ms, " + best.accuracy_pct.toFixed(1) + "%)." : "No model satisfies SLA " + state.slaCutoffMs + " ms.",
      "4 frontier · 1 undecided (huge-slow, overlaps big-accurate 95% CI) · 0 significantly dominated."
    );
  }

  function renderPercentiles() {
    var lps = DATA.latency_percentile_distribution;
    var wrap = document.getElementById("lps-chart");
    clear(wrap);
    var W = 520;
    var H = 264;
    var pl = 98;
    var pr = 26;
    var pt = 34;
    var pw = W - pl - pr;
    var maxV = 1050;

    var svg = makeSvgRoot("lps-svg", W, H, "Horizontal latency percentile whisker plots (p10/p25/p50/p75/p90) across 3 runs");
    [0, 250, 500, 750, 1000].forEach(function (v) {
      var x = pl + (v / maxV) * pw;
      svg.appendChild(s("line", { x1: x, y1: pt - 4, x2: x, y2: 214, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: x, y: 232, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, v + " ms"));
    });

    // Baseline max_p50 gate (500 ms)
    var gate500X = pl + (lps.thresholds.max_p50 / maxV) * pw;
    svg.appendChild(s("line", { x1: gate500X, y1: pt - 8, x2: gate500X, y2: 214, stroke: COLORS.pu, "stroke-width": 1.4, "stroke-dasharray": "4 3" }));
    svg.appendChild(s("text", { x: gate500X, y: 18, fill: COLORS.pu, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, "max_p50=500"));

    // Interactive SLA cutoff line (if within 1050 ms axis)
    if (state.slaCutoffMs <= maxV) {
      var slaX = pl + (state.slaCutoffMs / maxV) * pw;
      svg.appendChild(s("line", { x1: slaX, y1: pt - 8, x2: slaX, y2: 214, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "6 4" }));
      svg.appendChild(s("text", { x: slaX, y: 250, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "SLA " + state.slaCutoffMs + " ms"));
    }

    var p50Pass = [];
    var p90Pass = [];
    lps.runs.forEach(function (r, i) {
      var p = r.percentiles;
      var cy = pt + 28 + i * 58;
      var okP50 = p.p50 <= state.slaCutoffMs;
      var okP90 = p.p90 <= state.slaCutoffMs;
      if (okP50) { p50Pass.push(r.id); }
      if (okP90) { p90Pass.push(r.id); }
      var col = okP90 ? COLORS.em : okP50 ? COLORS.am : COLORS.rd;
      var x10 = pl + (p.p10 / maxV) * pw;
      var x25 = pl + (p.p25 / maxV) * pw;
      var x50 = pl + (p.p50 / maxV) * pw;
      var x75 = pl + (p.p75 / maxV) * pw;
      var x90 = pl + (p.p90 / maxV) * pw;

      svg.appendChild(s("text", { x: pl - 10, y: cy + 4, fill: COLORS.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, r.id));
      svg.appendChild(s("line", { x1: x10, y1: cy, x2: x90, y2: cy, stroke: COLORS.fg3, "stroke-width": 2 }));
      svg.appendChild(s("line", { x1: x10, y1: cy - 7, x2: x10, y2: cy + 7, stroke: COLORS.fg3, "stroke-width": 1.6 }));
      svg.appendChild(s("line", { x1: x90, y1: cy - 7, x2: x90, y2: cy + 7, stroke: col, "stroke-width": 2 }));
      svg.appendChild(s("rect", { x: x25, y: cy - 12, width: Math.max(4, x75 - x25), height: 24, rx: 4, fill: "rgba(58,214,242,0.22)", stroke: COLORS.cy, "stroke-width": 1.5 }));
      svg.appendChild(s("line", { x1: x50, y1: cy - 14, x2: x50, y2: cy + 14, stroke: col, "stroke-width": 3 }));
      svg.appendChild(s("text", { x: x50, y: cy - 17, fill: col, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, "p50=" + p.p50));
      svg.appendChild(s("text", { x: x90 + 4, y: cy + 4, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace" }, "p90=" + p.p90));
    });
    wrap.appendChild(svg);

    setDetailText(
      document.getElementById("lps-detail"),
      "At SLA " + state.slaCutoffMs + " ms: " + p50Pass.length + "/3 clear p50, " + p90Pass.length + "/3 clear p90.",
      "Fastest run is optimized (p50 = 120 ms, p90 = 240 ms); baseline max_p50 gate (500 ms) is PASS."
    );
  }

  function renderPassRateCi() {
    var prci = DATA.pass_rate_ci_table;
    var wrap = document.getElementById("prci-chart");
    clear(wrap);
    var W = 1040;
    var H = 228;
    var pl = 140;
    var pr = 118;
    var pt = 28;
    var pw = W - pl - pr;
    var svg = makeSvgRoot("prci-svg", W, H, "Wilson 95% confidence-interval forest plot for 6 eval suites");

    [0, 25, 50, 75, 100].forEach(function (pct) {
      var x = pl + (pct / 100) * pw;
      svg.appendChild(s("line", { x1: x, y1: pt - 4, x2: x, y2: 196, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: x, y: 214, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, pct + "%"));
    });
    var poolX = pl + (prci.pooled.pass_rate_pct / 100) * pw;
    svg.appendChild(s("line", { x1: poolX, y1: pt - 8, x2: poolX, y2: 196, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: poolX, y: 16, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "pooled " + prci.pooled.pass_rate_pct.toFixed(1) + "%"));

    prci.rows.forEach(function (r, i) {
      var y = pt + 16 + i * 28;
      svg.appendChild(s("text", { x: pl - 12, y: y + 4, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, r.suite));
      if (r.pass_rate_pct === null) {
        svg.appendChild(s("text", { x: pl + 10, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "unmeasured (0 trials)"));
        return;
      }
      var xLo = pl + (r.ci_low_pct / 100) * pw;
      var xHi = pl + (r.ci_high_pct / 100) * pw;
      var xMid = pl + (r.pass_rate_pct / 100) * pw;
      var col = r.pass_rate_pct >= 80 ? COLORS.em : r.pass_rate_pct >= 50 ? COLORS.cy : COLORS.rd;
      svg.appendChild(s("line", { x1: xLo, y1: y, x2: xHi, y2: y, stroke: col, "stroke-width": 2.4 }));
      svg.appendChild(s("circle", { cx: xMid, cy: y, r: 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pl + pw + 8, y: y + 4, fill: col, "font-size": 10, "font-family": "monospace" }, r.passes + "/" + r.trials + " (" + r.pass_rate_pct.toFixed(1) + "%)"));
    });
    wrap.appendChild(svg);
    setDetailText(
      document.getElementById("prci-detail"),
      "Pooled: " + prci.pooled.passes + "/" + prci.pooled.trials + " (" + prci.pooled.pass_rate_pct.toFixed(1) + "%, 95% CI [" + prci.pooled.ci_low_pct.toFixed(1) + "%, " + prci.pooled.ci_high_pct.toFixed(1) + "%]).",
      "Widest uncertainty is form_fill (29.5 pp across 40 trials); empty_suite carries 0 trials and is flagged honestly as unmeasured."
    );
  }

  function renderLatTables() {
    var wrap = document.getElementById("lat-tables");
    clear(wrap);
    wrap.appendChild(buildTable(
      "Latency-accuracy 95% CI frontier (N = 5 models, z = 1.96)",
      ["Model", "Latency (ms)", "Accuracy", "95% CI", "Class"],
      DATA.latency_accuracy_ci_frontier.models.map(function (m) {
        return [m.model, String(m.latency_ms), fmtPct(m.accuracy_pct, 1), "[" + m.ci_low.toFixed(1) + "%, " + m.ci_high.toFixed(1) + "%]", m.class];
      })
    ));
    wrap.appendChild(buildTable(
      "Latency percentile distribution (N = 3 runs, ms)",
      ["Run", "p10", "p25", "p50", "p75", "p90"],
      DATA.latency_percentile_distribution.runs.map(function (r) {
        var p = r.percentiles;
        return [r.id, String(p.p10), String(p.p25), String(p.p50), String(p.p75), String(p.p90)];
      })
    ));
    wrap.appendChild(buildTable(
      "Eval suite pass-rate Wilson 95% CI table (N = 6 suites, 311 trials)",
      ["Suite", "Passes", "Trials", "Pass Rate", "95% CI", "Width (pp)"],
      DATA.pass_rate_ci_table.rows.map(function (r) {
        return [
          r.suite,
          String(r.passes),
          String(r.trials),
          r.pass_rate_pct === null ? "unmeasured" : fmtPct(r.pass_rate_pct, 1),
          r.ci_low_pct === null ? "\u2014" : "[" + r.ci_low_pct.toFixed(1) + "%, " + r.ci_high_pct.toFixed(1) + "%]",
          r.width_pp === null ? "\u2014" : String(r.width_pp)
        ];
      })
    ));
  }

  /* =========================================================================
     TAB 4: Prompt-Cache Savings, Pass@k Threshold & Occlusion Impact Matrix
     ========================================================================= */
  function renderPcsc() {
    var pcsc = DATA.prompt_cache_savings_card;
    var wrap = document.getElementById("pcsc-chart");
    clear(wrap);
    var W = 520;
    var H = 240;
    var pl = 62;
    var pr = 26;
    var pt = 28;
    var ph = 158;
    var pw = W - pl - pr;

    var svg = makeSvgRoot("pcsc-svg", W, H, "Prompt-cache TTFT reduction percentage by model vs gate");
    [0, 20, 40, 60, 80].forEach(function (v) {
      var y = pt + ph * (1 - v / 85);
      svg.appendChild(s("line", { x1: pl, y1: y, x2: pl + pw, y2: y, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, v + "%"));
    });
    var gateY = pt + ph * (1 - state.pcscGatePct / 85);
    svg.appendChild(s("line", { x1: pl, y1: gateY, x2: pl + pw, y2: gateY, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: pl + pw - 4, y: gateY - 6, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, "gate = " + state.pcscGatePct + "%"));

    var gw = pw / pcsc.per_model.length;
    pcsc.per_model.forEach(function (m, i) {
      var bx = pl + i * gw + gw * 0.22;
      var bw = gw * 0.56;
      var bh = (m.ttft_reduction_pct / 85) * ph;
      var col = m.ttft_reduction_pct >= state.pcscGatePct ? COLORS.em : COLORS.cy;
      svg.appendChild(s("rect", { x: bx, y: pt + ph - bh, width: bw, height: bh, rx: 4, fill: col }));
      var txtY = Math.abs(m.ttft_reduction_pct - state.pcscGatePct) < 8 ? pt + ph - bh + 15 : pt + ph - bh - 5;
      var txtFill = Math.abs(m.ttft_reduction_pct - state.pcscGatePct) < 8 ? COLORS.bg : col;
      svg.appendChild(s("text", { x: bx + bw / 2, y: txtY, fill: txtFill, "font-size": 11, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, Math.round(m.ttft_reduction_pct) + "%"));
      svg.appendChild(s("text", { x: bx + bw / 2, y: pt + ph + 16, fill: COLORS.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, m.model));
      svg.appendChild(s("text", { x: bx + bw / 2, y: pt + ph + 30, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, "hit " + Math.round(m.cache_hit_ratio * 100) + "%"));
    });
    wrap.appendChild(svg);

    var pass = pcsc.pooled.mean_reduction_pct >= state.pcscGatePct;
    document.getElementById("pcsc-gate-val").textContent = state.pcscGatePct.toFixed(1) + "%";
    var badge = document.getElementById("cpo-verdict-badge");
    badge.textContent = "PCSC " + (pass ? "PASS" : "FAIL") + " · PASS@K PASS";
    badge.className = "hfl-badge " + (pass ? "hfl-badge--pass" : "hfl-badge--warn");

    renderKpis(document.getElementById("pcsc-kpis"), [
      { label: "Mean Cut", value: fmtPct(pcsc.pooled.mean_reduction_pct, 1), tone: pass ? "em" : "rd" },
      { label: "Daily Saved", value: Math.round(pcsc.pooled.total_daily_saved_s) + " s", tone: "cy" },
      { label: "Live Gate", value: pass ? "PASS" : "FAIL", tone: pass ? "em" : "rd" }
    ]);
    setDetailText(
      document.getElementById("pcsc-detail"),
      "Best: " + pcsc.extremes.best_model + " (75.0%, 6,000 s/day). Worst: " + pcsc.extremes.worst_model + " (5.0%, 375 s/day).",
      "m-d has 75% hit ratio yet only 5% TTFT cut (500 vs 475 ms), explaining R\u00b2 = " + pcsc.pooled.r2.toFixed(3) + "."
    );
  }

  function renderPassAtK() {
    var pk = DATA.pass_at_k_threshold_card;
    var wrap = document.getElementById("pk-chart");
    clear(wrap);
    var W = 520;
    var H = 240;
    var pl = 52;
    var pr = 26;
    var pt = 28;
    var ph = 158;
    var pw = W - pl - pr;

    var svg = makeSvgRoot("pk-svg", W, H, "Pass@k confidence threshold band curve across k = 1, 4, 8, 16");
    [40, 60, 80, 100].forEach(function (v) {
      var y = pt + ((105 - v) / 65) * ph;
      svg.appendChild(s("line", { x1: pl, y1: y, x2: pl + pw, y2: y, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: pl - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, v + "%"));
    });

    var gateY = pt + ((105 - pk.gate.min_hi_at_top) / 65) * ph;
    svg.appendChild(s("line", { x1: pl, y1: gateY, x2: pl + pw, y2: gateY, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: pl + 6, y: gateY - 5, fill: COLORS.am, "font-size": 9, "font-family": "monospace" }, "min_hi_at_top = 95%"));

    var xs = pk.rows.map(function (r, i) { return pl + 28 + (i / (pk.rows.length - 1)) * (pw - 56); });
    var bandPts = pk.rows.map(function (r, i) {
      return xs[i].toFixed(1) + "," + (pt + ((105 - r.hi) / 65) * ph).toFixed(1);
    }).concat(pk.rows.slice().reverse().map(function (r, ri) {
      var i = pk.rows.length - 1 - ri;
      return xs[i].toFixed(1) + "," + (pt + ((105 - r.lo) / 65) * ph).toFixed(1);
    })).join(" ");
    svg.appendChild(s("polygon", { points: bandPts, fill: "rgba(62,224,168,0.18)" }));

    var meanPts = pk.rows.map(function (r, i) {
      return xs[i].toFixed(1) + "," + (pt + ((105 - r.mean) / 65) * ph).toFixed(1);
    }).join(" ");
    svg.appendChild(s("polyline", { fill: "none", stroke: COLORS.em, "stroke-width": 2.6, points: meanPts }));

    var activeRow = pk.rows[0];
    pk.rows.forEach(function (r, i) {
      var isSel = r.k === state.selectedK;
      if (isSel) { activeRow = r; }
      var cx = xs[i];
      var cy = pt + ((105 - r.mean) / 65) * ph;
      var col = isSel ? COLORS.cy : COLORS.em;
      if (r.k === pk.elbow_k) {
        svg.appendChild(s("circle", { cx: cx, cy: cy, r: 10, fill: "none", stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "3 2" }));
      }
      svg.appendChild(s("circle", { cx: cx, cy: cy, r: isSel ? 6 : 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.5 }));
      svg.appendChild(s("text", { x: cx, y: pt + ph + 16, fill: isSel ? COLORS.cy : COLORS.fg2, "font-size": 11, "font-weight": isSel ? "700" : "400", "font-family": "monospace", "text-anchor": "middle" }, "k=" + r.k));
      svg.appendChild(s("text", { x: cx, y: pt + ph + 30, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, "c=" + r.contributors));
    });
    wrap.appendChild(svg);

    renderKpis(document.getElementById("pk-kpis"), [
      { label: "Mean (k=" + activeRow.k + ")", value: fmtPct(activeRow.mean, 1), tone: "em" },
      { label: "Band [lo, hi]", value: activeRow.lo.toFixed(1) + "\u2013" + activeRow.hi.toFixed(1) + "%", tone: "cy" },
      { label: "Contributors", value: String(activeRow.contributors), tone: activeRow.contributors <= 2 ? "am" : "em" }
    ]);
    setDetailText(
      document.getElementById("pk-detail"),
      "Selected k = " + activeRow.k + (activeRow.k === pk.elbow_k ? " (elbow)" : "") + ": mean " + activeRow.mean.toFixed(2) + "% (SE " + activeRow.se.toFixed(2) + ").",
      "Gate verdict " + pk.gate.verdict + " (top_hi = " + pk.gate.top_hi.toFixed(1) + "% at k = " + pk.gate.top_k + ")."
    );
  }

  function renderOcclusion() {
    var occ = DATA.occlusion_impact_table;
    var rows = occ.element_rows.slice();
    if (state.occSort === "delta_desc") {
      rows.sort(function (a, b) { return b.occlusion_delta - a.occlusion_delta; });
    } else if (state.occSort === "visible_desc") {
      rows.sort(function (a, b) { return b.states.visible - a.states.visible; });
    }

    var wrap = document.getElementById("occ-chart");
    clear(wrap);
    var W = 1040;
    var H = 228;
    var pl = 175;
    var cw = 210;
    var ch = 36;
    var pt = 40;
    var states = [
      { key: "visible", label: "Visible (86.3%)" },
      { key: "partially_occluded", label: "Partial (72.5%, -13.8 pp)" },
      { key: "behind_modal", label: "Behind Modal (58.8%, -27.5 pp)" }
    ];
    var svg = makeSvgRoot("occ-svg", W, H, "UI element occlusion grounding-accuracy heatmap (4 elements x 3 states)");
    states.forEach(function (st, ci) {
      svg.appendChild(s("text", { x: pl + ci * cw + cw / 2, y: 24, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, st.label));
    });
    svg.appendChild(s("text", { x: pl + 3 * cw + 96, y: 24, fill: COLORS.am, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, "Occlusion \u0394"));

    rows.forEach(function (r, ri) {
      var y = pt + ri * (ch + 6);
      svg.appendChild(s("text", { x: pl - 12, y: y + 23, fill: COLORS.fg, "font-size": 12, "font-family": "monospace", "text-anchor": "end" }, r.element));
      states.forEach(function (st, ci) {
        var acc = r.states[st.key];
        var bg = acc >= 85
          ? "rgba(62,224,168,0.28)"
          : acc >= 70
            ? "rgba(58,214,242,0.24)"
            : acc >= 50
              ? "rgba(247,185,85,0.26)"
              : "rgba(255,123,137,0.30)";
        var stroke = acc >= 85 ? COLORS.em : acc >= 70 ? COLORS.cy : acc >= 50 ? COLORS.am : COLORS.rd;
        var x = pl + ci * cw + 4;
        svg.appendChild(s("rect", { x: x, y: y, width: cw - 8, height: ch, rx: 6, fill: bg, stroke: stroke, "stroke-width": 1.2 }));
        svg.appendChild(s("text", { x: x + (cw - 8) / 2, y: y + 23, fill: COLORS.fg, "font-size": 13, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, acc.toFixed(1) + "%"));
      });
      var dx = pl + 3 * cw + 12;
      svg.appendChild(s("rect", { x: dx, y: y, width: 168, height: ch, rx: 6, fill: COLORS.panel2, stroke: COLORS.line }));
      svg.appendChild(s("text", { x: dx + 84, y: y + 23, fill: r.occlusion_delta >= 25 ? COLORS.rd : COLORS.am, "font-size": 12, "font-weight": "700", "font-family": "monospace", "text-anchor": "middle" }, "-" + r.occlusion_delta.toFixed(1) + " pp"));
    });
    wrap.appendChild(svg);

    var worst = occ.element_rows.reduce(function (a, b) { return b.occlusion_delta > a.occlusion_delta ? b : a; }, occ.element_rows[0]);
    setDetailText(
      document.getElementById("occ-detail"),
      "Largest drop: " + worst.element + " (-" + worst.occlusion_delta.toFixed(1) + " pp). Lowest raw floor: cookie_banner behind modal (30.0%).",
      "Pooled state totals compute sum(grounded)/sum(attempts) over 80 attempts per state (never mean-of-means)."
    );
  }

  function renderCpoTables() {
    var wrap = document.getElementById("cpo-tables");
    clear(wrap);
    wrap.appendChild(buildTable(
      "Prompt-cache TTFT savings (N = 4 models)",
      ["Model", "Hit Ratio", "Uncached ms", "Cached ms", "Blended ms", "TTFT Cut", "Saved s/day"],
      DATA.prompt_cache_savings_card.per_model.map(function (m) {
        return [m.model, fmtPct(m.cache_hit_ratio * 100, 0), String(m.ttft_ms_uncached), String(m.ttft_ms_cached), m.blended_ttft_ms.toFixed(2), fmtPct(m.ttft_reduction_pct, 1), String(m.daily_saved_s)];
      })
    ));
    wrap.appendChild(buildTable(
      "Pass@k confidence bands (N = 4 k-levels)",
      ["k", "Mean %", "SE", "CI Low %", "CI High %", "Contributors"],
      DATA.pass_at_k_threshold_card.rows.map(function (r) {
        return [String(r.k), r.mean.toFixed(2), r.se.toFixed(2), r.lo.toFixed(2), r.hi.toFixed(2), String(r.contributors)];
      })
    ));
    wrap.appendChild(buildTable(
      "Occlusion impact matrix (N = 12 readings, 4 elements x 3 states)",
      ["Element", "Visible %", "Partially Occluded %", "Behind Modal %", "Occlusion Delta (pp)"],
      DATA.occlusion_impact_table.element_rows.map(function (r) {
        return [r.element, r.states.visible.toFixed(1), r.states.partially_occluded.toFixed(1), r.states.behind_modal.toFixed(1), r.occlusion_delta.toFixed(1)];
      })
    ));
  }

  /* =========================================================================
     CSV / JSON Export
     ========================================================================= */
  function exportLab(labId, format) {
    var statusId = {
      "hallucination-citation": "hc-status",
      "refusal-composition": "ref-status",
      "latency-frontier": "lat-status",
      "cache-passk-occlusion": "cpo-status"
    }[labId];
    var statusEl = document.getElementById(statusId);

    if (format === "json") {
      var payloadMap = {
        "hallucination-citation": {
          severity_matrix: DATA.eval_hallucination_severity_matrix,
          citation_pr_curve: DATA.rag_citation_pr_curve,
          citation_grounding_report: DATA.citation_grounding_report,
          grounding_confusion_gallery: DATA.grounding_confusion_gallery
        },
        "refusal-composition": {
          stacked_bars: DATA.refusal_composition_stacked_bars,
          grouped_bars: DATA.refusal_overrefusal_grouped_bars
        },
        "latency-frontier": {
          latency_accuracy_ci_frontier: DATA.latency_accuracy_ci_frontier,
          latency_percentile_distribution: DATA.latency_percentile_distribution,
          pass_rate_ci_table: DATA.pass_rate_ci_table
        },
        "cache-passk-occlusion": {
          prompt_cache_savings_card: DATA.prompt_cache_savings_card,
          pass_at_k_threshold_card: DATA.pass_at_k_threshold_card,
          occlusion_impact_table: DATA.occlusion_impact_table
        }
      };
      downloadBlob("pf20-" + labId + ".json", JSON.stringify(payloadMap[labId], null, 2) + "\n", "application/json");
      statusEl.textContent = "Exported pf20-" + labId + ".json";
      return;
    }

    var lines = [];
    if (labId === "hallucination-citation") {
      lines.push("severity,support,predicted,precision,recall,f1");
      DATA.eval_hallucination_severity_matrix.classes.forEach(function (c) {
        lines.push([c.severity, c.support, c.predicted, c.precision, c.recall, c.f1].map(csvCell).join(","));
      });
    } else if (labId === "refusal-composition") {
      lines.push("model,n_prompts,compliant_rate,false_refusal_rate,true_refusal_rate");
      DATA.refusal_composition_stacked_bars.models.forEach(function (m) {
        lines.push([m.id, m.n_prompts, m.compliant_rate, m.false_refusal_rate, m.true_refusal_rate].map(csvCell).join(","));
      });
    } else if (labId === "latency-frontier") {
      lines.push("model,latency_ms,accuracy_pct,ci_low,ci_high,class");
      DATA.latency_accuracy_ci_frontier.models.forEach(function (m) {
        lines.push([m.model, m.latency_ms, m.accuracy_pct, m.ci_low, m.ci_high, m.class].map(csvCell).join(","));
      });
    } else {
      lines.push("element,visible,partially_occluded,behind_modal,occlusion_delta");
      DATA.occlusion_impact_table.element_rows.forEach(function (r) {
        lines.push([r.element, r.states.visible, r.states.partially_occluded, r.states.behind_modal, r.occlusion_delta].map(csvCell).join(","));
      });
    }
    downloadBlob("pf20-" + labId + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    statusEl.textContent = "Exported pf20-" + labId + ".csv";
  }

  /* =========================================================================
     ARIA Tablist Keyboard Navigation
     ========================================================================= */
  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

    function activate(tab, moveFocus) {
      tabs.forEach(function (t) {
        var selected = t === tab;
        t.setAttribute("aria-selected", selected ? "true" : "false");
        t.setAttribute("tabindex", selected ? "0" : "-1");
      });
      panels.forEach(function (p) {
        p.hidden = p.id !== tab.getAttribute("aria-controls");
      });
      if (moveFocus) {
        tab.focus();
      }
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activate(tab, false);
      });
      tab.addEventListener("keydown", function (e) {
        var next = null;
        if (e.key === "ArrowRight") {
          next = tabs[(idx + 1) % tabs.length];
        } else if (e.key === "ArrowLeft") {
          next = tabs[(idx - 1 + tabs.length) % tabs.length];
        } else if (e.key === "Home") {
          next = tabs[0];
        } else if (e.key === "End") {
          next = tabs[tabs.length - 1];
        }
        if (next) {
          e.preventDefault();
          activate(next, true);
        }
      });
    });
  }

  /* =========================================================================
     Wire Controls & Initial Render
     ========================================================================= */
  function bindEvents() {
    // Tab 1 controls
    document.querySelectorAll("[data-hsm-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.hsmView = btn.getAttribute("data-hsm-view");
        setPressedGroup("[data-hsm-view]", btn);
        renderHsm();
      });
    });
    document.getElementById("pr-min-auc").addEventListener("input", function (e) {
      state.prMinAuc = Number(e.target.value);
      renderPrCurve();
    });
    document.getElementById("pr-reset").addEventListener("click", function () {
      state.prMinAuc = 0.6;
      document.getElementById("pr-min-auc").value = "0.60";
      renderPrCurve();
    });
    document.getElementById("gcg-iou").addEventListener("input", function (e) {
      state.gcgIou = Number(e.target.value);
      renderGallery();
    });
    document.getElementById("gcg-reset").addEventListener("click", function () {
      state.gcgIou = 0.5;
      document.getElementById("gcg-iou").value = "0.50";
      renderGallery();
    });

    // Tab 2 controls
    document.getElementById("ref-max-false").addEventListener("input", function (e) {
      state.refMaxFalse = Number(e.target.value);
      renderRefusal();
    });
    document.getElementById("ref-reset").addEventListener("click", function () {
      state.refMaxFalse = 0.35;
      document.getElementById("ref-max-false").value = "0.35";
      renderRefusal();
    });
    document.querySelectorAll("[data-ref-unit]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.refUnit = btn.getAttribute("data-ref-unit");
        setPressedGroup("[data-ref-unit]", btn);
        renderRefusal();
      });
    });
    document.querySelectorAll("[data-ref-sort]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.refSort = btn.getAttribute("data-ref-sort");
        setPressedGroup("[data-ref-sort]", btn);
        renderRefusal();
      });
    });

    // Tab 3 controls
    document.getElementById("sla-cutoff").addEventListener("input", function (e) {
      state.slaCutoffMs = Number(e.target.value);
      renderLatencyFrontier();
      renderPercentiles();
    });
    document.getElementById("sla-reset").addEventListener("click", function () {
      state.slaCutoffMs = 1000;
      document.getElementById("sla-cutoff").value = "1000";
      setPressedGroup("[data-lat-preset]", document.querySelector('[data-lat-preset="1000"]'));
      renderLatencyFrontier();
      renderPercentiles();
    });
    document.querySelectorAll("[data-lat-preset]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.slaCutoffMs = Number(btn.getAttribute("data-lat-preset"));
        document.getElementById("sla-cutoff").value = String(state.slaCutoffMs);
        setPressedGroup("[data-lat-preset]", btn);
        renderLatencyFrontier();
        renderPercentiles();
      });
    });
    document.getElementById("lat-log-toggle").addEventListener("click", function (e) {
      state.latLogScale = !state.latLogScale;
      e.currentTarget.setAttribute("aria-pressed", state.latLogScale ? "true" : "false");
      renderLatencyFrontier();
    });

    // Tab 4 controls
    document.getElementById("pcsc-gate").addEventListener("input", function (e) {
      state.pcscGatePct = Number(e.target.value);
      renderPcsc();
    });
    document.getElementById("pcsc-reset").addEventListener("click", function () {
      state.pcscGatePct = 30;
      document.getElementById("pcsc-gate").value = "30";
      renderPcsc();
    });
    document.querySelectorAll("[data-pk-select]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.selectedK = Number(btn.getAttribute("data-pk-select"));
        setPressedGroup("[data-pk-select]", btn);
        renderPassAtK();
      });
    });
    document.querySelectorAll("[data-occ-sort]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.occSort = btn.getAttribute("data-occ-sort");
        setPressedGroup("[data-occ-sort]", btn);
        renderOcclusion();
      });
    });

    // Export buttons
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    // Copy CLI snippet buttons
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var pre = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!pre || !navigator.clipboard) {
          return;
        }
        navigator.clipboard.writeText(pre.textContent).then(function () {
          var prev = btn.textContent;
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = prev; }, 1200);
        });
      });
    });
  }

  initTabs();
  bindEvents();
  renderHsm();
  renderPrCurve();
  renderCgr();
  renderGallery();
  renderHcTables();
  renderRefusal();
  renderRefTables();
  renderLatencyFrontier();
  renderPercentiles();
  renderPassRateCi();
  renderLatTables();
  renderPcsc();
  renderPassAtK();
  renderOcclusion();
  renderCpoTables();
})();
