/* svg-table-lang-form-details-canonical-lab.js -- PF-51 / W107-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.SVG_TABLE_LANG_FORM_DETAILS_CANONICAL_DATA;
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
    activeTab: "svg-table-at-lab",
    stFilter: "all",
    stSearch: "",
    stTitleCap: 80,
    ldFilter: "all",
    ldSearch: "",
    ldOpenCap: 20,
    flFilter: "all",
    flSearch: "",
    flForGate: 65,
    cjFilter: "all",
    cjSearch: "",
    cjMinNodes: 5
  };

  var exportRows = {
    "svg-table-at-lab": [],
    "lang-dir-details-lab": [],
    "form-autocomplete-label-lab": [],
    "canonical-jsonld-og-lab": []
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
    var card = el("div", "slf-kpi");
    card.appendChild(el("span", "slf-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "slf-kpi-label", label));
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
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg, rx: 8 }));
    return svg;
  }

  function matchesQuery(parts, q) {
    if (!q) {
      return true;
    }
    var needle = q.toLowerCase();
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  function toneColor(tone) {
    if (tone === "ok") {
      return COLORS.em;
    }
    if (tone === "cy") {
      return COLORS.cy;
    }
    if (tone === "am") {
      return COLORS.am;
    }
    if (tone === "pu") {
      return COLORS.pu;
    }
    if (tone === "rd") {
      return COLORS.rd;
    }
    return COLORS.fg2;
  }

  function renderCliDeck(containerId, viewId, statusId) {
    var host = document.getElementById(containerId);
    if (!host) {
      return;
    }
    clearNode(host);
    var items = DATA.clis.filter(function (c) {
      return c.view === viewId;
    });
    items.forEach(function (cli) {
      var card = el("article", "slf-cli-card");
      var top = el("div", "slf-cli-top");
      top.appendChild(el("span", "slf-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "slf-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "slf-cli-prov", cli.provenance));
      card.appendChild(el("p", "slf-cli-role", cli.role));
      card.appendChild(el("pre", "slf-cli-cmd", cli.cmd));
      var btn = el("button", "slf-copy-btn", "Copy CLI");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(cli.cmd).then(
            function () {
              announce(statusId, "Copied " + cli.name + " command.");
            },
            function () {
              announce(statusId, "Command ready: " + cli.cmd);
            }
          );
        } else {
          announce(statusId, "Command ready: " + cli.cmd);
        }
      });
      card.appendChild(btn);
      host.appendChild(card);
    });
  }

  function appendTableRow(tbody, cols) {
    var tr = el("tr");
    cols.forEach(function (c) {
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

  function appendEmptyRow(tbody, colSpan, msg) {
    var tr = el("tr");
    var td = el("td", "slf-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: SVG <title>/<desc> (W173) & Table <caption> AT Channel (W174)
     ========================================================================= */
  function renderView01() {
    var st = DATA.svg_table_at;
    var cap = state.stTitleCap;
    var namedSvgs = st.svg_docs.filter(function (d) {
      return d.named;
    });
    var overCap = namedSvgs.filter(function (d) {
      return d.title_len > cap;
    }).length;

    var capVal = document.getElementById("st-title-cap-val");
    if (capVal) {
      capVal.textContent = cap + " chars";
    }
    var badge = document.getElementById("st-status-badge");
    if (badge) {
      badge.textContent = "TITLE CAP: " + cap + "c (" + overCap + " OVER)";
      badge.className = "slf-badge " + (overCap === 0 ? "slf-badge--ok" : "slf-badge--warn");
    }

    var kpis = document.getElementById("st-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("14 / 16", "Root-named standalone SVGs (W173)", "slf-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(overCap) + " / 14", "SVG titles > " + cap + "c budget", overCap === 0 ? "slf-kpi-val--ok" : "slf-kpi-val--am"));
    kpis.appendChild(makeKpi("153 / 336", "Live tables with visible <caption>", "slf-kpi-val--cy"));
    kpis.appendChild(makeKpi("0 Hidden", "Mechanically suppressed captions (W174)", "slf-kpi-val--ok"));

    // SVG 1: Standalone SVG <title> vs <desc> length bars
    var slot1 = document.getElementById("st-svg-len");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-w173-title-desc-lengths",
      "Standalone SVG title and desc character lengths",
      "Paired horizontal bar chart comparing bound title length against desc length across all 14 root-named standalone SVG documents under site/, with an interactive short-title truncation gate at " + cap + " characters."
    );
    var padL = 168;
    var padR = 46;
    var maxChars = 300;
    var plotW = w1 - padL - padR;
    var rowH = 19;
    var topY = 28;

    // Legend
    svg1.appendChild(svgEl("rect", { x: padL, y: 8, width: 10, height: 8, fill: COLORS.cy, rx: 2 }));
    svg1.appendChild(svgEl("text", { x: padL + 15, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "<title> len (OK)"));
    svg1.appendChild(svgEl("rect", { x: padL + 120, y: 8, width: 10, height: 8, fill: COLORS.am, rx: 2 }));
    svg1.appendChild(svgEl("text", { x: padL + 135, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "> " + cap + "c"));
    svg1.appendChild(svgEl("rect", { x: padL + 185, y: 8, width: 10, height: 8, fill: COLORS.em, rx: 2, opacity: 0.45 }));
    svg1.appendChild(svgEl("text", { x: padL + 200, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "<desc> len (0 inversions)"));

    // Gridlines
    [0, 100, 200, 300].forEach(function (tick) {
      var tx = padL + (tick / maxChars) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: topY, x2: tx, y2: topY + namedSvgs.length * rowH, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h1 - 8, fill: COLORS.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, tick + "c"));
    });

    // Interactive threshold line
    var capX = padL + (cap / maxChars) * plotW;
    svg1.appendChild(svgEl("line", {
      x1: capX,
      y1: topY - 4,
      x2: capX,
      y2: topY + namedSvgs.length * rowH + 2,
      stroke: COLORS.am,
      "stroke-width": 1.5,
      "stroke-dasharray": "4 3"
    }));

    namedSvgs.forEach(function (doc, idx) {
      var y = topY + idx * rowH;
      var descW = Math.max(4, (doc.desc_len / maxChars) * plotW);
      var titleW = Math.max(4, (doc.title_len / maxChars) * plotW);
      var over = doc.title_len > cap;
      svg1.appendChild(svgEl("text", {
        x: padL - 6,
        y: y + 12,
        fill: over ? COLORS.am : COLORS.fg2,
        "font-size": 9.5,
        "text-anchor": "end",
        "font-family": "monospace"
      }, shortLabel(doc.short.replace(".svg", ""), 25)));
      svg1.appendChild(svgEl("rect", {
        x: padL,
        y: y + 2,
        width: descW,
        height: 13,
        fill: COLORS.em,
        opacity: 0.32,
        rx: 3
      }));
      svg1.appendChild(svgEl("rect", {
        x: padL,
        y: y + 4,
        width: titleW,
        height: 9,
        fill: over ? COLORS.am : COLORS.cy,
        rx: 2
      }));
      svg1.appendChild(svgEl("text", {
        x: padL + descW + 4,
        y: y + 12,
        fill: COLORS.fg3,
        "font-size": 8.5,
        "font-family": "monospace"
      }, doc.title_len + "/" + doc.desc_len));
    });
    slot1.appendChild(svg1);

    // SVG 2: Table <caption> AT-channel breakdown
    var slot2 = document.getElementById("st-table-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-w174-table-caption-at",
      "Table caption accessibility-tree channel breakdown",
      "Horizontal bar chart comparing live 336-table caption presence, W174 324-table snapshot, ARIA-named tables, unlabeled tables, and zero mechanically hidden captions across the portfolio."
    );
    var ch = st.table_channels;
    var maxCnt = 200;
    var pL2 = 200;
    var pR2 = 64;
    var pW2 = w2 - pL2 - pR2;
    var barGap = 52;
    var baseY2 = 36;

    svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "W174 AT-Presence Channels (0 P1/P2/P3 Live Suppression)"));
    ch.forEach(function (item, i) {
      var y = baseY2 + i * barGap;
      var bw = Math.max(4, (Math.min(item.count, maxCnt) / maxCnt) * pW2);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg, "font-size": 10, "font-family": "sans-serif" }, shortLabel(item.channel, 32)));
      svg2.appendChild(svgEl("rect", { x: pL2, y: y + 2, width: pW2, height: 18, fill: COLORS.panel2, rx: 4 }));
      svg2.appendChild(svgEl("rect", { x: pL2, y: y + 2, width: item.count === 0 ? 4 : bw, height: 18, fill: toneColor(item.tone), rx: 4 }));
      svg2.appendChild(svgEl("text", { x: pL2 + pW2 + 8, y: y + 15, fill: toneColor(item.tone), "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, item.count + " (" + item.pct.toFixed(1) + "%)"));
      svg2.appendChild(svgEl("text", { x: 14, y: y + 32, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace" }, shortLabel(item.note, 78)));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("st-tbody");
    clearNode(tbody);
    var rows = [];

    st.svg_docs.forEach(function (doc) {
      var cat = doc.named ? "named" : "unnamed";
      if (state.stFilter !== "all" && state.stFilter !== cat) {
        return;
      }
      if (!matchesQuery([doc.file, doc.note, cat], state.stSearch)) {
        return;
      }
      var status = !doc.named ? "CENSUS" : (doc.title_len > cap ? "OVER CAP" : "PASS");
      var tone = !doc.named ? "slf-tone-info" : (doc.title_len > cap ? "slf-tone-warn" : "slf-tone-ok");
      rows.push({
        provenance: "Live W173 SVG",
        subject: doc.file,
        metric: "titles=" + doc.titles + ", descs=" + doc.descs + " (" + doc.title_len + "c / " + doc.desc_len + "c)",
        status: status,
        detail: doc.note
      });
      appendTableRow(tbody, [
        { text: "Live W173 SVG" },
        { text: doc.file, code: true },
        { text: "T=" + doc.titles + " (" + doc.title_len + "c) / D=" + doc.descs + " (" + doc.desc_len + "c)", cls: "slf-mono" },
        { text: status, cls: tone },
        { text: doc.note }
      ]);
    });

    st.laws.forEach(function (law) {
      var cat = law.wave.toLowerCase();
      if (state.stFilter !== "all" && state.stFilter !== cat) {
        return;
      }
      if (!matchesQuery([law.code, law.wave, law.name, law.summary], state.stSearch)) {
        return;
      }
      rows.push({
        provenance: law.provenance,
        subject: law.wave + " " + law.code + " " + law.name,
        metric: "live_hits=" + law.live_hits + " (" + law.severity + ")",
        status: "0 LIVE",
        detail: law.summary
      });
      appendTableRow(tbody, [
        { text: law.provenance },
        { text: law.wave + " " + law.code + ": " + law.name, code: true },
        { text: law.severity + " / live=" + law.live_hits, cls: "slf-mono" },
        { text: "0 LIVE", cls: "slf-tone-ok" },
        { text: law.summary }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No SVG documents or W173/W174 laws match the current filter.");
    }
    exportRows["svg-table-at-lab"] = rows;
  }

  /* =========================================================================
     VIEW 02: lang x dir Bidi Matrix (W175) & <details>/<summary> Audit (W177)
     ========================================================================= */
  function renderView02() {
    var ld = DATA.lang_dir_details;
    var openCap = state.ldOpenCap;
    var liveOpenPct = (ld.w177_census.open_written / ld.w177_census.details) * 100;
    var openOk = liveOpenPct <= openCap;

    var valEl = document.getElementById("ld-open-cap-val");
    if (valEl) {
      valEl.textContent = openCap + "% max open";
    }
    var badge = document.getElementById("ld-status-badge");
    if (badge) {
      badge.textContent = "OPEN RATIO: " + liveOpenPct.toFixed(1) + "% (" + (openOk ? "\u2264 " + openCap + "% OK" : "> " + openCap + "% WARN") + ")";
      badge.className = "slf-badge " + (openOk ? "slf-badge--ok" : "slf-badge--warn");
    }

    var kpis = document.getElementById("ld-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("55,941", "Live DOM elements scanned (W175)", "slf-kpi-val--cy"));
    kpis.appendChild(makeKpi("133 / 133", "Roots carrying lang=\"en\" (0 invalid dir)", "slf-kpi-val--ok"));
    kpis.appendChild(makeKpi("271 / 271", "Live <details> with direct <summary>", "slf-kpi-val--ok"));
    kpis.appendChild(makeKpi("40 (" + liveOpenPct.toFixed(1) + "%)", "Initially open vs " + openCap + "% cap", openOk ? "slf-kpi-val--ok" : "slf-kpi-val--am"));

    // SVG 3: W175 RTL Subtag Matrix
    var slot1 = document.getElementById("ld-bidi-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 300;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-w175-lang-dir-bidi-matrix",
      "HTML lang by dir bidi subtag guard matrix",
      "Grid visualization of W175's 11 curated strong-RTL primary language subtags requiring explicit dir=rtl or dir=auto versus 2 excluded Latin-script siblings, alongside live 55,941-element portfolio scan status."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "W175 Curated Strong-RTL Primary Subtags (11 RTL Guarded + 2 Latin Excluded)"));

    var cols = 4;
    var cellW = 128;
    var cellH = 48;
    var startX = 14;
    var startY = 36;
    ld.rtl_subtags.forEach(function (st, i) {
      var c = i % cols;
      var r = Math.floor(i / cols);
      var x = startX + c * (cellW + 6);
      var y = startY + r * (cellH + 8);
      var stroke = st.in_rtl_set ? COLORS.cy : COLORS.am;
      svg1.appendChild(svgEl("rect", { x: x, y: y, width: cellW, height: cellH, rx: 6, fill: COLORS.panel2, stroke: stroke, "stroke-width": 1.2 }));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 17, fill: stroke, "font-size": 11.5, "font-weight": "700", "font-family": "monospace" }, "lang=\"" + st.subtag + "\""));
      svg1.appendChild(svgEl("text", { x: x + cellW - 8, y: y + 17, fill: COLORS.fg3, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, st.sample_dir.toUpperCase()));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 32, fill: COLORS.fg2, "font-size": 9, "font-family": "sans-serif" }, shortLabel(st.language, 19)));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 43, fill: COLORS.fg3, "font-size": 8.5, "font-family": "monospace" }, st.script));
    });

    svg1.appendChild(svgEl("rect", { x: 14, y: 262, width: 532, height: 26, rx: 6, fill: COLORS.panel, stroke: COLORS.em, "stroke-width": 1 }));
    svg1.appendChild(svgEl("text", { x: 24, y: 279, fill: COLORS.em, "font-size": 10, "font-family": "monospace" }, "LIVE SITE: 134 HTML files | 55,941 elements | 133 lang=\"en\" | 0 dir | 0 <bdo> | 0 Q1-Q4 errors"));
    slot1.appendChild(svg1);

    // SVG 4: W177 Disclosure Structural Health & Open Ratio
    var slot2 = document.getElementById("ld-details-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 300;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-w177-details-summary-health",
      "HTML details and summary disclosure audit chart",
      "Stacked disclosure-state bar and structural telemetry chart for 271 live details/summary widgets under site/, comparing 40 initially open widgets (14.8%) against the interactive " + openCap + "% ceiling."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "W177 Live Disclosure Composition (N = 271 <details> Across 134 Pages)"));

    // Stacked open vs collapsed bar
    var barX = 14;
    var barY = 38;
    var barW = 532;
    var barH = 34;
    var openW = (ld.w177_census.open_written / ld.w177_census.details) * barW;
    svg2.appendChild(svgEl("rect", { x: barX, y: barY, width: openW, height: barH, fill: openOk ? COLORS.am : COLORS.rd, rx: 5 }));
    svg2.appendChild(svgEl("rect", { x: barX + openW + 2, y: barY, width: barW - openW - 2, height: barH, fill: COLORS.pu, opacity: 0.72, rx: 5 }));
    svg2.appendChild(svgEl("text", { x: barX + openW / 2, y: barY + 21, fill: COLORS.bg, "font-size": 10, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "40 open"));
    svg2.appendChild(svgEl("text", { x: barX + openW + (barW - openW) / 2, y: barY + 21, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, "231 collapsed by default (85.2%)"));

    // Cap marker
    var capX2 = barX + (openCap / 100) * barW;
    svg2.appendChild(svgEl("line", { x1: capX2, y1: barY - 6, x2: capX2, y2: barY + barH + 14, stroke: COLORS.em, "stroke-width": 2, "stroke-dasharray": "4 3" }));
    svg2.appendChild(svgEl("text", { x: Math.min(capX2 + 4, 460), y: barY + barH + 14, fill: COLORS.em, "font-size": 9.5, "font-family": "monospace" }, "cap " + openCap + "%"));

    // 6 W177 structural counters
    var mY = 104;
    var maxVal = 271;
    var lblW = 215;
    var trackW = 240;
    ld.disclosure_metrics.forEach(function (m, i) {
      var y = mY + i * 30;
      var mw = m.value === 0 ? 4 : Math.max(6, (m.value / maxVal) * trackW);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg2, "font-size": 10, "font-family": "sans-serif" }, m.label));
      svg2.appendChild(svgEl("rect", { x: lblW, y: y + 3, width: trackW, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: lblW, y: y + 3, width: mw, height: 14, fill: toneColor(m.tone), rx: 3 }));
      svg2.appendChild(svgEl("text", { x: lblW + trackW + 10, y: y + 14, fill: toneColor(m.tone), "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, String(m.value)));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("ld-tbody");
    clearNode(tbody);
    var rows = [];

    ld.laws.forEach(function (law) {
      if (state.ldFilter !== "all" && state.ldFilter !== law.group) {
        return;
      }
      if (!matchesQuery([law.code, law.wave, law.name, law.snippet], state.ldSearch)) {
        return;
      }
      rows.push({
        provenance: law.provenance,
        subject: law.wave + " " + law.code + " " + law.name,
        rule: law.severity + " (live=" + law.live_hits + ")",
        state: "0 LIVE",
        detail: law.snippet
      });
      appendTableRow(tbody, [
        { text: law.provenance },
        { text: law.wave + " " + law.code + ": " + law.name, code: true },
        { text: law.severity + " / live=" + law.live_hits, cls: "slf-mono" },
        { text: "0 LIVE", cls: "slf-tone-ok" },
        { text: law.snippet }
      ]);
    });

    ld.rtl_subtags.forEach(function (st) {
      if (state.ldFilter !== "all" && state.ldFilter !== "rtl") {
        return;
      }
      if (!matchesQuery([st.subtag, st.language, st.script], state.ldSearch)) {
        return;
      }
      var status = st.in_rtl_set ? "RTL GUARDED" : "LATIN EXCL";
      var tone = st.in_rtl_set ? "slf-tone-info" : "slf-tone-warn";
      rows.push({
        provenance: "W175 RTL Registry",
        subject: "lang=" + st.subtag + " (" + st.language + ")",
        rule: st.script,
        state: status,
        detail: "Expected effective dir=" + st.sample_dir + " when non-blank text is rendered"
      });
      appendTableRow(tbody, [
        { text: "W175 RTL Registry" },
        { text: "lang=\"" + st.subtag + "\" \u2014 " + st.language, code: true },
        { text: st.script, cls: "slf-mono" },
        { text: status, cls: tone },
        { text: "Expected effective dir=\"" + st.sample_dir + "\" for non-blank content" }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No bidi subtags or W175/W177 laws match the current filter.");
    }
    exportRows["lang-dir-details-lab"] = rows;
  }

  /* =========================================================================
     VIEW 03: Form autocomplete WHATWG Grammar (W176) & Label for-Binding (W322)
     ========================================================================= */
  function renderView03() {
    var fl = DATA.form_autocomplete_label;
    var gate = state.flForGate;
    var livePct = (fl.w322_census.for_live_labelable / fl.w322_census.live_labels) * 100;
    var passGate = livePct >= gate;

    var valEl = document.getElementById("fl-for-gate-val");
    if (valEl) {
      valEl.textContent = gate + "% explicit";
    }
    var badge = document.getElementById("fl-status-badge");
    if (badge) {
      badge.textContent = "FOR-BIND GATE: " + gate + "% (" + livePct.toFixed(1) + "% " + (passGate ? "PASS" : "BELOW") + ")";
      badge.className = "slf-badge " + (passGate ? "slf-badge--ok" : "slf-badge--warn");
    }

    var kpis = document.getElementById("fl-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("412 Ctrls", "16 valid autocomplete=\"off\", 0 invalid (W176)", "slf-kpi-val--ok"));
    kpis.appendChild(makeKpi("391 Labels", "254 live-labelable for + 135 wrap (W322)", "slf-kpi-val--cy"));
    kpis.appendChild(makeKpi("2 Non-Lbl", "Census-only on tradeoff-calculator.html", "slf-kpi-val--am"));
    kpis.appendChild(makeKpi(livePct.toFixed(1) + "%", "Explicit live-for vs " + gate + "% gate", passGate ? "slf-kpi-val--ok" : "slf-kpi-val--am"));

    // SVG 5: W176 Ordered WHATWG autocomplete grammar diagram
    var slot1 = document.getElementById("fl-grammar-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 300;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-w176-autocomplete-grammar",
      "WHATWG ordered form autocomplete token grammar",
      "Four-slot pipeline diagram illustrating WHATWG HTML autocomplete token grammar (section-*, shipping/billing, contact modifier, and 55 autofill field names) plus live 412-control portfolio telemetry."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "WHATWG Ordered Token Grammar (W176 F1-F5 + WCAG SC 1.3.5)"));

    var boxW = 122;
    var boxH = 112;
    var boxGap = 14;
    var slotColors = [COLORS.pu, COLORS.cy, COLORS.am, COLORS.em];
    fl.grammar_slots.forEach(function (gs, i) {
      var x = 14 + i * (boxW + boxGap);
      var y = 38;
      var sc = slotColors[i];
      svg1.appendChild(svgEl("rect", { x: x, y: y, width: boxW, height: boxH, rx: 8, fill: COLORS.panel2, stroke: sc, "stroke-width": 1.4 }));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 18, fill: sc, "font-size": 9, "font-weight": "700", "font-family": "monospace" }, gs.slot));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 38, fill: COLORS.fg, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, shortLabel(gs.token, 18)));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 58, fill: COLORS.fg2, "font-size": 8.5, "font-family": "sans-serif" }, shortLabel(gs.rule, 22)));
      svg1.appendChild(svgEl("text", { x: x + 8, y: y + 72, fill: COLORS.fg3, "font-size": 8.5, "font-family": "sans-serif" }, shortLabel(gs.rule.slice(22), 22)));
      svg1.appendChild(svgEl("rect", { x: x + 6, y: y + 84, width: boxW - 12, height: 20, rx: 4, fill: COLORS.bg }));
      svg1.appendChild(svgEl("text", { x: x + 10, y: y + 97, fill: sc, "font-size": 8.5, "font-family": "monospace" }, shortLabel(gs.example, 17)));
      if (i < 3) {
        svg1.appendChild(svgEl("text", { x: x + boxW + 7, y: y + 58, fill: COLORS.fg3, "font-size": 14, "text-anchor": "middle" }, "\u2192"));
      }
    });

    // Live W176 census summary boxes
    var stats = [
      { label: "Live Controls", val: "412", col: COLORS.cy },
      { label: "Named Controls", val: "57", col: COLORS.pu },
      { label: "Valid ac=\"off\"", val: "16", col: COLORS.em },
      { label: "Invalid / F1-F5", val: "0", col: COLORS.em }
    ];
    stats.forEach(function (s, idx) {
      var sx = 14 + idx * 135;
      svg1.appendChild(svgEl("rect", { x: sx, y: 174, width: 126, height: 54, rx: 8, fill: COLORS.panel, stroke: COLORS.grid }));
      svg1.appendChild(svgEl("text", { x: sx + 10, y: 198, fill: s.col, "font-size": 15, "font-weight": "700", "font-family": "monospace" }, s.val));
      svg1.appendChild(svgEl("text", { x: sx + 10, y: 217, fill: COLORS.fg3, "font-size": 9, "font-family": "sans-serif" }, s.label));
    });
    svg1.appendChild(svgEl("text", { x: 14, y: 256, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Special rule: sole \"on\" or \"off\" is legal; mixing on/off with field tokens fails F1."));
    svg1.appendChild(svgEl("text", { x: 14, y: 274, fill: COLORS.em, "font-size": 9.5, "font-family": "monospace" }, "Live portfolio: 2 <form> elements, 0 passwords, 0 missing user-data hints (rc=0 PASS)."));
    slot1.appendChild(svg1);

    // SVG 6: W322 Top Labeled Pages explicit for vs implicit-wrap stacked bars
    var slot2 = document.getElementById("fl-label-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 300;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-w322-label-for-fidelity",
      "Label for-binding fidelity across top portfolio pages",
      "Horizontal stacked bar chart showing explicit live-labelable for-bindings, implicit-wrap labels, and non-labelable targets across the 9 highest-label portfolio pages against a " + gate + "% explicit target gate."
    );
    var pages = fl.top_labeled_pages;
    var pL = 190;
    var pR = 68;
    var pW = w2 - pL - pR;
    var topY = 34;
    var rH = 26;

    svg2.appendChild(svgEl("rect", { x: pL, y: 10, width: 10, height: 8, fill: COLORS.em, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: pL + 14, y: 18, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "live-labelable for"));
    svg2.appendChild(svgEl("rect", { x: pL + 135, y: 10, width: 10, height: 8, fill: COLORS.cy, rx: 2, opacity: 0.7 }));
    svg2.appendChild(svgEl("text", { x: pL + 149, y: 18, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "implicit wrap"));
    svg2.appendChild(svgEl("rect", { x: pL + 240, y: 10, width: 10, height: 8, fill: COLORS.am, rx: 2 }));
    svg2.appendChild(svgEl("text", { x: pL + 254, y: 18, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "non-labelable"));

    var gateX = pL + (gate / 100) * pW;
    svg2.appendChild(svgEl("line", { x1: gateX, y1: topY - 4, x2: gateX, y2: topY + pages.length * rH + 4, stroke: COLORS.pu, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));

    pages.forEach(function (pg, idx) {
      var y = topY + idx * rH;
      var total = pg.labels || 1;
      var liveW = (pg.live_labelable / total) * pW;
      var nonW = (pg.nonlabelable / total) * pW;
      var wrapW = (pg.wrap_labels / total) * pW;
      var pct = Math.round((pg.live_labelable / total) * 100);
      svg2.appendChild(svgEl("text", { x: pL - 6, y: y + 14, fill: COLORS.fg2, "font-size": 9.2, "text-anchor": "end", "font-family": "monospace" }, shortLabel(pg.page.replace(".html", ""), 28)));
      svg2.appendChild(svgEl("rect", { x: pL, y: y + 4, width: pW, height: 14, fill: COLORS.panel2, rx: 3 }));
      if (liveW > 0) {
        svg2.appendChild(svgEl("rect", { x: pL, y: y + 4, width: liveW, height: 14, fill: COLORS.em, rx: 2 }));
      }
      if (nonW > 0) {
        svg2.appendChild(svgEl("rect", { x: pL + liveW, y: y + 4, width: nonW, height: 14, fill: COLORS.am, rx: 2 }));
      }
      if (wrapW > 0) {
        svg2.appendChild(svgEl("rect", { x: pL + liveW + nonW, y: y + 4, width: wrapW, height: 14, fill: COLORS.cy, opacity: 0.65, rx: 2 }));
      }
      svg2.appendChild(svgEl("text", { x: pL + pW + 6, y: y + 14, fill: pct >= gate ? COLORS.em : COLORS.am, "font-size": 9.5, "font-family": "monospace" }, pg.live_labelable + "/" + pg.labels + " (" + pct + "%)"));
    });
    svg2.appendChild(svgEl("text", { x: gateX, y: h2 - 8, fill: COLORS.pu, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "gate " + gate + "%"));
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("fl-tbody");
    clearNode(tbody);
    var rows = [];

    fl.grammar_cases.forEach(function (gc) {
      if (state.flFilter !== "all" && state.flFilter !== "w176") {
        return;
      }
      if (!matchesQuery([gc.code, gc.input, gc.detail, gc.severity], state.flSearch)) {
        return;
      }
      var tone = gc.severity === "PASS" ? "slf-tone-ok" : "slf-tone-info";
      rows.push({
        provenance: gc.provenance,
        subject: "W176 " + gc.code + ": " + gc.input,
        metric: gc.severity + " / live=" + gc.live_hits,
        verdict: gc.live_hits > 0 ? "LIVE OK" : "0 LIVE",
        detail: gc.detail
      });
      appendTableRow(tbody, [
        { text: gc.provenance },
        { text: gc.code + ": " + gc.input, code: true },
        { text: gc.severity + " / live=" + gc.live_hits, cls: "slf-mono" },
        { text: gc.live_hits > 0 ? "LIVE OK" : "0 LIVE", cls: tone },
        { text: gc.detail }
      ]);
    });

    fl.w322_laws.forEach(function (lw) {
      if (state.flFilter !== "all" && state.flFilter !== "w322") {
        return;
      }
      if (!matchesQuery([lw.code, lw.name, lw.detail], state.flSearch)) {
        return;
      }
      rows.push({
        provenance: lw.provenance,
        subject: "W322 " + lw.code + " " + lw.name,
        metric: lw.severity + " / live=" + lw.live_hits,
        verdict: "0 LIVE",
        detail: lw.detail
      });
      appendTableRow(tbody, [
        { text: lw.provenance },
        { text: "W322 " + lw.code + ": " + lw.name, code: true },
        { text: lw.severity + " / live=" + lw.live_hits, cls: "slf-mono" },
        { text: "0 LIVE", cls: "slf-tone-ok" },
        { text: lw.detail }
      ]);
    });

    fl.top_labeled_pages.forEach(function (pg) {
      if (state.flFilter !== "all" && state.flFilter !== "pages") {
        return;
      }
      if (!matchesQuery([pg.page, String(pg.labels)], state.flSearch)) {
        return;
      }
      var pct = Math.round((pg.live_labelable / (pg.labels || 1)) * 100);
      var status = pct >= gate ? "PASS" : "BELOW GATE";
      var tone = pct >= gate ? "slf-tone-ok" : "slf-tone-warn";
      var detail = "explicit live-labelable=" + pg.live_labelable + ", implicit-wrap=" + pg.wrap_labels + ", non-labelable=" + pg.nonlabelable;
      rows.push({
        provenance: "Live W322 Page",
        subject: pg.page,
        metric: pg.live_labelable + "/" + pg.labels + " (" + pct + "%)",
        verdict: status,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: "Live W322 Page" },
        { text: pg.page, code: true },
        { text: pg.live_labelable + "/" + pg.labels + " (" + pct + "%)", cls: "slf-mono" },
        { text: status, cls: tone },
        { text: detail }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No autocomplete grammar cases, W322 laws, or pages match the current filter.");
    }
    exportRows["form-autocomplete-label-lab"] = rows;
  }

  /* =========================================================================
     VIEW 04: Canonical HREF (W323), Depth-Aware JSON-LD (W324) & OG Census (W178)
     ========================================================================= */
  function renderView04() {
    var cj = DATA.canonical_jsonld_og;
    var minNodes = state.cjMinNodes;
    var shownTypes = cj.w324_types.filter(function (t) {
      return t.nodes >= minNodes;
    });

    var valEl = document.getElementById("cj-min-nodes-val");
    if (valEl) {
      valEl.textContent = "\u2265 " + minNodes + " nodes";
    }
    var badge = document.getElementById("cj-status-badge");
    if (badge) {
      badge.textContent = "MIN NODES \u2265 " + minNodes + " (" + shownTypes.length + " / 26 TYPES)";
    }

    var kpis = document.getElementById("cj-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("133 / 133", "Live absolute HTTPS canonicals (W323)", "slf-kpi-val--ok"));
    kpis.appendChild(makeKpi("633 Nodes", "177 declared + 456 embedded across 133p (W324)", "slf-kpi-val--cy"));
    kpis.appendChild(makeKpi(shownTypes.length + " / 26", "JSON-LD @types with \u2265 " + minNodes + " nodes", "slf-kpi-val--pu"));
    kpis.appendChild(makeKpi("61 PNG / 27 WEBP", "Live 88 OG assets (0 E1-E3, 0 TW err)", "slf-kpi-val--ok"));

    // SVG 7: W324 Depth-Aware JSON-LD Declared vs Embedded Stacked Bars
    var slot1 = document.getElementById("cj-jsonld-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-w324-jsonld-node-graph",
      "Depth-aware JSON-LD declared versus embedded nodes",
      "Stacked horizontal bar chart of live W324 JSON-LD @type node counts split into depth-1 declared nodes (177 total) and depth 2-4 embedded nodes (456 total) filtered at >= " + minNodes + " nodes."
    );
    var topSlice = shownTypes.slice(0, 14);
    var pL = 172;
    var pR = 64;
    var pW = w1 - pL - pR;
    var maxN = topSlice.length > 0 ? Math.max(10, topSlice[0].nodes) : 132;
    var rH = 20;
    var topY = 28;

    svg1.appendChild(svgEl("rect", { x: pL, y: 8, width: 10, height: 8, fill: COLORS.em, rx: 2 }));
    svg1.appendChild(svgEl("text", { x: pL + 14, y: 16, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "Declared (depth 1: 177)"));
    svg1.appendChild(svgEl("rect", { x: pL + 162, y: 8, width: 10, height: 8, fill: COLORS.cy, rx: 2 }));
    svg1.appendChild(svgEl("text", { x: pL + 176, y: 16, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "Embedded (depth 2-4: 456)"));

    if (topSlice.length === 0) {
      svg1.appendChild(svgEl("text", { x: w1 / 2, y: h1 / 2, fill: COLORS.fg3, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, "No @type has >= " + minNodes + " nodes."));
    } else {
      topSlice.forEach(function (t, i) {
        var y = topY + i * rH;
        var declW = (t.declared / maxN) * pW;
        var embW = (t.embedded / maxN) * pW;
        svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortLabel(t.type, 24)));
        svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: pW, height: 13, fill: COLORS.panel2, rx: 3 }));
        if (declW > 0) {
          svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: Math.max(3, declW), height: 13, fill: COLORS.em, rx: 2 }));
        }
        if (embW > 0) {
          svg1.appendChild(svgEl("rect", { x: pL + declW, y: y + 3, width: Math.max(3, embW), height: 13, fill: COLORS.cy, rx: 2 }));
        }
        svg1.appendChild(svgEl("text", { x: pL + declW + embW + 6, y: y + 13, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace" }, t.nodes + " (" + t.pages + "p)"));
      });
    }
    svg1.appendChild(svgEl("text", { x: 14, y: h1 - 8, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace" }, "Showing top " + topSlice.length + " of " + shownTypes.length + " matching types (26 total across 133 pages, 0 S1/S2 conflicts)."));
    slot1.appendChild(svg1);

    // SVG 8: W178 OG-Image Dimension Census + W324 Depth Pyramid
    var slot2 = document.getElementById("cj-og-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-w178-og-dims-and-jsonld-depths",
      "OG-image dimension census and JSON-LD nesting depths",
      "Two-band chart comparing live W178 OG-image pixel buckets (61 on-spec 1200x630 PNGs vs 27 off-spec 16:9 WEBPs) in the upper band and W324 JSON-LD node counts across depths 1 through 4 in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "A. Live OG-Image Asset Census (88 distinct assets, 133 og:image tags)"));
    var bL = 214;
    var bW = 248;
    cj.og_census.buckets.forEach(function (bk, i) {
      var y = 32 + i * 28;
      var bw = Math.max(5, (bk.assets / 65) * bW);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg2, "font-size": 9.5, "font-family": "sans-serif" }, shortLabel(bk.bucket, 31)));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bW, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bw, height: 14, fill: toneColor(bk.tone), rx: 3 }));
      svg2.appendChild(svgEl("text", { x: bL + bW + 8, y: y + 14, fill: toneColor(bk.tone), "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, bk.assets + " " + bk.status));
    });

    svg2.appendChild(svgEl("line", { x1: 14, y1: 158, x2: 546, y2: 158, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 178, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "B. W324 JSON-LD Nesting Depth Profile (633 Typed Nodes Across 136 Blocks)"));
    var dCols = [COLORS.em, COLORS.cy, COLORS.pu, COLORS.am];
    cj.w324_census.depths.forEach(function (dp, i) {
      var y = 192 + i * 30;
      var dw = Math.max(8, (dp.nodes / 280) * bW);
      var pct = ((dp.nodes / cj.w324_census.nodes) * 100).toFixed(1);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg2, "font-size": 9.5, "font-family": "sans-serif" }, dp.label));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bW, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: dw, height: 14, fill: dCols[i], rx: 3 }));
      svg2.appendChild(svgEl("text", { x: bL + bW + 8, y: y + 14, fill: dCols[i], "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, dp.nodes + " (" + pct + "%)"));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("cj-tbody");
    clearNode(tbody);
    var rows = [];

    shownTypes.forEach(function (t) {
      if (state.cjFilter !== "all" && state.cjFilter !== "jsonld") {
        return;
      }
      if (!matchesQuery([t.type, String(t.nodes), String(t.pages)], state.cjSearch)) {
        return;
      }
      var split = t.nodes + " nodes (" + t.declared + " decl / " + t.embedded + " emb)";
      var detail = "Observed on " + t.pages + " page(s) with " + t.props + " distinct non-@ properties";
      rows.push({
        provenance: "Live W324 JSON-LD",
        subject: t.type,
        metric: split,
        status: "PASS",
        detail: detail
      });
      appendTableRow(tbody, [
        { text: "Live W324 JSON-LD" },
        { text: t.type, code: true },
        { text: split, cls: "slf-mono" },
        { text: "PASS", cls: "slf-tone-ok" },
        { text: detail }
      ]);
    });

    cj.w323_laws.forEach(function (lw) {
      if (state.cjFilter !== "all" && state.cjFilter !== "canonical") {
        return;
      }
      if (!matchesQuery([lw.code, lw.name, lw.detail], state.cjSearch)) {
        return;
      }
      rows.push({
        provenance: lw.provenance,
        subject: "W323 " + lw.code + " " + lw.name,
        metric: lw.severity + " / live=" + lw.live_hits,
        status: "0 LIVE",
        detail: lw.detail
      });
      appendTableRow(tbody, [
        { text: lw.provenance },
        { text: "W323 " + lw.code + ": " + lw.name, code: true },
        { text: lw.severity + " / live=" + lw.live_hits, cls: "slf-mono" },
        { text: "0 LIVE", cls: "slf-tone-ok" },
        { text: lw.detail }
      ]);
    });

    cj.og_census.buckets.forEach(function (bk) {
      if (state.cjFilter !== "all" && state.cjFilter !== "og") {
        return;
      }
      if (!matchesQuery([bk.bucket, bk.status, bk.note], state.cjSearch)) {
        return;
      }
      var tone = bk.status === "ON-SPEC" ? "slf-tone-ok" : (bk.status === "EXCLUDED" ? "slf-tone-err" : "slf-tone-warn");
      rows.push({
        provenance: "Live W178 OG Census",
        subject: bk.bucket,
        metric: bk.assets + " distinct asset(s)",
        status: bk.status,
        detail: bk.note
      });
      appendTableRow(tbody, [
        { text: "Live W178 OG Census" },
        { text: bk.bucket, code: true },
        { text: bk.assets + " asset(s)", cls: "slf-mono" },
        { text: bk.status, cls: tone },
        { text: bk.note }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No JSON-LD types, canonical laws, or OG buckets match the current filter.");
    }
    exportRows["canonical-jsonld-og-lab"] = rows;
  }

  /* =========================================================================
     TABS, EXPORTS & EVENT WIRING
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.slf-tab[role="tab"]'));
    tabs.forEach(function (btn) {
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = btn.getAttribute("aria-controls");
      var panel = document.getElementById(panelId);
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && focusTab) {
        btn.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.slf-tab[role="tab"]'));
    tabs.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        activateTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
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
          activateTab(tabs[next].getAttribute("data-tab"), true);
        }
      });
    });
  }

  function wireFilterChips(attrName, stateKey, renderFn) {
    var chips = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    chips.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        state[stateKey] = val;
        chips.forEach(function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "svg-table-at-lab": "st-status",
      "lang-dir-details-lab": "ld-status",
      "form-autocomplete-label-lab": "fl-status",
      "canonical-jsonld-og-lab": "cj-status"
    };
    var btns = Array.prototype.slice.call(document.querySelectorAll("[data-export]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = rows.length > 0 ? Object.keys(rows[0]) : ["provenance", "subject", "metric", "status", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(headers.map(function (h) {
              return safeCsvCell(r[h]);
            }).join(","));
          });
          downloadBlob("pf51-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows (" + lab + ").");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            measured_date: DATA.measured_date,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf51-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON records (" + lab + ").");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("st-cli-deck", "svg-table-at-lab", "st-status");
    renderCliDeck("ld-cli-deck", "lang-dir-details-lab", "ld-status");
    renderCliDeck("fl-cli-deck", "form-autocomplete-label-lab", "fl-status");
    renderCliDeck("cj-cli-deck", "canonical-jsonld-og-lab", "cj-status");

    wireFilterChips("data-st-filter", "stFilter", renderView01);
    wireFilterChips("data-ld-filter", "ldFilter", renderView02);
    wireFilterChips("data-fl-filter", "flFilter", renderView03);
    wireFilterChips("data-cj-filter", "cjFilter", renderView04);

    var stSearch = document.getElementById("st-search");
    if (stSearch) {
      stSearch.addEventListener("input", function () {
        state.stSearch = stSearch.value;
        renderView01();
      });
    }
    var stSlider = document.getElementById("st-title-cap");
    if (stSlider) {
      stSlider.addEventListener("input", function () {
        state.stTitleCap = parseInt(stSlider.value, 10) || 80;
        renderView01();
      });
    }

    var ldSearch = document.getElementById("ld-search");
    if (ldSearch) {
      ldSearch.addEventListener("input", function () {
        state.ldSearch = ldSearch.value;
        renderView02();
      });
    }
    var ldSlider = document.getElementById("ld-open-cap");
    if (ldSlider) {
      ldSlider.addEventListener("input", function () {
        state.ldOpenCap = parseInt(ldSlider.value, 10) || 20;
        renderView02();
      });
    }

    var flSearch = document.getElementById("fl-search");
    if (flSearch) {
      flSearch.addEventListener("input", function () {
        state.flSearch = flSearch.value;
        renderView03();
      });
    }
    var flSlider = document.getElementById("fl-for-gate");
    if (flSlider) {
      flSlider.addEventListener("input", function () {
        state.flForGate = parseInt(flSlider.value, 10) || 65;
        renderView03();
      });
    }

    var cjSearch = document.getElementById("cj-search");
    if (cjSearch) {
      cjSearch.addEventListener("input", function () {
        state.cjSearch = cjSearch.value;
        renderView04();
      });
    }
    var cjSlider = document.getElementById("cj-min-nodes");
    if (cjSlider) {
      cjSlider.addEventListener("input", function () {
        state.cjMinNodes = parseInt(cjSlider.value, 10) || 5;
        renderView04();
      });
    }

    renderView01();
    renderView02();
    renderView03();
    renderView04();
    activateTab("svg-table-at-lab", false);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
