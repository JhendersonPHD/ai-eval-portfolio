/* jsonld-sitemap-readability-lab.js -- PF-43 / W91-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.JSONLD_SITEMAP_READABILITY_DATA;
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
    activeTab: "jsonld-schema-matrix",
    jsFilter: "all",
    jsSearch: "",
    jsFindingCap: 20,
    smFilter: "all",
    smSearch: "",
    smDescCap: 160,
    rkFilter: "all",
    rkSearch: "",
    rkJargonCap: 20,
    bfFilter: "all",
    bfSearch: "",
    bfKbCap: 320
  };

  var exportRows = {
    "jsonld-schema-matrix": [],
    "sitemap-meta-gate": [],
    "readability-kicker-inspector": [],
    "bundle-fragment-feed-deck": []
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
      .replace(/^case-studies\//, "");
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
    var card = el("div", "jsr-kpi");
    card.appendChild(el("span", "jsr-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "jsr-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, ariaLabel) {
    return svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-label": ariaLabel
    });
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

  /* ================= VIEW 01: Structured JSON-LD Schema Matrix ================= */
  function renderJsonldMatrix() {
    var jm = DATA.jsonld_matrix;
    var q = state.jsSearch.trim().toLowerCase();
    var cap = state.jsFindingCap;

    var filtered = jm.findings.filter(function (row) {
      if (state.jsFilter !== "all" && row.auditor !== state.jsFilter) {
        return false;
      }
      if (q && (row.auditor + " " + row.law + " " + row.code + " " + row.page + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var passCount = jm.auditors.filter(function (a) {
      return a.findings <= cap;
    }).length;

    var badge = document.getElementById("js-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + " -> " + passCount + "/4 PASS";
    }

    var kpis = document.getElementById("js-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(jm.blocks_total + " / " + jm.typed_nodes, "JSON-LD blocks / typed nodes", "jsr-kpi-val--ok"));
    kpis.appendChild(makeKpi(jm.person.findings + " (45 S3 / 13 S1)", "Person identity drift findings", "jsr-kpi-val--am"));
    kpis.appendChild(makeKpi(jm.videoobject.videoobjects + " (" + jm.videoobject.findings + " V12)", "VideoObjects / dup declarations", "jsr-kpi-val--pu"));
    kpis.appendChild(makeKpi(jm.anchor_smoke.fragments_checked + " / 0 broken", "Anchor refs checked / broken", "jsr-kpi-val--cy"));

    // SVG 1: 4-Auditor Findings vs Cap
    var slot1 = document.getElementById("js-auditors-svg");
    clearNode(slot1);
    var w = 560;
    var h = 270;
    var svg1 = makeSvgRoot(w, h, "Four structured JSON-LD auditors finding counts compared against interactive release cap");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 114;
    var plotW = 360;
    var maxScale = 80;
    var top = 36;
    var rowH = 52;

    [0, 20, 40, 60, 80].forEach(function (tick) {
      var tx = left + (tick / maxScale) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: top - 10, x2: tx, y2: top + 4 * rowH - 8, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h - 10, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, String(tick)));
    });

    jm.auditors.forEach(function (a, idx) {
      var y = top + idx * rowH;
      var over = a.findings > cap;
      var barW = Math.max(a.findings > 0 ? 8 : 3, (Math.min(a.findings, maxScale) / maxScale) * plotW);
      var col = a.findings === 0 ? COLORS.em : (over ? COLORS.rd : COLORS.am);
      svg1.appendChild(svgEl("text", { x: left - 10, y: y + 20, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "monospace" }, a.id));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 6, width: plotW, height: 22, rx: 5, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 6, width: barW, height: 22, rx: 5, fill: col }));
      var statusTxt = a.findings + " err" + (a.advisories ? " / " + a.advisories + " adv" : " (clean)");
      svg1.appendChild(svgEl("text", { x: left + plotW + 8, y: y + 20, fill: col, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, statusTxt));
    });

    var capX = left + (Math.min(cap, maxScale) / maxScale) * plotW;
    svg1.appendChild(svgEl("line", { x1: capX, y1: top - 14, x2: capX, y2: top + 4 * rowH - 6, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX + 5, w - 90), y: 18, fill: COLORS.cy, "font-size": 10, "font-family": "monospace" }, "gate=" + cap));
    slot1.appendChild(svg1);

    // SVG 2: Person Name-Variants & Structured-Data Laws
    var slot2 = document.getElementById("js-variants-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Person JSON-LD name variants and structured-data law breakdown");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var variants = jm.person.name_variants;
    var items2 = [
      { label: "Person: Jonathon Henderson", val: variants["Jonathon Henderson"] || 0, max: 120, col: COLORS.em },
      { label: "Person: ... Ph.D. (S3 drift)", val: variants["Jonathon Henderson, Ph.D."] || 0, max: 120, col: COLORS.am },
      { label: "Person: ... PhD (S3 drift)", val: variants["Jonathon Henderson, PhD"] || 0, max: 120, col: COLORS.rd },
      { label: "S1 Person URL drift", val: jm.person.by_law.S1 || 0, max: 120, col: COLORS.rd },
      { label: "V12 VideoObject duplicate", val: jm.videoobject.findings, max: 120, col: COLORS.pu },
      { label: "A2 VideoObject tz advisory", val: jm.videoobject.advisories, max: 120, col: COLORS.cy },
      { label: "B1+B6 Breadcrumb findings", val: jm.breadcrumb.findings, max: 120, col: COLORS.am }
    ];

    items2.forEach(function (item, idx) {
      var y = 20 + idx * 34;
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg2.appendChild(svgEl("rect", { x: 224, y: y + 2, width: 256, height: 16, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(8, (item.val / item.max) * 256);
      svg2.appendChild(svgEl("rect", { x: 224, y: y + 2, width: bw, height: 16, rx: 4, fill: item.col }));
      svg2.appendChild(svgEl("text", { x: 488, y: y + 14, fill: item.col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, String(item.val)));
    });
    slot2.appendChild(svg2);

    // Table 1: Findings ledger
    var tbody = document.getElementById("js-tbody");
    clearNode(tbody);
    exportRows["jsonld-schema-matrix"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "jsr-empty", "No JSON-LD findings match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "jsr-mono", row.auditor));
        tr.appendChild(el("td", "jsr-mono", row.law));
        var tdC = el("td");
        tdC.appendChild(el("code", "", row.code));
        tr.appendChild(tdC);
        var tdP = el("td");
        tdP.appendChild(el("code", "", row.page));
        tr.appendChild(tdP);
        var cls = row.severity === "clean" ? "jsr-tone-ok" : "jsr-tone-err";
        tr.appendChild(el("td", cls, row.severity.toUpperCase()));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["jsonld-schema-matrix"].push({
          auditor: row.auditor,
          law: row.law,
          code: row.code,
          page: row.page,
          severity: row.severity,
          detail: row.detail
        });
      });
    }

    // Table 2: Auditor rollup
    var rbody = document.getElementById("js-rollup-tbody");
    clearNode(rbody);
    jm.auditors.forEach(function (a) {
      var tr = el("tr");
      tr.appendChild(el("td", "jsr-mono", a.id));
      var tdS = el("td");
      tdS.appendChild(el("code", "", a.script));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "jsr-mono", String(a.checked)));
      tr.appendChild(el("td", a.findings === 0 ? "jsr-tone-ok" : "jsr-tone-err", String(a.findings)));
      tr.appendChild(el("td", "jsr-mono", String(a.advisories)));
      tr.appendChild(el("td", a.rc === 0 ? "jsr-tone-ok" : "jsr-tone-warn", "rc=" + a.rc));
      rbody.appendChild(tr);
    });
  }

  /* ================= VIEW 02: Sitemap Sync, Lastmod Parity & Meta Bounds ================= */
  function renderSitemapMeta() {
    var sm = DATA.sitemap_meta;
    var q = state.smSearch.trim().toLowerCase();
    var cap = state.smDescCap;

    var overCap = sm.page_lengths.filter(function (p) {
      return p.d > cap;
    }).length;
    var withinCap = sm.page_lengths.filter(function (p) {
      return p.d > 0 && p.d <= cap;
    }).length;
    var missingDesc = sm.page_lengths.filter(function (p) {
      return p.d === 0;
    }).length;

    var filtered = sm.rows.filter(function (row) {
      if (state.smFilter !== "all" && row.category !== state.smFilter) {
        return false;
      }
      if (q && (row.category + " " + row.code + " " + row.page + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var badge = document.getElementById("sm-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + "c -> " + withinCap + " OK / " + overCap + " OVER";
    }

    var kpis = document.getElementById("sm-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(sm.sitemap_locs + " / " + sm.disk_pages, "Sitemap locs / disk pages", "jsr-kpi-val--cy"));
    kpis.appendChild(makeKpi(sm.stale_urls + " stale / " + sm.orphan_count + " orphan", "Sitemap sync diff", "jsr-kpi-val--ok"));
    kpis.appendChild(makeKpi(sm.lastmod_l4_stale + " L4 / " + sm.lastmod_u5_uncovered + " U5", "Lastmod parity findings", "jsr-kpi-val--am"));
    kpis.appendChild(makeKpi(overCap + " > " + cap + "c (" + missingDesc + " miss)", "Descriptions over cap", overCap > 40 ? "jsr-kpi-val--rd" : "jsr-kpi-val--pu"));

    // SVG 1: Sitemap lastmod histogram
    var slot1 = document.getElementById("sm-lastmod-svg");
    clearNode(slot1);
    var w = 560;
    var h = 270;
    var svg1 = makeSvgRoot(w, h, "Sitemap XML lastmod date distribution across 118 URLs from 2026-12-20 to 2026-12-25");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var series = sm.lastmod_series;
    var maxCnt = 40;
    var baseY = 226;
    var chartH = 170;
    var startX = 48;
    var barW = 58;
    var gap = 22;

    [0, 10, 20, 30, 40].forEach(function (tick) {
      var gy = baseY - (tick / maxCnt) * chartH;
      svg1.appendChild(svgEl("line", { x1: 40, y1: gy, x2: w - 20, y2: gy, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: 34, y: gy + 4, fill: COLORS.fg3, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, String(tick)));
    });

    series.forEach(function (pt, idx) {
      var x = startX + idx * (barW + gap);
      var bh = Math.max(4, (pt.count / maxCnt) * chartH);
      var y = baseY - bh;
      var col = pt.date === "2026-12-25" ? COLORS.em : (pt.date >= "2026-12-23" ? COLORS.cy : COLORS.am);
      svg1.appendChild(svgEl("rect", { x: x, y: y, width: barW, height: bh, rx: 6, fill: col }));
      svg1.appendChild(svgEl("text", { x: x + barW / 2, y: y - 6, fill: col, "font-size": 11, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, String(pt.count)));
      svg1.appendChild(svgEl("text", { x: x + barW / 2, y: baseY + 18, fill: COLORS.fg2, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, pt.date.slice(5)));
    });
    svg1.appendChild(svgEl("text", { x: w - 20, y: 24, fill: COLORS.fg3, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, "ref=" + sm.lastmod_reference_date + " | 0 stale locs | 8 orphans"));
    slot1.appendChild(svg1);

    // SVG 2: Meta-Description length buckets vs interactive cap
    var slot2 = document.getElementById("sm-meta-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Distribution of meta description lengths across 126 HTML pages compared to interactive character cap");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var buckets = [
      { label: "Missing (0c)", min: 0, max: 0 },
      { label: "1 - 120c", min: 1, max: 120 },
      { label: "121 - 160c", min: 121, max: 160 },
      { label: "161 - 220c", min: 161, max: 220 },
      { label: "221 - 300c", min: 221, max: 300 },
      { label: "301 - 400c", min: 301, max: 400 },
      { label: "> 400c", min: 401, max: 9999 }
    ];

    buckets.forEach(function (b, idx) {
      var cnt = sm.page_lengths.filter(function (p) {
        return p.d >= b.min && p.d <= b.max;
      }).length;
      var y = 20 + idx * 34;
      var isErr = b.max === 0;
      var isOver = b.min > cap;
      var isSplit = !isErr && !isOver && b.max > cap;
      var col = isErr ? COLORS.rd : (isOver ? COLORS.rd : (isSplit ? COLORS.am : COLORS.em));
      svg2.appendChild(svgEl("text", { x: 14, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, b.label));
      svg2.appendChild(svgEl("rect", { x: 130, y: y + 2, width: 320, height: 16, rx: 4, fill: COLORS.panel }));
      var bw = cnt > 0 ? Math.max(8, (cnt / 65) * 320) : 2;
      svg2.appendChild(svgEl("rect", { x: 130, y: y + 2, width: Math.min(320, bw), height: 16, rx: 4, fill: col }));
      svg2.appendChild(svgEl("text", { x: 460, y: y + 14, fill: col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, cnt + " pages"));
    });
    slot2.appendChild(svg2);

    // Table 1: Findings
    var tbody = document.getElementById("sm-tbody");
    clearNode(tbody);
    exportRows["sitemap-meta-gate"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "jsr-empty", "No sitemap or meta-bounds rows match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "jsr-mono", row.category));
        var tdC = el("td");
        tdC.appendChild(el("code", "", row.code));
        tr.appendChild(tdC);
        var tdP = el("td");
        tdP.appendChild(el("code", "", row.page));
        tr.appendChild(tdP);
        tr.appendChild(el("td", "jsr-mono", row.metric));
        var cls = row.severity === "error" ? "jsr-tone-err" : (row.severity === "warn" ? "jsr-tone-warn" : "jsr-tone-info");
        tr.appendChild(el("td", cls, row.severity.toUpperCase()));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["sitemap-meta-gate"].push({
          category: row.category,
          rule: row.code,
          page: row.page,
          metric: row.metric,
          severity: row.severity,
          detail: row.detail
        });
      });
    }

    // Table 2: All 8 orphans
    var obody = document.getElementById("sm-orphan-tbody");
    clearNode(obody);
    sm.orphans.forEach(function (path, i) {
      var tr = el("tr");
      tr.appendChild(el("td", "jsr-mono", String(i + 1)));
      var tdP = el("td");
      tdP.appendChild(el("code", "", path));
      tr.appendChild(tdP);
      tr.appendChild(el("td", "jsr-tone-warn", "ORPHAN (U5)"));
      tr.appendChild(el("td", "", path === "page.html" ? "Pre-existing untracked 2-line fragment" : "Standalone site/ HTML surface"));
      obody.appendChild(tr);
    });
  }

  /* ================= VIEW 03: Readability, Reading-Card & Kicker Parity ================= */
  function renderReadabilityKicker() {
    var rk = DATA.readability_kicker;
    var q = state.rkSearch.trim().toLowerCase();
    var cap = state.rkJargonCap;

    var overJargon = rk.index_blocks.filter(function (b) {
      return b.jargon_pct > cap;
    });

    var filteredBlocks = rk.index_blocks.filter(function (b, idx) {
      if (state.rkFilter === "high_jargon" && b.jargon_pct <= cap) {
        return false;
      }
      if (state.rkFilter === "high_grade" && b.grade < 24.0) {
        return false;
      }
      if (state.rkFilter === "hero" && idx > 10) {
        return false;
      }
      if (q && (b.label + " " + b.hits.join(" ")).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var badge = document.getElementById("rk-status-badge");
    if (badge) {
      badge.textContent = "JARGON CAP " + cap + "% -> " + overJargon.length + " FLAGGED";
    }

    var kpis = document.getElementById("rk-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(rk.r1_long_sentences_total + " R1 / " + rk.a1_over_cap_total + " A1", "6 case studies (>40w / >15m)", "jsr-kpi-val--am"));
    kpis.appendChild(makeKpi(rk.r4_missing_exec_summary + " / 6 missing", "R4 exec summary (CS 25, CS 26)", "jsr-kpi-val--rd"));
    kpis.appendChild(makeKpi("FK " + rk.index_grade_mean + " (" + overJargon.length + " >" + cap + "%)", "37 index blocks mean grade", "jsr-kpi-val--cy"));
    kpis.appendChild(makeKpi(rk.kicker_found_pages + " vs " + rk.kicker_expected_pages + " (" + rk.kicker_drift_count + ")", "ve-kicker pages / DRIFT lines", "jsr-kpi-val--pu"));

    // SVG 1: 6 Case Studies Words & R1 Long Sentences
    var slot1 = document.getElementById("rk-cs-svg");
    clearNode(slot1);
    var w = 560;
    var h = 270;
    var svg1 = makeSvgRoot(w, h, "Six subtree case studies word counts, reading time, R1 long sentences, and executive summary status");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxW = 4500;
    rk.case_studies.forEach(function (cs, idx) {
      var y = 20 + idx * 40;
      var bw = Math.max(12, (cs.words_200 / maxW) * 260);
      var col = !cs.exec_summary ? COLORS.am : (cs.over_cap_15m ? COLORS.rd : COLORS.em);
      svg1.appendChild(svgEl("text", { x: 14, y: y + 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, shortLabel(cs.slug, 22)));
      svg1.appendChild(svgEl("rect", { x: 164, y: y + 4, width: 260, height: 18, rx: 4, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: 164, y: y + 4, width: bw, height: 18, rx: 4, fill: col }));
      var lbl = cs.words_200 + "w | " + cs.min_200 + "m | " + cs.r1_long_sents + " R1";
      svg1.appendChild(svgEl("text", { x: 432, y: y + 17, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, lbl));
    });
    slot1.appendChild(svg1);

    // SVG 2: Top-10 Index Blocks by Jargon % vs Interactive Cap
    var slot2 = document.getElementById("rk-jargon-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Top ten index cards by jargon density compared against interactive jargon ceiling");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var topJargon = rk.index_blocks.slice().sort(function (a, b) {
      return b.jargon_pct - a.jargon_pct;
    }).slice(0, 8);

    var left2 = 76;
    var plotW2 = 380;
    var maxJ = 25;

    topJargon.forEach(function (b, idx) {
      var y = 24 + idx * 30;
      var over = b.jargon_pct > cap;
      var bw = Math.max(8, (Math.min(b.jargon_pct, maxJ) / maxJ) * plotW2);
      var col = over ? COLORS.rd : COLORS.cy;
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, b.label));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: plotW2, height: 16, rx: 4, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 16, rx: 4, fill: col }));
      svg2.appendChild(svgEl("text", { x: left2 + plotW2 + 8, y: y + 14, fill: col, "font-size": 10.2, "font-weight": "700", "font-family": "monospace" }, b.jargon_pct.toFixed(1) + "% (FK " + b.grade.toFixed(1) + ")"));
    });

    var jCapX = left2 + (Math.min(cap, maxJ) / maxJ) * plotW2;
    svg2.appendChild(svgEl("line", { x1: jCapX, y1: 16, x2: jCapX, y2: 256, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: Math.min(jCapX + 4, w - 70), y: 14, fill: COLORS.am, "font-size": 10, "font-family": "monospace" }, "cap=" + cap + "%"));
    slot2.appendChild(svg2);

    // Table 1: 6 Case Studies
    var csBody = document.getElementById("rk-cs-tbody");
    clearNode(csBody);
    rk.case_studies.forEach(function (cs) {
      var tr = el("tr");
      var tdP = el("td");
      tdP.appendChild(el("code", "", cs.page));
      tr.appendChild(tdP);
      tr.appendChild(el("td", "jsr-mono", cs.words_200 + " / " + cs.words_230));
      tr.appendChild(el("td", cs.over_cap_15m ? "jsr-tone-warn" : "jsr-mono", cs.min_200 + "m (200) / " + cs.min_230 + "m (230)"));
      tr.appendChild(el("td", "jsr-tone-warn", String(cs.r1_long_sents)));
      tr.appendChild(el("td", "jsr-mono", cs.fk_grade.toFixed(1)));
      tr.appendChild(el("td", cs.exec_summary ? "jsr-tone-ok" : "jsr-tone-err", cs.exec_summary ? "PRESENT" : "R4 MISSING"));
      csBody.appendChild(tr);
    });

    // Table 2: Index Readability Blocks
    var bBody = document.getElementById("rk-blocks-tbody");
    clearNode(bBody);
    exportRows["readability-kicker-inspector"] = [];
    if (!filteredBlocks.length) {
      var trE = el("tr");
      var tdE = el("td", "jsr-empty", "No index readability blocks match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      bBody.appendChild(trE);
    } else {
      filteredBlocks.forEach(function (b) {
        var tr = el("tr");
        tr.appendChild(el("td", "jsr-mono", b.label));
        tr.appendChild(el("td", "jsr-mono", String(b.words)));
        tr.appendChild(el("td", b.grade >= 24 ? "jsr-tone-warn" : "jsr-mono", b.grade.toFixed(2)));
        tr.appendChild(el("td", "jsr-mono", b.ease.toFixed(2)));
        tr.appendChild(el("td", b.jargon_pct > cap ? "jsr-tone-err" : "jsr-tone-ok", b.jargon_pct.toFixed(2) + "%"));
        tr.appendChild(el("td", "", b.hits.join(", ")));
        bBody.appendChild(tr);

        exportRows["readability-kicker-inspector"].push({
          block: b.label,
          words: b.words,
          fk_grade: b.grade,
          reading_ease: b.ease,
          jargon_pct: b.jargon_pct,
          over_cap: b.jargon_pct > cap ? "yes" : "no",
          hits: b.hits.join("; ")
        });
      });
    }

    // Table 3: Kicker parity drifts
    var kBody = document.getElementById("rk-kicker-tbody");
    clearNode(kBody);
    rk.kicker_drifts.forEach(function (k) {
      var tr = el("tr");
      tr.appendChild(el("td", "jsr-tone-warn", k.kind));
      var tdP = el("td");
      tdP.appendChild(el("code", "", k.page));
      tr.appendChild(tdP);
      tr.appendChild(el("td", "", k.detail));
      kBody.appendChild(tr);
    });
  }

  /* ================= VIEW 04: Zero-CDN Bundle, Fragment-Targets & Feed Parity Deck ================= */
  function renderBundleFeedDeck() {
    var bf = DATA.bundle_feed_deck;
    var q = state.bfSearch.trim().toLowerCase();
    var kbCap = state.bfKbCap;

    var filteredScripts = DATA.scripts.filter(function (s) {
      if (state.bfFilter !== "all" && s.group !== state.bfFilter) {
        return false;
      }
      if (q && (s.name + " " + s.wave + " " + s.group + " " + s.desc + " " + s.summary).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var overKb = bf.top_bundles.filter(function (b) {
      return b.kb > kbCap;
    }).length;

    var badge = document.getElementById("bf-status-badge");
    if (badge) {
      badge.textContent = "CAP " + kbCap + " KB -> " + overKb + " OVER";
    }

    var kpis = document.getElementById("bf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(bf.external_cdn_hits + " CDN / " + bf.bundles_on_disk + " files", "Zero-CDN & self-hosted bundles", "jsr-kpi-val--ok"));
    kpis.appendChild(makeKpi(overKb + " > " + kbCap + " KB", "Top-12 bundles over cap", overKb > 0 ? "jsr-kpi-val--am" : "jsr-kpi-val--ok"));
    kpis.appendChild(makeKpi(bf.fragment_targets.pages_scanned + " pages / 0 err", "Fragment targets clean (rc=0)", "jsr-kpi-val--cy"));
    kpis.appendChild(makeKpi(bf.feed_parity.feed_entries + " Atom / " + bf.feed_parity.llms_lines + " llms", "Feed & llms.txt parity", "jsr-kpi-val--pu"));

    // SVG 1: Top-12 Heaviest CSS/JS Bundles vs KB Cap
    var slot1 = document.getElementById("bf-bundles-svg");
    clearNode(slot1);
    var w = 560;
    var h = 296;
    var svg1 = makeSvgRoot(w, h, "Top twelve heaviest self-hosted CSS and JS bundles compared to interactive kilobyte cap");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left1 = 172;
    var plotW1 = 296;
    var maxKb = 400;

    bf.top_bundles.forEach(function (b, idx) {
      var y = 20 + idx * 22;
      var over = b.kb > kbCap;
      var bw = Math.max(8, (Math.min(b.kb, maxKb) / maxKb) * plotW1);
      var col = over ? COLORS.rd : (b.ext === "css" ? COLORS.pu : COLORS.cy);
      svg1.appendChild(svgEl("text", { x: left1 - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortLabel(b.file, 24)));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: plotW1, height: 13, rx: 3, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 13, rx: 3, fill: col }));
      svg1.appendChild(svgEl("text", { x: left1 + plotW1 + 6, y: y + 12, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, b.kb.toFixed(1) + " KB"));
    });

    var capX1 = left1 + (Math.min(kbCap, maxKb) / maxKb) * plotW1;
    svg1.appendChild(svgEl("line", { x1: capX1, y1: 14, x2: capX1, y2: 286, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX1 + 4, w - 72), y: 12, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, kbCap + " KB"));
    slot1.appendChild(svg1);

    // SVG 2: All 16 Wired CLI Auditors LOC & RC
    var slot2 = document.getElementById("bf-cli-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "All sixteen wired read-only CLI auditors line counts colored by live exit code");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxLoc = 720;
    var left2 = 178;
    var plotW2 = 296;
    DATA.scripts.forEach(function (s, idx) {
      var y = 14 + idx * 17.5;
      var bw = Math.max(8, (Math.min(s.lines, maxLoc) / maxLoc) * plotW2);
      var col = s.rc === 0 ? COLORS.em : (s.rc === 1 ? COLORS.am : COLORS.rd);
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 10, fill: COLORS.fg2, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(s.name, 25)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 1, width: plotW2, height: 11, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left2, y: y + 1, width: bw, height: 11, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: left2 + plotW2 + 6, y: y + 10, fill: col, "font-size": 8.8, "font-weight": "700", "font-family": "monospace" }, s.lines + "L rc=" + s.rc));
    });
    slot2.appendChild(svg2);

    // CLI Runbook Cards (Copy Only)
    var grid = document.getElementById("bf-cli-grid");
    clearNode(grid);
    if (!filteredScripts.length) {
      grid.appendChild(el("p", "jsr-empty", "No CLI auditors match the current filter."));
    } else {
      filteredScripts.forEach(function (s) {
        var card = el("article", "jsr-cli-card");
        var top = el("div", "jsr-cli-top");
        top.appendChild(el("span", "jsr-cli-name", s.name));
        var rcBadge = el("span", "jsr-cli-meta", s.wave + " | rc=" + s.rc);
        top.appendChild(rcBadge);
        card.appendChild(top);
        card.appendChild(el("span", "jsr-cli-meta", s.lines + " lines / " + s.bytes.toLocaleString() + " B"));
        card.appendChild(el("p", "jsr-cli-desc", s.summary));
        card.appendChild(el("pre", "jsr-cli-cmd", s.cmd));
        var copyBtn = el("button", "jsr-cli-copy", "Copy CLI Command");
        copyBtn.setAttribute("type", "button");
        copyBtn.addEventListener("click", function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(s.cmd).then(function () {
              copyBtn.textContent = "Copied!";
              announce("bf-status", "Copied " + s.name + " command to clipboard.");
              window.setTimeout(function () {
                copyBtn.textContent = "Copy CLI Command";
              }, 1400);
            }).catch(function () {
              announce("bf-status", "Clipboard unavailable; copy from code box above.");
            });
          } else {
            announce("bf-status", "Clipboard unavailable; copy from code box above.");
          }
        });
        card.appendChild(copyBtn);
        grid.appendChild(card);
      });
    }

    // Table 1: Top-12 Bundles
    var bBody = document.getElementById("bf-bundles-tbody");
    clearNode(bBody);
    bf.top_bundles.forEach(function (b) {
      var tr = el("tr");
      var tdF = el("td");
      tdF.appendChild(el("code", "", b.file));
      tr.appendChild(tdF);
      tr.appendChild(el("td", "jsr-mono", b.ext.toUpperCase()));
      tr.appendChild(el("td", "jsr-mono", b.bytes.toLocaleString()));
      tr.appendChild(el("td", "jsr-mono", b.kb.toFixed(1) + " KB"));
      var over = b.kb > kbCap;
      tr.appendChild(el("td", over ? "jsr-tone-err" : "jsr-tone-ok", over ? "OVER " + kbCap + " KB" : "WITHIN CAP"));
      bBody.appendChild(tr);
    });

    // Table 2: All 16 Scripts
    var sBody = document.getElementById("bf-scripts-tbody");
    clearNode(sBody);
    exportRows["bundle-fragment-feed-deck"] = [];
    filteredScripts.forEach(function (s) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "jsr-mono", s.group + " / " + s.wave));
      tr.appendChild(el("td", "jsr-mono", s.lines + "L / " + s.bytes.toLocaleString() + "B"));
      var cls = s.rc === 0 ? "jsr-tone-ok" : (s.rc === 1 ? "jsr-tone-warn" : "jsr-tone-err");
      tr.appendChild(el("td", cls, "rc=" + s.rc));
      tr.appendChild(el("td", "", s.summary));
      sBody.appendChild(tr);

      exportRows["bundle-fragment-feed-deck"].push({
        script: s.name,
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
      "jsonld-schema-matrix": "js-status",
      "sitemap-meta-gate": "sm-status",
      "readability-kicker-inspector": "rk-status",
      "bundle-fragment-feed-deck": "bf-status"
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
      downloadBlob("pf43-" + labId + ".json", payload, "application/json;charset=utf-8");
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
    downloadBlob("pf43-" + labId + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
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
    bindChipGroup("data-js-filter", "jsFilter", renderJsonldMatrix);
    bindChipGroup("data-sm-filter", "smFilter", renderSitemapMeta);
    bindChipGroup("data-rk-filter", "rkFilter", renderReadabilityKicker);
    bindChipGroup("data-bf-filter", "bfFilter", renderBundleFeedDeck);

    var jsSearch = document.getElementById("js-search");
    if (jsSearch) {
      jsSearch.addEventListener("input", function () {
        state.jsSearch = jsSearch.value;
        renderJsonldMatrix();
      });
    }
    var jsCap = document.getElementById("js-cap-slider");
    var jsCapVal = document.getElementById("js-cap-val");
    if (jsCap) {
      jsCap.addEventListener("input", function () {
        state.jsFindingCap = Number(jsCap.value);
        if (jsCapVal) jsCapVal.textContent = state.jsFindingCap + " findings";
        renderJsonldMatrix();
      });
    }

    var smSearch = document.getElementById("sm-search");
    if (smSearch) {
      smSearch.addEventListener("input", function () {
        state.smSearch = smSearch.value;
        renderSitemapMeta();
      });
    }
    var smDesc = document.getElementById("sm-desc-slider");
    var smDescVal = document.getElementById("sm-desc-val");
    if (smDesc) {
      smDesc.addEventListener("input", function () {
        state.smDescCap = Number(smDesc.value);
        if (smDescVal) smDescVal.textContent = state.smDescCap + " chars";
        renderSitemapMeta();
      });
    }

    var rkSearch = document.getElementById("rk-search");
    if (rkSearch) {
      rkSearch.addEventListener("input", function () {
        state.rkSearch = rkSearch.value;
        renderReadabilityKicker();
      });
    }
    var rkJargon = document.getElementById("rk-jargon-slider");
    var rkJargonVal = document.getElementById("rk-jargon-val");
    if (rkJargon) {
      rkJargon.addEventListener("input", function () {
        state.rkJargonCap = Number(rkJargon.value);
        if (rkJargonVal) rkJargonVal.textContent = state.rkJargonCap.toFixed(1) + "%";
        renderReadabilityKicker();
      });
    }

    var bfSearch = document.getElementById("bf-search");
    if (bfSearch) {
      bfSearch.addEventListener("input", function () {
        state.bfSearch = bfSearch.value;
        renderBundleFeedDeck();
      });
    }
    var bfKb = document.getElementById("bf-kb-slider");
    var bfKbVal = document.getElementById("bf-kb-val");
    if (bfKb) {
      bfKb.addEventListener("input", function () {
        state.bfKbCap = Number(bfKb.value);
        if (bfKbVal) bfKbVal.textContent = state.bfKbCap + " KB";
        renderBundleFeedDeck();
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
  renderJsonldMatrix();
  renderSitemapMeta();
  renderReadabilityKicker();
  renderBundleFeedDeck();
})();
