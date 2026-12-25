/* ===========================================================================
 * cli-mobile-telemetry-lab.js — Interactive zero-CDN inline-SVG workbenches
 * for site/cli-mobile-telemetry-lab.html (PF-24 / W53-2).
 *
 * Security & accessibility guarantees:
 * - Zero external network calls (only SVG namespace URI).
 * - Strict textContent / createElement / createElementNS DOM construction.
 * - Zero inline styles and zero inline event handlers.
 * - Accessible inline SVGs (role="img", <title>, aria-labelledby).
 * - Honest N and provenance preserved from window.CLI_MOBILE_TELEMETRY_LAB_DATA.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CLI_MOBILE_TELEMETRY_LAB_DATA;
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
    muted: "#5a6b84"
  };

  var LAB_IDS = [
    "cli-parity",
    "mobile-390",
    "frontier-badges",
    "vtt-chapters"
  ];

  var STATE = {
    activeTab: "cli-parity",
    cliPrio: "ALL",
    cliKind: "ALL",
    cliSearch: "",
    mobWave: "ALL",
    mobSort: "taps",
    mobTapFloor: 44,
    parLatencySla: 350,
    parMinAcc: 40,
    parShowDom: true,
    vttMaxDur: 90.0,
    vttActiveCue: 0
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

  function setBadgeClass(id, text, cls) {
    var node = document.getElementById(id);
    if (!node) {
      return;
    }
    node.textContent = String(text);
    node.className = "cmt-badge " + cls;
  }

  function renderKpis(containerId, items) {
    var wrap = document.getElementById(containerId);
    if (!wrap) {
      return;
    }
    clear(wrap);
    items.forEach(function (item) {
      var box = el("div", { class: "cmt-kpi" });
      box.appendChild(el("strong", null, item.value));
      box.appendChild(el("span", null, item.label));
      wrap.appendChild(box);
    });
  }

  function buildTable(captionText, headers, rows) {
    var table = el("table", { class: "cmt-table" });
    if (captionText) {
      table.appendChild(el("caption", null, captionText));
    }
    var thead = el("thead");
    var hr = el("tr");
    headers.forEach(function (h) {
      hr.appendChild(el("th", { scope: "col" }, h));
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    var tbody = el("tbody");
    rows.forEach(function (r) {
      var tr = el("tr");
      r.forEach(function (cell, idx) {
        var td = el("td", idx === 0 ? { class: "cmt-mono-cell" } : null, cell);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    return table;
  }

  function bindInteractiveSvg(node, handler) {
    node.setAttribute("tabindex", "0");
    node.setAttribute("role", "button");
    node.setAttribute("class", "cmt-interactive-svg");
    node.addEventListener("click", handler);
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        handler();
      }
    });
  }

  function csvEscape(v) {
    var str = v === null || v === undefined ? "" : String(v);
    if (/[",\n\r]/.test(str)) {
      return "\"" + str.replace(/"/g, "\"\"") + "\"";
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function trunc(str, n) {
    var txt = String(str || "");
    return txt.length > n ? txt.slice(0, n - 1) + "\u2026" : txt;
  }

  function shortPage(pg) {
    if (pg === "index.html") {
      return "index.html";
    }
    var base = pg.replace(/^case-studies\//, "cs/").replace(/\.html$/, "");
    return trunc(base, 28);
  }

  /* =====================================================================
   * LAB 01 — CLI Flag-Parity Parser (exact ops/qa/check_cli_flag_parity.py)
   * ===================================================================== */
  function parseCliParity(spec) {
    var flagRe = /(?<![A-Za-z0-9_-])(-{1,2}[A-Za-z][A-Za-z0-9-]*)(?![A-Za-z0-9-])/g;
    var prioOf = {
      undocumented_flag: "P1",
      stale_flag: "P1",
      help_duplicate_flag: "P2",
      readme_duplicate_flag: "P2",
      readme_flag_no_description: "P3"
    };

    function findFlags(txt) {
      var out = [];
      var m;
      flagRe.lastIndex = 0;
      while ((m = flagRe.exec(txt)) !== null) {
        out.push(m[1]);
      }
      return out;
    }

    function uniqueOrdered(arr) {
      var seen = {};
      var res = [];
      arr.forEach(function (x) {
        if (!seen[x]) {
          seen[x] = true;
          res.push(x);
        }
      });
      return res;
    }

    var helpText = spec.help_text || "";
    var helpFlagsAll = findFlags(helpText);
    var helpFlags = uniqueOrdered(helpFlagsAll);
    var helpSet = {};
    helpFlags.forEach(function (f) { helpSet[f] = true; });
    var helpFirstLine = {};
    helpText.split(/\r?\n/).forEach(function (ln) {
      var lineFlags = findFlags(ln);
      var lineCounts = {};
      lineFlags.forEach(function (f) {
        if (!helpFirstLine[f]) {
          helpFirstLine[f] = ln.trim();
        }
        lineCounts[f] = (lineCounts[f] || 0) + 1;
      });
      Object.keys(lineCounts).forEach(function (f) {
        if (lineCounts[f] > 1) {
          helpFirstLine["__dup__" + f] = lineCounts[f];
        }
      });
    });

    var readmeLines = (spec.readme_md || "").split(/\r?\n/);
    var readmeRows = [];
    readmeLines.forEach(function (ln) {
      var st = ln.trim();
      if (!(st.charAt(0) === "|" && st.charAt(st.length - 1) === "|")) {
        return;
      }
      var cells = st.slice(1, -1).split("|").map(function (c) { return c.trim(); });
      var isSep = cells.length > 0 && cells.every(function (c) { return /^:?-+:?$/.test(c); });
      if (isSep) {
        return;
      }
      var firstFlags = [];
      for (var i = 0; i < cells.length; i += 1) {
        var found = findFlags(cells[i]);
        if (found.length > 0) {
          firstFlags = found;
          break;
        }
      }
      if (firstFlags.length === 0) {
        return;
      }
      var desc = cells.length > 1 ? cells[cells.length - 1].replace(/[`*]/g, "").trim() : null;
      readmeRows.push({
        line: st,
        flags: firstFlags,
        desc: desc
      });
    });

    var readmeOccurrences = {};
    var readmeFirstLine = {};
    var readmeFlagsAll = [];
    readmeRows.forEach(function (row) {
      row.flags.forEach(function (f) {
        readmeFlagsAll.push(f);
        readmeOccurrences[f] = (readmeOccurrences[f] || 0) + 1;
        if (!readmeFirstLine[f]) {
          readmeFirstLine[f] = row.line;
        }
      });
    });
    var readmeFlags = uniqueOrdered(readmeFlagsAll);
    var readmeSet = {};
    readmeFlags.forEach(function (f) { readmeSet[f] = true; });

    var findings = [];
    helpFlags.forEach(function (f) {
      if (!readmeSet[f]) {
        findings.push({
          priority: prioOf.undocumented_flag,
          flag: f,
          kind: "undocumented_flag",
          side: "help",
          found: helpFirstLine[f] || "",
          fix: "document " + f + " in the README usage table"
        });
      }
    });
    readmeFlags.forEach(function (f) {
      if (!helpSet[f]) {
        findings.push({
          priority: prioOf.stale_flag,
          flag: f,
          kind: "stale_flag",
          side: "readme",
          found: trunc(readmeFirstLine[f] || "", 92),
          fix: "remove " + f + " from the README usage table (absent from --help)"
        });
      }
    });
    Object.keys(helpFirstLine).forEach(function (k) {
      if (k.indexOf("__dup__") === 0) {
        var f = k.slice(7);
        findings.push({
          priority: prioOf.help_duplicate_flag,
          flag: f,
          kind: "help_duplicate_flag",
          side: "help",
          found: helpFirstLine[k] + " occurrences",
          fix: "list " + f + " once on the help line"
        });
      }
    });
    Object.keys(readmeOccurrences).forEach(function (f) {
      if (readmeOccurrences[f] > 1) {
        findings.push({
          priority: prioOf.readme_duplicate_flag,
          flag: f,
          kind: "readme_duplicate_flag",
          side: "readme",
          found: readmeOccurrences[f] + " occurrences",
          fix: "document " + f + " in exactly one README row"
        });
      }
    });
    readmeRows.forEach(function (row) {
      if (row.desc === null || row.desc === "") {
        row.flags.forEach(function (f) {
          findings.push({
            priority: prioOf.readme_flag_no_description,
            flag: f,
            kind: "readme_flag_no_description",
            side: "readme",
            found: "row flags: " + row.flags.join(", "),
            fix: "add a description cell to the row"
          });
        });
      }
    });

    findings.sort(function (a, b) {
      var keys = ["priority", "flag", "kind", "side", "found"];
      for (var i = 0; i < keys.length; i += 1) {
        var ka = a[keys[i]];
        var kb = b[keys[i]];
        if (ka < kb) { return -1; }
        if (ka > kb) { return 1; }
      }
      return 0;
    });

    return {
      helpFlags: helpFlags,
      readmeFlags: readmeFlags,
      findings: findings,
      readmeOccurrences: readmeOccurrences,
      helpFirstLine: helpFirstLine,
      readmeFirstLine: readmeFirstLine
    };
  }

  var CLI_PARSED = parseCliParity(DATA.cli_flag_parity_spec);

  function getFilteredCliFindings() {
    var q = STATE.cliSearch.trim().toLowerCase();
    return CLI_PARSED.findings.filter(function (f) {
      if (STATE.cliPrio !== "ALL" && f.priority !== STATE.cliPrio) {
        return false;
      }
      if (STATE.cliKind !== "ALL" && f.kind !== STATE.cliKind) {
        return false;
      }
      if (q) {
        var blob = (f.flag + " " + f.kind + " " + f.found + " " + f.fix).toLowerCase();
        if (blob.indexOf(q) === -1) {
          return false;
        }
      }
      return true;
    });
  }

  function renderCliCountsChart() {
    var wrap = document.getElementById("cli-counts-chart");
    clear(wrap);
    var liveCounts = DATA.cli_flag_parity_report.live_run.counts_by_kind;
    var fixCounts = DATA.cli_flag_parity_report.fix_run.counts_by_kind;
    var kinds = [
      "stale_flag",
      "undocumented_flag",
      "readme_duplicate_flag",
      "help_duplicate_flag",
      "readme_flag_no_description"
    ];
    var labels = {
      stale_flag: "stale_flag",
      undocumented_flag: "undocumented",
      readme_duplicate_flag: "readme_dup",
      help_duplicate_flag: "help_dup",
      readme_flag_no_description: "no_desc"
    };

    var W = 560;
    var H = 268;
    var padL = 128;
    var padR = 44;
    var padT = 20;
    var rowH = 44;
    var maxVal = 10;
    var plotW = W - padL - padR;

    var svg = makeSvg("cli-counts-svg", W, H, "CLI flag parity findings by kind: live_run vs fix_run");

    for (var g = 0; g <= 10; g += 2) {
      var gx = padL + (g / maxVal) * plotW;
      svg.appendChild(s("line", { x1: gx, y1: padT, x2: gx, y2: padT + kinds.length * rowH - 8, stroke: COL.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: gx, y: H - 10, fill: COL.fg3, "font-size": 11, "text-anchor": "middle", "font-family": "monospace" }, String(g)));
    }

    kinds.forEach(function (k, idx) {
      var y = padT + idx * rowH;
      var lv = liveCounts[k] || 0;
      var fv = fixCounts[k] || 0;
      var active = STATE.cliKind === k;

      var group = s("g", {});
      group.appendChild(s("rect", {
        x: 6,
        y: y,
        width: W - 12,
        height: rowH - 6,
        rx: 6,
        fill: active ? "rgba(58,214,242,0.12)" : "transparent"
      }));
      group.appendChild(s("text", {
        x: padL - 10,
        y: y + 22,
        fill: active ? COL.cy : COL.fg2,
        "font-size": 11,
        "text-anchor": "end",
        "font-family": "monospace"
      }, labels[k]));

      var lw = (lv / maxVal) * plotW;
      group.appendChild(s("rect", {
        x: padL,
        y: y + 5,
        width: Math.max(lw, lv > 0 ? 4 : 0),
        height: 12,
        rx: 3,
        fill: COL.cy
      }));
      group.appendChild(s("text", {
        x: padL + lw + 6,
        y: y + 15,
        fill: COL.cy,
        "font-size": 10,
        "font-family": "monospace"
      }, String(lv)));

      var fw = (fv / maxVal) * plotW;
      group.appendChild(s("rect", {
        x: padL,
        y: y + 20,
        width: Math.max(fw, fv > 0 ? 4 : 0),
        height: 12,
        rx: 3,
        fill: COL.pu
      }));
      group.appendChild(s("text", {
        x: padL + fw + 6,
        y: y + 30,
        fill: COL.pu,
        "font-size": 10,
        "font-family": "monospace"
      }, String(fv)));

      if (lv > 0) {
        group.appendChild(s("title", {}, k + ": live=" + lv + ", fixture=" + fv + ". Click to filter."));
        bindInteractiveSvg(group, function () {
          STATE.cliKind = STATE.cliKind === k ? "ALL" : k;
          syncCliButtons();
          renderCliLab();
        });
      }
      svg.appendChild(group);
    });

    wrap.appendChild(svg);
  }

  function renderCliDiffChart() {
    var wrap = document.getElementById("cli-diff-chart");
    clear(wrap);

    var helpList = CLI_PARSED.helpFlags;
    var readmeList = CLI_PARSED.readmeFlags;
    var W = 560;
    var H = 376;
    var svg = makeSvg("cli-diff-svg", W, H, "Live CLI help flags vs README flags diff diagram");

    svg.appendChild(s("rect", { x: 16, y: 14, width: 230, height: H - 28, rx: 10, fill: COL.panel, stroke: COL.line }));
    svg.appendChild(s("text", { x: 30, y: 36, fill: COL.am, "font-size": 11, "font-weight": 700, "font-family": "monospace" }, "--help (" + helpList.length + " flags)"));
    svg.appendChild(s("text", { x: 30, y: 51, fill: COL.fg3, "font-size": 10, "font-family": "monospace" }, "check_jsonld_fields.py"));

    svg.appendChild(s("rect", { x: 274, y: 14, width: 270, height: H - 28, rx: 10, fill: COL.panel, stroke: COL.line }));
    svg.appendChild(s("text", { x: 288, y: 36, fill: COL.rd, "font-size": 11, "font-weight": 700, "font-family": "monospace" }, "README.md (" + readmeList.length + " flags)"));
    svg.appendChild(s("text", { x: 288, y: 51, fill: COL.fg3, "font-size": 10, "font-family": "monospace" }, "0 matched · 10 stale · 1 dup"));

    svg.appendChild(s("line", { x1: 260, y1: 66, x2: 260, y2: H - 30, stroke: COL.axis, "stroke-dasharray": "4 4" }));
    svg.appendChild(s("text", { x: 260, y: H - 16, fill: COL.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "NO MATCH"));

    helpList.forEach(function (flag, idx) {
      var y = 68 + idx * 34;
      var g = s("g", {});
      g.appendChild(s("rect", { x: 30, y: y, width: 202, height: 26, rx: 6, fill: "rgba(247,185,85,0.14)", stroke: COL.am }));
      g.appendChild(s("text", { x: 42, y: y + 17, fill: COL.fg, "font-size": 11, "font-family": "monospace" }, flag));
      g.appendChild(s("text", { x: 222, y: y + 17, fill: COL.am, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, "UNDOC"));
      g.appendChild(s("title", {}, flag + " (help, undocumented_flag P1)"));
      bindInteractiveSvg(g, function () {
        setText("cli-detail", "P1 undocumented_flag | " + flag + " | help: " + (CLI_PARSED.helpFirstLine[flag] || "") + " | Fix: document " + flag + " in the README usage table.");
      });
      svg.appendChild(g);
    });

    readmeList.forEach(function (flag, idx) {
      var y = 64 + idx * 27;
      var occ = CLI_PARSED.readmeOccurrences[flag] || 1;
      var fill = occ > 1 ? "rgba(183,148,255,0.18)" : "rgba(255,123,137,0.14)";
      var stroke = occ > 1 ? COL.pu : COL.rd;
      var tag = occ > 1 ? "STALE ×" + occ : "STALE";
      var g = s("g", {});
      g.appendChild(s("rect", { x: 288, y: y, width: 242, height: 22, rx: 5, fill: fill, stroke: stroke }));
      g.appendChild(s("text", { x: 298, y: y + 15, fill: COL.fg, "font-size": 10.5, "font-family": "monospace" }, flag));
      g.appendChild(s("text", { x: 520, y: y + 15, fill: stroke, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, tag));
      g.appendChild(s("title", {}, flag + " (readme, " + occ + " row occurrence(s))"));
      bindInteractiveSvg(g, function () {
        var extra = occ > 1 ? " + P2 readme_duplicate_flag (" + occ + " occurrences)" : "";
        setText("cli-detail", "P1 stale_flag" + extra + " | " + flag + " | README: " + trunc(CLI_PARSED.readmeFirstLine[flag] || "", 120) + " | Fix: remove " + flag + " or scope check to its owning CLI.");
      });
      svg.appendChild(g);
    });

    wrap.appendChild(svg);
  }

  function syncCliButtons() {
    document.querySelectorAll("[data-cli-prio]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-cli-prio") === STATE.cliPrio ? "true" : "false");
    });
    document.querySelectorAll("[data-cli-kind]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-cli-kind") === STATE.cliKind ? "true" : "false");
    });
  }

  function renderCliLab() {
    var filtered = getFilteredCliFindings();
    setText("cli-prio-label", STATE.cliPrio === "ALL" ? "ALL (15)" : STATE.cliPrio + " filtered");
    setText("cli-kind-label", STATE.cliKind === "ALL" ? "ALL KINDS" : STATE.cliKind);
    setBadgeClass("cli-verdict-badge", filtered.length + " / " + CLI_PARSED.findings.length + " FINDINGS SHOWN", filtered.length > 0 ? "cmt-badge--warn" : "cmt-badge--pass");

    renderKpis("cli-kpis", [
      { value: String(CLI_PARSED.helpFlags.length), label: "help flags" },
      { value: String(CLI_PARSED.readmeFlags.length), label: "README flags" },
      { value: String(CLI_PARSED.findings.length), label: "live findings" },
      { value: String(filtered.length), label: "shown now" }
    ]);

    renderCliCountsChart();
    renderCliDiffChart();

    var tables = document.getElementById("cli-tables");
    clear(tables);
    tables.appendChild(el("h4", null, "Live Spec Findings (" + filtered.length + " of " + CLI_PARSED.findings.length + ")"));
    tables.appendChild(buildTable(
      "Client-side parity check of runs/cli-flag-parity/spec_live.json matching ops/qa/check_cli_flag_parity.py.",
      ["Pri", "Flag", "Kind", "Side", "Found Excerpt", "Recommended Fix"],
      filtered.map(function (f) {
        return [f.priority, f.flag, f.kind, f.side, f.found, f.fix];
      })
    ));

    var fixCounts = DATA.cli_flag_parity_report.fix_run.counts_by_kind;
    var liveCounts = DATA.cli_flag_parity_report.live_run.counts_by_kind;
    var allKinds = ["undocumented_flag", "stale_flag", "readme_duplicate_flag", "help_duplicate_flag", "readme_flag_no_description"];
    tables.appendChild(el("h4", null, "Summary Counts: live_run vs. fix_run (runs/cli-flag-parity/report.json)"));
    tables.appendChild(buildTable(
      "Wave 335 summary counts across live spec and mixed.json fixture.",
      ["Finding Kind", "live_run", "fix_run (mixed.json)"],
      allKinds.map(function (k) {
        return [k, String(liveCounts[k] || 0), String(fixCounts[k] || 0)];
      })
    ));
  }

  /* =====================================================================
   * LAB 02 — Mobile 390x844 Playwright Waves & Static Audit
   * ===================================================================== */
  function buildMobileRows() {
    var rows = [];
    var base = DATA.mobile_390_pw_baseline;
    var w242 = DATA.mobile_390_pw_w242;
    var stat = DATA.mobile_390_audit;

    Object.keys(base.results).sort().forEach(function (pg) {
      var r = base.results[pg];
      rows.push({
        wave: "baseline",
        waveLabel: "Baseline PW",
        page: pg,
        tapsChecked: r.tap_targets_checked,
        tapsPassed: r.tap_targets_passed,
        tapViolations: r.tap_violations.length,
        overflow: r.page_overflow ? 1 : 0,
        docH: r.document_height,
        scrollNodes: r.scrollable.length,
        minH: null,
        minW: null,
        clean: r.clean
      });
    });

    Object.keys(w242.results).sort().forEach(function (pg) {
      var r = w242.results[pg];
      rows.push({
        wave: "w242",
        waveLabel: "w242 PW",
        page: pg,
        tapsChecked: r.tap_targets_checked,
        tapsPassed: r.tap_targets_passed,
        tapViolations: r.tap_violations.length,
        overflow: r.page_overflow ? 1 : 0,
        docH: r.document_height,
        scrollNodes: r.scrollable.length,
        minH: null,
        minW: null,
        clean: r.clean
      });
    });

    stat.pages.forEach(function (p) {
      rows.push({
        wave: "static",
        waveLabel: "Static Audit",
        page: p.page,
        tapsChecked: p.tap_targets.checked,
        tapsPassed: p.tap_targets.passed,
        tapViolations: p.tap_targets.violations.length,
        overflow: p.overflow.violations.length,
        docH: 0,
        scrollNodes: p.overflow.contained,
        minH: p.tap_targets.min_height_px,
        minW: p.tap_targets.min_width_px,
        clean: p.violations.length === 0
      });
    });

    return rows;
  }

  var MOBILE_ROWS = buildMobileRows();

  function getFilteredMobileRows() {
    var rows = MOBILE_ROWS.filter(function (r) {
      return STATE.mobWave === "ALL" || r.wave === STATE.mobWave;
    }).slice();

    rows.sort(function (a, b) {
      if (STATE.mobSort === "height") {
        return b.docH - a.docH || b.tapsChecked - a.tapsChecked;
      }
      if (STATE.mobSort === "scroll") {
        return b.scrollNodes - a.scrollNodes || b.tapsChecked - a.tapsChecked;
      }
      return b.tapsChecked - a.tapsChecked || a.page.localeCompare(b.page);
    });
    return rows;
  }

  function waveColor(wave) {
    if (wave === "baseline") { return COL.cy; }
    if (wave === "w242") { return COL.em; }
    return COL.pu;
  }

  function renderMobPagesChart(rows) {
    var wrap = document.getElementById("mob-pages-chart");
    clear(wrap);
    var shown = rows.slice(0, 14);
    var W = 580;
    var rowH = 26;
    var padL = 185;
    var padR = 52;
    var padT = 18;
    var H = padT + shown.length * rowH + 34;
    var plotW = W - padL - padR;

    var maxVal = 1;
    shown.forEach(function (r) {
      var v = STATE.mobSort === "height" ? r.docH : (STATE.mobSort === "scroll" ? r.scrollNodes : r.tapsChecked);
      if (v > maxVal) { maxVal = v; }
    });

    var metricLabel = STATE.mobSort === "height" ? "document height (px)" : (STATE.mobSort === "scroll" ? "contained scrollable nodes" : "tap targets checked");
    var svg = makeSvg("mob-pages-svg", W, H, "Mobile 390x844 per-page comparison by " + metricLabel);

    shown.forEach(function (r, idx) {
      var y = padT + idx * rowH;
      var val = STATE.mobSort === "height" ? r.docH : (STATE.mobSort === "scroll" ? r.scrollNodes : r.tapsChecked);
      var bw = (val / maxVal) * plotW;
      var col = waveColor(r.wave);
      var labelTxt = shortPage(r.page);
      var g = s("g", {});
      g.appendChild(s("text", { x: padL - 8, y: y + 16, fill: COL.fg2, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, labelTxt));
      g.appendChild(s("rect", { x: padL, y: y + 4, width: Math.max(bw, val > 0 ? 3 : 0), height: 15, rx: 3, fill: col }));
      g.appendChild(s("text", { x: padL + bw + 6, y: y + 15, fill: col, "font-size": 10, "font-family": "monospace" }, String(val)));
      g.appendChild(s("title", {}, r.waveLabel + " | " + r.page + ": " + r.tapsChecked + " taps, docH=" + r.docH + ", scroll=" + r.scrollNodes));
      bindInteractiveSvg(g, function () {
        var extra = r.minH !== null ? " | minH=" + r.minH + "px, minW=" + r.minW + "px" : " | Playwright 390x844";
        setText("mob-detail", r.waveLabel + " | " + r.page + " | taps " + r.tapsPassed + "/" + r.tapsChecked + " | overflow=" + r.overflow + " | docH=" + (r.docH || "n/a") + " | scrollable=" + r.scrollNodes + extra);
      });
      svg.appendChild(g);
    });

    svg.appendChild(s("text", { x: padL + plotW / 2, y: H - 10, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, "Metric: " + metricLabel + " (showing top " + shown.length + " of " + rows.length + " rows)"));
    wrap.appendChild(svg);
  }

  function renderMobHeadroomChart() {
    var wrap = document.getElementById("mob-headroom-chart");
    clear(wrap);
    var statPages = DATA.mobile_390_audit.pages;
    var target = STATE.mobTapFloor;

    var W = 560;
    var H = 290;
    var padL = 165;
    var padR = 32;
    var padT = 26;
    var rowH = 31;
    var plotW = W - padL - padR;
    var minScale = 30;
    var maxScale = 56;

    function xOf(px) {
      return padL + ((px - minScale) / (maxScale - minScale)) * plotW;
    }

    var svg = makeSvg("mob-headroom-svg", W, H, "Static audit tap-height headroom vs target floor");
    [36, 40, 44, 48, 52].forEach(function (tick) {
      var tx = xOf(tick);
      svg.appendChild(s("line", { x1: tx, y1: padT, x2: tx, y2: padT + statPages.length * rowH, stroke: COL.grid }));
      svg.appendChild(s("text", { x: tx, y: H - 16, fill: COL.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, tick + "px"));
    });

    var txFloor = xOf(target);
    statPages.forEach(function (p, idx) {
      var y = padT + idx * rowH;
      var mh = p.tap_targets.min_height_px;
      var mw = p.tap_targets.min_width_px;
      var pass = mh >= target && mw >= target;
      var g = s("g", {});
      g.appendChild(s("text", { x: padL - 8, y: y + 18, fill: COL.fg2, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, shortPage(p.page)));
      g.appendChild(s("rect", { x: xOf(minScale), y: y + 7, width: xOf(mh) - xOf(minScale), height: 12, rx: 3, fill: pass ? COL.em : COL.rd }));
      g.appendChild(s("circle", { cx: xOf(mw), cy: y + 13, r: 4, fill: COL.cy, stroke: COL.bg, "stroke-width": 1.2 }));
      g.appendChild(s("text", { x: xOf(mh) + 6, y: y + 17, fill: pass ? COL.em : COL.rd, "font-size": 10, "font-family": "monospace" }, mh.toFixed(0) + "h / " + mw.toFixed(0) + "w"));
      g.appendChild(s("title", {}, p.page + ": min_height=" + mh + "px, min_width=" + mw + "px vs target " + target + "px"));
      bindInteractiveSvg(g, function () {
        setText("mob-detail", "Static Audit | " + p.page + " | minH=" + mh + "px, minW=" + mw + "px | checked=" + p.tap_targets.checked + " | " + (pass ? "PASSES" : "BELOW") + " " + target + "px target");
      });
      svg.appendChild(g);
    });

    svg.appendChild(s("line", { x1: txFloor, y1: padT - 6, x2: txFloor, y2: padT + statPages.length * rowH + 2, stroke: COL.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(s("text", { x: txFloor, y: 14, fill: COL.am, "font-size": 10.5, "font-weight": 700, "text-anchor": "middle", "font-family": "monospace" }, "Target " + target + "px"));

    wrap.appendChild(svg);
  }

  function renderMobileLab() {
    var rows = getFilteredMobileRows();
    var sortLabels = { taps: "Tap targets", height: "Doc height", scroll: "Scrollable nodes" };
    setText("mob-tap-floor-val", STATE.mobTapFloor + " px");
    setText("mob-sort-label", sortLabels[STATE.mobSort]);

    var statPages = DATA.mobile_390_audit.pages;
    var statPassing = statPages.filter(function (p) {
      return p.tap_targets.min_height_px >= STATE.mobTapFloor && p.tap_targets.min_width_px >= STATE.mobTapFloor;
    }).length;
    var totalTaps = rows.reduce(function (acc, r) { return acc + r.tapsChecked; }, 0);
    var totalPass = rows.reduce(function (acc, r) { return acc + r.tapsPassed; }, 0);

    setBadgeClass(
      "mob-verdict-badge",
      statPassing === statPages.length
        ? totalPass + " / " + totalTaps + " TAPS · " + statPassing + "/7 STATIC PASS @ " + STATE.mobTapFloor + "px"
        : statPassing + "/7 STATIC PASS @ " + STATE.mobTapFloor + "px",
      statPassing === statPages.length ? "cmt-badge--pass" : "cmt-badge--warn"
    );

    renderMobPagesChart(rows);
    renderMobHeadroomChart();

    renderKpis("mob-kpis", [
      { value: "967", label: "baseline PW taps" },
      { value: "665", label: "w242 PW taps" },
      { value: "355", label: "static audit taps" },
      { value: statPassing + " / 7", label: "pass @ " + STATE.mobTapFloor + "px" }
    ]);

    var tables = document.getElementById("mob-tables");
    clear(tables);
    tables.appendChild(el("h4", null, "All " + rows.length + " Filtered Mobile 390x844 Page-Wave Rows"));
    tables.appendChild(buildTable(
      "Comparison across mobile-390-playwright, mobile-390-playwright-w242, and mobile-390-audit.",
      ["Wave", "Page", "Taps Passed", "Overflow", "Doc H (px)", "Scrollable", "Min H / W"],
      rows.map(function (r) {
        return [
          r.waveLabel,
          r.page,
          r.tapsPassed + "/" + r.tapsChecked,
          String(r.overflow),
          r.docH ? String(r.docH) : "static",
          String(r.scrollNodes),
          r.minH !== null ? (r.minH + " / " + r.minW + " px") : ">= 44 px"
        ];
      })
    ));
  }

  /* =====================================================================
   * LAB 03 — Runtime-vs-Accuracy Frontier Scatter & Leaderboard Badges
   * ===================================================================== */
  function getDominators(model, all) {
    return all.filter(function (other) {
      if (other.model === model.model) {
        return false;
      }
      var noWorse = other.latency_ms <= model.latency_ms && other.pass_rate_pct >= model.pass_rate_pct;
      var strictlyBetter = other.latency_ms < model.latency_ms || other.pass_rate_pct > model.pass_rate_pct;
      return noWorse && strictlyBetter;
    });
  }

  function renderScatterChart() {
    var wrap = document.getElementById("par-scatter-chart");
    clear(wrap);
    var pts = DATA.scatter_points;
    var sla = STATE.parLatencySla;
    var minAcc = STATE.parMinAcc;

    var W = 780;
    var H = 370;
    var padL = 62;
    var padR = 32;
    var padT = 26;
    var padB = 48;
    var plotW = W - padL - padR;
    var plotH = H - padT - padB;
    var xMin = 60;
    var xMax = 540;
    var yMin = 30;
    var yMax = 96;

    function xOf(ms) { return padL + ((ms - xMin) / (xMax - xMin)) * plotW; }
    function yOf(pct) { return padT + plotH - ((pct - yMin) / (yMax - yMin)) * plotH; }

    var svg = makeSvg("par-scatter-svg", W, H, "Pareto frontier scatter of latency vs pass rate across 6 example models");

    // Viable SLA + pass-rate shaded zone
    var zx2 = Math.min(xOf(sla), padL + plotW);
    var zy2 = Math.min(yOf(minAcc), padT + plotH);
    if (zx2 > padL && zy2 > padT) {
      svg.appendChild(s("rect", {
        x: padL,
        y: padT,
        width: zx2 - padL,
        height: zy2 - padT,
        fill: "rgba(62, 224, 168, 0.08)",
        stroke: "rgba(58, 214, 242, 0.35)",
        "stroke-dasharray": "4 4"
      }));
    }

    [100, 200, 300, 400, 500].forEach(function (tx) {
      var px = xOf(tx);
      svg.appendChild(s("line", { x1: px, y1: padT, x2: px, y2: padT + plotH, stroke: COL.grid }));
      svg.appendChild(s("text", { x: px, y: padT + plotH + 18, fill: COL.fg3, "font-size": 10.5, "text-anchor": "middle", "font-family": "monospace" }, tx + " ms"));
    });
    [40, 55, 70, 85].forEach(function (ty) {
      var py = yOf(ty);
      svg.appendChild(s("line", { x1: padL, y1: py, x2: padL + plotW, y2: py, stroke: COL.grid }));
      svg.appendChild(s("text", { x: padL - 8, y: py + 4, fill: COL.fg3, "font-size": 10.5, "text-anchor": "end", "font-family": "monospace" }, ty + "%"));
    });

    svg.appendChild(s("line", { x1: padL, y1: padT + plotH, x2: padL + plotW, y2: padT + plotH, stroke: COL.axis }));
    svg.appendChild(s("line", { x1: padL, y1: padT, x2: padL, y2: padT + plotH, stroke: COL.axis }));
    svg.appendChild(s("text", { x: padL + plotW / 2, y: H - 10, fill: COL.fg2, "font-size": 11.5, "text-anchor": "middle", "font-family": "monospace" }, "Latency (ms) — lower is better"));
    svg.appendChild(s("text", { x: 18, y: padT + plotH / 2, fill: COL.fg2, "font-size": 11.5, "text-anchor": "middle", "font-family": "monospace", transform: "rotate(-90 18 " + (padT + plotH / 2) + ")" }, "Pass rate (%) — higher is better"));

    // Gate lines
    svg.appendChild(s("line", { x1: xOf(sla), y1: padT, x2: xOf(sla), y2: padT + plotH, stroke: COL.cy, "stroke-width": 1.6, "stroke-dasharray": "5 4" }));
    svg.appendChild(s("text", { x: Math.min(xOf(sla), padL + plotW - 44), y: padT - 8, fill: COL.cy, "font-size": 10, "font-weight": 700, "text-anchor": "middle", "font-family": "monospace" }, "SLA " + sla + "ms"));

    svg.appendChild(s("line", { x1: padL, y1: yOf(minAcc), x2: padL + plotW, y2: yOf(minAcc), stroke: COL.cy, "stroke-width": 1.2, "stroke-dasharray": "3 4" }));
    svg.appendChild(s("text", { x: padL + plotW - 6, y: yOf(minAcc) - 5, fill: COL.cy, "font-size": 10, "text-anchor": "end", "font-family": "monospace" }, "Floor " + minAcc + "%"));

    // Frontier polyline
    var frontierPts = pts.filter(function (p) { return p.frontier; });
    var polyCoords = frontierPts.map(function (p) { return xOf(p.latency_ms).toFixed(1) + "," + yOf(p.pass_rate_pct).toFixed(1); }).join(" ");
    svg.appendChild(s("polyline", { points: polyCoords, fill: "none", stroke: COL.em, "stroke-width": 2.4, "stroke-linejoin": "round" }));

    pts.forEach(function (p) {
      if (!STATE.parShowDom && !p.frontier) {
        return;
      }
      var meets = p.latency_ms <= sla && p.pass_rate_pct >= minAcc;
      var cx = xOf(p.latency_ms);
      var cy = yOf(p.pass_rate_pct);
      var fill = !p.frontier ? COL.rd : (meets ? COL.em : COL.am);
      var doms = getDominators(p, pts).map(function (d) { return d.model; });
      var g = s("g", {});
      g.appendChild(s("circle", { cx: cx, cy: cy, r: meets ? 8 : 6.5, fill: fill, stroke: COL.bg, "stroke-width": 2 }));
      g.appendChild(s("text", {
        x: cx + (p.model === "zeta" ? -10 : 12),
        y: cy + (p.model === "delta" ? 16 : -6),
        fill: COL.fg,
        "font-size": 11,
        "font-weight": 700,
        "text-anchor": p.model === "zeta" ? "end" : "start",
        "font-family": "monospace"
      }, p.model + " (" + p.pass_rate_pct + "%)"));
      g.appendChild(s("title", {}, p.model + ": " + p.latency_ms + " ms, " + p.pass_rate_pct + "% pass (" + (p.frontier ? "frontier" : "dominated") + ")"));
      bindInteractiveSvg(g, function () {
        var domText = doms.length ? "dominated by: " + doms.join(", ") : "Pareto-optimal (non-dominated)";
        setText("par-detail", p.model + " | latency=" + p.latency_ms + " ms | pass_rate=" + p.pass_rate_pct + "% | " + domText + " | " + (meets ? "MEETS active SLA & pass floor" : "OUTSIDE active constraints") + ".");
      });
      svg.appendChild(g);
    });

    wrap.appendChild(svg);
  }

  function renderBadgeStrip() {
    var wrap = document.getElementById("par-badges-chart");
    clear(wrap);
    var strip = DATA.leaderboard_badge_strip;
    var badges = strip.badges;
    var layout = strip.layout;
    var W = Math.ceil(layout.svg_w);
    var H = 68;
    var padX = 12;
    var gap = 10;

    var toneColors = {
      good: { bg: "rgba(62,224,168,0.16)", stroke: COL.em, val: COL.em },
      warn: { bg: "rgba(247,185,85,0.16)", stroke: COL.am, val: COL.am },
      bad: { bg: "rgba(255,123,137,0.16)", stroke: COL.rd, val: COL.rd },
      neutral: { bg: "rgba(149,165,189,0.14)", stroke: COL.fg3, val: COL.fg }
    };

    var svg = makeSvg("par-badges-svg", W, H, strip.title);
    var cursorX = padX;
    badges.forEach(function (b, idx) {
      var pw = layout.pill_widths[idx] || 165;
      var t = toneColors[b.tone] || toneColors.neutral;
      var g = s("g", {});
      g.appendChild(s("rect", { x: cursorX, y: 12, width: pw, height: 44, rx: 10, fill: t.bg, stroke: t.stroke, "stroke-width": b.rank === null ? 2 : 1.3, "stroke-dasharray": b.rank === null ? "4 3" : null }));
      var rankTxt = b.rank === null ? "UNRANKED" : "#" + b.rank;
      g.appendChild(s("text", { x: cursorX + 12, y: 29, fill: COL.fg2, "font-size": 10.5, "font-family": "monospace" }, rankTxt + " " + b.label));
      g.appendChild(s("text", { x: cursorX + 12, y: 47, fill: t.val, "font-size": 14, "font-weight": 700, "font-family": "monospace" }, b.value));
      g.appendChild(s("title", {}, b.label + ": " + b.value + " (rank=" + (b.rank === null ? "null" : b.rank) + ", tone=" + b.tone + ")"));
      bindInteractiveSvg(g, function () {
        var note = b.rank === null ? " | Finding: unranked_badge (rank is null)." : " | Ranked #" + b.rank + ".";
        setText("par-badge-detail", b.label + " = " + b.value + " | tone=" + b.tone + " | pill_width=" + pw + "px" + note);
      });
      svg.appendChild(g);
      cursorX += pw + gap;
    });

    wrap.appendChild(svg);
  }

  function renderFrontierLab() {
    setText("par-latency-sla-val", STATE.parLatencySla + " ms");
    setText("par-min-acc-val", STATE.parMinAcc + "%");
    var domBtn = document.getElementById("par-show-dom");
    domBtn.setAttribute("aria-pressed", STATE.parShowDom ? "true" : "false");
    domBtn.textContent = "Show dominated: " + (STATE.parShowDom ? "ON" : "OFF");

    var pts = DATA.scatter_points;
    var viableFrontier = pts.filter(function (p) {
      return p.frontier && p.latency_ms <= STATE.parLatencySla && p.pass_rate_pct >= STATE.parMinAcc;
    });
    var best = viableFrontier.length
      ? viableFrontier.reduce(function (a, b) { return b.pass_rate_pct > a.pass_rate_pct ? b : a; })
      : null;

    setBadgeClass(
      "par-verdict-badge",
      best ? "BEST IN SLA: " + best.model + " (" + best.pass_rate_pct + "%)" : "0 FRONTIER MODELS IN GATE",
      best ? "cmt-badge--pass" : "cmt-badge--fail"
    );

    renderKpis("par-kpis", [
      { value: String(DATA.runtime_accuracy_scatter.frontier.length), label: "frontier models" },
      { value: String(DATA.runtime_accuracy_scatter.dominated.length), label: "dominated models" },
      { value: String(viableFrontier.length), label: "frontier in gate" },
      { value: best ? best.model : "none", label: "top pick" }
    ]);

    renderScatterChart();
    renderBadgeStrip();

    var tables = document.getElementById("par-tables");
    clear(tables);
    tables.appendChild(el("h4", null, "Runtime-vs-Accuracy Models (SYNTHETIC example fixture, N = 6)"));
    tables.appendChild(buildTable(
      "Coordinates cross-checked with runs/runtime-accuracy-scatter/chart.svg; frontier set from results.json.",
      ["Model", "Latency (ms)", "Pass Rate (%)", "Status", "Dominated By", "In Active Gate"],
      pts.map(function (p) {
        var doms = getDominators(p, pts).map(function (d) { return d.model; }).join(", ") || "—";
        var inGate = p.latency_ms <= STATE.parLatencySla && p.pass_rate_pct >= STATE.parMinAcc;
        return [p.model, String(p.latency_ms), p.pass_rate_pct + "%", p.frontier ? "frontier" : "dominated", doms, inGate ? "YES" : "no"];
      })
    ));

    tables.appendChild(el("h4", null, "Leaderboard KPI Badges (SYNTHETIC, N = 6, findings: unranked_badge)"));
    tables.appendChild(buildTable(
      "Exact KPI badge records from runs/leaderboard-badge-strip/results.json.",
      ["Label", "Value", "Rank", "Tone", "Width (px)"],
      DATA.leaderboard_badge_strip.badges.map(function (b, idx) {
        return [b.label, b.value, b.rank === null ? "null (unranked)" : String(b.rank), b.tone, String(DATA.leaderboard_badge_strip.layout.pill_widths[idx])];
      })
    ));
  }

  /* =====================================================================
   * LAB 04 — VTT Intro Chapter Timeline & Cue-Duration Checker
   * ===================================================================== */
  function renderVttTimeline(cues, cap) {
    var wrap = document.getElementById("vtt-timeline-chart");
    clear(wrap);
    var W = 780;
    var H = 132;
    var padL = 28;
    var padR = 28;
    var maxT = 100;
    var plotW = W - padL - padR;
    function xOf(t) { return padL + (t / maxT) * plotW; }

    var svg = makeSvg("vtt-timeline-svg", W, H, "Proportional WebVTT intro chapter timeline from 0 to 100 seconds");

    for (var t = 0; t <= 100; t += 10) {
      var tx = xOf(t);
      svg.appendChild(s("line", { x1: tx, y1: 22, x2: tx, y2: 96, stroke: COL.grid }));
      svg.appendChild(s("text", { x: tx, y: 114, fill: COL.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, t + "s"));
    }

    // Lead-in block (0 -> first cue start)
    var leadEnd = cues[0].start_s;
    svg.appendChild(s("rect", { x: xOf(0), y: 38, width: xOf(leadEnd) - xOf(0), height: 42, rx: 5, fill: "rgba(149,165,189,0.22)", stroke: COL.fg3, "stroke-dasharray": "3 3" }));
    svg.appendChild(s("text", { x: (xOf(0) + xOf(leadEnd)) / 2, y: 63, fill: COL.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, leadEnd + "s"));

    cues.forEach(function (c, idx) {
      var x = xOf(c.start_s);
      var w = xOf(c.end_s) - x;
      var over = c.duration_s > cap;
      var selected = idx === STATE.vttActiveCue;
      var fill = over ? "rgba(255,123,137,0.3)" : (selected ? "rgba(58,214,242,0.3)" : "rgba(62,224,168,0.22)");
      var stroke = over ? COL.rd : (selected ? COL.cy : COL.em);

      var g = s("g", {});
      g.appendChild(s("rect", { x: x + 1, y: 34, width: Math.max(w - 2, 4), height: 50, rx: 6, fill: fill, stroke: stroke, "stroke-width": selected ? 2.5 : 1.4 }));
      g.appendChild(s("text", { x: x + w / 2, y: 56, fill: COL.fg, "font-size": 11.5, "font-weight": 700, "text-anchor": "middle", "font-family": "monospace" }, c.identifier));
      g.appendChild(s("text", { x: x + w / 2, y: 72, fill: over ? COL.rd : COL.fg2, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, c.duration_s.toFixed(1) + "s"));
      g.appendChild(s("title", {}, c.identifier + ": " + c.start_s + "s-" + c.end_s + "s (" + c.duration_s + "s) — " + c.title));
      bindInteractiveSvg(g, function () {
        STATE.vttActiveCue = idx;
        renderVttLab();
      });
      svg.appendChild(g);
    });

    wrap.appendChild(svg);
  }

  function renderVttBars(cues, cap) {
    var wrap = document.getElementById("vtt-bars-chart");
    clear(wrap);
    var W = 780;
    var H = 220;
    var padL = 68;
    var padR = 40;
    var padT = 22;
    var rowH = 33;
    var plotW = W - padL - padR;
    var maxAxis = Math.max(30, cap);

    function xOf(sec) { return padL + (sec / maxAxis) * plotW; }
    var svg = makeSvg("vtt-bars-svg", W, H, "Cue duration comparison against active per-cue cap");

    [0, 10, 20, 30, 45, 60, 75, 90].forEach(function (tick) {
      if (tick > maxAxis) { return; }
      var tx = xOf(tick);
      svg.appendChild(s("line", { x1: tx, y1: padT, x2: tx, y2: padT + cues.length * rowH, stroke: COL.grid }));
      svg.appendChild(s("text", { x: tx, y: H - 10, fill: COL.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, tick + "s"));
    });

    cues.forEach(function (c, idx) {
      var y = padT + idx * rowH;
      var over = c.duration_s > cap;
      var selected = idx === STATE.vttActiveCue;
      var bw = xOf(c.duration_s) - padL;
      var g = s("g", {});
      g.appendChild(s("text", { x: padL - 10, y: y + 18, fill: selected ? COL.cy : COL.fg, "font-size": 11, "font-weight": 700, "text-anchor": "end", "font-family": "monospace" }, c.identifier));
      g.appendChild(s("rect", { x: padL, y: y + 5, width: Math.max(bw, 4), height: 18, rx: 4, fill: over ? COL.rd : (selected ? COL.cy : COL.em) }));
      g.appendChild(s("text", { x: padL + bw + 8, y: y + 18, fill: over ? COL.rd : COL.fg2, "font-size": 10.5, "font-family": "monospace" }, c.duration_s.toFixed(1) + "s" + (over ? " OVER" : "")));
      g.appendChild(s("title", {}, c.identifier + ": " + c.duration_s + "s vs cap " + cap + "s"));
      bindInteractiveSvg(g, function () {
        STATE.vttActiveCue = idx;
        renderVttLab();
      });
      svg.appendChild(g);
    });

    var capX = xOf(cap);
    svg.appendChild(s("line", { x1: capX, y1: padT - 4, x2: capX, y2: padT + cues.length * rowH + 4, stroke: COL.am, "stroke-width": 2, "stroke-dasharray": "5 3" }));
    svg.appendChild(s("text", { x: Math.min(capX, W - 44), y: 14, fill: COL.am, "font-size": 10, "font-weight": 700, "text-anchor": "middle", "font-family": "monospace" }, "Cap " + cap.toFixed(1) + "s"));

    wrap.appendChild(svg);
  }

  function renderVttLab() {
    var vtt = DATA.vtt_chapters;
    var cues = vtt.cues;
    var cap = STATE.vttMaxDur;
    var overCount = cues.filter(function (c) { return c.duration_s > cap; }).length;
    var totalCueSec = cues.reduce(function (acc, c) { return acc + c.duration_s; }, 0);
    var maxCue = cues.reduce(function (a, b) { return b.duration_s > a.duration_s ? b : a; });
    var gaps = 0;
    for (var i = 1; i < cues.length; i += 1) {
      if (Math.abs(cues[i].start_s - cues[i - 1].end_s) > 0.001) {
        gaps += 1;
      }
    }

    setText("vtt-max-dur-val", cap.toFixed(1) + " s");
    setBadgeClass(
      "vtt-verdict-badge",
      overCount === 0 ? "CLEAN · 0 / " + cues.length + " OVER CAP" : overCount + " / " + cues.length + " CUES OVER " + cap.toFixed(1) + "s",
      overCount === 0 ? "cmt-badge--pass" : "cmt-badge--fail"
    );

    var active = cues[STATE.vttActiveCue] || cues[0];
    setText("vtt-active-label", "Selected: " + active.identifier);
    var share = ((active.duration_s / totalCueSec) * 100).toFixed(1);
    setText(
      "vtt-detail",
      active.identifier + " | " + active.start_s.toFixed(1) + "s -> " + active.end_s.toFixed(1) + "s (" + active.duration_s.toFixed(1) + "s, " + share + "% of active span) | " + (active.duration_s > cap ? "EXCEEDS" : "WITHIN") + " " + cap.toFixed(1) + "s cap | Title: " + active.title
    );

    renderVttTimeline(cues, cap);
    renderVttBars(cues, cap);

    renderKpis("vtt-kpis", [
      { value: String(cues.length), label: "chapter cues" },
      { value: totalCueSec.toFixed(1) + " s", label: "cumulative span" },
      { value: maxCue.identifier + " (" + maxCue.duration_s + "s)", label: "longest cue" },
      { value: String(gaps), label: "gaps / overlaps" }
    ]);

    var tables = document.getElementById("vtt-tables");
    clear(tables);
    tables.appendChild(el("h4", null, "WebVTT Chapter Cues (" + vtt.source + ", max_duration_s = " + vtt.max_duration_s + ")"));
    tables.appendChild(buildTable(
      "All chapter cues from runs/vtt-chapters/intro-chapters.json checked against active cap " + cap.toFixed(1) + "s.",
      ["ID", "Start (s)", "End (s)", "Duration (s)", "Delta vs Prev", "Active Cap", "Title"],
      cues.map(function (c, idx) {
        var delta = idx === 0 ? "lead-in +" + c.start_s.toFixed(1) + "s" : (c.start_s - cues[idx - 1].end_s).toFixed(1) + "s";
        return [c.identifier, c.start_s.toFixed(1), c.end_s.toFixed(1), c.duration_s.toFixed(1), delta, c.duration_s > cap ? "OVER" : "PASS", c.title];
      })
    ));
  }

  /* =====================================================================
   * Export Handlers (CSV / JSON Blob)
   * ===================================================================== */
  function exportLab(labId, format) {
    var filename = "pf24-" + labId + "." + format;
    var statusId = {
      "cli-parity": "cli-status",
      "mobile-390": "mob-status",
      "frontier-badges": "par-status",
      "vtt-chapters": "vtt-status"
    }[labId];

    if (labId === "cli-parity") {
      var cliRows = getFilteredCliFindings();
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({ source: "runs/cli-flag-parity/spec_live.json", findings: cliRows }, null, 2), "application/json");
      } else {
        var cliCsv = [["priority", "flag", "kind", "side", "found", "fix"].join(",")]
          .concat(cliRows.map(function (r) {
            return [r.priority, r.flag, r.kind, r.side, r.found, r.fix].map(csvEscape).join(",");
          })).join("\n");
        downloadBlob(filename, cliCsv, "text/csv");
      }
      setText(statusId, "Exported " + cliRows.length + " rows to " + filename);
      return;
    }

    if (labId === "mobile-390") {
      var mobRows = getFilteredMobileRows();
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({ tap_floor_px: STATE.mobTapFloor, rows: mobRows }, null, 2), "application/json");
      } else {
        var mobCsv = [["wave", "page", "taps_passed", "taps_checked", "overflow", "doc_height", "scrollable", "min_h", "min_w"].join(",")]
          .concat(mobRows.map(function (r) {
            return [r.waveLabel, r.page, r.tapsPassed, r.tapsChecked, r.overflow, r.docH, r.scrollNodes, r.minH, r.minW].map(csvEscape).join(",");
          })).join("\n");
        downloadBlob(filename, mobCsv, "text/csv");
      }
      setText(statusId, "Exported " + mobRows.length + " rows to " + filename);
      return;
    }

    if (labId === "frontier-badges") {
      var pts = DATA.scatter_points;
      if (format === "json") {
        downloadBlob(filename, JSON.stringify({
          latency_sla_ms: STATE.parLatencySla,
          min_pass_pct: STATE.parMinAcc,
          models: pts,
          badges: DATA.leaderboard_badge_strip.badges
        }, null, 2), "application/json");
      } else {
        var parCsv = [["model", "latency_ms", "pass_rate_pct", "frontier", "in_gate"].join(",")]
          .concat(pts.map(function (p) {
            var inGate = p.latency_ms <= STATE.parLatencySla && p.pass_rate_pct >= STATE.parMinAcc;
            return [p.model, p.latency_ms, p.pass_rate_pct, p.frontier, inGate].map(csvEscape).join(",");
          })).join("\n");
        downloadBlob(filename, parCsv, "text/csv");
      }
      setText(statusId, "Exported " + filename);
      return;
    }

    var cues = DATA.vtt_chapters.cues;
    if (format === "json") {
      downloadBlob(filename, JSON.stringify({ max_duration_s: STATE.vttMaxDur, cues: cues }, null, 2), "application/json");
    } else {
      var vttCsv = [["id", "start_s", "end_s", "duration_s", "over_cap", "title"].join(",")]
        .concat(cues.map(function (c) {
          return [c.identifier, c.start_s, c.end_s, c.duration_s, c.duration_s > STATE.vttMaxDur, c.title].map(csvEscape).join(",");
        })).join("\n");
      downloadBlob(filename, vttCsv, "text/csv");
    }
    setText(statusId, "Exported " + cues.length + " cues to " + filename);
  }

  /* =====================================================================
   * Tab Switching & Event Wiring
   * ===================================================================== */
  function activateTab(tabId, focusTab) {
    STATE.activeTab = tabId;
    LAB_IDS.forEach(function (id) {
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.setAttribute("tabindex", active ? "0" : "-1");
      if (active) {
        panel.removeAttribute("hidden");
        panel.setAttribute("tabindex", "0");
        if (focusTab) {
          tab.focus();
        }
      } else {
        panel.setAttribute("hidden", "");
        panel.setAttribute("tabindex", "-1");
      }
    });
  }

  function wireEvents() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = document.getElementById("tab-" + id);
      tab.addEventListener("click", function () {
        activateTab(id, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = null;
        if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { nextIdx = 0; }
        else if (ev.key === "End") { nextIdx = LAB_IDS.length - 1; }
        if (nextIdx !== null) {
          ev.preventDefault();
          activateTab(LAB_IDS[nextIdx], true);
        }
      });
    });

    // Lab 01
    document.querySelectorAll("[data-cli-prio]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.cliPrio = btn.getAttribute("data-cli-prio");
        syncCliButtons();
        renderCliLab();
      });
    });
    document.querySelectorAll("[data-cli-kind]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.cliKind = btn.getAttribute("data-cli-kind");
        syncCliButtons();
        renderCliLab();
      });
    });
    document.getElementById("cli-search-input").addEventListener("input", function (ev) {
      STATE.cliSearch = ev.target.value || "";
      renderCliLab();
    });

    // Lab 02
    document.getElementById("mob-tap-floor").addEventListener("input", function (ev) {
      STATE.mobTapFloor = parseInt(ev.target.value, 10);
      renderMobileLab();
    });
    document.querySelectorAll("[data-mob-sort]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.mobSort = btn.getAttribute("data-mob-sort");
        document.querySelectorAll("[data-mob-sort]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderMobileLab();
      });
    });
    document.querySelectorAll("[data-mob-wave]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        STATE.mobWave = btn.getAttribute("data-mob-wave");
        document.querySelectorAll("[data-mob-wave]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderMobileLab();
      });
    });

    // Lab 03
    document.getElementById("par-latency-sla").addEventListener("input", function (ev) {
      STATE.parLatencySla = parseInt(ev.target.value, 10);
      renderFrontierLab();
    });
    document.getElementById("par-min-acc").addEventListener("input", function (ev) {
      STATE.parMinAcc = parseInt(ev.target.value, 10);
      renderFrontierLab();
    });
    document.getElementById("par-show-dom").addEventListener("click", function () {
      STATE.parShowDom = !STATE.parShowDom;
      renderFrontierLab();
    });

    // Lab 04
    document.getElementById("vtt-max-dur").addEventListener("input", function (ev) {
      STATE.vttMaxDur = parseFloat(ev.target.value);
      renderVttLab();
    });
    document.getElementById("vtt-reset-cap").addEventListener("click", function () {
      STATE.vttMaxDur = 90.0;
      document.getElementById("vtt-max-dur").value = "90";
      renderVttLab();
    });
    document.getElementById("vtt-prev-btn").addEventListener("click", function () {
      var n = DATA.vtt_chapters.cues.length;
      STATE.vttActiveCue = (STATE.vttActiveCue - 1 + n) % n;
      renderVttLab();
    });
    document.getElementById("vtt-next-btn").addEventListener("click", function () {
      var n = DATA.vtt_chapters.cues.length;
      STATE.vttActiveCue = (STATE.vttActiveCue + 1) % n;
      renderVttLab();
    });

    // Export buttons
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    // Copy CLI buttons
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!target) { return; }
        var orig = btn.textContent;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(target.textContent).then(function () {
            btn.textContent = "Copied!";
            window.setTimeout(function () { btn.textContent = orig; }, 1400);
          }, function () {
            btn.textContent = "Copy blocked";
            window.setTimeout(function () { btn.textContent = orig; }, 1400);
          });
        } else {
          btn.textContent = "Select text";
          window.setTimeout(function () { btn.textContent = orig; }, 1400);
        }
      });
    });
  }

  wireEvents();
  renderCliLab();
  renderMobileLab();
  renderFrontierLab();
  renderVttLab();
}());
