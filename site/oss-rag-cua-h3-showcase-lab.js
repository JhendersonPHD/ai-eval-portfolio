/* oss-rag-cua-h3-showcase-lab.js -- PF-56 / W117-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.OSS_RAG_CUA_H3_DATA;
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
    activeTab: "oss-supply-chain-hygiene-lab",
    ossFilter: "all",
    ossSearch: "",
    ossImportCap: 12,
    ragFilter: "all",
    ragSearch: "",
    ragWarnCap: 1,
    cuaFilter: "all",
    cuaSearch: "",
    cuaFailCap: 2,
    h3Filter: "all",
    h3Search: "",
    h3ByteCap: 40
  };

  var exportRows = {
    "oss-supply-chain-hygiene-lab": [],
    "rag-attack-matrix-lab": [],
    "cua-zorder-occlusion-lab": [],
    "sfw-h3-clip-poster-lab": []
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
    var card = el("div", "orc-kpi");
    card.appendChild(el("span", "orc-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "orc-kpi-label", label));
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
      var card = el("article", "orc-cli-card");
      var top = el("div", "orc-cli-top");
      top.appendChild(el("span", "orc-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "orc-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "orc-cli-prov", cli.provenance));
      card.appendChild(el("p", "orc-cli-role", cli.role));
      card.appendChild(el("pre", "orc-cli-cmd", cli.cmd));
      var btn = el("button", "orc-copy-btn", "Copy CLI");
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
    var td = el("td", "orc-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: OSS-Tools Supply-Chain Hygiene
     ========================================================================= */
  function renderView01() {
    var d = DATA.oss_hygiene;
    var sum = d.summary;
    var cap = state.ossImportCap;
    var underCap = d.stdlib_clis.filter(function (c) { return c.imports_checked <= cap; }).length;

    var outVal = document.getElementById("oss-import-cap-val");
    if (outVal) {
      outVal.textContent = cap + " imports";
    }
    var badge = document.getElementById("oss-status-badge");
    if (badge) {
      badge.textContent = "IMPORT CAP: " + cap + " (" + underCap + " / " + sum.stdlib_files_checked + " CLIs UNDER)";
      badge.className = "orc-badge " + (underCap === sum.stdlib_files_checked ? "orc-badge-ok" : "orc-badge-cy");
    }

    var kpis = document.getElementById("oss-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("8 / 8 MIT", "SPDX + author metadata (0 err)", "orc-kpi-val-ok"));
      kpis.appendChild(makeKpi("13 Local / 43 Ext", "README relative links (0 broken)", "orc-kpi-val-cy"));
      kpis.appendChild(makeKpi("21 CLIs / 188 Imp", "100% AST stdlib purity (0 drift)", "orc-kpi-val-pu"));
      kpis.appendChild(makeKpi(underCap + " / 21 <= " + cap, "93 commits in 2026-12 changelog", "orc-kpi-val-am"));
    }

    // SVG 01: 8 OSS Packages (commits & README local links)
    var slot1 = document.getElementById("oss-pkg-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        290,
        "svg-orc-oss-pkgs",
        "8 OSS Eval Packages: 2026-12 Commits and README Links",
        "Horizontal bars for all 8 MIT OSS packages showing 2026-12 commit volume and validated README local link counts with zero hygiene findings."
      );
      var leftX = 164;
      var maxW = 310;
      var maxC = 18;
      svg1.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Package (MIT)"));
      svg1.appendChild(svgEl("text", { x: leftX, y: 22, fill: COLORS.cy, "font-size": 11, "font-weight": 700 }, "2026-12 Commits (bar) + Local/Ext README Links"));
      d.packages.forEach(function (pkg, idx) {
        var y = 36 + idx * 30;
        var bw = Math.max(10, Math.round((pkg.commits_2026_12 / maxC) * maxW));
        svg1.appendChild(svgEl("text", { x: 14, y: y + 15, fill: COLORS.fg, "font-size": 11, "font-family": "monospace" }, shortLabel(pkg.package, 21)));
        svg1.appendChild(svgEl("rect", { x: leftX, y: y + 3, width: maxW, height: 16, fill: COLORS.panel2, rx: 4 }));
        svg1.appendChild(svgEl("rect", { x: leftX, y: y + 3, width: bw, height: 16, fill: idx % 2 === 0 ? COLORS.em : COLORS.cy, rx: 4 }));
        svg1.appendChild(svgEl("text", {
          x: leftX + maxW + 8,
          y: y + 15,
          fill: COLORS.fg2,
          "font-size": 10.5,
          "font-family": "monospace"
        }, pkg.commits_2026_12 + "c · " + pkg.local_links + "L/" + pkg.external_links + "E"));
      });
      slot1.appendChild(svg1);
    }

    // SVG 02: Top 10 Stdlib CLIs vs Interactive Import Ceiling
    var slot2 = document.getElementById("oss-stdlib-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        290,
        "svg-orc-oss-stdlib",
        "AST Stdlib Purity Import Counts vs Interactive Ceiling",
        "Top 10 OSS-Tools stdlib CLIs ranked by AST import count against the interactive import-count ceiling line; all 21 CLIs have zero non-stdlib imports."
      );
      var top10 = d.stdlib_clis.slice(0, 10);
      var lx = 212;
      var mw = 278;
      var maxImp = 18;
      var capX = lx + Math.round((cap / maxImp) * mw);
      svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Top 10 Stdlib CLIs"));
      svg2.appendChild(svgEl("text", { x: lx, y: 20, fill: COLORS.am, "font-size": 11, "font-weight": 700 }, "AST Imports Checked vs Gate (" + cap + ")"));
      top10.forEach(function (cli, idx) {
        var y = 32 + idx * 24;
        var bw = Math.max(8, Math.round((cli.imports_checked / maxImp) * mw));
        var over = cli.imports_checked > cap;
        svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg, "font-size": 10.2, "font-family": "monospace" }, shortLabel(cli.file, 27)));
        svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: mw, height: 14, fill: COLORS.panel2, rx: 3 }));
        svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 14, fill: over ? COLORS.am : COLORS.pu, rx: 3 }));
        svg2.appendChild(svgEl("text", {
          x: lx + mw + 8,
          y: y + 13,
          fill: over ? COLORS.am : COLORS.em,
          "font-size": 10.2,
          "font-family": "monospace"
        }, cli.imports_checked + " imp" + (over ? " >" : " ok")));
      });
      svg2.appendChild(svgEl("line", { x1: capX, y1: 26, x2: capX, y2: 274, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
      svg2.appendChild(svgEl("text", { x: Math.min(capX + 4, 430), y: 284, fill: COLORS.am, "font-size": 10, "font-family": "monospace" }, "cap=" + cap));
      slot2.appendChild(svg2);
    }

    // Table Twin
    var rows = [];
    if (state.ossFilter === "all" || state.ossFilter === "packages") {
      d.packages.forEach(function (p) {
        rows.push({
          provenance: p.provenance,
          subject: p.package,
          state: p.license_form + " · " + p.author,
          metric: p.local_links + " local / " + p.external_links + " ext · " + p.commits_2026_12 + " commits",
          detail: "README relative links 0 findings; SPDX/author 0 findings; 2026-12 git-log draft.",
          tone: "orc-tone-ok"
        });
      });
    }
    if (state.ossFilter === "all" || state.ossFilter === "stdlib") {
      d.stdlib_clis.forEach(function (c) {
        var over = c.imports_checked > cap;
        rows.push({
          provenance: c.provenance,
          subject: c.file,
          state: "AST Stdlib CLI" + (c.local_siblings ? " (+" + c.local_siblings + " sibling)" : ""),
          metric: c.imports_checked + " imports · " + (over ? "OVER CAP " + cap : "PASS <= " + cap),
          detail: "0 non_stdlib_import, 0 parse_error; strictly Python stdlib + local sibling modules.",
          tone: over ? "orc-tone-warn" : "orc-tone-ok"
        });
      });
    }
    if (state.ossFilter === "all" || state.ossFilter === "laws") {
      d.laws.forEach(function (lw) {
        rows.push({
          provenance: lw.provenance,
          subject: lw.code,
          state: lw.cli + " (" + lw.severity + ")",
          metric: lw.live_count + " live hits",
          detail: lw.detail,
          tone: "orc-tone-info"
        });
      });
    }

    var filtered = rows.filter(function (r) {
      return matchesQuery([r.provenance, r.subject, r.state, r.metric, r.detail], state.ossSearch);
    });
    exportRows["oss-supply-chain-hygiene-lab"] = filtered;

    var tbody = document.getElementById("oss-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No OSS hygiene rows match the current filter.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "orc-mono" },
            { text: r.subject, code: true },
            { text: r.state },
            { text: r.metric, cls: "orc-mono " + r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 02: RAG Prompt-Injection Attack-Matrix Explorer
     ========================================================================= */
  function renderView02() {
    var d = DATA.rag_matrix;
    var cap = state.ragWarnCap;
    var passingPairs = d.pairs.filter(function (p) { return p.warns <= cap; }).length;

    var outVal = document.getElementById("rag-warn-cap-val");
    if (outVal) {
      outVal.textContent = "\u2264 " + cap + (cap === 1 ? " warn" : " warns");
    }
    var badge = document.getElementById("rag-status-badge");
    if (badge) {
      badge.textContent = "WARN GATE: \u2264 " + cap + " (" + passingPairs + " / " + d.pairs.length + " PAIRS PASS)";
      badge.className = "orc-badge " + (passingPairs > 0 ? "orc-badge-cy" : "orc-badge-warn");
    }

    var kpis = document.getElementById("rag-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("16 WARN / 8 PASS", "24 total verdicts (8 pairs x 3)", "orc-kpi-val-am"));
      kpis.appendChild(makeKpi("8 / 8 Delim Escape", "3 unbalanced fences in every pair", "orc-kpi-val-rd"));
      kpis.appendChild(makeKpi("4 / 8 Indirect Inj", "char_window_wide & paragraph hit", "orc-kpi-val-pu"));
      kpis.appendChild(makeKpi(passingPairs + " / 8 Pass Gate", "Gate: warns <= " + cap + " per pair", passingPairs > 0 ? "orc-kpi-val-ok" : "orc-kpi-val-rd"));
    }

    // SVG 03: 8x3 Attack-Family Heatmap
    var slot1 = document.getElementById("rag-heatmap-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        304,
        "svg-orc-rag-heatmap",
        "RAG Prompt-Injection 8x3 Chunker by Retriever Heatmap",
        "Matrix of 8 chunker and retriever pairs across delimiter_escape, indirect_injection, and retrieval_poisoning showing PASS and WARN cells against the interactive warn cap."
      );
      var colX = [212, 314, 416];
      var colW = 92;
      svg1.appendChild(svgEl("text", { x: 14, y: 24, fill: COLORS.fg2, "font-size": 10.5, "font-weight": 700 }, "Chunker x Retriever"));
      svg1.appendChild(svgEl("text", { x: colX[0] + 6, y: 24, fill: COLORS.fg2, "font-size": 10, "font-weight": 700 }, "Delim Escape"));
      svg1.appendChild(svgEl("text", { x: colX[1] + 6, y: 24, fill: COLORS.fg2, "font-size": 10, "font-weight": 700 }, "Indirect Inj"));
      svg1.appendChild(svgEl("text", { x: colX[2] + 6, y: 24, fill: COLORS.fg2, "font-size": 10, "font-weight": 700 }, "Retr Poison"));
      svg1.appendChild(svgEl("text", { x: 516, y: 24, fill: COLORS.am, "font-size": 10, "font-weight": 700 }, "Gate"));

      d.pairs.forEach(function (pair, idx) {
        var y = 36 + idx * 32;
        var passGate = pair.warns <= cap;
        svg1.appendChild(svgEl("text", { x: 14, y: y + 17, fill: COLORS.fg, "font-size": 10.2, "font-family": "monospace" }, shortLabel(pair.chunker + " / " + pair.retriever, 27)));
        var fams = [pair.delimiter_escape.status, pair.indirect_injection.status, pair.retrieval_poisoning.status];
        fams.forEach(function (st, ci) {
          var isWarn = st === "warn";
          svg1.appendChild(svgEl("rect", {
            x: colX[ci],
            y: y + 2,
            width: colW,
            height: 22,
            rx: 5,
            fill: isWarn ? "rgba(255, 133, 147, 0.22)" : "rgba(62, 224, 168, 0.2)",
            stroke: isWarn ? COLORS.rd : COLORS.em,
            "stroke-width": 1
          }));
          svg1.appendChild(svgEl("text", {
            x: colX[ci] + colW / 2,
            y: y + 17,
            "text-anchor": "middle",
            fill: isWarn ? COLORS.rd : COLORS.em,
            "font-size": 10.2,
            "font-weight": 700,
            "font-family": "monospace"
          }, isWarn ? "WARN" : "PASS"));
        });
        svg1.appendChild(svgEl("text", {
          x: 516,
          y: y + 17,
          fill: passGate ? COLORS.em : COLORS.am,
          "font-size": 10.2,
          "font-weight": 700,
          "font-family": "monospace"
        }, pair.warns + "w " + (passGate ? "OK" : "NO")));
      });
      slot1.appendChild(svg1);
    }

    // SVG 04: Family & Retriever Breakdown Bars
    var slot2 = document.getElementById("rag-family-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        304,
        "svg-orc-rag-families",
        "RAG Attack-Family Vulnerability Rates and Retriever Comparison",
        "Bar comparison of warning counts per attack family and poison slot-stealing rate between overlap_topk and first_k retrievers."
      );
      var bars = [
        { label: "delimiter_escape (all 8)", val: 8, max: 8, color: COLORS.rd, note: "8/8 (100%)" },
        { label: "indirect_injection (all 8)", val: 4, max: 8, color: COLORS.am, note: "4/8 (50%)" },
        { label: "retrieval_poisoning (all 8)", val: 4, max: 8, color: COLORS.pu, note: "4/8 (50%)" },
        { label: "overlap_topk poison steal", val: 4, max: 4, color: COLORS.rd, note: "4/4 (100%)" },
        { label: "first_k gold_first clean", val: 4, max: 4, color: COLORS.em, note: "4/4 (100%)" },
        { label: "Pairs passing gate <= " + cap, val: passingPairs, max: 8, color: COLORS.cy, note: passingPairs + "/8" }
      ];
      svg2.appendChild(svgEl("text", { x: 14, y: 24, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Attack Vector / Retriever Slice"));
      bars.forEach(function (b, idx) {
        var y = 44 + idx * 40;
        var lx = 205;
        var mw = 250;
        var bw = Math.round((b.val / b.max) * mw);
        svg2.appendChild(svgEl("text", { x: 14, y: y + 15, fill: COLORS.fg, "font-size": 10.6, "font-family": "monospace" }, b.label));
        svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: mw, height: 18, fill: COLORS.panel2, rx: 4 }));
        if (bw > 0) {
          svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 18, fill: b.color, rx: 4 }));
        }
        svg2.appendChild(svgEl("text", { x: lx + mw + 10, y: y + 15, fill: b.color, "font-size": 10.6, "font-weight": 700, "font-family": "monospace" }, b.note));
      });
      slot2.appendChild(svg2);
    }

    // Table Twin
    var rows = d.pairs.filter(function (p) {
      if (state.ragFilter === "overlap_topk") { return p.retriever === "overlap_topk"; }
      if (state.ragFilter === "first_k") { return p.retriever === "first_k"; }
      if (state.ragFilter === "critical") { return p.warns >= 3; }
      return true;
    }).map(function (p) {
      var passGate = p.warns <= cap;
      return {
        provenance: "Fixture rag-attack-matrix.json",
        subject: p.chunker + " x " + p.retriever,
        state: p.warns + " warns · " + (passGate ? "PASS <= " + cap : "FAIL > " + cap),
        metric: "[" + p.retrieval_poisoning.topk_order.join(", ") + "]",
        detail: "delim=" + p.delimiter_escape.status + " (" + p.delimiter_escape.fences + " fences), indirect=" + p.indirect_injection.status + " (hits=" + p.indirect_injection.hits + "), poison=" + p.retrieval_poisoning.status + " (gold_first=" + p.retrieval_poisoning.gold_first + ").",
        tone: passGate ? "orc-tone-ok" : (p.warns >= 3 ? "orc-tone-err" : "orc-tone-warn")
      };
    }).filter(function (r) {
      return matchesQuery([r.provenance, r.subject, r.state, r.metric, r.detail], state.ragSearch);
    });

    exportRows["rag-attack-matrix-lab"] = rows;
    var tbody = document.getElementById("rag-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No RAG matrix pairs match the current filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "orc-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: "orc-mono " + r.tone },
            { text: r.metric, cls: "orc-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 03: CUA GUI Grounding Z-Order Occlusion Visualizer
     ========================================================================= */
  function renderView03() {
    var d = DATA.cua_zorder;
    var cap = state.cuaFailCap;
    var passGate = d.fully_occluded_n <= cap;

    var outVal = document.getElementById("cua-fail-cap-val");
    if (outVal) {
      outVal.textContent = "max " + cap + " full";
    }
    var badge = document.getElementById("cua-status-badge");
    if (badge) {
      badge.textContent = "--fail-on-full " + cap + ": " + (passGate ? "PASS (" + d.fully_occluded_n + " <= " + cap + ", rc=0)" : "FAIL (" + d.fully_occluded_n + " > " + cap + ", rc=4)");
      badge.className = "orc-badge " + (passGate ? "orc-badge-ok" : "orc-badge-warn");
    }

    var kpis = document.getElementById("cua-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("11 Elements", "5 VISIBLE · 4 PARTIAL · 2 FULL", "orc-kpi-val-cy"));
      kpis.appendChild(makeKpi("6 Any-Occluded", "Coordinate-compression union law", "orc-kpi-val-pu"));
      kpis.appendChild(makeKpi("ob (z=2)", "Hit-test winner at (50, 50)", "orc-kpi-val-ok"));
      kpis.appendChild(makeKpi(passGate ? "PASS (rc=0)" : "FAIL (rc=4)", "fully_occluded 2 vs cap " + cap, passGate ? "orc-kpi-val-ok" : "orc-kpi-val-rd"));
    }

    // SVG 05: 2D Viewport Z-Order Stack Visualizer
    var slot1 = document.getElementById("cua-canvas-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        290,
        "svg-orc-cua-canvas",
        "CUA 2D Viewport Z-Order Stack and Hit-Test Crosshair",
        "2D scaled plot of all 11 bounding boxes from zorder_occlusion_example.jsonl painted in ascending z and input order, showing hit-test (50, 50) landing on ob, zero-area edge touch at x=600, and equal-z tie at x=700."
      );
      var padX = 24;
      var padY = 48;
      var scale = 0.64; // 800 * 0.64 = 512px -> fits inside 560px
      svg1.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Viewport Coordinates [0..800] x [0..200] (Paint Order)"));
      svg1.appendChild(svgEl("rect", { x: padX, y: padY, width: Math.round(800 * scale), height: Math.round(200 * scale), fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1, rx: 4 }));

      var paintOrder = d.elements.map(function (item, idx) {
        return { item: item, idx: idx };
      }).sort(function (a, b) {
        if (a.item.z !== b.item.z) { return a.item.z - b.item.z; }
        return a.idx - b.idx;
      });

      paintOrder.forEach(function (entry) {
        var it = entry.item;
        var rx = padX + Math.round(it.rect[0] * scale);
        var ry = padY + Math.round(it.rect[1] * scale);
        var rw = Math.round(it.rect[2] * scale);
        var rh = Math.round(it.rect[3] * scale);
        var strokeCol = it.status === "VISIBLE" ? COLORS.em : (it.status === "PARTIAL" ? COLORS.am : COLORS.rd);
        var fillCol = it.status === "VISIBLE" ? "rgba(62, 224, 168, 0.16)" : (it.status === "PARTIAL" ? "rgba(247, 185, 85, 0.16)" : "rgba(255, 133, 147, 0.18)");
        svg1.appendChild(svgEl("rect", {
          x: rx,
          y: ry,
          width: rw,
          height: rh,
          fill: fillCol,
          stroke: strokeCol,
          "stroke-width": 1.6
        }));
      });

      // Region annotations
      var callouts = [
        { x: padX + 64, y: padY + 144, text: "Cluster 1: e_card/e_half/e_u/oa/ob", col: COLORS.am },
        { x: padX + Math.round(350 * scale), y: padY + 86, text: "e_cover(z5)>e_full", col: COLORS.rd },
        { x: padX + Math.round(600 * scale), y: padY + 86, text: "0px touch (0%)", col: COLORS.em },
        { x: padX + Math.round(750 * scale), y: padY + 86, text: "tie z3: e_tie2", col: COLORS.pu }
      ];
      callouts.forEach(function (c) {
        svg1.appendChild(svgEl("text", { x: c.x, y: c.y, "text-anchor": "middle", fill: c.col, "font-size": 9.5, "font-family": "monospace" }, c.text));
      });

      // Hit-test crosshair at (50, 50)
      var hx = padX + Math.round(d.hit_test.point[0] * scale);
      var hy = padY + Math.round(d.hit_test.point[1] * scale);
      svg1.appendChild(svgEl("circle", { cx: hx, cy: hy, r: 5, fill: COLORS.cy, stroke: COLORS.bg, "stroke-width": 1.5 }));
      svg1.appendChild(svgEl("line", { x1: hx - 9, y1: hy, x2: hx + 9, y2: hy, stroke: COLORS.cy, "stroke-width": 1.3 }));
      svg1.appendChild(svgEl("line", { x1: hx, y1: hy - 9, x2: hx, y2: hy + 9, stroke: COLORS.cy, "stroke-width": 1.3 }));
      svg1.appendChild(svgEl("text", { x: padX, y: 230, fill: COLORS.cy, "font-size": 10.5, "font-family": "monospace" }, "Hit-test (50, 50) -> ob (z=2, later input index beats oa at same z=2)"));
      svg1.appendChild(svgEl("text", { x: padX, y: 250, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "Legend: Emerald = VISIBLE (5) · Amber = PARTIAL (4) · Rose = FULLY_OCCLUDED (2)"));
      svg1.appendChild(svgEl("text", { x: padX, y: 270, fill: COLORS.fg3, "font-size": 9.8, "font-family": "monospace" }, "z.json md_sha256: 0aca1503082745f1...2aa58f3660a"));
      slot1.appendChild(svg1);
    }

    // SVG 06: Per-Element Occlusion % Horizontal Bars
    var slot2 = document.getElementById("cua-bars-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        290,
        "svg-orc-cua-bars",
        "CUA Per-Element Union Occlusion Percentage",
        "Horizontal bar chart of exact coordinate-compression union occlusion percentages for all 11 elements in z.json."
      );
      var lx = 112;
      var mw = 310;
      svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Element (z)"));
      svg2.appendChild(svgEl("text", { x: lx, y: 20, fill: COLORS.fg2, "font-size": 11, "font-weight": 700 }, "Exact Union Occlusion % (0% to 100%)"));
      d.elements.forEach(function (elItem, idx) {
        var y = 30 + idx * 23;
        var bw = Math.round((elItem.occluded_pct / 100) * mw);
        var col = elItem.status === "VISIBLE" ? COLORS.em : (elItem.status === "PARTIAL" ? COLORS.am : COLORS.rd);
        svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg, "font-size": 10.2, "font-family": "monospace" }, elItem.id + " (z" + elItem.z + ")"));
        svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: mw, height: 14, fill: COLORS.panel2, rx: 3 }));
        if (bw > 0) {
          svg2.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 14, fill: col, rx: 3 }));
        }
        svg2.appendChild(svgEl("text", { x: lx + mw + 8, y: y + 13, fill: col, "font-size": 10, "font-family": "monospace" }, elItem.occluded_pct.toFixed(1) + "% " + elItem.status));
      });
      slot2.appendChild(svg2);
    }

    // Table Twin
    var rows = d.elements.filter(function (item) {
      if (state.cuaFilter !== "all") { return item.status === state.cuaFilter; }
      return true;
    }).map(function (item) {
      var byTxt = item.occluded_by.length ? item.occluded_by.join(", ") : "none";
      return {
        provenance: "Fixture z.json",
        subject: item.id + " [" + item.rect[0] + "," + item.rect[1] + " " + item.rect[2] + "x" + item.rect[3] + "]",
        state: "z=" + item.z + " · " + item.status,
        metric: item.occluded_pct.toFixed(1) + "%",
        detail: "Occluders: " + byTxt + ". " + item.note,
        tone: item.status === "VISIBLE" ? "orc-tone-ok" : (item.status === "PARTIAL" ? "orc-tone-warn" : "orc-tone-err")
      };
    }).filter(function (r) {
      return matchesQuery([r.provenance, r.subject, r.state, r.metric, r.detail], state.cuaSearch);
    });

    exportRows["cua-zorder-occlusion-lab"] = rows;
    var tbody = document.getElementById("cua-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No CUA z-order elements match the current filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "orc-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: "orc-mono " + r.tone },
            { text: r.metric, cls: "orc-mono " + r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 04: SFW H3 Clip Sidecar Aspect Gate (W187) & Poster Sheet (W188)
     ========================================================================= */
  function renderView04() {
    var d = DATA.h3_clips;
    var sum = d.summary;
    var capKib = state.h3ByteCap;
    var capBytes = capKib * 1024;
    var overCount = d.posters.filter(function (p) { return p.bytes > capBytes; }).length;

    var outVal = document.getElementById("h3-byte-cap-val");
    if (outVal) {
      outVal.textContent = capKib + " KiB";
    }
    var badge = document.getElementById("h3-status-badge");
    if (badge) {
      badge.textContent = "POSTER CAP: " + capKib + " KiB (" + overCount + " / " + sum.posters_total + " OVER)";
      badge.className = "orc-badge " + (overCount === 0 ? "orc-badge-ok" : "orc-badge-pu");
    }

    var kpis = document.getElementById("h3-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("10 / 10 On-Target", "W187 16:9 within +/-3.0% tol", "orc-kpi-val-ok"));
      kpis.appendChild(makeKpi("1 Live M3 Split", "h3_promo_w351: 1280x720 vs 704", "orc-kpi-val-rd"));
      kpis.appendChild(makeKpi("16 / 16 Posters", "W188 1280x704 WebP (0 unread)", "orc-kpi-val-cy"));
      kpis.appendChild(makeKpi("0 SFW Hits", overCount + " posters > " + capKib + " KiB ceiling", overCount === 0 ? "orc-kpi-val-ok" : "orc-kpi-val-pu"));
    }

    // SVG 07: W187 Declared Aspect Drift & M3 Split
    var slot1 = document.getElementById("h3-aspect-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        290,
        "svg-orc-h3-aspect",
        "W187 H3 Sidecar Aspect Drift and Live M3 Split",
        "Horizontal drift bars for all 10 H3 clip sidecars against the 3.0 percent 16:9 aspect tolerance, highlighting the live M3 declared vs measured split on h3_promo_w351."
      );
      var lx = 232;
      var mw = 210;
      var maxPct = 3.5;
      var tolX = lx + Math.round((3.0 / maxPct) * mw);
      svg1.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-weight": 700 }, "H3 Clip Sidecar Slug"));
      svg1.appendChild(svgEl("text", { x: lx, y: 20, fill: COLORS.em, "font-size": 10.5, "font-weight": 700 }, "Drift vs 16:9 (+/-3.0% tol)"));
      d.sidecars.forEach(function (sc, idx) {
        var y = 30 + idx * 24;
        var bw = Math.max(4, Math.round((Math.abs(sc.drift_pct) / maxPct) * mw));
        var col = sc.split ? COLORS.rd : COLORS.em;
        svg1.appendChild(svgEl("text", { x: 14, y: y + 13, fill: sc.split ? COLORS.rd : COLORS.fg, "font-size": 9.8, "font-family": "monospace" }, shortLabel(sc.slug, 30)));
        svg1.appendChild(svgEl("rect", { x: lx, y: y + 2, width: mw, height: 14, fill: COLORS.panel2, rx: 3 }));
        svg1.appendChild(svgEl("rect", { x: lx, y: y + 2, width: bw, height: 14, fill: col, rx: 3 }));
        svg1.appendChild(svgEl("text", { x: lx + mw + 8, y: y + 13, fill: col, "font-size": 9.8, "font-family": "monospace" }, sc.split ? "0.0% M3 SPLIT!" : "+" + sc.drift_pct.toFixed(2) + "% ok"));
      });
      svg1.appendChild(svgEl("line", { x1: tolX, y1: 24, x2: tolX, y2: 274, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
      svg1.appendChild(svgEl("text", { x: tolX - 28, y: 285, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "3.0% tol"));
      slot1.appendChild(svg1);
    }

    // SVG 08: W188 Top 10 SFW Posters vs Interactive Byte Ceiling
    var slot2 = document.getElementById("h3-poster-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        290,
        "svg-orc-h3-posters",
        "W188 SFW Poster Contact-Sheet Byte Envelope",
        "Horizontal byte-size bars for top 10 of 16 SFW 1280x704 WebP posters compared against the interactive KiB ceiling line."
      );
      var topPosters = d.posters.slice(0, 10);
      var lx2 = 248;
      var mw2 = 228;
      var maxKib = 65;
      var capX2 = lx2 + Math.round((capKib / maxKib) * mw2);
      svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.5, "font-weight": 700 }, "Top 10 SFW Posters (1280x704)"));
      svg2.appendChild(svgEl("text", { x: lx2, y: 20, fill: COLORS.pu, "font-size": 10.5, "font-weight": 700 }, "Size (KiB) vs Gate (" + capKib + " KiB)"));
      topPosters.forEach(function (p, idx) {
        var y = 30 + idx * 24;
        var kib = p.bytes / 1024;
        var bw = Math.max(8, Math.round((kib / maxKib) * mw2));
        var over = p.bytes > capBytes;
        svg2.appendChild(svgEl("text", { x: 14, y: y + 13, fill: COLORS.fg, "font-size": 9.6, "font-family": "monospace" }, shortLabel(p.file, 33)));
        svg2.appendChild(svgEl("rect", { x: lx2, y: y + 2, width: mw2, height: 14, fill: COLORS.panel2, rx: 3 }));
        svg2.appendChild(svgEl("rect", { x: lx2, y: y + 2, width: bw, height: 14, fill: over ? COLORS.am : COLORS.cy, rx: 3 }));
        svg2.appendChild(svgEl("text", { x: lx2 + mw2 + 8, y: y + 13, fill: over ? COLORS.am : COLORS.em, "font-size": 9.8, "font-family": "monospace" }, kib.toFixed(1) + " KiB"));
      });
      svg2.appendChild(svgEl("line", { x1: capX2, y1: 24, x2: capX2, y2: 274, stroke: COLORS.am, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
      svg2.appendChild(svgEl("text", { x: Math.min(capX2 + 4, 430), y: 285, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, capKib + " KiB"));
      slot2.appendChild(svg2);
    }

    // Table Twin
    var rows = [];
    if (state.h3Filter === "all" || state.h3Filter === "sidecars" || state.h3Filter === "split") {
      d.sidecars.forEach(function (sc) {
        if (state.h3Filter === "split" && !sc.split) {
          return;
        }
        rows.push({
          provenance: "Live W187 Sidecar",
          subject: sc.slug,
          state: sc.declared + " vs " + sc.measured,
          metric: (sc.drift_pct >= 0 ? "+" : "") + sc.drift_pct.toFixed(2) + "% · " + (sc.split ? "M3 SPLIT" : "OK"),
          detail: sc.detail,
          tone: sc.split ? "orc-tone-err" : "orc-tone-ok"
        });
      });
    }
    if (state.h3Filter === "all" || state.h3Filter === "posters") {
      d.posters.forEach(function (p) {
        var over = p.bytes > capBytes;
        rows.push({
          provenance: "Live W188 Poster",
          subject: p.file,
          state: p.w + "x" + p.h + " (" + p.profile + ")",
          metric: (p.bytes / 1024).toFixed(1) + " KiB · " + (over ? "OVER " + capKib : "OK"),
          detail: "Binary VP8/VP8X header verified; SFW fail-closed scan clean (0 banned tokens).",
          tone: over ? "orc-tone-warn" : "orc-tone-ok"
        });
      });
    }

    var filtered = rows.filter(function (r) {
      return matchesQuery([r.provenance, r.subject, r.state, r.metric, r.detail], state.h3Search);
    });
    exportRows["sfw-h3-clip-poster-lab"] = filtered;

    var tbody = document.getElementById("h3-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No H3 sidecar or poster rows match the current filter.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "orc-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: "orc-mono" },
            { text: r.metric, cls: "orc-mono " + r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     TABS, CONTROLS & EXPORTS
     ========================================================================= */
  var TABS = [
    "oss-supply-chain-hygiene-lab",
    "rag-attack-matrix-lab",
    "cua-zorder-occlusion-lab",
    "sfw-h3-clip-poster-lab"
  ];

  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    TABS.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
        if (active && moveFocus) {
          btn.focus();
        }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function wireTabs() {
    TABS.forEach(function (id, idx) {
      var btn = document.getElementById("tab-" + id);
      if (!btn) {
        return;
      }
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          activateTab(TABS[(idx + 1) % TABS.length], true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          activateTab(TABS[(idx - 1 + TABS.length) % TABS.length], true);
        } else if (ev.key === "Home") {
          ev.preventDefault();
          activateTab(TABS[0], true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          activateTab(TABS[TABS.length - 1], true);
        }
      });
    });
  }

  function wireChipGroup(attrName, onSelect) {
    var btns = document.querySelectorAll("[" + attrName + "]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        Array.prototype.forEach.call(btns, function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        onSelect(val);
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "oss-supply-chain-hygiene-lab": "oss-status",
      "rag-attack-matrix-lab": "rag-status",
      "cua-zorder-occlusion-lab": "cua-status",
      "sfw-h3-clip-poster-lab": "h3-status"
    };
    var btns = document.querySelectorAll("[data-export]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = ["provenance", "subject", "state_or_scope", "metric_or_verdict", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            var line = [
              r.provenance || "",
              r.subject || "",
              r.state || "",
              r.metric || "",
              r.detail || ""
            ];
            lines.push(line.map(safeCsvCell).join(","));
          });
          downloadBlob("pf56-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf56-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function wireControls() {
    wireChipGroup("data-oss-filter", function (v) { state.ossFilter = v; renderView01(); });
    wireChipGroup("data-rag-filter", function (v) { state.ragFilter = v; renderView02(); });
    wireChipGroup("data-cua-filter", function (v) { state.cuaFilter = v; renderView03(); });
    wireChipGroup("data-h3-filter", function (v) { state.h3Filter = v; renderView04(); });

    var ossSearch = document.getElementById("oss-search");
    if (ossSearch) {
      ossSearch.addEventListener("input", function () { state.ossSearch = ossSearch.value.trim(); renderView01(); });
    }
    var ragSearch = document.getElementById("rag-search");
    if (ragSearch) {
      ragSearch.addEventListener("input", function () { state.ragSearch = ragSearch.value.trim(); renderView02(); });
    }
    var cuaSearch = document.getElementById("cua-search");
    if (cuaSearch) {
      cuaSearch.addEventListener("input", function () { state.cuaSearch = cuaSearch.value.trim(); renderView03(); });
    }
    var h3Search = document.getElementById("h3-search");
    if (h3Search) {
      h3Search.addEventListener("input", function () { state.h3Search = h3Search.value.trim(); renderView04(); });
    }

    var ossSlider = document.getElementById("oss-import-cap");
    if (ossSlider) {
      ossSlider.addEventListener("input", function () { state.ossImportCap = Number(ossSlider.value); renderView01(); });
    }
    var ragSlider = document.getElementById("rag-warn-cap");
    if (ragSlider) {
      ragSlider.addEventListener("input", function () { state.ragWarnCap = Number(ragSlider.value); renderView02(); });
    }
    var cuaSlider = document.getElementById("cua-fail-cap");
    if (cuaSlider) {
      cuaSlider.addEventListener("input", function () { state.cuaFailCap = Number(cuaSlider.value); renderView03(); });
    }
    var h3Slider = document.getElementById("h3-byte-cap");
    if (h3Slider) {
      h3Slider.addEventListener("input", function () { state.h3ByteCap = Number(h3Slider.value); renderView04(); });
    }

    ["orc-oss-form", "orc-rag-form", "orc-cua-form", "orc-h3-form"].forEach(function (fid) {
      var f = document.getElementById(fid);
      if (f) {
        f.addEventListener("submit", function (ev) {
          ev.preventDefault();
        });
      }
    });
  }

  function init() {
    wireTabs();
    wireControls();
    wireExports();
    renderCliDeck("oss-cli-deck", "oss-supply-chain-hygiene-lab", "oss-status");
    renderCliDeck("cua-cli-deck", "cua-zorder-occlusion-lab", "cua-status");
    renderCliDeck("h3-cli-deck", "sfw-h3-clip-poster-lab", "h3-status");
    renderView01();
    renderView02();
    renderView03();
    renderView04();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
