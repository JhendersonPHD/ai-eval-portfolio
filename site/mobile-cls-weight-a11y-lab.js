/* mobile-cls-weight-a11y-lab.js — PF-40 / W85-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.MOBILE_CLS_WEIGHT_A11Y_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    grid: "#233046",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var state = {
    activeTab: "mobile-390",
    m390Filter: "all",
    m390Search: "",
    m390TapMin: 44,
    awFilter: "all",
    awSearch: "",
    awCapKb: 1024,
    lcFilter: "all",
    lcSearch: "",
    lcWastePct: 20,
    apFilter: "all",
    apSearch: "",
    apContrastMin: 4.5
  };

  var exportRows = {
    "mobile-390": [],
    "asset-weight": [],
    "lazy-cls-crop": [],
    "a11y-print-deck": []
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        node.setAttribute(k, String(attrs[k]));
      });
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clearNode(node) {
    if (!node) {
      return;
    }
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function shortName(s, maxLen) {
    var t = String(s || "");
    t = t.replace(/^case-studies\//, "cs/").replace(/^site\//, "").replace(/\.html$/, "");
    if (t.length > maxLen) {
      return t.slice(0, maxLen - 1) + "\u2026";
    }
    return t;
  }

  function fmtKb(bytes) {
    return (Number(bytes || 0) / 1024).toFixed(1) + " KiB";
  }

  function safeCsvCell(val) {
    var s = String(val === undefined || val === null ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, content, mimeType) {
    var blob = new Blob([content], { type: mimeType });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.setAttribute("href", url);
    a.setAttribute("download", filename);
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function renderKpis(containerId, items) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    clearNode(box);
    items.forEach(function (it) {
      var card = el("div", "mca-kpi");
      card.appendChild(el("span", "mca-kpi-label", it.label));
      var valCls = "mca-kpi-val" + (it.tone ? " mca-kpi-val--" + it.tone : "");
      card.appendChild(el("strong", valCls, it.value));
      card.appendChild(el("span", "mca-kpi-sub", it.sub));
      box.appendChild(card);
    });
  }

  function createSvgFrame(width, height, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    svg.appendChild(svgEl("rect", {
      x: 0,
      y: 0,
      width: width,
      height: height,
      rx: 10,
      fill: COLORS.bg,
      stroke: COLORS.grid,
      "stroke-width": 1
    }));
    return svg;
  }

  function drawHorizontalBars(slotId, items, opts) {
    var slot = document.getElementById(slotId);
    if (!slot) {
      return;
    }
    clearNode(slot);
    var W = 560;
    var rowH = opts.rowH || 28;
    var padT = 26;
    var padB = 34;
    var padL = opts.padL || 175;
    var padR = 68;
    var H = Math.max(220, padT + padB + items.length * rowH);
    var plotW = W - padL - padR;
    var maxVal = opts.maxVal || Math.max(1, items.reduce(function (m, it) {
      return Math.max(m, Number(it.value || 0));
    }, 0));
    if (opts.threshold !== undefined && opts.threshold > maxVal) {
      maxVal = opts.threshold * 1.1;
    }

    var svg = createSvgFrame(W, H, opts.title || "Horizontal bar chart");

    // Vertical grid ticks
    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
      var x = padL + f * plotW;
      svg.appendChild(svgEl("line", {
        x1: x.toFixed(1),
        y1: padT - 4,
        x2: x.toFixed(1),
        y2: H - padB + 4,
        stroke: COLORS.grid,
        "stroke-width": 1
      }));
      var tickLabel = opts.formatTick ? opts.formatTick(maxVal * f) : String(Math.round(maxVal * f));
      svg.appendChild(svgEl("text", {
        x: x.toFixed(1),
        y: H - 12,
        fill: COLORS.fg3,
        "font-size": 10,
        "font-family": "ui-monospace, monospace",
        "text-anchor": "middle"
      }, tickLabel));
    });

    items.forEach(function (it, idx) {
      var y = padT + idx * rowH;
      var val = Math.max(0, Number(it.value || 0));
      var bw = (val / maxVal) * plotW;
      var barColor = it.color || COLORS.cy;
      svg.appendChild(svgEl("text", {
        x: padL - 8,
        y: (y + rowH * 0.62).toFixed(1),
        fill: COLORS.fg2,
        "font-size": 10.5,
        "font-family": "ui-monospace, monospace",
        "text-anchor": "end"
      }, it.label));
      svg.appendChild(svgEl("rect", {
        x: padL,
        y: (y + 4).toFixed(1),
        width: Math.max(2, bw).toFixed(1),
        height: Math.max(10, rowH - 10).toFixed(1),
        rx: 4,
        fill: barColor
      }));
      svg.appendChild(svgEl("text", {
        x: (padL + Math.max(2, bw) + 6).toFixed(1),
        y: (y + rowH * 0.62).toFixed(1),
        fill: COLORS.fg,
        "font-size": 10.5,
        "font-family": "ui-monospace, monospace"
      }, it.display !== undefined ? it.display : String(val)));
    });

    if (opts.threshold !== undefined) {
      var tx = padL + Math.min(1, Math.max(0, opts.threshold / maxVal)) * plotW;
      svg.appendChild(svgEl("line", {
        x1: tx.toFixed(1),
        y1: padT - 6,
        x2: tx.toFixed(1),
        y2: H - padB + 4,
        stroke: COLORS.am,
        "stroke-width": 2,
        "stroke-dasharray": "5 4"
      }));
      svg.appendChild(svgEl("text", {
        x: Math.min(W - 6, Math.max(padL + 6, tx)).toFixed(1),
        y: 15,
        fill: COLORS.am,
        "font-size": 10,
        "font-weight": 700,
        "font-family": "ui-monospace, monospace",
        "text-anchor": tx > W - 90 ? "end" : "middle"
      }, opts.thresholdLabel || ("cap " + opts.threshold)));
    }

    slot.appendChild(svg);
  }

  function drawStackedBars(slotId, items, segments, opts) {
    var slot = document.getElementById(slotId);
    if (!slot) {
      return;
    }
    clearNode(slot);
    var W = 560;
    var rowH = opts.rowH || 28;
    var padT = 32;
    var padB = 34;
    var padL = opts.padL || 168;
    var padR = 68;
    var H = Math.max(230, padT + padB + items.length * rowH);
    var plotW = W - padL - padR;
    var maxVal = Math.max(1, items.reduce(function (m, it) {
      var tot = segments.reduce(function (acc, seg) {
        return acc + Number(it[seg.key] || 0);
      }, 0);
      return Math.max(m, tot);
    }, 0));
    if (opts.threshold !== undefined && opts.threshold > maxVal) {
      maxVal = opts.threshold * 1.05;
    }

    var svg = createSvgFrame(W, H, opts.title || "Stacked bar chart");

    // Legend across top
    var lx = padL;
    segments.forEach(function (seg) {
      svg.appendChild(svgEl("rect", {
        x: lx,
        y: 9,
        width: 10,
        height: 10,
        rx: 2,
        fill: seg.color
      }));
      svg.appendChild(svgEl("text", {
        x: lx + 14,
        y: 18,
        fill: COLORS.fg2,
        "font-size": 10,
        "font-family": "ui-monospace, monospace"
      }, seg.label));
      lx += 14 + seg.label.length * 6.5 + 16;
    });

    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
      var x = padL + f * plotW;
      svg.appendChild(svgEl("line", {
        x1: x.toFixed(1),
        y1: padT - 4,
        x2: x.toFixed(1),
        y2: H - padB + 4,
        stroke: COLORS.grid,
        "stroke-width": 1
      }));
      var tickLabel = opts.formatTick ? opts.formatTick(maxVal * f) : String(Math.round(maxVal * f));
      svg.appendChild(svgEl("text", {
        x: x.toFixed(1),
        y: H - 12,
        fill: COLORS.fg3,
        "font-size": 10,
        "font-family": "ui-monospace, monospace",
        "text-anchor": "middle"
      }, tickLabel));
    });

    items.forEach(function (it, idx) {
      var y = padT + idx * rowH;
      var curX = padL;
      var tot = 0;
      svg.appendChild(svgEl("text", {
        x: padL - 8,
        y: (y + rowH * 0.62).toFixed(1),
        fill: COLORS.fg2,
        "font-size": 10.5,
        "font-family": "ui-monospace, monospace",
        "text-anchor": "end"
      }, it.label));
      segments.forEach(function (seg) {
        var v = Math.max(0, Number(it[seg.key] || 0));
        tot += v;
        if (v > 0) {
          var w = (v / maxVal) * plotW;
          svg.appendChild(svgEl("rect", {
            x: curX.toFixed(1),
            y: (y + 4).toFixed(1),
            width: Math.max(1.5, w).toFixed(1),
            height: Math.max(10, rowH - 10).toFixed(1),
            fill: seg.color
          }));
          curX += w;
        }
      });
      svg.appendChild(svgEl("text", {
        x: (curX + 6).toFixed(1),
        y: (y + rowH * 0.62).toFixed(1),
        fill: COLORS.fg,
        "font-size": 10.5,
        "font-family": "ui-monospace, monospace"
      }, opts.formatValue ? opts.formatValue(tot) : String(Math.round(tot))));
    });

    if (opts.threshold !== undefined) {
      var tx = padL + Math.min(1, Math.max(0, opts.threshold / maxVal)) * plotW;
      svg.appendChild(svgEl("line", {
        x1: tx.toFixed(1),
        y1: padT - 4,
        x2: tx.toFixed(1),
        y2: H - padB + 4,
        stroke: COLORS.am,
        "stroke-width": 2,
        "stroke-dasharray": "5 4"
      }));
    }

    slot.appendChild(svg);
  }

  function appendTableRows(tbodyId, countId, rows, colCount, buildRow) {
    var tbody = document.getElementById(tbodyId);
    var countNode = document.getElementById(countId);
    if (countNode) {
      countNode.textContent = String(rows.length);
    }
    if (!tbody) {
      return;
    }
    clearNode(tbody);
    if (!rows.length) {
      var tr = document.createElement("tr");
      var td = el("td", "mca-empty", "No rows match the current filter and search.");
      td.setAttribute("colspan", String(colCount));
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    rows.forEach(function (r) {
      tbody.appendChild(buildRow(r));
    });
  }

  // ===================== LAB 01: Mobile-390 =====================
  function renderMobile390() {
    var m = DATA.mobile_390;
    var q = state.m390Search.trim().toLowerCase();
    var filtered = m.pages.filter(function (p) {
      if (state.m390Filter === "index" && p.page !== "index.html") {
        return false;
      }
      if (state.m390Filter === "case-studies" && p.page.indexOf("case-studies/") !== 0) {
        return false;
      }
      if (q && p.page.toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var stressPass = filtered.filter(function (p) {
      return p.min_height_px >= state.m390TapMin && p.min_width_px >= state.m390TapMin;
    }).length;
    var stressFail = filtered.length - stressPass;
    var totalTaps = filtered.reduce(function (a, p) { return a + p.tap_checked; }, 0);
    var totalFixed = filtered.reduce(function (a, p) { return a + p.fixed_candidates; }, 0);

    var badge = document.getElementById("m390-status-badge");
    if (badge) {
      badge.textContent = stressFail === 0
        ? "ALL PASS @ " + state.m390TapMin + " px"
        : stressFail + " BELOW " + state.m390TapMin + " px";
      badge.className = "mca-badge " + (stressFail === 0 ? "mca-badge--info" : "mca-badge--warn");
    }

    renderKpis("m390-kpis", [
      { label: "Pages Shown", value: String(filtered.length) + " / " + m.pages.length, sub: "viewport " + m.viewport_px + "px", tone: "info" },
      { label: "Tap Targets", value: String(totalTaps), sub: "100% pass @ 44px baseline", tone: "ok" },
      { label: "Fixed Candidates", value: String(totalFixed), sub: "clamped or contained", tone: "info" },
      { label: "Stress @ " + state.m390TapMin + "px", value: stressFail === 0 ? "0 FAIL" : String(stressFail) + " FAIL", sub: "min measured 44.0 x 44.0px", tone: stressFail === 0 ? "ok" : "warn" }
    ]);

    drawStackedBars(
      "m390-taps-svg",
      filtered.map(function (p) {
        return {
          label: shortName(p.page, 24),
          visible: p.tap_checked,
          hidden: p.hidden_checked
        };
      }),
      [
        { key: "visible", label: "Visible 44px", color: COLORS.em },
        { key: "hidden", label: "Hidden ctrl", color: COLORS.pu }
      ],
      { title: "Tap targets and hidden-surface controls per audited page", rowH: 34, padL: 168 }
    );

    drawStackedBars(
      "m390-overflow-svg",
      filtered.map(function (p) {
        return {
          label: shortName(p.page, 24),
          clamped: p.clamped,
          contained: p.contained
        };
      }),
      [
        { key: "clamped", label: "Clamped", color: COLORS.cy },
        { key: "contained", label: "Contained", color: COLORS.am }
      ],
      { title: "Fixed-width candidates clamped vs contained at 390px", rowH: 34, padL: 168 }
    );

    exportRows["mobile-390"] = filtered.map(function (p) {
      var pass = p.min_height_px >= state.m390TapMin && p.min_width_px >= state.m390TapMin;
      return {
        page: p.page,
        tap_checked: p.tap_checked,
        tap_passed: p.tap_passed,
        min_height_px: p.min_height_px,
        min_width_px: p.min_width_px,
        hidden_checked: p.hidden_checked,
        clamped: p.clamped,
        contained: p.contained,
        violations_44px: p.violations,
        stress_status: pass ? "PASS" : "BELOW_" + state.m390TapMin + "PX"
      };
    });

    appendTableRows("m390-table-body", "m390-table-count", filtered, 6, function (p) {
      var pass = p.min_height_px >= state.m390TapMin && p.min_width_px >= state.m390TapMin;
      var tr = document.createElement("tr");
      var td0 = document.createElement("td");
      td0.appendChild(el("code", null, p.page));
      tr.appendChild(td0);
      tr.appendChild(el("td", "mca-mono", p.tap_passed + " / " + p.tap_checked));
      tr.appendChild(el("td", "mca-mono", p.min_height_px.toFixed(1) + "x" + p.min_width_px.toFixed(1) + "px"));
      tr.appendChild(el("td", "mca-mono", String(p.hidden_checked)));
      tr.appendChild(el("td", "mca-mono", p.clamped + " / " + p.contained));
      tr.appendChild(el("td", pass ? "mca-tone-ok" : "mca-tone-warn", pass ? "PASS" : "STRESS > 44px"));
      return tr;
    });
  }

  // ===================== LAB 02: Asset Byte-Weight =====================
  function renderAssetWeight() {
    var paw = DATA.weights.page_asset_weight;
    var ab = DATA.weights.asset_budgets;
    var abb = DATA.weights.asset_byte_budget;
    var q = state.awSearch.trim().toLowerCase();

    var overCapCount = paw.top_pages.filter(function (p) {
      return p.eager_total / 1024 > state.awCapKb;
    }).length;

    var badge = document.getElementById("aw-status-badge");
    if (badge) {
      badge.textContent = overCapCount + " OVER " + state.awCapKb + " KiB";
      badge.className = "mca-badge " + (overCapCount === 0 ? "mca-badge--ok" : "mca-badge--warn");
    }

    renderKpis("aw-kpis", [
      { label: "Pages Audited", value: String(paw.page_count), sub: paw.refs_total + " refs, " + paw.unresolved_refs + " unresolved", tone: "ok" },
      { label: "Over " + state.awCapKb + " KiB Cap", value: String(overCapCount), sub: "of top 18 eager pages", tone: overCapCount === 0 ? "ok" : "warn" },
      { label: "Gzip JS+CSS", value: ab.totals.js_css_transfer_kb.toFixed(1) + " KB", sub: "ratio " + ab.totals.ratio + " (" + ab.counts.js_css_files + " files)", tone: "info" },
      { label: "Combined Findings", value: String(paw.findings_count + ab.findings.length + abb.finding_count), sub: "P1=1 A1=3 dup=1 media=4", tone: "warn" }
    ]);

    drawStackedBars(
      "aw-eager-svg",
      paw.top_pages.slice(0, 10).map(function (p) {
        return {
          label: shortName(p.page, 22),
          html: p.html / 1024,
          css: p.css / 1024,
          js: p.js / 1024,
          image: p.image / 1024
        };
      }),
      [
        { key: "html", label: "HTML", color: COLORS.pu },
        { key: "css", label: "CSS", color: COLORS.cy },
        { key: "js", label: "JS", color: COLORS.am },
        { key: "image", label: "Img", color: COLORS.em }
      ],
      {
        title: "Top 10 pages by eager KiB broken down by HTML, CSS, JS and Image",
        rowH: 28,
        padL: 162,
        threshold: state.awCapKb,
        formatTick: function (v) { return Math.round(v) + "K"; },
        formatValue: function (v) { return v.toFixed(0) + "K"; }
      }
    );

    drawHorizontalBars(
      "aw-transfer-svg",
      ab.top_pages.slice(0, 10).map(function (p) {
        return {
          label: shortName(p.page, 22),
          value: p.page_transfer_kb,
          display: p.page_transfer_kb.toFixed(1) + "K",
          color: p.page_transfer_kb > ab.budgets.max_page_transfer_kb ? COLORS.rd : COLORS.cy
        };
      }),
      {
        title: "Worst 10 pages by gzipped transfer KB against 192 KB budget",
        rowH: 28,
        padL: 162,
        threshold: ab.budgets.max_page_transfer_kb,
        thresholdLabel: "192 KB cap",
        formatTick: function (v) { return Math.round(v) + "K"; }
      }
    );

    var combined = [];
    paw.top_pages.forEach(function (p) {
      var kb = p.eager_total / 1024;
      combined.push({
        group: "eager",
        source: "W249 eager",
        status: kb > state.awCapKb ? "OVER_CAP" : "OK",
        tone: kb > state.awCapKb ? "warn" : "ok",
        target: p.page,
        metric: kb.toFixed(1) + " KiB",
        detail: "html " + fmtKb(p.html) + " · css " + fmtKb(p.css) + " · js " + fmtKb(p.js) + " · img " + fmtKb(p.image)
      });
    });
    ab.top_pages.forEach(function (p) {
      combined.push({
        group: "transfer",
        source: "W239 transfer",
        status: p.page_transfer_kb > ab.budgets.max_page_transfer_kb ? "OVER" : "OK",
        tone: p.page_transfer_kb > ab.budgets.max_page_transfer_kb ? "err" : "info",
        target: p.page,
        metric: p.page_transfer_kb.toFixed(1) + " KB",
        detail: p.bundle_refs + " bundle refs · inline JS " + p.inline_script_kb + " KB · CSS " + p.inline_style_kb + " KB"
      });
    });
    paw.findings.forEach(function (f) {
      combined.push({
        group: "findings",
        source: "W249 finding",
        status: f.law,
        tone: "err",
        target: f.page,
        metric: fmtKb(f.bytes),
        detail: f.kind + (f.asset ? " (" + f.asset + ")" : "")
      });
    });
    ab.findings.forEach(function (f) {
      combined.push({
        group: "findings",
        source: "W239 finding",
        status: f.rule,
        tone: "warn",
        target: f.file,
        metric: "dup",
        detail: f.detail
      });
    });
    abb.findings.forEach(function (f) {
      combined.push({
        group: "findings",
        source: "byte-budget",
        status: f.rule,
        tone: "warn",
        target: f.page,
        metric: "media",
        detail: f.element + " — " + f.detail
      });
    });

    var filtered = combined.filter(function (r) {
      if (state.awFilter !== "all" && r.group !== state.awFilter) {
        return false;
      }
      if (q) {
        var hay = (r.source + " " + r.status + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) {
          return false;
        }
      }
      return true;
    });

    exportRows["asset-weight"] = filtered;
    appendTableRows("aw-table-body", "aw-table-count", filtered, 5, function (r) {
      var tr = document.createElement("tr");
      tr.appendChild(el("td", "mca-mono", r.source));
      tr.appendChild(el("td", "mca-tone-" + r.tone, r.status));
      var tdT = document.createElement("td");
      tdT.appendChild(el("code", null, r.target));
      tr.appendChild(tdT);
      tr.appendChild(el("td", "mca-mono", r.metric));
      tr.appendChild(el("td", null, r.detail));
      return tr;
    });
  }

  // ===================== LAB 03: Lazy, CLS, Alt & Crop-Fit =====================
  function renderLazyClsCrop() {
    var ill = DATA.images.img_lazy_loading;
    var ilc = DATA.images.img_lazy_cls;
    var ac = DATA.images.alt_coverage;
    var icf = DATA.images.image_crop_fit;
    var q = state.lcSearch.trim().toLowerCase();

    var overWaste = icf.findings.filter(function (f) {
      return f.waste_pct > state.lcWastePct;
    }).length;

    var badge = document.getElementById("lc-status-badge");
    if (badge) {
      badge.textContent = overWaste + " / " + icf.findings.length + " OVER " + state.lcWastePct + "%";
      badge.className = "mca-badge " + (overWaste === 0 ? "mca-badge--ok" : "mca-badge--warn");
    }

    renderKpis("lc-kpis", [
      { label: "Lazy Errors", value: String(ill.summary.errors), sub: "L1=3 · L2=3 (+27 adv)", tone: "err" },
      { label: "CLS Missing", value: String(ilc.by_kind.img_lazy_missing || 0), sub: ilc.advisories_count + " hero LCP adv", tone: "warn" },
      { label: "Alt Coverage", value: String(ac.summary.findings), sub: "109 imgs checked (C2=1)", tone: "warn" },
      { label: "Crop > " + state.lcWastePct + "%", value: String(overWaste) + " / " + icf.findings.length, sub: icf.advisories_total + " W173 advisories", tone: overWaste > 0 ? "warn" : "ok" }
    ]);

    var byLaw = ill.summary.by_law;
    drawHorizontalBars(
      "lc-laws-svg",
      [
        { label: "L3 lcp_lazy_risk (adv)", value: byLaw["L3 lcp_lazy_risk"] || 0, color: COLORS.am },
        { label: "W173 A2/A3/A1 (adv)", value: icf.advisories_total, color: COLORS.cy },
        { label: "W345 hero_lcp (adv)", value: ilc.advisories_count, color: COLORS.pu },
        { label: "W173 C3 waste (err)", value: icf.findings_total, color: COLORS.rd },
        { label: "W345 lazy_miss (err)", value: ilc.by_kind.img_lazy_missing || 0, color: COLORS.rd },
        { label: "L1 no lazy (err)", value: byLaw["L1 below_fold_missing_lazy"] || 0, color: COLORS.rd },
        { label: "L2 no async (err)", value: byLaw["L2 below_fold_missing_async_decode"] || 0, color: COLORS.rd },
        { label: "L4 fetchprio (adv)", value: byLaw["L4 hero_missing_fetchpriority"] || 0, color: COLORS.am },
        { label: "Alt C2 empty (err)", value: ac.summary.findings, color: COLORS.rd }
      ],
      {
        title: "Findings and advisories grouped by law across the four image gates",
        rowH: 26,
        padL: 168
      }
    );

    drawHorizontalBars(
      "lc-crop-svg",
      icf.findings.map(function (f) {
        var name = f.src.split("/").pop();
        return {
          label: shortName(name, 24),
          value: f.waste_pct,
          display: f.waste_pct.toFixed(1) + "%",
          color: f.waste_pct > state.lcWastePct ? COLORS.rd : COLORS.em
        };
      }),
      {
        title: "W173 object-fit:contain empty-box waste percentage vs threshold slider",
        rowH: 36,
        padL: 175,
        maxVal: 38,
        threshold: state.lcWastePct,
        thresholdLabel: "tol " + state.lcWastePct + "%",
        formatTick: function (v) { return Math.round(v) + "%"; }
      }
    );

    var combined = [];
    ill.findings.forEach(function (f) {
      var isErr = f.law.indexOf("L1") === 0 || f.law.indexOf("L2") === 0;
      combined.push({
        group: "lazy",
        source: "lazy-loading",
        law: f.law,
        tone: isErr ? "err" : "warn",
        page: f.page,
        metric: "L" + f.line,
        detail: f.detail
      });
    });
    ilc.findings.forEach(function (f) {
      combined.push({
        group: "cls-alt",
        source: "W345 CLS",
        law: f.law + " " + f.kind,
        tone: "err",
        page: f.page,
        metric: "L" + f.line,
        detail: f.detail
      });
    });
    ac.findings.forEach(function (f) {
      combined.push({
        group: "cls-alt",
        source: "alt-coverage",
        law: f.law,
        tone: "err",
        page: f.page,
        metric: "L" + f.line,
        detail: f.detail
      });
    });
    icf.findings.forEach(function (f) {
      combined.push({
        group: "crop",
        source: "W173 crop",
        law: f.code + (f.waste_pct > state.lcWastePct ? " OVER" : " OK"),
        tone: f.waste_pct > state.lcWastePct ? "err" : "ok",
        page: f.page,
        metric: f.waste_pct.toFixed(1) + "%",
        detail: f.src + " (box " + f.box_ratio + " vs " + f.intrinsic_ratio + ")"
      });
    });

    var filtered = combined.filter(function (r) {
      if (state.lcFilter !== "all" && r.group !== state.lcFilter) {
        return false;
      }
      if (q) {
        var hay = (r.source + " " + r.law + " " + r.page + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) {
          return false;
        }
      }
      return true;
    });

    exportRows["lazy-cls-crop"] = filtered;
    appendTableRows("lc-table-body", "lc-table-count", filtered, 5, function (r) {
      var tr = document.createElement("tr");
      tr.appendChild(el("td", "mca-mono", r.source));
      tr.appendChild(el("td", "mca-tone-" + r.tone, r.law));
      var tdP = document.createElement("td");
      tdP.appendChild(el("code", null, r.page));
      tr.appendChild(tdP);
      tr.appendChild(el("td", "mca-mono", r.metric));
      tr.appendChild(el("td", null, r.detail));
      return tr;
    });
  }

  // ===================== LAB 04: SVG, Table, Contrast, CSS & Print Deck =====================
  function renderA11yPrintDeck() {
    var ap = DATA.a11y_print;
    var isa = ap.inline_svg_a11y;
    var ta = ap.table_a11y;
    var cpLive = ap.contrast_pairs.live_pf40;
    var cpFix = ap.contrast_pairs.fixture;
    var cd = ap.css_dupes;
    var al = ap.accessibility_labels;
    var rpb = ap.resume_print_budget;
    var q = state.apSearch.trim().toLowerCase();

    var allPairs = cpLive.rows.map(function (r) {
      return {
        src: "PF-40",
        label: r.label,
        fg: r.fg,
        bg: r.bg,
        role: r.role,
        ratio: r.ratio_display
      };
    }).concat(cpFix.rows.map(function (r) {
      return {
        src: "W181",
        label: r.label,
        fg: r.fg,
        bg: r.bg,
        role: r.role,
        ratio: r.ratio_display
      };
    }));

    var passAtSlider = cpLive.rows.filter(function (r) {
      return r.ratio_display !== null && r.ratio_display >= state.apContrastMin;
    }).length;

    var badge = document.getElementById("ap-status-badge");
    if (badge) {
      badge.textContent = passAtSlider + "/" + cpLive.pairs + " PF-40 >= " + state.apContrastMin.toFixed(1) + ":1";
    }

    renderKpis("ap-kpis", [
      { label: "Inline SVGs", value: isa.svgs_total + " (" + isa.svgs_violation + " err)", sub: isa.svgs_named + " named · " + isa.svgs_decorative + " decor", tone: isa.svgs_violation ? "warn" : "ok" },
      { label: "Table A11y", value: String(ta.findings_total), sub: ta.counts.table_missing_label + " cap · " + ta.counts.th_missing_scope + " scope", tone: "warn" },
      { label: "CSS Dupes", value: String(cd.findings_total), sub: "D1=" + cd.by_kind.custom_prop_unused + " · D2=" + cd.by_kind.duplicate_selector_block, tone: "info" },
      { label: "Print CV / Video", value: "0 / " + al.total_findings, sub: "cv.html clean · 43 video_label", tone: "ok" }
    ]);

    drawHorizontalBars(
      "ap-contrast-svg",
      allPairs.filter(function (p) { return p.ratio !== null; }).slice(0, 14).map(function (p) {
        return {
          label: shortName(p.src + " " + p.label, 24),
          value: p.ratio,
          display: p.ratio.toFixed(2) + ":1",
          color: p.ratio >= state.apContrastMin ? COLORS.em : (p.ratio >= 3.0 ? COLORS.am : COLORS.rd)
        };
      }),
      {
        title: "Contrast ratios for PF-40 obsidian palette and W181 fixture against slider ratio",
        rowH: 22,
        padL: 180,
        maxVal: 20,
        threshold: state.apContrastMin,
        thresholdLabel: state.apContrastMin.toFixed(1) + ":1",
        formatTick: function (v) { return Math.round(v) + ":1"; }
      }
    );

    drawHorizontalBars(
      "ap-clis-svg",
      DATA.scripts.slice().sort(function (a, b) { return b.lines - a.lines; }).map(function (s) {
        return {
          label: shortName(s.name.replace(/^check_/, "").replace(/\.py$/, ""), 20),
          value: s.lines,
          display: s.lines + "L",
          color: s.rc === 0 ? COLORS.em : (s.rc === 1 ? COLORS.cy : COLORS.am)
        };
      }),
      {
        title: "14 read-only CLI auditors ranked by line count and exit code",
        rowH: 22,
        padL: 162,
        formatTick: function (v) { return String(Math.round(v)); }
      }
    );

    // CLI copy cards
    var cardsBox = document.getElementById("ap-cli-cards");
    if (cardsBox) {
      clearNode(cardsBox);
      DATA.scripts.forEach(function (s) {
        var card = el("article", "mca-cli-card");
        var top = el("div", "mca-cli-top");
        top.appendChild(el("span", "mca-cli-name", s.name));
        top.appendChild(el("span", "mca-cli-tag", s.tag + " · rc=" + s.rc));
        card.appendChild(top);
        card.appendChild(el("p", "mca-cli-desc", s.summary));
        card.appendChild(el("div", "mca-cli-meta", s.lines + " lines · " + s.bytes.toLocaleString() + " bytes"));
        card.appendChild(el("pre", "mca-cli-cmd", s.cmd));
        var btn = el("button", "mca-copy-btn", "Copy CLI command");
        btn.setAttribute("type", "button");
        btn.addEventListener("click", function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(s.cmd).then(function () {
              setStatus("ap-status", "Copied: " + s.name);
            }, function () {
              setStatus("ap-status", "Clipboard unavailable for " + s.name);
            });
          } else {
            setStatus("ap-status", "Command ready: " + s.cmd);
          }
        });
        card.appendChild(btn);
        cardsBox.appendChild(card);
      });
    }

    var combined = [];
    allPairs.forEach(function (p) {
      var pass = p.ratio !== null && p.ratio >= state.apContrastMin;
      combined.push({
        group: "contrast",
        source: "W181 " + p.src,
        status: p.ratio === null ? "X1 UNPARSABLE" : (pass ? "PASS" : "BELOW"),
        tone: p.ratio === null ? "err" : (pass ? "ok" : "warn"),
        target: p.label,
        metric: p.ratio === null ? "n/a" : p.ratio.toFixed(2) + ":1",
        detail: p.fg + " on " + p.bg + " (" + p.role + ")"
      });
    });
    ta.top_pages.forEach(function (t) {
      combined.push({
        group: "tables",
        source: "W341 table",
        status: "FINDINGS",
        tone: "warn",
        target: t.page,
        metric: String(t.total),
        detail: t.missing_label + " missing caption/label · " + t.missing_scope + " missing th scope"
      });
    });
    isa.findings.forEach(function (f) {
      combined.push({
        group: "css",
        source: "W175 SVG",
        status: f.law + " " + f.code,
        tone: "err",
        target: f.page + ":" + f.line,
        metric: "1 err",
        detail: f.detail
      });
    });
    cd.findings.forEach(function (f) {
      combined.push({
        group: "css",
        source: "CSS dupe",
        law: f.law,
        status: f.law + " " + f.kind,
        tone: "info",
        target: f.page + ":" + f.line,
        metric: "line " + f.line,
        detail: f.detail
      });
    });
    al.top_pages.slice(0, 8).forEach(function (v) {
      combined.push({
        group: "css",
        source: "W326 video",
        status: "video_label",
        tone: "warn",
        target: v.file,
        metric: String(v.count),
        detail: "video element missing aria-label/aria-labelledby"
      });
    });
    combined.push({
      group: "css",
      source: "W339 print",
      status: "CLEAN",
      tone: "ok",
      target: rpb.pages[0],
      metric: "32 lines",
      detail: "Summary 4 + Experience 17 + Education 7 + Skills 4 (budget 62 lines/page)"
    });

    var filtered = combined.filter(function (r) {
      if (state.apFilter !== "all" && r.group !== state.apFilter) {
        return false;
      }
      if (q) {
        var hay = (r.source + " " + r.status + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) {
          return false;
        }
      }
      return true;
    });

    exportRows["a11y-print-deck"] = filtered;
    appendTableRows("ap-table-body", "ap-table-count", filtered, 5, function (r) {
      var tr = document.createElement("tr");
      tr.appendChild(el("td", "mca-mono", r.source));
      tr.appendChild(el("td", "mca-tone-" + r.tone, r.status));
      var tdT = document.createElement("td");
      tdT.appendChild(el("code", null, r.target));
      tr.appendChild(tdT);
      tr.appendChild(el("td", "mca-mono", r.metric));
      tr.appendChild(el("td", null, r.detail));
      return tr;
    });
  }

  // ===================== Print Brief Tables =====================
  function renderPrintTables() {
    var gatesBody = document.getElementById("print-gates-body");
    if (gatesBody) {
      clearNode(gatesBody);
      var rows = [
        ["check_mobile_390.py", "474/474 tap targets, 51 fixed clamped/contained", "CLEAN (rc=0)"],
        ["check_page_asset_weight.py", "123 pgs, 637 refs, P1=1, A1=3, A2=46", "FINDINGS (4)"],
        ["check_asset_budgets.py", "1,286.2 KB gzip (0.198 ratio), dup=1", "FINDINGS (1)"],
        ["check_asset_byte_budget.py", "109 imgs, 56 videos, 4 findings", "FINDINGS (4)"],
        ["check_img_lazy_loading.py", "L1=3, L2=3, L3=25, L4=2 (107 imgs)", "FINDINGS (6 err)"],
        ["check_img_lazy_cls.py", "109 imgs seen, 5 missing, 10 LCP adv", "FINDINGS (5)"],
        ["check_alt_coverage.py", "109 imgs, 1 C2 alt_empty data URI", "FINDINGS (1)"],
        ["check_image_crop_fit.py", "6 C3 contain-waste, 30 advisories", "FINDINGS (6)"],
        ["check_inline_svg_a11y.py", "200 SVGs, 65 named, 134 decor, 1 S1", "FINDINGS (1)"],
        ["check_table_a11y.py", "227 tables, 165 missing label, 587 scope", "FINDINGS (752)"],
        ["check_contrast_pairs.py", "PF-40: 8/8 text AAA, border 1.84:1; W181: 8 pairs", "MIXED"],
        ["check_css_dupes.py", "59 CSS, 901 props, D1=8, D2=4", "FINDINGS (12)"],
        ["check_accessibility_labels.py", "43 video_label_missing across 123 pgs", "FINDINGS (43)"],
        ["check_resume_print_budget.py", "runs/resume-print/cv.html (32/62L)", "CLEAN (rc=0)"]
      ];
      rows.forEach(function (r) {
        var tr = document.createElement("tr");
        tr.appendChild(el("td", "mca-mono", r[0]));
        tr.appendChild(el("td", null, r[1]));
        tr.appendChild(el("td", "mca-mono", r[2]));
        gatesBody.appendChild(tr);
      });
    }

    var clisBody = document.getElementById("print-clis-body");
    if (clisBody) {
      clearNode(clisBody);
      DATA.scripts.forEach(function (s) {
        var tr = document.createElement("tr");
        tr.appendChild(el("td", "mca-mono", s.name));
        tr.appendChild(el("td", "mca-mono", s.tag));
        tr.appendChild(el("td", "mca-mono", String(s.lines)));
        tr.appendChild(el("td", "mca-mono", String(s.rc)));
        clisBody.appendChild(tr);
      });
    }
  }

  // ===================== ARIA Tabs =====================
  var tabButtons = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  var tabPanels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    tabButtons.forEach(function (btn) {
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      if (isSel && moveFocus) {
        btn.focus();
      }
    });
    tabPanels.forEach(function (panel) {
      var isMatch = panel.id === "panel-" + tabId;
      if (isMatch) {
        panel.removeAttribute("hidden");
        panel.setAttribute("tabindex", "0");
      } else {
        panel.setAttribute("hidden", "");
        panel.removeAttribute("tabindex");
      }
    });
  }

  tabButtons.forEach(function (btn, idx) {
    btn.addEventListener("click", function () {
      activateTab(btn.getAttribute("data-tab"), false);
    });
    btn.addEventListener("keydown", function (ev) {
      var nextIdx = -1;
      if (ev.key === "ArrowRight") {
        nextIdx = (idx + 1) % tabButtons.length;
      } else if (ev.key === "ArrowLeft") {
        nextIdx = (idx - 1 + tabButtons.length) % tabButtons.length;
      } else if (ev.key === "Home") {
        nextIdx = 0;
      } else if (ev.key === "End") {
        nextIdx = tabButtons.length - 1;
      }
      if (nextIdx >= 0) {
        ev.preventDefault();
        activateTab(tabButtons[nextIdx].getAttribute("data-tab"), true);
      }
    });
  });

  // ===================== Exports =====================
  document.querySelectorAll("[data-export]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var fmt = btn.getAttribute("data-export");
      var lab = btn.getAttribute("data-lab");
      var rows = exportRows[lab] || [];
      var statusMap = {
        "mobile-390": "m390-status",
        "asset-weight": "aw-status",
        "lazy-cls-crop": "lc-status",
        "a11y-print-deck": "ap-status"
      };
      if (fmt === "json") {
        var jsonOut = JSON.stringify({
          schema: DATA.schema,
          feature_id: DATA.feature_id,
          lab: lab,
          row_count: rows.length,
          rows: rows
        }, null, 2);
        downloadBlob("pf40-" + lab + ".json", jsonOut, "application/json");
        setStatus(statusMap[lab], "Exported " + rows.length + " rows to pf40-" + lab + ".json");
      } else {
        var keys = rows.length ? Object.keys(rows[0]) : ["empty"];
        var lines = [keys.map(safeCsvCell).join(",")];
        rows.forEach(function (r) {
          lines.push(keys.map(function (k) { return safeCsvCell(r[k]); }).join(","));
        });
        downloadBlob("pf40-" + lab + ".csv", lines.join("\n"), "text/csv;charset=utf-8");
        setStatus(statusMap[lab], "Exported " + rows.length + " formula-safe rows to pf40-" + lab + ".csv");
      }
    });
  });

  // ===================== Filter & Slider Wiring =====================
  function wireChipGroup(attr, stateKey, renderFn) {
    var btns = Array.prototype.slice.call(document.querySelectorAll("[" + attr + "]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attr);
        state[stateKey] = val;
        btns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  wireChipGroup("data-m390-filter", "m390Filter", renderMobile390);
  wireChipGroup("data-aw-filter", "awFilter", renderAssetWeight);
  wireChipGroup("data-lc-filter", "lcFilter", renderLazyClsCrop);
  wireChipGroup("data-ap-filter", "apFilter", renderA11yPrintDeck);

  document.getElementById("m390-search").addEventListener("input", function (ev) {
    state.m390Search = ev.target.value;
    renderMobile390();
  });
  document.getElementById("aw-search").addEventListener("input", function (ev) {
    state.awSearch = ev.target.value;
    renderAssetWeight();
  });
  document.getElementById("lc-search").addEventListener("input", function (ev) {
    state.lcSearch = ev.target.value;
    renderLazyClsCrop();
  });
  document.getElementById("ap-search").addEventListener("input", function (ev) {
    state.apSearch = ev.target.value;
    renderA11yPrintDeck();
  });

  document.getElementById("m390-tap-slider").addEventListener("input", function (ev) {
    state.m390TapMin = Number(ev.target.value);
    document.getElementById("m390-tap-val").textContent = state.m390TapMin + " px";
    renderMobile390();
  });
  document.getElementById("aw-cap-slider").addEventListener("input", function (ev) {
    state.awCapKb = Number(ev.target.value);
    document.getElementById("aw-cap-val").textContent = state.awCapKb + " KiB";
    renderAssetWeight();
  });
  document.getElementById("lc-waste-slider").addEventListener("input", function (ev) {
    state.lcWastePct = Number(ev.target.value);
    document.getElementById("lc-waste-val").textContent = state.lcWastePct + "%";
    renderLazyClsCrop();
  });
  document.getElementById("ap-contrast-slider").addEventListener("input", function (ev) {
    state.apContrastMin = Number(ev.target.value);
    document.getElementById("ap-contrast-val").textContent = state.apContrastMin.toFixed(1) + ":1";
    renderA11yPrintDeck();
  });

  // Initial render
  renderMobile390();
  renderAssetWeight();
  renderLazyClsCrop();
  renderA11yPrintDeck();
  renderPrintTables();
})();
