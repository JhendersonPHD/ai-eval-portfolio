/* ===========================================================================
   img-policy-budget-canonical-csp-videoobject-lab.js -- Pure-DOM zero-CDN
   interactive controller for PF-63 / W132-2. Strict textContent +
   createElementNS only: ZERO HTML-string DOM sinks, ZERO inline style
   mutations, ZERO external URLs beyond the W3C SVG namespace, formula-safe
   CSV/JSON/MD Blob export (=,+,-,@,\t,\r neutralized), ARIA tabs with
   ArrowLeft/ArrowRight/Home/End keyboard navigation, and 8 accessible inline
   SVGs (<title> + <desc id> + aria-labelledby + aria-describedby).
   =========================================================================== */
(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DATA = window.IMG_POLICY_CANONICAL_CSP_DATA;
  if (!DATA) {
    return;
  }

  var state = {
    tab: "img-policy-asset-budget-lab",
    v1: { filter: "all", query: "", maxKib: 150 },
    v2: { filter: "all", query: "", threshPct: 5 },
    v3: { filter: "all", query: "", maxHops: 1 },
    v4: { filter: "all", query: "", minLaws: 1 }
  };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) {
      node.className = cls;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i += 1) {
        node.setAttribute(keys[i], String(attrs[keys[i]]));
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clearNode(node) {
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function makeSvgRoot(idPrefix, width, height, titleText, descText) {
    var titleId = idPrefix + "-title";
    var descId = idPrefix + "-desc";
    var svg = svgEl("svg", {
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-labelledby": titleId,
      "aria-describedby": descId,
      focusable: "false"
    });
    svg.appendChild(svgEl("title", { id: titleId }, titleText));
    svg.appendChild(svgEl("desc", { id: descId }, descText));
    return svg;
  }

  function trunc(str, maxLen) {
    var s = String(str || "");
    if (s.length <= maxLen) {
      return s;
    }
    return s.slice(0, maxLen - 1) + "\u2026";
  }

  function neutralizeFormula(val) {
    var s = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(s)) {
      return "'" + s;
    }
    return s;
  }

  function csvSafeCell(val) {
    var s = neutralizeFormula(val);
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function mdSafeCell(val) {
    var s = neutralizeFormula(val).replace(/\r?\n/g, " ").replace(/\|/g, "\\|");
    return s || "-";
  }

  function downloadBlob(filename, mime, content) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function renderKpis(containerId, items) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    clearNode(box);
    for (var i = 0; i < items.length; i += 1) {
      var card = el("div", "ipb-kpi");
      card.appendChild(el("span", "ipb-kpi-label", items[i].label));
      card.appendChild(el("strong", "ipb-kpi-val", items[i].val));
      card.appendChild(el("span", "ipb-kpi-sub", items[i].sub));
      box.appendChild(card);
    }
  }

  function renderCliDeck(containerId, viewId, statusId) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    clearNode(box);
    var list = DATA.clis.filter(function (c) {
      return c.view_id === viewId;
    });
    for (var i = 0; i < list.length; i += 1) {
      (function (cli) {
        var card = el("article", "ipb-cli-card");
        var top = el("div", "ipb-cli-top");
        top.appendChild(el("span", "ipb-cli-name", cli.rel_path));
        top.appendChild(el("span", "ipb-cli-meta", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes + "B"));
        card.appendChild(top);
        card.appendChild(el("p", "ipb-cli-desc", cli.summary));
        card.appendChild(el("pre", "ipb-cli-cmd", cli.cmd));
        var btn = el("button", "ipb-copy-btn", "Copy CLI command");
        btn.type = "button";
        btn.addEventListener("click", function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(cli.cmd).then(function () {
              setStatus(statusId, "Copied " + cli.name + " command.");
            }, function () {
              setStatus(statusId, "Command ready: " + cli.name);
            });
          } else {
            setStatus(statusId, "Command ready: " + cli.name);
          }
        });
        card.appendChild(btn);
        box.appendChild(card);
      })(list[i]);
    }
  }

  function appendTableRows(tbodyId, rows, colCount) {
    var tbody = document.getElementById(tbodyId);
    if (!tbody) {
      return;
    }
    clearNode(tbody);
    if (!rows.length) {
      var trEmpty = el("tr");
      var tdEmpty = el("td", "ipb-empty", "No matching records for the active filter and search query.");
      tdEmpty.colSpan = colCount;
      trEmpty.appendChild(tdEmpty);
      tbody.appendChild(trEmpty);
      return;
    }
    for (var i = 0; i < rows.length; i += 1) {
      var r = rows[i];
      var tr = el("tr");
      for (var c = 0; c < r.cells.length; c += 1) {
        var cell = r.cells[c];
        var td = el("td", cell.cls || "");
        if (cell.code) {
          td.appendChild(el("code", "", cell.text));
        } else {
          td.textContent = String(cell.text);
        }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  /* =========================================================================
     VIEW 01: W207 Img Policy Drift + W253 Asset Budget Linter
     ========================================================================= */
  function getV1Rows() {
    var f = state.v1.filter;
    var q = state.v1.query.trim().toLowerCase();
    var cap = state.v1.maxKib;
    var out = [];

    if (f === "all" || f === "w207") {
      for (var i = 0; i < DATA.w207.findings.length; i += 1) {
        var fd = DATA.w207.findings[i];
        out.push({
          src: "W207 Drift",
          key: fd.law + " " + fd.key,
          status: fd.kind,
          tone: "ipb-tone-err",
          metric: fd.occurrences + " occ (" + fd.pages.join(", ") + ")",
          detail: "loading=" + fd.states.loading.join("/") + "; decoding=" + fd.states.decoding.join("/") + "; dims=" + fd.states.dims.join("/")
        });
      }
      for (var j = 0; j < DATA.w207.laws.length; j += 1) {
        var lw = DATA.w207.laws[j];
        out.push({
          src: "W207 " + (lw.severity === "error" ? "Law" : "Advisory"),
          key: lw.code + " (" + lw.kind + ")",
          status: lw.severity.toUpperCase(),
          tone: lw.count > 0 ? (lw.severity === "error" ? "ipb-tone-err" : "ipb-tone-warn") : "ipb-tone-ok",
          metric: String(lw.count),
          detail: lw.rule
        });
      }
    }

    if (f === "all" || f === "assets") {
      for (var a = 0; a < DATA.w253.top_assets.length; a += 1) {
        var asset = DATA.w253.top_assets[a];
        var over = asset.kib > cap;
        out.push({
          src: "W253 Media",
          key: asset.path,
          status: over ? "D1 OVER (" + cap + " KiB)" : "WITHIN BUDGET",
          tone: over ? "ipb-tone-err" : "ipb-tone-ok",
          metric: asset.kib.toFixed(1) + " KiB (" + asset.dims + ")",
          detail: asset.format.toUpperCase() + " header verified (" + asset.bytes + " B)"
        });
      }
    }

    if (f === "all" || f === "w253") {
      for (var k = 0; k < DATA.w253.laws.length; k += 1) {
        var wl = DATA.w253.laws[k];
        out.push({
          src: "W253 " + (wl.severity === "error" ? "Law" : "Advisory"),
          key: wl.code,
          status: wl.severity.toUpperCase(),
          tone: wl.count > 0 ? (wl.severity === "error" ? "ipb-tone-err" : "ipb-tone-warn") : "ipb-tone-ok",
          metric: String(wl.count),
          detail: wl.rule
        });
      }
    }

    if (f === "all" || f === "probes") {
      var allProbes = DATA.w207.probes.concat(DATA.w253.probes);
      for (var p = 0; p < allProbes.length; p += 1) {
        out.push({
          src: "Synthetic Probe",
          key: allProbes[p].id,
          status: allProbes[p].code,
          tone: "ipb-tone-info",
          metric: "probe",
          detail: allProbes[p].detail
        });
      }
    }

    if (!q) {
      return out;
    }
    return out.filter(function (r) {
      return (r.src + " " + r.key + " " + r.status + " " + r.metric + " " + r.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderV1Charts() {
    var bytesSlot = document.getElementById("v1-bytes-svg");
    var lawsSlot = document.getElementById("v1-laws-svg");
    if (!bytesSlot || !lawsSlot) {
      return;
    }
    var cap = state.v1.maxKib;
    var top10 = DATA.w253.top_assets.slice(0, 10);
    var W = 540;
    var H = 286;
    var left = 186;
    var plotW = 286;
    var maxScale = 400;

    var svg1 = makeSvgRoot(
      "svg-ipb-w253-bytes",
      W,
      H,
      "Top Media Corpus Assets vs Live W253 Byte Budget",
      "Horizontal bar chart comparing the 10 heaviest local media assets in KiB against the live adjustable byte budget threshold."
    );
    for (var g = 0; g <= 4; g += 1) {
      var gx = left + (plotW * g) / 4;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 16, x2: gx, y2: 248, class: "ipb-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 266, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g * 100) + "K"));
    }
    var capX = left + Math.round((Math.min(cap, maxScale) / maxScale) * plotW);
    svg1.appendChild(svgEl("line", { x1: capX, y1: 12, x2: capX, y2: 252, class: "ipb-svg-ref" }));
    svg1.appendChild(svgEl("text", { x: capX, y: 10, "text-anchor": "middle", class: "ipb-svg-val" }, "cap " + cap + "K"));

    for (var i = 0; i < top10.length; i += 1) {
      var a = top10[i];
      var y = 22 + i * 22;
      var bw = Math.max(4, Math.round((Math.min(a.kib, maxScale) / maxScale) * plotW));
      var baseName = a.path.split("/").pop();
      var cls = a.kib > cap ? "ipb-bar-rd" : "ipb-bar-em";
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 12, "text-anchor": "end", class: "ipb-svg-lbl" }, trunc(baseName, 24)));
      svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 15, rx: 3, class: cls }));
      svg1.appendChild(svgEl("text", { x: left + bw + 5, y: y + 12, class: "ipb-svg-val" }, a.kib.toFixed(1) + "K"));
    }
    clearNode(bytesSlot);
    bytesSlot.appendChild(svg1);

    // Chart 2: W207 + W253 Law & Advisory Distribution
    var bars = [
      { label: "W207 F3 loading", val: DATA.w207.summary.by_law.F3 || 0, cls: "ipb-bar-rd" },
      { label: "W207 F4 decoding", val: DATA.w207.summary.by_law.F4 || 0, cls: "ipb-bar-rd" },
      { label: "W207 A2-A4 adv", val: DATA.w207.summary.advisories, cls: "ipb-bar-cy" },
      { label: "W253 D1 >" + cap + "K", val: DATA.w253.top_assets.filter(function (x) { return x.kib > cap; }).length, cls: "ipb-bar-am" },
      { label: "W253 D2-D3-D5", val: 0, cls: "ipb-bar-em" },
      { label: "W253 D4 no alt", val: DATA.w253.law_counts.D4_alt_missing || 0, cls: "ipb-bar-rd" },
      { label: "W253 A2 orphan", val: DATA.w253.advisory_counts.A2_orphan_asset || 0, cls: "ipb-bar-pu" }
    ];
    var maxV = 140;
    var svg2 = makeSvgRoot(
      "svg-ipb-w207-laws",
      W,
      H,
      "W207 Image Policy Drift and W253 Asset Budget Law Tally",
      "Horizontal bar chart summarizing W207 loading and decoding drift counts alongside W253 oversized, missing-alt, header-error, and orphan counts."
    );
    var l2 = 146;
    var p2 = 326;
    for (var g2 = 0; g2 <= 4; g2 += 1) {
      var gx2 = l2 + (p2 * g2) / 4;
      svg2.appendChild(svgEl("line", { x1: gx2, y1: 16, x2: gx2, y2: 248, class: "ipb-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx2, y: 266, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g2 * 35)));
    }
    for (var j = 0; j < bars.length; j += 1) {
      var b = bars[j];
      var y2 = 24 + j * 31;
      var bw2 = b.val > 0 ? Math.max(6, Math.round((Math.min(b.val, maxV) / maxV) * p2)) : 3;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y2 + 14, "text-anchor": "end", class: "ipb-svg-lbl" }, b.label));
      svg2.appendChild(svgEl("rect", { x: l2, y: y2, width: bw2, height: 19, rx: 4, class: b.cls }));
      svg2.appendChild(svgEl("text", { x: l2 + bw2 + 6, y: y2 + 14, class: "ipb-svg-val" }, String(b.val)));
    }
    clearNode(lawsSlot);
    lawsSlot.appendChild(svg2);
  }

  function renderV1() {
    var cap = state.v1.maxKib;
    var overTop = DATA.w253.top_assets.filter(function (a) { return a.kib > cap; }).length;
    var outEl = document.getElementById("v1-kib-val");
    if (outEl) {
      outEl.textContent = cap + " KiB \u2192 " + overTop + "/24 top assets over cap";
    }
    var badge = document.getElementById("v1-status-badge");
    if (badge) {
      badge.textContent = "BUDGET " + cap + " KIB: " + overTop + " OVERSIZED";
    }
    renderKpis("v1-kpis", [
      { label: "W207 Keyed Assets", val: DATA.w207.summary.keyed_assets + " (" + DATA.w207.summary.multi_occurrence_assets + " multi)", sub: DATA.w207.summary.imgs_checked + " <img> across " + DATA.w207.summary.pages + " pages" },
      { label: "W207 Policy Drift", val: DATA.w207.summary.findings + " (F3 + F4)", sub: "videos.html hero poster only; 0 F1/F2" },
      { label: "W253 Media Corpus", val: DATA.w253.assets_total + " Headers", sub: (DATA.w253.bytes_total / (1024 * 1024)).toFixed(2) + " MiB total · 0 corrupt" },
      { label: "Live D1 / D4 Debt", val: overTop + " >" + cap + "K · 32 alt", sub: "0 byte/dim lies across 2 manifests" }
    ]);
    renderV1Charts();
    var rows = getV1Rows();
    appendTableRows("v1-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.src },
          { text: r.key, code: true },
          { text: r.status, cls: r.tone },
          { text: r.metric, cls: "ipb-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 02: W254 Bench Delta Summary + W263 JSON-LD Template Validator
     ========================================================================= */
  function evalW254Row(row, thresh) {
    var badSign = row.direction === "lower" ? -1 : 1;
    var worse = Math.max(0, -row.pct_num * badSign);
    var imp = Math.max(0, row.pct_num * badSign);
    if (Math.abs(row.pct_num) < 0.001 && row.flag === "same") {
      return { tier: "same", label: "SAME (A2)", tone: "ipb-tone-info" };
    }
    if (worse > thresh) {
      return { tier: "regression", label: "R1 REGRESSION (-" + worse.toFixed(1) + "%)", tone: "ipb-tone-err" };
    }
    if (worse > 0) {
      return { tier: "moved", label: "Within gate (-" + worse.toFixed(1) + "%)", tone: "ipb-tone-warn" };
    }
    if (imp > thresh) {
      return { tier: "improvement", label: "A1 IMPROVED (+" + imp.toFixed(1) + "%)", tone: "ipb-tone-ok" };
    }
    return { tier: "noise", label: "Within band (+" + imp.toFixed(1) + "%)", tone: "ipb-tone-info" };
  }

  function getV2Rows() {
    var f = state.v2.filter;
    var q = state.v2.query.trim().toLowerCase();
    var thresh = state.v2.threshPct;
    var out = [];

    if (f === "all" || f === "regressions" || f === "improvements") {
      for (var i = 0; i < DATA.w254.rows.length; i += 1) {
        var r = DATA.w254.rows[i];
        var ev = evalW254Row(r, thresh);
        if (f === "regressions" && ev.tier !== "regression") {
          continue;
        }
        if (f === "improvements" && ev.tier !== "improvement") {
          continue;
        }
        out.push({
          gate: "W254 Delta",
          key: r.key,
          mid: r.baseline + " \u2192 " + r.candidate,
          delta: r.pct + " (" + r.delta + ")",
          tone: ev.tone,
          verdict: r.direction + "-is-better \u00b7 " + ev.label
        });
      }
    }

    if (f === "all" || f === "jsonld") {
      for (var j = 0; j < DATA.w263.pages.length; j += 1) {
        var pg = DATA.w263.pages[j];
        out.push({
          gate: "W263 JSON-LD",
          key: pg.file,
          mid: pg.blocks + " blk / " + pg.nodes_checked + " nodes",
          delta: pg.violations + " violations",
          tone: pg.violations > 0 ? "ipb-tone-err" : "ipb-tone-ok",
          verdict: pg.detail
        });
      }
    }

    if (f === "all" || f === "probes") {
      for (var s = 0; s < DATA.w254.sweep_reference.length; s += 1) {
        var sw = DATA.w254.sweep_reference[s];
        out.push({
          gate: "W254 Sweep",
          key: sw.pair,
          mid: sw.metrics + " metrics",
          delta: sw.laws + " laws / " + sw.advisories + " adv",
          tone: sw.rc === 0 ? "ipb-tone-ok" : "ipb-tone-warn",
          verdict: "Committed 2026-12-24 sweep proof (rc=" + sw.rc + ")"
        });
      }
      for (var p = 0; p < DATA.w254.probes.length; p += 1) {
        var pr = DATA.w254.probes[p];
        out.push({
          gate: "Synthetic Probe",
          key: pr.id,
          mid: pr.code,
          delta: "probe",
          tone: "ipb-tone-info",
          verdict: pr.detail
        });
      }
    }

    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.gate + " " + row.key + " " + row.mid + " " + row.delta + " " + row.verdict).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderV2Charts() {
    var dSlot = document.getElementById("v2-deltas-svg");
    var jSlot = document.getElementById("v2-jsonld-svg");
    if (!dSlot || !jSlot) {
      return;
    }
    var thresh = state.v2.threshPct;
    var spotlight = DATA.w254.rows.slice(0, 6).concat(DATA.w254.rows.slice(8, 12));
    var W = 540;
    var H = 286;
    var svg1 = makeSvgRoot(
      "svg-ipb-w254-deltas",
      W,
      H,
      "W254 Benchmark Diverging Percentage Deltas",
      "Diverging bar chart plotting top regressions and top improvements between hosted loose and strict judge runs against the live percentage threshold."
    );
    var zeroX = 334;
    var halfW = 148;
    var clamp = 150;
    svg1.appendChild(svgEl("line", { x1: zeroX, y1: 14, x2: zeroX, y2: 254, class: "ipb-svg-axis" }));
    var tPx = Math.round((Math.min(thresh, clamp) / clamp) * halfW);
    svg1.appendChild(svgEl("line", { x1: zeroX - tPx, y1: 14, x2: zeroX - tPx, y2: 254, class: "ipb-svg-ref-rd" }));
    svg1.appendChild(svgEl("line", { x1: zeroX + tPx, y1: 14, x2: zeroX + tPx, y2: 254, class: "ipb-svg-ref" }));
    svg1.appendChild(svgEl("text", { x: zeroX, y: 270, "text-anchor": "middle", class: "ipb-svg-sub" }, "0% (\u00b1" + thresh + "% gate)"));

    for (var i = 0; i < spotlight.length; i += 1) {
      var r = spotlight[i];
      var ev = evalW254Row(r, thresh);
      var y = 20 + i * 23;
      var clamped = Math.max(-clamp, Math.min(clamp, r.pct_num));
      var w = Math.max(4, Math.round((Math.abs(clamped) / clamp) * halfW));
      var x = clamped < 0 ? zeroX - w : zeroX;
      var cls = ev.tier === "regression" ? "ipb-bar-rd" : (ev.tier === "improvement" ? "ipb-bar-em" : "ipb-bar-am");
      svg1.appendChild(svgEl("text", { x: 178, y: y + 12, "text-anchor": "end", class: "ipb-svg-lbl" }, trunc(r.key.replace("per_question.", ""), 24)));
      svg1.appendChild(svgEl("rect", { x: x, y: y, width: w, height: 15, rx: 3, class: cls }));
      var lblX = clamped < 0 ? x - 4 : x + w + 4;
      svg1.appendChild(svgEl("text", { x: lblX, y: y + 12, "text-anchor": clamped < 0 ? "end" : "start", class: "ipb-svg-val" }, r.pct));
    }
    clearNode(dSlot);
    dSlot.appendChild(svg1);

    // Chart 2: W263 JSON-LD pages & node counts
    var svg2 = makeSvgRoot(
      "svg-ipb-w263-schema",
      W,
      H,
      "W263 JSON-LD Template Validation Across 7 Scope Pages",
      "Horizontal bar chart of schema.org JSON-LD nodes checked per page across index.html and 6 case studies, highlighting the single missing datePublished violation."
    );
    var l2 = 224;
    var p2 = 246;
    var maxN = 40;
    for (var g = 0; g <= 4; g += 1) {
      var gx = l2 + (p2 * g) / 4;
      svg2.appendChild(svgEl("line", { x1: gx, y1: 16, x2: gx, y2: 244, class: "ipb-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx, y: 264, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g * 10)));
    }
    for (var j = 0; j < DATA.w263.pages.length; j += 1) {
      var pg = DATA.w263.pages[j];
      var y2 = 26 + j * 30;
      var bw = Math.max(8, Math.round((Math.min(pg.nodes_checked, maxN) / maxN) * p2));
      var cls2 = pg.violations > 0 ? "ipb-bar-rd" : "ipb-bar-cy";
      var shortName = pg.file.split("/").pop();
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y2 + 13, "text-anchor": "end", class: "ipb-svg-lbl" }, trunc(shortName, 28)));
      svg2.appendChild(svgEl("rect", { x: l2, y: y2, width: bw, height: 18, rx: 4, class: cls2 }));
      svg2.appendChild(svgEl("text", { x: l2 + bw + 6, y: y2 + 13, class: "ipb-svg-val" }, pg.nodes_checked + "n" + (pg.violations ? " (1 ERR)" : " OK")));
    }
    clearNode(jSlot);
    jSlot.appendChild(svg2);
  }

  function renderV2() {
    var thresh = state.v2.threshPct;
    var nReg = 0;
    var nImp = 0;
    for (var i = 0; i < DATA.w254.rows.length; i += 1) {
      var ev = evalW254Row(DATA.w254.rows[i], thresh);
      if (ev.tier === "regression") {
        nReg += 1;
      } else if (ev.tier === "improvement") {
        nImp += 1;
      }
    }
    var outEl = document.getElementById("v2-thresh-val");
    if (outEl) {
      outEl.textContent = "\u00b1" + thresh + "% \u2192 " + nReg + " R1 regressions";
    }
    var badge = document.getElementById("v2-status-badge");
    if (badge) {
      badge.textContent = "GATE \u00b1" + thresh + "%: " + nReg + " R1 / " + nImp + " A1";
    }
    renderKpis("v2-kpis", [
      { label: "W254 Paired Metrics", val: String(DATA.w254.counts.rows), sub: "0 R2 unpaired · 0 R3/R4" },
      { label: "Live R1 Regressions", val: nReg + " >" + thresh + "%", sub: nImp + " A1 improvements · 7 A2 noise" },
      { label: "W263 Pages / Nodes", val: DATA.w263.pages_audited + "p / " + DATA.w263.nodes_checked + "n", sub: "8 schema.org required-field maps" },
      { label: "W263 Violations", val: String(DATA.w263.violation_count), sub: "unified-kv missing datePublished" }
    ]);
    renderV2Charts();
    var rows = getV2Rows();
    appendTableRows("v2-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.gate },
          { text: r.key, code: true },
          { text: r.mid, cls: "ipb-mono" },
          { text: r.delta, cls: r.tone },
          { text: r.verdict }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 03: W194 Canonical-Host Redirect Linter + W368 Hreflang Symmetry
     ========================================================================= */
  function getV3Rows() {
    var f = state.v3.filter;
    var q = state.v3.query.trim().toLowerCase();
    var cap = state.v3.maxHops;
    var out = [];

    if (f === "all" || f === "routes") {
      for (var i = 0; i < DATA.w194.routes.length; i += 1) {
        var r = DATA.w194.routes[i];
        var hopVerdict = r.verdict;
        var tone = r.verdict === "ok" ? "ipb-tone-ok" : "ipb-tone-err";
        if (r.hops !== null && r.hops > cap) {
          hopVerdict = "C1 OVER CAP (" + r.hops + " > " + cap + ")";
          tone = "ipb-tone-err";
        } else if (r.hops !== null && r.hops === cap && cap > 0 && r.verdict === "ok") {
          hopVerdict = "A1 AT CAP (" + r.hops + " == " + cap + ")";
          tone = "ipb-tone-warn";
        }
        out.push({
          tool: "W194 Route",
          key: r.id,
          law: hopVerdict,
          tone: tone,
          pos: (r.hops === null ? "E0" : r.hops + " hops") + " / term " + (r.terminal === null ? "-" : r.terminal),
          detail: "url=" + r.url + " | canonical=" + r.canonical
        });
      }
    }

    if (f === "all" || f === "w194_laws") {
      for (var j = 0; j < DATA.w194.findings.length; j += 1) {
        var fd = DATA.w194.findings[j];
        out.push({
          tool: "W194 Finding",
          key: fd.subject,
          law: fd.law + " " + fd.kind,
          tone: "ipb-tone-err",
          pos: "log finding",
          detail: fd.detail
        });
      }
    }

    if (f === "all" || f === "w368_ex") {
      for (var k = 0; k < DATA.w368.examples_findings.length; k += 1) {
        var ef = DATA.w368.examples_findings[k];
        out.push({
          tool: "W368 Fixture",
          key: ef.page,
          law: ef.law + " finding",
          tone: "ipb-tone-err",
          pos: "L" + ef.line,
          detail: ef.detail
        });
      }
      for (var m = 0; m < DATA.w368.examples_advisories.length; m += 1) {
        var ea = DATA.w368.examples_advisories[m];
        out.push({
          tool: "W368 Fixture",
          key: ea.page,
          law: ea.law + " advisory",
          tone: "ipb-tone-warn",
          pos: "L" + ea.line,
          detail: ea.detail
        });
      }
    }

    if (f === "all" || f === "w368_site") {
      for (var s = 0; s < DATA.w368.site_findings.length; s += 1) {
        var sf = DATA.w368.site_findings[s];
        out.push({
          tool: "W368 Live Site",
          key: sf.page,
          law: sf.law + " finding",
          tone: "ipb-tone-warn",
          pos: "L" + sf.line,
          detail: sf.detail + " (untracked scratch file; never modified)"
        });
      }
      out.push({
        tool: "W368 Live Site",
        key: "site/*.html (" + DATA.w368.site_census.pages_total + " baseline)",
        law: "HTTPS & S1 CLEAN",
        tone: "ipb-tone-ok",
        pos: "0 slash conflicts",
        detail: DATA.w368.site_census.canonical_https + "/" + DATA.w368.site_census.pages_total + " pages declare valid https:// canonicals with 0 S1 trailing-slash clashes"
      });
    }

    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.tool + " " + row.key + " " + row.law + " " + row.pos + " " + row.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderV3Charts() {
    var hSlot = document.getElementById("v3-hops-svg");
    var sSlot = document.getElementById("v3-hreflang-svg");
    if (!hSlot || !sSlot) {
      return;
    }
    var cap = state.v3.maxHops;
    var W = 540;
    var H = 286;
    var hopRoutes = DATA.w194.routes.filter(function (r) { return r.hops !== null; }).slice(0, 12);
    var svg1 = makeSvgRoot(
      "svg-ipb-w194-hops",
      W,
      H,
      "W194 Redirect Hops per Route vs Live Cap",
      "Horizontal bar chart plotting redirect hop counts across canonical-host trace routes against the adjustable max_hops policy line."
    );
    var left = 156;
    var plotW = 310;
    var maxScale = 4;
    for (var g = 0; g <= 4; g += 1) {
      var gx = left + (plotW * g) / 4;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 16, x2: gx, y2: 256, class: "ipb-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 272, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g)));
    }
    var capX = left + Math.round((cap / maxScale) * plotW);
    svg1.appendChild(svgEl("line", { x1: capX, y1: 12, x2: capX, y2: 258, class: "ipb-svg-ref" }));
    svg1.appendChild(svgEl("text", { x: capX, y: 10, "text-anchor": "middle", class: "ipb-svg-val" }, "cap=" + cap));

    for (var i = 0; i < hopRoutes.length; i += 1) {
      var r = hopRoutes[i];
      var y = 20 + i * 19;
      var bw = r.hops > 0 ? Math.max(8, Math.round((Math.min(r.hops, maxScale) / maxScale) * plotW)) : 4;
      var cls = r.hops > cap ? "ipb-bar-rd" : (r.hops === cap && cap > 0 ? "ipb-bar-am" : "ipb-bar-em");
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 11, "text-anchor": "end", class: "ipb-svg-lbl" }, trunc(r.id, 20)));
      svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 13, rx: 3, class: cls }));
      svg1.appendChild(svgEl("text", { x: left + bw + 6, y: y + 11, class: "ipb-svg-val" }, r.hops + "h"));
    }
    clearNode(hSlot);
    hSlot.appendChild(svg1);

    // Chart 2: W194 + W368 combined law breakdown
    var items = [
      { label: "W194 C6 slash", val: DATA.w194.finding_kinds.trailing_slash_inconsistency || 0, cls: "ipb-bar-rd" },
      { label: "W194 E0 bad line", val: DATA.w194.finding_kinds.entry_incomplete || 0, cls: "ipb-bar-rd" },
      { label: "W194 C7 !canon", val: DATA.w194.finding_kinds.final_url_not_canonical || 0, cls: "ipb-bar-am" },
      { label: "W194 C1-C5,C8-C9", val: 7, cls: "ipb-bar-am" },
      { label: "W368 H2 asymm", val: DATA.w368.examples_by_law.H2 || 0, cls: "ipb-bar-pu" },
      { label: "W368 C1-C3+H3/H4", val: (DATA.w368.examples_census.findings || 0) - (DATA.w368.examples_by_law.H2 || 0), cls: "ipb-bar-cy" },
      { label: "W368 A1 x-def", val: DATA.w368.examples_census.advisories || 0, cls: "ipb-bar-cy" },
      { label: "Site S1 slash", val: DATA.w368.site_census.slash_conflicts || 0, cls: "ipb-bar-em" }
    ];
    var svg2 = makeSvgRoot(
      "svg-ipb-w368-symmetry",
      W,
      H,
      "W194 Canonical Redirect Laws and W368 Hreflang Symmetry Matrix",
      "Horizontal bar chart showing W194 redirect finding categories alongside W368 fixture hreflang symmetry errors and zero live site slash conflicts."
    );
    var l2 = 152;
    var p2 = 320;
    var max2 = 8;
    for (var g2 = 0; g2 <= 4; g2 += 1) {
      var gx2 = l2 + (p2 * g2) / 4;
      svg2.appendChild(svgEl("line", { x1: gx2, y1: 16, x2: gx2, y2: 252, class: "ipb-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx2, y: 270, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g2 * 2)));
    }
    for (var j = 0; j < items.length; j += 1) {
      var it = items[j];
      var y2 = 22 + j * 28;
      var bw2 = it.val > 0 ? Math.max(8, Math.round((Math.min(it.val, max2) / max2) * p2)) : 4;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y2 + 13, "text-anchor": "end", class: "ipb-svg-lbl" }, it.label));
      svg2.appendChild(svgEl("rect", { x: l2, y: y2, width: bw2, height: 17, rx: 4, class: it.cls }));
      svg2.appendChild(svgEl("text", { x: l2 + bw2 + 6, y: y2 + 13, class: "ipb-svg-val" }, String(it.val)));
    }
    clearNode(sSlot);
    sSlot.appendChild(svg2);
  }

  function renderV3() {
    var cap = state.v3.maxHops;
    var over = 0;
    var atCap = 0;
    for (var i = 0; i < DATA.w194.routes.length; i += 1) {
      var h = DATA.w194.routes[i].hops;
      if (h === null) {
        continue;
      }
      if (h > cap) {
        over += 1;
      } else if (h === cap && cap > 0) {
        atCap += 1;
      }
    }
    var outEl = document.getElementById("v3-hops-val");
    if (outEl) {
      outEl.textContent = "cap=" + cap + " hop" + (cap === 1 ? "" : "s") + " \u2192 " + over + " over / " + atCap + " at cap";
    }
    var badge = document.getElementById("v3-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + " HOP" + (cap === 1 ? "" : "S") + ": " + over + " ROUTES OVER CAP";
    }
    renderKpis("v3-kpis", [
      { label: "W194 Trace Routes", val: DATA.w194.routes_total + " (" + DATA.w194.lines_unreadable + " E0)", sub: "2 canonical hosts · 17 findings" },
      { label: "Live Cap Simulation", val: over + " Over / " + atCap + " At", sub: "cap=" + cap + " vs Googlebot tol=10" },
      { label: "W368 Fixture Stress", val: DATA.w368.examples_census.findings + " Laws / " + DATA.w368.examples_census.advisories + " A1", sub: "4 sym / 4 asym hreflang pairs" },
      { label: "W368 Live Site", val: DATA.w368.site_census.canonical_https + "/" + DATA.w368.site_census.pages_total + " HTTPS", sub: "0 S1 slash conflicts" }
    ]);
    renderV3Charts();
    var rows = getV3Rows();
    appendTableRows("v3-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.tool },
          { text: r.key, code: true },
          { text: r.law, cls: r.tone },
          { text: r.pos, cls: "ipb-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 04: W206 CSP Directive Lint + W218 VideoObject Manifest Parity
     ========================================================================= */
  function getV4Rows() {
    var f = state.v4.filter;
    var q = state.v4.query.trim().toLowerCase();
    var minL = state.v4.minLaws;
    var out = [];

    if (f === "all" || f === "csp_routes") {
      for (var i = 0; i < DATA.w206.policies.length; i += 1) {
        var pol = DATA.w206.policies[i];
        var hit = pol.laws.length >= minL;
        out.push({
          gate: "W206 CSP Route",
          key: pol.route + " (L" + pol.line + ")",
          status: pol.laws.length === 0 ? "CLEAN (0 LAWS)" : (hit ? "FLAGGED (>=" + minL + ")" : "BELOW CUTOFF"),
          tone: pol.laws.length === 0 ? "ipb-tone-ok" : (hit ? "ipb-tone-err" : "ipb-tone-warn"),
          metric: pol.directive_count + " dirs / " + pol.laws.length + "L / " + pol.advisories.length + "A",
          detail: (pol.laws.length ? "Laws: " + pol.laws.join(", ") : "Hardened policy") + (pol.advisories.length ? " | Adv: " + pol.advisories.join(", ") : "") + (pol.report_only ? " [Report-Only]" : "")
        });
      }
    }

    if (f === "all" || f === "csp_laws") {
      for (var j = 0; j < DATA.w206.findings.length; j += 1) {
        var cf = DATA.w206.findings[j];
        out.push({
          gate: "W206 CSP Law",
          key: cf.law + " " + cf.route,
          status: cf.kind,
          tone: "ipb-tone-err",
          metric: "L" + cf.line,
          detail: cf.detail
        });
      }
    }

    if (f === "all" || f === "vo_checks") {
      for (var c = 0; c < DATA.w218.checks.length; c += 1) {
        var chk = DATA.w218.checks[c];
        out.push({
          gate: "W218 Parity Gate",
          key: chk.check,
          status: chk.ok ? "PASS" : "AUDIT (P3)",
          tone: chk.ok ? "ipb-tone-ok" : "ipb-tone-warn",
          metric: chk.ok ? "24/24" : DATA.w218.unsanctioned_orphans.length + " unsanctioned",
          detail: chk.detail
        });
      }
      for (var u = 0; u < DATA.w218.unsanctioned_orphans.length; u += 1) {
        out.push({
          gate: "W218 P3 Orphan",
          key: DATA.w218.unsanctioned_orphans[u],
          status: "UNSANCTIONED",
          tone: "ipb-tone-warn",
          metric: "VideoObject",
          detail: "Site VideoObject slug not in videos/manifest.json or ORPHAN_ALLOWLIST"
        });
      }
    }

    if (f === "all" || f === "vo_manifest") {
      for (var m = 0; m < DATA.w218.manifest_sample.length; m += 1) {
        var ms = DATA.w218.manifest_sample[m];
        out.push({
          gate: "W218 Manifest",
          key: ms.slug,
          status: ms.has_vo && ms.embedded ? "P1/P2/P4 PASS" : "CHECK",
          tone: ms.has_vo && ms.embedded ? "ipb-tone-ok" : "ipb-tone-err",
          metric: ms.duration + " / " + (ms.poster_bytes / 1024).toFixed(1) + "K",
          detail: "1:1 VideoObject matched & embedded on site (mp4=" + (ms.mp4_bytes / 1024).toFixed(0) + " KiB)"
        });
      }
    }

    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.gate + " " + row.key + " " + row.status + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderV4Charts() {
    var cSlot = document.getElementById("v4-csp-svg");
    var vSlot = document.getElementById("v4-vo-svg");
    if (!cSlot || !vSlot) {
      return;
    }
    var minL = state.v4.minLaws;
    var W = 540;
    var H = 286;
    var svg1 = makeSvgRoot(
      "svg-ipb-csp-routes",
      W,
      H,
      "W206 CSP Route Laws and Advisories vs Triage Cutoff",
      "Horizontal bar chart comparing CSP blocking laws per route across the 8 header log entries against the adjustable triage cutoff."
    );
    var left = 186;
    var plotW = 280;
    var maxL = 5;
    for (var g = 0; g <= 5; g += 1) {
      var gx = left + (plotW * g) / 5;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 16, x2: gx, y2: 248, class: "ipb-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 266, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g)));
    }
    var cutX = left + Math.round((minL / maxL) * plotW);
    svg1.appendChild(svgEl("line", { x1: cutX, y1: 12, x2: cutX, y2: 252, class: "ipb-svg-ref" }));
    svg1.appendChild(svgEl("text", { x: cutX, y: 10, "text-anchor": "middle", class: "ipb-svg-val" }, "min=" + minL));

    for (var i = 0; i < DATA.w206.policies.length; i += 1) {
      var p = DATA.w206.policies[i];
      var y = 24 + i * 28;
      var nL = p.laws.length;
      var bw = nL > 0 ? Math.max(10, Math.round((Math.min(nL, maxL) / maxL) * plotW)) : 5;
      var cls = nL === 0 ? "ipb-bar-em" : (nL >= minL ? "ipb-bar-rd" : "ipb-bar-am");
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 13, "text-anchor": "end", class: "ipb-svg-lbl" }, trunc(p.route, 24)));
      svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 17, rx: 4, class: cls }));
      svg1.appendChild(svgEl("text", { x: left + bw + 6, y: y + 13, class: "ipb-svg-val" }, nL + "L/" + p.advisories.length + "A"));
    }
    clearNode(cSlot);
    cSlot.appendChild(svg1);

    // Chart 2: W218 VideoObject Parity Ledger
    var voBars = [
      { label: "Manifest Entries", val: DATA.w218.manifest_entries, cls: "ipb-bar-cy" },
      { label: "P1 1:1 Coverage", val: DATA.w218.manifest_entries - DATA.w218.missing_count, cls: "ipb-bar-em" },
      { label: "P2 Fields + Git", val: DATA.w218.manifest_entries - DATA.w218.bad_fields_count, cls: "ipb-bar-em" },
      { label: "P4 <video> Embeds", val: DATA.w218.embedded_slugs, cls: "ipb-bar-em" },
      { label: "Total Site VOs", val: DATA.w218.video_objects_total, cls: "ipb-bar-pu" },
      { label: "P3 Sanctioned", val: DATA.w218.sanctioned_orphans.length, cls: "ipb-bar-cy" },
      { label: "P3 Unsanctioned", val: DATA.w218.unsanctioned_orphans.length, cls: "ipb-bar-am" }
    ];
    var svg2 = makeSvgRoot(
      "svg-ipb-w218-parity",
      W,
      H,
      "W218 VideoObject JSON-LD to Manifest Parity Ledger",
      "Horizontal bar chart comparing 24 manifest entries passing P1, P2, and P4 checks against 45 total site VideoObjects and 17 unsanctioned hook orphans."
    );
    var l2 = 152;
    var p2 = 316;
    var max2 = 50;
    for (var g2 = 0; g2 <= 5; g2 += 1) {
      var gx2 = l2 + (p2 * g2) / 5;
      svg2.appendChild(svgEl("line", { x1: gx2, y1: 16, x2: gx2, y2: 248, class: "ipb-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx2, y: 266, "text-anchor": "middle", class: "ipb-svg-sub" }, String(g2 * 10)));
    }
    for (var j = 0; j < voBars.length; j += 1) {
      var vb = voBars[j];
      var y2 = 24 + j * 31;
      var bw2 = vb.val > 0 ? Math.max(8, Math.round((Math.min(vb.val, max2) / max2) * p2)) : 4;
      svg2.appendChild(svgEl("text", { x: l2 - 8, y: y2 + 14, "text-anchor": "end", class: "ipb-svg-lbl" }, vb.label));
      svg2.appendChild(svgEl("rect", { x: l2, y: y2, width: bw2, height: 19, rx: 4, class: vb.cls }));
      svg2.appendChild(svgEl("text", { x: l2 + bw2 + 6, y: y2 + 14, class: "ipb-svg-val" }, String(vb.val)));
    }
    clearNode(vSlot);
    vSlot.appendChild(svg2);
  }

  function renderV4() {
    var minL = state.v4.minLaws;
    var flagged = DATA.w206.policies.filter(function (p) { return p.laws.length >= minL; }).length;
    var outEl = document.getElementById("v4-laws-val");
    if (outEl) {
      outEl.textContent = "min=" + minL + " law" + (minL === 1 ? "" : "s") + " \u2192 " + flagged + "/" + DATA.w206.policies.length + " routes flagged";
    }
    var badge = document.getElementById("v4-status-badge");
    if (badge) {
      badge.textContent = "MIN LAWS >= " + minL + ": " + flagged + "/" + DATA.w206.policies.length + " CSP ROUTES";
    }
    renderKpis("v4-kpis", [
      { label: "W206 CSP Policies", val: DATA.w206.policies_seen + " + " + DATA.w206.unreadable_lines + " E0", sub: "14 laws (P1-P11,E0) · 7 adv" },
      { label: "Flagged CSP Routes", val: flagged + "/" + DATA.w206.policies.length, sub: "/index.html passes with 0 laws" },
      { label: "W218 Manifest Parity", val: "24/24 P1/P2/P4", sub: "0 missing · 0 field/git lies" },
      { label: "W218 P3 Orphans", val: DATA.w218.orphans_total + " (" + DATA.w218.unsanctioned_orphans.length + " hook)", sub: "1 sanctioned PORTFOLIO-INTRO" }
    ]);
    renderV4Charts();
    var rows = getV4Rows();
    appendTableRows("v4-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.gate },
          { text: r.key, code: true },
          { text: r.status, cls: r.tone },
          { text: r.metric, cls: "ipb-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     EXPORT (FORMULA-SAFE CSV, JSON & MARKDOWN)
     ========================================================================= */
  function buildExport(labId) {
    if (labId === "img-policy-asset-budget-lab") {
      var r1 = getV1Rows();
      return {
        stem: "pf63-w207-w253-img-policy-asset-budget",
        statusId: "v1-status",
        headers: ["Source", "Code_or_Asset", "Status", "Metric", "Detail"],
        rows: r1.map(function (r) { return [r.src, r.key, r.status, r.metric, r.detail]; }),
        jsonPayload: { lab: labId, max_kib: state.v1.maxKib, count: r1.length, rows: r1 }
      };
    }
    if (labId === "bench-delta-jsonld-template-lab") {
      var r2 = getV2Rows();
      return {
        stem: "pf63-w254-w263-bench-delta-jsonld",
        statusId: "v2-status",
        headers: ["Gate", "Metric_or_Page", "Baseline_Candidate_Nodes", "Delta_Violations", "Verdict"],
        rows: r2.map(function (r) { return [r.gate, r.key, r.mid, r.delta, r.verdict]; }),
        jsonPayload: { lab: labId, threshold_pct: state.v2.threshPct, count: r2.length, rows: r2 }
      };
    }
    if (labId === "canonical-host-hreflang-lab") {
      var r3 = getV3Rows();
      return {
        stem: "pf63-w194-w368-canonical-hreflang",
        statusId: "v3-status",
        headers: ["Tool", "Route_or_Page", "Law_or_Verdict", "Hops_or_Line", "Detail"],
        rows: r3.map(function (r) { return [r.tool, r.key, r.law, r.pos, r.detail]; }),
        jsonPayload: { lab: labId, max_hops: state.v3.maxHops, count: r3.length, rows: r3 }
      };
    }
    var r4 = getV4Rows();
    return {
      stem: "pf63-w206-w218-csp-videoobject-parity",
      statusId: "v4-status",
      headers: ["Gate", "Route_or_Slug", "Status", "Metric", "Detail"],
      rows: r4.map(function (r) { return [r.gate, r.key, r.status, r.metric, r.detail]; }),
      jsonPayload: { lab: labId, min_laws: state.v4.minLaws, count: r4.length, rows: r4 }
    };
  }

  function handleExport(kind, labId) {
    var spec = buildExport(labId);
    if (kind === "csv") {
      var lines = [spec.headers.map(csvSafeCell).join(",")];
      for (var i = 0; i < spec.rows.length; i += 1) {
        lines.push(spec.rows[i].map(csvSafeCell).join(","));
      }
      downloadBlob(spec.stem + ".csv", "text/csv;charset=utf-8", lines.join("\n") + "\n");
      setStatus(spec.statusId, "Exported " + spec.rows.length + " formula-safe CSV rows.");
      return;
    }
    if (kind === "md") {
      var md = [
        "# " + spec.stem + " (PF-63 / W132-2)",
        "",
        "| " + spec.headers.map(mdSafeCell).join(" | ") + " |",
        "|" + spec.headers.map(function () { return "---"; }).join("|") + "|"
      ];
      for (var m = 0; m < spec.rows.length; m += 1) {
        md.push("| " + spec.rows[m].map(mdSafeCell).join(" | ") + " |");
      }
      downloadBlob(spec.stem + ".md", "text/markdown;charset=utf-8", md.join("\n") + "\n");
      setStatus(spec.statusId, "Exported " + spec.rows.length + " formula-safe Markdown rows.");
      return;
    }
    downloadBlob(spec.stem + ".json", "application/json;charset=utf-8", JSON.stringify(spec.jsonPayload, null, 2) + "\n");
    setStatus(spec.statusId, "Exported " + spec.rows.length + " JSON records.");
  }

  /* =========================================================================
     ARIA TABS & EVENT BINDINGS
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.tab = tabId;
    var tabs = document.querySelectorAll(".ipb-tab");
    for (var i = 0; i < tabs.length; i += 1) {
      var t = tabs[i];
      var active = t.getAttribute("data-tab") === tabId;
      t.setAttribute("aria-selected", active ? "true" : "false");
      t.setAttribute("tabindex", active ? "0" : "-1");
      var panelId = t.getAttribute("aria-controls");
      var panel = panelId ? document.getElementById(panelId) : null;
      if (panel) {
        panel.hidden = !active;
      }
      if (active && focusTab) {
        t.focus();
      }
    }
  }

  function bindTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".ipb-tab"));
    for (var i = 0; i < tabs.length; i += 1) {
      (function (tab, idx) {
        tab.addEventListener("click", function () {
          activateTab(tab.getAttribute("data-tab"), false);
        });
        tab.addEventListener("keydown", function (evt) {
          var nextIdx = -1;
          if (evt.key === "ArrowRight") {
            nextIdx = (idx + 1) % tabs.length;
          } else if (evt.key === "ArrowLeft") {
            nextIdx = (idx - 1 + tabs.length) % tabs.length;
          } else if (evt.key === "Home") {
            nextIdx = 0;
          } else if (evt.key === "End") {
            nextIdx = tabs.length - 1;
          }
          if (nextIdx !== -1) {
            evt.preventDefault();
            activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
          }
        });
      })(tabs[i], i);
    }
  }

  function bindChips(attrName, onChange) {
    var chips = document.querySelectorAll("[" + attrName + "]");
    for (var i = 0; i < chips.length; i += 1) {
      (function (btn) {
        btn.addEventListener("click", function () {
          for (var j = 0; j < chips.length; j += 1) {
            chips[j].setAttribute("aria-pressed", chips[j] === btn ? "true" : "false");
          }
          onChange(btn.getAttribute(attrName));
        });
      })(chips[i]);
    }
  }

  function init() {
    bindTabs();
    renderCliDeck("v1-cli-deck", "img-policy-asset-budget-lab", "v1-status");
    renderCliDeck("v2-cli-deck", "bench-delta-jsonld-template-lab", "v2-status");
    renderCliDeck("v3-cli-deck", "canonical-host-hreflang-lab", "v3-status");
    renderCliDeck("v4-cli-deck", "csp-directives-videoobject-parity-lab", "v4-status");

    bindChips("data-v1-filter", function (val) { state.v1.filter = val; renderV1(); });
    bindChips("data-v2-filter", function (val) { state.v2.filter = val; renderV2(); });
    bindChips("data-v3-filter", function (val) { state.v3.filter = val; renderV3(); });
    bindChips("data-v4-filter", function (val) { state.v4.filter = val; renderV4(); });

    var s1 = document.getElementById("v1-search");
    if (s1) { s1.addEventListener("input", function () { state.v1.query = s1.value; renderV1(); }); }
    var s2 = document.getElementById("v2-search");
    if (s2) { s2.addEventListener("input", function () { state.v2.query = s2.value; renderV2(); }); }
    var s3 = document.getElementById("v3-search");
    if (s3) { s3.addEventListener("input", function () { state.v3.query = s3.value; renderV3(); }); }
    var s4 = document.getElementById("v4-search");
    if (s4) { s4.addEventListener("input", function () { state.v4.query = s4.value; renderV4(); }); }

    var r1 = document.getElementById("v1-kib-slider");
    if (r1) { r1.addEventListener("input", function () { state.v1.maxKib = Number(r1.value); renderV1(); }); }
    var r2 = document.getElementById("v2-thresh-slider");
    if (r2) { r2.addEventListener("input", function () { state.v2.threshPct = Number(r2.value); renderV2(); }); }
    var r3 = document.getElementById("v3-hops-slider");
    if (r3) { r3.addEventListener("input", function () { state.v3.maxHops = Number(r3.value); renderV3(); }); }
    var r4 = document.getElementById("v4-laws-slider");
    if (r4) { r4.addEventListener("input", function () { state.v4.minLaws = Number(r4.value); renderV4(); }); }

    var exportBtns = document.querySelectorAll("[data-export]");
    for (var e = 0; e < exportBtns.length; e += 1) {
      (function (btn) {
        btn.addEventListener("click", function () {
          handleExport(btn.getAttribute("data-export"), btn.getAttribute("data-lab"));
        });
      })(exportBtns[e]);
    }

    renderV1();
    renderV2();
    renderV3();
    renderV4();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
