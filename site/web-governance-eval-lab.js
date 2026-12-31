/* ===========================================================================
 * web-governance-eval-lab.js — Interactive zero-CDN inline-SVG workbenches for
 * site/web-governance-eval-lab.html (PF-23 / W51-2).
 *
 * Security & accessibility guarantees:
 * - Zero external network calls (only SVG namespace URI).
 * - Strict textContent / createElement / createElementNS DOM construction.
 * - Zero markup-string assignment APIs, zero inline handlers, zero inline styles.
 * - Accessible inline SVGs (role="img", <title>, aria-labelledby).
 * - Honest N and provenance preserved from window.WEB_GOVERNANCE_EVAL_LAB_DATA.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.WEB_GOVERNANCE_EVAL_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COL = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    grid: "#1b2638",
    axis: "#3b4e6d",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89",
    or: "#fb923c",
    muted: "#5a6b84"
  };

  var LAB_IDS = [
    "asset-budget",
    "a11y-meta",
    "seo-shortcuts",
    "grant-evidence"
  ];

  var STATE = {
    activeTab: "asset-budget",
    budgetMult: 1.0,
    budgetTopN: 10,
    budgetOverOnly: false,
    budgetKind: "ALL",
    metaPrio: "ALL",
    contrastTarget: 4.5,
    staleDays: 90,
    scGroup: "ALL",
    scCharOnly: false,
    covTarget: 0.75,
    cemStatus: "ALL"
  };

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== null && text !== undefined) {
      node.textContent = String(text);
    }
    return node;
  }

  function s(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== null && text !== undefined) {
      node.textContent = String(text);
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function makeSvg(id, w, h, titleText) {
    var titleId = id + "-title";
    var svg = s("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId
    });
    svg.appendChild(s("title", { id: titleId }, titleText));
    svg.appendChild(s("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COL.bg }));
    return svg;
  }

  function setText(id, val) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = String(val);
    }
  }

  function renderKpis(containerId, items) {
    var wrap = document.getElementById(containerId);
    if (!wrap) {
      return;
    }
    clear(wrap);
    items.forEach(function (item) {
      var box = el("div", { class: "wgl-kpi" });
      box.appendChild(el("span", { class: "wgl-kpi-label" }, item.label));
      var valCls = "wgl-kpi-val" + (item.tone ? " wgl-kpi-val--" + item.tone : "");
      box.appendChild(el("span", { class: valCls }, item.value));
      wrap.appendChild(box);
    });
  }

  function makeTable(title, headers, rows) {
    var frag = document.createDocumentFragment();
    frag.appendChild(el("h4", { class: "wgl-table-title" }, title));
    var tbl = el("table", { class: "wgl-table" });
    var thead = el("thead");
    var htr = el("tr");
    headers.forEach(function (h) {
      htr.appendChild(el("th", { scope: "col" }, h));
    });
    thead.appendChild(htr);
    tbl.appendChild(thead);
    var tbody = el("tbody");
    rows.forEach(function (row) {
      var tr = el("tr");
      row.forEach(function (cell) {
        tr.appendChild(el("td", null, cell));
      });
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    frag.appendChild(tbl);
    return frag;
  }

  function fmtKb(bytes) {
    if (bytes >= 1048576) {
      return (bytes / 1048576).toFixed(2) + " MB";
    }
    if (bytes >= 1024) {
      return (bytes / 1024).toFixed(1) + " KB";
    }
    return String(Math.round(bytes)) + " B";
  }

  function trunc(str, max) {
    var txt = String(str || "");
    return txt.length > max ? txt.slice(0, max - 1) + "\u2026" : txt;
  }

  function bindHit(node, onActivate) {
    node.setAttribute("tabindex", "0");
    node.setAttribute("role", "button");
    node.classList.add("wgl-hit");
    node.addEventListener("click", onActivate);
    node.addEventListener("focus", onActivate);
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        onActivate();
      }
    });
  }

  function parseRatio(foundStr) {
    var m = /ratio=([0-9.]+):1/.exec(String(foundStr || ""));
    return m ? parseFloat(m[1]) : null;
  }

  function parseDaysOld(foundStr) {
    var m = /\((\d+)d old\)/.exec(String(foundStr || ""));
    return m ? parseInt(m[1], 10) : null;
  }

  function parseHexPair(foundStr) {
    var fg = /fg=([#a-zA-Z0-9']+)/.exec(String(foundStr || ""));
    var bg = /bg=([#a-zA-Z0-9']+)/.exec(String(foundStr || ""));
    return {
      fg: fg ? fg[1].replace(/'/g, "") : "-",
      bg: bg ? bg[1].replace(/'/g, "") : "-"
    };
  }

  function csvCell(v) {
    var str = String(v === null || v === undefined ? "" : v);
    if (/[",\n\r]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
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

  function copyText(text, statusNode, okMsg) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        if (statusNode) {
          statusNode.textContent = okMsg;
        }
      }, function () {
        if (statusNode) {
          statusNode.textContent = "Clipboard blocked — select text manually.";
        }
      });
    } else if (statusNode) {
      statusNode.textContent = "Clipboard unavailable — select text manually.";
    }
  }

  /* =========================================================================
   * Tab Switching (ARIA tablist + ArrowLeft/ArrowRight/Home/End)
   * ========================================================================= */
  function activateTab(tabId, focusTab) {
    if (LAB_IDS.indexOf(tabId) === -1) {
      return;
    }
    STATE.activeTab = tabId;
    LAB_IDS.forEach(function (id) {
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) {
          tab.focus();
        }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function initTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = document.getElementById("tab-" + id);
      if (!tab) {
        return;
      }
      tab.addEventListener("click", function () {
        activateTab(id, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = -1;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % LAB_IDS.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = LAB_IDS.length - 1;
        }
        if (nextIdx !== -1) {
          ev.preventDefault();
          activateTab(LAB_IDS[nextIdx], true);
        }
      });
    });
  }

  /* =========================================================================
   * LAB 01: Asset-Budget Waterfall & Performance Ceiling Bars
   * ========================================================================= */
  function renderAssetBudgetLab() {
    var ab = DATA.asset_budget;
    var bars = DATA.asset_budget_bars;
    var mult = STATE.budgetMult;

    // Aggregate per-kind budget under current multiplier
    var kindStats = {};
    var overTotal = 0;
    var withinTotal = 0;
    ab.rows.forEach(function (r) {
      if (!kindStats[r.kind]) {
        kindStats[r.kind] = { kind: r.kind, rows: 0, bytes: 0, budget: 0, over: 0 };
      }
      var scaled = r.budget * mult;
      kindStats[r.kind].rows += 1;
      kindStats[r.kind].bytes += r.bytes;
      kindStats[r.kind].budget += scaled;
      if (r.bytes > scaled) {
        kindStats[r.kind].over += 1;
        overTotal += 1;
      } else {
        withinTotal += 1;
      }
    });

    var passPct = ((withinTotal / ab.rows.length) * 100).toFixed(1);
    var badge = document.getElementById("budget-verdict-badge");
    if (badge) {
      badge.textContent = overTotal + " OVER \u00b7 " + passPct + "% PASS";
      badge.className = "wgl-badge " + (overTotal === 0 ? "wgl-badge--pass" : (overTotal > 25 ? "wgl-badge--fail" : "wgl-badge--warn"));
    }

    var kindList = Object.keys(kindStats).map(function (k) { return kindStats[k]; });
    kindList.sort(function (a, b) { return b.bytes - a.bytes; });

    // Chart 1: Category bytes vs scaled ceiling
    var w1 = 560;
    var h1 = 270;
    var padL = 62;
    var padR = 22;
    var padT = 24;
    var padB = 46;
    var pw1 = w1 - padL - padR;
    var ph1 = h1 - padT - padB;
    var maxVal = 1;
    kindList.forEach(function (k) {
      if (k.bytes > maxVal) { maxVal = k.bytes; }
      if (k.budget > maxVal) { maxVal = k.budget; }
    });
    maxVal = maxVal * 1.12;

    var svg1 = makeSvg("svg-budget-kinds", w1, h1, "Category actual bytes versus scaled budget ceiling across 106 site assets");
    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) {
      var gy = padT + ph1 * (1 - f);
      svg1.appendChild(s("line", { x1: padL, y1: gy, x2: w1 - padR, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg1.appendChild(s("text", { x: padL - 6, y: gy + 4, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, fmtKb(maxVal * f)));
    });
    var slotW = pw1 / kindList.length;
    kindList.forEach(function (k, idx) {
      var cx = padL + slotW * idx + slotW * 0.16;
      var bw = slotW * 0.68;
      var bh = Math.max(2, (k.bytes / maxVal) * ph1);
      var by = padT + ph1 - bh;
      var capY = padT + ph1 - Math.min(ph1, (k.budget / maxVal) * ph1);
      var isSel = STATE.budgetKind === k.kind;
      var g = s("g", { "aria-label": k.kind + ": " + fmtKb(k.bytes) + " vs " + fmtKb(k.budget) + " ceiling, " + k.over + " over" });
      g.appendChild(s("rect", {
        x: cx,
        y: by,
        width: bw,
        height: bh,
        rx: 4,
        fill: k.over > 0 ? COL.rd : COL.em,
        opacity: STATE.budgetKind === "ALL" || isSel ? "0.92" : "0.35",
        stroke: isSel ? COL.cy : "none",
        "stroke-width": isSel ? 2 : 0
      }));
      g.appendChild(s("line", {
        x1: cx - 3,
        y1: capY,
        x2: cx + bw + 3,
        y2: capY,
        stroke: COL.am,
        "stroke-width": 2.5
      }));
      g.appendChild(s("text", { x: cx + bw / 2, y: h1 - 24, fill: COL.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "middle" }, k.kind.toUpperCase()));
      g.appendChild(s("text", { x: cx + bw / 2, y: h1 - 10, fill: k.over > 0 ? COL.rd : COL.em, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, k.over + "/" + k.rows + " over"));
      bindHit(g, function () {
        setText("budget-kinds-detail", k.kind.toUpperCase() + " (" + k.rows + " assets): actual " + fmtKb(k.bytes) + " vs scaled ceiling " + fmtKb(k.budget) + " \u00b7 " + k.over + " over budget at " + mult.toFixed(2) + "x.");
        STATE.budgetKind = (STATE.budgetKind === k.kind) ? "ALL" : k.kind;
        syncBudgetKindChips();
        renderAssetBudgetLab();
      });
      svg1.appendChild(g);
    });
    var kWrap = document.getElementById("budget-kinds-chart");
    clear(kWrap);
    kWrap.appendChild(svg1);

    renderKpis("budget-kinds-kpis", [
      { label: "Total Bytes", value: fmtKb(ab.totals.bytes), tone: "cy" },
      { label: "Scaled Cap", value: fmtKb(ab.totals.budget * mult), tone: "am" },
      { label: "Within Cap", value: withinTotal + "/" + ab.rows.length, tone: "em" },
      { label: "Pass Rate", value: passPct + "%", tone: overTotal === 0 ? "em" : "rd" }
    ]);

    // Chart 2: Top Offender Waterfall (% of scaled ceiling)
    var filtered = ab.rows.filter(function (r) {
      if (STATE.budgetKind !== "ALL" && r.kind !== STATE.budgetKind) {
        return false;
      }
      var isOver = r.bytes > r.budget * mult;
      if (STATE.budgetOverOnly && !isOver) {
        return false;
      }
      return true;
    }).map(function (r) {
      var scaled = r.budget * mult;
      return {
        asset: r.asset,
        kind: r.kind,
        bytes: r.bytes,
        scaledBudget: scaled,
        pct: (r.bytes / scaled) * 100,
        over: r.bytes > scaled,
        overBy: r.bytes - scaled
      };
    });
    filtered.sort(function (a, b) { return b.pct - a.pct; });
    var shown = filtered.slice(0, STATE.budgetTopN);

    var w2 = 560;
    var rowH = 22;
    var h2 = Math.max(150, 48 + shown.length * rowH);
    var padL2 = 215;
    var padR2 = 62;
    var pw2 = w2 - padL2 - padR2;
    var maxPct = 120;
    shown.forEach(function (r) {
      if (r.pct > maxPct) { maxPct = r.pct; }
    });
    maxPct = Math.ceil(maxPct / 100) * 100;

    var svg2 = makeSvg("svg-budget-waterfall", w2, h2, "Top offending site assets ranked by percentage of scaled byte budget");
    if (shown.length === 0) {
      svg2.appendChild(s("text", { x: w2 / 2, y: h2 / 2, fill: COL.fg3, "font-size": 12, "font-family": "monospace", "text-anchor": "middle" }, "No assets match active filter."));
    } else {
      var capX = padL2 + (100 / maxPct) * pw2;
      svg2.appendChild(s("line", { x1: capX, y1: 18, x2: capX, y2: h2 - 22, stroke: COL.cy, "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
      svg2.appendChild(s("text", { x: capX, y: 12, fill: COL.cy, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "100% cap"));

      shown.forEach(function (r, i) {
        var y = 24 + i * rowH;
        var bw = Math.max(2, (r.pct / maxPct) * pw2);
        var shortName = r.asset.replace(/^site\//, "").replace(/^media\/charts\//, "charts/");
        var g = s("g", { "aria-label": shortName + ": " + r.pct.toFixed(1) + "% of budget" });
        g.appendChild(s("text", { x: padL2 - 8, y: y + 12, fill: COL.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, trunc(shortName, 30)));
        g.appendChild(s("rect", { x: padL2, y: y + 3, width: bw, height: 13, rx: 3, fill: r.over ? COL.rd : COL.em }));
        g.appendChild(s("text", { x: padL2 + bw + 6, y: y + 13, fill: r.over ? COL.rd : COL.em, "font-size": 9.5, "font-family": "monospace" }, r.pct.toFixed(0) + "%"));
        bindHit(g, function () {
          var delta = r.over ? ("over by " + fmtKb(r.overBy)) : ("headroom " + fmtKb(-r.overBy));
          setText("budget-waterfall-detail", r.asset + " [" + r.kind + "]: " + fmtKb(r.bytes) + " / " + fmtKb(r.scaledBudget) + " (" + r.pct.toFixed(1) + "%, " + delta + ").");
        });
        svg2.appendChild(g);
      });
    }
    var wfWrap = document.getElementById("budget-waterfall-chart");
    clear(wfWrap);
    wfWrap.appendChild(svg2);

    // Chart 3: Synthetic fixture budget bars
    var w3 = 960;
    var h3 = 200;
    var pL3 = 56;
    var pR3 = 20;
    var pT3 = 22;
    var pB3 = 48;
    var pw3 = w3 - pL3 - pR3;
    var ph3 = h3 - pT3 - pB3;
    var maxB = 340000;
    var svg3 = makeSvg("svg-budget-bars", w3, h3, "Synthetic fixture asset-budget bars across 8 page and asset rows");
    [0, 100000, 200000, 300000].forEach(function (v) {
      var gy = pT3 + ph3 * (1 - v / maxB);
      svg3.appendChild(s("line", { x1: pL3, y1: gy, x2: w3 - pR3, y2: gy, stroke: COL.grid, "stroke-width": 1 }));
      svg3.appendChild(s("text", { x: pL3 - 6, y: gy + 4, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, Math.round(v / 1000) + "KB"));
    });
    var slot3 = pw3 / bars.rows.length;
    bars.rows.forEach(function (r, idx) {
      var x = pL3 + idx * slot3 + slot3 * 0.18;
      var bw = slot3 * 0.64;
      var bh = Math.max(2, (r.bytes / maxB) * ph3);
      var capY = pT3 + ph3 * (1 - r.budget / maxB);
      svg3.appendChild(s("rect", { x: x, y: pT3 + ph3 - bh, width: bw, height: bh, rx: 4, fill: r.over ? COL.rd : COL.em }));
      svg3.appendChild(s("line", { x1: x - 4, y1: capY, x2: x + bw + 4, y2: capY, stroke: COL.am, "stroke-width": 2.5 }));
      svg3.appendChild(s("text", { x: x + bw / 2, y: pT3 + ph3 - bh - 5, fill: r.over ? COL.rd : COL.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, Math.round(r.bytes / 1000) + "KB"));
      svg3.appendChild(s("text", { x: x + bw / 2, y: h3 - 26, fill: COL.fg, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, r.page + "/" + r.asset_type));
      svg3.appendChild(s("text", { x: x + bw / 2, y: h3 - 12, fill: r.over ? COL.rd : COL.em, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, r.verdict));
    });
    var bWrap = document.getElementById("budget-bars-chart");
    clear(bWrap);
    bWrap.appendChild(svg3);

    // Tables
    var tWrap = document.getElementById("budget-tables");
    clear(tWrap);
    tWrap.appendChild(makeTable(
      "Asset Kinds (SITE-AUDIT, N = 106 assets, mult = " + mult.toFixed(2) + "x)",
      ["Kind", "Count", "Actual Bytes", "Scaled Ceiling", "Over Cap"],
      kindList.map(function (k) { return [k.kind, k.rows, fmtKb(k.bytes), fmtKb(k.budget), k.over]; })
    ));
    tWrap.appendChild(makeTable(
      "Top Shown Assets (" + shown.length + " rows)",
      ["Asset", "Kind", "Bytes", "Scaled Ceiling", "Ratio", "Verdict"],
      shown.map(function (r) { return [r.asset, r.kind, fmtKb(r.bytes), fmtKb(r.scaledBudget), r.pct.toFixed(1) + "%", r.over ? "OVER" : "WITHIN"]; })
    ));
    tWrap.appendChild(makeTable(
      "Fixture Bars (SYNTHETIC, N = 8 rows)",
      ["Page", "Type", "Bytes", "Budget", "Verdict"],
      bars.rows.map(function (r) { return [r.page, r.asset_type, fmtKb(r.bytes), fmtKb(r.budget), r.verdict]; })
    ));
  }

  function syncBudgetKindChips() {
    var nodes = document.querySelectorAll("[data-budget-kind]");
    nodes.forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-budget-kind") === STATE.budgetKind ? "true" : "false");
    });
  }

  /* =========================================================================
   * LAB 02: HTML-Meta, CSS-Contrast, SVG-A11y & Form-Label Matrix
   * ========================================================================= */
  function renderA11yMetaLab() {
    var hm = DATA.html_meta;
    var cc = DATA.css_contrast;
    var sa = DATA.svg_a11y;
    var se = DATA.svg_aria_enhancer;
    var ff = DATA.form_field_label_auditor;

    // Filter HTML-Meta findings by priority
    var metaFiltered = hm.findings.filter(function (f) {
      return STATE.metaPrio === "ALL" || String(f.priority) === STATE.metaPrio;
    });
    setText("meta-prio-label", (STATE.metaPrio === "ALL" ? "ALL" : "P" + STATE.metaPrio) + " (" + metaFiltered.length + ")");

    var kindCounts = {};
    var kindSample = {};
    metaFiltered.forEach(function (f) {
      kindCounts[f.kind] = (kindCounts[f.kind] || 0) + 1;
      if (!kindSample[f.kind]) {
        kindSample[f.kind] = f;
      }
    });
    var kindEntries = Object.keys(kindCounts).map(function (k) {
      return { kind: k, count: kindCounts[k], sample: kindSample[k] };
    });
    kindEntries.sort(function (a, b) { return b.count - a.count; });

    var w1 = 560;
    var h1 = Math.max(170, 36 + kindEntries.length * 25);
    var pL1 = 195;
    var pR1 = 44;
    var pw1 = w1 - pL1 - pR1;
    var maxC = 1;
    kindEntries.forEach(function (e) { if (e.count > maxC) { maxC = e.count; } });
    var svg1 = makeSvg("svg-html-meta", w1, h1, "HTML metadata findings grouped by kind across 56 live portfolio pages");
    kindEntries.forEach(function (e, i) {
      var y = 18 + i * 25;
      var bw = Math.max(3, (e.count / maxC) * pw1);
      var col = e.sample.priority === 1 ? COL.rd : (e.sample.priority === 2 ? COL.am : COL.cy);
      var g = s("g", { "aria-label": e.kind + ": " + e.count + " findings (P" + e.sample.priority + ")" });
      g.appendChild(s("text", { x: pL1 - 8, y: y + 13, fill: COL.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, trunc(e.kind, 27)));
      g.appendChild(s("rect", { x: pL1, y: y + 3, width: bw, height: 15, rx: 3, fill: col }));
      g.appendChild(s("text", { x: pL1 + bw + 6, y: y + 14, fill: col, "font-size": 10, "font-family": "monospace" }, String(e.count)));
      bindHit(g, function () {
        setText("html-meta-detail", e.kind + " (P" + e.sample.priority + ", count=" + e.count + "): e.g. " + e.sample.page + " \u2014 " + e.sample.fix);
      });
      svg1.appendChild(g);
    });
    var hmWrap = document.getElementById("html-meta-chart");
    clear(hmWrap);
    hmWrap.appendChild(svg1);
    renderKpis("html-meta-kpis", [
      { label: "Pages", value: String(hm.pages.length), tone: "cy" },
      { label: "Slots", value: String(hm.slots_checked), tone: "cy" },
      { label: "P1 / P2 / P3", value: hm.counts_by_priority.P1 + " / " + hm.counts_by_priority.P2 + " / " + hm.counts_by_priority.P3, tone: "am" },
      { label: "Shown", value: String(metaFiltered.length), tone: "em" }
    ]);

    // CSS-Contrast token ratio bars (dedup by token keeping first ratio or unreadable)
    var seenTokens = {};
    var tokenItems = [];
    cc.findings.forEach(function (f) {
      if (seenTokens[f.token]) {
        return;
      }
      seenTokens[f.token] = true;
      var pair = parseHexPair(f.found);
      tokenItems.push({
        token: f.token,
        ratio: parseRatio(f.found),
        fg: pair.fg,
        bg: pair.bg,
        kind: f.kind,
        fix: f.fix
      });
    });

    var target = STATE.contrastTarget;
    var targetTxt = target === 3.0 ? "Large 3.00:1" : (target === 4.5 ? "AA 4.50:1" : "AAA 7.00:1");
    setText("contrast-target-label", targetTxt);

    var w2 = 560;
    var h2 = 240;
    var pL2 = 128;
    var pR2 = 56;
    var pw2 = w2 - pL2 - pR2;
    var maxRatio = 22;
    var passCount = 0;
    var failCount = 0;
    var badHex = 0;
    var svg2 = makeSvg("svg-css-contrast", w2, h2, "CSS contrast token ratios compared against selected WCAG threshold");
    var tx = pL2 + (target / maxRatio) * pw2;
    svg2.appendChild(s("line", { x1: tx, y1: 18, x2: tx, y2: h2 - 26, stroke: COL.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg2.appendChild(s("text", { x: tx, y: 12, fill: COL.cy, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, target.toFixed(1) + ":1"));

    tokenItems.forEach(function (t, i) {
      var y = 30 + i * 36;
      var g = s("g", { "aria-label": t.token + ": " + (t.ratio === null ? "unreadable hex" : t.ratio.toFixed(2) + ":1") });
      g.appendChild(s("text", { x: pL2 - 8, y: y + 15, fill: COL.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, t.token));
      if (t.ratio === null) {
        badHex += 1;
        g.appendChild(s("rect", { x: pL2, y: y + 4, width: 58, height: 18, rx: 4, fill: COL.pu }));
        g.appendChild(s("text", { x: pL2 + 65, y: y + 16, fill: COL.pu, "font-size": 10, "font-family": "monospace" }, "bad hex"));
      } else {
        var ok = t.ratio >= target;
        if (ok) { passCount += 1; } else { failCount += 1; }
        var bw = Math.max(4, (t.ratio / maxRatio) * pw2);
        g.appendChild(s("rect", { x: pL2, y: y + 4, width: bw, height: 18, rx: 4, fill: ok ? COL.em : COL.rd }));
        g.appendChild(s("text", { x: pL2 + bw + 6, y: y + 16, fill: ok ? COL.em : COL.rd, "font-size": 10, "font-family": "monospace" }, t.ratio.toFixed(2) + ":1"));
      }
      bindHit(g, function () {
        setText("css-contrast-detail", t.token + " (" + t.fg + " on " + t.bg + "): " + (t.ratio === null ? "unreadable hex" : t.ratio.toFixed(2) + ":1") + " \u2014 " + t.fix);
      });
      svg2.appendChild(g);
    });
    var ccWrap = document.getElementById("css-contrast-chart");
    clear(ccWrap);
    ccWrap.appendChild(svg2);
    renderKpis("css-contrast-kpis", [
      { label: "Tokens Checked", value: String(cc.tokens), tone: "cy" },
      { label: "Pass @ Target", value: String(passCount), tone: "em" },
      { label: "Fail @ Target", value: String(failCount), tone: "rd" },
      { label: "Unreadable", value: String(badHex), tone: "pu" }
    ]);

    // Chart 3: SVG-A11y + SVG-ARIA-Enhancer + Form-Field Label Readiness
    var w3 = 960;
    var h3 = 180;
    var svg3 = makeSvg("svg-a11y-matrix", w3, h3, "SVG accessibility audit, ARIA enhancer patches, and CUA form-field label census");
    var cards = [
      {
        title: "svg-a11y (SITE-AUDIT)",
        sub: sa.pages.length + " pages \u00b7 " + sa.svgs + " SVGs",
        good: sa.svgs - (sa.findings.length / 2),
        bad: sa.findings.length / 2,
        total: sa.svgs,
        note: sa.findings.length + " P1 findings (9 missing name, 9 missing role=img)",
        col: COL.cy
      },
      {
        title: "svg-aria-enhancer (SYN)",
        sub: se.n_svgs + " SVGs patched",
        good: se.patched_svgs,
        bad: 0,
        total: se.n_svgs,
        note: se.total_violations + " violations fixed (role/title/desc)",
        col: COL.em
      },
      {
        title: "form-field-label (SYN)",
        sub: ff.census.controls + " controls \u00b7 " + ff.verdict,
        good: ff.census.labeled,
        bad: ff.census.unlabeled,
        total: ff.census.controls,
        note: ff.census.unlabeled + " unlabeled \u00b7 " + ff.census.duplicate_ids + " dup id (dup-panel)",
        col: COL.rd
      }
    ];
    cards.forEach(function (c, i) {
      var x = 20 + i * 313;
      var cw = 294;
      svg3.appendChild(s("rect", { x: x, y: 18, width: cw, height: 142, rx: 10, fill: COL.panel2, stroke: COL.axis, "stroke-width": 1 }));
      svg3.appendChild(s("text", { x: x + 14, y: 42, fill: c.col, "font-size": 12, "font-family": "monospace", "font-weight": "700" }, c.title));
      svg3.appendChild(s("text", { x: x + 14, y: 62, fill: COL.fg, "font-size": 11, "font-family": "monospace" }, c.sub));
      var barW = cw - 28;
      var goodW = Math.max(0, (c.good / c.total) * barW);
      var badW = Math.max(0, (c.bad / c.total) * barW);
      svg3.appendChild(s("rect", { x: x + 14, y: 82, width: barW, height: 22, rx: 5, fill: COL.grid }));
      if (goodW > 0) {
        svg3.appendChild(s("rect", { x: x + 14, y: 82, width: goodW, height: 22, rx: 5, fill: COL.em }));
      }
      if (badW > 0) {
        svg3.appendChild(s("rect", { x: x + 14 + goodW, y: 82, width: badW, height: 22, rx: 3, fill: COL.rd }));
      }
      var pct = Math.round((c.good / c.total) * 100);
      svg3.appendChild(s("text", { x: x + 14, y: 124, fill: COL.fg, "font-size": 12, "font-family": "monospace", "font-weight": "700" }, pct + "% clean (" + c.good + "/" + c.total + ")"));
      svg3.appendChild(s("text", { x: x + 14, y: 144, fill: COL.fg3, "font-size": 9.8, "font-family": "monospace" }, trunc(c.note, 42)));
    });
    var mWrap = document.getElementById("svg-form-matrix-chart");
    clear(mWrap);
    mWrap.appendChild(svg3);
    renderKpis("svg-form-kpis", [
      { label: "Live SVGs", value: String(sa.svgs), tone: "cy" },
      { label: "SVG P1 Findings", value: String(sa.findings.length), tone: "rd" },
      { label: "ARIA Patched", value: se.patched_svgs + "/" + se.n_svgs, tone: "em" },
      { label: "Forms Labeled", value: ff.census.labeled + "/" + ff.census.controls + " (" + ff.verdict + ")", tone: "rd" }
    ]);

    // CLI Parity Cards
    var pGrid = document.getElementById("cli-parity-grid");
    clear(pGrid);
    var statusNode = document.getElementById("a11y-status");
    DATA.parity_clis.forEach(function (cli) {
      var card = el("div", { class: "wgl-parity-card" });
      var head = el("div", { class: "wgl-parity-head" });
      head.appendChild(el("span", { class: "wgl-parity-title" }, cli.label));
      var btn = el("button", { type: "button", class: "wgl-chip" }, "Copy CLI");
      btn.addEventListener("click", function () {
        copyText(cli.command, statusNode, "Copied: " + cli.script);
      });
      head.appendChild(btn);
      card.appendChild(head);
      card.appendChild(el("p", { class: "wgl-parity-scope" }, cli.scope));
      card.appendChild(el("pre", { class: "wgl-parity-cmd" }, cli.command));
      pGrid.appendChild(card);
    });

    // Accessible Tables
    var tWrap = document.getElementById("a11y-tables");
    clear(tWrap);
    tWrap.appendChild(makeTable(
      "HTML-Meta Findings by Kind (SITE-AUDIT, filtered: " + metaFiltered.length + ")",
      ["Kind", "Priority", "Count", "Sample Page", "Fix"],
      kindEntries.map(function (e) { return [e.kind, "P" + e.sample.priority, e.count, e.sample.page, e.sample.fix]; })
    ));
    tWrap.appendChild(makeTable(
      "CSS-Contrast Findings (SYNTHETIC, N = " + cc.findings.length + ")",
      ["Token", "Priority", "Kind", "Found", "Fix"],
      cc.findings.map(function (f) { return [f.token, "P" + f.priority, f.kind, f.found, f.fix]; })
    ));
    tWrap.appendChild(makeTable(
      "SVG-A11y Sample Findings (SITE-AUDIT, N = " + sa.findings.length + ")",
      ["Page", "Line", "Kind", "Found"],
      sa.findings.map(function (f) { return [f.page, f.line, f.kind, f.found]; })
    ));
    tWrap.appendChild(makeTable(
      "Unlabeled Form Fields & Duplicate IDs (SYNTHETIC, " + ff.verdict + ")",
      ["Type", "Line", "Tag / ID", "Detail"],
      ff.unlabeled.map(function (u) { return ["unlabeled", u.line, u.tag, "type=" + u.type]; })
        .concat(ff.duplicate_ids.map(function (d) { return ["duplicate_id", d.lines.join(","), d.id, "count=" + d.count]; }))
    ));
  }

  /* =========================================================================
   * LAB 03: Robots/Sitemap Freshness, JSON-LD & Keyboard-Shortcut Inspector
   * ========================================================================= */
  function renderSeoShortcutsLab() {
    var rs = DATA.robots_sim;
    var sf = DATA.sitemap_freshness;
    var jl = DATA.jsonld_fields;
    var sc = DATA.shortcut_cheat_sheet;

    // Chart 1: Robots Matrix (2 files x 6 URLs)
    var urls = rs.robots[0].rows.map(function (r) { return r.url; });
    var w1 = 560;
    var h1 = 235;
    var pL1 = 225;
    var svg1 = makeSvg("svg-robots-matrix", w1, h1, "Robots.txt allow and block crawl-rule verdicts across two policies and six URLs");
    rs.robots.forEach(function (pol, c) {
      var shortF = pol.file.indexOf("site/") === 0 ? "site/robots.txt" : "fixture robots.txt";
      svg1.appendChild(s("text", { x: pL1 + c * 155 + 72, y: 20, fill: COL.cy, "font-size": 10, "font-family": "monospace", "text-anchor": "middle", "font-weight": "700" }, shortF));
    });
    urls.forEach(function (u, rIdx) {
      var y = 32 + rIdx * 31;
      var shortU = u.replace(/^https:\/\//, "");
      svg1.appendChild(s("text", { x: pL1 - 8, y: y + 17, fill: COL.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, trunc(shortU, 34)));
      rs.robots.forEach(function (pol, c) {
        var row = pol.rows[rIdx];
        var allowed = row.verdict === "allowed";
        var x = pL1 + c * 155;
        var g = s("g", { "aria-label": pol.file + " " + shortU + ": " + row.verdict });
        g.appendChild(s("rect", { x: x + 6, y: y + 2, width: 132, height: 23, rx: 5, fill: allowed ? "rgba(62,224,168,0.18)" : "rgba(255,123,137,0.22)", stroke: allowed ? COL.em : COL.rd, "stroke-width": 1 }));
        g.appendChild(s("text", { x: x + 72, y: y + 17, fill: allowed ? COL.em : COL.rd, "font-size": 10, "font-family": "monospace", "text-anchor": "middle", "font-weight": "700" }, row.verdict.toUpperCase()));
        bindHit(g, function () {
          setText("robots-detail", pol.file + " [line " + row.rule_line + "] \u2192 " + row.url + " : " + row.verdict.toUpperCase() + " (" + row.rule + ")");
        });
        svg1.appendChild(g);
      });
    });
    var rWrap = document.getElementById("robots-matrix-chart");
    clear(rWrap);
    rWrap.appendChild(svg1);
    renderKpis("robots-kpis", [
      { label: "Policies", value: String(rs.totals.robots), tone: "cy" },
      { label: "URLs", value: String(rs.totals.urls), tone: "cy" },
      { label: "Allowed", value: String(rs.totals.allowed), tone: "em" },
      { label: "Blocked", value: String(rs.totals.blocked), tone: "rd" }
    ]);

    // Chart 2: Sitemap Freshness (threshold-aware) + JSON-LD Integrity
    var staleCutoff = STATE.staleDays;
    var activeSfCounts = {};
    var staleTriggered = 0;
    sf.findings.forEach(function (f) {
      if (f.kind === "stale_lastmod") {
        var age = parseDaysOld(f.found);
        if (age !== null && age <= staleCutoff) {
          return; // within relaxed threshold
        }
        staleTriggered += 1;
      }
      activeSfCounts[f.kind] = (activeSfCounts[f.kind] || 0) + 1;
    });
    var sfTotalActive = Object.keys(activeSfCounts).reduce(function (acc, k) { return acc + activeSfCounts[k]; }, 0);
    var liveJl = jl.runs[1];
    var fixJl = jl.runs[0];

    var w2 = 560;
    var h2 = 235;
    var svg2 = makeSvg("svg-seo-health", w2, h2, "Sitemap freshness findings and JSON-LD fixture versus live site health comparison");
    svg2.appendChild(s("text", { x: 18, y: 20, fill: COL.pu, "font-size": 10.5, "font-family": "monospace", "font-weight": "700" }, "SITEMAP FINDINGS (cutoff " + staleCutoff + "d)"));
    var sfKinds = ["malformed_lastmod", "duplicate_loc", "off_canonical_prefix", "missing_lastmod", "stale_lastmod"];
    sfKinds.forEach(function (k, i) {
      var y = 34 + i * 24;
      var val = activeSfCounts[k] || 0;
      var bw = val * 42;
      svg2.appendChild(s("text", { x: 162, y: y + 13, fill: COL.fg2, "font-size": 9.3, "font-family": "monospace", "text-anchor": "end" }, k));
      svg2.appendChild(s("rect", { x: 170, y: y + 3, width: Math.max(2, bw), height: 14, rx: 3, fill: val === 0 ? COL.muted : COL.am }));
      svg2.appendChild(s("text", { x: 176 + bw, y: y + 13, fill: val === 0 ? COL.em : COL.am, "font-size": 10, "font-family": "monospace" }, String(val)));
    });
    // JSON-LD comparison sub-chart at bottom
    svg2.appendChild(s("line", { x1: 18, y1: 158, x2: w2 - 18, y2: 158, stroke: COL.grid, "stroke-width": 1 }));
    svg2.appendChild(s("text", { x: 18, y: 176, fill: COL.cy, "font-size": 10.5, "font-family": "monospace", "font-weight": "700" }, "JSON-LD BLOCKS (FIXTURE vs LIVE SITE)"));
    var jlBars = [
      { label: "fixture (8 blk)", p1: fixJl.counts_by_priority.P1, p2: fixJl.counts_by_priority.P2, p3: fixJl.counts_by_priority.P3 },
      { label: "site (55 blk)", p1: 0, p2: liveJl.counts_by_priority.P2, p3: liveJl.counts_by_priority.P3 }
    ];
    jlBars.forEach(function (jb, i) {
      var y = 186 + i * 22;
      svg2.appendChild(s("text", { x: 132, y: y + 12, fill: COL.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, jb.label));
      var x = 140;
      if (jb.p1 > 0) {
        svg2.appendChild(s("rect", { x: x, y: y + 2, width: jb.p1 * 18, height: 13, rx: 2, fill: COL.rd }));
        x += jb.p1 * 18 + 2;
      }
      if (jb.p2 > 0) {
        svg2.appendChild(s("rect", { x: x, y: y + 2, width: jb.p2 * 18, height: 13, rx: 2, fill: COL.am }));
        x += jb.p2 * 18 + 2;
      }
      if (jb.p3 > 0) {
        svg2.appendChild(s("rect", { x: x, y: y + 2, width: jb.p3 * 18, height: 13, rx: 2, fill: COL.cy }));
        x += jb.p3 * 18 + 4;
      }
      svg2.appendChild(s("text", { x: x + 4, y: y + 12, fill: COL.fg3, "font-size": 9.2, "font-family": "monospace" }, "P1:" + jb.p1 + " P2:" + jb.p2 + " P3:" + jb.p3));
    });
    var shWrap = document.getElementById("seo-health-chart");
    clear(shWrap);
    shWrap.appendChild(svg2);
    renderKpis("seo-health-kpis", [
      { label: "Sitemap Locs", value: String(sf.total_locs), tone: "cy" },
      { label: "Active Findings", value: String(sfTotalActive), tone: staleTriggered === 0 ? "em" : "am" },
      { label: "Live JSON-LD", value: liveJl.blocks + " blk / 0 err", tone: "em" },
      { label: "Live Debt", value: liveJl.counts_by_kind.missing_key + " key / " + liveJl.counts_by_kind.missing_context + " ctx", tone: "am" }
    ]);

    // Chart 3: Keyboard Shortcut Groups & WCAG 2.1.4 Character Keys
    var rowsFiltered = sc.rows.filter(function (r) {
      if (STATE.scGroup !== "ALL" && r.group !== STATE.scGroup) {
        return false;
      }
      if (STATE.scCharOnly && !r.character_key) {
        return false;
      }
      return true;
    });
    var w3 = 960;
    var h3 = 188;
    var svg3 = makeSvg("svg-shortcuts", w3, h3, "Keyboard shortcut groups, modifier chords, and WCAG 2.1.4 character-key indicators");
    var maxG = 6;
    sc.groups.forEach(function (grp, idx) {
      var grpRows = rowsFiltered.filter(function (r) { return r.group === grp; });
      var charN = grpRows.filter(function (r) { return r.character_key; }).length;
      var modN = grpRows.length - charN;
      var x = 24 + idx * 234;
      var cw = 216;
      svg3.appendChild(s("rect", { x: x, y: 18, width: cw, height: 150, rx: 10, fill: COL.panel2, stroke: STATE.scGroup === grp ? COL.cy : COL.axis, "stroke-width": STATE.scGroup === grp ? 2 : 1 }));
      var g = s("g", { "aria-label": grp + ": " + grpRows.length + " shortcuts, " + charN + " single-character" });
      g.appendChild(s("text", { x: x + 14, y: 42, fill: COL.fg, "font-size": 12.5, "font-family": "monospace", "font-weight": "700" }, grp));
      g.appendChild(s("text", { x: x + 14, y: 60, fill: COL.fg3, "font-size": 10, "font-family": "monospace" }, grpRows.length + " shown \u00b7 0 conflicts"));
      var barMax = cw - 28;
      var modW = (modN / maxG) * barMax;
      var charW = (charN / maxG) * barMax;
      svg3.appendChild(s("rect", { x: x + 14, y: 78, width: barMax, height: 22, rx: 5, fill: COL.grid }));
      if (modW > 0) {
        g.appendChild(s("rect", { x: x + 14, y: 78, width: modW, height: 22, rx: 4, fill: COL.em }));
      }
      if (charW > 0) {
        g.appendChild(s("rect", { x: x + 14 + modW, y: 78, width: charW, height: 22, rx: 4, fill: COL.am }));
      }
      g.appendChild(s("text", { x: x + 14, y: 122, fill: COL.em, "font-size": 10, "font-family": "monospace" }, "Modified/named: " + modN));
      g.appendChild(s("text", { x: x + 14, y: 140, fill: charN > 0 ? COL.am : COL.fg3, "font-size": 10, "font-family": "monospace" }, "WCAG 2.1.4 char-key: " + charN));
      bindHit(g, function () {
        var names = grpRows.map(function (r) { return r.chord + " (" + r.action + (r.character_key ? ", char-key" : "") + ")"; });
        setText("shortcuts-detail", grp + ": " + (names.length ? names.join(" | ") : "none match current filter"));
      });
      svg3.appendChild(g);
    });
    var scWrap = document.getElementById("shortcuts-chart");
    clear(scWrap);
    scWrap.appendChild(svg3);

    // Accessible Tables
    var tWrap = document.getElementById("seo-tables");
    clear(tWrap);
    var rbRows = [];
    rs.robots.forEach(function (pol) {
      pol.rows.forEach(function (r) {
        rbRows.push([pol.file, r.url, r.verdict, r.rule, r.rule_line]);
      });
    });
    tWrap.appendChild(makeTable("Robots Verdicts (SITE-AUDIT, N = 12)", ["Policy File", "URL", "Verdict", "Rule", "Line"], rbRows));
    tWrap.appendChild(makeTable(
      "Sitemap Freshness Findings (SYNTHETIC, N = " + sf.findings.length + ")",
      ["File", "Line", "Priority", "Kind", "Found"],
      sf.findings.map(function (f) { return [f.file, f.line, "P" + f.priority, f.kind, f.found]; })
    ));
    tWrap.appendChild(makeTable(
      "JSON-LD Audit Runs (SITE-AUDIT + FIXTURE, N = 63 blocks)",
      ["Root", "Pages", "Blocks", "P1", "P2", "P3"],
      jl.runs.map(function (r) {
        return [r.root, r.pages, r.blocks, r.counts_by_priority.P1 || 0, r.counts_by_priority.P2 || 0, r.counts_by_priority.P3 || 0];
      })
    ));
    tWrap.appendChild(makeTable(
      "Keyboard Shortcuts (SYNTHETIC, shown: " + rowsFiltered.length + ")",
      ["Group", "Chord", "Action", "Char-Key", "Remedy"],
      rowsFiltered.map(function (r) { return [r.group, r.chord, r.action, r.character_key ? "yes" : "no", r.remedy || "-"]; })
    ));
  }

  /* =========================================================================
   * LAB 04: Control-Evidence Matrix & Grant Milestone Timeline
   * ========================================================================= */
  function renderGrantEvidenceLab() {
    var cem = DATA.control_evidence_matrix;
    var gt = DATA.grant_timeline;
    var target = STATE.covTarget;

    var statusColor = {
      present: COL.em,
      partial: COL.am,
      missing: COL.rd,
      not_applicable: COL.muted
    };

    var readyCount = 0;
    var atRiskCount = 0;
    cem.rows.forEach(function (r) {
      if (r.completeness >= target) { readyCount += 1; } else { atRiskCount += 1; }
    });
    setText("cov-target-val", Math.round(target * 100) + "%");
    setText("cem-status-label", STATE.cemStatus === "ALL" ? "ALL (28 cells)" : STATE.cemStatus);

    var gBadge = document.getElementById("grant-verdict-badge");
    if (gBadge) {
      gBadge.textContent = Math.round(cem.coverage * 100) + "% COV \u00b7 " + gt.n_overdue + " OVERDUE";
      gBadge.className = "wgl-badge " + (readyCount === cem.rows.length && gt.n_overdue === 0 ? "wgl-badge--pass" : "wgl-badge--warn");
    }

    // Chart 1: 7 x 4 Heatmap Matrix
    var w1 = 560;
    var h1 = 278;
    var pL1 = 74;
    var cw1 = 96;
    var ch1 = 30;
    var svg1 = makeSvg("svg-cem-matrix", w1, h1, "Control to evidence coverage heatmap across 7 controls and 4 artifacts");
    cem.artifacts.forEach(function (art, ci) {
      svg1.appendChild(s("text", { x: pL1 + ci * cw1 + cw1 / 2, y: 20, fill: COL.cy, "font-size": 9.3, "font-family": "monospace", "text-anchor": "middle" }, trunc(art, 14)));
    });
    svg1.appendChild(s("text", { x: pL1 + cem.artifacts.length * cw1 + 42, y: 20, fill: COL.fg3, "font-size": 9.3, "font-family": "monospace", "text-anchor": "middle" }, "Score"));

    cem.rows.forEach(function (row, ri) {
      var y = 32 + ri * (ch1 + 4);
      svg1.appendChild(s("text", { x: pL1 - 8, y: y + 19, fill: COL.fg, "font-size": 11, "font-family": "monospace", "text-anchor": "end", "font-weight": "700" }, row.control));
      row.statuses.forEach(function (st, ci) {
        var x = pL1 + ci * cw1 + 2;
        var dimmed = STATE.cemStatus !== "ALL" && STATE.cemStatus !== st;
        var fill = statusColor[st] || COL.muted;
        var g = s("g", { "aria-label": row.control + " / " + cem.artifacts[ci] + ": " + st });
        g.appendChild(s("rect", { x: x, y: y, width: cw1 - 4, height: ch1, rx: 5, fill: fill, opacity: dimmed ? "0.18" : "0.86" }));
        g.appendChild(s("text", { x: x + (cw1 - 4) / 2, y: y + 19, fill: COL.bg, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle", "font-weight": "700" }, st === "not_applicable" ? "n/a" : st));
        bindHit(g, function () {
          setText("cem-detail", row.control + " \u00d7 " + cem.artifacts[ci] + " = " + st.toUpperCase() + " (control completeness " + Math.round(row.completeness * 100) + "%, target " + Math.round(target * 100) + "%).");
        });
        svg1.appendChild(g);
      });
      var ok = row.completeness >= target;
      svg1.appendChild(s("text", { x: pL1 + cem.artifacts.length * cw1 + 42, y: y + 19, fill: ok ? COL.em : COL.rd, "font-size": 10.5, "font-family": "monospace", "text-anchor": "middle", "font-weight": "700" }, Math.round(row.completeness * 100) + "%"));
    });
    var cmWrap = document.getElementById("cem-matrix-chart");
    clear(cmWrap);
    cmWrap.appendChild(svg1);
    renderKpis("cem-kpis", [
      { label: "Coverage", value: Math.round(cem.coverage * 100) + "%", tone: "am" },
      { label: "Ready @ Target", value: readyCount + "/" + cem.rows.length, tone: readyCount >= 4 ? "em" : "rd" },
      { label: "At Risk", value: String(atRiskCount), tone: "rd" },
      { label: "Worst Control", value: cem.worst_control, tone: "rd" }
    ]);

    // Chart 2: Artifact Completeness Stacked Bars
    var w2 = 560;
    var h2 = 278;
    var svg2 = makeSvg("svg-cem-artifacts", w2, h2, "Stacked evidence status counts for each of the four grant compliance artifacts");
    var maxStack = 18;
    cem.column_totals.forEach(function (col, i) {
      var total = col.present + col.partial + col.missing + col.not_applicable;
      if (total > maxStack) { maxStack = total; }
    });
    var slotW2 = 116;
    var pL2 = 52;
    var pT2 = 24;
    var ph2 = 196;
    cem.column_totals.forEach(function (col, i) {
      var x = pL2 + i * slotW2 + 16;
      var bw = 72;
      var yCursor = pT2 + ph2;
      var segs = [
        { k: "present", v: col.present, c: COL.em },
        { k: "partial", v: col.partial, c: COL.am },
        { k: "missing", v: col.missing, c: COL.rd },
        { k: "not_applicable", v: col.not_applicable, c: COL.muted }
      ];
      segs.forEach(function (seg) {
        if (seg.v <= 0) { return; }
        var sh = (seg.v / maxStack) * ph2;
        yCursor -= sh;
        svg2.appendChild(s("rect", { x: x, y: yCursor, width: bw, height: Math.max(2, sh), rx: 2, fill: seg.c }));
        if (sh >= 14) {
          svg2.appendChild(s("text", { x: x + bw / 2, y: yCursor + sh / 2 + 3.5, fill: COL.bg, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle", "font-weight": "700" }, String(seg.v)));
        }
      });
      svg2.appendChild(s("text", { x: x + bw / 2, y: h2 - 36, fill: COL.fg, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, trunc(col.artifact, 13)));
      svg2.appendChild(s("text", { x: x + bw / 2, y: h2 - 20, fill: col.artifact === cem.weakest_artifact ? COL.rd : COL.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, col.missing + " missing"));
    });
    var caWrap = document.getElementById("cem-artifacts-chart");
    clear(caWrap);
    caWrap.appendChild(svg2);
    renderKpis("cem-artifacts-kpis", [
      { label: "Total Cells", value: String(cem.cells), tone: "cy" },
      { label: "Present", value: String(cem.status_totals.present), tone: "em" },
      { label: "Missing", value: String(cem.status_totals.missing), tone: "rd" },
      { label: "Weakest File", value: trunc(cem.weakest_artifact, 13), tone: "rd" }
    ]);

    // Chart 3: Grant Timeline (2024-01-01 to 2029-06-01)
    var tMin = Date.parse("2024-01-01");
    var tMax = Date.parse("2029-07-01");
    function xDate(iso) {
      return 160 + ((Date.parse(iso) - tMin) / (tMax - tMin)) * 760;
    }
    var w3 = 960;
    var h3 = 205;
    var svg3 = makeSvg("svg-grant-timeline", w3, h3, "Grant award FA-2024-0117 performance period, derived 2 CFR 200.344 deadlines, and 2 CFR 200.334 retention window");
    ["2024-01-01", "2025-01-01", "2026-01-01", "2027-01-01", "2028-01-01", "2029-01-01"].forEach(function (yr) {
      var x = xDate(yr);
      svg3.appendChild(s("line", { x1: x, y1: 18, x2: x, y2: h3 - 24, stroke: COL.grid, "stroke-width": 1 }));
      svg3.appendChild(s("text", { x: x, y: h3 - 8, fill: COL.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, yr.slice(0, 4)));
    });
    // Row 0: Performance Period
    var px1 = xDate(gt.award.period_start);
    var px2 = xDate(gt.award.period_end);
    svg3.appendChild(s("text", { x: 150, y: 42, fill: COL.fg, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, "Award Period"));
    svg3.appendChild(s("rect", { x: px1, y: 30, width: Math.max(8, px2 - px1), height: 18, rx: 4, fill: COL.cy }));
    svg3.appendChild(s("text", { x: px2 + 8, y: 43, fill: COL.cy, "font-size": 9.5, "font-family": "monospace" }, gt.award.period_start + " \u2192 " + gt.award.period_end));

    // Rows 1..3: Derived statutory deadlines
    gt.derived_deadlines.forEach(function (d, i) {
      var y = 62 + i * 28;
      var dxDecl = xDate(d.declared_due);
      var dxCap = xDate(d.latest_allowed);
      svg3.appendChild(s("text", { x: 150, y: y + 13, fill: COL.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, d.id));
      var g = s("g", { "aria-label": d.id + ": declared " + d.declared_due + ", latest allowed " + d.latest_allowed + ", slack " + d.slack_days + "d" });
      g.appendChild(s("line", { x1: px2, y1: y + 9, x2: dxCap, y2: y + 9, stroke: COL.axis, "stroke-width": 4 }));
      g.appendChild(s("circle", { cx: dxDecl, cy: y + 9, r: 6.5, fill: COL.em }));
      g.appendChild(s("line", { x1: dxCap, y1: y + 2, x2: dxCap, y2: y + 16, stroke: COL.am, "stroke-width": 2.5 }));
      g.appendChild(s("text", { x: dxCap + 8, y: y + 13, fill: COL.fg2, "font-size": 9.5, "font-family": "monospace" }, d.statutory_ref + " (slack +" + d.slack_days + "d)"));
      bindHit(g, function () {
        setText("grant-detail", d.id + " [" + d.milestone_type + ", " + d.statutory_ref + "]: declared " + d.declared_due + " vs cap " + d.latest_allowed + " (" + d.cap_days + "d cap, +" + d.slack_days + "d slack).");
      });
      svg3.appendChild(g);
    });

    // Row 4: Retention window
    var rx1 = xDate(gt.derived_deadlines[0].declared_due);
    var rx2 = xDate(gt.retention.derived_until);
    svg3.appendChild(s("text", { x: 150, y: 162, fill: COL.pu, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, "Retention"));
    svg3.appendChild(s("rect", { x: rx1, y: 150, width: Math.max(8, rx2 - rx1), height: 18, rx: 4, fill: COL.pu, opacity: "0.8" }));
    svg3.appendChild(s("text", { x: rx1 + 8, y: 163, fill: COL.bg, "font-size": 9.5, "font-family": "monospace", "font-weight": "700" }, gt.retention.reference + " until " + gt.retention.derived_until));

    // as_of line
    var ax = xDate(gt.as_of);
    svg3.appendChild(s("line", { x1: ax, y1: 18, x2: ax, y2: h3 - 24, stroke: COL.rd, "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
    svg3.appendChild(s("text", { x: ax, y: 12, fill: COL.rd, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "as_of " + gt.as_of));

    var gtWrap = document.getElementById("grant-timeline-chart");
    clear(gtWrap);
    gtWrap.appendChild(svg3);
    renderKpis("grant-kpis", [
      { label: "Award", value: gt.award.id, tone: "cy" },
      { label: "Events Placed", value: gt.n_placed + "/" + gt.n_events, tone: "em" },
      { label: "Overdue", value: gt.n_overdue + " (" + gt.overdue_ids.join(",") + ")", tone: "rd" },
      { label: "Retention Until", value: gt.retention.derived_until, tone: "pu" }
    ]);

    // Accessible Tables
    var tWrap = document.getElementById("grant-tables");
    clear(tWrap);
    tWrap.appendChild(makeTable(
      "Control-to-Evidence Matrix (SYNTHETIC, N = 28 cells)",
      ["Control"].concat(cem.artifacts).concat(["Completeness", "Verdict"]),
      cem.rows.map(function (r) {
        return [r.control].concat(r.statuses).concat([Math.round(r.completeness * 100) + "%", r.completeness >= target ? "ready" : "at_risk"]);
      })
    ));
    tWrap.appendChild(makeTable(
      "Grant Statutory Deadlines (SYNTHETIC, " + gt.award.id + ")",
      ["ID", "Type", "Statutory Ref", "Cap Days", "Declared Due", "Latest Allowed", "Slack Days"],
      gt.derived_deadlines.map(function (d) {
        return [d.id, d.milestone_type, d.statutory_ref, d.cap_days, d.declared_due, d.latest_allowed, d.slack_days];
      })
    ));
  }

  /* =========================================================================
   * Exports (Offline Blob CSV / JSON)
   * ========================================================================= */
  function exportLab(labId, fmt) {
    var statusId = labId === "asset-budget" ? "budget-status"
      : labId === "a11y-meta" ? "a11y-status"
      : labId === "seo-shortcuts" ? "seo-status"
      : "grant-status";
    var statusNode = document.getElementById(statusId);

    if (fmt === "json") {
      var payload = {};
      if (labId === "asset-budget") {
        payload = { asset_budget: DATA.asset_budget, asset_budget_bars: DATA.asset_budget_bars, multiplier: STATE.budgetMult };
      } else if (labId === "a11y-meta") {
        payload = { html_meta: DATA.html_meta, css_contrast: DATA.css_contrast, svg_a11y: DATA.svg_a11y, svg_aria_enhancer: DATA.svg_aria_enhancer, form_field_label_auditor: DATA.form_field_label_auditor };
      } else if (labId === "seo-shortcuts") {
        payload = { robots_sim: DATA.robots_sim, sitemap_freshness: DATA.sitemap_freshness, jsonld_fields: DATA.jsonld_fields, shortcut_cheat_sheet: DATA.shortcut_cheat_sheet };
      } else {
        payload = { control_evidence_matrix: DATA.control_evidence_matrix, grant_timeline: DATA.grant_timeline, coverage_target: STATE.covTarget };
      }
      downloadBlob("wgl-" + labId + ".json", JSON.stringify(payload, null, 2), "application/json;charset=utf-8");
      if (statusNode) { statusNode.textContent = "Exported wgl-" + labId + ".json locally."; }
      return;
    }

    var lines = [];
    if (labId === "asset-budget") {
      lines.push("asset,kind,bytes,budget,verdict,ratio");
      DATA.asset_budget.rows.forEach(function (r) {
        lines.push([r.asset, r.kind, r.bytes, r.budget, r.verdict, r.ratio].map(csvCell).join(","));
      });
    } else if (labId === "a11y-meta") {
      lines.push("source,kind,priority,target,found");
      DATA.html_meta.findings.forEach(function (f) {
        lines.push(["html-meta", f.kind, "P" + f.priority, f.page, f.found].map(csvCell).join(","));
      });
      DATA.css_contrast.findings.forEach(function (f) {
        lines.push(["css-contrast", f.kind, "P" + f.priority, f.token, f.found].map(csvCell).join(","));
      });
    } else if (labId === "seo-shortcuts") {
      lines.push("source,group_or_file,key_or_url,verdict_or_action,detail");
      DATA.robots_sim.robots.forEach(function (pol) {
        pol.rows.forEach(function (r) {
          lines.push(["robots-sim", pol.file, r.url, r.verdict, r.rule].map(csvCell).join(","));
        });
      });
      DATA.shortcut_cheat_sheet.rows.forEach(function (r) {
        lines.push(["shortcut-cheat-sheet", r.group, r.chord, r.action, r.character_key ? "char-key" : "modified"].map(csvCell).join(","));
      });
    } else {
      lines.push("control,artifact,status,completeness");
      DATA.control_evidence_matrix.rows.forEach(function (r) {
        DATA.control_evidence_matrix.artifacts.forEach(function (art, i) {
          lines.push([r.control, art, r.statuses[i], r.completeness].map(csvCell).join(","));
        });
      });
    }
    downloadBlob("wgl-" + labId + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    if (statusNode) { statusNode.textContent = "Exported wgl-" + labId + ".csv locally."; }
  }

  /* =========================================================================
   * Wire Controls
   * ========================================================================= */
  function initControls() {
    var bMult = document.getElementById("budget-mult");
    bMult.addEventListener("input", function () {
      STATE.budgetMult = parseFloat(bMult.value);
      setText("budget-mult-val", STATE.budgetMult.toFixed(2) + "\u00d7");
      renderAssetBudgetLab();
    });
    document.getElementById("budget-mult-reset").addEventListener("click", function () {
      STATE.budgetMult = 1.0;
      bMult.value = "1.00";
      setText("budget-mult-val", "1.00\u00d7");
      renderAssetBudgetLab();
    });
    var bTop = document.getElementById("budget-top-n");
    bTop.addEventListener("input", function () {
      STATE.budgetTopN = parseInt(bTop.value, 10);
      setText("budget-top-n-val", STATE.budgetTopN + " assets");
      renderAssetBudgetLab();
    });
    var bOver = document.getElementById("budget-verdict-toggle");
    bOver.addEventListener("click", function () {
      STATE.budgetOverOnly = !STATE.budgetOverOnly;
      bOver.setAttribute("aria-pressed", STATE.budgetOverOnly ? "true" : "false");
      bOver.textContent = "Over only: " + (STATE.budgetOverOnly ? "ON" : "OFF");
      renderAssetBudgetLab();
    });
    document.querySelectorAll("[data-budget-kind]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.budgetKind = btn.getAttribute("data-budget-kind");
        syncBudgetKindChips();
        renderAssetBudgetLab();
      });
    });

    document.querySelectorAll("[data-meta-prio]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.metaPrio = btn.getAttribute("data-meta-prio");
        document.querySelectorAll("[data-meta-prio]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderA11yMetaLab();
      });
    });
    document.querySelectorAll("[data-contrast-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.contrastTarget = parseFloat(btn.getAttribute("data-contrast-target"));
        document.querySelectorAll("[data-contrast-target]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderA11yMetaLab();
      });
    });

    var sd = document.getElementById("stale-days");
    sd.addEventListener("input", function () {
      STATE.staleDays = parseInt(sd.value, 10);
      setText("stale-days-val", STATE.staleDays + " days");
      renderSeoShortcutsLab();
    });
    document.getElementById("stale-days-reset").addEventListener("click", function () {
      STATE.staleDays = 90;
      sd.value = "90";
      setText("stale-days-val", "90 days");
      renderSeoShortcutsLab();
    });
    var ck = document.getElementById("charkey-only-toggle");
    ck.addEventListener("click", function () {
      STATE.scCharOnly = !STATE.scCharOnly;
      ck.setAttribute("aria-pressed", STATE.scCharOnly ? "true" : "false");
      ck.textContent = "Char-key only: " + (STATE.scCharOnly ? "ON" : "OFF");
      renderSeoShortcutsLab();
    });
    document.querySelectorAll("[data-sc-group]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.scGroup = btn.getAttribute("data-sc-group");
        document.querySelectorAll("[data-sc-group]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderSeoShortcutsLab();
      });
    });

    var ct = document.getElementById("cov-target");
    ct.addEventListener("input", function () {
      STATE.covTarget = parseFloat(ct.value);
      renderGrantEvidenceLab();
    });
    document.getElementById("cov-target-reset").addEventListener("click", function () {
      STATE.covTarget = 0.75;
      ct.value = "0.75";
      renderGrantEvidenceLab();
    });
    document.querySelectorAll("[data-cem-status]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.cemStatus = btn.getAttribute("data-cem-status");
        document.querySelectorAll("[data-cem-status]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderGrantEvidenceLab();
      });
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var pre = document.getElementById(btn.getAttribute("data-copy-target"));
        var panel = btn.closest(".wgl-panel");
        var status = panel ? panel.querySelector(".wgl-status-msg") : null;
        if (pre) {
          copyText(pre.textContent || "", status, "Copied CLI command to clipboard.");
        }
      });
    });
  }

  initTabs();
  initControls();
  renderAssetBudgetLab();
  renderA11yMetaLab();
  renderSeoShortcutsLab();
  renderGrantEvidenceLab();
})();
