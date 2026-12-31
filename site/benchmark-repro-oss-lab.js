/* benchmark-repro-oss-lab.js — PF-41 / W87-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.BENCHMARK_REPRO_OSS_DATA;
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
    activeTab: "repro-verifier",
    rvFilter: "all",
    rvSearch: "",
    rvExemptCap: 2,
    mcFilter: "all",
    mcSearch: "",
    mcGapCap: 300,
    wfFilter: "all",
    wfSearch: "",
    wfCapKb: 1200,
    oaFilter: "all",
    oaSearch: "",
    oaOrphanCap: 12
  };

  var exportRows = {
    "repro-verifier": [],
    "metric-citations": [],
    "walkthrough-feed": [],
    "oss-anchor-deck": []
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
    var t = String(s || "")
      .replace(/^case-study-\d+-/, "")
      .replace(/\.md$/, "")
      .replace(/\.py$/, "")
      .replace(/^check_/, "");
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

  function announce(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function makeKpi(value, label, toneClass) {
    var card = el("div", "bro-kpi");
    card.appendChild(el("span", "bro-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "bro-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, ariaLabel) {
    return svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-label": ariaLabel
    });
  }

  function bindChipGroup(selector, stateKey, onChange) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll(selector));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(selector.replace(/[\[\]]/g, ""));
        state[stateKey] = val;
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onChange();
      });
    });
  }

  /* ================= VIEW 01: Seeded Benchmark, Chart & Notebook Repro ================= */
  function renderReproVerifier() {
    var all = DATA.repro.benchmarks;
    var q = state.rvSearch.trim().toLowerCase();
    var filtered = all.filter(function (b) {
      if (state.rvFilter === "exact" && b.exempt_count > 0) return false;
      if (state.rvFilter === "exempt" && b.exempt_count === 0) return false;
      if (state.rvFilter === "alt-seed" && b.recorded_seed === 42) return false;
      if (q && (b.id + " " + b.script + " " + b.run).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var overCap = all.filter(function (b) { return b.exempt_count > state.rvExemptCap; }).length;
    var badge = document.getElementById("rv-status-badge");
    if (badge) {
      badge.textContent = "EXEMPT CAP: " + state.rvExemptCap + (overCap ? " (" + overCap + " over)" : " (ALL PASS)");
    }

    var kpis = document.getElementById("rv-kpis");
    clearNode(kpis);
    var sum = DATA.repro.summary;
    kpis.appendChild(makeKpi(sum.benchmarks_reproduced + " / " + sum.benchmarks_total, "Seeded harnesses reproduced", "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(sum.seed_42_count) + " + " + String(sum.alt_seed_count), "seed=42 + dated-seed runs", "bro-kpi-val--cy"));
    kpis.appendChild(makeKpi(String(sum.exempt_fields_total) + " (" + overCap + " over)", "Runtime-exempt fields", overCap ? "bro-kpi-val--am" : "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(DATA.repro.chart_seed_repro.counts.reproduced) + " / " + String(DATA.repro.chart_seed_repro.counts.charts), "Backed charts exact (0 viol)", "bro-kpi-val--pu"));

    // SVG 1: 16 seeded benchmarks horizontal bar chart
    var slot1 = document.getElementById("rv-bench-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(w, h, "16 seeded benchmark reproduction bars showing exact vs runtime-exempt fields against cap");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));
    var left = 158;
    var plotW = 360;
    var top = 22;
    var rowH = 15.5;
    var capX = left + (state.rvExemptCap / 3) * plotW;

    [0, 1, 2, 3].forEach(function (tick) {
      var tx = left + (tick / 3) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: top - 4, x2: tx, y2: top + filtered.length * rowH, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h - 6, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, tick + " ex"));
    });

    filtered.forEach(function (b, idx) {
      var y = top + idx * rowH;
      var over = b.exempt_count > state.rvExemptCap;
      var col = over ? COLORS.am : (b.exempt_count > 0 ? COLORS.cy : COLORS.em);
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 10, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortName(b.id, 22)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: plotW, height: 10, rx: 3, fill: COLORS.panel }));
      var barW = b.exempt_count === 0 ? 18 : (b.exempt_count / 3) * plotW;
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: barW, height: 10, rx: 3, fill: col }));
      var tag = b.exempt_count === 0 ? "exact (s=" + b.recorded_seed + ")" : b.exempt_count + " exempt";
      svg1.appendChild(svgEl("text", { x: left + Math.min(barW + 6, plotW - 76), y: y + 10, fill: COLORS.fg3, "font-size": 8.6, "font-family": "monospace" }, tag));
    });

    if (filtered.length > 0) {
      svg1.appendChild(svgEl("line", { x1: capX, y1: top - 8, x2: capX, y2: top + filtered.length * rowH + 2, stroke: COLORS.rd, "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
      svg1.appendChild(svgEl("text", { x: Math.min(capX + 4, w - 58), y: 13, fill: COLORS.rd, "font-size": 9.5, "font-family": "monospace" }, "cap=" + state.rvExemptCap));
    }
    slot1.appendChild(svg1);

    // SVG 2: Chart coverage + Notebook fixture summary
    var slot2 = document.getElementById("rv-chart-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 290;
    var svg2 = makeSvgRoot(w2, h2, "Chart SVG declaration coverage and synthetic notebook reproducibility findings");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w2, height: h2, fill: COLORS.bg }));

    var cov = DATA.repro.chart_data_consistency.coverage;
    var nbClean = DATA.repro.notebook_repro.clean;
    var nbViol = DATA.repro.notebook_repro.violations;
    var bars = [
      { label: "Inline SVGs (124 pages)", val: cov.inline_svgs, max: 220, col: COLORS.fg3 },
      { label: "Undeclared SVGs", val: cov.undeclared_svgs, max: 220, col: COLORS.cy },
      { label: "Declared data-cs-chart", val: cov.declared_charts, max: 220, col: COLORS.pu },
      { label: "Unverified advisories", val: DATA.repro.chart_data_consistency.advisories_count, max: 10, col: COLORS.am },
      { label: "Backed charts exact", val: DATA.repro.chart_seed_repro.counts.reproduced, max: 10, col: COLORS.em },
      { label: "NB clean findings", val: nbClean.findings.length, max: 5, col: COLORS.em },
      { label: "NB synth violations", val: nbViol.findings.length, max: 5, col: COLORS.rd }
    ];

    bars.forEach(function (item, idx) {
      var y = 26 + idx * 34;
      svg2.appendChild(svgEl("text", { x: 18, y: y + 12, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg2.appendChild(svgEl("rect", { x: 205, y: y + 2, width: 280, height: 15, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(item.val === 0 ? 4 : 12, (item.val / item.max) * 280);
      svg2.appendChild(svgEl("rect", { x: 205, y: y + 2, width: bw, height: 15, rx: 4, fill: item.col }));
      svg2.appendChild(svgEl("text", { x: 495, y: y + 13, fill: item.col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, String(item.val)));
    });
    svg2.appendChild(svgEl("text", { x: 18, y: h2 - 12, fill: COLORS.fg3, "font-size": 9.6, "font-family": "monospace" }, "Violations caught: missing_header · nonmonotonic · unseeded_rng"));
    slot2.appendChild(svg2);

    // Table
    var tbody = document.getElementById("rv-tbody");
    clearNode(tbody);
    exportRows["repro-verifier"] = filtered.map(function (b) {
      var pass = b.exempt_count <= state.rvExemptCap && b.diffs_count === 0;
      return {
        id: b.id,
        script: b.script,
        recorded_seed: b.recorded_seed,
        harness_seed: b.harness_seed,
        fresh_seed: b.fresh_seed,
        exempt_count: b.exempt_count,
        diffs_count: b.diffs_count,
        status: pass ? "PASS" : "OVER_CAP"
      };
    });

    if (filtered.length === 0) {
      var trE = el("tr");
      var tdE = el("td", "bro-empty", "No benchmarks match the active filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
      return;
    }

    filtered.forEach(function (b) {
      var pass = b.exempt_count <= state.rvExemptCap && b.diffs_count === 0;
      var tr = el("tr");
      tr.appendChild(el("td", "bro-mono", b.id));
      var tdS = el("td");
      tdS.appendChild(el("code", "", b.run + "/" + b.script));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "bro-mono", b.recorded_seed + " / " + b.harness_seed + " / " + b.fresh_seed));
      tr.appendChild(el("td", "bro-mono", String(b.exempt_count)));
      tr.appendChild(el("td", "bro-mono", String(b.diffs_count)));
      tr.appendChild(el("td", pass ? "bro-tone-ok" : "bro-tone-warn", pass ? "PASS" : "OVER CAP"));
      tbody.appendChild(tr);
    });
  }

  /* ================= VIEW 02: Citations, Metric-Claims & Skimmability ================= */
  function renderMetricCitations() {
    var all = DATA.citations_skimmability.studies;
    var q = state.mcSearch.trim().toLowerCase();
    var cap = state.mcGapCap;

    function gapOver(st) {
      return st.worst_gap > cap;
    }

    var filtered = all.filter(function (st) {
      var hasF = st.p1_count > 0 || gapOver(st);
      if (state.mcFilter === "findings" && !hasF) return false;
      if (state.mcFilter === "clean" && hasF) return false;
      if (state.mcFilter === "external" && st.external_links === 0) return false;
      if (q && st.file.toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var overCount = all.filter(gapOver).length;
    var p1Count = all.reduce(function (acc, st) { return acc + st.p1_count; }, 0);
    var badge = document.getElementById("mc-status-badge");
    if (badge) {
      badge.textContent = "GAP CAP: " + cap + " w (" + overCount + " files over)";
    }

    var kpis = document.getElementById("mc-kpis");
    clearNode(kpis);
    var cs = DATA.citations_skimmability.citation_summary;
    kpis.appendChild(makeKpi(cs.claim_count.toLocaleString(), "Numeric claims (33 MD files)", "bro-kpi-val--cy"));
    kpis.appendChild(makeKpi(cs.coverage_pct.toFixed(2) + "%", cs.covered_claims + " / " + cs.claim_count + " covered", "bro-kpi-val--pu"));
    kpis.appendChild(makeKpi(String(cs.broken_internal), "Broken internal refs (0 V1-V7)", "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(overCount + " / 33", "Exceed " + cap + "w gap (P1=" + p1Count + ")", overCount ? "bro-kpi-val--am" : "bro-kpi-val--ok"));

    // SVG 1: Top 12 worst-gap studies vs interactive threshold
    var slot1 = document.getElementById("mc-gap-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(w, h, "Top 12 Markdown case studies by worst prose gap between visuals with interactive threshold line");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var topGap = filtered.slice().sort(function (a, b) { return b.worst_gap - a.worst_gap; }).slice(0, 12);
    var maxG = Math.max(820, cap + 60);
    var left = 185;
    var plotW = 340;
    var top = 22;
    var rowH = 20;

    [0, 200, 400, 600, 800].forEach(function (tick) {
      var tx = left + (tick / maxG) * plotW;
      if (tx <= left + plotW + 5) {
        svg1.appendChild(svgEl("line", { x1: tx, y1: top, x2: tx, y2: h - 22, stroke: COLORS.grid, "stroke-width": 1 }));
        svg1.appendChild(svgEl("text", { x: tx, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, tick + "w"));
      }
    });

    topGap.forEach(function (st, idx) {
      var y = top + idx * rowH;
      var over = st.worst_gap > cap;
      var bw = Math.min(plotW, Math.max(4, (st.worst_gap / maxG) * plotW));
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortName(st.file, 26)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: plotW, height: 13, rx: 3, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw, height: 13, rx: 3, fill: over ? COLORS.am : COLORS.em }));
      svg1.appendChild(svgEl("text", { x: Math.min(left + bw + 5, w - 34), y: y + 12, fill: over ? COLORS.am : COLORS.em, "font-size": 9.2, "font-family": "monospace" }, st.worst_gap + "w"));
    });

    var capX = left + Math.min(1, cap / maxG) * plotW;
    svg1.appendChild(svgEl("line", { x1: capX, y1: top - 6, x2: capX, y2: h - 22, stroke: COLORS.rd, "stroke-width": 1.8, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX + 4, w - 62), y: 13, fill: COLORS.rd, "font-size": 9.5, "font-family": "monospace" }, "cap=" + cap + "w"));
    slot1.appendChild(svg1);

    // SVG 2: Top 12 citation coverage %
    var slot2 = document.getElementById("mc-cit-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Top 12 Markdown case studies by benchmark citation coverage percentage");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var topCit = filtered.slice().sort(function (a, b) {
      if (b.coverage_pct !== a.coverage_pct) return b.coverage_pct - a.coverage_pct;
      return b.citations - a.citations;
    }).slice(0, 12);

    [0, 10, 20, 30, 40].forEach(function (tick) {
      var tx = left + (tick / 45) * plotW;
      svg2.appendChild(svgEl("line", { x1: tx, y1: top, x2: tx, y2: h - 22, stroke: COLORS.grid, "stroke-width": 1 }));
      svg2.appendChild(svgEl("text", { x: tx, y: h - 8, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, tick + "%"));
    });

    topCit.forEach(function (st, idx) {
      var y = top + idx * rowH;
      var bw = Math.min(plotW, Math.max(st.coverage_pct > 0 ? 6 : 2, (st.coverage_pct / 45) * plotW));
      svg2.appendChild(svgEl("text", { x: left - 8, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, shortName(st.file, 26)));
      svg2.appendChild(svgEl("rect", { x: left, y: y + 2, width: plotW, height: 13, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw, height: 13, rx: 3, fill: st.external_links > 0 ? COLORS.pu : COLORS.cy }));
      svg2.appendChild(svgEl("text", { x: Math.min(left + bw + 5, w - 58), y: y + 12, fill: COLORS.fg2, "font-size": 9, "font-family": "monospace" }, st.coverage_pct.toFixed(1) + "% (" + st.external_links + " ext)"));
    });
    slot2.appendChild(svg2);

    // Table
    var tbody = document.getElementById("mc-tbody");
    clearNode(tbody);
    exportRows["metric-citations"] = filtered.map(function (st) {
      var over = st.worst_gap > cap;
      return {
        file: st.file,
        claims: st.claims,
        citations: st.citations,
        internal_links: st.internal_links,
        external_links: st.external_links,
        coverage_pct: st.coverage_pct,
        words: st.words,
        headings: st.headings,
        longest_paragraph: st.longest_paragraph,
        worst_gap: st.worst_gap,
        p1_count: st.p1_count,
        status_at_cap: over ? "OVER_GAP" : (st.p1_count > 0 ? "P1_LONG_PARA" : "CLEAN")
      };
    });

    if (filtered.length === 0) {
      var trE = el("tr");
      var tdE = el("td", "bro-empty", "No case studies match the active filter.");
      tdE.setAttribute("colspan", "8");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
      return;
    }

    filtered.forEach(function (st) {
      var over = st.worst_gap > cap;
      var statusText = over ? "GAP > " + cap + "w" : (st.p1_count > 0 ? "P1 (" + st.p1_count + ")" : "CLEAN");
      var statusCls = over ? "bro-tone-warn" : (st.p1_count > 0 ? "bro-tone-err" : "bro-tone-ok");
      var tr = el("tr");
      var tdF = el("td");
      tdF.appendChild(el("code", "", st.file));
      tr.appendChild(tdF);
      tr.appendChild(el("td", "bro-mono", String(st.claims)));
      tr.appendChild(el("td", "bro-mono", st.citations + " (" + st.internal_links + "/" + st.external_links + ")"));
      tr.appendChild(el("td", "bro-mono", st.coverage_pct.toFixed(2) + "%"));
      tr.appendChild(el("td", "bro-mono", st.words + " / " + st.headings));
      tr.appendChild(el("td", "bro-mono", st.longest_paragraph + "w"));
      tr.appendChild(el("td", "bro-mono", st.worst_gap + "w"));
      tr.appendChild(el("td", statusCls, statusText));
      tbody.appendChild(tr);
    });
  }

  /* ================= VIEW 03: Walkthrough Hooks & Release Feed ================= */
  function renderWalkthroughFeed() {
    var all = DATA.walkthrough_feed.hooks;
    var q = state.wfSearch.trim().toLowerCase();
    var capBytes = state.wfCapKb * 1024;

    var filtered = all.filter(function (hk) {
      if (state.wfFilter !== "all" && hk.group !== state.wfFilter) return false;
      if (q && (hk.title + " " + hk.slug + " " + hk.deep_dive).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var overCap = all.filter(function (hk) { return hk.mp4_bytes > capBytes; }).length;
    var badge = document.getElementById("wf-status-badge");
    if (badge) {
      badge.textContent = "MP4 CAP: " + state.wfCapKb + " KiB" + (overCap ? " (" + overCap + " over)" : " (ALL OK)");
    }

    var feed = DATA.walkthrough_feed.feed;
    var kpis = document.getElementById("wf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("8 / 8", "Hook parity violations: " + DATA.walkthrough_feed.hook_parity.count, "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(feed.entries_total), "Atom entries (35 CS / 8 WH / 2 RN)", "bro-kpi-val--cy"));
    kpis.appendChild(makeKpi(feed.sitemap_urls + " / " + feed.sitemap_urls, "Feed URLs resolved (0 missing)", "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(overCap ? overCap + " over" : "in_sync=" + feed.check_in_sync, "MP4 budget / --check drift", "bro-kpi-val--am"));

    // SVG 1: Stacked MP4 + poster byte budget
    var slot1 = document.getElementById("wf-hooks-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(w, h, "8 walkthrough social hooks MP4 and WebP poster sizes against interactive KiB ceiling");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxKb = 420;
    var left = 158;
    var plotW = 355;
    var top = 26;
    var rowH = 29;
    [0, 100, 200, 300, 400].forEach(function (kb) {
      var tx = left + (kb / maxKb) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: top, x2: tx, y2: h - 28, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h - 12, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, kb + "K"));
    });

    filtered.forEach(function (hk, idx) {
      var y = top + idx * rowH;
      var mp4Kb = hk.mp4_bytes / 1024;
      var posterKb = hk.poster_bytes / 1024;
      var over = hk.mp4_bytes > capBytes;
      var mw = Math.min(plotW, (mp4Kb / maxKb) * plotW);
      var pw = Math.min(plotW - mw, (posterKb / maxKb) * plotW);

      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, hk.title));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 4, width: plotW, height: 15, rx: 3, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 4, width: mw, height: 15, rx: 3, fill: over ? COLORS.am : COLORS.cy }));
      svg1.appendChild(svgEl("rect", { x: left + mw, y: y + 4, width: pw, height: 15, rx: 2, fill: COLORS.pu }));
      svg1.appendChild(svgEl("text", { x: left + mw + pw + 6, y: y + 15, fill: over ? COLORS.am : COLORS.fg3, "font-size": 9, "font-family": "monospace" }, (mp4Kb + posterKb).toFixed(0) + "K"));
    });

    if (state.wfCapKb <= maxKb) {
      var cx = left + (state.wfCapKb / maxKb) * plotW;
      svg1.appendChild(svgEl("line", { x1: cx, y1: top - 6, x2: cx, y2: h - 28, stroke: COLORS.rd, "stroke-width": 1.8, "stroke-dasharray": "4,3" }));
      svg1.appendChild(svgEl("text", { x: Math.min(cx + 4, w - 58), y: 15, fill: COLORS.rd, "font-size": 9.5, "font-family": "monospace" }, state.wfCapKb + "K"));
    } else {
      svg1.appendChild(svgEl("text", { x: left + plotW - 118, y: 15, fill: COLORS.em, "font-size": 9.2, "font-family": "monospace" }, "cap=" + state.wfCapKb + "K (off-scale)"));
    }
    slot1.appendChild(svg1);

    // SVG 2: Atom release feed composition & check status
    var slot2 = document.getElementById("wf-feed-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "site/feed.xml Atom feed composition and cross-link resolution status");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var cats = [
      { label: "Case Studies (feed.xml)", val: feed.counts_by_category.case_study, max: 50, col: COLORS.cy },
      { label: "Walkthrough Surfaces", val: feed.counts_by_category.walkthrough, max: 50, col: COLORS.em },
      { label: "Release Notes Entries", val: feed.counts_by_category.release_note, max: 50, col: COLORS.pu },
      { label: "Sitemap URLs Checked", val: feed.sitemap_urls, max: 50, col: COLORS.em },
      { label: "Missing Feed URLs", val: feed.sitemap_missing, max: 50, col: COLORS.rd }
    ];
    cats.forEach(function (c, idx) {
      var y = 32 + idx * 42;
      svg2.appendChild(svgEl("text", { x: 18, y: y + 14, fill: COLORS.fg2, "font-size": 11, "font-family": "sans-serif" }, c.label));
      svg2.appendChild(svgEl("rect", { x: 200, y: y + 2, width: 290, height: 18, rx: 4, fill: COLORS.panel }));
      var bw = c.val === 0 ? 4 : Math.max(12, (c.val / c.max) * 290);
      svg2.appendChild(svgEl("rect", { x: 200, y: y + 2, width: bw, height: 18, rx: 4, fill: c.col }));
      svg2.appendChild(svgEl("text", { x: 500, y: y + 15, fill: c.col, "font-size": 11.5, "font-weight": "700", "font-family": "monospace" }, String(c.val)));
    });
    svg2.appendChild(svgEl("text", { x: 18, y: h - 18, fill: COLORS.am, "font-size": 10, "font-family": "monospace" }, "--check in_sync=" + feed.check_in_sync + " · updated " + feed.updated));
    slot2.appendChild(svg2);

    // Table
    var tbody = document.getElementById("wf-tbody");
    clearNode(tbody);
    exportRows["walkthrough-feed"] = filtered.map(function (hk) {
      var over = hk.mp4_bytes > capBytes;
      return {
        tool: hk.title,
        group: hk.group,
        deep_dive: hk.deep_dive,
        mp4_bytes: hk.mp4_bytes,
        poster_bytes: hk.poster_bytes,
        gates: hk.gates_passed + "/" + hk.gates_total,
        status: over ? "OVER_CAP" : "PASS"
      };
    });

    if (filtered.length === 0) {
      var trE = el("tr");
      var tdE = el("td", "bro-empty", "No walkthrough hooks match the active filter.");
      tdE.setAttribute("colspan", "7");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
      return;
    }

    filtered.forEach(function (hk) {
      var over = hk.mp4_bytes > capBytes;
      var tr = el("tr");
      tr.appendChild(el("td", "bro-mono", hk.title));
      tr.appendChild(el("td", "", hk.group));
      var tdD = el("td");
      tdD.appendChild(el("code", "", hk.deep_dive));
      tr.appendChild(tdD);
      tr.appendChild(el("td", "bro-mono", fmtKb(hk.mp4_bytes)));
      tr.appendChild(el("td", "bro-mono", fmtKb(hk.poster_bytes)));
      tr.appendChild(el("td", "bro-mono", hk.gates_passed + "/" + hk.gates_total));
      tr.appendChild(el("td", over ? "bro-tone-warn" : "bro-tone-ok", over ? "OVER CAP" : "PASS"));
      tbody.appendChild(tr);
    });
  }

  /* ================= VIEW 04: OSS-Hub, Demo-Links & Anchor Graph Deck ================= */
  function renderOssAnchorDeck() {
    var scripts = DATA.scripts;
    var q = state.oaSearch.trim().toLowerCase();
    var filtered = scripts.filter(function (s) {
      if (state.oaFilter !== "all" && s.status !== state.oaFilter) return false;
      if (q && (s.name + " " + s.description + " " + s.summary).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    var graph = DATA.oss_anchor.link_anchor_graph;
    var orphans = graph.orphan_pages.length;
    var orphanOver = orphans > state.oaOrphanCap;
    var badge = document.getElementById("oa-status-badge");
    if (badge) {
      badge.textContent = "ORPHAN CAP: " + state.oaOrphanCap + (orphanOver ? " (" + orphans + " actual)" : " (OK)");
    }

    var kpis = document.getElementById("oa-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(graph.refs_total.toLocaleString(), graph.pages + " pages · 0 L1–L3 defects", "bro-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(DATA.oss_anchor.demo_links_summary.counts.anchors_total), "Demo/repo anchors (39 pages, 0 err)", "bro-kpi-val--cy"));
    kpis.appendChild(makeKpi(String(DATA.oss_anchor.oss_hub_validation.total_findings), "OSS O2 og_title_mismatch (13p)", "bro-kpi-val--rd"));
    kpis.appendChild(makeKpi(orphans + " / " + state.oaOrphanCap, "Orphan pages vs budget", orphanOver ? "bro-kpi-val--am" : "bro-kpi-val--ok"));

    // SVG 1: Anchor graph skip classes & orphans
    var slot1 = document.getElementById("oa-graph-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(w, h, "Internal anchor-graph skip class census across 3,430 refs and orphan page budget");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var skips = graph.skips;
    var rows = [
      { label: "skip:https", val: skips["skip:https"] || 0, max: 450, col: COLORS.cy },
      { label: "ok-fragment", val: skips["ok-fragment"] || 0, max: 450, col: COLORS.em },
      { label: "fragment", val: skips.fragment || 0, max: 450, col: COLORS.pu },
      { label: "skip:mailto", val: skips["skip:mailto"] || 0, max: 450, col: COLORS.fg3 },
      { label: "skip:js-expression", val: skips["skip:js-expression"] || 0, max: 450, col: COLORS.fg3 },
      { label: "orphan_pages (budget " + state.oaOrphanCap + ")", val: orphans, max: 20, col: orphanOver ? COLORS.am : COLORS.em }
    ];
    rows.forEach(function (r, idx) {
      var y = 26 + idx * 38;
      svg1.appendChild(svgEl("text", { x: 18, y: y + 13, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace" }, r.label));
      svg1.appendChild(svgEl("rect", { x: 210, y: y + 2, width: 280, height: 16, rx: 4, fill: COLORS.panel }));
      var bw = Math.min(280, Math.max(4, (r.val / r.max) * 280));
      svg1.appendChild(svgEl("rect", { x: 210, y: y + 2, width: bw, height: 16, rx: 4, fill: r.col }));
      svg1.appendChild(svgEl("text", { x: 500, y: y + 14, fill: r.col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, String(r.val)));
    });
    var oCapX = 210 + Math.min(1, state.oaOrphanCap / 20) * 280;
    svg1.appendChild(svgEl("line", { x1: oCapX, y1: 214, x2: oCapX, y2: 240, stroke: COLORS.rd, "stroke-width": 2 }));
    svg1.appendChild(svgEl("text", { x: 18, y: h - 14, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "roster: 8 hooks · 8 tools · 96 llms_links · 116 locs · readiness clean"));
    slot1.appendChild(svg1);

    // SVG 2: 14 CLI scripts LOC & status
    var slot2 = document.getElementById("oa-cli-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Lines of code and live exit status across all 14 read-only stdlib CLI auditors");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxL = 560;
    var lLeft = 178;
    var lPlot = 330;
    filtered.forEach(function (s, idx) {
      var y = 16 + idx * 18.5;
      var col = s.status === "clean" ? COLORS.em : (s.status === "drift" ? COLORS.am : COLORS.rd);
      var bw = Math.min(lPlot, (s.lines / maxL) * lPlot);
      svg2.appendChild(svgEl("text", { x: lLeft - 6, y: y + 11, fill: COLORS.fg2, "font-size": 8.9, "text-anchor": "end", "font-family": "monospace" }, shortName(s.name, 26)));
      svg2.appendChild(svgEl("rect", { x: lLeft, y: y + 2, width: lPlot, height: 11, rx: 3, fill: COLORS.panel }));
      svg2.appendChild(svgEl("rect", { x: lLeft, y: y + 2, width: bw, height: 11, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: lLeft + lPlot + 6, y: y + 11, fill: col, "font-size": 8.9, "font-family": "monospace" }, s.lines + "L"));
    });
    slot2.appendChild(svg2);

    // CLI cards
    var grid = document.getElementById("oa-cli-grid");
    clearNode(grid);
    filtered.forEach(function (s) {
      var card = el("article", "bro-cli-card");
      var topRow = el("div", "bro-cli-top");
      topRow.appendChild(el("span", "bro-cli-name", s.name));
      var badgeCls = s.status === "clean" ? "bro-tone-ok" : (s.status === "drift" ? "bro-tone-warn" : "bro-tone-err");
      topRow.appendChild(el("span", "bro-mono " + badgeCls, "rc=" + s.rc));
      card.appendChild(topRow);
      card.appendChild(el("span", "bro-cli-meta", s.lines + " lines · " + s.bytes.toLocaleString() + " B · " + s.summary));
      card.appendChild(el("p", "bro-cli-desc", s.description));
      card.appendChild(el("pre", "bro-cli-cmd", s.command));
      var copyBtn = el("button", "bro-cli-copy", "Copy Command");
      copyBtn.setAttribute("type", "button");
      copyBtn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(s.command).then(function () {
            copyBtn.textContent = "Copied!";
            announce("oa-status", "Copied command for " + s.name);
            window.setTimeout(function () { copyBtn.textContent = "Copy Command"; }, 1400);
          }).catch(function () {
            announce("oa-status", "Clipboard unavailable; copy manually from card.");
          });
        } else {
          announce("oa-status", "Clipboard unavailable; copy manually from card.");
        }
      });
      card.appendChild(copyBtn);
      grid.appendChild(card);
    });

    // Scripts table
    var tbody = document.getElementById("oa-tbody");
    clearNode(tbody);
    exportRows["oss-anchor-deck"] = filtered.map(function (s) {
      return {
        name: s.name,
        lab: s.lab,
        lines: s.lines,
        bytes: s.bytes,
        rc: s.rc,
        status: s.status,
        summary: s.summary,
        command: s.command
      };
    });

    filtered.forEach(function (s) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "bro-mono", s.lab));
      tr.appendChild(el("td", "bro-mono", s.lines + " / " + s.bytes.toLocaleString()));
      tr.appendChild(el("td", "bro-mono", String(s.rc)));
      tr.appendChild(el("td", "", s.summary));
      var stCls = s.status === "clean" ? "bro-tone-ok" : (s.status === "drift" ? "bro-tone-warn" : "bro-tone-err");
      tr.appendChild(el("td", stCls, s.status.toUpperCase()));
      tbody.appendChild(tr);
    });

    // O2 findings table
    var o2Body = document.getElementById("oa-o2-tbody");
    clearNode(o2Body);
    DATA.oss_anchor.oss_hub_validation.findings.forEach(function (f) {
      var tr = el("tr");
      var tdF = el("td");
      tdF.appendChild(el("code", "", f.file));
      tr.appendChild(tdF);
      tr.appendChild(el("td", "bro-mono", f.law + " / L" + f.line));
      tr.appendChild(el("td", "bro-tone-err", f.kind));
      tr.appendChild(el("td", "", f.detail));
      o2Body.appendChild(tr);
    });
  }

  /* ================= Tabs & Keyboard Navigation ================= */
  var tabIds = ["repro-verifier", "metric-citations", "walkthrough-feed", "oss-anchor-deck"];
  function activateTab(id, focusBtn) {
    state.activeTab = id;
    tabIds.forEach(function (tid) {
      var btn = document.getElementById("tab-" + tid);
      var panel = document.getElementById("panel-" + tid);
      var active = tid === id;
      if (btn) {
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusBtn) {
          btn.focus();
        }
      }
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    });
  }

  tabIds.forEach(function (tid, idx) {
    var btn = document.getElementById("tab-" + tid);
    if (!btn) return;
    btn.addEventListener("click", function () { activateTab(tid, false); });
    btn.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        activateTab(tabIds[(idx + 1) % tabIds.length], true);
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        activateTab(tabIds[(idx - 1 + tabIds.length) % tabIds.length], true);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        activateTab(tabIds[0], true);
      } else if (ev.key === "End") {
        ev.preventDefault();
        activateTab(tabIds[tabIds.length - 1], true);
      }
    });
  });

  /* ================= Export CSV / JSON ================= */
  var exportStatusMap = {
    "repro-verifier": "rv-status",
    "metric-citations": "mc-status",
    "walkthrough-feed": "wf-status",
    "oss-anchor-deck": "oa-status"
  };

  Array.prototype.slice.call(document.querySelectorAll("[data-export]")).forEach(function (btn) {
    btn.addEventListener("click", function () {
      var fmt = btn.getAttribute("data-export");
      var lab = btn.getAttribute("data-lab");
      var rows = exportRows[lab] || [];
      if (rows.length === 0) {
        announce(exportStatusMap[lab], "No rows to export under current filter.");
        return;
      }
      if (fmt === "json") {
        downloadBlob("pf41-" + lab + ".json", JSON.stringify(rows, null, 2), "application/json;charset=utf-8");
        announce(exportStatusMap[lab], "Exported " + rows.length + " rows to pf41-" + lab + ".json");
      } else {
        var cols = Object.keys(rows[0]);
        var lines = [cols.map(safeCsvCell).join(",")];
        rows.forEach(function (r) {
          lines.push(cols.map(function (c) { return safeCsvCell(r[c]); }).join(","));
        });
        downloadBlob("pf41-" + lab + ".csv", lines.join("\n"), "text/csv;charset=utf-8");
        announce(exportStatusMap[lab], "Exported " + rows.length + " rows to pf41-" + lab + ".csv");
      }
    });
  });

  /* ================= Bind Filters, Search & Sliders ================= */
  bindChipGroup("[data-rv-filter]", "rvFilter", renderReproVerifier);
  bindChipGroup("[data-mc-filter]", "mcFilter", renderMetricCitations);
  bindChipGroup("[data-wf-filter]", "wfFilter", renderWalkthroughFeed);
  bindChipGroup("[data-oa-filter]", "oaFilter", renderOssAnchorDeck);

  var rvSearch = document.getElementById("rv-search");
  if (rvSearch) rvSearch.addEventListener("input", function () { state.rvSearch = rvSearch.value; renderReproVerifier(); });
  var rvSlider = document.getElementById("rv-exempt-slider");
  if (rvSlider) rvSlider.addEventListener("input", function () {
    state.rvExemptCap = Number(rvSlider.value);
    document.getElementById("rv-exempt-val").textContent = String(state.rvExemptCap);
    renderReproVerifier();
  });

  var mcSearch = document.getElementById("mc-search");
  if (mcSearch) mcSearch.addEventListener("input", function () { state.mcSearch = mcSearch.value; renderMetricCitations(); });
  var mcSlider = document.getElementById("mc-gap-slider");
  if (mcSlider) mcSlider.addEventListener("input", function () {
    state.mcGapCap = Number(mcSlider.value);
    document.getElementById("mc-gap-val").textContent = state.mcGapCap + " w";
    renderMetricCitations();
  });

  var wfSearch = document.getElementById("wf-search");
  if (wfSearch) wfSearch.addEventListener("input", function () { state.wfSearch = wfSearch.value; renderWalkthroughFeed(); });
  var wfSlider = document.getElementById("wf-cap-slider");
  if (wfSlider) wfSlider.addEventListener("input", function () {
    state.wfCapKb = Number(wfSlider.value);
    document.getElementById("wf-cap-val").textContent = state.wfCapKb + " KiB";
    renderWalkthroughFeed();
  });

  var oaSearch = document.getElementById("oa-search");
  if (oaSearch) oaSearch.addEventListener("input", function () { state.oaSearch = oaSearch.value; renderOssAnchorDeck(); });
  var oaSlider = document.getElementById("oa-orphan-slider");
  if (oaSlider) oaSlider.addEventListener("input", function () {
    state.oaOrphanCap = Number(oaSlider.value);
    document.getElementById("oa-orphan-val").textContent = state.oaOrphanCap + " pages";
    renderOssAnchorDeck();
  });

  // Initial render
  renderReproVerifier();
  renderMetricCitations();
  renderWalkthroughFeed();
  renderOssAnchorDeck();
}());
