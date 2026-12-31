/* print-viewport-iframe-nav-a11y-lab.js -- PF-48 / W101-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.PRINT_VIEWPORT_IFRAME_NAV_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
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
    activeTab: "print-viewport-lab",
    pvFilter: "all",
    pvSearch: "",
    pvContrastFloor: 4.5,
    imgFilter: "all",
    imgSearch: "",
    imgTolGate: 0,
    navFilter: "all",
    navSearch: "",
    navMaxDepth: 3,
    secFilter: "all",
    secSearch: "",
    secStrictMode: 1
  };

  var exportRows = {
    "print-viewport-lab": [],
    "img-srcset-font-lab": [],
    "nav-nesting-toc-lab": [],
    "iframe-formtarget-sec-lab": []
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

  function shortLabel(s, maxLen) {
    var t = String(s || "");
    if (t.length > maxLen) {
      return t.slice(0, maxLen - 1) + "\u2026";
    }
    return t;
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

  function announce(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function makeKpi(value, label, toneClass) {
    var card = el("div", "pvi-kpi");
    card.appendChild(el("span", "pvi-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "pvi-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, idPrefix, titleText, descText) {
    var titleId = idPrefix + "-title";
    var descId = idPrefix + "-desc";
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId,
      "aria-describedby": descId
    });
    svg.appendChild(svgEl("title", { id: titleId }, titleText));
    svg.appendChild(svgEl("desc", { id: descId }, descText));
    return svg;
  }

  function bindChipGroup(attrName, stateKey, onChange) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state[stateKey] = btn.getAttribute(attrName);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onChange();
      });
    });
  }

  function appendTableRow(tbody, cells) {
    var tr = el("tr");
    cells.forEach(function (c) {
      var td = el("td", c.cls || "");
      if (c.code) {
        td.appendChild(el("code", "", c.text));
      } else {
        td.textContent = String(c.text);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  }

  /* ================= VIEW 01: Print Contrast (W170) & Viewport Zoom (W318) ================= */
  function renderPrintViewport() {
    var cfg = DATA.print_viewport;
    var q = state.pvSearch.trim().toLowerCase();
    var floor = state.pvContrastFloor;

    var passTokens = cfg.w170_tokens.filter(function (t) {
      return t.ratio >= floor;
    }).length;

    var badge = document.getElementById("pv-status-badge");
    if (badge) {
      badge.textContent = "PAPER >= " + floor.toFixed(1) + ":1 -> " + passTokens + "/" + cfg.w170_tokens.length + " PASS";
    }

    var kpis = document.getElementById("pv-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(passTokens + " / " + cfg.w170_tokens.length + " Pass", "Sampled tokens >= " + floor.toFixed(1) + ":1 on paper", passTokens >= 6 ? "pvi-kpi-val--ok" : "pvi-kpi-val--am"));
    kpis.appendChild(makeKpi("140 Err (2 P1 / 138 P2)", "Live W170 across 67 site CSS (2,565 pairs)", "pvi-kpi-val--rd"));
    kpis.appendChild(makeKpi("130 / 130 Metas Clean", "Live W318 zoom range (0 K1-K4 defects)", "pvi-kpi-val--ok"));
    kpis.appendChild(makeKpi("17.74:1 Peak Dogfood", "PF-48 @media print :root white-paper tokens", "pvi-kpi-val--cy"));

    renderPrintContrastSvg(cfg, floor);
    renderViewportZoomSvg(cfg);

    var rows = [];
    cfg.w170_tokens.forEach(function (t) {
      var pass = t.ratio >= floor;
      var grp = (t.law === "DOGFOOD" || t.law === "CLEAN") ? "dogfood" : "washout";
      rows.push({
        group: grp,
        axis: "W170 Print Token",
        target: t.file,
        spec: t.token + " (" + t.role + " / " + t.worst_surface + ")",
        metric: t.ratio.toFixed(2) + ":1",
        status: pass ? "PASS (>=" + floor.toFixed(1) + ")" : "FAIL " + t.law + " (<" + floor.toFixed(1) + ")",
        tone: pass ? "pvi-tone-ok" : "pvi-tone-err",
        detail: t.detail
      });
    });

    cfg.w318_windows.forEach(function (w) {
      var rng = "min " + w.min_scale.toFixed(1) + " | init " + w.init_scale.toFixed(1) + " | max " + (w.max_unbounded ? "unbounded" : w.max_scale.toFixed(1));
      rows.push({
        group: "zoom",
        axis: "W318 Zoom Window",
        target: w.label,
        spec: w.directive,
        metric: rng,
        status: w.severity === "pass" ? "CLEAN (rc=0)" : (w.severity === "error" ? "ERROR (" + w.law + ")" : "ADVISORY (" + w.law + ")"),
        tone: w.severity === "pass" ? "pvi-tone-ok" : (w.severity === "error" ? "pvi-tone-err" : "pvi-tone-warn"),
        detail: w.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.pvFilter !== "all" && r.group !== state.pvFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.spec + " " + r.metric + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["print-viewport-lab"] = filtered;

    var tbody = document.getElementById("pv-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "pvi-empty", "No matching W170 print tokens or W318 zoom windows.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "pvi-mono" },
          { text: r.target, code: true },
          { text: r.spec, cls: "pvi-mono" },
          { text: r.metric, cls: "pvi-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var cTbody = document.getElementById("pv-census-tbody");
    clearNode(cTbody);
    appendTableRow(cTbody, [
      { text: "W170 css_print_contrast_token_audit_cli.py", code: true },
      { text: cfg.w170_live.css_files + " CSS / " + cfg.w170_live.pairs_measured + " pairs", cls: "pvi-mono" },
      { text: cfg.w170_live.errors + " (P1=" + cfg.w170_live.p1_hits + ", P2=" + cfg.w170_live.p2_hits + ")", cls: "pvi-tone-err" },
      { text: cfg.w170_live.advisories + " (A1=" + cfg.w170_live.a1_hits + ", A2=" + cfg.w170_live.a2_hits + ", A3=" + cfg.w170_live.a3_hits + ")", cls: "pvi-tone-warn" },
      { text: "Live site/ scan: 42 sheets have @media print scopes (659 total), 46 distinct sheets fail white paper; PF-48 dogfoods clean @media print :root overrides." }
    ]);
    appendTableRow(cTbody, [
      { text: "W318 html_meta_viewport_zoom_cli.py", code: true },
      { text: cfg.w318_live.html_files + " HTML / " + cfg.w318_live.viewport_metas + " metas", cls: "pvi-mono" },
      { text: "0 (K1=0, K2=0)", cls: "pvi-tone-ok" },
      { text: "0 (K3=0, K4=0)", cls: "pvi-tone-ok" },
      { text: "Live site/ scan (rc=0 CLEAN): width x130, initial-scale x130, viewport-fit x1, 0 dup metas, 1 HTML fragment without head." }
    ]);
  }

  function renderPrintContrastSvg(cfg, floor) {
    var slot = document.getElementById("pv-contrast-svg");
    clearNode(slot);
    var w = 560;
    var h = 278;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-print-paper-washout",
      "W170 Print-Theme Token Contrast Ratios on White Paper vs Interactive WCAG Floor",
      "Horizontal bar chart comparing 12 print-registry CSS custom property contrast ratios from 1.00:1 to 17.74:1 against the interactive WCAG floor of " + floor.toFixed(1) + ":1 on white paper."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var padL = 176;
    var plotW = 314;
    var maxRatio = 19.0;

    svg.appendChild(svgEl("text", { x: padL, y: 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "White-paper ratio (:1) vs floor (" + floor.toFixed(1) + ":1)"));

    cfg.w170_tokens.forEach(function (t, idx) {
      var y = 26 + idx * 19;
      var bw = Math.min(plotW, (t.ratio / maxRatio) * plotW);
      var pass = t.ratio >= floor;
      var fill = pass ? (t.ratio >= 7.0 ? COLORS.em : COLORS.cy) : COLORS.rd;
      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 11, fill: COLORS.fg2, "font-size": 9.2, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(t.token, 26)));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: Math.max(4, bw), height: 11, rx: 3, fill: fill, opacity: 0.9 }));
      svg.appendChild(svgEl("text", { x: padL + Math.max(4, bw) + 6, y: y + 11, fill: fill, "font-size": 9.2, "font-weight": 700, "font-family": "ui-monospace, monospace" }, t.ratio.toFixed(2) + ":1"));
    });

    var floorX = padL + (floor / maxRatio) * plotW;
    svg.appendChild(svgEl("line", { x1: floorX, y1: 22, x2: floorX, y2: 256, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(svgEl("text", { x: floorX + 4, y: 268, fill: COLORS.am, "font-size": 9.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, floor.toFixed(1) + ":1 PAPER FLOOR"));

    slot.appendChild(svg);
  }

  function renderViewportZoomSvg(cfg) {
    var slot = document.getElementById("pv-zoom-svg");
    clearNode(slot);
    var w = 560;
    var h = 278;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-viewport-zoom-windows",
      "W318 Viewport Zoom-Range Windows Comparing Live Site Against Synthetic K1-K4 Defects",
      "Range diagram mapping minimum-scale, initial-scale, and maximum-scale across the clean 130-page live site and four synthetic K1 through K4 viewport zoom defects against the 200 percent WCAG 1.4.4 threshold."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var padL = 152;
    var plotW = 360;
    var maxScale = 5.0;

    svg.appendChild(svgEl("text", { x: padL, y: 18, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Scale window [min..max] & initial dot | WCAG 1.4.4 = 2.0x"));

    [0.5, 1.0, 2.0, 3.0, 4.0, 5.0].forEach(function (tick) {
      var tx = padL + (tick / maxScale) * plotW;
      svg.appendChild(svgEl("line", { x1: tx, y1: 28, x2: tx, y2: 238, stroke: tick === 2.0 ? COLORS.am : COLORS.grid, "stroke-width": tick === 2.0 ? 1.8 : 1, "stroke-dasharray": tick === 2.0 ? "4 3" : "none" }));
      svg.appendChild(svgEl("text", { x: tx, y: 254, fill: tick === 2.0 ? COLORS.am : COLORS.fg3, "font-size": 9.2, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, tick.toFixed(1) + "x"));
    });

    cfg.w318_windows.forEach(function (win, idx) {
      var y = 40 + idx * 40;
      var col = win.severity === "pass" ? COLORS.em : (win.severity === "error" ? COLORS.rd : COLORS.am);
      var xMin = padL + (win.min_scale / maxScale) * plotW;
      var xMax = padL + (win.max_scale / maxScale) * plotW;
      var xInit = padL + (win.init_scale / maxScale) * plotW;

      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 12, fill: COLORS.fg, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(win.label, 22)));
      var leftX = Math.min(xMin, xMax);
      var widthX = Math.max(8, Math.abs(xMax - xMin));
      svg.appendChild(svgEl("rect", { x: leftX, y: y + 2, width: widthX, height: 14, rx: 4, fill: col, opacity: win.law === "K1" ? 0.35 : 0.78, stroke: col, "stroke-width": 1.2 }));
      svg.appendChild(svgEl("circle", { cx: xInit, cy: y + 9, r: 5, fill: COLORS.fg, stroke: COLORS.bg, "stroke-width": 1.5 }));
      svg.appendChild(svgEl("text", { x: padL + plotW + 6, y: y + 13, fill: col, "font-size": 9.2, "font-weight": 700, "font-family": "ui-monospace, monospace" }, win.law));
    });

    svg.appendChild(svgEl("text", { x: 18, y: 270, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "White dot = initial-scale | Dashed amber = 200% WCAG 1.4.4 threshold | K1 bar is inverted (3x > 2x)"));
    slot.appendChild(svg);
  }

  /* ================= VIEW 02: Image Hints (W171) & Srcset/Webfont Hints ================= */
  function renderImgSrcsetFont() {
    var cfg = DATA.img_srcset_font;
    var q = state.imgSearch.trim().toLowerCase();
    var tol = state.imgTolGate;

    var passAssets = cfg.srcset_builder.assets.filter(function (a) {
      return a.violations <= tol;
    }).length;

    var badge = document.getElementById("img-status-badge");
    if (badge) {
      badge.textContent = "GATE <=" + tol + " VIOL -> " + passAssets + "/10 ASSETS PASS";
    }

    var kpis = document.getElementById("img-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("15 / 15 Heroes OK", "W171 Q3=0 (0 hero fetchpriority=low)", "pvi-kpi-val--ok"));
    kpis.appendChild(makeKpi("42 Err (21 Q1 / 21 Q5)", "Live <video> loading/decoding across 8 pages", "pvi-kpi-val--rd"));
    kpis.appendChild(makeKpi(passAssets + " / 10 Assets Pass", "build_image_srcset_html @ <=" + tol + " viol", passAssets >= 5 ? "pvi-kpi-val--cy" : "pvi-kpi-val--am"));
    kpis.appendChild(makeKpi("9 Srcset / 3 Img / 3 Font", "Synthetic width, LCP & FOIT findings", "pvi-kpi-val--pu"));

    renderImgPlacementSvg(cfg);
    renderSrcsetWebfontSvg(cfg, tol);

    var rows = [];
    cfg.w171_live.pages_with_findings.forEach(function (p) {
      var pass = p.total <= tol;
      rows.push({
        group: "w171",
        axis: "W171 Live Video",
        target: p.file,
        scope: "Q1=" + p.q1 + " / Q5=" + p.q5,
        counts: p.total + " errors",
        status: pass ? "PASS @ GATE" : "FAIL W171 (" + p.total + ")",
        tone: pass ? "pvi-tone-ok" : "pvi-tone-err",
        detail: p.detail
      });
    });

    cfg.srcset_builder.assets.forEach(function (a) {
      var pass = a.violations <= tol;
      rows.push({
        group: "srcset",
        axis: "Srcset Manifest",
        target: a.id,
        scope: a.declared + " (" + a.ratio + ")",
        counts: a.violations + " viol / " + a.warnings + " warn",
        status: pass ? "PASS @ GATE" : "BLOCK (" + a.violations + " viol)",
        tone: pass ? (a.warnings > 0 ? "pvi-tone-warn" : "pvi-tone-ok") : "pvi-tone-err",
        detail: a.detail
      });
    });

    cfg.srcset_auditor.by_kind.forEach(function (k) {
      rows.push({
        group: "srcset",
        axis: "Srcset Width Law",
        target: k.kind,
        scope: "tools/srcset_example.html (9 imgs)",
        counts: k.count + " violations",
        status: k.count <= tol ? "WITHIN GATE" : "FAIL (" + k.count + ")",
        tone: k.count <= tol ? "pvi-tone-ok" : "pvi-tone-err",
        detail: k.detail
      });
    });

    cfg.image_hints.items.forEach(function (it) {
      rows.push({
        group: "hints",
        axis: "Image Hints (W360)",
        target: it.law + " (L" + it.line + ")",
        scope: "check_image_hints_example.html",
        counts: it.sev === "error" ? "1 finding" : "1 advisory",
        status: it.sev === "error" ? "FAIL" : "ADVISORY",
        tone: it.sev === "error" ? "pvi-tone-err" : "pvi-tone-warn",
        detail: it.detail
      });
    });

    cfg.webfont_hints.items.forEach(function (it) {
      rows.push({
        group: "hints",
        axis: "Webfont Hints (W358)",
        target: it.law + " (L" + it.line + ")",
        scope: "check_webfont_hints_example.html",
        counts: it.sev === "error" ? "1 finding" : "1 advisory",
        status: it.sev === "error" ? "FAIL" : "ADVISORY",
        tone: it.sev === "error" ? "pvi-tone-err" : "pvi-tone-warn",
        detail: it.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.imgFilter !== "all" && r.group !== state.imgFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.scope + " " + r.counts + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["img-srcset-font-lab"] = filtered;

    var tbody = document.getElementById("img-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "pvi-empty", "No matching W171, srcset, or webfont hint records.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "pvi-mono" },
          { text: r.target, code: true },
          { text: r.scope, cls: "pvi-mono" },
          { text: r.counts, cls: "pvi-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var lTbody = document.getElementById("img-laws-tbody");
    clearNode(lTbody);
    cfg.srcset_auditor.by_kind.forEach(function (k) {
      appendTableRow(lTbody, [
        { text: "srcset_width_auditor.py", code: true },
        { text: k.kind, code: true },
        { text: "error (" + k.count + "x)", cls: "pvi-tone-err" },
        { text: k.detail }
      ]);
    });
    cfg.image_hints.items.forEach(function (it) {
      appendTableRow(lTbody, [
        { text: "check_image_hints.py", code: true },
        { text: it.law, code: true },
        { text: it.sev + " (L" + it.line + ")", cls: it.sev === "error" ? "pvi-tone-err" : "pvi-tone-warn" },
        { text: it.detail }
      ]);
    });
    cfg.webfont_hints.items.forEach(function (it) {
      appendTableRow(lTbody, [
        { text: "check_webfont_hints.py", code: true },
        { text: it.law, code: true },
        { text: it.sev + " (L" + it.line + ")", cls: it.sev === "error" ? "pvi-tone-err" : "pvi-tone-warn" },
        { text: it.detail }
      ]);
    });
  }

  function renderImgPlacementSvg(cfg) {
    var slot = document.getElementById("img-placement-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-img-hint-placement",
      "W171 Live Site Image and Video Attribute Placement Matrix",
      "Horizontal bars comparing valid img loading (100), decoding (107), and fetchpriority (7) attributes against 21 Q1 dead video loading and 21 Q5 dead video decoding attributes, plus 15 of 15 clean hero LCP candidates."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 18, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "W171 Live Site Placement Census (131 HTML, 129 Hinted Elements)"));

    var bars = [
      { label: "<img> decoding", val: 107, color: COLORS.em, tag: "VALID" },
      { label: "<img> loading", val: 100, color: COLORS.em, tag: "VALID" },
      { label: "<video> loading", val: 21, color: COLORS.rd, tag: "Q1 ERR" },
      { label: "<video> decoding", val: 21, color: COLORS.rd, tag: "Q5 ERR" },
      { label: "<img> fetchpriority", val: 7, color: COLORS.cy, tag: "VALID" }
    ];
    var padL = 138;
    var plotW = 220;
    bars.forEach(function (b, idx) {
      var y = 38 + idx * 36;
      var bw = Math.max(8, (b.val / 115) * plotW);
      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 14, fill: COLORS.fg, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, b.label));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: bw, height: 16, rx: 4, fill: b.color, opacity: 0.9 }));
      svg.appendChild(svgEl("text", { x: padL + bw + 6, y: y + 14, fill: b.color, "font-size": 9.8, "font-weight": 700, "font-family": "ui-monospace, monospace" }, b.val + " " + b.tag));
    });

    var rx = 388;
    svg.appendChild(svgEl("rect", { x: rx, y: 34, width: 156, height: 186, rx: 10, fill: COLORS.panel2, stroke: COLORS.em, "stroke-width": 1.2 }));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 56, fill: COLORS.cy, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "LCP HERO AUDIT"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 88, fill: COLORS.em, "font-size": 22, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "15 / 15"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 106, fill: COLORS.fg2, "font-size": 9.8, "font-family": "ui-monospace, monospace" }, "Heroes audited clean"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 132, fill: COLORS.em, "font-size": 11.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "Q3 = 0 Deboosts"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 152, fill: COLORS.em, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Q2 = 0 Misplaced"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 172, fill: COLORS.em, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "Q4 = 0 Hidden"));
    svg.appendChild(svgEl("text", { x: rx + 12, y: 198, fill: COLORS.rd, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "index.html: 28/42 err"));

    svg.appendChild(svgEl("text", { x: 18, y: 244, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "Fix: drop loading/decoding on <video> (use preload='none') — 8 pages affected"));
    slot.appendChild(svg);
  }

  function renderSrcsetWebfontSvg(cfg, tol) {
    var slot = document.getElementById("img-srcset-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-srcset-webfont-gates",
      "Srcset Builder 10-Asset Violation Profile and Image/Webfont Hint Gate Scorecard",
      "Horizontal bar chart of violation counts across 10 synthetic image manifest assets compared against the max-violations gate of " + tol + ", plus summary badges for srcset_width_auditor, check_image_hints, and check_webfont_hints."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 18, y: 18, fill: COLORS.fg2, "font-size": 10.2, "font-family": "ui-monospace, monospace" }, "build_image_srcset_html (10 assets) | Gate <=" + tol + " viol"));

    var padL = 136;
    var plotW = 200;
    cfg.srcset_builder.assets.forEach(function (a, idx) {
      var y = 28 + idx * 21;
      var pass = a.violations <= tol;
      var bw = a.violations === 0 ? 8 : Math.min(plotW, (a.violations / 5) * plotW);
      var col = pass ? (a.violations === 0 ? COLORS.em : COLORS.cy) : COLORS.rd;
      svg.appendChild(svgEl("text", { x: padL - 6, y: y + 12, fill: COLORS.fg2, "font-size": 9.2, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(a.id, 19)));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: bw, height: 12, rx: 3, fill: col, opacity: 0.9 }));
      svg.appendChild(svgEl("text", { x: padL + bw + 6, y: y + 12, fill: col, "font-size": 9, "font-weight": 700, "font-family": "ui-monospace, monospace" }, a.violations + "V/" + a.warnings + "W"));
    });

    var rx = 382;
    var cards = [
      { title: "SRCSET AUDITOR", val: "9 Viol / 9 Imgs", sub: "3 asc, 3 sizes, 2 aspect", color: COLORS.am },
      { title: "IMAGE HINTS W360", val: "3 Finds / 1 Adv", sub: "I1 lazy, I2 async, I3 high", color: COLORS.rd },
      { title: "WEBFONT W358", val: "3 Finds / 1 Adv", sub: "W1 CORS, W2/W3 FOIT", color: COLORS.pu }
    ];
    cards.forEach(function (c, idx) {
      var cy = 32 + idx * 72;
      svg.appendChild(svgEl("rect", { x: rx, y: cy, width: 162, height: 62, rx: 9, fill: COLORS.panel2, stroke: c.color, "stroke-width": 1.2 }));
      svg.appendChild(svgEl("text", { x: rx + 10, y: cy + 17, fill: COLORS.fg3, "font-size": 9, "font-weight": 700, "font-family": "ui-monospace, monospace" }, c.title));
      svg.appendChild(svgEl("text", { x: rx + 10, y: cy + 36, fill: c.color, "font-size": 12.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, c.val));
      svg.appendChild(svgEl("text", { x: rx + 10, y: cy + 52, fill: COLORS.fg2, "font-size": 9, "font-family": "ui-monospace, monospace" }, c.sub));
    });

    slot.appendChild(svg);
  }

  /* ================= VIEW 03: Nav aria-current (W172), Lists (W320), TOC & Breadcrumbs ================= */
  function renderNavNestingToc() {
    var cfg = DATA.nav_nesting_toc;
    var q = state.navSearch.trim().toLowerCase();
    var maxDepth = state.navMaxDepth;

    var d6Count = 0;
    cfg.toc_depth.docs.forEach(function (d) {
      d.deep_levels.forEach(function (lv) {
        if (lv > maxDepth) {
          d6Count += 1;
        }
      });
    });

    var badge = document.getElementById("nav-status-badge");
    if (badge) {
      badge.textContent = "MAX DEPTH H" + maxDepth + " -> " + d6Count + " D6 VIOLATIONS";
    }

    var kpis = document.getElementById("nav-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("50 AC / 16 R4 Gaps", "Live W172 (139 navs, 0 R1-R3 errors)", "pvi-kpi-val--am"));
    kpis.appendChild(makeKpi("0 N1-N3 / 14 N4", "Live W320 (226 ul, 67 ol, 1,118 li)", "pvi-kpi-val--ok"));
    kpis.appendChild(makeKpi("305 / 305 Frags Clean", "check_anchor_fragments (0 broken IDs)", "pvi-kpi-val--cy"));
    kpis.appendChild(makeKpi(d6Count + " D6 @ H" + maxDepth + " Cap", "check_toc_depth + 3 Breadcrumb routes", d6Count === 0 ? "pvi-kpi-val--ok" : "pvi-kpi-val--rd"));

    renderNavAriaNestingSvg(cfg);
    renderTocBreadcrumbSvg(cfg, maxDepth);

    var rows = [];
    rows.push({
      group: "w172_w320",
      axis: "W172 Live Census",
      target: "site/ (131 HTML, 139 <nav>)",
      struct: "50 aria-current=page (44 a, 6 span)",
      counts: "0 R1-R3 / 16 R4",
      status: "FAIL R4 (16 pages)",
      tone: "pvi-tone-err",
      detail: "69 JS-state pages: 49 speak aria-current, 4 use role=tab, 16 paint visual-only active class"
    });
    cfg.w172_live.r4_sample_pages.forEach(function (pg) {
      rows.push({
        group: "w172_w320",
        axis: "W172 R4 Sample",
        target: pg,
        struct: "<nav> + classList('active')",
        counts: "1 R4 error",
        status: "VISUAL-ONLY NAV",
        tone: "pvi-tone-err",
        detail: "Toggles active class in JS without writing aria-current anywhere on page or sibling scripts"
      });
    });
    rows.push({
      group: "w172_w320",
      axis: "W320 Live Lists",
      target: "site/ (226 ul / 67 ol / 1,118 li)",
      struct: "293 top-level lists, depth 10",
      counts: "0 N1-N3 / 14 N4",
      status: "PASS (rc=0 WARN)",
      tone: "pvi-tone-ok",
      detail: "Zero illegal direct children, zero orphan <li>, zero flattened sublists; 14 N4 redundant roles on h3-social-gallery.html"
    });

    rows.push({
      group: "links",
      axis: "Link Anchors Live",
      target: "site/ (2,231 relative refs)",
      struct: "131 pages (295 https skipped)",
      counts: "19 viol / 304 warn",
      status: "19 VIOL (rc=2)",
      tone: "pvi-tone-warn",
      detail: "0 broken files/anchors; 8 dir_index_missing + 11 orphan_pages (e.g. ztb-flame.html, eval-tier-cards.html)"
    });
    rows.push({
      group: "links",
      axis: "Fragments Live",
      target: "site/ (305 #fragment hrefs)",
      struct: "131 HTML files",
      counts: "0 violations",
      status: "CLEAN (rc=0)",
      tone: "pvi-tone-ok",
      detail: "Every internal #fragment resolves to a real id/<a name> target with zero duplicate IDs"
    });

    cfg.heading_hierarchy.docs.forEach(function (d) {
      rows.push({
        group: "toc_crumb",
        axis: "Heading Hierarchy",
        target: "check_heading_hierarchy/" + d.name,
        struct: d.headings + " headings (" + d.h1 + " H1)",
        counts: d.findings + " finds / " + d.advisories + " adv",
        status: d.status,
        tone: d.findings === 0 ? "pvi-tone-ok" : "pvi-tone-err",
        detail: d.findings === 0 ? "Valid single-H1 monotonic ATX outline" : "M1 second H1, S1 H2->H4 skip, E1 empty '!!!' slug, A1 duplicate 'fine' slug"
      });
    });

    cfg.toc_depth.docs.forEach(function (d) {
      var deepBreaches = d.deep_levels.filter(function (lv) { return lv > maxDepth; }).length;
      var totalFinds = d.non_depth_findings + deepBreaches;
      rows.push({
        group: "toc_crumb",
        axis: "TOC Depth Draft",
        target: "toc_depth_examples/" + d.name,
        struct: d.headings + " headings (max H" + d.max_level + ")",
        counts: totalFinds + " finds (" + deepBreaches + " D6) / " + d.advisories + " adv",
        status: totalFinds === 0 ? "PASS @ H" + maxDepth : "FAIL (" + totalFinds + " @ H" + maxDepth + ")",
        tone: totalFinds === 0 ? "pvi-tone-ok" : "pvi-tone-err",
        detail: d.detail
      });
    });

    rows.push({
      group: "toc_crumb",
      axis: "TOC Nav Builder",
      target: "tools/toc_article_example.html",
      struct: "4 H2 + 4 H3 (19 HTML lines)",
      counts: "0 violations",
      status: "CLEAN (rc=0)",
      tone: "pvi-tone-ok",
      detail: "Deterministic <nav class='toc' aria-labelledby='toc-heading'> nested <ul>/<li> output"
    });
    rows.push({
      group: "toc_crumb",
      axis: "Breadcrumb Builder",
      target: "tools/breadcrumb_nav_example.json",
      struct: "3 routes / 9 crumbs",
      counts: "0 findings",
      status: "CLEAN (rc=0)",
      tone: "pvi-tone-ok",
      detail: "Emits semantic <ol> with link-free aria-current='page' terminal crumb + 3 BreadcrumbList JSON-LD blocks"
    });

    var filtered = rows.filter(function (r) {
      if (state.navFilter !== "all" && r.group !== state.navFilter) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.struct + " " + r.counts + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["nav-nesting-toc-lab"] = filtered;

    var tbody = document.getElementById("nav-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "pvi-empty", "No matching nav, list-nesting, link, or TOC records.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "pvi-mono" },
          { text: r.target, code: true },
          { text: r.struct, cls: "pvi-mono" },
          { text: r.counts, cls: "pvi-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }

    var rTbody = document.getElementById("nav-routes-tbody");
    clearNode(rTbody);
    cfg.breadcrumb_builder.routes.forEach(function (rt) {
      appendTableRow(rTbody, [
        { text: "Breadcrumb: " + rt.label, code: true },
        { text: rt.chain, cls: "pvi-mono" },
        { text: rt.crumbs + " crumbs", cls: "pvi-mono" },
        { text: rt.jsonld + " | last crumb aria-current='page' (link-free)" }
      ]);
    });
    appendTableRow(rTbody, [
      { text: "TOC Nav: toc_article_example.html", code: true },
      { text: "<nav aria-labelledby='toc-heading'> -> <ul> -> nested <h3> <ul>", cls: "pvi-mono" },
      { text: cfg.toc_nav_builder.n_headings + " headings (4 H2 / 4 H3)", cls: "pvi-mono" },
      { text: "0 orphan_h3, 0 empty_slug, byte-deterministic 19-line HTML snippet" }
    ]);
  }

  function renderNavAriaNestingSvg(cfg) {
    var slot = document.getElementById("nav-aria-nesting-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-nav-aria-nesting",
      "W172 aria-current Visual-vs-Semantic Funnel and W320 Live List Nesting Corpus",
      "Left panel shows 69 JS current-state pages split into 49 aria-current compliant, 4 role=tab suppressed, and 16 R4 gaps. Right panel summarizes W320 live corpus of 226 ul, 67 ol, and 1,118 li with 0 N1-N3 errors and 14 N4 advisories."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Left: W172 stacked breakdown
    svg.appendChild(svgEl("text", { x: 18, y: 20, fill: COLORS.cy, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "W172 ARIA-CURRENT PARITY (69 JS-NAV PAGES)"));
    var segments = [
      { label: "aria-current spoken", val: 49, color: COLORS.em },
      { label: "role='tab' suppressed", val: 4, color: COLORS.cy },
      { label: "R4 visual-only gap", val: 16, color: COLORS.rd }
    ];
    segments.forEach(function (s, idx) {
      var y = 40 + idx * 46;
      var bw = Math.max(14, (s.val / 69) * 240);
      svg.appendChild(svgEl("text", { x: 18, y: y + 10, fill: COLORS.fg2, "font-size": 9.8, "font-family": "ui-monospace, monospace" }, s.label));
      svg.appendChild(svgEl("rect", { x: 18, y: y + 16, width: 240, height: 14, rx: 4, fill: COLORS.panel2 }));
      svg.appendChild(svgEl("rect", { x: 18, y: y + 16, width: bw, height: 14, rx: 4, fill: s.color, opacity: 0.9 }));
      svg.appendChild(svgEl("text", { x: 266, y: y + 27, fill: s.color, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, String(s.val)));
    });
    svg.appendChild(svgEl("text", { x: 18, y: 202, fill: COLORS.em, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "R1 invalid: 0 | R2 multi-in-nav: 0 | R3 dup: 0"));
    svg.appendChild(svgEl("text", { x: 18, y: 220, fill: COLORS.fg3, "font-size": 9, "font-family": "ui-monospace, monospace" }, "50 aria-current='page' (44 <a>, 6 <span>) in 139 <nav>"));

    // Right: W320 list nesting scorecard
    var rx = 314;
    svg.appendChild(svgEl("rect", { x: rx, y: 18, width: 230, height: 220, rx: 10, fill: COLORS.panel2, stroke: COLORS.em, "stroke-width": 1.2 }));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 40, fill: COLORS.cy, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "W320 LIVE LIST NESTING"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 74, fill: COLORS.em, "font-size": 22, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "0 N1-N3 ERR"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 94, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, "131 HTML pages (rc=0 WARN)"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 122, fill: COLORS.fg, "font-size": 11, "font-family": "ui-monospace, monospace" }, "226 <ul> | 67 <ol> | 0 <menu>"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 144, fill: COLORS.cy, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "1,118 <li> | max depth 10"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 172, fill: COLORS.am, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "14 N4 role=list/listitem adv"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 192, fill: COLORS.fg3, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, "(site/h3-social-gallery.html)"));
    svg.appendChild(svgEl("text", { x: rx + 14, y: 218, fill: COLORS.em, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, "PF-48 lists: 0 N1-N4 findings"));

    slot.appendChild(svg);
  }

  function renderTocBreadcrumbSvg(cfg, maxDepth) {
    var slot = document.getElementById("nav-toc-crumb-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-toc-breadcrumb-depth",
      "TOC Heading Depth Profile vs Interactive Max-Depth Gate and Breadcrumb Ladder",
      "Comparison of heading depth across clean.md (max H3), defective.md (max H5), and no_h1.md (max H3) against the interactive max-depth gate of H" + maxDepth + ", plus live 305/305 fragment resolution and 3-route breadcrumb builder summary."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 18, y: 18, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "check_toc_depth.py Max Heading Level vs --max-depth H" + maxDepth));

    var padL = 122;
    var plotW = 340;
    [1, 2, 3, 4, 5, 6].forEach(function (lv) {
      var lx = padL + (lv / 6) * plotW;
      svg.appendChild(svgEl("line", { x1: lx, y1: 28, x2: lx, y2: 146, stroke: lv === maxDepth ? COLORS.am : COLORS.grid, "stroke-width": lv === maxDepth ? 2 : 1, "stroke-dasharray": lv === maxDepth ? "4 3" : "none" }));
      svg.appendChild(svgEl("text", { x: lx, y: 162, fill: lv === maxDepth ? COLORS.am : COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "H" + lv));
    });

    cfg.toc_depth.docs.forEach(function (d, idx) {
      var y = 38 + idx * 36;
      var bw = (d.max_level / 6) * plotW;
      var deepViol = d.deep_levels.filter(function (lv) { return lv > maxDepth; }).length;
      var col = (deepViol === 0 && d.non_depth_findings === 0) ? COLORS.em : (deepViol > 0 ? COLORS.rd : COLORS.am);
      svg.appendChild(svgEl("text", { x: padL - 8, y: y + 13, fill: COLORS.fg, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, d.name));
      svg.appendChild(svgEl("rect", { x: padL, y: y + 2, width: bw, height: 16, rx: 4, fill: col, opacity: 0.88 }));
      svg.appendChild(svgEl("text", { x: padL + bw + 6, y: y + 13, fill: col, "font-size": 9.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "H" + d.max_level + " (" + deepViol + " D6)"));
    });

    var tiles = [
      { label: "FRAGMENTS LIVE", val: "305 / 305 OK", sub: "131 HTML, 0 broken", color: COLORS.em },
      { label: "TOC BUILDER", val: "8 H (4 H2/4 H3)", sub: "0 viol, 19 lines", color: COLORS.cy },
      { label: "BREADCRUMBS", val: "3 Routes / 9 Cr", sub: "BreadcrumbList LD", color: COLORS.pu }
    ];
    tiles.forEach(function (t, idx) {
      var tx = 18 + idx * 178;
      svg.appendChild(svgEl("rect", { x: tx, y: 180, width: 168, height: 64, rx: 9, fill: COLORS.panel2, stroke: t.color, "stroke-width": 1.1 }));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 198, fill: COLORS.fg3, "font-size": 9, "font-weight": 700, "font-family": "ui-monospace, monospace" }, t.label));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 217, fill: t.color, "font-size": 12.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, t.val));
      svg.appendChild(svgEl("text", { x: tx + 10, y: 234, fill: COLORS.fg2, "font-size": 9.5, "font-family": "ui-monospace, monospace" }, t.sub));
    });

    slot.appendChild(svg);
  }

  /* ================= VIEW 04: Iframe srcdoc (W319) & formtarget (W321) Security Gate ================= */
  function scenarioVerdict(s, mode) {
    if (s.severity === "pass") {
      return { blocked: false, label: "PASS (rc=0)", tone: "pvi-tone-ok" };
    }
    if (mode === 0) {
      return { blocked: false, label: "REPORT ONLY", tone: "pvi-tone-info" };
    }
    if (mode === 1) {
      if (s.errors > 0) {
        return { blocked: true, label: "BLOCK (rc=1)", tone: "pvi-tone-err" };
      }
      return { blocked: false, label: "ADVISORY (rc=0)", tone: "pvi-tone-warn" };
    }
    return { blocked: true, label: "STRICT BLOCK (rc=1)", tone: "pvi-tone-err" };
  }

  function renderIframeFormtargetSec() {
    var cfg = DATA.iframe_formtarget_sec;
    var q = state.secSearch.trim().toLowerCase();
    var mode = state.secStrictMode;
    var modeLabel = mode === 0 ? "Audit-Only" : (mode === 1 ? "Standard (Errors)" : "Strict Advisories");

    var blockedCount = cfg.scenarios.filter(function (s) {
      return scenarioVerdict(s, mode).blocked;
    }).length;

    var badge = document.getElementById("sec-status-badge");
    if (badge) {
      badge.textContent = modeLabel.toUpperCase() + " -> " + blockedCount + "/12 BLOCKED";
    }

    var kpis = document.getElementById("sec-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("0 Iframes / 0 Err", "Live W319 prospective gate (131 HTML)", "pvi-kpi-val--ok"));
    kpis.appendChild(makeKpi("2 Forms / 0 Overrides", "Live W321 prospective gate (131 HTML)", "pvi-kpi-val--ok"));
    kpis.appendChild(makeKpi(blockedCount + " / 12 Blocked", "Scenario vectors @ " + modeLabel, blockedCount > 0 ? "pvi-kpi-val--rd" : "pvi-kpi-val--cy"));
    kpis.appendChild(makeKpi("17 CLIs / 8,728L", "100% baseline (>=93 l3 / >=190 scripts)", "pvi-kpi-val--pu"));

    renderIframeSrcdocSvg(cfg, mode);
    renderFormtargetNoopenerSvg(cfg, mode);

    var rows = [];
    cfg.scenarios.forEach(function (s) {
      var v = scenarioVerdict(s, mode);
      var grp = s.id.indexOf("w319") === 0 ? "w319" : "w321";
      rows.push({
        group: grp,
        blocking: s.errors > 0,
        axis: s.axis,
        target: s.target,
        law: s.law,
        counts: s.errors + "E / " + s.advisories + "A",
        status: v.label,
        tone: v.tone,
        detail: s.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.secFilter === "w319" && r.group !== "w319") {
        return false;
      }
      if (state.secFilter === "w321" && r.group !== "w321") {
        return false;
      }
      if (state.secFilter === "blocking" && !r.blocking) {
        return false;
      }
      if (q) {
        var hay = (r.axis + " " + r.target + " " + r.law + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["iframe-formtarget-sec-lab"] = filtered;

    var tbody = document.getElementById("sec-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "pvi-empty", "No matching W319 iframe or W321 formtarget scenarios.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        appendTableRow(tbody, [
          { text: r.axis, cls: "pvi-mono" },
          { text: r.target, code: true },
          { text: r.law, cls: "pvi-mono" },
          { text: r.counts, cls: "pvi-mono" },
          { text: r.status, cls: r.tone },
          { text: r.detail }
        ]);
      });
    }
  }

  function renderIframeSrcdocSvg(cfg, mode) {
    var slot = document.getElementById("sec-iframe-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-iframe-srcdoc-gate",
      "W319 Iframe srcdoc Origin-Inheritance, Sandbox and Title Security Matrix",
      "Six-row security gate visualization showing the live clean 131-page site baseline and five synthetic S1 through T2 srcdoc iframe scenarios evaluated at strictness level " + mode + "."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 18, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "W319 Iframe srcdoc/Sandbox/Title Gate (Live + 5 Threat Vectors)"));

    var list = cfg.scenarios.filter(function (s) { return s.id.indexOf("w319") === 0; });
    list.forEach(function (s, idx) {
      var y = 32 + idx * 36;
      var v = scenarioVerdict(s, mode);
      var col = v.blocked ? COLORS.rd : (s.severity === "pass" ? COLORS.em : (s.severity === "advisory" ? COLORS.am : COLORS.cy));
      svg.appendChild(svgEl("rect", { x: 18, y: y, width: 524, height: 29, rx: 7, fill: COLORS.panel2, stroke: col, "stroke-width": 1.1 }));
      svg.appendChild(svgEl("text", { x: 28, y: y + 18, fill: col, "font-size": 9.8, "font-weight": 700, "font-family": "ui-monospace, monospace" }, s.law));
      svg.appendChild(svgEl("text", { x: 96, y: y + 18, fill: COLORS.fg, "font-size": 9.4, "font-family": "ui-monospace, monospace" }, shortLabel(s.target, 42)));
      svg.appendChild(svgEl("text", { x: 532, y: y + 18, fill: col, "font-size": 9.2, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, v.label));
    });

    slot.appendChild(svg);
  }

  function renderFormtargetNoopenerSvg(cfg, mode) {
    var slot = document.getElementById("sec-formtarget-svg");
    clearNode(slot);
    var w = 560;
    var h = 258;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-formtarget-noopener-gate",
      "W321 Form-Control formtarget Reverse-Tabnabbing Gate and 100 Percent Baseline Strip",
      "Six-row security gate visualization showing the live 2-form clean baseline and five synthetic F1 through M1 formtarget reverse-tabnabbing scenarios evaluated at strictness level " + mode + "."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    svg.appendChild(svgEl("text", { x: 18, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "W321 formtarget noopener Gate (Live + 5 Threat Vectors)"));

    var list = cfg.scenarios.filter(function (s) { return s.id.indexOf("w321") === 0; });
    list.forEach(function (s, idx) {
      var y = 32 + idx * 32;
      var v = scenarioVerdict(s, mode);
      var col = v.blocked ? COLORS.rd : (s.severity === "pass" ? COLORS.em : (s.severity === "advisory" ? COLORS.am : COLORS.cy));
      svg.appendChild(svgEl("rect", { x: 18, y: y, width: 524, height: 26, rx: 6, fill: COLORS.panel2, stroke: col, "stroke-width": 1.1 }));
      svg.appendChild(svgEl("text", { x: 28, y: y + 16, fill: col, "font-size": 9.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, s.law));
      svg.appendChild(svgEl("text", { x: 86, y: y + 16, fill: COLORS.fg, "font-size": 9.2, "font-family": "ui-monospace, monospace" }, shortLabel(s.target, 45)));
      svg.appendChild(svgEl("text", { x: 532, y: y + 16, fill: col, "font-size": 9, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, v.label));
    });

    svg.appendChild(svgEl("rect", { x: 18, y: 228, width: 524, height: 22, rx: 6, fill: COLORS.panel2, stroke: COLORS.pu, "stroke-width": 1 }));
    svg.appendChild(svgEl("text", { x: 280, y: 243, fill: COLORS.pu, "font-size": 9.3, "font-weight": 700, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, "100% BASELINE: >=93 l3/scripts (123) | >=190 scripts (191) | >=138 reports (138)"));

    slot.appendChild(svg);
  }

  function renderCliDeckAndInventory() {
    var grid = document.getElementById("sec-cli-grid");
    var invTbody = document.getElementById("sec-clis-tbody");
    clearNode(grid);
    clearNode(invTbody);

    DATA.clis.forEach(function (c) {
      var card = el("article", "pvi-cli-card");
      var top = el("div", "pvi-cli-top");
      top.appendChild(el("span", "pvi-cli-name", c.name));
      top.appendChild(el("span", "pvi-cli-meta", c.wave + " \u00b7 " + c.lines + "L / " + c.bytes + "B (rc=" + c.rc + ")"));
      card.appendChild(top);
      card.appendChild(el("p", "pvi-cli-desc", c.summary));
      card.appendChild(el("pre", "pvi-cli-cmd", c.cmd));

      var btn = el("button", "pvi-cli-copy", "Copy CLI Command");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(c.cmd).catch(function () {});
        }
        announce("sec-status", "Copied command for " + c.name + ".");
      });
      card.appendChild(btn);
      grid.appendChild(card);

      appendTableRow(invTbody, [
        { text: c.name, code: true },
        { text: c.repo_dir + " (" + c.wave + ")", cls: "pvi-mono" },
        { text: c.lines + " / " + c.bytes, cls: "pvi-mono" },
        { text: String(c.rc), cls: c.rc === 0 ? "pvi-tone-ok" : "pvi-tone-warn" },
        { text: c.summary }
      ]);
    });
  }

  /* ================= Exports (Formula-Safe CSV & JSON Blob) ================= */
  function bindExports() {
    var btns = Array.prototype.slice.call(document.querySelectorAll("[data-export][data-lab]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = lab === "print-viewport-lab" ? "pv-status" :
          (lab === "img-srcset-font-lab" ? "img-status" :
            (lab === "nav-nesting-toc-lab" ? "nav-status" : "sec-status"));

        if (fmt === "json") {
          var payload = JSON.stringify({
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            view: lab,
            exported_rows: rows.length,
            rows: rows
          }, null, 2);
          downloadBlob("pf48-" + lab + ".json", payload, "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " rows to pf48-" + lab + ".json.");
        } else {
          var cols = rows.length ? Object.keys(rows[0]) : ["empty"];
          var lines = [cols.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(cols.map(function (c) { return safeCsvCell(r[c]); }).join(","));
          });
          downloadBlob("pf48-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " rows to pf48-" + lab + ".csv (formula-safe).");
        }
      });
    });
  }

  /* ================= ARIA Tabs & Keyboard Nav ================= */
  function bindTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"][data-tab]'));
    function activate(tabEl, focusTab) {
      var targetId = tabEl.getAttribute("data-tab");
      state.activeTab = targetId;
      tabs.forEach(function (t) {
        var isSel = t === tabEl;
        t.setAttribute("aria-selected", isSel ? "true" : "false");
        t.setAttribute("tabindex", isSel ? "0" : "-1");
        var panel = document.getElementById("panel-" + t.getAttribute("data-tab"));
        if (panel) {
          if (isSel) {
            panel.removeAttribute("hidden");
          } else {
            panel.setAttribute("hidden", "");
          }
        }
      });
      if (focusTab) {
        tabEl.focus();
      }
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activate(tab, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = tabs.length - 1;
        } else {
          return;
        }
        ev.preventDefault();
        activate(tabs[nextIdx], true);
      });
    });
  }

  /* ================= Wire Controls & Boot ================= */
  function init() {
    bindTabs();
    bindExports();

    bindChipGroup("data-pv-filter", "pvFilter", renderPrintViewport);
    var pvSearch = document.getElementById("pv-search");
    if (pvSearch) {
      pvSearch.addEventListener("input", function () {
        state.pvSearch = pvSearch.value;
        renderPrintViewport();
      });
    }
    var pvSlider = document.getElementById("pv-contrast-slider");
    var pvVal = document.getElementById("pv-contrast-val");
    if (pvSlider) {
      pvSlider.addEventListener("input", function () {
        state.pvContrastFloor = Number(pvSlider.value);
        var tag = state.pvContrastFloor >= 7.0 ? " (AAA)" : (state.pvContrastFloor >= 4.5 ? " (AA)" : " (UI)");
        if (pvVal) { pvVal.textContent = state.pvContrastFloor.toFixed(1) + ":1" + tag; }
        renderPrintViewport();
      });
    }

    bindChipGroup("data-img-filter", "imgFilter", renderImgSrcsetFont);
    var imgSearch = document.getElementById("img-search");
    if (imgSearch) {
      imgSearch.addEventListener("input", function () {
        state.imgSearch = imgSearch.value;
        renderImgSrcsetFont();
      });
    }
    var imgSlider = document.getElementById("img-tol-slider");
    var imgVal = document.getElementById("img-tol-val");
    if (imgSlider) {
      imgSlider.addEventListener("input", function () {
        state.imgTolGate = Number(imgSlider.value);
        if (imgVal) { imgVal.textContent = state.imgTolGate + (state.imgTolGate === 1 ? " violation" : " violations"); }
        renderImgSrcsetFont();
      });
    }

    bindChipGroup("data-nav-filter", "navFilter", renderNavNestingToc);
    var navSearch = document.getElementById("nav-search");
    if (navSearch) {
      navSearch.addEventListener("input", function () {
        state.navSearch = navSearch.value;
        renderNavNestingToc();
      });
    }
    var navSlider = document.getElementById("nav-depth-slider");
    var navVal = document.getElementById("nav-depth-val");
    if (navSlider) {
      navSlider.addEventListener("input", function () {
        state.navMaxDepth = Number(navSlider.value);
        if (navVal) { navVal.textContent = "H" + state.navMaxDepth + (state.navMaxDepth === 3 ? " (default)" : ""); }
        renderNavNestingToc();
      });
    }

    bindChipGroup("data-sec-filter", "secFilter", renderIframeFormtargetSec);
    var secSearch = document.getElementById("sec-search");
    if (secSearch) {
      secSearch.addEventListener("input", function () {
        state.secSearch = secSearch.value;
        renderIframeFormtargetSec();
      });
    }
    var secSlider = document.getElementById("sec-mode-slider");
    var secVal = document.getElementById("sec-mode-val");
    if (secSlider) {
      secSlider.addEventListener("input", function () {
        state.secStrictMode = Number(secSlider.value);
        var txt = state.secStrictMode === 0 ? "Audit-Only" : (state.secStrictMode === 1 ? "Standard (Errors)" : "Strict Advisories");
        if (secVal) { secVal.textContent = txt; }
        renderIframeFormtargetSec();
      });
    }

    renderPrintViewport();
    renderImgSrcsetFont();
    renderNavNestingToc();
    renderIframeFormtargetSec();
    renderCliDeckAndInventory();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
