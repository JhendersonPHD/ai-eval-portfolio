/* benchmark-promptdiff-telemetry-lab.js -- PF-50 / W105-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.BENCHMARK_PROMPTDIFF_TELEMETRY_DATA;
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
    activeTab: "benchmark-balance-lab",
    bbFilter: "all",
    bbSearch: "",
    bbSkewCap: 2.0,
    pfFilter: "all",
    pfSearch: "",
    pfFlakyCap: 50,
    raFilter: "all",
    raSearch: "",
    raGate: 0.6,
    tcFilter: "all",
    tcSearch: "",
    tcSloMs: 4000
  };

  var exportRows = {
    "benchmark-balance-lab": [],
    "promptdiff-flakiness-lab": [],
    "rubric-agreement-lab": [],
    "telemetry-cua-resume-lab": []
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


  /* W939: singular/plural so counts read "1 prompt flagged", not "1 prompts". */
  function plural(n, word) {
    return word + (n === 1 ? "" : "s");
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
    var card = el("div", "bpt-kpi");
    card.appendChild(el("span", "bpt-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "bpt-kpi-label", label));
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
      var card = el("article", "bpt-cli-card");
      var top = el("div", "bpt-cli-top");
      top.appendChild(el("span", "bpt-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "bpt-cli-size", cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "bpt-cli-prov", cli.provenance));
      card.appendChild(el("p", "bpt-cli-role", cli.role));
      card.appendChild(el("pre", "bpt-cli-cmd", cli.cmd));
      var btn = el("button", "bpt-copy-btn", "Copy CLI");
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

  function matchesQuery(parts, q) {
    if (!q) {
      return true;
    }
    var needle = q.toLowerCase();
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  /* =========================================================================
     VIEW 01: OSS Benchmark Delta, Bars & Dataset-Balance Stacked Deck
     ========================================================================= */
  function evalBalanceFlag(cat, skewCap) {
    var ratio = cat.share / cat.basis;
    if (ratio > skewCap) {
      return { ratio: ratio, flag: "OVER" };
    }
    if (ratio < 1.0 / skewCap) {
      return { ratio: ratio, flag: "UNDER" };
    }
    return { ratio: ratio, flag: "OK" };
  }

  function renderView01() {
    var bb = DATA.benchmark_balance;
    var skewCap = state.bbSkewCap;
    var cats = bb.dataset_balance.categories;
    var warnCount = 0;
    cats.forEach(function (c) {
      if (evalBalanceFlag(c, skewCap).flag !== "OK") {
        warnCount += 1;
      }
    });

    var valEl = document.getElementById("bb-skew-val");
    if (valEl) {
      valEl.textContent = skewCap.toFixed(1) + "x uniform";
    }
    var badge = document.getElementById("bb-status-badge");
    if (badge) {
      badge.textContent = "SKEW CAP: " + skewCap.toFixed(1) + "x (" + warnCount + " WARN)";
      badge.className = "bpt-badge " + (warnCount > 2 ? "bpt-badge--warn" : "bpt-badge--ok");
    }

    var kpis = document.getElementById("bb-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("9 runs / 3 suites", "benchmark_bars_svg synthetic runs", "bpt-kpi-val--ok"));
    kpis.appendChild(makeKpi("63 vs 60 (+21)", "OSS judge-drift vs rag-fuzz", "bpt-kpi-val--cy"));
    kpis.appendChild(makeKpi("2.88 / 6 (47.9%)", "Effective categories (N=800)", "bpt-kpi-val--am"));
    kpis.appendChild(makeKpi(warnCount + " / 6 flagged", "Categories outside " + skewCap.toFixed(1) + "x skew band", warnCount > 2 ? "bpt-kpi-val--rd" : "bpt-kpi-val--ok"));

    // SVG 1: Grouped Multi-Model Pass-Rate Horizontal Bars + Delta Callouts
    var barsSlot = document.getElementById("bb-bars-svg");
    clearNode(barsSlot);
    var w1 = 560;
    var h1 = 310;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-bb-bars",
      "Multi-model benchmark pass rates and v1 to v2 delta badges",
      "Horizontal pass-rate bars across GSM8K, HumanEval, and Long-context needle (9 synthetic runs) plus 4 v1-to-v2 delta badges."
    );
    var bx0 = 165;
    var bw = 295;
    var y = 26;
    bb.model_bars.forEach(function (row, idx) {
      var barW = Math.round((row.pass_rate / 100.0) * bw);
      var fill = row.best ? COLORS.em : COLORS.cy;
      var label = shortLabel(row.benchmark.split(" ")[0] + " / " + row.model, 24);
      svg1.appendChild(svgEl("text", { x: 10, y: y + 12, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, label));
      svg1.appendChild(svgEl("rect", { x: bx0, y: y, width: bw, height: 15, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: bx0, y: y, width: barW, height: 15, fill: fill, rx: 3 }));
      var tag = row.pass_rate.toFixed(1) + "%" + (row.best ? " BEST" : "");
      svg1.appendChild(svgEl("text", { x: bx0 + bw + 8, y: y + 12, fill: row.best ? COLORS.em : COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, tag));
      y += idx === 2 || idx === 5 ? 28 : 22;
    });
    // Delta badge strip along bottom
    var dy = 262;
    svg1.appendChild(svgEl("line", { x1: 10, y1: dy - 10, x2: w1 - 10, y2: dy - 10, stroke: COLORS.grid, "stroke-width": 1 }));
    bb.delta_badges.forEach(function (d, i) {
      var x0 = 10 + i * 136;
      var col = d.direction === "improvement" ? COLORS.em : d.direction === "regression" ? COLORS.rd : COLORS.fg3;
      svg1.appendChild(svgEl("rect", { x: x0, y: dy, width: 130, height: 36, fill: COLORS.panel2, stroke: col, "stroke-width": 1, rx: 6 }));
      svg1.appendChild(svgEl("text", { x: x0 + 8, y: dy + 14, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, shortLabel(d.name, 16)));
      var arrow = d.delta_pct > 0 ? "+" + d.delta_pct.toFixed(1) + "%" : d.delta_pct < 0 ? d.delta_pct.toFixed(1) + "%" : "0.0% TIE";
      svg1.appendChild(svgEl("text", { x: x0 + 8, y: dy + 29, fill: col, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, arrow + " " + d.direction.slice(0, 4).toUpperCase()));
    });
    barsSlot.appendChild(svg1);

    // SVG 2: 100% Stacked Dataset-Balance Bar + Skew Meter
    var balSlot = document.getElementById("bb-balance-svg");
    clearNode(balSlot);
    var w2 = 560;
    var h2 = 310;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-bb-balance",
      "100 percent stacked dataset balance bar and per-category skew ratios",
      "Stacked composition of 800 synthetic evaluation items across 6 task categories with per-category OVER, OK, and UNDER skew status against the interactive threshold."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 24, fill: COLORS.fg, "font-size": 11.5, "font-weight": "700", "font-family": "monospace" }, "N = 800 items · 100% Task-Category Composition"));
    var sx = 14;
    var sw = w2 - 28;
    var curX = sx;
    cats.forEach(function (c) {
      var segW = Math.max(8, Math.round(c.share * sw));
      var fill = COLORS[c.color] || COLORS.cy;
      svg2.appendChild(svgEl("rect", { x: curX, y: 36, width: segW, height: 30, fill: fill, stroke: COLORS.bg, "stroke-width": 1 }));
      if (segW >= 46) {
        svg2.appendChild(svgEl("text", { x: curX + 6, y: 55, fill: COLORS.bg, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, (c.share * 100).toFixed(1) + "%"));
      }
      curX += segW;
    });

    // Per-category skew ratio bars
    var ry = 92;
    var rx0 = 155;
    var rw = 260;
    var maxRatio = 3.5;
    var capX = rx0 + Math.round((skewCap / maxRatio) * rw);
    svg2.appendChild(svgEl("line", { x1: capX, y1: 82, x2: capX, y2: 278, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: Math.min(capX + 4, w2 - 90), y: 80, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "Cap " + skewCap.toFixed(1) + "x"));

    cats.forEach(function (c) {
      var res = evalBalanceFlag(c, skewCap);
      var barW = Math.max(6, Math.round((Math.min(res.ratio, maxRatio) / maxRatio) * rw));
      var tone = res.flag === "OK" ? COLORS.em : res.flag === "OVER" ? COLORS.rd : COLORS.am;
      svg2.appendChild(svgEl("text", { x: 14, y: ry + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, shortLabel(c.name, 18)));
      svg2.appendChild(svgEl("rect", { x: rx0, y: ry, width: rw, height: 18, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: rx0, y: ry, width: barW, height: 18, fill: tone, rx: 3 }));
      svg2.appendChild(svgEl("text", { x: rx0 + rw + 10, y: ry + 13, fill: tone, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, res.ratio.toFixed(2) + "x " + res.flag + " (" + c.count + ")"));
      ry += 31;
    });
    svg2.appendChild(svgEl("text", { x: 14, y: 296, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Basis: uniform 16.7% (safety-refusal uses explicit 20.0% target_share)"));
    balSlot.appendChild(svg2);

    // Table twin
    var tbody = document.getElementById("bb-tbody");
    clearNode(tbody);
    var rows = bb.records.filter(function (r) {
      if (state.bbFilter !== "all" && r.group !== state.bbFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.item, r.metric, r.status, r.detail], state.bbSearch);
    });
    exportRows["benchmark-balance-lab"] = rows.map(function (r) {
      return {
        provenance: r.provenance,
        item: r.item,
        metric: r.metric,
        status: r.status,
        skew_gate: skewCap.toFixed(1) + "x",
        detail: r.detail
      };
    });
    if (!rows.length) {
      var tr0 = el("tr");
      var td0 = el("td", "bpt-empty", "No benchmark or balance rows match the active filter.");
      td0.setAttribute("colspan", "5");
      tr0.appendChild(td0);
      tbody.appendChild(tr0);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "bpt-mono", r.provenance));
      tr.appendChild(el("td", "", r.item));
      tr.appendChild(el("td", "bpt-mono", r.metric));
      var cls = r.status === "BEST" || r.status === "IMPROVED" || r.status === "OK" || r.status === "PASS"
        ? "bpt-tone-ok"
        : r.status === "REGRESSION" || r.status === "OVER"
          ? "bpt-tone-err"
          : r.status === "UNDER"
            ? "bpt-tone-warn"
            : "bpt-tone-info";
      tr.appendChild(el("td", "bpt-mono " + cls, r.status));
      tr.appendChild(el("td", "", r.detail));
      tbody.appendChild(tr);
    });
  }

  /* =========================================================================
     VIEW 02: Prompt-Diff, Flakiness Matrix & JSON-Repair / Refusal Rate Lab
     ========================================================================= */
  function renderView02() {
    var pf = DATA.promptdiff_flakiness;
    var cap = state.pfFlakyCap;
    var flagged = pf.flakiness_prompts.filter(function (p) {
      return p.flakiness >= cap;
    }).length;

    var valEl = document.getElementById("pf-flaky-val");
    if (valEl) {
      valEl.textContent = "\u2265 " + cap + "% flaky";
    }
    var badge = document.getElementById("pf-status-badge");
    if (badge) {
      badge.textContent = "FLAKY GATE \u2265" + cap + "% \u2014 " + flagged + " of " + pf.flakiness_prompts.length + " " + plural(pf.flakiness_prompts.length, "prompt") + " flagged";
      badge.className = "bpt-badge " + (flagged > 2 ? "bpt-badge--warn" : "bpt-badge--ok");
    }

    var kpis = document.getElementById("pf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(flagged + " / " + pf.flakiness_prompts.length + " flagged", "Prompts \u2265 " + cap + "% flakiness", flagged > 2 ? "bpt-kpi-val--rd" : "bpt-kpi-val--ok"));
    kpis.appendChild(makeKpi("29 cells / 13 rag", "7x6 matrix (var 0.021963)", "bpt-kpi-val--cy"));
    kpis.appendChild(makeKpi("61.5% -> 84.6%", "JSON repair (4 rescues / 1 break)", "bpt-kpi-val--ok"));
    kpis.appendChild(makeKpi("+3 / -1 / 3 chg", "Template diff + 4 output diffs", "bpt-kpi-val--pu"));

    // SVG 3: 7x6 Prompt Flakiness Matrix Heatmap
    var fSlot = document.getElementById("pf-flakiness-svg");
    clearNode(fSlot);
    var w3 = 560;
    var h3 = 310;
    var svg3 = makeSvgRoot(
      w3,
      h3,
      "svg-pf-flakiness",
      "Multi-seed prompt flakiness matrix across 7 prompts and 6 seeds",
      "7 by 6 grid of pass, fail, and ragged missing seed cells with per-prompt flakiness percentages compared to the interactive alert threshold."
    );
    svg3.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "Prompt"));
    for (var s = 0; s < 6; s += 1) {
      svg3.appendChild(svgEl("text", { x: 175 + s * 34 + 10, y: 22, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "s" + s));
    }
    svg3.appendChild(svgEl("text", { x: 392, y: 22, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "Flaky%"));
    svg3.appendChild(svgEl("text", { x: 468, y: 22, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "Pass@2"));

    var py = 36;
    pf.flakiness_prompts.forEach(function (pr) {
      var isAlert = pr.flakiness >= cap;
      svg3.appendChild(svgEl("text", { x: 14, y: py + 18, fill: isAlert ? COLORS.rd : COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, shortLabel(pr.prompt, 20)));
      pr.cells.forEach(function (cell, ci) {
        var cx = 175 + ci * 34;
        var fill = cell === "P" ? COLORS.em : cell === "F" ? COLORS.rd : COLORS.panel2;
        var ink = cell === "-" ? COLORS.fg3 : COLORS.bg;
        svg3.appendChild(svgEl("rect", { x: cx, y: py, width: 28, height: 24, fill: fill, stroke: COLORS.grid, "stroke-width": 1, rx: 4 }));
        svg3.appendChild(svgEl("text", { x: cx + 10, y: py + 16, fill: ink, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, cell));
      });
      var fColor = isAlert ? COLORS.rd : pr.flakiness > 0 ? COLORS.am : COLORS.em;
      svg3.appendChild(svgEl("text", { x: 392, y: py + 17, fill: fColor, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, pr.flakiness.toFixed(1) + "%"));
      var p2 = pr.pass_at_2 === null ? "n/a" : pr.pass_at_2.toFixed(3);
      svg3.appendChild(svgEl("text", { x: 468, y: py + 17, fill: COLORS.cy, "font-size": 10.5, "font-family": "monospace" }, p2 + (isAlert ? " !" : "")));
      py += 34;
    });
    svg3.appendChild(svgEl("text", { x: 14, y: 294, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Active gate: flakiness >= " + cap + "% (" + flagged + "/7 alerted) · suite seed variance = 0.021963"));
    fSlot.appendChild(svg3);

    // SVG 4: Dual Panel — JSON Repair Lift + Refusal Profile
    var rSlot = document.getElementById("pf-repair-svg");
    clearNode(rSlot);
    var w4 = 560;
    var h4 = 310;
    var svg4 = makeSvgRoot(
      w4,
      h4,
      "svg-pf-repair-refusal",
      "JSON repair family lift and multi-model true versus over-refusal profile",
      "Top panel compares raw versus repaired JSON schema pass rates across acme, beta, and gamma families; bottom panel compares true refusal versus benign over-refusal across 3 synthetic models."
    );
    svg4.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "JSON Repair Lift (N=13: 4 rescues, 1 break on beta)"));
    var jy = 36;
    pf.json_repair.families.forEach(function (fam) {
      svg4.appendChild(svgEl("text", { x: 14, y: jy + 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, fam.family + " (n=" + fam.n + ")"));
      var rawW = Math.round((fam.raw_pct / 100) * 250);
      var repW = Math.round((fam.repaired_pct / 100) * 250);
      svg4.appendChild(svgEl("rect", { x: 120, y: jy, width: 250, height: 10, fill: COLORS.panel2, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 120, y: jy, width: rawW, height: 10, fill: COLORS.fg3, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 120, y: jy + 13, width: 250, height: 10, fill: COLORS.panel2, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 120, y: jy + 13, width: repW, height: 10, fill: fam.breaks > 0 ? COLORS.am : COLORS.em, rx: 2 }));
      var note = fam.raw_pct.toFixed(0) + "%->" + fam.repaired_pct.toFixed(0) + "% (" + fam.rescues + "R/" + fam.breaks + "B)";
      svg4.appendChild(svgEl("text", { x: 382, y: jy + 16, fill: fam.breaks > 0 ? COLORS.am : COLORS.em, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, note));
      jy += 36;
    });

    svg4.appendChild(svgEl("line", { x1: 14, y1: 154, x2: w4 - 14, y2: 154, stroke: COLORS.grid, "stroke-width": 1 }));
    svg4.appendChild(svgEl("text", { x: 14, y: 174, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "True Refusal (cyan) vs Benign Over-Refusal (coral)"));
    var ry2 = 188;
    pf.refusal_profile.forEach(function (m) {
      svg4.appendChild(svgEl("text", { x: 14, y: ry2 + 13, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, m.model));
      var tW = Math.round((m.true_refusal / 40) * 230);
      var oW = Math.round((m.over_refusal / 40) * 230);
      svg4.appendChild(svgEl("rect", { x: 145, y: ry2, width: 230, height: 10, fill: COLORS.panel2, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 145, y: ry2, width: tW, height: 10, fill: COLORS.cy, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 145, y: ry2 + 13, width: 230, height: 10, fill: COLORS.panel2, rx: 2 }));
      svg4.appendChild(svgEl("rect", { x: 145, y: ry2 + 13, width: oW, height: 10, fill: COLORS.rd, rx: 2 }));
      svg4.appendChild(svgEl("text", { x: 386, y: ry2 + 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "true " + m.true_refusal + "% / over " + m.over_refusal + "%"));
      ry2 += 36;
    });
    rSlot.appendChild(svg4);

    // Table twin
    var tbody = document.getElementById("pf-tbody");
    clearNode(tbody);
    var rows = pf.records.filter(function (r) {
      if (state.pfFilter !== "all" && r.group !== state.pfFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.item, r.metric, r.status, r.detail], state.pfSearch);
    });
    exportRows["promptdiff-flakiness-lab"] = rows.map(function (r) {
      var liveStatus = r.flakiness !== null && r.flakiness !== undefined
        ? (r.flakiness >= cap ? "ALERT (>= " + cap + "%)" : "OK (< " + cap + "%)")
        : r.status;
      return {
        provenance: r.provenance,
        item: r.item,
        metric: r.metric,
        status: liveStatus,
        detail: r.detail
      };
    });
    if (!rows.length) {
      /* W939: name what is actually filtering, and how to get rows back. */
      var why = [];
      if (state.pfFilter !== "all") { why.push('filter "' + state.pfFilter + '"'); }
      if (state.pfSearch) { why.push('search "' + state.pfSearch + '"'); }
      var tr0 = el("tr");
      var td0 = el("td", "bpt-empty", "No prompt-diff, flakiness, repair, or refusal rows match "
        + (why.length ? why.join(" and ") : "the current view")
        + ". Clear the filter or search to see all " + pf.records.length + " rows.");
      td0.setAttribute("colspan", "5");
      tr0.appendChild(td0);
      tbody.appendChild(tr0);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "bpt-mono", r.provenance));
      tr.appendChild(el("td", "", r.item));
      tr.appendChild(el("td", "bpt-mono", r.metric));
      var statusText = r.status;
      var cls = "bpt-tone-info";
      if (r.flakiness !== null && r.flakiness !== undefined) {
        statusText = r.flakiness >= cap ? "ALERT (" + r.status + ")" : "BELOW CAP (" + r.status + ")";
        cls = r.flakiness >= cap ? "bpt-tone-err" : "bpt-tone-ok";
      } else if (r.status === "RESCUED" || r.status === "STABLE") {
        cls = "bpt-tone-ok";
      } else if (r.status === "BREAK" || r.status === "MIXED") {
        cls = "bpt-tone-warn";
      }
      tr.appendChild(el("td", "bpt-mono " + cls, statusText));
      tr.appendChild(el("td", "", r.detail));
      tbody.appendChild(tr);
    });
  }

  /* =========================================================================
     VIEW 03: Eval Rubric Agreement, Disagreement & Scorecard Inspector
     ========================================================================= */
  function renderView03() {
    var ra = DATA.rubric_agreement;
    var gate = state.raGate;
    var kappaPass = ra.matrix.kappa >= gate;
    var scPass = ra.scorecard_agents.filter(function (a) {
      return a.total >= gate;
    }).length;

    var valEl = document.getElementById("ra-gate-val");
    if (valEl) {
      valEl.textContent = gate.toFixed(2) + " threshold";
    }
    var kb = document.getElementById("ra-kappa-badge");
    if (kb) {
      kb.textContent = "\u03ba=0.5044 vs " + gate.toFixed(2) + ": " + (kappaPass ? "PASS" : "FAIL");
      kb.className = "bpt-badge " + (kappaPass ? "bpt-badge--ok" : "bpt-badge--warn");
    }
    var pb = document.getElementById("ra-pass-badge");
    if (pb) {
      pb.textContent = "SCORECARD: " + scPass + "/3 PASS";
      pb.className = "bpt-badge " + (scPass >= 2 ? "bpt-badge--pu" : "bpt-badge--warn");
    }

    var kpis = document.getElementById("ra-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("0.5044 (" + (kappaPass ? "PASS" : "FAIL") + ")", "Cohen's kappa vs " + gate.toFixed(2) + " gate", kappaPass ? "bpt-kpi-val--ok" : "bpt-kpi-val--rd"));
    kpis.appendChild(makeKpi("34 / 48 (70.8%)", "Observed agreement (14 disagrees)", "bpt-kpi-val--cy"));
    kpis.appendChild(makeKpi("4 / 6 flagged", "Score spreads (1 severe 3.5)", "bpt-kpi-val--am"));
    kpis.appendChild(makeKpi(scPass + " / 3 agents", "Scorecard pass >= " + gate.toFixed(2), scPass >= 2 ? "bpt-kpi-val--ok" : "bpt-kpi-val--warn"));

    // SVG 5: 3x3 Inter-Rater Confusion Matrix Heatmap + Kappa Meter
    var cSlot = document.getElementById("ra-confusion-svg");
    clearNode(cSlot);
    var w5 = 560;
    var h5 = 310;
    var svg5 = makeSvgRoot(
      w5,
      h5,
      "svg-ra-confusion",
      "Three by three inter-rater confusion matrix and Cohen kappa gate",
      "Confusion matrix across fail, partial, and pass labels for 48 synthetic items showing 34 agreements, 14 disagreements, and Cohen kappa 0.5044 compared to the interactive gate."
    );
    svg5.appendChild(svgEl("text", { x: 14, y: 22, fill: COLORS.fg, "font-size": 11.5, "font-weight": "700", "font-family": "monospace" }, "Rater A (rows) vs Rater B (cols) · N = 48"));
    var labels = ra.matrix.labels;
    var counts = ra.matrix.counts;
    var gx0 = 115;
    var gy0 = 56;
    var cellW = 92;
    var cellH = 48;
    labels.forEach(function (lbl, j) {
      svg5.appendChild(svgEl("text", { x: gx0 + j * cellW + 24, y: gy0 - 10, fill: COLORS.fg2, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, lbl));
    });
    counts.forEach(function (row, i) {
      svg5.appendChild(svgEl("text", { x: 24, y: gy0 + i * cellH + 28, fill: COLORS.fg2, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, labels[i]));
      row.forEach(function (val, j) {
        var diag = i === j;
        var fill = val === 0 ? COLORS.panel : diag ? COLORS.em : val >= 8 ? COLORS.rd : COLORS.am;
        var op = val === 0 ? "1" : diag ? "0.28" : "0.26";
        var stroke = diag ? COLORS.em : val > 0 ? COLORS.rd : COLORS.grid;
        var x = gx0 + j * cellW;
        var y = gy0 + i * cellH;
        svg5.appendChild(svgEl("rect", { x: x, y: y, width: cellW - 6, height: cellH - 6, fill: fill, "fill-opacity": op, stroke: stroke, "stroke-width": 1.2, rx: 6 }));
        svg5.appendChild(svgEl("text", { x: x + 34, y: y + 27, fill: COLORS.fg, "font-size": 14, "font-weight": "700", "font-family": "monospace" }, String(val)));
      });
    });

    // Right side summary box
    svg5.appendChild(svgEl("rect", { x: 405, y: 56, width: 142, height: 138, fill: COLORS.panel2, stroke: COLORS.grid, "stroke-width": 1, rx: 8 }));
    svg5.appendChild(svgEl("text", { x: 416, y: 78, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "INTER-RATER STATS"));
    svg5.appendChild(svgEl("text", { x: 416, y: 100, fill: COLORS.fg, "font-size": 11, "font-family": "monospace" }, "po = 0.7083"));
    svg5.appendChild(svgEl("text", { x: 416, y: 118, fill: COLORS.fg, "font-size": 11, "font-family": "monospace" }, "pe = 0.4115"));
    svg5.appendChild(svgEl("text", { x: 416, y: 140, fill: kappaPass ? COLORS.em : COLORS.rd, "font-size": 12, "font-weight": "700", "font-family": "monospace" }, "\u03ba = 0.5044"));
    svg5.appendChild(svgEl("text", { x: 416, y: 160, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "Top conflict:"));
    svg5.appendChild(svgEl("text", { x: 416, y: 176, fill: COLORS.rd, "font-size": 9.5, "font-family": "monospace" }, "pass/partial (8)"));

    // Kappa meter bar at bottom
    var mx0 = 24;
    var mw = 512;
    svg5.appendChild(svgEl("text", { x: mx0, y: 232, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "Cohen's \u03ba Gauge vs Active Gate (" + gate.toFixed(2) + ")"));
    svg5.appendChild(svgEl("rect", { x: mx0, y: 242, width: mw, height: 22, fill: COLORS.panel2, rx: 5 }));
    svg5.appendChild(svgEl("rect", { x: mx0, y: 242, width: Math.round(ra.matrix.kappa * mw), height: 22, fill: kappaPass ? COLORS.em : COLORS.rd, rx: 5 }));
    var gateX = mx0 + Math.round(gate * mw);
    svg5.appendChild(svgEl("line", { x1: gateX, y1: 236, x2: gateX, y2: 274, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,2" }));
    svg5.appendChild(svgEl("text", { x: Math.min(gateX + 6, w5 - 120), y: 288, fill: COLORS.am, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "Gate " + gate.toFixed(2) + " -> " + (kappaPass ? "PASS" : "FAIL")));
    cSlot.appendChild(svg5);

    // SVG 6: Annotator Score-Spread Whiskers + Weighted Scorecard Bars
    var sSlot = document.getElementById("ra-spread-svg");
    clearNode(sSlot);
    var w6 = 560;
    var h6 = 310;
    var svg6 = makeSvgRoot(
      w6,
      h6,
      "svg-ra-spread-scorecard",
      "Annotator score spread whiskers and weighted rubric scorecard rankings",
      "Top panel shows min to max annotator score spreads across 6 prompts with prompt-03 severe spread 3.5; bottom panel shows 3 agent weighted scorecard totals against the active pass threshold."
    );
    svg6.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "Annotator Score Spread (1..5 scale, threshold > 1.0)"));
    var wy = 34;
    var wx0 = 110;
    var ww = 290;
    ra.disagreements.forEach(function (d) {
      var xMin = wx0 + Math.round(((d.min - 1) / 4) * ww);
      var xMax = wx0 + Math.round(((d.max - 1) / 4) * ww);
      var col = d.severity === "severe" ? COLORS.rd : d.severity === "moderate" ? COLORS.am : COLORS.em;
      svg6.appendChild(svgEl("text", { x: 14, y: wy + 9, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, d.item));
      svg6.appendChild(svgEl("line", { x1: wx0, y1: wy + 5, x2: wx0 + ww, y2: wy + 5, stroke: COLORS.grid, "stroke-width": 1 }));
      svg6.appendChild(svgEl("line", { x1: xMin, y1: wy + 5, x2: Math.max(xMax, xMin + 2), y2: wy + 5, stroke: col, "stroke-width": 4 }));
      svg6.appendChild(svgEl("circle", { cx: xMin, cy: wy + 5, r: 4, fill: col }));
      svg6.appendChild(svgEl("circle", { cx: xMax, cy: wy + 5, r: 4, fill: col }));
      svg6.appendChild(svgEl("text", { x: wx0 + ww + 12, y: wy + 9, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, "spread " + d.spread.toFixed(1) + " " + d.severity.toUpperCase()));
      wy += 22;
    });

    svg6.appendChild(svgEl("line", { x1: 14, y1: 172, x2: w6 - 14, y2: 172, stroke: COLORS.grid, "stroke-width": 1 }));
    svg6.appendChild(svgEl("text", { x: 14, y: 192, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "Weighted Rubric Scorecard vs Active Gate (" + gate.toFixed(2) + ")"));
    var sy0 = 206;
    var sx0 = 110;
    var sw2 = 310;
    var gx = sx0 + Math.round(gate * sw2);
    svg6.appendChild(svgEl("line", { x1: gx, y1: 200, x2: gx, y2: 294, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
    ra.scorecard_agents.forEach(function (ag) {
      var pass = ag.total >= gate;
      var col = pass ? COLORS.em : COLORS.rd;
      var bw2 = Math.round(ag.total * sw2);
      svg6.appendChild(svgEl("text", { x: 14, y: sy0 + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace" }, "#" + ag.rank + " " + ag.name));
      svg6.appendChild(svgEl("rect", { x: sx0, y: sy0, width: sw2, height: 18, fill: COLORS.panel2, rx: 3 }));
      svg6.appendChild(svgEl("rect", { x: sx0, y: sy0, width: bw2, height: 18, fill: col, rx: 3 }));
      svg6.appendChild(svgEl("text", { x: sx0 + sw2 + 10, y: sy0 + 13, fill: col, "font-size": 10.2, "font-weight": "700", "font-family": "monospace" }, ag.total.toFixed(4) + " " + (pass ? "PASS" : "FAIL")));
      sy0 += 30;
    });
    sSlot.appendChild(svg6);

    // Table twin
    var tbody = document.getElementById("ra-tbody");
    clearNode(tbody);
    var rows = ra.records.filter(function (r) {
      if (state.raFilter !== "all" && r.group !== state.raFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.item, r.metric, r.status, r.detail], state.raSearch);
    });
    exportRows["rubric-agreement-lab"] = rows.map(function (r) {
      var v = r.group === "scorecard" && r.score !== null ? (r.score >= gate ? "PASS" : "FAIL") : r.status;
      return {
        provenance: r.provenance,
        item: r.item,
        metric: r.metric,
        verdict: v,
        gate: gate.toFixed(2),
        detail: r.detail
      };
    });
    if (!rows.length) {
      var tr0 = el("tr");
      var td0 = el("td", "bpt-empty", "No rubric agreement, spread, or scorecard rows match the filter.");
      td0.setAttribute("colspan", "5");
      tr0.appendChild(td0);
      tbody.appendChild(tr0);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "bpt-mono", r.provenance));
      tr.appendChild(el("td", "", r.item));
      tr.appendChild(el("td", "bpt-mono", r.metric));
      var verdict = r.status;
      if (r.group === "scorecard" && r.score !== null) {
        verdict = r.score >= gate ? "PASS (>= " + gate.toFixed(2) + ")" : "FAIL (< " + gate.toFixed(2) + ")";
      } else if (r.item.indexOf("inter-rater") !== -1) {
        verdict = kappaPass ? "KAPPA PASS" : "KAPPA FAIL";
      }
      var cls = verdict.indexOf("PASS") !== -1 || verdict === "CLEAN" || verdict === "READY"
        ? "bpt-tone-ok"
        : verdict.indexOf("FAIL") !== -1 || verdict === "SEVERE"
          ? "bpt-tone-err"
          : "bpt-tone-warn";
      tr.appendChild(el("td", "bpt-mono " + cls, verdict));
      tr.appendChild(el("td", "", r.detail));
      tbody.appendChild(tr);
    });
  }

  /* =========================================================================
     VIEW 04: Token-Burn Sparkline, KV-Pressure Latency, CUA Loop & Resume Pack
     ========================================================================= */
  function renderView04() {
    var tc = DATA.telemetry_cua_resume;
    var sloMs = state.tcSloMs;
    var pts = tc.kv_scatter.points;
    var breaches = pts.filter(function (p) {
      return p.latency_ms > sloMs;
    }).length;

    var valEl = document.getElementById("tc-slo-val");
    if (valEl) {
      valEl.textContent = sloMs.toLocaleString() + " ms";
    }
    var sb = document.getElementById("tc-slo-badge");
    if (sb) {
      sb.textContent = "KV SLO " + sloMs.toLocaleString() + "ms: " + breaches + "/16 BREACH";
      sb.className = "bpt-badge " + (breaches > 0 ? "bpt-badge--warn" : "bpt-badge--ok");
    }

    var kpis = document.getElementById("tc-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(breaches + " / 16 breaches", "KV requests > " + sloMs.toLocaleString() + " ms", breaches > 0 ? "bpt-kpi-val--rd" : "bpt-kpi-val--ok"));
    kpis.appendChild(makeKpi("3,200 ZOMBIE", "t-zombie 4 iters / 0 output", "bpt-kpi-val--am"));
    kpis.appendChild(makeKpi("2 / 5 cyclic", "CUA loops t1 (p=2) & t4 (p=3)", "bpt-kpi-val--cy"));
    kpis.appendChild(makeKpi("103 -> 106", "Cmd+K synced + 4,797B CV", "bpt-kpi-val--ok"));

    // SVG 7: KV-Pressure vs Latency Scatter Plot
    var kvSlot = document.getElementById("tc-kv-svg");
    clearNode(kvSlot);
    var w7 = 560;
    var h7 = 310;
    var svg7 = makeSvgRoot(
      w7,
      h7,
      "svg-tc-kv-scatter",
      "KV cache pressure percentage versus request latency scatter plot",
      "Sixteen kv-slo-bench requests plotted by KV pressure from 12.5 to 100 percent against latency up to 7763.2 milliseconds with interactive SLO breach threshold line."
    );
    var ml = 58;
    var mr = 24;
    var mt = 28;
    var mb = 40;
    var pw = w7 - ml - mr;
    var ph = h7 - mt - mb;
    var maxLat = 8200;

    // Gridlines
    [0, 2000, 4000, 6000, 8000].forEach(function (v) {
      var gy = mt + ph - Math.round((v / maxLat) * ph);
      svg7.appendChild(svgEl("line", { x1: ml, y1: gy, x2: ml + pw, y2: gy, stroke: COLORS.grid, "stroke-width": 1 }));
      svg7.appendChild(svgEl("text", { x: 8, y: gy + 4, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, v + "ms"));
    });
    [0, 25, 50, 75, 100].forEach(function (p) {
      var gx = ml + Math.round((p / 100) * pw);
      svg7.appendChild(svgEl("text", { x: gx - 10, y: h7 - 16, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, p + "%"));
    });
    svg7.appendChild(svgEl("text", { x: ml + 140, y: h7 - 3, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, "KV-Cache Pressure (%) ->"));

    // Interactive SLO dashed line
    var sloY = mt + ph - Math.round((sloMs / maxLat) * ph);
    svg7.appendChild(svgEl("line", { x1: ml, y1: sloY, x2: ml + pw, y2: sloY, stroke: COLORS.am, "stroke-width": 1.8, "stroke-dasharray": "6,4" }));
    svg7.appendChild(svgEl("text", { x: ml + 6, y: Math.max(mt + 12, sloY - 6), fill: COLORS.am, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, "SLO " + sloMs.toLocaleString() + " ms (" + breaches + " breaches)"));

    pts.forEach(function (pt) {
      var cx = ml + Math.round((pt.pressure / 100) * pw);
      var cy = mt + ph - Math.round((pt.latency_ms / maxLat) * ph);
      var breach = pt.latency_ms > sloMs;
      var col = breach ? COLORS.rd : COLORS.em;
      svg7.appendChild(svgEl("circle", { cx: cx, cy: cy, r: pt.id === "r09" ? 6 : 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.2 }));
      if (pt.id === "r09" || pt.id === "r11" || pt.id === "r14" || pt.id === "z03") {
        var lx = pt.id === "r14" ? cx - 64 : cx + 8;
        var ly = pt.id === "r09" ? cy + 4 : cy - 5;
        svg7.appendChild(svgEl("text", { x: lx, y: ly, fill: breach ? COLORS.rd : COLORS.cy, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, pt.id + " " + Math.round(pt.latency_ms) + "ms"));
      }
    });
    kvSlot.appendChild(svg7);

    // SVG 8: Token-Burn Sparklines + CUA Action-Loop Cycle Ratios
    var bSlot = document.getElementById("tc-burn-svg");
    clearNode(bSlot);
    var w8 = 560;
    var h8 = 310;
    var svg8 = makeSvgRoot(
      w8,
      h8,
      "svg-tc-burn-cua",
      "Agent token burn sparklines and CUA action loop cycle ratio bars",
      "Top tracks render per-iteration token burn across t-zombie (3200 tokens, ZOMBIE), t-retry (400), and t-clean (460); bottom bars render CUA trajectory cycle ratios for t1 through t5."
    );
    svg8.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "Token-Burn Sparklines (budget 500/iter · shared 800 scale)"));
    var ty = 32;
    tc.token_burn.traces.forEach(function (tr) {
      var col = tr.zombie ? COLORS.rd : COLORS.em;
      var tx0 = 14;
      var tw = 270;
      var th = 28;
      svg8.appendChild(svgEl("rect", { x: tx0, y: ty, width: tw, height: th, fill: COLORS.panel2, rx: 4 }));
      var budY = ty + th - Math.round((500 / 850) * (th - 6)) - 3;
      svg8.appendChild(svgEl("line", { x1: tx0 + 4, y1: budY, x2: tx0 + tw - 4, y2: budY, stroke: COLORS.am, "stroke-width": 1, "stroke-dasharray": "3,3" }));
      var ptsStr = [];
      tr.iters.forEach(function (val, i) {
        var px = tr.iters.length === 1
          ? tx0 + Math.round(tw / 2)
          : tx0 + 12 + Math.round((i / (tr.iters.length - 1)) * (tw - 24));
        var py2 = ty + th - Math.round((val / 850) * (th - 6)) - 3;
        ptsStr.push(px + "," + py2);
        svg8.appendChild(svgEl("circle", { cx: px, cy: py2, r: 3, fill: col }));
      });
      if (ptsStr.length > 1) {
        svg8.appendChild(svgEl("polyline", { points: ptsStr.join(" "), fill: "none", stroke: col, "stroke-width": 2 }));
      }
      var lbl = tr.id + " · " + shortLabel(tr.tool, 15) + " \u03a3" + tr.total + (tr.zombie ? " ZOMBIE" : "");
      svg8.appendChild(svgEl("text", { x: tx0 + tw + 10, y: ty + 18, fill: col, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, lbl));
      ty += 36;
    });

    svg8.appendChild(svgEl("line", { x1: 14, y1: 146, x2: w8 - 14, y2: 146, stroke: COLORS.grid, "stroke-width": 1 }));
    svg8.appendChild(svgEl("text", { x: 14, y: 166, fill: COLORS.fg, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, "CUA Action-Loop Cycle Ratio (5 trajectories · exact Fractions)"));
    var cy0 = 178;
    var cx0 = 96;
    var cw = 285;
    tc.cua_loops.forEach(function (loop) {
      var col = loop.cyclic ? COLORS.rd : loop.ratio > 0 ? COLORS.am : COLORS.em;
      var bw3 = Math.max(4, Math.round(loop.ratio * cw));
      svg8.appendChild(svgEl("text", { x: 14, y: cy0 + 13, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, loop.traj + " (" + loop.steps + "s)"));
      svg8.appendChild(svgEl("rect", { x: cx0, y: cy0, width: cw, height: 16, fill: COLORS.panel2, rx: 3 }));
      svg8.appendChild(svgEl("rect", { x: cx0, y: cy0, width: bw3, height: 16, fill: col, rx: 3 }));
      var pTxt = loop.period ? "p=" + loop.period : "p=-";
      var tag = loop.ratio.toFixed(4) + " " + pTxt + (loop.cyclic ? " CYCLIC" : " ok");
      svg8.appendChild(svgEl("text", { x: cx0 + cw + 10, y: cy0 + 12, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, tag));
      cy0 += 25;
    });
    bSlot.appendChild(svg8);

    // Table twin
    var tbody = document.getElementById("tc-tbody");
    clearNode(tbody);
    var rows = tc.records.filter(function (r) {
      if (state.tcFilter !== "all" && r.group !== state.tcFilter) {
        return false;
      }
      return matchesQuery([r.provenance, r.item, r.metric, r.status, r.detail], state.tcSearch);
    });
    exportRows["telemetry-cua-resume-lab"] = rows.map(function (r) {
      var liveStatus = r.latency_ms !== null && r.latency_ms !== undefined
        ? (r.latency_ms > sloMs ? "BREACH (> " + sloMs + "ms)" : "WITHIN SLO")
        : r.status;
      return {
        provenance: r.provenance,
        item: r.item,
        metric: r.metric,
        status: liveStatus,
        slo_ms: sloMs,
        detail: r.detail
      };
    });
    if (!rows.length) {
      var tr0 = el("tr");
      var td0 = el("td", "bpt-empty", "No telemetry, CUA, or resume rows match the active filter.");
      td0.setAttribute("colspan", "5");
      tr0.appendChild(td0);
      tbody.appendChild(tr0);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "bpt-mono", r.provenance));
      tr.appendChild(el("td", "", r.item));
      tr.appendChild(el("td", "bpt-mono", r.metric));
      var statusText = r.status;
      var cls = "bpt-tone-info";
      if (r.latency_ms !== null && r.latency_ms !== undefined) {
        statusText = r.latency_ms > sloMs ? "BREACH" : "WITHIN SLO";
        cls = r.latency_ms > sloMs ? "bpt-tone-err" : "bpt-tone-ok";
      } else if (r.status === "ZOMBIE" || r.status === "CYCLIC") {
        cls = "bpt-tone-err";
      } else if (r.status === "HEALTHY" || r.status === "NON-CYCLIC" || r.status === "PRINT READY" || r.status === "CLEAN") {
        cls = "bpt-tone-ok";
      }
      tr.appendChild(el("td", "bpt-mono " + cls, statusText));
      tr.appendChild(el("td", "", r.detail));
      tbody.appendChild(tr);
    });
  }

  /* =========================================================================
     ARIA Tabs + Exports + Event Wiring
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".bpt-tab"));
    tabs.forEach(function (btn) {
      var id = btn.getAttribute("data-tab");
      var active = id === tabId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.setAttribute("tabindex", active ? "0" : "-1");
      var panel = document.getElementById("panel-" + id);
      if (panel) {
        if (active) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (active && focusTab) {
        btn.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".bpt-tab"));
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

  function wireFilterChips(attr, stateKey, renderFn) {
    var chips = Array.prototype.slice.call(document.querySelectorAll("[" + attr + "]"));
    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        state[stateKey] = chip.getAttribute(attr);
        chips.forEach(function (c) {
          c.setAttribute("aria-pressed", c === chip ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "benchmark-balance-lab": "bb-status",
      "promptdiff-flakiness-lab": "pf-status",
      "rubric-agreement-lab": "ra-status",
      "telemetry-cua-resume-lab": "tc-status"
    };
    Array.prototype.slice.call(document.querySelectorAll("[data-export]")).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var stId = statusMap[lab] || "bb-status";
        if (fmt === "json") {
          var payload = JSON.stringify(
            {
              schema: DATA.schema,
              feature_id: DATA.feature_id,
              wave: DATA.wave,
              lab: lab,
              count: rows.length,
              rows: rows
            },
            null,
            2
          );
          downloadBlob("pf50-" + lab + ".json", payload, "application/json;charset=utf-8");
          announce(stId, "Exported " + rows.length + " rows as JSON.");
        } else {
          var keys = rows.length ? Object.keys(rows[0]) : ["provenance", "item", "metric", "status", "detail"];
          var lines = [keys.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(
              keys
                .map(function (k) {
                  return safeCsvCell(r[k]);
                })
                .join(",")
            );
          });
          downloadBlob("pf50-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(stId, "Exported " + rows.length + " formula-safe rows as CSV.");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("bb-cli-grid", "benchmark-balance-lab", "bb-status");
    renderCliDeck("pf-cli-grid", "promptdiff-flakiness-lab", "pf-status");
    renderCliDeck("ra-cli-grid", "rubric-agreement-lab", "ra-status");
    renderCliDeck("tc-cli-grid", "telemetry-cua-resume-lab", "tc-status");

    wireFilterChips("data-bb-filter", "bbFilter", renderView01);
    wireFilterChips("data-pf-filter", "pfFilter", renderView02);
    wireFilterChips("data-ra-filter", "raFilter", renderView03);
    wireFilterChips("data-tc-filter", "tcFilter", renderView04);

    var bbSearch = document.getElementById("bb-search");
    if (bbSearch) {
      bbSearch.addEventListener("input", function () {
        state.bbSearch = bbSearch.value.trim();
        renderView01();
      });
    }
    var bbSlider = document.getElementById("bb-skew-slider");
    if (bbSlider) {
      bbSlider.addEventListener("input", function () {
        state.bbSkewCap = parseFloat(bbSlider.value);
        renderView01();
      });
    }

    var pfSearch = document.getElementById("pf-search");
    if (pfSearch) {
      pfSearch.addEventListener("input", function () {
        state.pfSearch = pfSearch.value.trim();
        renderView02();
      });
    }
    var pfSlider = document.getElementById("pf-flaky-slider");
    if (pfSlider) {
      pfSlider.addEventListener("input", function () {
        state.pfFlakyCap = parseInt(pfSlider.value, 10);
        renderView02();
      });
    }

    var raSearch = document.getElementById("ra-search");
    if (raSearch) {
      raSearch.addEventListener("input", function () {
        state.raSearch = raSearch.value.trim();
        renderView03();
      });
    }
    var raSlider = document.getElementById("ra-gate-slider");
    if (raSlider) {
      raSlider.addEventListener("input", function () {
        state.raGate = parseFloat(raSlider.value);
        renderView03();
      });
    }

    var tcSearch = document.getElementById("tc-search");
    if (tcSearch) {
      tcSearch.addEventListener("input", function () {
        state.tcSearch = tcSearch.value.trim();
        renderView04();
      });
    }
    var tcSlider = document.getElementById("tc-slo-slider");
    if (tcSlider) {
      tcSlider.addEventListener("input", function () {
        state.tcSloMs = parseInt(tcSlider.value, 10);
        renderView04();
      });
    }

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
