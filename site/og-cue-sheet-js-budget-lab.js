/* ===========================================================================
 * og-cue-sheet-js-budget-lab.js — Zero-CDN offline interactive engine for
 * site/og-cue-sheet-js-budget-lab.html (PF-37 / W79-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Zero HTML sinks, zero inline CSS mutations, zero external CDNs.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.OG_CUE_JS_BUDGET_DATA;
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

  var LAB_IDS = ["og-context", "cue-sheet", "lazy-media", "js-defer-deck"];

  var state = {
    ocFilter: "all",
    ocSearch: "",
    ocGate: 90,
    csFilter: "all",
    csSearch: "",
    csTol: 0,
    lmFilter: "all",
    lmSearch: "",
    lmBudgetKiB: 256,
    jdFilter: "all",
    jdSearch: ""
  };

  /* ---------------- DOM Helpers ---------------- */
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

  function fmtKiB(bytes) {
    return ((Number(bytes) || 0) / 1024).toFixed(1) + " KiB";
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
      class: "ocj-svg",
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
      var cls = "ocj-kpi-val" + (it.tone ? " ocj-kpi-val--" + it.tone : "");
      var card = el("div", { class: "ocj-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "ocj-kpi-lbl" }, it.label));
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
      var tdEmpty = el("td", { colspan: "5", class: "ocj-empty" }, "No rows match the active filter and search query.");
      trEmpty.appendChild(tdEmpty);
      body.appendChild(trEmpty);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      var tClass = toneFn ? toneFn(r.c1) : "";
      tr.appendChild(el("td", { class: tClass }, r.c1));
      tr.appendChild(el("td", { class: "ocj-mono" }, r.c2));
      var td3 = el("td");
      td3.appendChild(el("code", null, r.c3));
      tr.appendChild(td3);
      tr.appendChild(el("td", { class: "ocj-mono" }, r.c4));
      tr.appendChild(el("td", null, r.c5));
      body.appendChild(tr);
    });
  }

  function matchesSearch(q, parts) {
    if (!q) { return true; }
    var needle = q.trim().toLowerCase();
    if (!needle) { return true; }
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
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
    "og-context": [],
    "cue-sheet": [],
    "lazy-media": [],
    "js-defer-deck": []
  };

  function exportLab(labId, fmt) {
    var rows = lastRows[labId] || [];
    var statusMap = {
      "og-context": "oc-status",
      "cue-sheet": "cs-status",
      "lazy-media": "lm-status",
      "js-defer-deck": "jd-status"
    };
    var fname = "pf37-" + labId + "." + fmt;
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
          return { group: r.c1, source: r.c2, key: r.c3, target: r.c4, detail: r.c5 };
        })
      };
      triggerDownload(fname, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    }
    setStatus(statusMap[labId], "Exported " + rows.length + " rows as " + fname);
  }

  /* ---------------- Shared Horizontal Bar Chart ---------------- */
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
    var rightPad = 68;
    var chartW = w - leftPad - rightPad;
    var h = Math.max(170, topPad + botPad + items.length * rowH);
    var maxVal = cfg.maxVal || Math.max(1, items.reduce(function (m, it) { return Math.max(m, it.value); }, 1));

    var svg = makeSvg(w, h, titleText);
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    // Grid lines
    var ticks = 4;
    for (var i = 0; i <= ticks; i++) {
      var frac = i / ticks;
      var gx = leftPad + frac * chartW;
      svg.appendChild(svgEl("line", {
        x1: gx, y1: topPad - 4, x2: gx, y2: h - botPad + 2,
        stroke: COLORS.line, "stroke-width": 1
      }));
      var tickVal = cfg.unit === "%" ? Math.round(maxVal * frac) + "%" : Math.round(maxVal * frac);
      svg.appendChild(svgEl("text", {
        x: gx, y: h - 10, fill: COLORS.fg3, "font-size": 10,
        "text-anchor": "middle", "font-family": "monospace"
      }, String(tickVal) + (cfg.tickSuffix || "")));
    }

    // Bars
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
          fill: it.color2 || COLORS.pu
        }));
      }
      svg.appendChild(svgEl("rect", {
        x: leftPad, y: y + 3, width: barW, height: 15, rx: 4,
        fill: it.color || COLORS.cy
      }));
      svg.appendChild(svgEl("text", {
        x: leftPad + chartW + 8, y: y + 14, fill: COLORS.fg, "font-size": 10.5,
        "text-anchor": "start", "font-family": "monospace"
      }, it.valLabel || String(it.value)));
    });

    // Optional threshold line
    if (cfg.threshold !== undefined) {
      var tx = leftPad + Math.max(0, Math.min(1, cfg.threshold / maxVal) * chartW);
      svg.appendChild(svgEl("line", {
        x1: tx, y1: topPad - 8, x2: tx, y2: h - botPad + 2,
        stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3"
      }));
      svg.appendChild(svgEl("text", {
        x: tx, y: 12, fill: COLORS.am, "font-size": 10,
        "text-anchor": tx > w - 110 ? "end" : "middle", "font-family": "monospace"
      }, cfg.thresholdLabel || ("gate " + cfg.threshold)));
    }

    box.appendChild(svg);
  }

  /* ---------------- LAB 01: OG Context & Twitter Parity ---------------- */
  function buildOgRows() {
    var rows = [];
    var w160 = DATA.live_cli_snapshots.og_image_element_context_w160;
    var w133 = DATA.live_cli_snapshots.html_og_card_dims_w133;
    var w248 = DATA.live_cli_snapshots.social_card_completeness_w248;
    var tw = DATA.og_twitter_meta;
    var fx = DATA.og_card_audit;

    rows.push({
      bucket: "w160", c1: "SITE-AUDIT", c2: "W160 og_ctx", c3: "live_in_head",
      c4: w160.counts.decls_live + "/" + w160.counts.decls_total,
      c5: "All OG image/type/width/height/alt tags live in <head>; 0 inert template/script/noscript tags."
    });
    Object.keys(w160.census.twitter_mirror_hist).forEach(function (prop) {
      var cnt = w160.census.twitter_mirror_hist[prop];
      rows.push({
        bucket: "w160", c1: "SITE-AUDIT", c2: "W160 og_ctx", c3: prop,
        c4: cnt + "/" + w160.counts.pages_with_og_image_domain,
        c5: "Mirror count across 119 pages carrying og:image (120 scanned incl. site/page.html fragment)."
      });
    });

    w133.sample.forEach(function (f) {
      rows.push({
        bucket: "w133", c1: "ADVISORY", c2: "W133 og_dims", c3: f.law,
        c4: f.path + ":" + (f.line || "-"),
        c5: f.detail
      });
    });

    tw.advisories.forEach(function (a) {
      rows.push({
        bucket: "twitter", c1: "SITE-AUDIT", c2: "og-twitter-meta", c3: a.kind,
        c4: a.page + ":" + (a.line || "-"),
        c5: a.detail
      });
    });
    w248.shared_groups.forEach(function (g) {
      rows.push({
        bucket: "twitter", c1: "ADVISORY", c2: "W248 social", c3: g.law + " (" + g.count + "p)",
        c4: trunc(g.pages_preview.join(", "), 42),
        c5: "Shared og:image: " + g.value.replace(/^[^:]+:\/\/[^/]+\//, "")
      });
    });

    fx.findings.forEach(function (f) {
      rows.push({
        bucket: "fixture", c1: "FIXTURE", c2: "og-card-audit", c3: f.law,
        c4: "line " + f.line,
        c5: f.detail + " [" + f.stat + "]"
      });
    });

    return rows;
  }

  function renderOgLab() {
    var w160 = DATA.live_cli_snapshots.og_image_element_context_w160;
    var w133 = DATA.live_cli_snapshots.html_og_card_dims_w133;
    var w248 = DATA.live_cli_snapshots.social_card_completeness_w248;
    var fx = DATA.og_card_audit;
    var nPages = w160.counts.pages_with_og_image_domain;
    var gate = state.ocGate;

    var covItems = [
      { label: "OG in <head> (live)", value: 100.0, valLabel: "100.0%" },
      { label: "twitter:card mirror", value: (w160.census.twitter_mirror_hist["twitter:card"] / nPages) * 100, valLabel: "100.0%" },
      { label: "twitter:image mirror", value: (w160.census.twitter_mirror_hist["twitter:image"] / nPages) * 100, valLabel: ((w160.census.twitter_mirror_hist["twitter:image"] / nPages) * 100).toFixed(1) + "%" },
      { label: "og:image:alt present", value: (w160.census.role_hist.alt / nPages) * 100, valLabel: ((w160.census.role_hist.alt / nPages) * 100).toFixed(1) + "%" },
      { label: "og:image w/h declared", value: (w160.census.role_hist.width / nPages) * 100, valLabel: ((w160.census.role_hist.width / nPages) * 100).toFixed(1) + "%" },
      { label: "twitter:image:alt", value: (w160.census.twitter_mirror_hist["twitter:image:alt"] / nPages) * 100, valLabel: ((w160.census.twitter_mirror_hist["twitter:image:alt"] / nPages) * 100).toFixed(1) + "%" }
    ].map(function (it) {
      it.color = it.value >= gate ? COLORS.em : (it.value >= 50 ? COLORS.am : COLORS.rd);
      return it;
    });

    var passing = covItems.filter(function (it) { return it.value >= gate; }).length;
    var badge = byId("oc-status-badge");
    if (badge) {
      badge.textContent = passing + "/6 METRICS >= " + gate + "%";
    }

    renderKpis("oc-kpis", [
      { value: w160.counts.decls_live + "/" + w160.counts.decls_total, label: "W160 live <head> decls (0 inert)", tone: "em" },
      { value: w133.counts.advisories + "A / " + w133.counts.errors + "E", label: "W133 dims (66 A1 + 66 A2)", tone: "am" },
      { value: w248.public_pages_count + " pages", label: "W248 sitemap clean (9 X1 groups)", tone: "cy" },
      { value: fx.findings.length + "F / " + DATA.og_twitter_meta.advisories.length + "A", label: "OG fixture + live Twitter fallback", tone: "pu" }
    ]);

    renderHBarSvg("oc-coverage-svg", "W160 live OG element context and Twitter mirror coverage percentages", covItems, {
      maxVal: 100, unit: "%", threshold: gate, thresholdLabel: "gate " + gate + "%", leftPad: 158
    });

    var lawItems = [
      { label: "W133 A1_no_declared_dims", value: w133.by_law.A1_no_declared_dims || 0, color: COLORS.am },
      { label: "W133 A2_not_1200x630", value: w133.by_law.A2_not_recommended_canvas || 0, color: COLORS.am },
      { label: "W248 X1_shared_groups", value: w248.advisories_count, color: COLORS.cy },
      { label: "Live twitter_fallback", value: DATA.og_twitter_meta.advisories.length, color: COLORS.em },
      { label: "Fixture og_canonical_http", value: fx.by_law.og_canonical_not_https || 0, color: COLORS.pu },
      { label: "Fixture og_dims_missing", value: fx.by_law.og_image_dims_missing || 0, color: COLORS.pu },
      { label: "Fixture og_title_oversized", value: fx.by_law.og_title_oversized || 0, color: COLORS.pu }
    ];
    renderHBarSvg("oc-laws-svg", "W133 dimension advisories, W248 shared groups and OG fixture defect laws", lawItems, {
      maxVal: 72, leftPad: 185
    });

    var allRows = buildOgRows();
    var filtered = allRows.filter(function (r) {
      if (state.ocFilter !== "all" && r.bucket !== state.ocFilter) { return false; }
      return matchesSearch(state.ocSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["og-context"] = filtered;
    populateTable("oc-table-body", "oc-table-count", filtered, function (c1) {
      if (c1 === "SITE-AUDIT") { return "ocj-pill-live"; }
      if (c1 === "FIXTURE") { return "ocj-pill-fix"; }
      return "ocj-pill-warn";
    });
  }

  /* ---------------- LAB 02: Chapter-Cue-Sheet Diff Inspector ---------------- */
  function renderCueTimelineSvg(clean, defect) {
    var box = byId("cs-timeline-svg");
    if (!box) { return; }
    clear(box);
    var w = 560;
    var h = 216;
    var left = 84;
    var right = 34;
    var maxT = 32;
    var scaleW = w - left - right;
    var xOf = function (t) { return left + (t / maxT) * scaleW; };

    var svg = makeSvg(w, h, "30-second chapter cue-sheet timeline comparing clean and defect fixtures");
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    // Grid ticks
    [0, 5, 10, 15, 20, 25, 30].forEach(function (t) {
      var x = xOf(t);
      svg.appendChild(svgEl("line", {
        x1: x, y1: 24, x2: x, y2: h - 30,
        stroke: t === 30 ? COLORS.am : COLORS.line,
        "stroke-width": t === 30 ? 2 : 1,
        "stroke-dasharray": t === 30 ? "4,3" : null
      }));
      svg.appendChild(svgEl("text", {
        x: x, y: h - 12, fill: t === 30 ? COLORS.am : COLORS.fg3,
        "font-size": 10, "text-anchor": "middle", "font-family": "monospace"
      }, t + "s"));
    });
    svg.appendChild(svgEl("text", {
      x: xOf(30), y: 15, fill: COLORS.am, "font-size": 10,
      "text-anchor": "end", "font-family": "monospace"
    }, "clip_duration 30.0s"));

    // Clean row
    svg.appendChild(svgEl("text", {
      x: 10, y: 58, fill: COLORS.em, "font-size": 11, "font-weight": "700", "font-family": "monospace"
    }, "CLEAN"));
    clean.rows.forEach(function (ch) {
      var rx = xOf(ch.start_s);
      var rw = Math.max(2, xOf(ch.end_s) - rx);
      svg.appendChild(svgEl("rect", {
        x: rx, y: 36, width: rw - 2, height: 34, rx: 5,
        fill: "#12342c", stroke: COLORS.em, "stroke-width": 1.4
      }));
      svg.appendChild(svgEl("text", {
        x: rx + (rw - 2) / 2, y: 56, fill: COLORS.fg, "font-size": 10,
        "text-anchor": "middle", "font-family": "monospace"
      }, ch.title));
    });

    // Defect rows (staggered lanes so overlaps & zero-duration marker are crystal clear)
    svg.appendChild(svgEl("text", {
      x: 10, y: 126, fill: COLORS.rd, "font-size": 11, "font-weight": "700", "font-family": "monospace"
    }, "DEFECT"));
    defect.rows.forEach(function (ch, idx) {
      var laneY = 88 + idx * 24;
      var rx = xOf(ch.start_s);
      var rw = Math.max(4, xOf(ch.end_s) - rx);
      var isZero = ch.duration_s <= 0;
      var isOver = ch.end_s > defect.clip_duration_s;
      var fill = isZero ? COLORS.am : (isOver ? "#4a1f28" : "#2d1f47");
      var stroke = isZero ? COLORS.am : (isOver ? COLORS.rd : COLORS.pu);
      svg.appendChild(svgEl("rect", {
        x: rx, y: laneY, width: rw, height: 18, rx: 4,
        fill: fill, stroke: stroke, "stroke-width": 1.4
      }));
      var lbl = "[" + ch.index + "] " + ch.title + " (" + ch.start_s + "-" + ch.end_s + "s)";
      var lblX = isZero ? rx + 10 : Math.min(xOf(31.2), rx + 6);
      var anchor = isOver ? "start" : "start";
      svg.appendChild(svgEl("text", {
        x: isOver ? rx + 6 : (isZero ? rx + 10 : rx + 6),
        y: laneY + 13, fill: COLORS.fg, "font-size": 9.5,
        "text-anchor": anchor, "font-family": "monospace"
      }, isOver ? "[" + ch.index + "] " + ch.title + " (+1.0s overrun)" : lbl));
    });

    box.appendChild(svg);
  }

  function renderCueSheetLab() {
    var clean = DATA.chapter_cue_clean;
    var defect = DATA.chapter_cue_defects;
    var tol = state.csTol;

    // Evaluate findings against simulated tolerance tol_s
    var activeFindings = 0;
    var relaxedFindings = 0;
    var lawActive = {};
    var lawRelaxed = {};

    defect.findings.forEach(function (f) {
      var isRelaxed = f.law === "N1" ? false : (Number(f.seconds) <= tol && f.law !== "M1");
      if (isRelaxed) {
        relaxedFindings += 1;
        lawRelaxed[f.law] = (lawRelaxed[f.law] || 0) + 1;
      } else {
        activeFindings += 1;
        lawActive[f.law] = (lawActive[f.law] || 0) + 1;
      }
    });

    var badge = byId("cs-status-badge");
    if (badge) {
      badge.textContent = activeFindings + "F ACTIVE / " + relaxedFindings + " RELAXED AT " + tol.toFixed(2) + "s";
    }

    renderKpis("cs-kpis", [
      { value: clean.findings_total + "F / " + clean.advisories_total + "A", label: "Clean fixture (4x 7.5s = 30.0s)", tone: "em" },
      { value: activeFindings + " / " + defect.findings_total, label: "Active defect laws at tol=" + tol.toFixed(2) + "s", tone: activeFindings > 0 ? "rd" : "em" },
      { value: String(relaxedFindings), label: "Findings absorbed by tol_s", tone: relaxedFindings > 0 ? "am" : "cy" },
      { value: defect.advisories_total + " A2", label: "Duplicate title ('Hook') advisory", tone: "pu" }
    ]);

    renderCueTimelineSvg(clean, defect);

    var laws = ["D1", "G1", "M1", "N1", "O1", "A2"];
    var lawNames = {
      D1: "D1 overrun (1.0s)",
      G1: "G1 gap (1.5s)",
      M1: "M1 order (hard)",
      N1: "N1 zero-dur (hard)",
      O1: "O1 overlap (1s/2s)",
      A2: "A2 dup title (adv)"
    };
    var barItems = laws.map(function (law) {
      if (law === "A2") {
        return { label: lawNames[law], value: defect.advisories_total, color: COLORS.pu, valLabel: "1 adv" };
      }
      var act = lawActive[law] || 0;
      var rel = lawRelaxed[law] || 0;
      return {
        label: lawNames[law],
        value: act,
        value2: rel,
        color: COLORS.rd,
        color2: COLORS.am,
        valLabel: act + " act / " + rel + " tol"
      };
    });
    renderHBarSvg("cs-laws-svg", "W183 chapter cue-sheet law counts at current simulated tolerance", barItems, {
      maxVal: 3, leftPad: 155, rightPad: 96
    });

    var rows = [];
    clean.rows.forEach(function (ch) {
      rows.push({
        bucket: "clean", c1: "CLEAN", c2: "idx " + ch.index, c3: ch.title,
        c4: ch.start_s.toFixed(1) + "-" + ch.end_s.toFixed(1) + "s (" + ch.duration_s.toFixed(1) + "s)",
        c5: "Contiguous chapter, zero findings, zero advisories."
      });
    });
    defect.rows.forEach(function (ch) {
      rows.push({
        bucket: "defect-rows", c1: "DEFECT", c2: "idx " + ch.index, c3: ch.title,
        c4: ch.start_s.toFixed(1) + "-" + ch.end_s.toFixed(1) + "s (" + ch.duration_s.toFixed(1) + "s)",
        c5: ch.duration_s <= 0 ? "Zero-length stutter row (N1)." : (ch.end_s > 30 ? "Overruns 30.0s clip duration (D1)." : "Row participates in G1/O1/M1/A2 violations.")
      });
    });
    defect.findings.forEach(function (f) {
      var relaxed = f.law === "N1" ? false : (Number(f.seconds) <= tol && f.law !== "M1");
      rows.push({
        bucket: "findings",
        c1: relaxed ? "RELAXED" : "ERROR",
        c2: f.law + " (idx " + f.index + ")",
        c3: f.law,
        c4: Number(f.seconds).toFixed(2) + "s",
        c5: f.detail + (relaxed ? " [absorbed at tol=" + tol.toFixed(2) + "s]" : " [active]")
      });
    });
    defect.advisories.forEach(function (a) {
      rows.push({
        bucket: "findings", c1: "ADVISORY", c2: a.law + " (idx " + a.index + ")", c3: a.law,
        c4: "title", c5: a.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.csFilter !== "all" && r.bucket !== state.csFilter) { return false; }
      return matchesSearch(state.csSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["cue-sheet"] = filtered;
    populateTable("cs-table-body", "cs-table-count", filtered, function (c1) {
      if (c1 === "CLEAN") { return "ocj-pill-live"; }
      if (c1 === "ERROR") { return "ocj-pill-err"; }
      if (c1 === "RELAXED") { return "ocj-pill-warn"; }
      return "ocj-pill-fix";
    });
  }

  /* ---------------- LAB 03: Lazy-Img, Poster-Ratio & Canvas-DPR ---------------- */
  function renderLazyMediaLab() {
    var lazy = DATA.live_cli_snapshots.html_img_lazy_audit;
    var ila = DATA.live_cli_snapshots.img_loading_attrs_w113;
    var ib = DATA.live_cli_snapshots.portfolio_img_budget_w124;
    var pr = DATA.live_cli_snapshots.portfolio_poster_ratio_w122;
    var cd = DATA.live_cli_snapshots.portfolio_canvas_dpr_w127;
    var capKiB = state.lmBudgetKiB;

    var topOver = ib.top_ranking.filter(function (r) { return (r.bytes / 1024) > capKiB; }).length;
    var badge = byId("lm-status-badge");
    if (badge) {
      badge.textContent = topOver + "/" + ib.top_ranking.length + " TOP > " + capKiB + " KiB";
    }

    renderKpis("lm-kpis", [
      { value: lazy.census.lazy + "/" + lazy.census.img_tags, label: "Lazy <img> tags (17E / 2A)", tone: "cy" },
      { value: ila.errors + " L5 / " + ila.advisories + "A", label: "Box-ratio CLS errors (1 frag skip)", tone: "am" },
      { value: topOver + " over cap", label: "Top rasters > " + capKiB + " KiB (7.67 MiB)", tone: topOver > 0 ? "rd" : "em" },
      { value: pr.census.files_matching + "/" + pr.census.files_judged + " + " + cd.findings.length + "E", label: "16:9 posters / canvas DPR", tone: "pu" }
    ]);

    var budgetItems = ib.top_ranking.map(function (r) {
      var kib = r.bytes / 1024;
      var shortName = r.path.replace("media/social/og/", "").replace("media/", "");
      return {
        label: shortName,
        value: kib,
        color: kib > capKiB ? COLORS.rd : COLORS.em,
        valLabel: kib.toFixed(1) + " KiB"
      };
    });
    renderHBarSvg("lm-budget-svg", "Top portfolio raster images compared against selectable KiB budget cap", budgetItems, {
      maxVal: 400, threshold: capKiB, thresholdLabel: "cap " + capKiB + " KiB", tickSuffix: "K", leftPad: 175
    });

    var lawItems = [
      { label: "L2_hero_lazy (err)", value: lazy.by_law.L2_hero_lazy || 0, color: COLORS.rd },
      { label: "L1_lazy_missing (err)", value: lazy.by_law.L1_lazy_missing || 0, color: COLORS.rd },
      { label: "L5_aspect_drift (err)", value: ila.by_law.L5 || 0, color: COLORS.am },
      { label: "W113 A1/A2/A3/A5 (adv)", value: ila.advisories, color: COLORS.cy },
      { label: "W124 E1/E2 budget (err)", value: ib.errors.length, color: COLORS.rd },
      { label: "W124 A1 AVIF cand (adv)", value: ib.advisories.length, color: COLORS.pu },
      { label: "W122 poster E1+A1", value: pr.counts.errors + pr.counts.advisories, color: COLORS.am },
      { label: "W127 canvas E1 (err)", value: cd.findings.length, color: COLORS.rd }
    ];
    renderHBarSvg("lm-laws-svg", "Finding counts across lazy-img, L5 box-ratio, byte-budget, poster-ratio and canvas-DPR CLIs", lawItems, {
      maxVal: 20, leftPad: 185
    });

    var rows = [];
    lazy.findings.forEach(function (f) {
      rows.push({
        bucket: "lazy", c1: f.level.toUpperCase(), c2: "html_img_lazy", c3: f.law,
        c4: f.path + ":" + (f.line || "-"), c5: f.detail
      });
    });
    ila.error_list.forEach(function (e) {
      rows.push({
        bucket: "cls", c1: "ERROR", c2: "W113 img_loading", c3: e.law,
        c4: e.page + ":" + (e.line || "-"), c5: e.detail
      });
    });
    ib.errors.forEach(function (e) {
      rows.push({
        bucket: "budget", c1: "ERROR", c2: "W124 img_budget", c3: e.law,
        c4: e.path, c5: e.detail
      });
    });
    ib.advisories.forEach(function (a) {
      rows.push({
        bucket: "budget", c1: "ADVISORY", c2: "W124 img_budget", c3: a.law,
        c4: a.path, c5: a.detail
      });
    });
    pr.errors.forEach(function (e) {
      rows.push({
        bucket: "poster-dpr", c1: "ERROR", c2: "W122 poster_ratio", c3: e.law,
        c4: e.path, c5: e.detail
      });
    });
    pr.advisories.forEach(function (a) {
      rows.push({
        bucket: "poster-dpr", c1: "ADVISORY", c2: "W122 poster_ratio", c3: a.law,
        c4: a.path, c5: a.detail
      });
    });
    cd.findings.forEach(function (f) {
      rows.push({
        bucket: "poster-dpr", c1: f.level.toUpperCase(), c2: "W127 canvas_dpr", c3: f.law,
        c4: f.page + " (" + f.file + ":" + f.line + ")", c5: f.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.lmFilter !== "all" && r.bucket !== state.lmFilter) { return false; }
      return matchesSearch(state.lmSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["lazy-media"] = filtered;
    populateTable("lm-table-body", "lm-table-count", filtered, function (c1) {
      if (c1 === "ERROR") { return "ocj-pill-err"; }
      return "ocj-pill-warn";
    });
  }

  /* ---------------- LAB 04: Inline-JS & Script-Defer Runbook Deck ---------------- */
  function renderJsDeferLab() {
    var ijs = DATA.live_cli_snapshots.html_inline_js_size_w283;
    var pijs = DATA.live_cli_snapshots.portfolio_inline_js_w272;
    var sd = DATA.live_cli_snapshots.portfolio_script_defer_w279;

    renderKpis("jd-kpis", [
      { value: fmtKiB(ijs.corpus_exec_bytes), label: "Executing inline JS (171 blocks)", tone: "am" },
      { value: fmtKiB(pijs.redundant_bytes_distributed), label: "W272 duplicate inline JS waste", tone: "rd" },
      { value: sd.findings_total + " S2 / 0 S1", label: "Body blocking scripts (69 src)", tone: "cy" },
      { value: DATA.n_parity_scripts + " CLIs", label: fmtInt(DATA.parity_scripts_lines_total) + " lines / " + fmtKiB(DATA.parity_scripts_bytes_total), tone: "em" }
    ]);

    var topJsItems = ijs.top_pages.slice(0, 8).map(function (p) {
      var shortPage = p.page.replace("site/case-studies/", "cs/").replace("site/", "");
      return {
        label: shortPage,
        value: p.exec_bytes / 1024,
        value2: p.data_bytes / 1024,
        color: COLORS.am,
        color2: COLORS.pu,
        valLabel: ((p.exec_bytes + p.data_bytes) / 1024).toFixed(1) + " KiB"
      };
    });
    renderHBarSvg("jd-inline-svg", "Top 8 pages by inline script byte weight showing executing JS and data blocks", topJsItems, {
      maxVal: 100, tickSuffix: "K", leftPad: 175
    });

    var filteredScripts = DATA.parity_scripts.filter(function (s) {
      if (state.jdFilter !== "all" && s.group !== state.jdFilter) { return false; }
      return matchesSearch(state.jdSearch, [s.name, s.group, s.tag, s.purpose, s.command]);
    });

    var cliItems = filteredScripts.map(function (s) {
      return {
        label: s.name.replace(".py", ""),
        value: s.lines,
        color: s.group === "../scripts" ? COLORS.cy : COLORS.em,
        valLabel: s.lines + "L"
      };
    });
    if (cliItems.length) {
      renderHBarSvg("jd-cli-svg", "Line-count footprint for filtered read-only CLI auditors", cliItems, {
        maxVal: 850, leftPad: 195
      });
    } else {
      clear(byId("jd-cli-svg"));
    }

    var cards = byId("jd-cli-cards");
    if (cards) {
      clear(cards);
      filteredScripts.forEach(function (s) {
        var card = el("article", { class: "ocj-cli-card" });
        var head = el("div", { class: "ocj-cli-head" });
        var titleBox = el("div");
        titleBox.appendChild(el("h3", { class: "ocj-cli-title" }, s.group + "/" + s.name));
        titleBox.appendChild(el("p", { class: "ocj-cli-meta" }, s.tag + " \u00b7 " + fmtInt(s.lines) + " lines \u00b7 " + fmtInt(s.bytes) + " bytes"));
        var btn = el("button", { type: "button", class: "ocj-cli-copy", "data-copy-cmd": s.command }, "Copy CLI");
        head.appendChild(titleBox);
        head.appendChild(btn);
        card.appendChild(head);
        card.appendChild(el("p", { class: "ocj-cli-desc" }, s.purpose));
        card.appendChild(el("pre", { class: "ocj-cli-cmd" }, s.command));
        cards.appendChild(card);
      });
    }

    var rows = [];
    ijs.top_pages.slice(0, 8).forEach(function (p) {
      rows.push({
        c1: "INLINE-JS", c2: p.page, c3: "W283",
        c4: fmtKiB(p.exec_bytes) + " exec / " + fmtKiB(p.data_bytes) + " data",
        c5: "Largest block " + fmtKiB(p.largest_bytes) + " (" + p.largest_pct + "%); cum exec " + p.cum_exec_pct + "%."
      });
    });
    pijs.duplicates.forEach(function (d, idx) {
      rows.push({
        c1: "DUP-JS", c2: d.count + " pages (dup #" + (idx + 1) + ")", c3: "W272 J3",
        c4: fmtKiB(d.bytes) + " x" + d.count + " (" + fmtKiB(d.waste_bytes) + " waste)",
        c5: "Shared across: " + trunc(d.pages.join(", "), 88)
      });
    });
    sd.top_blocking_srcs.slice(0, 6).forEach(function (b) {
      rows.push({
        c1: "DEFER-S2", c2: b.src, c3: "W279 S2",
        c4: b.count + "x (" + b.pages + "p)",
        c5: "Parser-blocking classic " + b.worst + " script without defer/async."
      });
    });
    filteredScripts.forEach(function (s) {
      rows.push({
        c1: s.group, c2: s.name, c3: s.tag,
        c4: fmtInt(s.lines) + "L / " + fmtInt(s.bytes) + "B",
        c5: s.purpose
      });
    });

    lastRows["js-defer-deck"] = rows;
    populateTable("jd-table-body", "jd-table-count", rows, function (c1) {
      if (c1 === "DUP-JS") { return "ocj-pill-err"; }
      if (c1 === "INLINE-JS" || c1 === "DEFER-S2") { return "ocj-pill-warn"; }
      return "ocj-pill-live";
    });
  }

  /* ---------------- Print Brief Tables ---------------- */
  function renderPrintBrief() {
    var rBody = byId("print-reports-body");
    if (rBody) {
      clear(rBody);
      var list = [
        ["og-twitter-meta-audit.json", "Live", DATA.og_twitter_meta.findings.length, DATA.og_twitter_meta.advisories.length],
        ["og-card-audit.json", "Fixture", DATA.og_card_audit.findings.length, DATA.og_card_audit.advisories.length],
        ["chapter-cue-sheet-clean.json", "Fixture", DATA.chapter_cue_clean.findings_total, DATA.chapter_cue_clean.advisories_total],
        ["chapter-cue-sheet-defects.json", "Fixture", DATA.chapter_cue_defects.findings_total, DATA.chapter_cue_defects.advisories_total]
      ];
      list.forEach(function (it) {
        var tr = el("tr");
        tr.appendChild(el("td", null, it[0]));
        tr.appendChild(el("td", null, it[1]));
        tr.appendChild(el("td", null, String(it[2])));
        tr.appendChild(el("td", null, String(it[3])));
        rBody.appendChild(tr);
      });
    }

    var gBody = byId("print-gates-body");
    if (gBody) {
      clear(gBody);
      var w160 = DATA.live_cli_snapshots.og_image_element_context_w160.counts;
      var w133 = DATA.live_cli_snapshots.html_og_card_dims_w133.counts;
      var lazy = DATA.live_cli_snapshots.html_img_lazy_audit.counts;
      var ila = DATA.live_cli_snapshots.img_loading_attrs_w113;
      var ib = DATA.live_cli_snapshots.portfolio_img_budget_w124.census;
      var pr = DATA.live_cli_snapshots.portfolio_poster_ratio_w122.census;
      var cd = DATA.live_cli_snapshots.portfolio_canvas_dpr_w127;
      var sd = DATA.live_cli_snapshots.portfolio_script_defer_w279;
      var ijs = DATA.live_cli_snapshots.html_inline_js_size_w283;
      var gates = [
        ["W160 OG live context", w160.decls_live + "/" + w160.decls_total + " (0 inert)", "PASS"],
        ["W133 OG card dims", w133.errors + "E / " + w133.advisories + "A", "ADVISORY"],
        ["Lazy-img loading", lazy.errors + "E / " + lazy.advisories + "A", "REVIEW"],
        ["W113 L5 box ratio", ila.errors + " L5 / " + ila.advisories + "A", "REVIEW"],
        ["W124 image budget", ib.over_budget + " > 256 KiB (" + ib.total_human + ")", "REVIEW"],
        ["W122 poster 16:9", pr.files_matching + "/" + pr.files_judged + " matching", "1 OFF"],
        ["W127 canvas DPR", cd.findings.length + " E1 static backing", "1 ERR"],
        ["W283 inline JS exec", fmtKiB(ijs.corpus_exec_bytes) + " (" + ijs.verdict + ")", "WATCH"],
        ["W279 script defer", sd.findings_total + " S2 / 0 S1", "WARN"]
      ];
      gates.forEach(function (g) {
        var tr = el("tr");
        tr.appendChild(el("td", null, g[0]));
        tr.appendChild(el("td", null, g[1]));
        tr.appendChild(el("td", null, g[2]));
        gBody.appendChild(tr);
      });
    }
  }

  /* ---------------- Tabs ---------------- */
  function selectTab(labId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var tab = byId("tab-" + id);
      var panel = byId("panel-" + id);
      var active = id === labId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) { tab.focus(); }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function wireTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = byId("tab-" + id);
      if (!tab) { return; }
      tab.addEventListener("click", function () { selectTab(id, false); });
      tab.addEventListener("keydown", function (ev) {
        var next = -1;
        if (ev.key === "ArrowRight") { next = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { next = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { next = 0; }
        else if (ev.key === "End") { next = LAB_IDS.length - 1; }
        if (next >= 0) {
          ev.preventDefault();
          selectTab(LAB_IDS[next], true);
        }
      });
    });
  }

  function wireChipGroup(attr, onPick) {
    var buttons = document.querySelectorAll("[" + attr + "]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attr);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onPick(val);
      });
    });
  }

  function wireEvents() {
    wireTabs();

    wireChipGroup("data-oc-filter", function (v) { state.ocFilter = v; renderOgLab(); });
    wireChipGroup("data-cs-filter", function (v) { state.csFilter = v; renderCueSheetLab(); });
    wireChipGroup("data-lm-filter", function (v) { state.lmFilter = v; renderLazyMediaLab(); });
    wireChipGroup("data-jd-filter", function (v) { state.jdFilter = v; renderJsDeferLab(); });

    byId("oc-search").addEventListener("input", function (e) { state.ocSearch = e.target.value; renderOgLab(); });
    byId("cs-search").addEventListener("input", function (e) { state.csSearch = e.target.value; renderCueSheetLab(); });
    byId("lm-search").addEventListener("input", function (e) { state.lmSearch = e.target.value; renderLazyMediaLab(); });
    byId("jd-search").addEventListener("input", function (e) { state.jdSearch = e.target.value; renderJsDeferLab(); });

    byId("oc-gate-slider").addEventListener("input", function (e) {
      state.ocGate = Number(e.target.value);
      byId("oc-gate-val").textContent = state.ocGate + "%";
      renderOgLab();
    });
    byId("cs-tol-slider").addEventListener("input", function (e) {
      state.csTol = Number(e.target.value);
      byId("cs-tol-val").textContent = state.csTol.toFixed(2) + "s";
      renderCueSheetLab();
    });
    byId("lm-budget-slider").addEventListener("input", function (e) {
      state.lmBudgetKiB = Number(e.target.value);
      byId("lm-budget-val").textContent = state.lmBudgetKiB + " KiB";
      renderLazyMediaLab();
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest("[data-copy-cmd]") : null;
      if (!btn) { return; }
      var cmd = btn.getAttribute("data-copy-cmd");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(cmd).then(function () {
          setStatus("jd-status", "Copied CLI command: " + trunc(cmd, 58));
        }, function () {
          setStatus("jd-status", "Clipboard unavailable; copy command from card.");
        });
      } else {
        setStatus("jd-status", "Clipboard unavailable; copy command from card.");
      }
    });
  }

  wireEvents();
  renderOgLab();
  renderCueSheetLab();
  renderLazyMediaLab();
  renderJsDeferLab();
  renderPrintBrief();
})();
