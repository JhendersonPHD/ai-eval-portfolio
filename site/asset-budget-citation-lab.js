/* ===========================================================================
 * asset-budget-citation-lab.js — Zero-CDN offline interactive engine for
 * site/asset-budget-citation-lab.html (PF-31 / W67-2).
 * Strict textContent-only DOM construction; no raw HTML string injection or
 * inline style mutation. Formula-safe CSV & JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.ASSET_BUDGET_CITATION_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    panel2: "#131a25",
    line: "#233046",
    line2: "#31425e",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var LAB_IDS = ["byte-budget", "srcset-og", "manifest-load", "explainer-cite"];

  var state = {
    bbKind: "all",
    bbCeilingKiB: 150,
    soLaw: "all",
    soSearch: "",
    mlFamily: "all",
    ecTargetPct: 5.0,
    ecSearch: ""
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

  function fmtBytes(n) {
    var v = Number(n);
    if (isNaN(v)) { return "n/a"; }
    if (Math.abs(v) >= 1048576) { return (v / 1048576).toFixed(2) + " MiB"; }
    if (Math.abs(v) >= 1024) { return (v / 1024).toFixed(1) + " KiB"; }
    return v + " B";
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    if (str.length <= maxLen) { return str; }
    return str.slice(0, maxLen - 1) + "\u2026";
  }

  function baseName(path) {
    var s = String(path || "");
    var idx = s.lastIndexOf("/");
    return idx >= 0 ? s.slice(idx + 1) : s;
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) {
      node.textContent = msg;
    }
  }

  /* ---------- W930: budget overflow / citation-goal warning copy ---------- */
  function budgetOverflowWarning(over, total, ceilingKiB) {
    if (!over) return "Budget clear: all " + total + " media assets are within the " + ceilingKiB + " KiB cap.";
    return "Budget overflow: " + over + " of " + total + " media assets exceed the " + ceilingKiB + " KiB cap. Raise the cap to clear the warning, or lower it only if you intend more OVER rows.";
  }

  function citationGoalWarning(targetPct, currentPct, gapClaims, neededClaims, coveredClaims) {
    if (gapClaims === 0) return "Citation goal met: " + currentPct.toFixed(2) + "% coverage meets the " + targetPct.toFixed(1) + "% target (" + coveredClaims + " covered claims).";
    return "Citation budget: the " + targetPct.toFixed(1) + "% target needs " + neededClaims + " covered claims, but only " + coveredClaims + " are covered — a gap of +" + gapClaims + " claims.";
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "abc-svg",
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(svgEl("title", null, titleText));
    return svg;
  }

  function addKpis(container, items) {
    clear(container);
    items.forEach(function (item) {
      var cls = "abc-kpi" + (item.tone ? " abc-kpi--" + item.tone : "");
      var card = el("div", { class: cls });
      card.appendChild(el("div", { class: "abc-kpi-label" }, item.label));
      card.appendChild(el("div", { class: "abc-kpi-val" }, item.val));
      if (item.sub) {
        card.appendChild(el("div", { class: "abc-kpi-sub" }, item.sub));
      }
      container.appendChild(card);
    });
  }

  function buildTable(captionText, columns, rows) {
    var table = el("table", { class: "abc-table" });
    table.appendChild(el("caption", null, captionText));
    var thead = el("thead");
    var htr = el("tr");
    columns.forEach(function (col) {
      htr.appendChild(el("th", { scope: "col" }, col));
    });
    thead.appendChild(htr);
    table.appendChild(thead);

    var tbody = el("tbody");
    if (!rows.length) {
      var etr = el("tr");
      etr.appendChild(el("td", { colspan: String(columns.length) }, "No matching rows for the current filter."));
      tbody.appendChild(etr);
    } else {
      rows.forEach(function (row) {
        var tr = el("tr");
        row.forEach(function (cell) {
          tr.appendChild(el("td", null, cell === null || cell === undefined ? "" : String(cell)));
        });
        tbody.appendChild(tr);
      });
    }
    table.appendChild(tbody);
    return table;
  }

  /* ---------------- Formula-Safe CSV & JSON Blob Export ---------------- */
  function csvCell(val) {
    var s = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\r\n]/.test(s)) {
      s = '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, mime, content) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function copyText(text, statusId, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus(statusId, "Copied " + label + " to clipboard.");
      }).catch(function () {
        setStatus(statusId, "Clipboard unavailable \u2014 select and copy text manually.");
      });
    } else {
      setStatus(statusId, "Clipboard API unavailable \u2014 select and copy text manually.");
    }
  }

  function bindHit(node, fn) {
    node.setAttribute("class", "abc-svg-hit");
    node.setAttribute("tabindex", "0");
    node.setAttribute("role", "button");
    node.addEventListener("click", fn);
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        fn();
      }
    });
  }

  /* ---------------- LAB 01: Asset Byte-Budget & Baseline Delta ---------------- */
  function getFilteredBundles() {
    return (DATA.asset_budget_baseline.files_report || []).filter(function (f) {
      return state.bbKind === "all" || f.kind === state.bbKind;
    });
  }

  function getOverCeilingAssets() {
    var capBytes = state.bbCeilingKiB * 1024;
    return (DATA.asset_budget_linter.per_asset || []).filter(function (a) {
      return a.bytes > capBytes;
    });
  }

  function renderByteBudget() {
    var abl = DATA.asset_budget_linter;
    var abb = DATA.asset_budget_baseline;
    var aby = DATA.asset_byte_budget;
    var bundles = getFilteredBundles();
    var overAssets = getOverCeilingAssets();

    var kindLabel = state.bbKind === "all" ? "All Kinds (" + bundles.length + " files)"
      : state.bbKind.toUpperCase() + " (" + bundles.length + " files)";
    byId("bb-kind-label").textContent = kindLabel;
    byId("bb-ceiling-val").textContent = state.bbCeilingKiB + " KiB" + (state.bbCeilingKiB === 150 ? " (audit)" : " (sim)");

    addKpis(byId("bb-kpis"), [
      {
        label: "Media Corpus (Linter)",
        val: abl.assets + " assets",
        sub: fmtBytes(abl.bytes_total) + " total \u00b7 D1:" + (abl.law_counts.D1_oversized_asset || 0) + " D4:" + (abl.law_counts.D4_alt_missing || 0),
        tone: "cy"
      },
      {
        label: "Over Sim Cap (" + state.bbCeilingKiB + " KiB)",
        val: overAssets.length + " / " + abl.assets,
        sub: "A2 orphan: " + (abl.advisory_counts.A2_orphan_asset || 0) + " \u00b7 A3 census: " + (abl.advisory_counts.A3_alt_census || 0),
        tone: overAssets.length > 0 ? "am" : "em"
      },
      {
        label: "JS/CSS Baseline",
        val: abb.totals.js_css_transfer_kb + " KB gz",
        sub: abb.totals.js_css_raw_kb + " KB raw (" + abb.totals.ratio + "x ratio, " + abb.counts.js_css_files + " files)",
        tone: "em"
      },
      {
        label: "Page Media Findings",
        val: aby.finding_count + " / " + aby.pages_audited,
        sub: aby.images_audited + " imgs \u00b7 " + aby.videos_audited + " videos \u00b7 1 dup inline",
        tone: aby.finding_count > 0 ? "rd" : "em"
      }
    ]);

    /* Chart 1: Top JS/CSS Bundles Raw vs Gzip */
    var topB = bundles.slice().sort(function (a, b) { return b.raw_kb - a.raw_kb; }).slice(0, 12);
    var bW = 540;
    var bH = Math.max(160, 48 + topB.length * 26);
    var bSvg = makeSvg(bW, bH, "Top JS and CSS bundles comparing raw KB and gzip transfer KB");
    var maxRaw = Math.max.apply(null, topB.map(function (d) { return d.raw_kb; }).concat([96]));
    var lx = 175, bw = 275;

    var ceil96 = lx + (96 / maxRaw) * bw;
    bSvg.appendChild(svgEl("line", {
      x1: ceil96, y1: 18, x2: ceil96, y2: bH - 22,
      stroke: COLORS.am, "stroke-width": 1.2, "stroke-dasharray": "4,3"
    }));
    bSvg.appendChild(svgEl("text", { x: ceil96, y: 12, fill: COLORS.am, "font-size": 9, "text-anchor": "middle" }, "96 KB gz cap"));

    topB.forEach(function (f, i) {
      var y = 26 + i * 26;
      var rawW = Math.max(2, (f.raw_kb / maxRaw) * bw);
      var gzW = Math.max(2, (f.transfer_kb / maxRaw) * bw);
      var g = svgEl("g");
      g.appendChild(svgEl("rect", { x: 4, y: y - 4, width: bW - 8, height: 22, rx: 4, fill: "transparent" }));
      g.appendChild(svgEl("text", { x: lx - 8, y: y + 10, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end" }, trunc(f.file, 24)));
      g.appendChild(svgEl("rect", { x: lx, y: y, width: rawW, height: 8, rx: 2, fill: COLORS.line2 }));
      g.appendChild(svgEl("rect", { x: lx, y: y + 8, width: gzW, height: 8, rx: 2, fill: f.kind === "css" ? COLORS.pu : COLORS.cy }));
      g.appendChild(svgEl("text", { x: lx + rawW + 6, y: y + 11, fill: COLORS.fg3, "font-size": 9 }, f.transfer_kb + " / " + f.raw_kb + " KB"));
      bindHit(g, function () {
        byId("bb-detail").textContent = "Bundle: " + f.file + " (" + f.kind.toUpperCase() + ") | Raw: " + f.raw_kb + " KB (" + fmtInt(f.raw_bytes) + " B) | Gzip: " + f.transfer_kb + " KB (" + fmtInt(f.transfer_bytes) + " B) | Ratio: " + f.ratio + " | vs 96 KB ceiling: " + (96 - f.transfer_kb).toFixed(1) + " KB headroom.";
      });
      bSvg.appendChild(g);
    });
    bSvg.appendChild(svgEl("text", { x: lx, y: bH - 6, fill: COLORS.fg3, "font-size": 9 }, "Top bar = raw KB | Bottom bar = gzip transfer KB (cyan=JS, purple=CSS)"));
    clear(byId("bb-bundles-chart"));
    byId("bb-bundles-chart").appendChild(bSvg);

    /* Chart 2: Top 14 Media Assets vs Simulated Ceiling */
    var topA = (abl.per_asset || []).slice().sort(function (a, b) { return b.bytes - a.bytes; }).slice(0, 12);
    var aW = 540, aH = Math.max(160, 48 + topA.length * 26);
    var aSvg = makeSvg(aW, aH, "Top media assets in KiB compared against simulated budget ceiling");
    var maxKiB = Math.max(state.bbCeilingKiB * 1.08, topA.length ? topA[0].bytes / 1024 : 200);
    var capX = lx + (state.bbCeilingKiB / maxKiB) * bw;

    aSvg.appendChild(svgEl("line", {
      x1: capX, y1: 18, x2: capX, y2: aH - 22,
      stroke: COLORS.cy, "stroke-width": 1.5, "stroke-dasharray": "4,3"
    }));
    aSvg.appendChild(svgEl("text", { x: capX, y: 12, fill: COLORS.cy, "font-size": 9, "text-anchor": "middle" }, state.bbCeilingKiB + " KiB cap"));

    topA.forEach(function (a, i) {
      var y = 26 + i * 26;
      var kib = a.bytes / 1024;
      var over = kib > state.bbCeilingKiB;
      var wBar = Math.max(2, (kib / maxKiB) * bw);
      var g = svgEl("g");
      g.appendChild(svgEl("rect", { x: 4, y: y - 4, width: aW - 8, height: 22, rx: 4, fill: "transparent" }));
      g.appendChild(svgEl("text", { x: lx - 8, y: y + 10, fill: COLORS.fg2, "font-size": 10, "text-anchor": "end" }, trunc(baseName(a.path), 24)));
      g.appendChild(svgEl("rect", { x: lx, y: y + 2, width: wBar, height: 14, rx: 3, fill: over ? COLORS.rd : COLORS.em }));
      g.appendChild(svgEl("text", { x: lx + wBar + 6, y: y + 12, fill: over ? COLORS.rd : COLORS.fg3, "font-size": 9 }, kib.toFixed(1) + " KiB"));
      bindHit(g, function () {
        var dims = a.dims ? a.dims[0] + "x" + a.dims[1] : "n/a";
        byId("bb-detail").textContent = "Media Asset: " + a.path + " | Size: " + fmtInt(a.bytes) + " B (" + kib.toFixed(1) + " KiB) | Format: " + a.format + " | Dims: " + dims + " | Status vs " + state.bbCeilingKiB + " KiB cap: " + (over ? "OVER by " + (kib - state.bbCeilingKiB).toFixed(1) + " KiB" : "PASS (" + (state.bbCeilingKiB - kib).toFixed(1) + " KiB headroom)");
      });
      aSvg.appendChild(g);
    });
    aSvg.appendChild(svgEl("text", { x: lx, y: aH - 6, fill: COLORS.fg3, "font-size": 9 }, "Emerald = within cap | Rose = exceeds simulated " + state.bbCeilingKiB + " KiB ceiling"));
    clear(byId("bb-assets-chart"));
    byId("bb-assets-chart").appendChild(aSvg);

    /* Chart 3: Top 12 Pages by Transfer Weight */
    var topP = (abb.pages_report || []).slice().sort(function (a, b) { return b.page_transfer_kb - a.page_transfer_kb; }).slice(0, 12);
    var pW = 920, pH = 44 + topP.length * 25;
    var pSvg = makeSvg(pW, pH, "Top 12 HTML pages by total transfer KB and inline script KB");
    var maxP = Math.max(192, topP.length ? topP[0].page_transfer_kb : 192);
    var plx = 270, pbw = 540;
    var pCapX = plx + (192 / maxP) * pbw;

    pSvg.appendChild(svgEl("line", {
      x1: pCapX, y1: 18, x2: pCapX, y2: pH - 18,
      stroke: COLORS.am, "stroke-width": 1.3, "stroke-dasharray": "5,3"
    }));
    pSvg.appendChild(svgEl("text", { x: pCapX, y: 12, fill: COLORS.am, "font-size": 9.5, "text-anchor": "middle" }, "192 KB page ceiling"));

    topP.forEach(function (p, i) {
      var y = 24 + i * 25;
      var extW = Math.max(2, (p.page_transfer_kb / maxP) * pbw);
      var inlKB = (p.inline_script_kb || 0) + (p.inline_style_kb || 0);
      var inlW = Math.min(extW, (inlKB / maxP) * pbw);
      var g = svgEl("g");
      g.appendChild(svgEl("rect", { x: 4, y: y - 3, width: pW - 8, height: 21, rx: 4, fill: "transparent" }));
      g.appendChild(svgEl("text", { x: plx - 10, y: y + 11, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end" }, trunc(p.page, 34)));
      g.appendChild(svgEl("rect", { x: plx, y: y + 1, width: extW, height: 14, rx: 3, fill: COLORS.cy }));
      if (inlW > 0) {
        g.appendChild(svgEl("rect", { x: plx, y: y + 1, width: inlW, height: 14, rx: 3, fill: COLORS.am }));
      }
      g.appendChild(svgEl("text", { x: plx + extW + 8, y: y + 12, fill: COLORS.fg3, "font-size": 9.5 }, p.page_transfer_kb + " KB total (" + inlKB.toFixed(1) + " KB inline)"));
      bindHit(g, function () {
        byId("bb-detail").textContent = "Page: " + p.page + " | Page Transfer: " + p.page_transfer_kb + " KB (headroom: " + (192 - p.page_transfer_kb).toFixed(1) + " KB) | Inline Script: " + p.inline_script_kb + " KB | Inline Style: " + p.inline_style_kb + " KB | Bundle Refs: " + p.bundle_refs + " | Data-URI: " + p.data_uri_kb + " KB (" + p.data_uri_attrs + " attrs).";
      });
      pSvg.appendChild(g);
    });
    clear(byId("bb-pages-chart"));
    byId("bb-pages-chart").appendChild(pSvg);

    /* Tables */
    var tWrap = byId("bb-tables");
    clear(tWrap);
    tWrap.appendChild(buildTable(
      "JS/CSS Bundles (asset-budget-baseline.json, filtered: " + bundles.length + " rows)",
      ["File", "Kind", "Raw KB", "Gzip Transfer KB", "Ratio", "vs 96 KB Cap"],
      bundles.map(function (f) {
        return [f.file, f.kind, f.raw_kb, f.transfer_kb, f.ratio, (96 - f.transfer_kb).toFixed(1) + " KB"];
      })
    ));
    tWrap.appendChild(buildTable(
      "Media Assets (asset-budget-linter-2026-12-24.json, N = " + abl.assets + ")",
      ["Path", "Format", "Dims", "Bytes", "KiB", "Sim Cap (" + state.bbCeilingKiB + " KiB)"],
      (abl.per_asset || []).map(function (a) {
        var kib = a.bytes / 1024;
        return [a.path, a.format, a.dims ? a.dims[0] + "x" + a.dims[1] : "n/a", fmtInt(a.bytes), kib.toFixed(1), kib > state.bbCeilingKiB ? "OVER" : "PASS"];
      })
    ));
    tWrap.appendChild(buildTable(
      "Asset Byte-Budget Findings (asset-byte-budget.json, N = " + aby.finding_count + ")",
      ["Page", "Rule", "Element", "Detail"],
      (aby.findings || []).map(function (f) { return [f.page, f.rule, trunc(f.element, 60), f.detail]; })
    ));
    tWrap.appendChild(buildTable(
      "Media Linter Findings (asset-budget-linter-2026-12-24.json, N = " + abl.findings.length + ")",
      ["Law", "Asset", "Detail"],
      (abl.findings || []).map(function (f) { return [f.law, f.asset, f.detail]; })
    ));
  }

  /* ---------------- LAB 02: Srcset Width, OG Dims & Visual-Asset Suite ---------------- */
  function getFilteredOgAndSrcset() {
    var q = state.soSearch.trim().toLowerCase();
    var rows = [];
    (DATA.og_image_dims.findings || []).forEach(function (f) {
      var code = String(f.law || "").split(" ")[0] || "G";
      if (state.soLaw !== "all" && code !== state.soLaw) { return; }
      rows.push({ source: "og-image-dims", code: code, law: f.law, where: f.page + ":" + (f.line || 1), detail: f.detail });
    });
    if (state.soLaw === "all") {
      (DATA.srcset_width.findings || []).forEach(function (f) {
        rows.push({ source: "srcset-width", code: f.code || "Y3", law: f.law, where: f.where || "", detail: f.detail });
      });
    }
    if (q) {
      rows = rows.filter(function (r) {
        return (r.where + " " + r.law + " " + r.detail + " " + r.source).toLowerCase().indexOf(q) >= 0;
      });
    }
    return rows;
  }

  function renderSrcsetOg() {
    var sw = DATA.srcset_width;
    var og = DATA.og_image_dims;
    var vas = DATA.visual_asset_suite;
    var rows = getFilteredOgAndSrcset();

    byId("so-law-label").textContent = state.soLaw === "all"
      ? "All OG Laws (" + og.summary.findings + ") + Srcset (" + sw.summary.advisories + ")"
      : state.soLaw + " Filter (" + rows.length + " matching)";
    byId("so-count-label").textContent = rows.length + " findings";

    addKpis(byId("so-kpis"), [
      {
        label: "Srcset Coverage",
        val: sw.srcset_tags + " / " + sw.image_tags,
        sub: sw.summary.advisories + " Y3 img_no_srcset advisories (" + sw.html_files + " pages)",
        tone: "am"
      },
      {
        label: "OG Meta Errors",
        val: og.summary.errors + " E / " + og.summary.advisories + " A",
        sub: og.og_tags + " tags \u00b7 " + og.unique_assets + " unique assets (" + og.pages + " pages)",
        tone: "rd"
      },
      {
        label: "Visual-Asset Suite",
        val: vas.combined.advisories + " adv",
        sub: vas.members.length + " members \u00b7 " + vas.combined.errors + " errors (rc=" + vas.rc + ")",
        tone: "cy"
      },
      {
        label: "Hi-Res Target",
        val: "1200\u00d7630",
        sub: "1.905:1 ratio \u00b7 fluid min " + sw.min_fluid_width + "px",
        tone: "em"
      }
    ]);

    /* Chart 1: OG Asset Dimensions Scatter */
    var assets = og.assets || [];
    var sW = 540, sH = 290;
    var padL = 56, padR = 24, padT = 22, padB = 42;
    var plotW = sW - padL - padR, plotH = sH - padT - padB;
    var maxW = Math.max(1600, Math.max.apply(null, assets.map(function (a) { return a.w || 0; }).concat([1200])));
    var maxH = Math.max(1000, Math.max.apply(null, assets.map(function (a) { return a.h || 0; }).concat([630])));
    var sc = makeSvg(sW, sH, "Scatter plot of unique OG image asset widths and heights versus 1200x630 target");

    sc.appendChild(svgEl("rect", { x: padL, y: padT, width: plotW, height: plotH, fill: COLORS.panel, stroke: COLORS.line }));
    var tx = padL + (1200 / maxW) * plotW;
    var ty = padT + plotH - (630 / maxH) * plotH;
    sc.appendChild(svgEl("line", { x1: tx, y1: padT, x2: tx, y2: padT + plotH, stroke: COLORS.em, "stroke-dasharray": "4,3", "stroke-width": 1.2 }));
    sc.appendChild(svgEl("line", { x1: padL, y1: ty, x2: padL + plotW, y2: ty, stroke: COLORS.em, "stroke-dasharray": "4,3", "stroke-width": 1.2 }));
    sc.appendChild(svgEl("text", { x: tx + 4, y: padT + 12, fill: COLORS.em, "font-size": 9 }, "1200\u00d7630"));

    assets.forEach(function (a) {
      var aw = Number(a.w) || 0;
      var ah = Number(a.h) || 0;
      var cx = padL + (aw / maxW) * plotW;
      var cy = padT + plotH - (ah / maxH) * plotH;
      var ratio = ah > 0 ? aw / ah : 0;
      var ok = aw >= 1200 && ah >= 630 && Math.abs(ratio - 1.905) <= 0.25;
      var rad = Math.min(11, 4.5 + (Number(a.pages) || 1) * 0.6);
      var dot = svgEl("circle", {
        cx: cx, cy: cy, r: rad,
        fill: ok ? COLORS.em : (aw < 1200 ? COLORS.rd : COLORS.am),
        "fill-opacity": 0.85,
        stroke: COLORS.bg, "stroke-width": 1
      });
      bindHit(dot, function () {
        byId("so-detail").textContent = "OG Asset: " + a.asset + " | Dims: " + aw + "x" + ah + " (ratio " + ratio.toFixed(2) + ":1) | Exists: " + a.exists + " | Referenced by: " + a.pages + " page(s).";
      });
      sc.appendChild(dot);
    });
    sc.appendChild(svgEl("text", { x: padL + plotW / 2, y: sH - 10, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle" }, "Width (px) \u2014 green = >=1200\u00d7630 | amber = ratio drift | rose = <1200px"));
    sc.appendChild(svgEl("text", { x: 14, y: padT + plotH / 2, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", transform: "rotate(-90 14 " + (padT + plotH / 2) + ")" }, "Height (px)"));
    clear(byId("so-og-scatter"));
    byId("so-og-scatter").appendChild(sc);

    /* Chart 2: Visual-Asset Suite Advisory Breakdown */
    var members = vas.members || [];
    var mW = 540, mH = 210;
    var mSvg = makeSvg(mW, mH, "Visual-asset suite advisory counts across srcset-width, anchor-rel, and icon-manifest");
    var maxAdv = Math.max.apply(null, members.map(function (m) { return m.advisories || 0; }).concat([10]));
    var mlx = 148, mbw = 310;
    members.forEach(function (m, i) {
      var y = 38 + i * 50;
      var wBar = Math.max(4, ((m.advisories || 0) / maxAdv) * mbw);
      var col = i === 0 ? COLORS.am : (i === 1 ? COLORS.cy : COLORS.pu);
      var g = svgEl("g");
      g.appendChild(svgEl("text", { x: mlx - 10, y: y + 14, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end" }, m.member));
      g.appendChild(svgEl("rect", { x: mlx, y: y, width: wBar, height: 24, rx: 4, fill: col }));
      g.appendChild(svgEl("text", { x: mlx + wBar + 8, y: y + 16, fill: COLORS.fg, "font-size": 11 }, m.advisories + " adv / " + m.errors + " E"));
      g.appendChild(svgEl("text", { x: mlx, y: y + 36, fill: COLORS.fg3, "font-size": 9 }, m.script + " (rc=" + m.rc + ")"));
      bindHit(g, function () {
        byId("so-detail").textContent = "Suite Member: " + m.member + " (" + m.script + ") | Label: " + m.label + " | rc=" + m.rc + " | Errors: " + m.errors + " | Advisories: " + m.advisories + " | Census: " + JSON.stringify(m.census) + ".";
      });
      mSvg.appendChild(g);
    });
    clear(byId("so-suite-chart"));
    byId("so-suite-chart").appendChild(mSvg);

    /* Chart 3: Filtered OG & Srcset Findings */
    var shown = rows.slice(0, 16);
    var fW = 920, fH = Math.max(96, 36 + shown.length * 24);
    var fSvg = makeSvg(fW, fH, "Filtered OG dimension and srcset width findings");
    if (!shown.length) {
      fSvg.appendChild(svgEl("text", { x: 24, y: 48, fill: COLORS.fg3, "font-size": 12 }, "No findings match the active filter."));
    } else {
      shown.forEach(function (r, i) {
        var y = 18 + i * 24;
        var isErr = r.source === "og-image-dims" && r.code === "G1";
        var col = isErr ? COLORS.rd : (r.source === "og-image-dims" ? COLORS.am : COLORS.cy);
        var g = svgEl("g");
        g.appendChild(svgEl("rect", { x: 6, y: y - 3, width: fW - 12, height: 21, rx: 4, fill: COLORS.panel }));
        g.appendChild(svgEl("rect", { x: 6, y: y - 3, width: 6, height: 21, rx: 2, fill: col }));
        g.appendChild(svgEl("text", { x: 22, y: y + 11, fill: col, "font-size": 10 }, r.code));
        g.appendChild(svgEl("text", { x: 64, y: y + 11, fill: COLORS.fg2, "font-size": 10 }, trunc(r.where, 38)));
        g.appendChild(svgEl("text", { x: 350, y: y + 11, fill: COLORS.fg3, "font-size": 10 }, trunc(r.detail, 76)));
        bindHit(g, function () {
          byId("so-detail").textContent = "[" + r.source + "] " + r.law + " @ " + r.where + " \u2014 " + r.detail;
        });
        fSvg.appendChild(g);
      });
    }
    clear(byId("so-findings-chart"));
    byId("so-findings-chart").appendChild(fSvg);

    /* Tables */
    var tWrap = byId("so-tables");
    clear(tWrap);
    tWrap.appendChild(buildTable(
      "Unique OG Assets (og-image-dims-2026-12-24.json, N = " + assets.length + ")",
      ["Asset", "Width", "Height", "Ratio", "Exists", "Pages"],
      assets.map(function (a) {
        var ratio = a.h ? (a.w / a.h).toFixed(2) : "n/a";
        return [a.asset, a.w, a.h, ratio, String(a.exists), a.pages];
      })
    ));
    tWrap.appendChild(buildTable(
      "Filtered OG & Srcset Findings (" + rows.length + " rows)",
      ["Source", "Code", "Law", "Where", "Detail"],
      rows.map(function (r) { return [r.source, r.code, r.law, r.where, r.detail]; })
    ));
    tWrap.appendChild(buildTable(
      "Visual-Asset Suite Members (visual-asset-suite-2026-12-24.json, N = " + members.length + ")",
      ["Member", "Script", "rc", "Errors", "Advisories", "Label"],
      members.map(function (m) { return [m.member, m.script, m.rc, m.errors, m.advisories, m.label]; })
    ));
  }

  /* ---------------- LAB 03: Icon, VideoObject & Preload/Defer Loading ---------------- */
  function getFilteredScripts() {
    return (DATA.parity_scripts || []).filter(function (s) {
      return state.mlFamily === "all" || s.family === state.mlFamily;
    });
  }

  function renderManifestLoad() {
    var imp = DATA.icon_manifest_parity;
    var vo = DATA.videoobject_manifest_parity;
    var scs = getFilteredScripts();
    var totLines = scs.reduce(function (acc, s) { return acc + s.lines; }, 0);

    byId("ml-script-label").textContent = (state.mlFamily === "all" ? "All " : "") + scs.length + " Scripts (" + fmtInt(totLines) + "L)";

    addKpis(byId("ml-kpis"), [
      {
        label: "Icon Sets (89 Pages)",
        val: imp.icon_sets.length + " sets",
        sub: imp.errors + " errors \u00b7 " + imp.advisories + " advisories \u00b7 0 manifests",
        tone: "am"
      },
      {
        label: "VideoObject Parity",
        val: vo.passed ? "4 / 4 PASS" : "FAIL",
        sub: vo.video_objects + " VideoObjects \u00b7 " + vo.manifest_entries + " manifest entries (" + vo.pages_scanned + " pages)",
        tone: vo.passed ? "em" : "rd"
      },
      {
        label: "Read-Only Auditors",
        val: DATA.n_parity_scripts + " CLIs",
        sub: fmtInt(DATA.parity_scripts_lines_total) + " lines \u00b7 " + fmtBytes(DATA.parity_scripts_bytes_total),
        tone: "cy"
      },
      {
        label: "Favicon Divergence",
        val: "66 vs 23",
        sub: "66 favicon.svg \u00b7 23 empty icon declarations",
        tone: "pu"
      }
    ]);

    /* Chart 1: Icon-Set Coverage */
    var sets = imp.icon_sets || [];
    var iW = 540, iH = 195;
    var iSvg = makeSvg(iW, iH, "Icon-set distribution across 89 scanned portfolio HTML pages");
    var maxP = imp.pages || 89;
    var ilx = 175, ibw = 290;
    sets.forEach(function (st, idx) {
      var y = 38 + idx * 54;
      var label = st.refs && st.refs.length ? st.refs.map(function (r) { return r[1]; }).join(", ") : "(no icon links)";
      var wBar = Math.max(4, (st.pages / maxP) * ibw);
      var col = idx === 0 ? COLORS.em : COLORS.am;
      iSvg.appendChild(svgEl("text", { x: ilx - 10, y: y + 16, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end" }, trunc(label, 22)));
      iSvg.appendChild(svgEl("rect", { x: ilx, y: y, width: wBar, height: 26, rx: 4, fill: col }));
      iSvg.appendChild(svgEl("text", { x: ilx + wBar + 8, y: y + 17, fill: COLORS.fg, "font-size": 11 }, st.pages + " / " + maxP + " pages (" + ((st.pages / maxP) * 100).toFixed(1) + "%)"));
    });
    iSvg.appendChild(svgEl("text", { x: 24, y: 162, fill: COLORS.fg3, "font-size": 10 }, "Advisories: icon_set_mismatch=" + (imp.finding_codes.icon_set_mismatch || 0) + " | no_apple_touch_icon=" + (imp.finding_codes.no_apple_touch_icon || 0) + " | no_manifest_link=" + (imp.finding_codes.no_manifest_link || 0)));
    clear(byId("ml-icon-chart"));
    byId("ml-icon-chart").appendChild(iSvg);

    /* Chart 2: VideoObject P1-P4 Parity */
    var checks = vo.checks || [];
    var vW = 540, vH = 195;
    var vSvg = makeSvg(vW, vH, "VideoObject manifest parity checks P1 through P4");
    checks.forEach(function (c, i) {
      var y = 22 + i * 40;
      vSvg.appendChild(svgEl("rect", { x: 12, y: y, width: vW - 24, height: 32, rx: 6, fill: COLORS.panel, stroke: c.ok ? COLORS.em : COLORS.rd, "stroke-width": 1.2 }));
      vSvg.appendChild(svgEl("text", { x: 26, y: y + 20, fill: c.ok ? COLORS.em : COLORS.rd, "font-size": 11 }, c.ok ? "PASS" : "FAIL"));
      vSvg.appendChild(svgEl("text", { x: 76, y: y + 20, fill: COLORS.fg, "font-size": 11 }, c.check));
      vSvg.appendChild(svgEl("text", { x: 190, y: y + 20, fill: COLORS.fg2, "font-size": 10 }, trunc(c.detail, 48)));
    });
    clear(byId("ml-video-chart"));
    byId("ml-video-chart").appendChild(vSvg);

    /* Runbook Script Cards */
    var grid = byId("ml-scripts-grid");
    clear(grid);
    scs.forEach(function (s) {
      var card = el("article", { class: "abc-script-card" });
      var top = el("div", { class: "abc-script-top" });
      top.appendChild(el("span", { class: "abc-script-wave" }, s.wave));
      top.appendChild(el("span", { class: "abc-script-meta" }, s.lines + "L \u00b7 " + fmtBytes(s.bytes)));
      card.appendChild(top);
      card.appendChild(el("div", { class: "abc-script-name" }, s.name));
      card.appendChild(el("p", { class: "abc-script-desc" }, s.summary));
      card.appendChild(el("div", { class: "abc-script-laws" }, s.laws));
      card.appendChild(el("pre", { class: "abc-script-cmd" }, s.cmd));
      var copyBtn = el("button", { type: "button", class: "abc-chip" }, "Copy Command");
      copyBtn.addEventListener("click", function () {
        copyText(s.cmd, "ml-status", s.name);
      });
      card.appendChild(copyBtn);
      grid.appendChild(card);
    });

    /* Tables */
    var tWrap = byId("ml-tables");
    clear(tWrap);
    tWrap.appendChild(buildTable(
      "Icon & Manifest Findings (icon-manifest-parity-2026-12-24.json, N = " + imp.findings.length + ")",
      ["Code", "Law", "Page", "Detail"],
      (imp.findings || []).map(function (f) { return [f.code, f.law, f.page, f.detail]; })
    ));
    tWrap.appendChild(buildTable(
      "VideoObject Parity Checks (videoobject-manifest-parity-audit.json, N = " + checks.length + ")",
      ["Check", "Status", "Detail"],
      checks.map(function (c) { return [c.check, c.ok ? "PASS" : "FAIL", c.detail]; })
    ));
    tWrap.appendChild(buildTable(
      "Read-Only Media & Loading Auditors (l3-portfolio/scripts/*.py, filtered: " + scs.length + ")",
      ["Wave", "Family", "Script", "Lines", "Bytes", "CLI Command"],
      scs.map(function (s) { return [s.wave, s.family, s.name, s.lines, fmtInt(s.bytes), s.cmd]; })
    ));
  }

  /* ---------------- LAB 04: Flagship Explainer & Benchmark-Citation Coverage ---------------- */
  function getFilteredCitations() {
    var q = state.ecSearch.trim().toLowerCase();
    var files = (DATA.benchmark_citation.files || []).slice();
    if (q) {
      files = files.filter(function (f) {
        return f.path.toLowerCase().indexOf(q) >= 0;
      });
    }
    return files.sort(function (a, b) { return b.coverage_pct - a.coverage_pct; });
  }

  function renderExplainerCite() {
    var fe = DATA.flagship_explainer;
    var bc = DATA.benchmark_citation;
    var bd = DATA.bench_delta_summary;
    var files = getFilteredCitations();
    var q = state.ecSearch.trim().toLowerCase();
    var targets = (fe.targets || []).filter(function (t) {
      return !q || t.target.toLowerCase().indexOf(q) >= 0;
    });

    byId("ec-target-val").textContent = state.ecTargetPct.toFixed(1) + "% target";
    byId("ec-count-label").textContent = files.length + " case studies";

    var neededClaims = Math.ceil((state.ecTargetPct / 100) * bc.summary.claim_count);
    var gapClaims = Math.max(0, neededClaims - bc.summary.covered_claims);

    addKpis(byId("ec-kpis"), [
      {
        label: "Flagship Explainers",
        val: fe.targets_with_explainer_section + " / " + fe.targets_audited,
        sub: fe.targets_with_card + " cards \u00b7 " + fe.targets_with_deepdive_target + " deep-dives \u00b7 " + fe.finding_count + " findings",
        tone: "am"
      },
      {
        label: "Citation Coverage",
        val: bc.summary.coverage_pct.toFixed(2) + "%",
        sub: bc.summary.covered_claims + " / " + fmtInt(bc.summary.claim_count) + " claims (" + bc.summary.citation_count + " citations)",
        tone: "cy"
      },
      {
        label: "Gap to " + state.ecTargetPct.toFixed(1) + "% Goal",
        val: "+" + fmtInt(gapClaims) + " claims",
        sub: "Target: " + fmtInt(neededClaims) + " covered \u00b7 " + bc.summary.broken_internal + " broken internal",
        tone: gapClaims === 0 ? "em" : "pu"
      },
      {
        label: "Bench-Delta (Unpaired)",
        val: bd.counts.R2 + " R2 rows",
        sub: "baseline=" + bd.counts.metrics_baseline + " \u00b7 candidate=" + bd.counts.metrics_candidate + " (no % delta)",
        tone: "pu"
      }
    ]);

    /* Chart 1: Flagship Readiness Matrix */
    var fW = 540, fH = Math.max(120, 48 + targets.length * 24);
    var fSvg = makeSvg(fW, fH, "Flagship explainer readiness matrix across card, deep-dive, explainer, video, and cue checks");
    var cols = ["Card", "Dive", "Expl", "Vid", "Cue"];
    var colX = [330, 372, 414, 456, 498];
    cols.forEach(function (lbl, idx) {
      fSvg.appendChild(svgEl("text", { x: colX[idx], y: 18, fill: COLORS.fg3, "font-size": 9, "text-anchor": "middle" }, lbl));
    });
    targets.forEach(function (t, i) {
      var y = 28 + i * 24;
      var flags = [!!t.card, !!t.deepdive_target, !!t.explainer_section, (t.video_refs || []).length > 0, (t.chapter_cues || 0) > 0];
      var g = svgEl("g");
      g.appendChild(svgEl("rect", { x: 4, y: y - 2, width: fW - 8, height: 20, rx: 4, fill: "transparent" }));
      g.appendChild(svgEl("text", { x: 306, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end" }, trunc(baseName(t.target), 38)));
      flags.forEach(function (ok, idx) {
        g.appendChild(svgEl("rect", {
          x: colX[idx] - 12, y: y + 1, width: 24, height: 14, rx: 3,
          fill: ok ? COLORS.em : COLORS.panel2,
          stroke: ok ? COLORS.em : COLORS.rd, "stroke-width": 0.9
        }));
      });
      bindHit(g, function () {
        byId("ec-detail").textContent = "Flagship: " + t.target + " | Card: " + t.card + " | Deep-Dive: " + t.deepdive_target + " | Explainer Section: " + t.explainer_section + " | Video Refs: " + (t.video_refs || []).length + " | Chapter Cues: " + t.chapter_cues + ".";
      });
      fSvg.appendChild(g);
    });
    clear(byId("ec-flagship-chart"));
    byId("ec-flagship-chart").appendChild(fSvg);

    /* Chart 2: Unpaired Bench-Delta R2 Metrics */
    var rowsR2 = (bd.rows || []).filter(function (r) { return r.key !== "wave"; }).slice(0, 12);
    var dW = 540, dH = Math.max(120, 44 + rowsR2.length * 22);
    var dSvg = makeSvg(dW, dH, "Unpaired candidate metrics from bench-delta-summary-audit.json");
    var maxCand = Math.max.apply(null, rowsR2.map(function (r) { return Number(r.candidate) || 0; }).concat([1]));
    var dlx = 260, dbw = 210;
    rowsR2.forEach(function (r, i) {
      var y = 20 + i * 22;
      var val = Number(r.candidate) || 0;
      var wBar = Math.max(3, (val / maxCand) * dbw);
      var g = svgEl("g");
      g.appendChild(svgEl("text", { x: dlx - 8, y: y + 11, fill: COLORS.fg2, "font-size": 9, "text-anchor": "end" }, trunc(r.key, 36)));
      g.appendChild(svgEl("rect", { x: dlx, y: y + 1, width: wBar, height: 13, rx: 3, fill: COLORS.pu }));
      g.appendChild(svgEl("text", { x: dlx + wBar + 6, y: y + 11, fill: COLORS.fg3, "font-size": 9 }, r.candidate + " (R2)"));
      bindHit(g, function () {
        byId("ec-detail").textContent = "Bench-Delta (UNPAIRED): " + r.key + " | Baseline: " + r.baseline + " | Candidate: " + r.candidate + " | Delta: " + r.delta + " | Flag: " + r.flag + " (wave 335 CLI parity snapshot).";
      });
      dSvg.appendChild(g);
    });
    clear(byId("ec-delta-chart"));
    byId("ec-delta-chart").appendChild(dSvg);

    /* Chart 3: Benchmark Citation Coverage % */
    var topC = files.slice(0, 18);
    var cW = 920, cH = Math.max(100, 44 + topC.length * 22);
    var cSvg = makeSvg(cW, cH, "Case-study benchmark citation coverage percentages compared against simulated goal");
    var maxPct = Math.max(state.ecTargetPct * 1.1, topC.length ? topC[0].coverage_pct : 10, 5);
    var clx = 310, cbw = 500;
    var goalX = clx + (state.ecTargetPct / maxPct) * cbw;
    cSvg.appendChild(svgEl("line", { x1: goalX, y1: 16, x2: goalX, y2: cH - 14, stroke: COLORS.cy, "stroke-width": 1.4, "stroke-dasharray": "4,3" }));
    cSvg.appendChild(svgEl("text", { x: goalX, y: 11, fill: COLORS.cy, "font-size": 9.5, "text-anchor": "middle" }, state.ecTargetPct.toFixed(1) + "% goal"));

    topC.forEach(function (f, i) {
      var y = 24 + i * 22;
      var wBar = Math.max(2, (f.coverage_pct / maxPct) * cbw);
      var meets = f.coverage_pct >= state.ecTargetPct;
      var g = svgEl("g");
      g.appendChild(svgEl("rect", { x: 4, y: y - 2, width: cW - 8, height: 19, rx: 3, fill: "transparent" }));
      g.appendChild(svgEl("text", { x: clx - 8, y: y + 11, fill: COLORS.fg2, "font-size": 9.5, "text-anchor": "end" }, trunc(baseName(f.path), 40)));
      g.appendChild(svgEl("rect", { x: clx, y: y + 1, width: wBar, height: 13, rx: 3, fill: meets ? COLORS.em : COLORS.am }));
      g.appendChild(svgEl("text", { x: clx + wBar + 6, y: y + 11, fill: COLORS.fg3, "font-size": 9 }, f.coverage_pct.toFixed(2) + "% (" + f.covered + "/" + f.claims + ")"));
      bindHit(g, function () {
        byId("ec-detail").textContent = "Case Study: " + f.path + " | Claims: " + f.claims + " | Citations: " + f.citations + " | Covered: " + f.covered + " (" + f.coverage_pct.toFixed(2) + "%) | Links: " + f.internal_links + " int, " + f.external_links + " ext, " + f.broken_internal + " broken.";
      });
      cSvg.appendChild(g);
    });
    clear(byId("ec-citation-chart"));
    byId("ec-citation-chart").appendChild(cSvg);

    /* Tables */
    var tWrap = byId("ec-tables");
    clear(tWrap);
    tWrap.appendChild(buildTable(
      "Flagship Explainer Readiness (flagship-explainer-coverage.json, N = " + targets.length + ")",
      ["Target", "Card", "Deep-Dive", "Explainer", "Video Refs", "Chapter Cues"],
      targets.map(function (t) { return [t.target, String(t.card), String(t.deepdive_target), String(t.explainer_section), (t.video_refs || []).length, t.chapter_cues]; })
    ));
    tWrap.appendChild(buildTable(
      "Flagship Explainer Findings (N = " + fe.findings.length + ")",
      ["Target", "Rule", "Detail"],
      (fe.findings || []).map(function (f) { return [f.target, f.rule, f.detail]; })
    ));
    tWrap.appendChild(buildTable(
      "Benchmark-Citation Coverage (benchmark-citation-coverage.json, filtered: " + files.length + ")",
      ["Case Study", "Claims", "Citations", "Covered", "Coverage %", "Int Links", "Ext Links", "Broken"],
      files.map(function (f) { return [f.path, f.claims, f.citations, f.covered, f.coverage_pct.toFixed(2) + "%", f.internal_links, f.external_links, f.broken_internal]; })
    ));
    tWrap.appendChild(buildTable(
      "Unpaired Bench-Delta Metrics (bench-delta-summary-audit.json, N = " + bd.rows.length + " R2)",
      ["Metric Key", "Baseline", "Candidate", "Delta", "Flag"],
      (bd.rows || []).map(function (r) { return [r.key, r.baseline, r.candidate, r.delta, r.flag]; })
    ));
  }

  /* ---------------- Provenance Registry & Print Brief ---------------- */
  function renderProvenance() {
    var wrap = byId("abc-prov-table");
    clear(wrap);
    wrap.appendChild(buildTable(
      "Source Provenance Registry (" + DATA.n_datasets + " read-only reports/*.json files, " + fmtInt(DATA.sources_total_bytes) + " bytes, pii_paths = 0)",
      ["Lab", "Report Path", "Provenance", "Primary N", "Bytes", "Summary Note"],
      (DATA.sources || []).map(function (s) {
        return [s.lab.toUpperCase(), s.path, s.provenance.toUpperCase(), fmtInt(s.n_primary), fmtInt(s.bytes), s.note];
      })
    ));
  }

  function renderPrintBrief() {
    var brief = byId("abc-print-brief");
    clear(brief);
    brief.appendChild(el("h2", null, "Executive Summary \u2014 PF-31 / W67-2 Asset & Citation Audit Brief"));
    var grid = el("div", { class: "abc-print-grid" });
    var boxes = [
      ["LAB 01 \u00b7 Asset Byte-Budget & Delta", "85 media assets (3.90 MB; D1:1, D4:32, A2:53, A3:2). Baseline: 88 pages, 64 bundles (1,388.6 KB raw -> 346.6 KB gz, 0.25 ratio). 4 byte-budget dim findings."],
      ["LAB 02 \u00b7 Srcset, OG Dims & Suite", "116 <img> tags (0 srcset, 43 Y3 advisories). OG dims: 89 pages, 75 tags, 28 unique assets (14 G1, 2 G7, 2 G8). Suite: 282 advisories, 0 errors."],
      ["LAB 03 \u00b7 Icons, VideoObj & Loading", "Icons: 66 favicon.svg vs 23 empty (25 advisories, 0 errors). VideoObject: 4/4 parity checks PASS. 8 read-only stdlib CLIs (4,310 lines, 196,689 bytes)."],
      ["LAB 04 \u00b7 Explainers & Citations", "12 flagships (11 cards, 11 deep-dives, 6 explainers, 7 findings). 33 case studies: 2,851 claims, 362 citations, 78 covered (2.74%). Bench-delta: 18 unpaired R2 rows."]
    ];
    boxes.forEach(function (b) {
      var box = el("div", { class: "abc-print-box" });
      box.appendChild(el("h3", null, b[0]));
      box.appendChild(el("p", null, b[1]));
      grid.appendChild(box);
    });
    brief.appendChild(grid);
    brief.appendChild(buildTable(
      "Committed Read-Only Report Inputs (11 files, 130,368 bytes, pii_paths = 0)",
      ["Lab", "Path", "Provenance", "N", "Bytes"],
      (DATA.sources || []).map(function (s) { return [s.lab.toUpperCase(), s.path, s.provenance.toUpperCase(), fmtInt(s.n_primary), fmtInt(s.bytes)]; })
    ));
    brief.appendChild(buildTable(
      "Read-Only Media & Loading Auditor Scripts (l3-portfolio/scripts/*.py, 8 files, 4,310 lines)",
      ["Wave", "Family", "Script", "Lines", "Bytes"],
      (DATA.parity_scripts || []).map(function (s) { return [s.wave, s.family, s.name, s.lines, fmtInt(s.bytes)]; })
    ));
  }

  /* ---------------- Exports ---------------- */
  function buildExportData(lab) {
    if (lab === "byte-budget") {
      var bundles = getFilteredBundles();
      return {
        filename: "pf31-asset-byte-budget",
        headers: ["file", "kind", "raw_kb", "transfer_kb", "ratio"],
        rows: bundles.map(function (f) { return [f.file, f.kind, f.raw_kb, f.transfer_kb, f.ratio]; }),
        json: { lab: lab, ceiling_kib_sim: state.bbCeilingKiB, bundles: bundles, linter_laws: DATA.asset_budget_linter.law_counts, byte_budget_findings: DATA.asset_byte_budget.findings }
      };
    }
    if (lab === "srcset-og") {
      var rows = getFilteredOgAndSrcset();
      return {
        filename: "pf31-srcset-og-suite",
        headers: ["source", "code", "law", "where", "detail"],
        rows: rows.map(function (r) { return [r.source, r.code, r.law, r.where, r.detail]; }),
        json: { lab: lab, count: rows.length, rows: rows, suite_combined: DATA.visual_asset_suite.combined }
      };
    }
    if (lab === "manifest-load") {
      var scs = getFilteredScripts();
      return {
        filename: "pf31-manifest-loading-runbooks",
        headers: ["wave", "family", "name", "lines", "bytes", "laws", "cmd"],
        rows: scs.map(function (s) { return [s.wave, s.family, s.name, s.lines, s.bytes, s.laws, s.cmd]; }),
        json: { lab: lab, icon_finding_codes: DATA.icon_manifest_parity.finding_codes, videoobject_passed: DATA.videoobject_manifest_parity.passed, scripts: scs }
      };
    }
    var cites = getFilteredCitations();
    return {
      filename: "pf31-explainer-citation-coverage",
      headers: ["path", "claims", "citations", "covered", "coverage_pct", "internal_links", "external_links", "broken_internal"],
      rows: cites.map(function (f) { return [f.path, f.claims, f.citations, f.covered, f.coverage_pct, f.internal_links, f.external_links, f.broken_internal]; }),
      json: { lab: lab, goal_pct_sim: state.ecTargetPct, summary: DATA.benchmark_citation.summary, flagship_findings: DATA.flagship_explainer.findings, files: cites }
    };
  }

  function handleExport(kind, lab) {
    var ex = buildExportData(lab);
    var statusMap = {
      "byte-budget": "bb-status",
      "srcset-og": "so-status",
      "manifest-load": "ml-status",
      "explainer-cite": "ec-status"
    };
    if (kind === "csv") {
      var lines = [ex.headers.map(csvCell).join(",")];
      ex.rows.forEach(function (r) { lines.push(r.map(csvCell).join(",")); });
      downloadBlob(ex.filename + ".csv", "text/csv;charset=utf-8", lines.join("\n") + "\n");
      setStatus(statusMap[lab], "Exported " + ex.filename + ".csv (" + ex.rows.length + " rows, formula-safe).");
    } else {
      downloadBlob(ex.filename + ".json", "application/json;charset=utf-8", JSON.stringify(ex.json, null, 2) + "\n");
      setStatus(statusMap[lab], "Exported " + ex.filename + ".json.");
    }
  }

  /* ---------------- ARIA Tabs & Events ---------------- */
  function activateTab(tabId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var isSelected = id === tabId;
      var btn = byId("tab-" + id);
      var panel = byId("panel-" + id);
      if (btn) {
        btn.setAttribute("aria-selected", isSelected ? "true" : "false");
        btn.setAttribute("tabindex", isSelected ? "0" : "-1");
        if (isSelected && focusTab) {
          btn.focus();
        }
      }
      if (panel) {
        if (isSelected) { panel.removeAttribute("hidden"); }
        else { panel.setAttribute("hidden", ""); }
      }
    });
  }

  function bindEvents() {
    var tabs = LAB_IDS.map(function (id) { return byId("tab-" + id); }).filter(Boolean);
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % tabs.length; }
        else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + tabs.length) % tabs.length; }
        else if (ev.key === "Home") { nextIdx = 0; }
        else if (ev.key === "End") { nextIdx = tabs.length - 1; }
        else { return; }
        ev.preventDefault();
        activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
      });
    });

    document.querySelectorAll("[data-bb-kind]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.bbKind = btn.getAttribute("data-bb-kind");
        document.querySelectorAll("[data-bb-kind]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderByteBudget();
      });
    });
    byId("bb-ceiling-slider").addEventListener("input", function (ev) {
      state.bbCeilingKiB = Number(ev.target.value) || 150;
      renderByteBudget();
      setStatus("bb-status", budgetOverflowWarning(getOverCeilingAssets().length, DATA.asset_budget_linter.assets, state.bbCeilingKiB));
    });

    document.querySelectorAll("[data-so-law]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.soLaw = btn.getAttribute("data-so-law");
        document.querySelectorAll("[data-so-law]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderSrcsetOg();
      });
    });
    byId("so-search").addEventListener("input", function (ev) {
      state.soSearch = ev.target.value || "";
      renderSrcsetOg();
    });

    document.querySelectorAll("[data-ml-family]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.mlFamily = btn.getAttribute("data-ml-family");
        document.querySelectorAll("[data-ml-family]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderManifestLoad();
      });
    });

    byId("ec-target-slider").addEventListener("input", function (ev) {
      state.ecTargetPct = Number(ev.target.value) || 5.0;
      renderExplainerCite();
      var bc = DATA.benchmark_citation;
      var needed = Math.ceil((state.ecTargetPct / 100) * bc.summary.claim_count);
      setStatus("ec-status", citationGoalWarning(state.ecTargetPct, bc.summary.coverage_pct, Math.max(0, needed - bc.summary.covered_claims), needed, bc.summary.covered_claims));
    });
    byId("ec-search").addEventListener("input", function (ev) {
      state.ecSearch = ev.target.value || "";
      renderExplainerCite();
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        handleExport(btn.getAttribute("data-export"), btn.getAttribute("data-lab"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-copy-target");
        var pre = byId(targetId);
        if (!pre) { return; }
        var statusId = targetId === "repro-bb" ? "bb-status"
          : targetId === "repro-so" ? "so-status"
          : targetId === "repro-ml" ? "ml-status"
          : "ec-status";
        copyText(pre.textContent || "", statusId, targetId);
      });
    });
  }

  /* ---------------- Init ---------------- */
  bindEvents();
  renderByteBudget();
  renderSrcsetOg();
  renderManifestLoad();
  renderExplainerCite();
  renderProvenance();
  renderPrintBrief();
})();
