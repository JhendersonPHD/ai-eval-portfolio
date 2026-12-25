/* ===========================================================================
   visual-qa-viewport-lab.js — Interactive zero-CDN inline-SVG workbenches
   for site/visual-qa-viewport-lab.html (PF-18 / W41-2).
   Strict textContent-only DOM construction (no raw HTML injection sinks, no inline
   event handlers, zero external fetches).
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.VISUAL_QA_VIEWPORT_LAB_DATA;
  if (!DATA) return;

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    panel3: "#18202d",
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

  var LAB_IDS = [
    "mobile-viewport",
    "contrast-repair",
    "taxonomy-cls",
    "crop-diff-sweep"
  ];

  var state = {
    activeTab: "mobile-viewport",
    mobFilter: "issues",
    mobSearch: "",
    mobSelectedPage: "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
    vdhSelectedIdx: 0,
    ctrDataset: "repair",
    ctrBadge: "ALL",
    repMode: "aa",
    simFg: "warn",
    simBg: "bg",
    simLift: 0,
    taxView: "w242",
    taxSelectedKey: "input",
    cwvMetric: "cls",
    clsSelectedIdx: 6,
    cropBucket: "all",
    diffSelectedRegion: "r04",
    pxThreshold: 0.05
  };

  /* -------------------- DOM & SVG helpers -------------------- */
  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "text") {
          node.textContent = String(v);
        } else if (k === "class") {
          node.className = String(v);
        } else if (k === "style") {
          node.setAttribute("style", String(v));
        } else {
          node.setAttribute(k, v === true ? "" : String(v));
        }
      });
    }
    if (children) {
      children.forEach(function (c) {
        if (c === null || c === undefined || c === false) return;
        node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      });
    }
    return node;
  }

  function s(tag, attrs, children) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined) return;
        if (k === "text") {
          node.textContent = String(v);
        } else {
          node.setAttribute(k, String(v));
        }
      });
    }
    if (children) {
      children.forEach(function (c) {
        if (c === null || c === undefined) return;
        node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      });
    }
    return node;
  }

  function svgOpen(viewW, viewH, titleId, titleText) {
    var svg = s("svg", {
      viewBox: "0 0 " + viewW + " " + viewH,
      width: viewW,
      height: viewH,
      role: "img",
      "aria-labelledby": titleId
    });
    svg.appendChild(s("title", { id: titleId, text: titleText }));
    return svg;
  }

  function clearNode(node) {
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function renderKpis(container, items) {
    clearNode(container);
    items.forEach(function (it) {
      var valCls = "vql-kpi-val" + (it.tone ? " vql-kpi-val--" + it.tone : "");
      container.appendChild(el("div", { class: "vql-kpi" }, [
        el("span", { class: "vql-kpi-label", text: it.label }),
        el("span", { class: valCls, text: it.value })
      ]));
    });
  }

  function buildTable(headers, rows, numericCols) {
    var numSet = numericCols || {};
    var thead = el("thead", null, [
      el("tr", null, headers.map(function (h) {
        return el("th", { text: h });
      }))
    ]);
    var tbody = el("tbody", null, rows.map(function (r) {
      return el("tr", null, r.map(function (cell, idx) {
        var attrs = numSet[idx] ? { class: "num" } : {};
        if (cell && typeof cell === "object" && cell.text !== undefined) {
          if (cell.cls) attrs.class = (attrs.class ? attrs.class + " " : "") + cell.cls;
          return el("td", attrs, [String(cell.text)]);
        }
        return el("td", attrs, [cell === null || cell === undefined ? "—" : String(cell)]);
      }));
    }));
    return el("table", { class: "vql-table" }, [thead, tbody]);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (!node) return;
    node.textContent = msg;
    window.clearTimeout(node._timer);
    node._timer = window.setTimeout(function () {
      node.textContent = "";
    }, 3500);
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
    }, 500);
  }

  function csvEscape(v) {
    var str = v === null || v === undefined ? "" : String(v);
    if (/[",\n\r]/.test(str)) {
      return "\"" + str.replace(/"/g, "\"\"") + "\"";
    }
    return str;
  }

  function toCsv(headers, rows) {
    var lines = [headers.map(csvEscape).join(",")];
    rows.forEach(function (r) {
      lines.push(r.map(csvEscape).join(","));
    });
    return lines.join("\n") + "\n";
  }

  function shortLabel(str, max) {
    if (!str) return "";
    return str.length > max ? str.slice(0, max - 1) + "\u2026" : str;
  }

  /* -------------------- WCAG 2.1 math -------------------- */
  function hexToRgb(hex) {
    var clean = String(hex || "").replace("#", "");
    if (clean.length === 3) {
      clean = clean[0] + clean[0] + clean[1] + clean[1] + clean[2] + clean[2];
    }
    var n = parseInt(clean, 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }

  function rgbToHex(r, g, b) {
    function h(x) {
      var v = Math.max(0, Math.min(255, Math.round(x)));
      return (v < 16 ? "0" : "") + v.toString(16);
    }
    return "#" + h(r) + h(g) + h(b);
  }

  function blendTowardWhite(hex, pct) {
    var rgb = hexToRgb(hex);
    var t = Math.max(0, Math.min(1, pct / 100));
    return rgbToHex(
      rgb.r + (255 - rgb.r) * t,
      rgb.g + (255 - rgb.g) * t,
      rgb.b + (255 - rgb.b) * t
    );
  }

  function relLum(hex) {
    var rgb = hexToRgb(hex);
    function ch(v) {
      var srgb = v / 255;
      return srgb <= 0.03928 ? srgb / 12.92 : Math.pow((srgb + 0.055) / 1.055, 2.4);
    }
    return 0.2126 * ch(rgb.r) + 0.7152 * ch(rgb.g) + 0.0722 * ch(rgb.b);
  }

  function contrastRatio(hex1, hex2) {
    var l1 = relLum(hex1);
    var l2 = relLum(hex2);
    var hi = Math.max(l1, l2);
    var lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }

  function wcagBadge(ratio) {
    if (ratio >= 7.0) return "AAA";
    if (ratio >= 4.5) return "AA";
    if (ratio >= 3.0) return "LARGE-AA";
    return "NONE";
  }

  function badgeColor(badge) {
    if (badge === "AAA") return COLORS.em;
    if (badge === "AA") return COLORS.cy;
    if (badge === "LARGE-AA") return COLORS.am;
    return COLORS.rd;
  }

  /* -------------------- Tabs & keyboard nav -------------------- */
  function activateTab(tabId, focusTab) {
    if (LAB_IDS.indexOf(tabId) === -1) return;
    state.activeTab = tabId;
    LAB_IDS.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var on = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", on ? "true" : "false");
        btn.setAttribute("tabindex", on ? "0" : "-1");
        if (on && focusTab) btn.focus();
      }
      if (panel) {
        if (on) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "");
      }
    });
  }

  function wireTabs() {
    var tabs = document.querySelectorAll('[role="tab"][data-tab]');
    tabs.forEach(function (btn) {
      btn.addEventListener("click", function () {
        activateTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
        var idx = LAB_IDS.indexOf(btn.getAttribute("data-tab"));
        if (idx === -1) return;
        var next = null;
        if (ev.key === "ArrowRight") next = LAB_IDS[(idx + 1) % LAB_IDS.length];
        else if (ev.key === "ArrowLeft") next = LAB_IDS[(idx - 1 + LAB_IDS.length) % LAB_IDS.length];
        else if (ev.key === "Home") next = LAB_IDS[0];
        else if (ev.key === "End") next = LAB_IDS[LAB_IDS.length - 1];
        if (next) {
          ev.preventDefault();
          activateTab(next, true);
        }
      });
    });
  }

  /* -------------------- LAB 01: Mobile 390 & Density Heatmap -------------------- */
  function filteredMobilePages() {
    var q = state.mobSearch.trim().toLowerCase();
    return DATA.mobile_390_audit.pages.filter(function (p) {
      if (q && p.page.toLowerCase().indexOf(q) === -1) return false;
      if (state.mobFilter === "issues") return !p.clean;
      if (state.mobFilter === "tap") return p.tap_violations_count > 0;
      if (state.mobFilter === "overflow") return p.page_overflow || p.uncontained_count > 0;
      if (state.mobFilter === "clean") return p.clean;
      return true;
    });
  }

  function renderMobileDetail(pageObj) {
    var box = document.getElementById("mob-detail");
    clearNode(box);
    if (!pageObj) {
      box.textContent = "Select a page bar above to inspect its w242 mobile 390x844 metrics.";
      return;
    }
    var status = pageObj.clean ? "CLEAN" : "ISSUE";
    box.appendChild(el("strong", { text: pageObj.page }));
    box.appendChild(document.createTextNode(
      "  [" + status + "] · doc " + pageObj.width + "×" + pageObj.height + "px" +
      " · overflow: " + (pageObj.page_overflow ? "YES" : "no") +
      " · uncontained: " + pageObj.uncontained_count +
      " · tap checks: " + pageObj.tap_passed + "/" + pageObj.tap_checked +
      " (" + pageObj.tap_violations_count + " violations)" +
      " · console errors: " + pageObj.console_errors_count
    ));
    if (pageObj.page === "oss-tools/rag-injection-fuzz/rag-attack-matrix.html") {
      box.appendChild(el("div", {
        style: "margin-top:6px;color:" + COLORS.em,
        text: "Post-w242 update: commit 4324f01 added @media (max-width:720px) min-height/min-width 44px; live 390×844 Playwright reports 0 controls <44px and 0px overflow."
      }));
    } else if (pageObj.sample_violations && pageObj.sample_violations.length) {
      var list = pageObj.sample_violations.map(function (v) {
        return v.desc + " (" + v.width + "×" + v.height + "px" + (v.text ? ", \"" + v.text + "\"" : "") + ")";
      }).join("; ");
      box.appendChild(el("div", {
        style: "margin-top:6px;color:" + COLORS.fg3,
        text: "Sample violations: " + list
      }));
    }
  }

  function renderMobileAudit() {
    var m = DATA.mobile_390_audit;
    var rows = filteredMobilePages();
    renderKpis(document.getElementById("mob-kpis"), [
      { label: "Shown Pages", value: rows.length + " / " + m.summary.pages, tone: "cy" },
      { label: "Clean Pages", value: m.pages_clean + "/" + m.summary.pages, tone: "em" },
      { label: "Tap Viol (w242)", value: String(m.summary.tap_violations), tone: "rd" },
      { label: "Overflow / Uncont", value: m.summary.page_overflow + " / " + m.summary.uncontained, tone: "am" }
    ]);

    // Sort worst first, show up to 14 bars in SVG so every label stays legible
    var sorted = rows.slice().sort(function (a, b) {
      var scoreA = a.tap_violations_count * 2 + a.uncontained_count * 5 + (a.page_overflow ? 25 : 0);
      var scoreB = b.tap_violations_count * 2 + b.uncontained_count * 5 + (b.page_overflow ? 25 : 0);
      if (scoreB !== scoreA) return scoreB - scoreA;
      return a.page.localeCompare(b.page);
    });
    var shown = sorted.slice(0, 14);
    var chartWrap = document.getElementById("mob-bars-chart");
    clearNode(chartWrap);

    if (!shown.length) {
      chartWrap.appendChild(el("p", { class: "vql-sub", text: "No pages match the current filter." }));
    } else {
      var rowH = 24;
      var padL = 228;
      var padR = 54;
      var padT = 26;
      var barW = 290;
      var vw = padL + barW + padR;
      var vh = padT + shown.length * rowH + 18;
      var maxVal = Math.max(1, shown.reduce(function (acc, r) {
        return Math.max(acc, r.tap_violations_count + r.uncontained_count + (r.page_overflow ? 5 : 0));
      }, 1));

      var svg = svgOpen(vw, vh, "mob-bars-title", "Mobile 390x844 tap violations and overflow count per page");
      svg.appendChild(s("text", { x: padL, y: 15, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", text: "Top " + shown.length + " matching pages (click bar for details)" }));

      shown.forEach(function (p, i) {
        var y = padT + i * rowH;
        var issueVal = p.tap_violations_count + p.uncontained_count + (p.page_overflow ? 5 : 0);
        var w = p.clean ? 6 : Math.max(10, (issueVal / maxVal) * barW);
        var fill = p.tap_violations_count > 0 ? COLORS.rd : (p.page_overflow || p.uncontained_count > 0 ? COLORS.am : COLORS.em);
        var isSel = state.mobSelectedPage === p.page;

        var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": p.page + " " + issueVal + " issues" });
        g.appendChild(s("rect", {
          x: 2, y: y - 1, width: vw - 4, height: rowH - 2, rx: 4,
          fill: isSel ? "rgba(58,214,242,0.12)" : "transparent",
          stroke: isSel ? COLORS.cy : "none",
          "stroke-width": isSel ? 1 : 0
        }));
        g.appendChild(s("text", {
          x: padL - 8, y: y + 14, "text-anchor": "end", fill: isSel ? COLORS.fg : COLORS.fg2,
          "font-size": 10.5, "font-family": "ui-monospace, monospace",
          text: shortLabel(p.page, 31)
        }));
        g.appendChild(s("rect", {
          x: padL, y: y + 3, width: w, height: rowH - 8, rx: 4, fill: fill, opacity: isSel ? 1 : 0.85
        }));
        var lbl = p.clean ? "ok" : (p.tap_violations_count + "t" + (p.uncontained_count ? " " + p.uncontained_count + "u" : "") + (p.page_overflow ? " ov" : ""));
        g.appendChild(s("text", {
          x: padL + w + 6, y: y + 14, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace", text: lbl
        }));

        function pick() {
          state.mobSelectedPage = p.page;
          renderMobileAudit();
        }
        g.addEventListener("click", pick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
        svg.appendChild(g);
      });
      chartWrap.appendChild(svg);
    }

    var selObj = m.pages.find(function (x) { return x.page === state.mobSelectedPage; }) || rows[0] || null;
    renderMobileDetail(selObj);
  }

  function renderDensityHeatmap() {
    var vdh = DATA.viewport_density_heatmap;
    renderKpis(document.getElementById("vdh-kpis"), [
      { label: "Total Clicks", value: String(vdh.census.clicks_total), tone: "cy" },
      { label: "Overall Miss", value: (vdh.census.overall_rate * 100).toFixed(1) + "%", tone: "am" },
      { label: "Worst Cell", value: (vdh.census.worst_rate * 100).toFixed(1) + "%", tone: "rd" }
    ]);

    var sizes = ["micro", "small", "target", "large"];
    var viewports = ["mobile", "tablet", "desktop"];
    var cellMap = {};
    vdh.cells.forEach(function (c, i) {
      cellMap[c.size_bucket + "|" + c.viewport_bucket] = { cell: c, idx: i };
    });

    var padL = 82;
    var padT = 36;
    var cellW = 132;
    var cellH = 62;
    var gap = 8;
    var vw = padL + viewports.length * (cellW + gap) + 16;
    var vh = padT + sizes.length * (cellH + gap) + 18;
    var svg = svgOpen(vw, vh, "vdh-heatmap-title", "Viewport density click error rate heatmap across 4 size buckets and 3 viewports");

    viewports.forEach(function (vp, ci) {
      svg.appendChild(s("text", {
        x: padL + ci * (cellW + gap) + cellW / 2, y: 22, "text-anchor": "middle",
        fill: COLORS.fg, "font-size": 12, "font-weight": "700", "font-family": "ui-monospace, monospace",
        text: vp
      }));
    });

    sizes.forEach(function (sz, ri) {
      svg.appendChild(s("text", {
        x: padL - 10, y: padT + ri * (cellH + gap) + cellH / 2 + 4, "text-anchor": "end",
        fill: COLORS.fg2, "font-size": 11.5, "font-weight": "600", "font-family": "ui-monospace, monospace",
        text: sz
      }));
      viewports.forEach(function (vp, ci) {
        var entry = cellMap[sz + "|" + vp];
        if (!entry) return;
        var c = entry.cell;
        var x = padL + ci * (cellW + gap);
        var y = padT + ri * (cellH + gap);
        var isSel = state.vdhSelectedIdx === entry.idx;
        var bandFill = c.rate === null ? COLORS.panel3 :
          c.band === "red" ? "rgba(255,123,137,0.32)" :
          c.band === "orange" ? "rgba(247,185,85,0.28)" :
          c.band === "amber" ? "rgba(247,185,85,0.16)" :
          "rgba(62,224,168,0.22)";
        var stroke = isSel ? COLORS.cy : (c.rate === null ? COLORS.line2 :
          c.band === "red" ? COLORS.rd :
          c.band === "green" ? COLORS.em : COLORS.am);

        var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": sz + " " + vp + " miss rate " + (c.rate === null ? "N/A" : (c.rate * 100).toFixed(1) + "%") });
        g.appendChild(s("rect", { x: x, y: y, width: cellW, height: cellH, rx: 9, fill: bandFill, stroke: stroke, "stroke-width": isSel ? 2.4 : 1.2 }));
        g.appendChild(s("text", {
          x: x + cellW / 2, y: y + 27, "text-anchor": "middle", fill: COLORS.fg,
          "font-size": 16, "font-weight": "700", "font-family": "ui-monospace, monospace",
          text: c.rate === null ? "N/A" : (c.rate * 100).toFixed(1) + "%"
        }));
        g.appendChild(s("text", {
          x: x + cellW / 2, y: y + 46, "text-anchor": "middle", fill: COLORS.fg2,
          "font-size": 10.5, "font-family": "ui-monospace, monospace",
          text: c.misses + "/" + c.clicks + " misses"
        }));
        function pick() {
          state.vdhSelectedIdx = entry.idx;
          renderDensityHeatmap();
        }
        g.addEventListener("click", pick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
        svg.appendChild(g);
      });
    });

    var wrap = document.getElementById("vdh-heatmap-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    var sel = vdh.cells[state.vdhSelectedIdx] || vdh.cells[0];
    var det = document.getElementById("vdh-detail");
    clearNode(det);
    det.appendChild(el("strong", { text: sel.size_bucket + " × " + sel.viewport_bucket }));
    det.appendChild(document.createTextNode(
      "  · band: " + sel.band.toUpperCase() +
      " · miss rate: " + (sel.rate === null ? "N/A (0 clicks)" : (sel.rate * 100).toFixed(1) + "%") +
      " (" + sel.misses + " misses / " + sel.clicks + " clicks)" +
      " · schema: " + vdh.schema
    ));
  }

  function renderMobileTable() {
    var box = document.getElementById("mob-table");
    clearNode(box);
    var rows = DATA.mobile_390_audit.pages.map(function (p) {
      return [
        p.page,
        p.clean ? { text: "CLEAN", cls: "vql-pill-pass" } : { text: "ISSUE", cls: "vql-pill-fail" },
        p.width + "×" + p.height,
        p.tap_passed + "/" + p.tap_checked,
        p.tap_violations_count,
        p.uncontained_count,
        p.page_overflow ? "yes" : "no"
      ];
    });
    box.appendChild(buildTable(
      ["Page", "Status", "Doc px", "Tap Passed", "Tap Viol", "Uncont", "Overflow"],
      rows,
      { 4: true, 5: true }
    ));
  }

  /* -------------------- LAB 02: Contrast Matrix & Repair Simulator -------------------- */
  function getActiveContrastData() {
    if (state.ctrDataset === "theme") {
      var t = DATA.theme_contrast_matrix;
      var flat = [];
      t.matrix.forEach(function (row) {
        row.forEach(function (cell) { flat.push(cell); });
      });
      return {
        colors: t.colors,
        cells: flat,
        counts: {
          AAA: t.badge_counts.AAA || 0,
          AA: t.badge_counts.AA || 0,
          "LARGE-AA": t.badge_counts["LARGE-AA"] || 0,
          NONE: t.badge_counts.NONE || 0
        }
      };
    }
    var r = DATA.palette_contrast_repair;
    return {
      colors: r.colors,
      cells: r.matrix,
      counts: {
        AAA: r.counts.badge_AAA || 0,
        AA: r.counts.badge_AA || 0,
        "LARGE-AA": r.counts.badge_LARGE || 0,
        NONE: r.counts.badge_NONE || 0
      }
    };
  }

  function populateContrastSelects() {
    var ds = DATA.palette_contrast_repair;
    var fgSel = document.getElementById("sim-fg");
    var bgSel = document.getElementById("sim-bg");
    clearNode(fgSel);
    clearNode(bgSel);
    ds.colors.forEach(function (c) {
      fgSel.appendChild(el("option", { value: c.name, text: c.name + " (" + c.hex + ")" }));
      bgSel.appendChild(el("option", { value: c.name, text: c.name + " (" + c.hex + ")" }));
    });
    fgSel.value = state.simFg;
    bgSel.value = state.simBg;
  }

  function renderContrastMatrix() {
    var active = getActiveContrastData();
    var total = active.cells.length;
    var matching = state.ctrBadge === "ALL" ? total : active.cells.filter(function (c) { return c.badge === state.ctrBadge; }).length;
    renderKpis(document.getElementById("ctr-kpis"), [
      { label: "Pairs Shown", value: matching + " / " + total, tone: "cy" },
      { label: "AAA (>=7:1)", value: String(active.counts.AAA), tone: "em" },
      { label: "AA (>=4.5:1)", value: String(active.counts.AA), tone: "cy" },
      { label: "NONE (<3:1)", value: String(active.counts.NONE), tone: "rd" }
    ]);

    var names = active.colors.map(function (c) { return c.name; });
    var n = names.length;
    var lookup = {};
    active.cells.forEach(function (c) {
      lookup[c.fg + "|" + c.bg] = c;
    });

    var padL = 68;
    var padT = 56;
    var cell = n === 10 ? 46 : 51;
    var gap = 4;
    var vw = padL + n * (cell + gap) + 12;
    var vh = padT + n * (cell + gap) + 12;
    var svg = svgOpen(vw, vh, "ctr-matrix-title", "WCAG contrast ratio matrix for dark theme tokens");

    names.forEach(function (nm, ci) {
      var cx = padL + ci * (cell + gap) + cell / 2;
      svg.appendChild(s("text", {
        x: cx, y: padT - 10, "text-anchor": "start",
        fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace",
        transform: "rotate(-35 " + cx + " " + (padT - 10) + ")",
        text: nm
      }));
    });

    names.forEach(function (fgName, ri) {
      svg.appendChild(s("text", {
        x: padL - 8, y: padT + ri * (cell + gap) + cell / 2 + 4, "text-anchor": "end",
        fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace",
        text: fgName
      }));
      names.forEach(function (bgName, ci) {
        var c = lookup[fgName + "|" + bgName];
        if (!c) return;
        var match = state.ctrBadge === "ALL" || c.badge === state.ctrBadge;
        var x = padL + ci * (cell + gap);
        var y = padT + ri * (cell + gap);
        var bc = badgeColor(c.badge);
        var isSel = state.simFg === fgName && state.simBg === bgName;
        var fill = match ? (
          c.badge === "AAA" ? "rgba(62,224,168,0.28)" :
          c.badge === "AA" ? "rgba(58,214,242,0.26)" :
          c.badge === "LARGE-AA" ? "rgba(247,185,85,0.24)" :
          "rgba(255,123,137,0.16)"
        ) : COLORS.panel2;

        var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": fgName + " on " + bgName + " ratio " + c.ratio.toFixed(2) + " " + c.badge });
        g.appendChild(s("rect", {
          x: x, y: y, width: cell, height: cell, rx: 6,
          fill: fill, stroke: isSel ? COLORS.fg : (match ? bc : COLORS.line),
          "stroke-width": isSel ? 2.2 : 1, opacity: match ? 1 : 0.35
        }));
        g.appendChild(s("text", {
          x: x + cell / 2, y: y + cell / 2 + 3, "text-anchor": "middle",
          fill: match ? COLORS.fg : COLORS.fg3,
          "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace",
          opacity: match ? 1 : 0.35,
          text: c.ratio.toFixed(1)
        }));
        function pick() {
          state.simFg = fgName;
          state.simBg = bgName;
          state.simLift = 0;
          document.getElementById("sim-fg").value = fgName;
          document.getElementById("sim-bg").value = bgName;
          document.getElementById("sim-lift").value = "0";
          renderContrastMatrix();
          renderContrastSimulator();
        }
        g.addEventListener("click", pick);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            pick();
          }
        });
        svg.appendChild(g);
      });
    });

    var wrap = document.getElementById("ctr-matrix-chart");
    clearNode(wrap);
    wrap.appendChild(svg);
  }

  function renderRepairBars() {
    var reps = DATA.palette_contrast_repair.repairs;
    var padL = 74;
    var padR = 72;
    var padT = 24;
    var rowH = 30;
    var barW = 330;
    var vw = padL + barW + padR;
    var vh = padT + reps.length * rowH + 22;
    var maxR = 16;

    var svg = svgOpen(vw, vh, "rep-bars-title", "WCAG contrast repair ratios on #0d1b2a canvas");
    // AA & AAA guide lines
    [
      { r: 4.5, label: "AA 4.5", color: COLORS.cy },
      { r: 7.0, label: "AAA 7.0", color: COLORS.em }
    ].forEach(function (g) {
      var gx = padL + (g.r / maxR) * barW;
      svg.appendChild(s("line", { x1: gx, y1: padT - 4, x2: gx, y2: vh - 20, stroke: g.color, "stroke-dasharray": "4 3", "stroke-width": 1.2, opacity: 0.7 }));
      svg.appendChild(s("text", { x: gx, y: 14, "text-anchor": "middle", fill: g.color, "font-size": 9.5, "font-family": "ui-monospace, monospace", text: g.label }));
    });

    reps.forEach(function (rep, i) {
      var y = padT + i * rowH;
      var activeHex = state.repMode === "original" ? rep.hex : (state.repMode === "aa" ? rep.aa_hex : rep.aaa_hex);
      var activeRatio = state.repMode === "original" ? rep.ratio : (state.repMode === "aa" ? rep.aa_ratio : rep.aaa_ratio);
      var bdg = wcagBadge(activeRatio);
      var w = Math.max(8, (activeRatio / maxR) * barW);

      svg.appendChild(s("text", { x: padL - 10, y: y + 17, "text-anchor": "end", fill: COLORS.fg2, "font-size": 11, "font-family": "ui-monospace, monospace", text: rep.name }));
      svg.appendChild(s("rect", { x: padL, y: y + 5, width: w, height: 18, rx: 4, fill: activeHex, stroke: COLORS.line2, "stroke-width": 0.8 }));
      svg.appendChild(s("text", {
        x: padL + w + 7, y: y + 17, fill: badgeColor(bdg),
        "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace",
        text: activeRatio.toFixed(2) + " " + bdg
      }));
    });

    var wrap = document.getElementById("rep-bars-chart");
    clearNode(wrap);
    wrap.appendChild(svg);
  }

  function renderContrastSimulator() {
    var colorMap = {};
    DATA.palette_contrast_repair.colors.forEach(function (c) {
      colorMap[c.name] = c.hex;
    });
    var baseFg = colorMap[state.simFg] || "#8fa3b8";
    var bgHex = colorMap[state.simBg] || "#0d1b2a";
    var fgHex = state.simLift > 0 ? blendTowardWhite(baseFg, state.simLift) : baseFg;
    var ratio = contrastRatio(fgHex, bgHex);
    var bdg = wcagBadge(ratio);

    document.getElementById("sim-lift-val").textContent = state.simLift + "% (" + fgHex + ")";
    var preview = document.getElementById("sim-preview");
    preview.setAttribute("style", "background:" + bgHex + ";color:" + fgHex + ";");
    var meta = document.getElementById("sim-meta");
    meta.textContent = "Live WCAG 2.1: " + state.simFg + " (" + fgHex + ") on " + state.simBg + " (" + bgHex + ") = " + ratio.toFixed(2) + ":1 -> " + bdg;
  }

  function renderContrastTable() {
    var box = document.getElementById("ctr-table");
    clearNode(box);
    var rows = DATA.palette_contrast_repair.repairs.map(function (r) {
      return [
        r.name,
        r.hex,
        r.ratio.toFixed(2) + ":1",
        r.badge,
        r.aa_hex + " (" + r.aa_ratio.toFixed(2) + ":1)",
        r.aaa_hex + " (" + r.aaa_ratio.toFixed(2) + ":1)",
        r.verdict === "repaired" ? { text: "repaired", cls: "vql-pill-warn" } : { text: "pass", cls: "vql-pill-pass" }
      ];
    });
    box.appendChild(buildTable(
      ["Token", "Original Hex", "Orig Ratio", "Orig Badge", "AA Repair", "AAA Repair", "Verdict"],
      rows,
      { 2: true }
    ));
  }

  /* -------------------- LAB 03: Taxonomy Treemap & CLS Scorecard -------------------- */
  function getTaxonomyItems() {
    if (state.taxView === "w242") {
      var m = DATA.mobile_390_audit;
      var items = [];
      Object.keys(m.tap_violation_by_tag).forEach(function (k) {
        items.push({ key: k, label: "tap<" + k + ">", count: m.tap_violation_by_tag[k], color: COLORS.rd, kind: "tap-violation" });
      });
      if (m.summary.uncontained) {
        items.push({ key: "uncontained", label: "uncontained", count: m.summary.uncontained, color: COLORS.am, kind: "layout" });
      }
      if (m.summary.page_overflow) {
        items.push({ key: "page_overflow", label: "page_overflow", count: m.summary.page_overflow, color: COLORS.pu, kind: "layout" });
      }
      return {
        items: items.sort(function (a, b) { return b.count - a.count; }),
        totalLabel: "186 findings",
        badgeNote: "w242 SITE-AUDIT (N = 88 pages, 0 console errors)"
      };
    }
    if (state.taxView === "vqa16") {
      var v = DATA.visual_qa_playwright;
      var grp = {};
      Object.keys(v.per_page).forEach(function (k) {
        var sc = v.per_page[k].scrollable_info || 0;
        if (sc > 0) {
          var pg = k.replace(/^mobile:|^desktop:/, "").replace(/^case-studies\//, "cs/");
          grp[pg] = (grp[pg] || 0) + sc;
        }
      });
      var list = Object.keys(grp).map(function (pg) {
        return { key: pg, label: pg.replace(".html", ""), count: grp[pg], color: COLORS.cy, kind: "scrollable-info" };
      }).sort(function (a, b) { return b.count - a.count; });
      return {
        items: list,
        totalLabel: "131 info",
        badgeNote: "16-page Playwright audit (32 sweeps, 0 hard violations)"
      };
    }
    var tax = DATA.visual_qa_error_taxonomy;
    return {
      items: tax.mobile_scrollable_nodes.map(function (n, idx) {
        return {
          key: n.group,
          label: n.group,
          count: n.count,
          color: idx % 2 === 0 ? COLORS.cy : COLORS.pu,
          kind: "mobile-scrollable-node"
        };
      }),
      totalLabel: "12 info nodes",
      badgeNote: "index.html desktop+mobile audit (0 hard violations)"
    };
  }

  function layoutTreemap(items, x, y, w, h) {
    // Clean recursive slice-and-dice proportional layout (deterministic, zero external libs)
    var out = [];
    function split(list, rx, ry, rw, rh, horiz) {
      if (!list.length) return;
      if (list.length === 1) {
        out.push({ item: list[0], x: rx, y: ry, w: rw, h: rh });
        return;
      }
      var sum = list.reduce(function (a, b) { return a + b.count; }, 0) || 1;
      var half = sum / 2;
      var acc = 0;
      var idx = 0;
      for (var i = 0; i < list.length - 1; i++) {
        acc += list[i].count;
        idx = i + 1;
        if (acc >= half) break;
      }
      var left = list.slice(0, idx);
      var right = list.slice(idx);
      var frac = left.reduce(function (a, b) { return a + b.count; }, 0) / sum;
      if (horiz) {
        var lw = rw * frac;
        split(left, rx, ry, lw, rh, !horiz);
        split(right, rx + lw, ry, rw - lw, rh, !horiz);
      } else {
        var lh = rh * frac;
        split(left, rx, ry, rw, lh, !horiz);
        split(right, rx, ry + lh, rw, rh - lh, !horiz);
      }
    }
    split(items, x, y, w, h, w >= h);
    return out;
  }

  function renderTaxonomyTreemap() {
    var payload = getTaxonomyItems();
    var total = payload.items.reduce(function (a, b) { return a + b.count; }, 0);
    renderKpis(document.getElementById("tax-kpis"), [
      { label: "Total Count", value: String(total), tone: state.taxView === "w242" ? "rd" : "cy" },
      { label: "Categories", value: String(payload.items.length), tone: "pu" },
      { label: "Hard Errors (16pg)", value: "0", tone: "em" },
      { label: "Sweeps", value: "32 + 2", tone: "cy" }
    ]);

    var vw = 560;
    var vh = 280;
    var rects = layoutTreemap(payload.items, 4, 4, vw - 8, vh - 8);
    var svg = svgOpen(vw, vh, "tax-treemap-title", "Visual QA error taxonomy proportional treemap");

    var selExists = payload.items.some(function (it) { return it.key === state.taxSelectedKey; });
    if (!selExists && payload.items.length) state.taxSelectedKey = payload.items[0].key;

    rects.forEach(function (r) {
      var pad = 2;
      var rx = r.x + pad;
      var ry = r.y + pad;
      var rw = Math.max(4, r.w - pad * 2);
      var rh = Math.max(4, r.h - pad * 2);
      var isSel = state.taxSelectedKey === r.item.key;
      var share = total ? ((r.item.count / total) * 100).toFixed(1) : "0.0";

      var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": r.item.label + " count " + r.item.count + " (" + share + "%)" });
      g.appendChild(s("rect", {
        x: rx, y: ry, width: rw, height: rh, rx: 6,
        fill: r.item.color, "fill-opacity": isSel ? 0.34 : 0.2,
        stroke: isSel ? COLORS.fg : r.item.color, "stroke-width": isSel ? 2.2 : 1.1
      }));
      if (rw >= 62 && rh >= 32) {
        g.appendChild(s("text", {
          x: rx + 8, y: ry + 18, fill: COLORS.fg, "font-size": 11, "font-weight": "700",
          "font-family": "ui-monospace, monospace",
          text: shortLabel(r.item.label, Math.floor((rw - 12) / 6.8))
        }));
        g.appendChild(s("text", {
          x: rx + 8, y: ry + 34, fill: COLORS.fg2, "font-size": 10.5,
          "font-family": "ui-monospace, monospace",
          text: r.item.count + " (" + share + "%)"
        }));
      }
      function pick() {
        state.taxSelectedKey = r.item.key;
        renderTaxonomyTreemap();
      }
      g.addEventListener("click", pick);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          pick();
        }
      });
      svg.appendChild(g);
    });

    var wrap = document.getElementById("tax-treemap-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    var sel = payload.items.find(function (it) { return it.key === state.taxSelectedKey; }) || payload.items[0];
    var det = document.getElementById("tax-detail");
    clearNode(det);
    if (sel) {
      det.appendChild(el("strong", { text: sel.label }));
      det.appendChild(document.createTextNode(
        "  · count: " + sel.count +
        " (" + ((sel.count / Math.max(1, total)) * 100).toFixed(1) + "% share)" +
        " · kind: " + sel.kind +
        " · source: " + payload.badgeNote
      ));
    }
  }

  function renderClsScorecard() {
    var c = DATA.multi_viewport_cls_scorecard;
    var m = state.cwvMetric;
    var cfg = m === "cls"
      ? { label: "CLS", max: 0.36, good: 0.1, ni: 0.25, unit: "", fmt: function (v) { return v.toFixed(2); } }
      : m === "inp_ms"
      ? { label: "INP", max: 780, good: 200, ni: 500, unit: " ms", fmt: function (v) { return Math.round(v) + "ms"; } }
      : { label: "LCP", max: 5600, good: 2500, ni: 4000, unit: " ms", fmt: function (v) { return Math.round(v) + "ms"; } };

    renderKpis(document.getElementById("cls-kpis"), [
      { label: "Good Rows", value: String(c.census.row_verdicts.good), tone: "em" },
      { label: "Needs Impr.", value: String(c.census.row_verdicts.ni), tone: "am" },
      { label: "Poor Rows", value: String(c.census.row_verdicts.poor), tone: "rd" }
    ]);

    var padL = 122;
    var padR = 64;
    var padT = 26;
    var rowH = 27;
    var barW = 310;
    var vw = padL + barW + padR;
    var vh = padT + c.rows.length * rowH + 22;
    var svg = svgOpen(vw, vh, "cls-bars-title", "Multi-viewport Core Web Vitals scorecard bars for " + cfg.label);

    [
      { val: cfg.good, label: "good", color: COLORS.em },
      { val: cfg.ni, label: "poor", color: COLORS.rd }
    ].forEach(function (g) {
      var gx = padL + (g.val / cfg.max) * barW;
      svg.appendChild(s("line", { x1: gx, y1: padT - 6, x2: gx, y2: vh - 20, stroke: g.color, "stroke-dasharray": "4 3", "stroke-width": 1.1, opacity: 0.75 }));
      svg.appendChild(s("text", { x: gx, y: 14, "text-anchor": "middle", fill: g.color, "font-size": 9.5, "font-family": "ui-monospace, monospace", text: g.label + " " + cfg.fmt(g.val) }));
    });

    c.rows.forEach(function (r, idx) {
      var y = padT + idx * rowH;
      var val = r.readings[m];
      var status = r.cells[m];
      var w = Math.max(8, (val / cfg.max) * barW);
      var fill = status === "good" ? COLORS.em : (status === "ni" ? COLORS.am : COLORS.rd);
      var isSel = state.clsSelectedIdx === idx;
      var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": r.route + " " + r.viewport + " " + cfg.label + " " + cfg.fmt(val) + " " + status });
      g.appendChild(s("rect", {
        x: 2, y: y, width: vw - 4, height: rowH - 2, rx: 4,
        fill: isSel ? "rgba(58,214,242,0.12)" : "transparent",
        stroke: isSel ? COLORS.cy : "none"
      }));
      g.appendChild(s("text", {
        x: padL - 8, y: y + 16, "text-anchor": "end", fill: COLORS.fg2,
        "font-size": 10.5, "font-family": "ui-monospace, monospace",
        text: r.route + " · " + r.viewport
      }));
      g.appendChild(s("rect", { x: padL, y: y + 5, width: w, height: 15, rx: 4, fill: fill, opacity: isSel ? 1 : 0.88 }));
      g.appendChild(s("text", { x: padL + w + 6, y: y + 16, fill: fill, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace", text: cfg.fmt(val) }));
      function pick() {
        state.clsSelectedIdx = idx;
        renderClsScorecard();
      }
      g.addEventListener("click", pick);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          pick();
        }
      });
      svg.appendChild(g);
    });

    var wrap = document.getElementById("cls-bars-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    var sel = c.rows[state.clsSelectedIdx] || c.rows[0];
    var det = document.getElementById("cls-detail");
    clearNode(det);
    det.appendChild(el("strong", { text: sel.route + " (" + sel.viewport + ")" }));
    det.appendChild(document.createTextNode(
      "  · verdict: " + sel.verdict.toUpperCase() +
      " · CLS: " + sel.readings.cls.toFixed(2) +
      " · INP: " + sel.readings.inp_ms + " ms" +
      " · LCP: " + sel.readings.lcp_ms + " ms"
    ));
  }

  function renderTaxonomyTable() {
    var box = document.getElementById("tax-table");
    clearNode(box);
    var rows = DATA.multi_viewport_cls_scorecard.rows.map(function (r) {
      return [
        "CWV: " + r.route,
        r.viewport,
        r.readings.cls.toFixed(2),
        r.readings.inp_ms + " ms",
        r.readings.lcp_ms + " ms",
        { text: r.verdict.toUpperCase(), cls: r.verdict === "good" ? "vql-pill-pass" : (r.verdict === "ni" ? "vql-pill-warn" : "vql-pill-fail") }
      ];
    });
    Object.keys(DATA.visual_qa_playwright.per_page).sort().forEach(function (k) {
      var p = DATA.visual_qa_playwright.per_page[k];
      rows.push([
        "Audit: " + k,
        k.startsWith("mobile:") ? "390×844" : "1440×900",
        "err=" + p.console_errors,
        "ov=" + (p.page_overflow ? 1 : 0),
        "info=" + p.scrollable_info,
        { text: "CLEAN", cls: "vql-pill-pass" }
      ]);
    });
    box.appendChild(buildTable(
      ["Item", "Viewport", "CLS / Err", "INP / Ov", "LCP / Info", "Verdict"],
      rows,
      { 2: true, 3: true, 4: true }
    ));
  }

  /* -------------------- LAB 04: Crop Coverage, Diff Regions & Threshold Sweeper -------------------- */
  function findSweepIndex(t) {
    var arr = DATA.pixel_diff_threshold_sweep.thresholds;
    var best = 0;
    var diff = Infinity;
    for (var i = 0; i < arr.length; i++) {
      var d = Math.abs(arr[i] - t);
      if (d < diff) { diff = d; best = i; }
    }
    return best;
  }

  function renderPixelSweep() {
    var sw = DATA.pixel_diff_threshold_sweep;
    var idx = findSweepIndex(state.pxThreshold);
    var t = sw.thresholds[idx];
    var fpr = sw.fpr_pct[idx];
    var missed = sw.missed_pct[idx];
    var recall = 100 - missed;
    var totalErr = fpr + missed;
    var estFp = Math.round((fpr / 100) * sw.census.negatives);
    var estFn = Math.round((missed / 100) * sw.census.regressions);
    var isOpt = Math.abs(t - sw.best_tradeoff.threshold) < 0.001;

    document.getElementById("px-threshold-val").textContent = t.toFixed(2) + (isOpt ? " (optimal)" : "");
    var snapBtn = document.getElementById("px-snap-opt");
    snapBtn.setAttribute("aria-pressed", isOpt ? "true" : "false");

    renderKpis(document.getElementById("px-kpis"), [
      { label: "FPR (7 neg)", value: fpr.toFixed(1) + "% (" + estFp + "/7)", tone: fpr > 20 ? "rd" : (fpr > 0 ? "am" : "em") },
      { label: "Missed (4 reg)", value: missed.toFixed(1) + "% (" + estFn + "/4)", tone: missed > 0 ? "rd" : "em" },
      { label: "Reg Recall", value: recall.toFixed(1) + "%", tone: recall >= 99 ? "em" : "am" },
      { label: "Combined Err", value: totalErr.toFixed(1) + "%", tone: isOpt ? "em" : "cy" }
    ]);

    var padL = 52;
    var padR = 26;
    var padT = 22;
    var padB = 38;
    var chartW = 720;
    var chartH = 220;
    var vw = padL + chartW + padR;
    var vh = padT + chartH + padB;
    function xOf(val) { return padL + val * chartW; }
    function yOf(pct) { return padT + chartH - (pct / 100) * chartH; }

    var svg = svgOpen(vw, vh, "px-curve-title", "Pixel diff threshold sweep showing false positive rate vs missed regressions");

    // Horizontal grid
    [0, 25, 50, 75, 100].forEach(function (pct) {
      var gy = yOf(pct);
      svg.appendChild(s("line", { x1: padL, y1: gy, x2: vw - padR, y2: gy, stroke: COLORS.line, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: padL - 8, y: gy + 4, "text-anchor": "end", fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", text: pct + "%" }));
    });
    // X axis labels
    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (xv) {
      var gx = xOf(xv);
      svg.appendChild(s("text", { x: gx, y: vh - 14, "text-anchor": "middle", fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace", text: xv.toFixed(2) }));
    });
    svg.appendChild(s("text", { x: padL + chartW / 2, y: vh - 2, "text-anchor": "middle", fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace", text: "pixel-diff threshold t" }));

    // Optimal vertical line
    var ox = xOf(sw.best_tradeoff.threshold);
    svg.appendChild(s("line", { x1: ox, y1: padT, x2: ox, y2: padT + chartH, stroke: COLORS.em, "stroke-dasharray": "4 3", "stroke-width": 1.6, opacity: 0.85 }));

    // Curves
    var fprPts = sw.thresholds.map(function (xv, i) { return xOf(xv).toFixed(1) + "," + yOf(sw.fpr_pct[i]).toFixed(1); }).join(" ");
    var misPts = sw.thresholds.map(function (xv, i) { return xOf(xv).toFixed(1) + "," + yOf(sw.missed_pct[i]).toFixed(1); }).join(" ");
    svg.appendChild(s("polyline", { fill: "none", stroke: COLORS.am, "stroke-width": 2.4, points: fprPts }));
    svg.appendChild(s("polyline", { fill: "none", stroke: COLORS.rd, "stroke-width": 2.4, points: misPts }));

    // Active threshold cursor
    var ax = xOf(t);
    svg.appendChild(s("line", { x1: ax, y1: padT, x2: ax, y2: padT + chartH, stroke: COLORS.cy, "stroke-width": 2 }));
    svg.appendChild(s("circle", { cx: ax, cy: yOf(fpr), r: 5.5, fill: COLORS.am, stroke: COLORS.bg, "stroke-width": 1.5 }));
    svg.appendChild(s("circle", { cx: ax, cy: yOf(missed), r: 5.5, fill: COLORS.rd, stroke: COLORS.bg, "stroke-width": 1.5 }));

    var wrap = document.getElementById("px-curve-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    var det = document.getElementById("px-detail");
    clearNode(det);
    det.appendChild(el("strong", { text: "t = " + t.toFixed(2) }));
    det.appendChild(document.createTextNode(
      "  · FPR: " + fpr.toFixed(1) + "% (" + estFp + "/7 clean diffs flagged)" +
      " · Missed: " + missed.toFixed(1) + "% (" + estFn + "/4 regressions missed)" +
      " · Total err: " + totalErr.toFixed(1) + "%" +
      (isOpt ? " · Matches committed best_tradeoff." : " · Delta vs optimal (t=0.05, 14.3%): " + (totalErr - sw.best_tradeoff.total_pct >= 0 ? "+" : "") + (totalErr - sw.best_tradeoff.total_pct).toFixed(1) + " pt.")
    ));
  }

  function renderCropCoverage() {
    var cc = DATA.screenshot_crop_coverage;
    var rows = state.cropBucket === "all" ? cc.rows : cc.rows.filter(function (r) { return r.bucket === state.cropBucket; });
    var nFull = rows.filter(function (r) { return r.status === "FULLY_VISIBLE"; }).length;
    var nClip = rows.filter(function (r) { return r.status === "CLIPPED"; }).length;
    var nOff = rows.filter(function (r) { return r.status === "OFFSCREEN"; }).length;
    var mean = rows.length ? (rows.reduce(function (a, r) { return a + r.coverage_pct * 100; }, 0) / rows.length) : 0;

    renderKpis(document.getElementById("crop-kpis"), [
      { label: "Mean Coverage", value: mean.toFixed(1) + "%", tone: mean >= 80 ? "em" : "am" },
      { label: "Full / Clip", value: nFull + " / " + nClip, tone: "cy" },
      { label: "Offscreen", value: String(nOff), tone: nOff > 0 ? "rd" : "em" }
    ]);

    var padL = 112;
    var padR = 88;
    var padT = 18;
    var rowH = 24;
    var barW = 240;
    var vw = padL + barW + padR;
    var vh = padT + rows.length * rowH + 14;
    var svg = svgOpen(vw, vh, "crop-bars-title", "Screenshot crop coverage percentages across elements");

    rows.forEach(function (r, idx) {
      var y = padT + idx * rowH;
      var pct = r.coverage_pct * 100;
      var w = pct <= 0 ? 4 : (pct / 100) * barW;
      var fill = r.status === "FULLY_VISIBLE" ? COLORS.em : (r.status === "CLIPPED" ? COLORS.am : COLORS.rd);
      svg.appendChild(s("text", { x: padL - 8, y: y + 14, "text-anchor": "end", fill: COLORS.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace", text: shortLabel(r.id, 15) }));
      svg.appendChild(s("rect", { x: padL, y: y + 4, width: barW, height: 14, rx: 3, fill: COLORS.panel3 }));
      svg.appendChild(s("rect", { x: padL, y: y + 4, width: w, height: 14, rx: 3, fill: fill }));
      svg.appendChild(s("text", { x: padL + barW + 6, y: y + 14, fill: fill, "font-size": 10, "font-weight": "700", "font-family": "ui-monospace, monospace", text: pct.toFixed(0) + "% " + r.viewport.split(" ")[0] }));
    });

    var wrap = document.getElementById("crop-bars-chart");
    clearNode(wrap);
    wrap.appendChild(svg);
  }

  function renderDiffRegions() {
    var dr = DATA.screenshot_diff_region_digest;
    var cw = dr.census.canvas_width;
    var ch = dr.census.canvas_height;
    var scale = 0.36;
    var vw = Math.round(cw * scale) + 16;
    var vh = Math.round(ch * scale) + 16;
    var svg = svgOpen(vw, vh, "diff-regions-title", "1280x720 screenshot diff regions with duplicate overlap r04 and r05");

    // Canvas backdrop
    svg.appendChild(s("rect", { x: 8, y: 8, width: cw * scale, height: ch * scale, rx: 4, fill: COLORS.panel2, stroke: COLORS.line2, "stroke-width": 1.2 }));

    var dupIds = { r04: true, r05: true };
    dr.regions.forEach(function (reg) {
      var x = 8 + reg.bbox[0] * scale;
      var y = 8 + reg.bbox[1] * scale;
      var w = (reg.bbox[2] - reg.bbox[0]) * scale;
      var h = (reg.bbox[3] - reg.bbox[1]) * scale;
      var isDup = Boolean(dupIds[reg.region_id]);
      var isSel = state.diffSelectedRegion === reg.region_id;
      var stroke = isDup ? COLORS.rd : (reg.changed_px >= 2000 ? COLORS.am : COLORS.cy);

      var g = s("g", { class: "vql-svg-btn", tabindex: "0", role: "button", "aria-label": reg.region_id + " " + reg.label + " changed " + reg.changed_px + " px" });
      g.appendChild(s("rect", {
        x: x, y: y, width: w, height: h, rx: 2,
        fill: stroke, "fill-opacity": isSel ? 0.32 : (isDup ? 0.16 : 0.08),
        stroke: isSel ? COLORS.fg : stroke,
        "stroke-width": isSel ? 2.4 : (isDup ? 1.8 : 1.1),
        "stroke-dasharray": reg.region_id === "r05" ? "4 2" : "none"
      }));
      g.appendChild(s("text", {
        x: x + 4, y: y + 12, fill: isSel ? COLORS.fg : stroke,
        "font-size": 9.5, "font-weight": "700", "font-family": "ui-monospace, monospace",
        text: reg.region_id
      }));
      function pick() {
        state.diffSelectedRegion = reg.region_id;
        renderDiffRegions();
      }
      g.addEventListener("click", pick);
      g.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          pick();
        }
      });
      svg.appendChild(g);
    });

    var wrap = document.getElementById("diff-regions-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    var sel = dr.regions.find(function (r) { return r.region_id === state.diffSelectedRegion; }) || dr.regions[0];
    var overlaps = dr.pairs.filter(function (p) { return p.region_a === sel.region_id || p.region_b === sel.region_id; });
    var det = document.getElementById("diff-region-detail");
    clearNode(det);
    det.appendChild(el("strong", { text: sel.region_id + " · " + sel.label }));
    det.appendChild(document.createTextNode(
      "  · bbox [" + sel.bbox.join(", ") + "]" +
      " · changed: " + sel.changed_px + " px (" + (sel.changed_ratio * 100).toFixed(2) + "% of area)" +
      " · area share: " + (sel.share * 100).toFixed(1) + "%"
    ));
    if (overlaps.length) {
      var oTxt = overlaps.map(function (p) {
        var other = p.region_a === sel.region_id ? p.region_b : p.region_a;
        return other + " (IoU " + p.iou.toFixed(3) + ", " + p.intersection_px + "px)";
      }).join("; ");
      det.appendChild(el("div", { style: "margin-top:5px;color:" + COLORS.am, text: "Overlaps: " + oTxt }));
    }
  }

  function renderDiffTable() {
    var box = document.getElementById("diff-table");
    clearNode(box);
    var rows = DATA.screenshot_crop_coverage.rows.map(function (r) {
      return [
        "Crop: " + r.id,
        r.viewport,
        (r.coverage_pct * 100).toFixed(1) + "%",
        r.clipped_sides,
        { text: r.status, cls: r.status === "FULLY_VISIBLE" ? "vql-pill-pass" : (r.status === "CLIPPED" ? "vql-pill-warn" : "vql-pill-fail") }
      ];
    });
    DATA.screenshot_diff_region_digest.regions.forEach(function (reg) {
      rows.push([
        "Region: " + reg.region_id + " (" + reg.label + ")",
        "[" + reg.bbox.join(",") + "]",
        reg.changed_px + " px",
        (reg.share * 100).toFixed(1) + "% area",
        reg.region_id === "r04" || reg.region_id === "r05" ? { text: "DUP IoU 0.898", cls: "vql-pill-fail" } : { text: "OK", cls: "vql-pill-info" }
      ]);
    });
    var sw = DATA.pixel_diff_threshold_sweep;
    sw.thresholds.forEach(function (t, i) {
      rows.push([
        "Sweep t=" + t.toFixed(2),
        "11 cases (7n/4r)",
        "FPR " + sw.fpr_pct[i].toFixed(1) + "%",
        "Miss " + sw.missed_pct[i].toFixed(1) + "%",
        Math.abs(t - sw.best_tradeoff.threshold) < 0.001 ? { text: "OPTIMAL", cls: "vql-pill-pass" } : { text: "POINT", cls: "vql-pill-info" }
      ]);
    });
    box.appendChild(buildTable(
      ["Item", "Scope / BBox", "Primary", "Detail", "Status"],
      rows,
      {}
    ));
  }

  /* -------------------- Export & Clipboard -------------------- */
  function exportLab(lab, fmt) {
    var statusId = lab === "mobile-viewport" ? "mob-status" :
      lab === "contrast-repair" ? "ctr-status" :
      lab === "taxonomy-cls" ? "tax-status" : "diff-status";

    if (fmt === "json") {
      var payload = lab === "mobile-viewport"
        ? { mobile_390_audit: DATA.mobile_390_audit, viewport_density_heatmap: DATA.viewport_density_heatmap }
        : lab === "contrast-repair"
        ? { theme_contrast_matrix: DATA.theme_contrast_matrix, palette_contrast_repair: DATA.palette_contrast_repair }
        : lab === "taxonomy-cls"
        ? { visual_qa_playwright: DATA.visual_qa_playwright, visual_qa_error_taxonomy: DATA.visual_qa_error_taxonomy, multi_viewport_cls_scorecard: DATA.multi_viewport_cls_scorecard }
        : { screenshot_crop_coverage: DATA.screenshot_crop_coverage, screenshot_diff_region_digest: DATA.screenshot_diff_region_digest, pixel_diff_threshold_sweep: DATA.pixel_diff_threshold_sweep };
      downloadBlob("vql-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
      setStatus(statusId, "Exported vql-" + lab + ".json");
      return;
    }

    var csv = "";
    if (lab === "mobile-viewport") {
      csv = toCsv(
        ["page", "clean", "width", "height", "tap_checked", "tap_passed", "tap_violations", "uncontained", "page_overflow"],
        DATA.mobile_390_audit.pages.map(function (p) {
          return [p.page, p.clean, p.width, p.height, p.tap_checked, p.tap_passed, p.tap_violations_count, p.uncontained_count, p.page_overflow];
        })
      );
    } else if (lab === "contrast-repair") {
      csv = toCsv(
        ["name", "hex", "ratio", "badge", "aa_hex", "aa_ratio", "aaa_hex", "aaa_ratio", "verdict"],
        DATA.palette_contrast_repair.repairs.map(function (r) {
          return [r.name, r.hex, r.ratio, r.badge, r.aa_hex, r.aa_ratio, r.aaa_hex, r.aaa_ratio, r.verdict];
        })
      );
    } else if (lab === "taxonomy-cls") {
      csv = toCsv(
        ["route", "viewport", "cls", "inp_ms", "lcp_ms", "verdict"],
        DATA.multi_viewport_cls_scorecard.rows.map(function (r) {
          return [r.route, r.viewport, r.readings.cls, r.readings.inp_ms, r.readings.lcp_ms, r.verdict];
        })
      );
    } else {
      var sw = DATA.pixel_diff_threshold_sweep;
      csv = toCsv(
        ["threshold", "fpr_pct", "missed_pct", "recall_pct", "total_pct"],
        sw.thresholds.map(function (t, i) {
          return [t, sw.fpr_pct[i], sw.missed_pct[i], 100 - sw.missed_pct[i], sw.fpr_pct[i] + sw.missed_pct[i]];
        })
      );
    }
    downloadBlob("vql-" + lab + ".csv", csv, "text/csv;charset=utf-8");
    setStatus(statusId, "Exported vql-" + lab + ".csv");
  }

  function wireControls() {
    wireTabs();

    // Lab 01 filters
    document.querySelectorAll("[data-mob-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.mobFilter = btn.getAttribute("data-mob-filter");
        document.querySelectorAll("[data-mob-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderMobileAudit();
      });
    });
    document.getElementById("mob-search").addEventListener("input", function (ev) {
      state.mobSearch = ev.target.value || "";
      renderMobileAudit();
    });

    // Lab 02 controls
    document.querySelectorAll("[data-ctr-dataset]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ctrDataset = btn.getAttribute("data-ctr-dataset");
        document.querySelectorAll("[data-ctr-dataset]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderContrastMatrix();
      });
    });
    document.querySelectorAll("[data-ctr-badge]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ctrBadge = btn.getAttribute("data-ctr-badge");
        document.querySelectorAll("[data-ctr-badge]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderContrastMatrix();
      });
    });
    document.querySelectorAll("[data-rep-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.repMode = btn.getAttribute("data-rep-mode");
        document.querySelectorAll("[data-rep-mode]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderRepairBars();
      });
    });
    document.getElementById("sim-fg").addEventListener("change", function (ev) {
      state.simFg = ev.target.value;
      renderContrastMatrix();
      renderContrastSimulator();
    });
    document.getElementById("sim-bg").addEventListener("change", function (ev) {
      state.simBg = ev.target.value;
      renderContrastMatrix();
      renderContrastSimulator();
    });
    document.getElementById("sim-lift").addEventListener("input", function (ev) {
      state.simLift = Number(ev.target.value) || 0;
      renderContrastSimulator();
    });

    // Lab 03 controls
    document.querySelectorAll("[data-tax-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.taxView = btn.getAttribute("data-tax-view");
        document.querySelectorAll("[data-tax-view]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderTaxonomyTreemap();
      });
    });
    document.querySelectorAll("[data-cwv-metric]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.cwvMetric = btn.getAttribute("data-cwv-metric");
        document.querySelectorAll("[data-cwv-metric]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderClsScorecard();
      });
    });

    // Lab 04 controls
    var pxInput = document.getElementById("px-threshold");
    pxInput.addEventListener("input", function (ev) {
      state.pxThreshold = Number(ev.target.value);
      renderPixelSweep();
    });
    document.getElementById("px-snap-opt").addEventListener("click", function () {
      state.pxThreshold = DATA.pixel_diff_threshold_sweep.best_tradeoff.threshold;
      pxInput.value = String(state.pxThreshold);
      renderPixelSweep();
    });
    document.querySelectorAll("[data-crop-bucket]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.cropBucket = btn.getAttribute("data-crop-bucket");
        document.querySelectorAll("[data-crop-bucket]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderCropCoverage();
      });
    });

    // Export buttons
    document.querySelectorAll("[data-export][data-lab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    // Copy CLI buttons
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var pre = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!pre) return;
        var orig = btn.textContent;
        function done() {
          btn.textContent = "Copied";
          window.setTimeout(function () { btn.textContent = orig; }, 1600);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(pre.textContent).then(done).catch(done);
        } else {
          done();
        }
      });
    });
  }

  function init() {
    populateContrastSelects();
    wireControls();
    renderMobileAudit();
    renderDensityHeatmap();
    renderMobileTable();
    renderContrastMatrix();
    renderRepairBars();
    renderContrastSimulator();
    renderContrastTable();
    renderTaxonomyTreemap();
    renderClsScorecard();
    renderTaxonomyTable();
    renderPixelSweep();
    renderCropCoverage();
    renderDiffRegions();
    renderDiffTable();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
