/* svg-picture-zindex-a11y-lab.js -- PF-45 / W95-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.SVG_PICTURE_ZINDEX_DATA;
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
    activeTab: "svg-desc-alt-lab",
    saFilter: "all",
    saSearch: "",
    saAltCap: 125,
    pdFilter: "all",
    pdSearch: "",
    pdAsyncFloor: 90,
    bzFilter: "all",
    bzSearch: "",
    bzCeiling: 1000,
    psFilter: "all",
    psSearch: "",
    psClipCap: 300
  };

  var exportRows = {
    "svg-desc-alt-lab": [],
    "picture-decoding-lab": [],
    "button-zindex-lab": [],
    "pipeline-scripts-lab": []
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
    var t = String(s || "")
      .replace(/\.html$/, "")
      .replace(/\.py$/, "")
      .replace(/^site\//, "")
      .replace(/^case-studies\//, "")
      .replace(/-hook-12s$/, "");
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
    var card = el("div", "spz-kpi");
    card.appendChild(el("span", "spz-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "spz-kpi-label", label));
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

  /* ================= VIEW 01: SVG <title>/<desc> (W168) & Alt-Text Quality ================= */
  function renderSvgDescAlt() {
    var sa = DATA.svg_desc_alt;
    var q = state.saSearch.trim().toLowerCase();
    var cap = state.saAltCap;

    var overCapQ3 = sa.q3_items.filter(function (item) {
      return item.chars > cap;
    }).length;

    var filtered = sa.findings.filter(function (row) {
      if (state.saFilter !== "all" && row.category !== state.saFilter) {
        return false;
      }
      if (q && (row.source + " " + row.law + " " + row.page + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var badge = document.getElementById("sa-status-badge");
    if (badge) {
      badge.textContent = "ALT CAP " + cap + "c -> " + overCapQ3 + "/14 Q3 OVER";
    }

    var kpis = document.getElementById("sa-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(sa.w168_svgs_seen + " SVGs (" + sa.w168_errors + " err)", "W168 inline SVGs across 34 pages", "spz-kpi-val--ok"));
    kpis.appendChild(makeKpi(sa.w168_advisories + " (1 A1 / 40 A4)", "W168 description reachability adv", "spz-kpi-val--am"));
    kpis.appendChild(makeKpi(sa.alt_finding_count + " (" + overCapQ3 + " > " + cap + "c)", "alt-text-quality.json findings", overCapQ3 > 8 ? "spz-kpi-val--rd" : "spz-kpi-val--cy"));
    kpis.appendChild(makeKpi(sa.alt_by_law.M2 + " M2 / " + sa.alt_by_law.M1 + " M1", "Dim mismatch & missing reserves", "spz-kpi-val--pu"));

    // SVG 1: Top W168 A4/A1 SVG Pages
    var slot1 = document.getElementById("sa-w168-svg");
    clearNode(slot1);
    var w = 560;
    var h = 286;
    var svg1 = makeSvgRoot(
      w,
      h,
      "svg-w168-pages",
      "W168 SVG Description Reachability Top Pages",
      "Horizontal bar chart showing the top 10 portfolio pages with W168 A4 undescribed complex inline SVGs and the single A1 unreferenced desc element."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left1 = 186;
    var plotW1 = 280;
    var maxHits = 4;

    sa.w168_top_pages.forEach(function (p, idx) {
      var y = 20 + idx * 25;
      var total = p.a4 + p.a1;
      var bw = Math.max(16, (total / maxHits) * plotW1);
      var col = total >= 3 ? COLORS.am : COLORS.cy;
      svg1.appendChild(svgEl("text", { x: left1 - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(p.page, 25)));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: plotW1, height: 15, rx: 4, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 15, rx: 4, fill: col }));
      var lbl = p.a4 + " A4" + (p.a1 ? " + 1 A1" : "");
      svg1.appendChild(svgEl("text", { x: left1 + plotW1 + 8, y: y + 13, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, lbl));
    });
    svg1.appendChild(svgEl("text", { x: w - 12, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, "200 SVGs: 134 decorative | 5 <title> | 1 <desc> (A1) | 40 A4 | 0 E1/E2"));
    slot1.appendChild(svg1);

    // SVG 2: Q3 Alt-Text Lengths vs Interactive Cap
    var slot2 = document.getElementById("sa-alt-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "svg-alt-q3",
      "Alt-Text Q3 Character Lengths vs Interactive Ceiling",
      "Horizontal bar chart comparing the top 10 verbose alt attributes from alt-text-quality.json against the interactive character budget slider."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left2 = 176;
    var plotW2 = 300;
    var maxCh = 300;
    var topQ3 = sa.q3_items.slice(0, 10);

    topQ3.forEach(function (item, idx) {
      var y = 24 + idx * 24;
      var over = item.chars > cap;
      var bw = Math.max(10, (Math.min(item.chars, maxCh) / maxCh) * plotW2);
      var col = over ? COLORS.rd : COLORS.em;
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortLabel(item.page, 24)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: plotW2, height: 14, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 14, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: left2 + plotW2 + 8, y: y + 12, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, item.chars + "c"));
    });

    var capX = left2 + (Math.min(cap, maxCh) / maxCh) * plotW2;
    svg2.appendChild(svgEl("line", { x1: capX, y1: 16, x2: capX, y2: 266, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: Math.min(capX + 4, w - 76), y: 14, fill: COLORS.am, "font-size": 9.8, "font-family": "monospace" }, "cap=" + cap + "c"));
    slot2.appendChild(svg2);

    // Table 1: Combined findings ledger
    var tbody = document.getElementById("sa-tbody");
    clearNode(tbody);
    exportRows["svg-desc-alt-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "spz-empty", "No SVG or alt-text findings match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "spz-mono", row.source));
        var tdL = el("td");
        tdL.appendChild(el("code", "", row.law));
        tr.appendChild(tdL);
        var tdP = el("td");
        tdP.appendChild(el("code", "", row.page));
        tr.appendChild(tdP);
        var overQ3 = row.law === "Q3" && row.chars !== null && row.chars > cap;
        tr.appendChild(el("td", overQ3 ? "spz-tone-err" : "spz-mono", row.metric));
        tr.appendChild(el("td", overQ3 ? "spz-tone-err" : "spz-tone-warn", overQ3 ? "OVER CAP" : row.severity.toUpperCase()));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["svg-desc-alt-lab"].push({
          source: row.source,
          law: row.law,
          page: row.page,
          metric: row.metric,
          severity: overQ3 ? "over_cap" : row.severity,
          detail: row.detail
        });
      });
    }

    // Table 2: W168 + Alt-Text Laws Matrix
    var lbody = document.getElementById("sa-laws-tbody");
    clearNode(lbody);
    sa.w168_laws.forEach(function (l) {
      var tr = el("tr");
      tr.appendChild(el("td", "spz-mono", "W168 SVG Parity"));
      var tdC = el("td");
      tdC.appendChild(el("code", "", l.code));
      tr.appendChild(tdC);
      tr.appendChild(el("td", "spz-mono", l.name));
      tr.appendChild(el("td", l.severity === "error" ? "spz-tone-err" : "spz-tone-warn", l.severity.toUpperCase()));
      tr.appendChild(el("td", l.hits === 0 ? "spz-tone-ok" : "spz-tone-warn", String(l.hits)));
      tr.appendChild(el("td", "", l.rule));
      lbody.appendChild(tr);
    });
    sa.alt_laws.forEach(function (l) {
      var tr = el("tr");
      tr.appendChild(el("td", "spz-mono", "alt-text-quality.json"));
      var tdC = el("td");
      tdC.appendChild(el("code", "", l.code));
      tr.appendChild(tdC);
      tr.appendChild(el("td", "spz-mono", l.name));
      tr.appendChild(el("td", "spz-tone-warn", l.severity.toUpperCase()));
      tr.appendChild(el("td", "spz-tone-warn", String(l.hits)));
      tr.appendChild(el("td", "", l.rule));
      lbody.appendChild(tr);
    });
  }

  /* ================= VIEW 02: <picture> Ladder (W169) & decoding="async" (W316) ================= */
  function renderPictureDecoding() {
    var pd = DATA.picture_decoding;
    var q = state.pdSearch.trim().toLowerCase();
    var floor = state.pdAsyncFloor;

    var belowFloor = pd.w316_pages_list.filter(function (p) {
      return p.async_pct < floor;
    }).length;
    var passPages = pd.w316_pages_list.length - belowFloor;

    var combined = [];
    pd.w316_pages_list.forEach(function (p) {
      combined.push({
        kind: "w316_page",
        axis: "W316 <img>",
        subject: p.page,
        metric: p.imgs + " imgs (" + p.async + "a / " + p.sync + "s / " + p.absent + "x)",
        valStr: p.async_pct.toFixed(1) + "% async",
        heroStr: "hero=" + p.hero + " | lazy=" + p.lazy,
        status: p.async_pct < floor ? "BELOW " + floor + "% FLOOR (" + p.status + ")" : p.status,
        warn: p.async_pct < floor || p.status !== "clean"
      });
    });
    pd.w169_scenarios.forEach(function (s) {
      combined.push({
        kind: "w169_law",
        axis: "W169 <picture>",
        subject: s.code,
        metric: s.chain,
        valStr: s.severity.toUpperCase() + " (0 live)",
        heroStr: s.rank_flow,
        status: s.detail,
        warn: s.severity === "error"
      });
    });

    var filtered = combined.filter(function (row) {
      if (state.pdFilter !== "all" && row.kind !== state.pdFilter) {
        return false;
      }
      if (q && (row.axis + " " + row.subject + " " + row.metric + " " + row.valStr + " " + row.status).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var badge = document.getElementById("pd-status-badge");
    if (badge) {
      badge.textContent = "FLOOR " + floor + "% -> " + passPages + "/" + pd.w316_pages_list.length + " PASS";
    }

    var kpis = document.getElementById("pd-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(pd.w316_decoding.async + " / " + pd.w316_imgs + " (92.7%)", "<img> with decoding=async", "spz-kpi-val--ok"));
    kpis.appendChild(makeKpi(pd.w316_gate_errors + " N1 / " + pd.w316_advisories + " N3", "W316 errors / LCP sync adv", "spz-kpi-val--am"));
    kpis.appendChild(makeKpi(pd.w169_pictures_total + " / " + pd.w169_html_files + " pages", "W169 <picture> chains (honest 0)", "spz-kpi-val--cy"));
    kpis.appendChild(makeKpi(belowFloor + " < " + floor + "% floor", "Pages below interactive gate", belowFloor > 0 ? "spz-kpi-val--rd" : "spz-kpi-val--ok"));

    // SVG 1: W316 Per-Page Async % vs Floor
    var slot1 = document.getElementById("pd-decoding-svg");
    clearNode(slot1);
    var w = 560;
    var h = 286;
    var svg1 = makeSvgRoot(
      w,
      h,
      "W316 Per-Page Image Async Decoding Percentage",
      "Horizontal bar chart of async image decoding percentages for the top 10 image-bearing pages compared against the interactive coverage floor."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left1 = 186;
    var plotW1 = 278;
    var topPages = pd.w316_pages_list.slice(0, 10);

    topPages.forEach(function (p, idx) {
      var y = 24 + idx * 24;
      var under = p.async_pct < floor;
      var bw = Math.max(8, (p.async_pct / 100) * plotW1);
      var col = under ? COLORS.am : COLORS.em;
      svg1.appendChild(svgEl("text", { x: left1 - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortLabel(p.page, 25)));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: plotW1, height: 14, rx: 3, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 14, rx: 3, fill: col }));
      svg1.appendChild(svgEl("text", { x: left1 + plotW1 + 8, y: y + 12, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, p.async + "/" + p.imgs + " (" + p.async_pct.toFixed(0) + "%)"));
    });

    var floorX = left1 + (floor / 100) * plotW1;
    svg1.appendChild(svgEl("line", { x1: floorX, y1: 16, x2: floorX, y2: 268, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(floorX - 4, w - 12), y: 14, fill: COLORS.cy, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, "floor=" + floor + "%"));
    slot1.appendChild(svg1);

    // SVG 2: W169 Canonical Format Ladder & O1-O4 Anti-Patterns
    var slot2 = document.getElementById("pd-ladder-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "W169 Picture Format Ladder Rank Order and Anti-Patterns",
      "Diagram showing canonical AVIF rank 0 to WebP rank 1 to universal raster rank 2 format ladder plus the four W169 error and advisory rules."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    // Canonical ladder header strip
    var rungs = [
      { label: "Rank 0: image/avif", x: 18, col: COLORS.em },
      { label: "Rank 1: image/webp", x: 196, col: COLORS.cy },
      { label: "Rank 2: jpeg/png/svg", x: 374, col: COLORS.pu }
    ];
    rungs.forEach(function (r) {
      svg2.appendChild(svgEl("rect", { x: r.x, y: 16, width: 166, height: 34, rx: 7, fill: COLORS.panel2, stroke: r.col, "stroke-width": 1.5 }));
      svg2.appendChild(svgEl("text", { x: r.x + 83, y: 37, fill: r.col, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, r.label));
    });
    svg2.appendChild(svgEl("text", { x: 190, y: 37, fill: COLORS.fg3, "font-size": 12, "text-anchor": "middle", "font-family": "monospace" }, ">"));
    svg2.appendChild(svgEl("text", { x: 368, y: 37, fill: COLORS.fg3, "font-size": 12, "text-anchor": "middle", "font-family": "monospace" }, ">"));

    // 4 W169 Law rows
    pd.w169_scenarios.forEach(function (s, idx) {
      var y = 68 + idx * 50;
      var col = s.severity === "error" ? COLORS.rd : COLORS.am;
      svg2.appendChild(svgEl("rect", { x: 18, y: y, width: w - 36, height: 42, rx: 7, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1 }));
      svg2.appendChild(svgEl("rect", { x: 18, y: y, width: 6, height: 42, rx: 2, fill: col }));
      svg2.appendChild(svgEl("text", { x: 34, y: y + 17, fill: col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, s.code + " [" + s.severity.toUpperCase() + " | 0 live hits]"));
      svg2.appendChild(svgEl("text", { x: 34, y: y + 34, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "Anti-pattern: " + s.chain + "  (" + s.rank_flow + ")"));
    });
    svg2.appendChild(svgEl("text", { x: w - 18, y: h - 6, fill: COLORS.fg3, "font-size": 9.2, "text-anchor": "end", "font-family": "monospace" }, "Live site/ census: 128 HTML files, 0 <picture> chains (honest no-op PASS)"));
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("pd-tbody");
    clearNode(tbody);
    exportRows["picture-decoding-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "spz-empty", "No picture or decoding rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "spz-mono", row.axis));
        var tdS = el("td");
        tdS.appendChild(el("code", "", row.subject));
        tr.appendChild(tdS);
        tr.appendChild(el("td", "spz-mono", row.metric));
        tr.appendChild(el("td", row.warn ? "spz-tone-warn" : "spz-tone-ok", row.valStr));
        tr.appendChild(el("td", "spz-mono", row.heroStr));
        tr.appendChild(el("td", "", row.status));
        tbody.appendChild(tr);

        exportRows["picture-decoding-lab"].push({
          axis: row.axis,
          page_or_law: row.subject,
          count_or_chain: row.metric,
          async_pct_or_severity: row.valStr,
          hero_or_rank: row.heroStr,
          status: row.status
        });
      });
    }

    // Table 2: Laws
    var lbody = document.getElementById("pd-laws-tbody");
    clearNode(lbody);
    pd.w169_scenarios.forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", "spz-mono", "W169 <picture>"));
      var tdC = el("td");
      tdC.appendChild(el("code", "", s.code));
      tr.appendChild(tdC);
      tr.appendChild(el("td", s.severity === "error" ? "spz-tone-err" : "spz-tone-warn", s.severity.toUpperCase()));
      tr.appendChild(el("td", "spz-tone-ok", String(s.hits)));
      tr.appendChild(el("td", "", s.detail));
      lbody.appendChild(tr);
    });
    pd.w316_laws.forEach(function (l) {
      var tr = el("tr");
      tr.appendChild(el("td", "spz-mono", "W316 decoding"));
      var tdC = el("td");
      tdC.appendChild(el("code", "", l.code + " " + l.name));
      tr.appendChild(tdC);
      tr.appendChild(el("td", l.severity === "error" ? "spz-tone-err" : "spz-tone-warn", l.severity.toUpperCase()));
      tr.appendChild(el("td", l.hits === 0 ? "spz-tone-ok" : "spz-tone-warn", String(l.hits)));
      tr.appendChild(el("td", "", l.rule));
      lbody.appendChild(tr);
    });
  }

  /* ================= VIEW 03: Button Submit-Modifier (W315) & CSS z-index (W317) ================= */
  function renderButtonZindex() {
    var bz = DATA.button_zindex;
    var q = state.bzSearch.trim().toLowerCase();
    var ceil = state.bzCeiling;

    var declsOverCeil = bz.w317_values.reduce(function (acc, item) {
      return acc + (item.value > ceil ? item.count : 0);
    }, 0);

    var filtered = bz.ledger.filter(function (row) {
      if (state.bzFilter !== "all" && row.category !== state.bzFilter) {
        return false;
      }
      if (q && (row.axis + " " + row.page + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var badge = document.getElementById("bz-status-badge");
    if (badge) {
      badge.textContent = "CEILING " + ceil + " -> " + declsOverCeil + " Z1 DECLS";
    }

    var kpis = document.getElementById("bz-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(bz.w315_controls.toLocaleString() + " (0 err)", "W315 controls (2,240b / 357i)", "spz-kpi-val--ok"));
    kpis.appendChild(makeKpi(bz.w317_decls + " (" + bz.w317_gate_errors + " Z4/Z5)", "W317 z-index decls / 64 CSS", "spz-kpi-val--cy"));
    kpis.appendChild(makeKpi(declsOverCeil + " > " + ceil + " ceiling", "Decls exceeding interactive Z1 cap", declsOverCeil > 0 ? "spz-kpi-val--am" : "spz-kpi-val--ok"));
    kpis.appendChild(makeKpi(bz.w317_sprawl_count + " sprawl / " + bz.w317_counts.Z3 + " Z3", "Pages >8 tiers & static z-index", "spz-kpi-val--pu"));

    // SVG 1: W317 z-index Value Histogram vs Ceiling
    var slot1 = document.getElementById("bz-zindex-svg");
    clearNode(slot1);
    var w = 560;
    var h = 286;
    var svg1 = makeSvgRoot(
      w,
      h,
      "W317 CSS z-index Value Histogram",
      "Horizontal bar chart of the top 10 integer z-index declaration values colored by whether each exceeds the interactive ceiling slider."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var topZ = bz.w317_values.slice(0, 10);
    var left1 = 92;
    var plotW1 = 360;
    var maxCnt = 280;

    topZ.forEach(function (v, idx) {
      var y = 20 + idx * 25;
      var over = v.value > ceil;
      var bw = Math.max(8, (v.count / maxCnt) * plotW1);
      var col = over ? COLORS.rd : (v.value >= 900 ? COLORS.am : COLORS.cy);
      svg1.appendChild(svgEl("text", { x: left1 - 10, y: y + 13, fill: over ? COLORS.rd : COLORS.fg2, "font-size": 10.5, "font-weight": over ? "700" : "400", "text-anchor": "end", "font-family": "monospace" }, "z=" + v.label));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: plotW1, height: 15, rx: 4, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 15, rx: 4, fill: col }));
      svg1.appendChild(svgEl("text", { x: left1 + plotW1 + 8, y: y + 13, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, v.count + "x" + (over ? " >CAP" : "")));
    });
    svg1.appendChild(svgEl("text", { x: w - 12, y: h - 6, fill: COLORS.fg3, "font-size": 9.3, "text-anchor": "end", "font-family": "monospace" }, "PF-45 skip-link dogfoods z-index: 900 (<= 1000 ceiling, 0 Z1/Z3/Z4/Z5)"));
    slot1.appendChild(svg1);

    // SVG 2: W315 Input Type Census
    var slot2 = document.getElementById("bz-controls-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "W315 HTML Input Type Census Across 128 Pages",
      "Horizontal bar chart of all 8 active HTML input types totaling 357 inputs alongside 2,240 explicit buttons with zero T1 through T7 errors."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left2 = 110;
    var plotW2 = 344;
    var maxIn = 200;
    var palette = [COLORS.em, COLORS.cy, COLORS.pu, COLORS.am, COLORS.cy, COLORS.fg2, COLORS.em, COLORS.em];

    bz.w315_input_types.forEach(function (it, idx) {
      var y = 26 + idx * 29;
      var bw = Math.max(8, (it.count / maxIn) * plotW2);
      var col = palette[idx % palette.length];
      svg2.appendChild(svgEl("text", { x: left2 - 10, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, "type=" + it.type));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: plotW2, height: 17, rx: 4, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 17, rx: 4, fill: col }));
      svg2.appendChild(svgEl("text", { x: left2 + plotW2 + 8, y: y + 14, fill: col, "font-size": 10.2, "font-weight": "700", "font-family": "monospace" }, String(it.count)));
    });
    svg2.appendChild(svgEl("text", { x: w - 12, y: h - 8, fill: COLORS.em, "font-size": 9.8, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, "2,240 <button> + 357 <input> = 2,597 controls | T1-T7 = 0"));
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("bz-tbody");
    clearNode(tbody);
    exportRows["button-zindex-lab"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "spz-empty", "No button or z-index rows match the current filter.");
      tdE.setAttribute("colspan", "5");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "spz-mono", row.axis));
        var tdP = el("td");
        tdP.appendChild(el("code", "", row.page));
        tr.appendChild(tdP);
        tr.appendChild(el("td", "spz-mono", row.metric));
        var overCeil = row.max_z > ceil;
        var stText = overCeil ? "OVER " + ceil : (row.severity === "ok" ? "CLEAN" : "ADVISORY");
        var stCls = overCeil ? "spz-tone-err" : (row.severity === "ok" ? "spz-tone-ok" : "spz-tone-warn");
        tr.appendChild(el("td", stCls, stText));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["button-zindex-lab"].push({
          axis: row.axis,
          page: row.page,
          metric: row.metric,
          status: stText,
          detail: row.detail
        });
      });
    }

    // Table 2: 12 Laws
    var lbody = document.getElementById("bz-laws-tbody");
    clearNode(lbody);
    bz.laws.forEach(function (l) {
      var tr = el("tr");
      tr.appendChild(el("td", "spz-mono", l.auditor));
      var tdC = el("td");
      tdC.appendChild(el("code", "", l.code));
      tr.appendChild(tdC);
      tr.appendChild(el("td", "spz-mono", l.name));
      tr.appendChild(el("td", l.severity === "error" ? "spz-tone-err" : "spz-tone-warn", l.severity.toUpperCase()));
      tr.appendChild(el("td", l.hits === 0 ? "spz-tone-ok" : "spz-tone-warn", String(l.hits)));
      lbody.appendChild(tr);
    });
  }

  /* ================= VIEW 04: 8 Remaining Scripts & Showcase Clip Pipeline ================= */
  function renderPipelineScripts() {
    var ps = DATA.pipeline_scripts;
    var q = state.psSearch.trim().toLowerCase();
    var clipCap = state.psClipCap;

    var filteredScripts = DATA.scripts.filter(function (s) {
      if (state.psFilter !== "all" && s.group !== state.psFilter) {
        return false;
      }
      if (q && (s.name + " " + s.dir + " " + s.wave + " " + s.group + " " + s.summary).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var overClip = ps.hook_clips.filter(function (c) {
      return c.kb > clipCap;
    }).length;

    var badge = document.getElementById("ps-status-badge");
    if (badge) {
      badge.textContent = "CAP " + clipCap + " KB -> " + (ps.hook_clips.length - overClip) + "/8 UNDER";
    }

    var kpis = document.getElementById("ps-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(DATA.n_scripts + " CLIs / " + DATA.scripts_lines_total.toLocaleString() + "L", "5 l3-portfolio + 8 scripts (100%)", "spz-kpi-val--ok"));
    kpis.appendChild(makeKpi(ps.metric_chips.cards + " cards / " + ps.metric_chips.chips + " chips", "Metric chips & 5 glossary terms OK", "spz-kpi-val--cy"));
    kpis.appendChild(makeKpi(ps.intro_video.duration_s + "s / " + ps.intro_video.size_mib + " MiB", "Intro master (10/10 gates pass)", "spz-kpi-val--pu"));
    kpis.appendChild(makeKpi(ps.tour_digest.manifest_gaps + " gaps (rc=2)", "Honest tour_digest (24 vs 14 vids)", "spz-kpi-val--am"));

    // SVG 1: 8 Social-Hook Clips KB vs Cap
    var slot1 = document.getElementById("ps-clips-svg");
    clearNode(slot1);
    var w = 560;
    var h = 296;
    var svg1 = makeSvgRoot(
      w,
      h,
      "Eight Deterministic 12s Social Hook Clips Size Budget",
      "Horizontal bar chart of all 8 rendered 12-second H.264 social-hook MP4 clips in kilobytes compared against the interactive kilobyte cap slider."
    );
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left1 = 170;
    var plotW1 = 298;
    var maxKb = 1200;

    ps.hook_clips.forEach(function (c, idx) {
      var y = 26 + idx * 32;
      var over = c.kb > clipCap;
      var bw = Math.max(14, (Math.min(c.kb, maxKb) / maxKb) * plotW1);
      var col = over ? COLORS.rd : COLORS.em;
      svg1.appendChild(svgEl("text", { x: left1 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(c.slug, 22)));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: plotW1, height: 17, rx: 4, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 17, rx: 4, fill: col }));
      svg1.appendChild(svgEl("text", { x: left1 + plotW1 + 8, y: y + 14, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, c.kb.toFixed(1) + " KB"));
    });

    var capX1 = left1 + (Math.min(clipCap, maxKb) / maxKb) * plotW1;
    svg1.appendChild(svgEl("line", { x1: capX1, y1: 16, x2: capX1, y2: 280, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX1 + 4, w - 76), y: 14, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "cap=" + clipCap + "KB"));
    slot1.appendChild(svg1);

    // SVG 2: All 13 Wired Scripts LOC & RC
    var slot2 = document.getElementById("ps-scripts-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(
      w,
      h,
      "All 13 Wired Scripts Line Counts and Exit Codes",
      "Horizontal bar chart of all 13 Python scripts wired into PF-45 totaling 6,077 lines colored by live exit code."
    );
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxLoc = 980;
    var left2 = 186;
    var plotW2 = 282;

    DATA.scripts.forEach(function (s, idx) {
      var y = 14 + idx * 21;
      var bw = Math.max(10, (Math.min(s.lines, maxLoc) / maxLoc) * plotW2);
      var col = s.rc === 0 ? COLORS.em : (s.rc === 1 ? COLORS.am : COLORS.rd);
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.0, "text-anchor": "end", "font-family": "monospace" }, shortLabel(s.name, 26)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: plotW2, height: 13, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 13, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: left2 + plotW2 + 6, y: y + 12, fill: col, "font-size": 9.0, "font-weight": "700", "font-family": "monospace" }, s.lines + "L rc=" + s.rc));
    });
    slot2.appendChild(svg2);

    // CLI Runbook Cards (Copy Only)
    var grid = document.getElementById("ps-cli-grid");
    clearNode(grid);
    if (!filteredScripts.length) {
      grid.appendChild(el("p", "spz-empty", "No scripts match the current filter."));
    } else {
      filteredScripts.forEach(function (s) {
        var card = el("article", "spz-cli-card");
        var top = el("div", "spz-cli-top");
        top.appendChild(el("span", "spz-cli-name", s.name));
        top.appendChild(el("span", "spz-cli-meta", s.wave + " | rc=" + s.rc));
        card.appendChild(top);
        card.appendChild(el("span", "spz-cli-meta", s.dir + " | " + s.lines + "L / " + s.bytes.toLocaleString() + " B"));
        card.appendChild(el("p", "spz-cli-desc", s.summary));
        card.appendChild(el("pre", "spz-cli-cmd", s.cmd));
        var copyBtn = el("button", "spz-cli-copy", "Copy CLI Command");
        copyBtn.setAttribute("type", "button");
        copyBtn.addEventListener("click", function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(s.cmd).then(function () {
              copyBtn.textContent = "Copied!";
              announce("ps-status", "Copied " + s.name + " command to clipboard.");
              window.setTimeout(function () {
                copyBtn.textContent = "Copy CLI Command";
              }, 1400);
            }).catch(function () {
              announce("ps-status", "Clipboard unavailable; copy from code box above.");
            });
          } else {
            announce("ps-status", "Clipboard unavailable; copy from code box above.");
          }
        });
        card.appendChild(copyBtn);
        grid.appendChild(card);
      });
    }

    // Table 1: 8 Hook Clips + Intro Master
    var cBody = document.getElementById("ps-clips-tbody");
    clearNode(cBody);
    ps.hook_clips.forEach(function (c) {
      var tr = el("tr");
      var tdS = el("td");
      tdS.appendChild(el("code", "", c.slug + ".mp4"));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "spz-mono", c.resolution + " " + c.codec));
      tr.appendChild(el("td", "spz-mono", c.duration_s.toFixed(1) + "s"));
      tr.appendChild(el("td", "spz-mono", c.bytes.toLocaleString() + " B (" + c.kb.toFixed(1) + " KB)"));
      var over = c.kb > clipCap;
      tr.appendChild(el("td", over ? "spz-tone-err" : "spz-tone-ok", over ? "OVER " + clipCap + " KB" : "UNDER CAP"));
      cBody.appendChild(tr);
    });
    var trM = el("tr");
    var tdM = el("td");
    tdM.appendChild(el("code", "", "PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4"));
    trM.appendChild(tdM);
    trM.appendChild(el("td", "spz-mono", ps.intro_video.resolution + " h264/yuv420p +aac"));
    trM.appendChild(el("td", "spz-mono", ps.intro_video.duration_s + "s"));
    trM.appendChild(el("td", "spz-mono", ps.intro_video.size_bytes.toLocaleString() + " B (" + ps.intro_video.size_mib + " MiB)"));
    trM.appendChild(el("td", "spz-tone-ok", ps.intro_video.checks_passed + "/" + ps.intro_video.checks_total + " GATES PASS"));
    cBody.appendChild(trM);

    // Table 2: All 13 Wired Scripts
    var sBody = document.getElementById("ps-scripts-tbody");
    clearNode(sBody);
    exportRows["pipeline-scripts-lab"] = [];
    filteredScripts.forEach(function (s) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "spz-mono", s.dir + " / " + s.wave));
      tr.appendChild(el("td", "spz-mono", s.lines + "L / " + s.bytes.toLocaleString() + "B"));
      var cls = s.rc === 0 ? "spz-tone-ok" : (s.rc === 1 ? "spz-tone-warn" : "spz-tone-err");
      tr.appendChild(el("td", cls, "rc=" + s.rc));
      tr.appendChild(el("td", "", s.summary));
      sBody.appendChild(tr);

      exportRows["pipeline-scripts-lab"].push({
        script: s.name,
        directory: s.dir,
        group: s.group,
        wave: s.wave,
        lines: s.lines,
        bytes: s.bytes,
        rc: s.rc,
        summary: s.summary,
        cmd: s.cmd
      });
    });
  }

  /* ================= Export Handlers ================= */
  function exportLab(labId, fmt) {
    var rows = exportRows[labId] || [];
    var statusMap = {
      "svg-desc-alt-lab": "sa-status",
      "picture-decoding-lab": "pd-status",
      "button-zindex-lab": "bz-status",
      "pipeline-scripts-lab": "ps-status"
    };
    var statusId = statusMap[labId];
    if (!rows.length) {
      announce(statusId, "No rows to export under current filter.");
      return;
    }
    if (fmt === "json") {
      var payload = JSON.stringify({
        feature_id: DATA.feature_id,
        wave: DATA.wave,
        lab: labId,
        generated_date: DATA.generated_date,
        row_count: rows.length,
        rows: rows
      }, null, 2);
      downloadBlob("pf45-" + labId + ".json", payload, "application/json;charset=utf-8");
      announce(statusId, "Exported " + rows.length + " rows as JSON.");
      return;
    }
    var keys = Object.keys(rows[0]);
    var lines = [keys.map(safeCsvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(keys.map(function (k) {
        return safeCsvCell(r[k]);
      }).join(","));
    });
    downloadBlob("pf45-" + labId + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
    announce(statusId, "Exported " + rows.length + " formula-safe rows as CSV.");
  }

  /* ================= ARIA Tabs ================= */
  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

    function activate(tabId, focusTab) {
      state.activeTab = tabId;
      tabs.forEach(function (t) {
        var on = t.getAttribute("data-tab") === tabId;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.setAttribute("tabindex", on ? "0" : "-1");
        if (on && focusTab) {
          t.focus();
        }
      });
      panels.forEach(function (p) {
        var on = p.id === "panel-" + tabId;
        if (on) {
          p.removeAttribute("hidden");
        } else {
          p.setAttribute("hidden", "");
        }
      });
    }

    tabs.forEach(function (t, idx) {
      t.addEventListener("click", function () {
        activate(t.getAttribute("data-tab"), false);
      });
      t.addEventListener("keydown", function (ev) {
        var next = null;
        if (ev.key === "ArrowRight") {
          next = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          next = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          next = 0;
        } else if (ev.key === "End") {
          next = tabs.length - 1;
        }
        if (next !== null) {
          ev.preventDefault();
          activate(tabs[next].getAttribute("data-tab"), true);
        }
      });
    });
  }

  /* ================= Wiring ================= */
  function initControls() {
    bindChipGroup("data-sa-filter", "saFilter", renderSvgDescAlt);
    bindChipGroup("data-pd-filter", "pdFilter", renderPictureDecoding);
    bindChipGroup("data-bz-filter", "bzFilter", renderButtonZindex);
    bindChipGroup("data-ps-filter", "psFilter", renderPipelineScripts);

    var saSearch = document.getElementById("sa-search");
    if (saSearch) {
      saSearch.addEventListener("input", function () {
        state.saSearch = saSearch.value;
        renderSvgDescAlt();
      });
    }
    var saAlt = document.getElementById("sa-alt-slider");
    var saAltVal = document.getElementById("sa-alt-val");
    if (saAlt) {
      saAlt.addEventListener("input", function () {
        state.saAltCap = Number(saAlt.value);
        if (saAltVal) saAltVal.textContent = state.saAltCap + " chars";
        renderSvgDescAlt();
      });
    }

    var pdSearch = document.getElementById("pd-search");
    if (pdSearch) {
      pdSearch.addEventListener("input", function () {
        state.pdSearch = pdSearch.value;
        renderPictureDecoding();
      });
    }
    var pdAsync = document.getElementById("pd-async-slider");
    var pdAsyncVal = document.getElementById("pd-async-val");
    if (pdAsync) {
      pdAsync.addEventListener("input", function () {
        state.pdAsyncFloor = Number(pdAsync.value);
        if (pdAsyncVal) pdAsyncVal.textContent = state.pdAsyncFloor + "%";
        renderPictureDecoding();
      });
    }

    var bzSearch = document.getElementById("bz-search");
    if (bzSearch) {
      bzSearch.addEventListener("input", function () {
        state.bzSearch = bzSearch.value;
        renderButtonZindex();
      });
    }
    var bzCeil = document.getElementById("bz-ceil-slider");
    var bzCeilVal = document.getElementById("bz-ceil-val");
    if (bzCeil) {
      bzCeil.addEventListener("input", function () {
        state.bzCeiling = Number(bzCeil.value);
        if (bzCeilVal) bzCeilVal.textContent = String(state.bzCeiling);
        renderButtonZindex();
      });
    }

    var psSearch = document.getElementById("ps-search");
    if (psSearch) {
      psSearch.addEventListener("input", function () {
        state.psSearch = psSearch.value;
        renderPipelineScripts();
      });
    }
    var psClip = document.getElementById("ps-clip-slider");
    var psClipVal = document.getElementById("ps-clip-val");
    if (psClip) {
      psClip.addEventListener("input", function () {
        state.psClipCap = Number(psClip.value);
        if (psClipVal) psClipVal.textContent = state.psClipCap + " KB";
        renderPipelineScripts();
      });
    }

    Array.prototype.slice.call(document.querySelectorAll("[data-export]")).forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });
  }

  initTabs();
  initControls();
  renderSvgDescAlt();
  renderPictureDecoding();
  renderButtonZindex();
  renderPipelineScripts();
})();
