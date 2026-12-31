/* ===========================================================================
   grounding-overlay-lab.js — Zero-CDN interactive inline-SVG workbenches
   for site/grounding-overlay-lab.html (PF-21 / W47-2).

   Strict textContent-only DOM construction: no raw HTML injection sinks
   and no inline event handlers.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.GROUNDING_OVERLAY_LAB_DATA;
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

  var PHASE_COLORS = {
    screenshot: COLORS.cy,
    plan: COLORS.pu,
    action: COLORS.em,
    wait: COLORS.am
  };

  var state = {
    iouCutoff: 0.50,
    bboxMode: "compare",
    bboxFrame: "frm-001",
    layers: { gt: true, predA: true, predB: true, labels: true },
    calRes: "all",
    snapGatePct: 75,
    offsetBudgetPx: 12,
    rfView: "remaining",
    balView: "counts",
    taxSort: "total_desc",
    ebVp: "all",
    ebSort: "priority",
    vqaVp: "all",
    vqaMetric: "media",
    diffThresh: 0.050,
    latView: "stacked",
    latPhase: "all"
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
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function fmtPct(v, digits) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) {
      return "\u2014";
    }
    return Number(v).toFixed(digits === undefined ? 1 : digits) + "%";
  }

  function fmtNum(v, digits) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) {
      return "\u2014";
    }
    return Number(v).toFixed(digits === undefined ? 2 : digits);
  }

  function makeSvg(w, h, idBase, titleText, descText) {
    var svg = s("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "gol-svg",
      role: "img",
      "aria-labelledby": idBase + "-t " + idBase + "-d"
    });
    svg.appendChild(s("title", { id: idBase + "-t" }, titleText));
    svg.appendChild(s("desc", { id: idBase + "-d" }, descText));
    return svg;
  }

  function makeKpi(label, val, tone) {
    return el("div", { className: "gol-kpi" }, [
      el("span", { className: "gol-kpi-label", text: label }),
      el("span", {
        className: "gol-kpi-val" + (tone ? " gol-kpi-val--" + tone : ""),
        text: val
      })
    ]);
  }

  function makeTable(title, headers, rows, numericCols) {
    var numSet = {};
    (numericCols || []).forEach(function (i) { numSet[i] = true; });
    var thead = el("thead", null, [
      el("tr", null, headers.map(function (h, idx) {
        return el("th", {
          scope: "col",
          className: numSet[idx] ? "gol-num" : null,
          text: h
        });
      }))
    ]);
    var tbody = el("tbody", null, rows.map(function (row) {
      return el("tr", null, row.map(function (cell, idx) {
        var obj = cell && typeof cell === "object" && !Array.isArray(cell);
        var txt = obj ? cell.text : String(cell === null || cell === undefined ? "\u2014" : cell);
        var cls = numSet[idx] ? "gol-num" : "";
        if (obj && cell.cls) {
          cls = (cls ? cls + " " : "") + cell.cls;
        }
        return el("td", { className: cls || null, text: txt });
      }));
    }));
    return el("div", null, [
      el("h4", { className: "gol-table-title", text: title }),
      el("table", { className: "gol-table" }, [thead, tbody])
    ]);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function csvEscape(val) {
    var str = String(val === null || val === undefined ? "" : val);
    if (/[",\n\r]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function downloadBlob(content, mime, filename) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function setPressedGroup(selector, matchFn) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.setAttribute("aria-pressed", matchFn(btn) ? "true" : "false");
    });
  }

  /* =========================================================================
     ARIA Tabs + Keyboard Navigation
     ========================================================================= */
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

  function activateTab(tab, focusIt) {
    var targetId = tab.getAttribute("aria-controls");
    tabs.forEach(function (t) {
      var active = t === tab;
      t.setAttribute("aria-selected", active ? "true" : "false");
      t.setAttribute("tabindex", active ? "0" : "-1");
    });
    panels.forEach(function (p) {
      if (p.id === targetId) {
        p.removeAttribute("hidden");
      } else {
        p.setAttribute("hidden", "");
      }
    });
    if (focusIt) {
      tab.focus();
    }
  }

  tabs.forEach(function (tab, idx) {
    tab.addEventListener("click", function () {
      activateTab(tab, false);
    });
    tab.addEventListener("keydown", function (e) {
      var nextIdx = idx;
      if (e.key === "ArrowRight") {
        nextIdx = (idx + 1) % tabs.length;
      } else if (e.key === "ArrowLeft") {
        nextIdx = (idx - 1 + tabs.length) % tabs.length;
      } else if (e.key === "Home") {
        nextIdx = 0;
      } else if (e.key === "End") {
        nextIdx = tabs.length - 1;
      } else {
        return;
      }
      e.preventDefault();
      activateTab(tabs[nextIdx], true);
    });
  });

  /* =========================================================================
     LAB 01: BBox Overlay Compare, IoU Error Histogram & Calibration
     ========================================================================= */
  function renderBboxOverlay() {
    var wrap = document.getElementById("bbox-chart");
    var kpis = document.getElementById("bbox-kpis");
    var detail = document.getElementById("bbox-detail");
    var badge = document.getElementById("bbox-verdict-badge");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var cutoff = state.iouCutoff;
    var isCompare = state.bboxMode === "compare";
    var geomSource = isCompare ? DATA.overlay_compare_geometry : DATA.overlay_preview_geometry;
    var frames = geomSource.frames;
    var frame = frames.filter(function (f) { return f.id === state.bboxFrame; })[0] || frames[0];

    // Recompute totals across all 3 frames at current cutoff
    var totalObjs = 0;
    var matchA = 0;
    var matchB = 0;
    var matchP = 0;
    frames.forEach(function (fr) {
      fr.objects.forEach(function (obj) {
        totalObjs += 1;
        if (isCompare) {
          if (obj.iou_a !== null && obj.iou_a >= cutoff) { matchA += 1; }
          if (obj.iou_b !== null && obj.iou_b >= cutoff) { matchB += 1; }
        } else {
          if (obj.iou !== null && obj.iou >= cutoff) { matchP += 1; }
        }
      });
    });

    // Render SVG sized cleanly to frame aspect ratio with readable labels
    var fw = frame.width;
    var fh = frame.height;
    var svg = makeSvg(
      fw,
      fh,
      "gol-bbox-svg",
      "Frame " + frame.id + " bounding-box overlay at IoU cutoff " + fmtNum(cutoff, 2),
      frame.objects.length + " objects on " + fw + "x" + fh + " canvas in " + state.bboxMode + " mode"
    );

    svg.appendChild(s("rect", { x: 0, y: 0, width: fw, height: fh, fill: "#0a0f18", stroke: COLORS.line2, "stroke-width": 1.5 }));

    // Faint coordinate grid
    var step = fw >= 500 ? 80 : 40;
    for (var gx = step; gx < fw; gx += step) {
      svg.appendChild(s("line", { x1: gx, y1: 0, x2: gx, y2: fh, stroke: "#182233", "stroke-width": 1 }));
    }
    for (var gy = step; gy < fh; gy += step) {
      svg.appendChild(s("line", { x1: 0, y1: gy, x2: fw, y2: gy, stroke: "#182233", "stroke-width": 1 }));
    }

    var strokeScale = fw >= 500 ? 2.4 : 1.8;
    var fontSize = fw >= 500 ? 15 : 10.5;
    var frameLines = [];

    frame.objects.forEach(function (obj) {
      var gt = obj.gt;
      if (state.layers.gt && gt) {
        svg.appendChild(s("rect", {
          x: gt[0], y: gt[1], width: gt[2], height: gt[3],
          fill: "rgba(58,214,242,0.10)",
          stroke: COLORS.cy,
          "stroke-width": strokeScale
        }));
      }

      if (isCompare) {
        var hitA = obj.iou_a !== null && obj.iou_a >= cutoff;
        var hitB = obj.iou_b !== null && obj.iou_b >= cutoff;
        if (state.layers.predA && obj.pred_a) {
          svg.appendChild(s("rect", {
            x: obj.pred_a[0], y: obj.pred_a[1], width: obj.pred_a[2], height: obj.pred_a[3],
            fill: hitA ? "rgba(247,185,85,0.08)" : "rgba(255,123,137,0.10)",
            stroke: hitA ? COLORS.am : COLORS.rd,
            "stroke-width": strokeScale,
            "stroke-dasharray": fw >= 500 ? "8 5" : "5 3"
          }));
        }
        if (state.layers.predB && obj.pred_b) {
          svg.appendChild(s("rect", {
            x: obj.pred_b[0], y: obj.pred_b[1], width: obj.pred_b[2], height: obj.pred_b[3],
            fill: hitB ? "rgba(183,148,255,0.10)" : "rgba(255,123,137,0.10)",
            stroke: hitB ? COLORS.pu : COLORS.rd,
            "stroke-width": strokeScale,
            "stroke-dasharray": fw >= 500 ? "3 4" : "2 3"
          }));
        }
        if (state.layers.labels && gt) {
          var ly = gt[1] < fontSize + 6 ? gt[1] + fontSize + 4 : gt[1] - 4;
          var labelStr = obj.label + "  A=" + (obj.iou_a === null ? "\u2014" : fmtNum(obj.iou_a, 2)) +
            "  B=" + (obj.iou_b === null ? "\u2014" : fmtNum(obj.iou_b, 2));
          svg.appendChild(s("text", {
            x: Math.max(4, Math.min(fw - 130, gt[0])),
            y: ly,
            fill: COLORS.fg,
            "font-size": fontSize,
            "font-family": "ui-monospace, monospace",
            "font-weight": "700"
          }, labelStr));
        }
        frameLines.push(
          obj.label + ": A=" + (obj.iou_a === null ? "no-pred" : fmtNum(obj.iou_a, 4) + (hitA ? " MATCH" : " MISS")) +
          " | B=" + (obj.iou_b === null ? "no-pred" : fmtNum(obj.iou_b, 4) + (hitB ? " MATCH" : " MISS"))
        );
      } else {
        var hitP = obj.iou !== null && obj.iou >= cutoff;
        if (state.layers.predA && obj.pred) {
          svg.appendChild(s("rect", {
            x: obj.pred[0], y: obj.pred[1], width: obj.pred[2], height: obj.pred[3],
            fill: hitP ? "rgba(62,224,168,0.10)" : "rgba(255,123,137,0.12)",
            stroke: hitP ? COLORS.em : COLORS.rd,
            "stroke-width": strokeScale,
            "stroke-dasharray": fw >= 500 ? "8 5" : "5 3"
          }));
        }
        if (state.layers.labels && gt) {
          var py = gt[1] < fontSize + 6 ? gt[1] + fontSize + 4 : gt[1] - 4;
          svg.appendChild(s("text", {
            x: Math.max(4, Math.min(fw - 110, gt[0])),
            y: py,
            fill: COLORS.fg,
            "font-size": fontSize,
            "font-family": "ui-monospace, monospace",
            "font-weight": "700"
          }, obj.label + " IoU=" + (obj.iou === null ? "\u2014" : fmtNum(obj.iou, 2))));
        }
        frameLines.push(
          obj.label + ": IoU=" + (obj.iou === null ? "no-pred" : fmtNum(obj.iou, 4) + (hitP ? " MATCH" : " MISS")) +
          (obj.score !== null ? " (score " + fmtNum(obj.score, 2) + ")" : "")
        );
      }
    });

    wrap.appendChild(svg);

    if (isCompare) {
      var cmpTotals = DATA.bbox_overlay_compare.totals;
      kpis.appendChild(makeKpi("Cutoff", "\u2265 " + fmtNum(cutoff, 2), "cy"));
      kpis.appendChild(makeKpi("Baseline A", matchA + "/" + totalObjs + " match", matchA >= 3 ? "am" : "rd"));
      kpis.appendChild(makeKpi("Candidate B", matchB + "/" + totalObjs + " match", matchB > matchA ? "em" : "pu"));
      kpis.appendChild(makeKpi("Mean \u0394 (B\u2212A)", "+" + fmtNum(cmpTotals.delta_mean, 3), "em"));
    } else {
      var prevTotals = DATA.bbox_overlay_preview.totals;
      kpis.appendChild(makeKpi("Cutoff", "\u2265 " + fmtNum(cutoff, 2), "cy"));
      kpis.appendChild(makeKpi("Matches", matchP + "/" + totalObjs, matchP >= 3 ? "em" : "rd"));
      kpis.appendChild(makeKpi("With Pred", prevTotals.n_with_pred + "/" + totalObjs, "pu"));
      kpis.appendChild(makeKpi("Mean IoU", fmtNum(prevTotals.mean_iou, 4), "am"));
    }

    detail.appendChild(el("strong", { text: frame.id + " (" + fw + "\u00d7" + fh + ") \u2014 " }));
    detail.appendChild(document.createTextNode(frameLines.join(" \u00b7 ")));

    if (badge) {
      var calFail = DATA.cua_iou_calibration_card.verdict === "FAIL";
      badge.textContent = (calFail ? "CAL FAIL" : "CAL PASS") + " \u00b7 " +
        (isCompare ? ("B " + matchB + "/" + totalObjs + " vs A " + matchA + "/" + totalObjs) : ("MATCH " + matchP + "/" + totalObjs));
      badge.className = "gol-badge " + (calFail ? "gol-badge--fail" : "gol-badge--pass");
    }
  }

  function renderIouHistogram() {
    var wrap = document.getElementById("iou-hist-chart");
    var kpis = document.getElementById("iou-hist-kpis");
    var detail = document.getElementById("iou-hist-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.iou_error_histogram;
    var bins = d.bins;
    var cutoff = state.iouCutoff;
    var W = 540;
    var H = 260;
    var pad = { l: 42, r: 18, t: 20, b: 42 };
    var cw = W - pad.l - pad.r;
    var ch = H - pad.t - pad.b;
    var maxC = Math.max.apply(null, bins.map(function (b) { return b.count; }).concat([1]));

    var passEst = 0;
    var straddled = false;
    bins.forEach(function (b) {
      if (b.lo >= cutoff - 1e-9) {
        passEst += b.count;
      } else if (b.hi > cutoff + 1e-9) {
        var frac = (b.hi - cutoff) / (b.hi - b.lo);
        passEst += b.count * frac;
        straddled = true;
      }
    });
    var passPct = (passEst / d.total) * 100;

    var svg = makeSvg(
      W, H, "gol-iou-hist",
      "IoU error histogram (N = " + d.n + ") with cutoff marker at " + fmtNum(cutoff, 2),
      "Mean IoU " + d.mean_iou + ", median " + d.median_iou + ", estimated " + fmtPct(passPct, 1) + " at or above cutoff"
    );

    // Y grid lines
    [0, 10, 20, 30].forEach(function (tick) {
      var y = pad.t + ch - (tick / Math.max(35, maxC)) * ch;
      svg.appendChild(s("line", { x1: pad.l, y1: y, x2: W - pad.r, y2: y, stroke: COLORS.line, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pad.l - 8, y: y + 4, fill: COLORS.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace", "text-anchor": "end" }, String(tick)));
    });

    var bw = cw / bins.length;
    var yMax = Math.max(35, maxC);
    bins.forEach(function (b, i) {
      var bh = (b.count / yMax) * ch;
      var x = pad.l + i * bw + 3;
      var y = pad.t + ch - bh;
      var above = b.lo >= cutoff - 1e-9;
      var partial = !above && b.hi > cutoff + 1e-9;
      var fill = above ? COLORS.em : (partial ? COLORS.am : COLORS.rd);
      if (b.count > 0) {
        svg.appendChild(s("rect", {
          x: x, y: y, width: bw - 6, height: bh, rx: 4, fill: fill, "fill-opacity": 0.88
        }));
        svg.appendChild(s("text", {
          x: x + (bw - 6) / 2, y: y - 5, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace", "text-anchor": "middle"
        }, String(b.count)));
      }
      if (i % 2 === 0 || i === bins.length - 1) {
        svg.appendChild(s("text", {
          x: pad.l + i * bw + bw / 2, y: H - pad.b + 16, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", "text-anchor": "middle"
        }, b.lo.toFixed(1)));
      }
    });

    // Axis label
    svg.appendChild(s("text", {
      x: pad.l + cw / 2, y: H - 8, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace", "text-anchor": "middle"
    }, "IoU bin lower bound (0.0 .. 1.0)"));

    // Cutoff vertical marker
    var tx = pad.l + cutoff * cw;
    svg.appendChild(s("line", {
      x1: tx, y1: pad.t - 4, x2: tx, y2: pad.t + ch + 2,
      stroke: COLORS.am, "stroke-width": 2.4, "stroke-dasharray": "5 4"
    }));
    svg.appendChild(s("text", {
      x: Math.min(W - pad.r - 4, Math.max(pad.l + 4, tx)),
      y: pad.t - 7,
      fill: COLORS.am, "font-size": 10.5, "font-family": "ui-monospace, monospace", "font-weight": "700",
      "text-anchor": cutoff > 0.78 ? "end" : (cutoff < 0.22 ? "start" : "middle")
    }, "cutoff " + fmtNum(cutoff, 2)));

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Sample N", String(d.n), "cy"));
    kpis.appendChild(makeKpi("Mean / Med", fmtNum(d.mean_iou, 3), "fg"));
    kpis.appendChild(makeKpi("\u2265 " + fmtNum(cutoff, 2), fmtPct(passPct, 1), passPct >= 50 ? "em" : "rd"));
    kpis.appendChild(makeKpi("Fixture \u22650.75", fmtPct(d.pct_ge_0_75, 1), "pu"));

    detail.appendChild(el("strong", { text: "Cutoff estimate: " }));
    detail.appendChild(document.createTextNode(
      fmtNum(passEst, straddled ? 1 : 0) + " / " + d.total + " pairs (" + fmtPct(passPct, 1) + ") \u2265 " + fmtNum(cutoff, 2) +
      (straddled ? " (straddled 0.1 bin linearly interpolated; exact at 0.10 ticks)." : " (exact discrete bin boundary).")
    ));
  }

  function renderCalibration() {
    var wrap = document.getElementById("cal-chart");
    var detail = document.getElementById("cal-detail");
    clear(wrap);
    clear(detail);

    var d = DATA.cua_iou_calibration_card;
    var rows = d.resolutions.filter(function (r) {
      return state.calRes === "all" || r.resolution === state.calRes;
    });
    var W = 900;
    var H = rows.length === 1 ? 210 : 220;
    var gap = 22;
    var cardW = (W - gap * (rows.length - 1)) / rows.length;
    var svg = makeSvg(
      W, H, "gol-cal-svg",
      "CUA IoU calibration histograms across " + rows.length + " resolution(s)",
      "Overall verdict " + d.verdict + ", " + d.census.misses + " misses out of " + d.census.samples + " samples"
    );

    var cutoff = state.iouCutoff;
    rows.forEach(function (r, idx) {
      var ox = idx * (cardW + gap);
      var innerL = ox + 16;
      var innerW = cardW - 32;
      var plotT = 50;
      var plotH = 112;
      var borderCol = r.within_ceiling ? COLORS.line2 : COLORS.rd;

      svg.appendChild(s("rect", {
        x: ox + 1, y: 1, width: cardW - 2, height: H - 2, rx: 10,
        fill: COLORS.panel, stroke: borderCol, "stroke-width": r.within_ceiling ? 1.2 : 1.8
      }));
      svg.appendChild(s("text", {
        x: innerL, y: 24, fill: COLORS.fg, "font-size": 13, "font-family": "ui-monospace, monospace", "font-weight": "700"
      }, r.resolution + "  (" + (r.within_ceiling ? "PASS" : "FAIL") + ")"));
      svg.appendChild(s("text", {
        x: innerL, y: 40, fill: r.within_ceiling ? COLORS.em : COLORS.rd, "font-size": 10.5, "font-family": "ui-monospace, monospace"
      }, "mean " + fmtNum(r.mean_iou, 3) + " \u00b7 miss " + r.misses + "/" + r.samples + " (" + fmtPct(r.miss_rate * 100, 0) + ")"));

      var maxH = Math.max.apply(null, r.histogram.concat([2]));
      var bw = innerW / r.histogram.length;
      r.histogram.forEach(function (cnt, bi) {
        var bh = (cnt / maxH) * plotH;
        var bx = innerL + bi * bw + 2;
        var by = plotT + plotH - bh;
        var above = (bi * 0.1) >= cutoff - 1e-9;
        if (cnt > 0) {
          svg.appendChild(s("rect", {
            x: bx, y: by, width: Math.max(4, bw - 4), height: bh, rx: 3,
            fill: above ? COLORS.em : COLORS.rd, "fill-opacity": 0.9
          }));
          svg.appendChild(s("text", {
            x: bx + Math.max(4, bw - 4) / 2, y: by - 4, fill: COLORS.fg2, "font-size": 9.5,
            "font-family": "ui-monospace, monospace", "text-anchor": "middle"
          }, String(cnt)));
        }
        svg.appendChild(s("line", {
          x1: innerL + bi * bw, y1: plotT + plotH, x2: innerL + (bi + 1) * bw, y2: plotT + plotH,
          stroke: COLORS.line2, "stroke-width": 1
        }));
      });

      var tx = innerL + cutoff * innerW;
      svg.appendChild(s("line", {
        x1: tx, y1: plotT - 2, x2: tx, y2: plotT + plotH + 4,
        stroke: COLORS.am, "stroke-width": 1.8, "stroke-dasharray": "4 3"
      }));
      svg.appendChild(s("text", {
        x: innerL, y: H - 20, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace"
      }, "peak " + r.peak_bucket));
      svg.appendChild(s("text", {
        x: ox + cardW - 16, y: H - 20, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", "text-anchor": "end"
      }, "0.0 \u2192 1.0"));
    });

    wrap.appendChild(svg);

    detail.appendChild(el("strong", { text: "Resolution diagnosis: " }));
    detail.appendChild(document.createTextNode(
      "Overall verdict " + d.verdict + " (" + d.census.misses + "/" + d.census.samples + " misses). " +
      "Portrait 480\u00d7640 accounts for 4/5 (80.0%) of all calibration misses."
    ));
  }

  function renderBboxTables() {
    var box = document.getElementById("bbox-tables");
    clear(box);

    var cmpRows = [];
    DATA.overlay_compare_geometry.frames.forEach(function (fr) {
      fr.objects.forEach(function (obj) {
        var delta = (obj.iou_a !== null && obj.iou_b !== null) ? (obj.iou_b - obj.iou_a) : null;
        cmpRows.push([
          fr.id, obj.label,
          obj.iou_a === null ? "no pred" : fmtNum(obj.iou_a, 4),
          obj.iou_b === null ? "no pred" : fmtNum(obj.iou_b, 4),
          delta === null ? "\u2014" : ((delta >= 0 ? "+" : "") + fmtNum(delta, 4)),
          fr.verdict
        ]);
      });
    });
    box.appendChild(makeTable(
      "BBox Overlay Compare (N = 6 objects, 3 frames)",
      ["Frame", "Label", "IoU A (base)", "IoU B (cand)", "\u0394 (B\u2212A)", "Frame Verdict"],
      cmpRows, [2, 3, 4]
    ));

    var prevRows = DATA.bbox_overlay_preview.frames.map(function (fr) {
      return [fr.id, fr.width + "\u00d7" + fr.height, fr.n_objects, fmtNum(fr.mean_iou, 4), fr.matches];
    });
    box.appendChild(makeTable(
      "BBox Overlay Preview Summary (N = 3 frames)",
      ["Frame", "Size", "Objects", "Mean IoU", "Matches"],
      prevRows, [2, 3, 4]
    ));

    var histRows = DATA.iou_error_histogram.bins.map(function (b) {
      return ["[" + b.lo.toFixed(1) + ", " + b.hi.toFixed(1) + ")", b.count, fmtPct((b.count / DATA.iou_error_histogram.total) * 100, 1)];
    });
    box.appendChild(makeTable(
      "IoU Error Histogram (N = 120 synthetic pairs)",
      ["IoU Bin", "Count", "Share %"],
      histRows, [1, 2]
    ));

    var calRows = DATA.cua_iou_calibration_card.resolutions.map(function (r) {
      return [
        r.resolution, r.samples, fmtNum(r.mean_iou, 3), r.misses, fmtPct(r.miss_rate * 100, 1), r.peak_bucket,
        { text: r.within_ceiling ? "PASS" : "FAIL", cls: r.within_ceiling ? "gol-cell-pass" : "gol-cell-fail" }
      ];
    });
    box.appendChild(makeTable(
      "CUA IoU Calibration by Resolution (N = 12 samples)",
      ["Resolution", "N", "Mean IoU", "Misses", "Miss Rate", "Peak Bucket", "Ceiling"],
      calRows, [1, 2, 3, 4]
    ));
  }

  /* =========================================================================
     LAB 02: Drag-Dropzone Accuracy & CUA Retry-Funnel
     ========================================================================= */
  function renderDropzone() {
    var wrap = document.getElementById("dd-chart");
    var kpis = document.getElementById("dd-kpis");
    var detail = document.getElementById("dd-detail");
    var badge = document.getElementById("dd-verdict-badge");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.drag_dropzone_accuracy;
    var zones = d.zones;
    var minSnap = state.snapGatePct / 100;
    var maxOff = state.offsetBudgetPx;
    var allPass = true;
    var failReasons = [];

    zones.forEach(function (z) {
      var pz = d.per_zone[z];
      if (pz.mean_offset > maxOff) {
        allPass = false;
        failReasons.push(z + " offset " + fmtNum(pz.mean_offset, 1) + " > " + fmtNum(maxOff, 1));
      }
      if (pz.snap_rate < minSnap - 1e-9) {
        allPass = false;
        failReasons.push(z + " snap " + fmtPct(pz.snap_rate * 100, 0) + " < " + state.snapGatePct + "%");
      }
    });

    var W = 540;
    var H = 250;
    var svg = makeSvg(
      W, H, "gol-dd-svg",
      "Drag-dropzone accuracy by zone against live offset and snap gates",
      "Verdict " + (allPass ? "PASS" : "FAIL") + " across archive and inbox zones"
    );

    // Left panel: Mean Offset (px), Right panel: Snap Rate (%)
    var panelW = 240;
    var panelsCfg = [
      { x: 16, title: "Mean Chebyshev Offset (px)", maxVal: 26, gate: maxOff, unit: "px", get: function (pz) { return pz.mean_offset; }, bad: function (v) { return v > maxOff; } },
      { x: 284, title: "Dropzone Snap Rate (%)", maxVal: 100, gate: state.snapGatePct, unit: "%", get: function (pz) { return pz.snap_rate * 100; }, bad: function (v) { return v < state.snapGatePct - 1e-9; } }
    ];

    panelsCfg.forEach(function (pc) {
      var pT = 44;
      var pH = 152;
      svg.appendChild(s("rect", { x: pc.x, y: 8, width: panelW, height: H - 16, rx: 10, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pc.x + 12, y: 28, fill: COLORS.fg, "font-size": 11.5, "font-family": "ui-monospace, monospace", "font-weight": "700" }, pc.title));

      zones.forEach(function (z, zi) {
        var pz = d.per_zone[z];
        var val = pc.get(pz);
        var fail = pc.bad(val);
        var bw = 64;
        var bx = pc.x + 42 + zi * 94;
        var bh = Math.max(4, (Math.min(val, pc.maxVal) / pc.maxVal) * pH);
        var by = pT + pH - bh;
        svg.appendChild(s("rect", {
          x: bx, y: by, width: bw, height: bh, rx: 6,
          fill: fail ? COLORS.rd : COLORS.em, "fill-opacity": 0.9
        }));
        svg.appendChild(s("text", {
          x: bx + bw / 2, y: by - 6, fill: fail ? COLORS.rd : COLORS.em,
          "font-size": 11, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "middle"
        }, pc.unit === "%" ? fmtPct(val, 0) : (fmtNum(val, 1) + " px")));
        svg.appendChild(s("text", {
          x: bx + bw / 2, y: pT + pH + 18, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace", "text-anchor": "middle"
        }, z));
      });

      var gy = pT + pH - (Math.min(pc.gate, pc.maxVal) / pc.maxVal) * pH;
      svg.appendChild(s("line", {
        x1: pc.x + 18, y1: gy, x2: pc.x + panelW - 14, y2: gy,
        stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 4"
      }));
      svg.appendChild(s("text", {
        x: pc.x + panelW - 16, y: Math.max(pT + 10, gy - 5), fill: COLORS.am,
        "font-size": 9.5, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "end"
      }, "gate " + (pc.unit === "%" ? pc.gate + "%" : pc.gate + "px")));
    });

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Live Verdict", allPass ? "PASS" : "FAIL", allPass ? "em" : "rd"));
    kpis.appendChild(makeKpi("Drags Total", String(d.overall.drags), "cy"));
    kpis.appendChild(makeKpi("Overall Offset", fmtNum(d.overall.mean_offset, 1) + " px", "am"));
    kpis.appendChild(makeKpi("Overall Snap", fmtPct(d.overall.snap_rate * 100, 0), d.overall.snap_rate >= minSnap ? "em" : "rd"));

    detail.appendChild(el("strong", { text: allPass ? "All zones within budget. " : "Gate violations: " }));
    detail.appendChild(document.createTextNode(
      allPass ? "Both archive and inbox meet the live snap and offset thresholds." : failReasons.join("; ") + "."
    ));

    if (badge) {
      badge.textContent = allPass ? "DROPZONE PASS (LIVE)" : "DROPZONE FAIL";
      badge.className = "gol-badge " + (allPass ? "gol-badge--pass" : "gol-badge--fail");
    }
  }

  function renderRetryFunnel() {
    var wrap = document.getElementById("rf-chart");
    var kpis = document.getElementById("rf-kpis");
    var detail = document.getElementById("rf-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.cua_retry_funnel;
    var isRemaining = state.rfView === "remaining";
    var items = isRemaining
      ? d.stages.map(function (st) {
          return {
            label: st.stage.replace(/_/g, " "),
            count: st.count,
            pct: st.pct,
            color: st.stage === "failed" ? COLORS.rd : (st.stage === "issued" ? COLORS.cy : COLORS.pu)
          };
        })
      : [
          { label: "resolved try_1", count: d.counts.try_1, pct: (d.counts.try_1 / d.n) * 100, color: COLORS.em },
          { label: "resolved try_2", count: d.counts.try_2, pct: (d.counts.try_2 / d.n) * 100, color: COLORS.cy },
          { label: "resolved try_3", count: d.counts.try_3, pct: (d.counts.try_3 / d.n) * 100, color: COLORS.am },
          { label: "terminal fail", count: d.counts.fail, pct: (d.counts.fail / d.n) * 100, color: COLORS.rd }
        ];

    var W = 540;
    var H = 250;
    var rowH = 38;
    var startY = 30;
    var barAreaW = 300;
    var barX = 140;
    var svg = makeSvg(
      W, H, "gol-rf-svg",
      "CUA retry funnel (" + state.rfView + ") over N = " + d.n + " tasks",
      "try_1=" + d.counts.try_1 + ", try_2=" + d.counts.try_2 + ", try_3=" + d.counts.try_3 + ", fail=" + d.counts.fail
    );

    items.forEach(function (it, i) {
      var y = startY + i * rowH;
      var w = Math.max(8, (it.count / d.n) * barAreaW);
      var bx = isRemaining ? barX + (barAreaW - w) / 2 : barX;
      svg.appendChild(s("text", {
        x: barX - 12, y: y + 19, fill: COLORS.fg2, "font-size": 11.5,
        "font-family": "ui-monospace, monospace", "text-anchor": "end"
      }, it.label));
      svg.appendChild(s("rect", {
        x: barX, y: y + 3, width: barAreaW, height: 24, rx: 6, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1
      }));
      svg.appendChild(s("rect", {
        x: bx, y: y + 3, width: w, height: 24, rx: 6, fill: it.color, "fill-opacity": 0.9
      }));
      svg.appendChild(s("text", {
        x: barX + barAreaW + 10, y: y + 19, fill: COLORS.fg, "font-size": 11,
        "font-family": "ui-monospace, monospace", "font-weight": "700"
      }, it.count + " (" + fmtPct(it.pct, 1) + ")"));
    });

    wrap.appendChild(svg);

    var resolved = d.counts.try_1 + d.counts.try_2 + d.counts.try_3;
    kpis.appendChild(makeKpi("Issued N", String(d.n), "cy"));
    kpis.appendChild(makeKpi("1st-Try OK", fmtPct((d.counts.try_1 / d.n) * 100, 1), "em"));
    kpis.appendChild(makeKpi("By Try 3", resolved + "/" + d.n, "pu"));
    kpis.appendChild(makeKpi("Failed", d.counts.fail + " (" + fmtPct((d.counts.fail / d.n) * 100, 1) + ")", "rd"));

    detail.appendChild(el("strong", { text: "Retry recovery lift: " }));
    detail.appendChild(document.createTextNode(
      "Retries 2 and 3 recover " + (d.counts.try_2 + d.counts.try_3) + " additional tasks (+41.7 pp), lifting completion from 50.0% to " +
      fmtPct((resolved / d.n) * 100, 1) + "."
    ));
  }

  function renderDropzoneTables() {
    var box = document.getElementById("dd-tables");
    clear(box);

    var dd = DATA.drag_dropzone_accuracy;
    box.appendChild(makeTable(
      "Dropzone Zone Census (N = 10 drags)",
      ["Zone", "Records", "Drags", "Offset Sum", "Mean Offset (px)", "Snaps", "Snap Rate", "Default Budget"],
      dd.zones.map(function (z) {
        var pz = dd.per_zone[z];
        return [
          z, pz.records, pz.drags, pz.offset_sum, fmtNum(pz.mean_offset, 1), pz.snaps, fmtPct(pz.snap_rate * 100, 1),
          { text: pz.within_budget ? "PASS" : "FAIL", cls: pz.within_budget ? "gol-cell-pass" : "gol-cell-fail" }
        ];
      }),
      [1, 2, 3, 4, 5, 6]
    ));

    box.appendChild(makeTable(
      "Dropzone Per-Record Detail (from report.md, N = 4 records)",
      ["Record", "Source", "Zone", "Drags", "Mean Offset (px)", "Snaps"],
      DATA.dropzone_records.records.map(function (r) {
        return [r.record_id, r.source, r.zone, r.drags, fmtNum(r.mean_offset, 3), r.snaps];
      }),
      [3, 4, 5]
    ));

    box.appendChild(makeTable(
      "CUA Retry-Funnel Stages (N = 24 tasks)",
      ["Stage", "Count", "Share %"],
      DATA.cua_retry_funnel.stages.map(function (st) {
        return [st.stage, st.count, fmtPct(st.pct, 1)];
      }),
      [1, 2]
    ));
  }

  /* =========================================================================
     LAB 03: Grounding Balance, Error-Bucket Digest & Tool-Call Taxonomy
     ========================================================================= */
  function renderBalance() {
    var wrap = document.getElementById("bal-chart");
    var kpis = document.getElementById("bal-kpis");
    var detail = document.getElementById("bal-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.grounding_balance_card;
    var types = d.per_type.map(function (t) { return t.element_type; });
    var W = 540;
    var H = 250;
    var svg;

    if (state.balView === "ratio") {
      svg = makeSvg(
        W, H, "gol-bal-svg",
        "Element-type imbalance ratio across categories",
        "Overall imbalance " + d.overall_imbalance + "x; link ratio is null due to zero shopping samples"
      );
      var rowH = 44;
      var maxR = 3.0;
      d.per_type.forEach(function (t, i) {
        var y = 34 + i * rowH;
        svg.appendChild(s("text", { x: 108, y: y + 20, fill: COLORS.fg2, "font-size": 12, "font-family": "ui-monospace, monospace", "text-anchor": "end" }, t.element_type));
        svg.appendChild(s("rect", { x: 120, y: y + 3, width: 290, height: 26, rx: 6, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
        if (t.balance_ratio === null) {
          svg.appendChild(s("text", { x: 132, y: y + 20, fill: COLORS.rd, "font-size": 11, "font-family": "ui-monospace, monospace", "font-weight": "700" }, "null (0 in " + t.worst_category + ")"));
        } else {
          var bw = (t.balance_ratio / maxR) * 290;
          var col = t.balance_ratio >= 2.0 ? COLORS.rd : (t.balance_ratio >= 1.6 ? COLORS.am : COLORS.em);
          svg.appendChild(s("rect", { x: 120, y: y + 3, width: bw, height: 26, rx: 6, fill: col, "fill-opacity": 0.9 }));
          svg.appendChild(s("text", { x: 420, y: y + 20, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace", "font-weight": "700" }, fmtNum(t.balance_ratio, 2) + "\u00d7 (" + t.worst_category + ")"));
        }
      });
    } else {
      svg = makeSvg(
        W, H, "gol-bal-svg",
        "Grounding benchmark balance heatmap (" + state.balView + ")",
        d.totals.samples + " samples across " + d.totals.categories + " categories and " + d.totals.element_types + " element types"
      );
      var colW = 100;
      var cellH = 48;
      var ox = 112;
      var oy = 46;
      types.forEach(function (et, ti) {
        svg.appendChild(s("text", {
          x: ox + ti * colW + colW / 2, y: oy - 12, fill: COLORS.fg2,
          "font-size": 11.5, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "middle"
        }, et));
      });
      d.per_category.forEach(function (cat, ci) {
        var cy = oy + ci * (cellH + 8);
        svg.appendChild(s("text", {
          x: ox - 12, y: cy + cellH / 2 + 4, fill: COLORS.fg,
          "font-size": 12, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "end"
        }, cat.app_category));
        types.forEach(function (et, ti) {
          var cx = ox + ti * colW;
          var present = Object.prototype.hasOwnProperty.call(cat.cells, et);
          var raw = present ? cat.cells[et] : null;
          var isZeroOrMissing = raw === null || raw === 0;
          var intensity = isZeroOrMissing ? 0 : Math.max(0.18, Math.min(0.92, raw / 125));
          var fill = isZeroOrMissing ? "rgba(255,123,137,0.12)" : ("rgba(58,214,242," + intensity.toFixed(2) + ")");
          svg.appendChild(s("rect", {
            x: cx + 3, y: cy, width: colW - 6, height: cellH, rx: 7,
            fill: fill, stroke: isZeroOrMissing ? COLORS.rd : COLORS.line2, "stroke-width": 1.2,
            "stroke-dasharray": raw === null ? "4 3" : null
          }));
          var label = raw === null ? "missing" : (state.balView === "share" ? fmtPct((raw / cat.total) * 100, 1) : String(raw));
          svg.appendChild(s("text", {
            x: cx + colW / 2, y: cy + cellH / 2 + 4,
            fill: isZeroOrMissing ? COLORS.rd : COLORS.fg,
            "font-size": 12, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "middle"
          }, label));
        });
      });
      svg.appendChild(s("text", {
        x: ox, y: H - 14, fill: COLORS.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace"
      }, "Dashed cells = absent key in fixture; 0 = explicit zero count."));
    }

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Samples N", String(d.totals.samples), "cy"));
    kpis.appendChild(makeKpi("Coverage", fmtPct(d.totals.coverage_pct, 1), "am"));
    kpis.appendChild(makeKpi("Cells", d.totals.cells + "/12", "pu"));
    kpis.appendChild(makeKpi("Max Imbal.", fmtNum(d.overall_imbalance, 2) + "\u00d7", "rd"));

    detail.appendChild(el("strong", { text: "Coverage gap: " }));
    detail.appendChild(document.createTextNode(
      "Buttons account for 49.4% (285/577) of samples while checkboxes hold only 7.3% (42/577) and links are missing in shopping (0) and travel (absent)."
    ));
  }

  function renderTaxonomy() {
    var wrap = document.getElementById("tax-chart");
    var kpis = document.getElementById("tax-kpis");
    var detail = document.getElementById("tax-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.error_taxonomy_matrix;
    var rows = d.matrix.slice().sort(function (a, b) {
      if (state.taxSort === "rec_asc") {
        return a.recovery_rate_pct - b.recovery_rate_pct || b.total - a.total;
      }
      return b.total - a.total || a.recovery_rate_pct - b.recovery_rate_pct;
    });

    var W = 540;
    var H = 250;
    var barX = 150;
    var barW = 260;
    var rowH = 38;
    var svg = makeSvg(
      W, H, "gol-tax-svg",
      "Tool-call error taxonomy stacked outcomes across 5 categories",
      "Overall recovery " + d.summary.overall_recovery_pct + "% over " + d.summary.total_records + " records"
    );

    rows.forEach(function (r, i) {
      var y = 30 + i * rowH;
      var recW = (r.counts.recovered / r.total) * barW;
      var escW = (r.counts.escalated / r.total) * barW;
      var failW = (r.counts.failed / r.total) * barW;
      svg.appendChild(s("text", { x: barX - 10, y: y + 19, fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace", "text-anchor": "end" }, r.category));
      var cur = barX;
      if (recW > 0) {
        svg.appendChild(s("rect", { x: cur, y: y + 4, width: recW, height: 22, fill: COLORS.em }));
        cur += recW;
      }
      if (escW > 0) {
        svg.appendChild(s("rect", { x: cur, y: y + 4, width: escW, height: 22, fill: COLORS.am }));
        cur += escW;
      }
      if (failW > 0) {
        svg.appendChild(s("rect", { x: cur, y: y + 4, width: failW, height: 22, fill: COLORS.rd }));
      }
      svg.appendChild(s("rect", { x: barX, y: y + 4, width: barW, height: 22, fill: "none", stroke: COLORS.line2, "stroke-width": 1 }));
      svg.appendChild(s("text", {
        x: barX + barW + 10, y: y + 19, fill: r.recovery_rate_pct === 0 ? COLORS.rd : COLORS.fg,
        "font-size": 10.5, "font-family": "ui-monospace, monospace", "font-weight": "700"
      }, fmtPct(r.recovery_rate_pct, 1) + " (n=" + r.total + ")"));
    });

    // Inline legend
    var lx = barX;
    [["recovered", COLORS.em], ["escalated", COLORS.am], ["failed", COLORS.rd]].forEach(function (pair) {
      svg.appendChild(s("rect", { x: lx, y: H - 20, width: 12, height: 10, rx: 2, fill: pair[1] }));
      svg.appendChild(s("text", { x: lx + 17, y: H - 11, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, pair[0]));
      lx += 98;
    });

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Records N", String(d.summary.total_records), "cy"));
    kpis.appendChild(makeKpi("Tools", String(d.census.tools), "pu"));
    kpis.appendChild(makeKpi("Recovery", fmtPct(d.summary.overall_recovery_pct, 1), "em"));
    kpis.appendChild(makeKpi("Worst Cat", d.summary.worst_category, "rd"));

    detail.appendChild(el("strong", { text: "Recovery gap: " }));
    detail.appendChild(document.createTextNode(
      "malformed_args recovers 4/4 (100.0%) via retry, whereas permission_denied recovers 0/4 (0.0%) and requires policy/grant escalation."
    ));
  }

  function renderErrorBuckets() {
    var wrap = document.getElementById("eb-chart");
    var detail = document.getElementById("eb-detail");
    clear(wrap);
    clear(detail);

    var d = DATA.grounding_error_bucket_digest;
    var rows = d.rows.filter(function (r) {
      return state.ebVp === "all" || r.viewport === state.ebVp;
    }).slice().sort(function (a, b) {
      return b[state.ebSort] - a[state.ebSort] || a.rank - b.rank;
    });

    var W = 900;
    var rowH = 34;
    var H = Math.max(120, 48 + rows.length * rowH);
    var metricKey = state.ebSort;
    var maxVal = Math.max.apply(null, rows.map(function (r) { return r[metricKey]; }).concat([1]));
    var barX = 210;
    var barW = 280;

    var svg = makeSvg(
      W, H, "gol-eb-svg",
      "Grounding error-bucket digest filtered by " + state.ebVp + " and sorted by " + state.ebSort,
      rows.length + " buckets covering " + d.census.total_retries + " total retries"
    );

    rows.forEach(function (r, i) {
      var y = 26 + i * rowH;
      var col = r.viewport === "mobile" ? COLORS.rd : (r.viewport === "tablet" ? COLORS.am : COLORS.cy);
      var w = (r[metricKey] / maxVal) * barW;
      svg.appendChild(s("text", { x: barX - 10, y: y + 17, fill: COLORS.fg, "font-size": 11.5, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "end" }, "#" + r.rank + " " + r.error_kind + " [" + r.viewport + "]"));
      svg.appendChild(s("rect", { x: barX, y: y + 3, width: barW, height: 20, rx: 5, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
      svg.appendChild(s("rect", { x: barX, y: y + 3, width: w, height: 20, rx: 5, fill: col, "fill-opacity": 0.9 }));
      svg.appendChild(s("text", { x: barX + barW + 10, y: y + 17, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" },
        "pri=" + r.priority + " \u00b7 ret=" + r.retries + " \u00b7 avg=" + fmtNum(r.mean_retry, 1) + " \u00b7 " + r.fix_hint
      ));
    });

    wrap.appendChild(svg);

    var top = rows[0];
    if (top) {
      detail.appendChild(el("strong", { text: "Top fix hint (#" + top.rank + " " + top.error_kind + " / " + top.viewport + "): " }));
      detail.appendChild(document.createTextNode(
        top.fix_hint + " (" + top.tasks + " task(s), " + top.retries + " retries, tasks: " + top.task_ids.join(", ") + ")."
      ));
    }
  }

  function renderBalanceTables() {
    var box = document.getElementById("bt-tables");
    clear(box);

    var bal = DATA.grounding_balance_card;
    var types = bal.per_type.map(function (t) { return t.element_type; });
    box.appendChild(makeTable(
      "Grounding Dataset Balance Matrix (N = 577 samples)",
      ["Category"].concat(types).concat(["Total", "Share %"]),
      bal.per_category.map(function (c) {
        return [c.app_category].concat(types.map(function (t) {
          return Object.prototype.hasOwnProperty.call(c.cells, t) ? c.cells[t] : "missing";
        })).concat([c.total, fmtPct(c.share_pct, 1)]);
      }),
      [1, 2, 3, 4, 5, 6]
    ));

    box.appendChild(makeTable(
      "Grounding Error-Bucket Digest (N = 10 tasks, 8 buckets, 23 retries)",
      ["Rank", "Error Kind", "Viewport", "Tasks", "Retries", "Mean Retry", "Priority", "Fix Hint"],
      DATA.grounding_error_bucket_digest.rows.map(function (r) {
        return [r.rank, r.error_kind, r.viewport, r.tasks, r.retries, fmtNum(r.mean_retry, 1), r.priority, r.fix_hint];
      }),
      [0, 3, 4, 5, 6]
    ));

    box.appendChild(makeTable(
      "Tool-Call Error Taxonomy Matrix (N = 21 records, 9 tools)",
      ["Category", "Recovered", "Escalated", "Failed", "Total", "Recovery %"],
      DATA.error_taxonomy_matrix.matrix.map(function (m) {
        return [m.category, m.counts.recovered, m.counts.escalated, m.counts.failed, m.total, fmtPct(m.recovery_rate_pct, 1)];
      }),
      [1, 2, 3, 4, 5]
    ));
  }

  /* =========================================================================
     LAB 04: Visual-QA w377, Screenshot-Diff Alerts & Step-Latency Phases
     ========================================================================= */
  function renderVisualQa() {
    var wrap = document.getElementById("vqa-chart");
    var kpis = document.getElementById("vqa-kpis");
    var detail = document.getElementById("vqa-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.visual_qa_w377;
    var entries = Object.keys(d.summary.per_page).sort().map(function (k) {
      var parts = k.split(":");
      return { key: k, vp: parts[0], page: parts[1].replace("case-studies/", "cs/"), stats: d.summary.per_page[k] };
    }).filter(function (item) {
      return state.vqaVp === "all" || item.vp === state.vqaVp;
    });

    var W = 1020;
    var rowH = 28;
    var H = 50 + entries.length * rowH;
    var labelW = 490;
    var barW = 280;
    var maxScroll = 18;
    var svg = makeSvg(
      W, H, "gol-vqa-svg",
      "Visual-QA w377 audit matrix across " + entries.length + " page-viewports",
      "Console errors 0, contrast 0, overflow 0, media decode errors " + d.summary.totals.media
    );

    entries.forEach(function (item, i) {
      var y = 24 + i * rowH;
      var st = item.stats;
      svg.appendChild(s("text", {
        x: labelW - 10, y: y + 16, fill: COLORS.fg2, "font-size": 10.5,
        "font-family": "ui-monospace, monospace", "text-anchor": "end"
      }, item.vp + ":" + item.page));

      if (state.vqaMetric === "media") {
        var hasErr = st.media > 0;
        svg.appendChild(s("rect", {
          x: labelW, y: y + 3, width: hasErr ? 240 : 120, height: 18, rx: 4,
          fill: hasErr ? COLORS.rd : COLORS.em, "fill-opacity": 0.9
        }));
        svg.appendChild(s("text", {
          x: labelW + (hasErr ? 250 : 130), y: y + 16,
          fill: hasErr ? COLORS.rd : COLORS.em, "font-size": 10.5, "font-family": "ui-monospace, monospace", "font-weight": "700"
        }, hasErr ? ("media err=" + st.media + " (video code 3)") : "clean (0 console/contrast/overflow/media)"));
      } else {
        var w = Math.max(4, (st.scrollable_info / maxScroll) * barW);
        svg.appendChild(s("rect", { x: labelW, y: y + 3, width: barW, height: 18, rx: 4, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
        svg.appendChild(s("rect", { x: labelW, y: y + 3, width: w, height: 18, rx: 4, fill: st.scrollable_info > 0 ? COLORS.am : COLORS.em }));
        svg.appendChild(s("text", { x: labelW + barW + 10, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, st.scrollable_info + " scrollable container(s)"));
      }
    });

    wrap.appendChild(svg);

    var tot = d.summary.totals;
    kpis.appendChild(makeKpi("Audits N", String(Object.keys(d.summary.per_page).length), "cy"));
    kpis.appendChild(makeKpi("Console Errs", String(tot.console_errors), "em"));
    kpis.appendChild(makeKpi("Contrast / Ovf", tot.contrast + " / " + tot.page_overflow, "em"));
    kpis.appendChild(makeKpi("Media Errs", String(tot.media), tot.media > 0 ? "rd" : "em"));

    detail.appendChild(el("strong", { text: "Audit status (SITE-AUDIT): " }));
    detail.appendChild(document.createTextNode(
      "clean=" + d.summary.clean + ". Zero console, contrast, overflow, or request failures across all 14 page-viewports; all 7 findings are HTML5 video error code 3 in headless capture."
    ));
  }

  function renderScreenshotDiff() {
    var wrap = document.getElementById("diff-chart");
    var kpis = document.getElementById("diff-kpis");
    var detail = document.getElementById("diff-detail");
    var badge = document.getElementById("vl-verdict-badge");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var meta = DATA.screenshot_diff_region_card;
    var geom = DATA.screenshot_diff_regions;
    var thresh = state.diffThresh;
    var alerts = geom.regions.filter(function (r) { return r.ratio >= thresh - 1e-9; });

    var W = 540;
    var H = 310;
    var scale = 0.45;
    var ox = 90;
    var oy = 22;
    var svg = makeSvg(
      W, H, "gol-diff-svg",
      "800x600 screenshot-diff region map at alert cutoff " + fmtNum(thresh, 3),
      alerts.length + " of " + geom.regions.length + " regions exceed threshold"
    );

    svg.appendChild(s("rect", {
      x: ox, y: oy, width: geom.canvas_w * scale, height: geom.canvas_h * scale,
      fill: "#0a0f18", stroke: COLORS.line2, "stroke-width": 1.5
    }));

    geom.regions.forEach(function (r) {
      var isAlert = r.ratio >= thresh - 1e-9;
      var rx = ox + r.x * scale;
      var ry = oy + r.y * scale;
      var rw = r.w * scale;
      var rh = r.h * scale;
      svg.appendChild(s("rect", {
        x: rx, y: ry, width: rw, height: rh,
        fill: isAlert ? "rgba(255,123,137,0.28)" : (r.changed_px > 0 ? "rgba(247,185,85,0.16)" : "rgba(62,224,168,0.10)"),
        stroke: isAlert ? COLORS.rd : (r.changed_px > 0 ? COLORS.am : COLORS.em),
        "stroke-width": isAlert ? 2.2 : 1.2
      }));
      var labelText = r.id + " (" + fmtNum(r.ratio, 3) + ")";
      var isNarrowRight = r.id === "r5-widget";
      var isSmallTop = r.id === "r2-nav";
      svg.appendChild(s("text", {
        x: isSmallTop ? (rx + rw + 8) : (isNarrowRight ? (rx - 8) : (rx + rw / 2)),
        y: ry + rh / 2 + 3.5,
        fill: COLORS.fg,
        "font-size": 9.5,
        "font-family": "ui-monospace, monospace",
        "font-weight": "700",
        "text-anchor": isSmallTop ? "start" : (isNarrowRight ? "end" : "middle")
      }, labelText));
    });

    svg.appendChild(s("text", {
      x: W / 2, y: H - 4, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", "text-anchor": "middle"
    }, "800\u00d7600 canvas (scaled 0.45\u00d7) \u00b7 total changed 21,309 / 480,000 px"));

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Cutoff", fmtNum(thresh, 3), "cy"));
    kpis.appendChild(makeKpi("Alerts", alerts.length + "/" + geom.regions.length, alerts.length > 0 ? "rd" : "em"));
    kpis.appendChild(makeKpi("Changed px", "21,309", "am"));
    kpis.appendChild(makeKpi("Max Ratio", fmtNum(meta.census.max_ratio, 3), "rd"));

    detail.appendChild(el("strong", { text: alerts.length > 0 ? "Firing alerts: " : "All regions clear: " }));
    detail.appendChild(document.createTextNode(
      alerts.length > 0
        ? alerts.map(function (a) { return a.id + " (" + fmtNum(a.ratio, 4) + ")"; }).join(", ")
        : "Zero regions meet or exceed " + fmtNum(thresh, 3) + "."
    ));

    if (badge) {
      badge.textContent = "W377 7 MEDIA \u00b7 DIFF " + (alerts.length > 0 ? ("FAIL (" + alerts.length + ")") : "PASS");
      badge.className = "gol-badge " + (alerts.length > 0 ? "gol-badge--fail" : "gol-badge--pass");
    }
  }

  function renderStepLatency() {
    var wrap = document.getElementById("lat-chart");
    var kpis = document.getElementById("lat-kpis");
    var detail = document.getElementById("lat-detail");
    clear(wrap);
    clear(kpis);
    clear(detail);

    var d = DATA.step_latency_svg;
    var phases = ["screenshot", "plan", "action", "wait"];
    var W = 540;
    var H = 290;
    var svg = makeSvg(
      W, H, "gol-lat-svg",
      "Step-latency phase breakdown (" + state.latView + ", grand total " + d.grand_total_ms + " ms)",
      "Peak step " + d.max_step.step_id + " at " + d.max_step.total_ms + " ms"
    );

    var barX = 112;
    var barW = 310;
    if (state.latView === "totals") {
      phases.forEach(function (ph, i) {
        var val = d.phase_totals[ph];
        var y = 44 + i * 48;
        var dim = state.latPhase !== "all" && state.latPhase !== ph;
        var w = (val / d.grand_total_ms) * barW;
        svg.appendChild(s("text", { x: barX - 10, y: y + 20, fill: COLORS.fg2, "font-size": 11.5, "font-family": "ui-monospace, monospace", "text-anchor": "end" }, ph));
        svg.appendChild(s("rect", { x: barX, y: y + 4, width: barW, height: 24, rx: 6, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
        svg.appendChild(s("rect", { x: barX, y: y + 4, width: w, height: 24, rx: 6, fill: PHASE_COLORS[ph], "fill-opacity": dim ? 0.22 : 0.92 }));
        svg.appendChild(s("text", { x: barX + barW + 10, y: y + 20, fill: COLORS.fg, "font-size": 10.5, "font-family": "ui-monospace, monospace", "font-weight": "700" }, val + " ms (" + fmtPct((val / d.grand_total_ms) * 100, 1) + ")"));
      });
    } else {
      var isShare = state.latView === "share";
      var maxStepMs = d.max_step.total_ms || 1;
      d.steps.forEach(function (st, i) {
        var y = 24 + i * 36;
        svg.appendChild(s("text", { x: barX - 10, y: y + 18, fill: COLORS.fg2, "font-size": 11.5, "font-family": "ui-monospace, monospace", "font-weight": "700", "text-anchor": "end" }, st.step_id));
        svg.appendChild(s("rect", { x: barX, y: y + 3, width: barW, height: 20, rx: 5, fill: COLORS.panel, stroke: COLORS.line, "stroke-width": 1 }));
        if (st.total_ms > 0) {
          var cur = barX;
          phases.forEach(function (ph) {
            var pv = st[ph];
            if (pv <= 0) { return; }
            var segW = isShare ? (pv / st.total_ms) * barW : (pv / maxStepMs) * barW;
            var dim = state.latPhase !== "all" && state.latPhase !== ph;
            svg.appendChild(s("rect", { x: cur, y: y + 3, width: segW, height: 20, fill: PHASE_COLORS[ph], "fill-opacity": dim ? 0.2 : 0.92 }));
            cur += segW;
          });
        }
        svg.appendChild(s("text", { x: barX + barW + 10, y: y + 18, fill: st.total_ms === 0 ? COLORS.fg3 : COLORS.fg, "font-size": 10.5, "font-family": "ui-monospace, monospace" },
          st.total_ms === 0 ? "0 ms (sentinel)" : (st.total_ms + " ms")
        ));
      });
    }

    var lx = 68;
    phases.forEach(function (ph) {
      svg.appendChild(s("rect", { x: lx, y: H - 22, width: 12, height: 10, rx: 2, fill: PHASE_COLORS[ph] }));
      svg.appendChild(s("text", { x: lx + 17, y: H - 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, ph));
      lx += 108;
    });

    wrap.appendChild(svg);

    kpis.appendChild(makeKpi("Total ms", String(d.grand_total_ms), "cy"));
    kpis.appendChild(makeKpi("Peak Step", d.max_step.step_id + " (" + d.max_step.total_ms + ")", "am"));
    kpis.appendChild(makeKpi("Action", fmtPct((d.phase_totals.action / d.grand_total_ms) * 100, 1), "em"));
    kpis.appendChild(makeKpi("Wait", fmtPct((d.phase_totals.wait / d.grand_total_ms) * 100, 1), "am"));

    detail.appendChild(el("strong", { text: "Bottleneck note: " }));
    detail.appendChild(document.createTextNode(
      "action (" + d.phase_totals.action + " ms) + wait (" + d.phase_totals.wait + " ms) consume 72.8% of total latency; s6 is an explicit 0 ms sentinel row."
    ));
  }

  function renderVisualLatencyTables() {
    var box = document.getElementById("vl-tables");
    clear(box);

    var vqa = DATA.visual_qa_w377.summary.per_page;
    box.appendChild(makeTable(
      "Visual-QA w377 Site Audit (N = 14 page-viewports)",
      ["Target", "Console", "Contrast", "Overflow", "Req Fail", "Media Err", "Scrollable"],
      Object.keys(vqa).sort().map(function (k) {
        var r = vqa[k];
        return [
          k, r.console_errors, r.contrast, r.page_overflow ? "YES" : "no", r.request_failures,
          { text: String(r.media), cls: r.media > 0 ? "gol-cell-fail" : "gol-cell-pass" },
          r.scrollable_info
        ];
      }),
      [1, 2, 4, 5, 6]
    ));

    box.appendChild(makeTable(
      "Screenshot-Diff Regions (800\u00d7600, N = 5 regions)",
      ["Region ID", "Bounds (x,y w\u00d7h)", "Changed px", "Ratio", "Default Alert (0.05)"],
      DATA.screenshot_diff_regions.regions.map(function (r) {
        return [
          r.id, r.x + "," + r.y + " " + r.w + "x" + r.h, r.changed_px, fmtNum(r.ratio, 4),
          { text: r.alert_default ? "ALERT" : "ok", cls: r.alert_default ? "gol-cell-fail" : "gol-cell-pass" }
        ];
      }),
      [2, 3]
    ));

    box.appendChild(makeTable(
      "Step-Latency Breakdown (N = 6 steps, 3,140 ms total)",
      ["Step", "screenshot (ms)", "plan (ms)", "action (ms)", "wait (ms)", "Total (ms)"],
      DATA.step_latency_svg.steps.map(function (st) {
        return [st.step_id, st.screenshot, st.plan, st.action, st.wait, st.total_ms];
      }),
      [1, 2, 3, 4, 5]
    ));
  }

  /* =========================================================================
     CSV / JSON Export & Copy CLI Helpers
     ========================================================================= */
  function buildExport(lab, fmt) {
    if (lab === "bbox-iou") {
      if (fmt === "json") {
        return JSON.stringify({
          cutoff: state.iouCutoff,
          bbox_overlay_compare: DATA.bbox_overlay_compare,
          bbox_overlay_preview: DATA.bbox_overlay_preview,
          iou_error_histogram: DATA.iou_error_histogram,
          cua_iou_calibration_card: DATA.cua_iou_calibration_card
        }, null, 2);
      }
      var rows1 = [["frame", "label", "iou_a", "iou_b", "match_a_at_cutoff", "match_b_at_cutoff"].join(",")];
      DATA.overlay_compare_geometry.frames.forEach(function (fr) {
        fr.objects.forEach(function (o) {
          rows1.push([
            fr.id, o.label,
            o.iou_a === null ? "" : o.iou_a,
            o.iou_b === null ? "" : o.iou_b,
            o.iou_a !== null && o.iou_a >= state.iouCutoff,
            o.iou_b !== null && o.iou_b >= state.iouCutoff
          ].map(csvEscape).join(","));
        });
      });
      return rows1.join("\n") + "\n";
    }
    if (lab === "dropzone-retry") {
      if (fmt === "json") {
        return JSON.stringify({
          snap_gate_pct: state.snapGatePct,
          offset_budget_px: state.offsetBudgetPx,
          drag_dropzone_accuracy: DATA.drag_dropzone_accuracy,
          cua_retry_funnel: DATA.cua_retry_funnel
        }, null, 2);
      }
      var rows2 = [["section", "name", "count_or_drags", "metric_a", "metric_b"].join(",")];
      DATA.drag_dropzone_accuracy.zones.forEach(function (z) {
        var pz = DATA.drag_dropzone_accuracy.per_zone[z];
        rows2.push(["dropzone", z, pz.drags, pz.mean_offset, pz.snap_rate].map(csvEscape).join(","));
      });
      DATA.cua_retry_funnel.stages.forEach(function (st) {
        rows2.push(["retry_funnel", st.stage, st.count, st.pct, ""].map(csvEscape).join(","));
      });
      return rows2.join("\n") + "\n";
    }
    if (lab === "balance-taxonomy") {
      if (fmt === "json") {
        return JSON.stringify({
          grounding_balance_card: DATA.grounding_balance_card,
          grounding_error_bucket_digest: DATA.grounding_error_bucket_digest,
          error_taxonomy_matrix: DATA.error_taxonomy_matrix
        }, null, 2);
      }
      var rows3 = [["rank", "error_kind", "viewport", "tasks", "retries", "mean_retry", "priority", "fix_hint"].join(",")];
      DATA.grounding_error_bucket_digest.rows.forEach(function (r) {
        rows3.push([r.rank, r.error_kind, r.viewport, r.tasks, r.retries, r.mean_retry, r.priority, r.fix_hint].map(csvEscape).join(","));
      });
      return rows3.join("\n") + "\n";
    }
    if (fmt === "json") {
      return JSON.stringify({
        diff_threshold: state.diffThresh,
        visual_qa_w377_summary: DATA.visual_qa_w377.summary,
        screenshot_diff_region_card: DATA.screenshot_diff_region_card,
        step_latency_svg: DATA.step_latency_svg
      }, null, 2);
    }
    var rows4 = [["step_id", "screenshot_ms", "plan_ms", "action_ms", "wait_ms", "total_ms"].join(",")];
    DATA.step_latency_svg.steps.forEach(function (st) {
      rows4.push([st.step_id, st.screenshot, st.plan, st.action, st.wait, st.total_ms].map(csvEscape).join(","));
    });
    return rows4.join("\n") + "\n";
  }

  var STATUS_BY_LAB = {
    "bbox-iou": "bbox-status",
    "dropzone-retry": "dd-status",
    "balance-taxonomy": "bt-status",
    "visual-latency": "vl-status"
  };

  document.querySelectorAll("[data-export]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var fmt = btn.getAttribute("data-export");
      var lab = btn.getAttribute("data-lab");
      var content = buildExport(lab, fmt);
      var ext = fmt === "json" ? "json" : "csv";
      var mime = fmt === "json" ? "application/json" : "text/csv";
      downloadBlob(content, mime, "grounding-overlay-lab-" + lab + "." + ext);
      setStatus(STATUS_BY_LAB[lab], "Exported " + ext.toUpperCase() + " (" + content.length + " bytes).");
    });
  });

  document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.getElementById(btn.getAttribute("data-copy-target"));
      if (!target) { return; }
      var txt = target.textContent || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () {
          btn.textContent = "Copied!";
          setTimeout(function () { btn.textContent = "Copy commands"; }, 1400);
        }, function () {
          btn.textContent = "Select & copy";
        });
      } else {
        btn.textContent = "Select & copy";
      }
    });
  });

  /* =========================================================================
     Wire Interactive Controls
     ========================================================================= */
  var iouSlider = document.getElementById("iou-cutoff");
  var iouVal = document.getElementById("iou-cutoff-val");
  function syncIou() {
    iouVal.textContent = fmtNum(state.iouCutoff, 2);
    renderBboxOverlay();
    renderIouHistogram();
    renderCalibration();
  }
  iouSlider.addEventListener("input", function () {
    state.iouCutoff = Number(iouSlider.value);
    syncIou();
  });
  document.getElementById("iou-reset").addEventListener("click", function () {
    state.iouCutoff = 0.50;
    iouSlider.value = "0.50";
    syncIou();
  });

  document.querySelectorAll("[data-bbox-mode]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.bboxMode = btn.getAttribute("data-bbox-mode");
      setPressedGroup("[data-bbox-mode]", function (b) { return b === btn; });
      renderBboxOverlay();
    });
  });

  document.querySelectorAll("[data-bbox-frame]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.bboxFrame = btn.getAttribute("data-bbox-frame");
      setPressedGroup("[data-bbox-frame]", function (b) { return b === btn; });
      renderBboxOverlay();
    });
  });

  document.querySelectorAll("[data-bbox-layer]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var key = btn.getAttribute("data-bbox-layer");
      state.layers[key] = !state.layers[key];
      btn.setAttribute("aria-pressed", state.layers[key] ? "true" : "false");
      renderBboxOverlay();
    });
  });

  document.querySelectorAll("[data-cal-res]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.calRes = btn.getAttribute("data-cal-res");
      setPressedGroup("[data-cal-res]", function (b) { return b === btn; });
      renderCalibration();
    });
  });

  var snapSlider = document.getElementById("snap-gate");
  var snapVal = document.getElementById("snap-gate-val");
  var offSlider = document.getElementById("offset-budget");
  var offVal = document.getElementById("offset-budget-val");
  function syncDropzone() {
    snapVal.textContent = state.snapGatePct + "%";
    offVal.textContent = fmtNum(state.offsetBudgetPx, 1) + " px";
    renderDropzone();
  }
  snapSlider.addEventListener("input", function () {
    state.snapGatePct = Number(snapSlider.value);
    syncDropzone();
  });
  offSlider.addEventListener("input", function () {
    state.offsetBudgetPx = Number(offSlider.value);
    syncDropzone();
  });
  document.getElementById("dd-reset").addEventListener("click", function () {
    state.snapGatePct = 75;
    state.offsetBudgetPx = 12;
    snapSlider.value = "75";
    offSlider.value = "12";
    syncDropzone();
  });

  document.querySelectorAll("[data-rf-view]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.rfView = btn.getAttribute("data-rf-view");
      setPressedGroup("[data-rf-view]", function (b) { return b === btn; });
      renderRetryFunnel();
    });
  });

  document.querySelectorAll("[data-bal-view]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.balView = btn.getAttribute("data-bal-view");
      setPressedGroup("[data-bal-view]", function (b) { return b === btn; });
      renderBalance();
    });
  });

  document.querySelectorAll("[data-tax-sort]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.taxSort = btn.getAttribute("data-tax-sort");
      setPressedGroup("[data-tax-sort]", function (b) { return b === btn; });
      renderTaxonomy();
    });
  });

  document.querySelectorAll("[data-eb-vp]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.ebVp = btn.getAttribute("data-eb-vp");
      setPressedGroup("[data-eb-vp]", function (b) { return b === btn; });
      renderErrorBuckets();
    });
  });

  document.querySelectorAll("[data-eb-sort]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.ebSort = btn.getAttribute("data-eb-sort");
      setPressedGroup("[data-eb-sort]", function (b) { return b === btn; });
      renderErrorBuckets();
    });
  });

  document.querySelectorAll("[data-vqa-vp]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.vqaVp = btn.getAttribute("data-vqa-vp");
      setPressedGroup("[data-vqa-vp]", function (b) { return b === btn; });
      renderVisualQa();
    });
  });

  document.querySelectorAll("[data-vqa-metric]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.vqaMetric = btn.getAttribute("data-vqa-metric");
      setPressedGroup("[data-vqa-metric]", function (b) { return b === btn; });
      renderVisualQa();
    });
  });

  var diffSlider = document.getElementById("diff-thresh");
  var diffVal = document.getElementById("diff-thresh-val");
  function syncDiff() {
    diffVal.textContent = fmtNum(state.diffThresh, 3);
    renderScreenshotDiff();
  }
  diffSlider.addEventListener("input", function () {
    state.diffThresh = Number(diffSlider.value);
    syncDiff();
  });
  document.getElementById("diff-reset").addEventListener("click", function () {
    state.diffThresh = 0.050;
    diffSlider.value = "0.050";
    syncDiff();
  });

  document.querySelectorAll("[data-lat-view]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.latView = btn.getAttribute("data-lat-view");
      setPressedGroup("[data-lat-view]", function (b) { return b === btn; });
      renderStepLatency();
    });
  });

  document.querySelectorAll("[data-lat-phase]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.latPhase = btn.getAttribute("data-lat-phase");
      setPressedGroup("[data-lat-phase]", function (b) { return b === btn; });
      renderStepLatency();
    });
  });

  /* Initial render */
  renderBboxOverlay();
  renderIouHistogram();
  renderCalibration();
  renderBboxTables();
  renderDropzone();
  renderRetryFunnel();
  renderDropzoneTables();
  renderBalance();
  renderTaxonomy();
  renderErrorBuckets();
  renderBalanceTables();
  renderVisualQa();
  renderScreenshotDiff();
  renderStepLatency();
  renderVisualLatencyTables();
})();
