// svg-css-print-a11y-lab.js — Zero-CDN offline interactive engine for
// site/svg-css-print-a11y-lab.html (PF-38 / W81-2).
// Uses createElement, createElementNS, and textContent exclusively.
// Zero HTML sinks, zero inline CSS mutations, zero external CDNs.
// Formula-safe CSV and JSON Blob export.
(function () {
  "use strict";

  var DATA = window.SVG_CSS_PRINT_A11Y_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    line: "#233046",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var LAB_IDS = ["svg-aria", "css-contrast", "outline-a11y", "print-rollup"];

  var state = {
    saFilter: "all",
    saSearch: "",
    saBudget: 15000,
    ccFilter: "all",
    ccSearch: "",
    ccRatio: 4.5,
    oaFilter: "all",
    oaSearch: "",
    oaCap: 30,
    prFilter: "all",
    prSearch: ""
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
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clear(node) {
    if (!node) { return; }
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function byId(id) {
    return document.getElementById(id);
  }

  function fmtInt(n) {
    return Math.round(Number(n) || 0).toLocaleString("en-US");
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    return str.length <= maxLen ? str : str.slice(0, maxLen - 1) + "\u2026";
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "scp-svg",
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    return svg;
  }

  function renderKpis(containerId, items) {
    var box = byId(containerId);
    if (!box) { return; }
    clear(box);
    items.forEach(function (it) {
      var cls = "scp-kpi-val" + (it.tone ? " scp-kpi-val--" + it.tone : "");
      var card = el("div", { class: "scp-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "scp-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  function populateTable(bodyId, countId, rows, toneFn) {
    var body = byId(bodyId);
    var countEl = byId(countId);
    if (countEl) { countEl.textContent = String(rows.length); }
    if (!body) { return; }
    clear(body);
    if (!rows.length) {
      var trEmpty = el("tr");
      trEmpty.appendChild(el("td", { colspan: "5", class: "scp-empty" }, "No rows match the active filter and search query."));
      body.appendChild(trEmpty);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      var tClass = toneFn ? toneFn(r.c2 || r.c1) : "";
      tr.appendChild(el("td", { class: "scp-mono" }, r.c1));
      tr.appendChild(el("td", { class: tClass }, r.c2));
      var td3 = el("td");
      td3.appendChild(el("code", null, r.c3));
      tr.appendChild(td3);
      tr.appendChild(el("td", { class: "scp-mono" }, r.c4));
      tr.appendChild(el("td", null, r.c5));
      body.appendChild(tr);
    });
  }

  function severityTone(val) {
    var s = String(val || "").toUpperCase();
    if (s.indexOf("ERROR") !== -1 || s.indexOf("FAIL") !== -1 || s === "E1" || s === "E2" || s === "R3") {
      return "scp-pill-err";
    }
    if (s.indexOf("WARN") !== -1 || s.indexOf("ADVISORY") !== -1) {
      return "scp-pill-warn";
    }
    if (s.indexOf("FIXTURE") !== -1) {
      return "scp-pill-fix";
    }
    if (s.indexOf("CLEAN") !== -1 || s.indexOf("PASS") !== -1 || s.indexOf("OK") !== -1 || s.indexOf("LIVE") !== -1) {
      return "scp-pill-live";
    }
    return "";
  }

  function matchesSearch(q, parts) {
    if (!q) { return true; }
    var needle = q.trim().toLowerCase();
    if (!needle) { return true; }
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  // Formula-safe CSV / JSON export
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      s = '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function triggerDownload(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  var lastRows = {
    "svg-aria": [],
    "css-contrast": [],
    "outline-a11y": [],
    "print-rollup": []
  };

  function exportLab(labId, fmt) {
    var rows = lastRows[labId] || [];
    var statusMap = {
      "svg-aria": "sa-status",
      "css-contrast": "cc-status",
      "outline-a11y": "oa-status",
      "print-rollup": "pr-status"
    };
    var fname = "pf38-" + labId + "." + fmt;
    if (fmt === "csv") {
      var lines = ["col1,col2,col3,col4,col5"];
      rows.forEach(function (r) {
        lines.push([csvCell(r.c1), csvCell(r.c2), csvCell(r.c3), csvCell(r.c4), csvCell(r.c5)].join(","));
      });
      triggerDownload(fname, lines.join("\n") + "\n", "text/csv;charset=utf-8");
    } else {
      var payload = {
        schema: DATA.schema,
        feature_id: DATA.feature_id,
        lab: labId,
        row_count: rows.length,
        rows: rows.map(function (r) {
          return { source: r.c1, severity: r.c2, key: r.c3, target: r.c4, detail: r.c5 };
        })
      };
      triggerDownload(fname, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    }
    setStatus(statusMap[labId], "Exported " + rows.length + " rows as " + fname);
  }

  // Shared Horizontal Bar Chart
  function renderHBarSvg(containerId, titleText, items, opts) {
    var box = byId(containerId);
    if (!box) { return; }
    clear(box);
    var cfg = opts || {};
    var w = 560;
    var rowH = cfg.rowH || 28;
    var topPad = 24;
    var botPad = 30;
    var leftPad = cfg.leftPad || 178;
    var rightPad = 76;
    var chartW = w - leftPad - rightPad;
    var h = Math.max(170, topPad + botPad + items.length * rowH);
    var maxVal = cfg.maxVal || Math.max(1, items.reduce(function (m, it) {
      return Math.max(m, it.value + (it.value2 || 0));
    }, 1));

    var svg = makeSvg(w, h, titleText);
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var ticks = 4;
    for (var i = 0; i <= ticks; i++) {
      var frac = i / ticks;
      var gx = leftPad + frac * chartW;
      svg.appendChild(svgEl("line", {
        x1: gx, y1: topPad - 4, x2: gx, y2: h - botPad + 2,
        stroke: COLORS.line, "stroke-width": 1
      }));
      var rawTick = maxVal * frac;
      var tickVal = cfg.decimals ? rawTick.toFixed(cfg.decimals) : String(Math.round(rawTick));
      svg.appendChild(svgEl("text", {
        x: gx, y: h - 10, fill: COLORS.fg3, "font-size": 10,
        "text-anchor": "middle", "font-family": "monospace"
      }, tickVal + (cfg.tickSuffix || "")));
    }

    items.forEach(function (it, idx) {
      var y = topPad + idx * rowH;
      var barW = Math.max(0, Math.min(1, it.value / maxVal) * chartW);
      svg.appendChild(svgEl("text", {
        x: leftPad - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5,
        "text-anchor": "end", "font-family": "monospace"
      }, trunc(it.label, cfg.labelMax || 24)));
      svg.appendChild(svgEl("rect", {
        x: leftPad, y: y + 3, width: chartW, height: 15, rx: 4,
        fill: "#121a28"
      }));
      if (it.value2 !== undefined && it.value2 > 0) {
        var barW2 = Math.max(0, Math.min(1, (it.value + it.value2) / maxVal) * chartW);
        svg.appendChild(svgEl("rect", {
          x: leftPad, y: y + 3, width: barW2, height: 15, rx: 4,
          fill: it.color2 || COLORS.am
        }));
      }
      svg.appendChild(svgEl("rect", {
        x: leftPad, y: y + 3, width: barW, height: 15, rx: 4,
        fill: it.color || COLORS.em
      }));
      svg.appendChild(svgEl("text", {
        x: leftPad + chartW + 8, y: y + 14, fill: COLORS.fg, "font-size": 10.5,
        "text-anchor": "start", "font-family": "monospace"
      }, it.valLabel || String(it.value)));
    });

    if (cfg.threshold !== undefined) {
      var tx = leftPad + Math.max(0, Math.min(1, cfg.threshold / maxVal) * chartW);
      svg.appendChild(svgEl("line", {
        x1: tx, y1: topPad - 8, x2: tx, y2: h - botPad + 2,
        stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3"
      }));
      svg.appendChild(svgEl("text", {
        x: tx, y: 12, fill: COLORS.am, "font-size": 10,
        "text-anchor": tx > w - 120 ? "end" : "middle", "font-family": "monospace"
      }, cfg.thresholdLabel || ("cap " + cfg.threshold)));
    }

    box.appendChild(svg);
  }

  // ---- LAB 01: SVG ARIA Hygiene (W161) & ViewBox Budget ----
  function renderSvgAriaLab() {
    var w161 = DATA.live_cli_snapshots.svg_aria_w161;
    var vb = DATA.live_cli_snapshots.svg_viewbox_budget;
    var cap = state.saBudget;

    var inlineOver = vb.findings.filter(function (f) {
      if (f.law !== "over_budget" || f.detail.indexOf("chars") === -1) { return false; }
      var m = /(\d+)\s+chars/.exec(f.detail);
      return m ? Number(m[1]) > cap : false;
    }).length;

    var badge = byId("sa-status-badge");
    if (badge) {
      badge.textContent = inlineOver + " INLINE > " + fmtInt(cap) + " CHARS";
    }

    renderKpis("sa-kpis", [
      { value: w161.census.svg_live + "/" + w161.census.svg_total, label: "W161 live SVGs (0 unnamed)", tone: "em" },
      { value: w161.census.html_files_with_svg + " files", label: "HTML files with inline SVGs", tone: "cy" },
      { value: vb.svg_files + " files", label: fmtInt(Math.round(vb.svg_file_bytes / 1024)) + " KiB SVG assets", tone: "pu" },
      { value: vb.summary.advisories + "A / " + vb.summary.errors + "E", label: "ViewBox/budget advisories", tone: "am" }
    ]);

    var roleItems = [
      { label: "aria-hidden=true", value: w161.census_hist.decorative_claim["aria-hidden=true"] || 0, color: COLORS.cy },
      { label: "aria-label named", value: w161.census_hist.name_source["aria-label"] || 0, color: COLORS.em },
      { label: "role=img", value: w161.census_hist.role.img || 0, color: COLORS.em },
      { label: "exposed prim names", value: w161.census.name_attrs_on_exposed_primitives || 0, color: COLORS.pu },
      { label: "<title> on svg root", value: w161.census.title_on_svg_root || 0, color: COLORS.am },
      { label: "role=group", value: w161.census_hist.role.group || 0, color: COLORS.pu },
      { label: "unnamed live SVGs", value: w161.census.svg_live_unnamed || 0, color: COLORS.rd }
    ];
    renderHBarSvg("sa-roles-svg", "W161 live SVG ARIA role and naming distribution", roleItems, {
      maxVal: 200, leftPad: 158
    });

    var topBarItems = [
      { label: "architecture-map.html", value: 16799, color: 16799 > cap ? COLORS.rd : COLORS.em, valLabel: "16,799c" },
      { label: "mutation_kill_map (scaled)", value: Math.round(151920 / 10), color: COLORS.am, valLabel: "151.9 KB" },
      { label: "jepa_clutter_cmp (scaled)", value: Math.round(120375 / 10), color: COLORS.am, valLabel: "120.4 KB" },
      { label: "File cap / 10 (equiv)", value: 12000, color: COLORS.cy, valLabel: "120.0 KB" },
      { label: "Avg inline block (x20)", value: Math.round((vb.inline_chars / vb.inline_blocks) * 20), color: COLORS.em, valLabel: Math.round(vb.inline_chars / vb.inline_blocks) + "c avg" }
    ];
    renderHBarSvg("sa-budget-svg", "SVG inline character budget versus largest file advisories", topBarItems, {
      maxVal: 24000, threshold: cap, thresholdLabel: fmtInt(cap) + "c cap", leftPad: 176
    });

    var rows = [];
    rows.push({
      bucket: "w161", c1: "W161 LIVE", c2: "CLEAN", c3: "svg_live_named",
      c4: w161.census.svg_live + "/" + w161.census.svg_total,
      c5: "All live inline SVGs named across " + w161.census.html_files_with_svg + " HTML files; 0 errors, 0 advisories, 0 in <template>."
    });
    rows.push({
      bucket: "w161", c1: "W161 LIVE", c2: "CLEAN", c3: "decorative_claim",
      c4: String(w161.census_hist.decorative_claim["aria-hidden=true"] || 0),
      c5: "Decorative inline SVGs marked aria-hidden=true; 66 carry explicit aria-label."
    });
    rows.push({
      bucket: "w161", c1: "W161 LIVE", c2: "CLEAN", c3: "title_on_svg_root",
      c4: String(w161.census.title_on_svg_root || 0),
      c5: "Direct <title> children on root <svg>; 0 buried in unrendered subtrees."
    });

    vb.findings.forEach(function (f) {
      var b = f.law === "over_budget" ? "over_budget" : "viewbox";
      var note = f.detail;
      if (f.law === "over_budget" && f.detail.indexOf("chars") !== -1) {
        var m = /(\d+)\s+chars/.exec(f.detail);
        var val = m ? Number(m[1]) : 0;
        note = val + " chars vs simulated cap " + fmtInt(cap) + " (" + (val > cap ? "OVER CAP" : "WITHIN CAP") + ")";
      }
      rows.push({
        bucket: b, c1: "VIEWBOX", c2: "ADVISORY", c3: f.law,
        c4: trunc(f.where, 38), c5: note
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.saFilter !== "all" && r.bucket !== state.saFilter) { return false; }
      return matchesSearch(state.saSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["svg-aria"] = filtered;
    populateTable("sa-table-body", "sa-table-count", filtered, severityTone);
  }

  // ---- LAB 02: Unused CSS-Var (W306), Font-Stack & Color-Contrast Matrix ----
  function renderCssContrastLab() {
    var w306 = DATA.live_cli_snapshots.css_unused_var_w306;
    var w275 = DATA.live_cli_snapshots.css_fontstack_w275;
    var ccLive = DATA.live_cli_snapshots.color_token_contrast;
    var ccFx = DATA.color_contrast_audit;
    var floor = state.ccRatio;

    var fxPairs = [
      { label: ".page (fg-primary)", value: 16.02, valLabel: "16.02:1" },
      { label: ".card (fg-muted)", value: 6.86, valLabel: "6.86:1" },
      { label: ".footer (fg-dim)", value: 3.91, valLabel: "3.91:1" },
      { label: ".badge (--fg-ghost)", value: 0, valLabel: "undef" }
    ].map(function (it) {
      if (it.value === 0) {
        it.color = COLORS.pu;
      } else {
        it.color = it.value >= floor ? COLORS.em : COLORS.rd;
      }
      return it;
    });

    var passCnt = fxPairs.filter(function (it) { return it.value >= floor; }).length;
    var badge = byId("cc-status-badge");
    if (badge) {
      badge.textContent = passCnt + "/3 COMPUTED >= " + floor.toFixed(1) + ":1";
    }

    renderKpis("cc-kpis", [
      { value: w306.counts.dead + " / " + w306.counts.declared, label: "W306 dead CSS vars (25 depth-0)", tone: "rd" },
      { value: w275.distinct_stacks + " stacks", label: w275.decls_total + " decls · 665 warns", tone: "am" },
      { value: fmtInt(ccLive.pairs_measured) + " pairs", label: ccLive.errors + " raw E (uncomposited)", tone: "cy" },
      { value: ccFx.findings.length + "F / " + ccFx.advisories.length + "A", label: "contrast fixture (" + passCnt + "/3 >= " + floor.toFixed(1) + ")", tone: "pu" }
    ]);

    renderHBarSvg("cc-fixture-svg", "Synthetic color contrast fixture pairs against WCAG floor", fxPairs, {
      maxVal: 18, threshold: floor, thresholdLabel: "floor " + floor.toFixed(1) + ":1", leftPad: 158
    });

    var stackItems = w275.top_stacks.slice(0, 7).map(function (s, idx) {
      return {
        label: s.stack,
        value: s.count,
        color: idx === 0 ? COLORS.cy : (idx < 3 ? COLORS.em : COLORS.pu),
        valLabel: s.count + "x"
      };
    });
    renderHBarSvg("cc-font-svg", "Top W275 CSS font-family stacks across 178 files", stackItems, {
      leftPad: 178, labelMax: 24
    });

    var rows = [];
    w306.dead_tokens.forEach(function (t) {
      rows.push({
        bucket: "w306", c1: "W306 LIVE", c2: "ERROR", c3: "U1_dead_token",
        c4: t.path + ":" + t.line, c5: t.detail
      });
    });
    ccFx.findings.forEach(function (f) {
      rows.push({
        bucket: "fixture", c1: "FIXTURE", c2: "ERROR", c3: f.law,
        c4: "line " + f.line, c5: f.detail
      });
    });
    ccFx.advisories.forEach(function (a) {
      rows.push({
        bucket: "fixture", c1: "FIXTURE", c2: "ADVISORY", c3: a.law,
        c4: "line " + a.line, c5: a.detail
      });
    });
    w275.top_stacks.forEach(function (s) {
      rows.push({
        bucket: "fontstack", c1: "W275 LIVE", c2: "LIVE", c3: "font-family",
        c4: s.count + " decls", c5: s.stack
      });
    });
    ccLive.sample_errors.forEach(function (e) {
      rows.push({
        bucket: "live-contrast", c1: "WCAG LIVE", c2: e.code, c3: "uncomposited",
        c4: e.where, c5: e.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.ccFilter !== "all" && r.bucket !== state.ccFilter) { return false; }
      return matchesSearch(state.ccSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["css-contrast"] = filtered;
    populateTable("cc-table-body", "cc-table-count", filtered, severityTone);
  }

  // ---- LAB 03: Heading-Outline, Landmarks, Iframe-Sandbox & Focus-Trap ----
  function renderOutlineA11yLab() {
    var ho = DATA.heading_outline_audit;
    var df = DATA.dialog_focus_trap_clean;
    var ifr = DATA.live_cli_snapshots.iframe_sandbox;
    var lr = DATA.live_cli_snapshots.landmark_role;
    var lc = DATA.live_cli_snapshots.landmark_count;
    var fav = DATA.live_cli_snapshots.favicon_link;
    var dup = DATA.live_cli_snapshots.dup_desc;
    var cap = state.oaCap;

    var anomItems = [
      { label: "Fav A3 no sizes=any", value: fav.by_law.A3_svg_missing_sizes_any || 0, color: (fav.by_law.A3_svg_missing_sizes_any || 0) > cap ? COLORS.am : COLORS.em },
      { label: "Dup-desc L2 / L1", value: dup.by_id.L2 || 0, color: COLORS.cy },
      { label: "Dup-desc L1", value: dup.by_id.L1 || 0, color: COLORS.cy },
      { label: "AN2 no banner", value: lc.anomalies_by_code.AN2 || 0, color: (lc.anomalies_by_code.AN2 || 0) > cap ? COLORS.am : COLORS.em },
      { label: "Fav A2 no .ico", value: fav.by_law.A2_no_ico_fallback || 0, color: (fav.by_law.A2_no_ico_fallback || 0) > cap ? COLORS.am : COLORS.em },
      { label: "AN3 multi-nav", value: lc.anomalies_by_code.AN3 || 0, color: (lc.anomalies_by_code.AN3 || 0) > cap ? COLORS.am : COLORS.em },
      { label: "AN1 no main / R2", value: lc.anomalies_by_code.AN1 || 0, color: (lc.anomalies_by_code.AN1 || 0) > cap ? COLORS.rd : COLORS.em },
      { label: "R3 role mismatch", value: lr.counts.R3 || 0, color: COLORS.rd }
    ];

    var overCap = anomItems.filter(function (it) { return it.value > cap; }).length;
    var badge = byId("oa-status-badge");
    if (badge) {
      badge.textContent = overCap + "/8 BUCKETS > " + cap + " CAP";
    }

    renderKpis("oa-kpis", [
      { value: ifr.clean_pages + "/" + ifr.files_scanned, label: "Iframe sandbox clean (0 iframes)", tone: "em" },
      { value: lr.gate_errors + " R3 / " + lr.counts.R2 + " R2", label: "Landmark role audit (74 C1)", tone: "rd" },
      { value: fav.counts.advisories + "A / " + fav.counts.errors + "E", label: "Favicon link advisories (1 miss)", tone: "am" },
      { value: ho.findings.length + "F / " + df.findings_total + "F", label: "Outline (2F) vs focus-trap (0F)", tone: "pu" }
    ]);

    var roleData = Object.keys(lr.per_role).sort(function (a, b) {
      return lr.per_role[b] - lr.per_role[a];
    }).map(function (k) {
      return {
        label: "role=" + k,
        value: lr.per_role[k],
        color: COLORS.cy
      };
    });
    renderHBarSvg("oa-roles-svg", "HTML landmark role declarations across 121 site pages", roleData, {
      leftPad: 148
    });

    renderHBarSvg("oa-anoms-svg", "Landmark anomalies, favicon advisories, dup-desc and R3 counts", anomItems, {
      maxVal: 130, threshold: cap, thresholdLabel: "cap " + cap, leftPad: 162
    });

    var rows = [];
    ho.findings.forEach(function (f) {
      rows.push({
        bucket: "fixtures", c1: "FIXTURE", c2: "ERROR", c3: f.law + " (" + f.kind + ")",
        c4: f.file + ":" + f.line, c5: f.detail
      });
    });
    df.page_reports.forEach(function (pr) {
      pr.rows.forEach(function (r) {
        rows.push({
          bucket: "fixtures", c1: "FIXTURE", c2: "CLEAN", c3: "role=" + r.role,
          c4: pr.file + ":" + r.line,
          c5: "aria-modal=" + r.aria_modal + ", labelledby=" + r.labelled_by + ", " + r.focusable_descendants + " focusable, " + r.close_controls + " close control."
        });
      });
    });

    rows.push({
      bucket: "landmarks", c1: "IFRAME LIVE", c2: "CLEAN", c3: "sandbox_contract",
      c4: ifr.clean_pages + "/" + ifr.files_scanned,
      c5: "0 <iframe> tags across all 121 HTML pages; 0 remote iframes."
    });
    lr.r3_findings.forEach(function (f) {
      rows.push({
        bucket: "landmarks", c1: "LANDMARK", c2: "ERROR", c3: f.code + " " + f.law,
        c4: f.page + ":" + f.line, c5: f.element + " — " + f.detail
      });
    });
    lr.r2_sample.forEach(function (f) {
      rows.push({
        bucket: "landmarks", c1: "LANDMARK", c2: "ADVISORY", c3: f.code + " generic_role",
        c4: f.page + ":" + f.line, c5: f.element + " — prefer semantic <section>."
      });
    });
    Object.keys(lc.anomalies_by_code).forEach(function (code) {
      rows.push({
        bucket: "landmarks", c1: "CENSUS", c2: "ADVISORY", c3: code,
        c4: lc.anomalies_by_code[code] + " pages", c5: "Landmark-count census anomaly (" + lc.verdict + ")."
      });
    });

    Object.keys(fav.by_law).forEach(function (law) {
      rows.push({
        bucket: "icons-meta", c1: "FAVICON", c2: "ADVISORY", c3: law,
        c4: fav.by_law[law] + " hits", c5: fav.pages_without_icon_links + " page lacks icon links (site/page.html)."
      });
    });
    dup.error_pages.forEach(function (e) {
      rows.push({
        bucket: "icons-meta", c1: "DUP-DESC", c2: e.level.toUpperCase(), c3: e.id,
        c4: e.page, c5: e.detail
      });
    });
    rows.push({
      bucket: "icons-meta", c1: "DUP-DESC", c2: "ADVISORY", c3: "L1 / L2",
      c4: (dup.by_id.L1 || 0) + " / " + (dup.by_id.L2 || 0),
      c5: "Length-bound advisories across 121 HTML pages (0 duplicate title groups)."
    });

    var filtered = rows.filter(function (r) {
      if (state.oaFilter !== "all" && r.bucket !== state.oaFilter) { return false; }
      return matchesSearch(state.oaSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["outline-a11y"] = filtered;
    populateTable("oa-table-body", "oa-table-count", filtered, severityTone);
  }

  // ---- LAB 04: Print-Media Rules & Site-Audit Rollup Deck ----
  function renderPrintRollupLab() {
    var pm = DATA.print_media_rules_audit;
    var ro = DATA.live_cli_snapshots.site_audit_rollup;
    var scripts = DATA.parity_scripts;

    renderKpis("pr-kpis", [
      { value: pm.counts.findings + "F / " + pm.counts.advisories + "A", label: "print-media-rules-audit.json (3 CSS)", tone: "pu" },
      { value: ro.combined.failed + "F / " + ro.combined.advisories + "A", label: "6-member site-audit rollup (rc=1)", tone: "rd" },
      { value: scripts.length + " CLIs", label: fmtInt(DATA.parity_scripts_lines_total) + " lines · 250 KiB", tone: "cy" },
      { value: fmtInt(DATA.sources_total_bytes) + " B", label: "4 read-only fixture reports", tone: "em" }
    ]);

    var printItems = Object.keys(pm.by_kind).sort(function (a, b) {
      return pm.by_kind[b] - pm.by_kind[a];
    }).slice(0, 9).map(function (k) {
      return {
        label: k,
        value: pm.by_kind[k],
        color: (k.indexOf("empty") !== -1 || k.indexOf("alias") !== -1 || k.indexOf("globally") !== -1 || k.indexOf("visibility") !== -1) ? COLORS.am : COLORS.rd
      };
    });
    renderHBarSvg("pr-print-svg", "Print-media fixture findings and advisories by kind", printItems, {
      leftPad: 186, labelMax: 24
    });

    var rollupItems = ro.members.map(function (m) {
      return {
        label: m.member,
        value: m.failed,
        value2: m.advisories,
        color: m.failed > 0 ? COLORS.rd : COLORS.em,
        color2: COLORS.am,
        valLabel: m.failed + "F/" + m.advisories + "A"
      };
    });
    renderHBarSvg("pr-rollup-svg", "Six-member site-audit rollup failed and advisory counts", rollupItems, {
      leftPad: 140
    });

    var filteredScripts = scripts.filter(function (s) {
      if (state.prFilter !== "all" && s.dir !== state.prFilter) { return false; }
      return matchesSearch(state.prSearch, [s.name, s.dir, s.wave, s.purpose, s.command]);
    });

    var grid = byId("pr-cli-cards");
    if (grid) {
      clear(grid);
      filteredScripts.forEach(function (s) {
        var card = el("article", { class: "scp-cli-card" });
        var head = el("div", { class: "scp-cli-head" });
        var metaWrap = el("div");
        metaWrap.appendChild(el("h3", { class: "scp-cli-title" }, s.name));
        metaWrap.appendChild(el("p", { class: "scp-cli-meta" }, s.dir + "/ · " + s.wave + " · " + s.lines + " lines · " + fmtInt(s.bytes) + " B"));
        var copyBtn = el("button", { type: "button", class: "scp-cli-copy", "data-cmd": s.command }, "Copy CLI");
        head.appendChild(metaWrap);
        head.appendChild(copyBtn);
        card.appendChild(head);
        card.appendChild(el("p", { class: "scp-cli-desc" }, s.purpose));
        card.appendChild(el("pre", { class: "scp-cli-cmd" }, s.command));
        grid.appendChild(card);
      });
    }

    var rows = [];
    pm.findings.forEach(function (f) {
      rows.push({
        bucket: "print", c1: "PRINT FIX", c2: f.file, c3: f.kind,
        c4: f.line ? "line " + f.line : "scope", c5: f.detail
      });
    });
    pm.advisories.forEach(function (a) {
      rows.push({
        bucket: "print", c1: "PRINT ADV", c2: a.file, c3: a.kind,
        c4: a.line ? "line " + a.line : "scope", c5: a.detail
      });
    });
    ro.members.forEach(function (m) {
      rows.push({
        bucket: "rollup", c1: "ROLLUP", c2: m.member, c3: m.rc === 0 ? "PASS" : "FAIL",
        c4: m.failed + "F / " + m.advisories + "A", c5: m.label
      });
    });
    filteredScripts.forEach(function (s) {
      rows.push({
        bucket: "cli", c1: "CLI", c2: s.dir + "/" + s.name, c3: s.wave,
        c4: s.lines + "L / " + fmtInt(s.bytes) + "B", c5: s.purpose
      });
    });

    var filteredRows = rows.filter(function (r) {
      if (r.bucket === "cli") { return true; }
      return matchesSearch(state.prSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["print-rollup"] = filteredRows;
    populateTable("pr-table-body", "pr-table-count", filteredRows, severityTone);
  }

  // ---- Print-Only Brief Tables ----
  function renderPrintBrief() {
    var rBody = byId("print-reports-body");
    if (rBody) {
      clear(rBody);
      [
        ["color-contrast-audit.json", "1,065 B", String(DATA.color_contrast_audit.findings.length), String(DATA.color_contrast_audit.advisories.length)],
        ["heading-outline-audit.json", "1,633 B", String(DATA.heading_outline_audit.findings.length), "0"],
        ["print-media-rules-audit.json", "4,550 B", String(DATA.print_media_rules_audit.findings.length), String(DATA.print_media_rules_audit.advisories.length)],
        ["dialog-focus-trap-clean.json", "654 B", "0", "0"]
      ].forEach(function (row) {
        var tr = el("tr");
        row.forEach(function (cell) { tr.appendChild(el("td", null, cell)); });
        rBody.appendChild(tr);
      });
    }

    var gBody = byId("print-gates-body");
    if (gBody) {
      clear(gBody);
      var w161 = DATA.live_cli_snapshots.svg_aria_w161;
      var w306 = DATA.live_cli_snapshots.css_unused_var_w306;
      var ifr = DATA.live_cli_snapshots.iframe_sandbox;
      var lr = DATA.live_cli_snapshots.landmark_role;
      var ro = DATA.live_cli_snapshots.site_audit_rollup;
      [
        ["W161 SVG ARIA", w161.census.svg_live + "/" + w161.census.svg_total + " named", "CLEAN"],
        ["W306 Unused Vars", w306.counts.dead + " dead / " + w306.counts.declared, "7 U1"],
        ["Iframe Sandbox", ifr.clean_pages + "/" + ifr.files_scanned + " (0 iframes)", "CLEAN"],
        ["Landmark Roles", lr.gate_errors + " R3 / " + lr.counts.R2 + " R2", "REVIEW"],
        ["Site-Audit Rollup", ro.combined.failed + "F / " + ro.combined.advisories + "A", "RC=1"]
      ].forEach(function (row) {
        var tr = el("tr");
        row.forEach(function (cell) { tr.appendChild(el("td", null, cell)); });
        gBody.appendChild(tr);
      });
    }
  }

  // ---- Accessible Tab Switching ----
  function activateTab(tabId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var tab = byId("tab-" + id);
      var panel = byId("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) { tab.focus(); }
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

  function wireTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = byId("tab-" + id);
      if (!tab) { return; }
      tab.addEventListener("click", function () {
        activateTab(id, false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % LAB_IDS.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = LAB_IDS.length - 1;
        } else {
          return;
        }
        ev.preventDefault();
        activateTab(LAB_IDS[nextIdx], true);
      });
    });
  }

  function wireChipGroup(attr, onPick) {
    var buttons = document.querySelectorAll("[" + attr + "]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        buttons.forEach(function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        onPick(btn.getAttribute(attr));
      });
    });
  }

  function wireEvents() {
    wireTabs();

    wireChipGroup("data-sa-filter", function (v) { state.saFilter = v; renderSvgAriaLab(); });
    byId("sa-search").addEventListener("input", function (ev) { state.saSearch = ev.target.value; renderSvgAriaLab(); });
    byId("sa-budget-slider").addEventListener("input", function (ev) {
      state.saBudget = Number(ev.target.value);
      byId("sa-budget-val").textContent = fmtInt(state.saBudget) + " chars";
      renderSvgAriaLab();
    });

    wireChipGroup("data-cc-filter", function (v) { state.ccFilter = v; renderCssContrastLab(); });
    byId("cc-search").addEventListener("input", function (ev) { state.ccSearch = ev.target.value; renderCssContrastLab(); });
    byId("cc-ratio-slider").addEventListener("input", function (ev) {
      state.ccRatio = Number(ev.target.value);
      byId("cc-ratio-val").textContent = state.ccRatio.toFixed(1) + ":1";
      renderCssContrastLab();
    });

    wireChipGroup("data-oa-filter", function (v) { state.oaFilter = v; renderOutlineA11yLab(); });
    byId("oa-search").addEventListener("input", function (ev) { state.oaSearch = ev.target.value; renderOutlineA11yLab(); });
    byId("oa-cap-slider").addEventListener("input", function (ev) {
      state.oaCap = Number(ev.target.value);
      byId("oa-cap-val").textContent = String(state.oaCap);
      renderOutlineA11yLab();
    });

    wireChipGroup("data-pr-filter", function (v) { state.prFilter = v; renderPrintRollupLab(); });
    byId("pr-search").addEventListener("input", function (ev) { state.prSearch = ev.target.value; renderPrintRollupLab(); });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!target || !target.getAttribute) { return; }
      var cmd = target.getAttribute("data-cmd");
      if (!cmd) { return; }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(cmd).then(function () {
          setStatus("pr-status", "Copied runbook command to clipboard.");
        }, function () {
          setStatus("pr-status", "Clipboard unavailable — select command text directly.");
        });
      } else {
        setStatus("pr-status", "Clipboard unavailable — select command text directly.");
      }
    });
  }

  renderSvgAriaLab();
  renderCssContrastLab();
  renderOutlineA11yLab();
  renderPrintRollupLab();
  renderPrintBrief();
  wireEvents();
}());
