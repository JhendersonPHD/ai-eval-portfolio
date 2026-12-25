/* ===========================================================================
 * media-video-qa-lab.js — Interactive zero-CDN inline-SVG studio for
 * site/media-video-qa-lab.html (PF-27 / W59-2).
 *
 * Security invariants:
 * - Strict textContent-only DOM construction (zero markup-injection APIs).
 * - Zero inline CSS property mutations from JavaScript.
 * - Zero network requests / fetch / external CDNs.
 * - Client-side CSV/JSON exports via Blob + URL.createObjectURL.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.MEDIA_VIDEO_QA_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#131a25",
    line: "#233046",
    line2: "#31425e",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89"
  };

  var state = {
    tab: "vtt-timeline",
    vttFileIndex: 0,
    vttLayer: "both",
    vttCardsFilter: "all",
    vpTolerance: 0.01,
    vpBudgetKb: 45,
    vpDurationFilter: "all",
    imgScope: "all",
    imgStrict: false,
    orphMode: "all",
    orphSearch: ""
  };

  /* -------------------- DOM Helpers -------------------- */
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
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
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

  function byId(id) {
    return document.getElementById(id);
  }

  function fmtBytes(n) {
    if (n >= 1048576) {
      return (n / 1048576).toFixed(2) + " MiB";
    }
    if (n >= 1024) {
      return (n / 1024).toFixed(1) + " KiB";
    }
    return n + " B";
  }

  function fmtKbDec(n) {
    return (n / 1000).toFixed(1) + " KB";
  }

  function fmtMbDec(n) {
    return (n / 1000000).toFixed(2) + " MB";
  }

  function shortPath(p, maxLen) {
    var s = String(p || "");
    if (s.length <= maxLen) {
      return s;
    }
    return "..." + s.slice(-(maxLen - 3));
  }

  function pillClass(level) {
    var v = String(level || "").toLowerCase();
    if (v === "ok" || v === "clean" || v === "site-audit" || v === "pass") {
      return "mvq-pill mvq-pill--ok";
    }
    if (v === "error" || v === "err" || v === "aspect_mismatch" || v === "o1" || v === "dead") {
      return "mvq-pill mvq-pill--err";
    }
    return "mvq-pill mvq-pill--warn";
  }

  function buildTable(captionText, headers, rows) {
    var tbl = el("table", "mvq-table");
    if (captionText) {
      tbl.appendChild(el("caption", null, captionText));
    }
    var thead = el("thead");
    var hr = el("tr");
    for (var i = 0; i < headers.length; i++) {
      var th = el("th", null, headers[i]);
      th.setAttribute("scope", "col");
      hr.appendChild(th);
    }
    thead.appendChild(hr);
    tbl.appendChild(thead);

    var tbody = el("tbody");
    for (var r = 0; r < rows.length; r++) {
      var tr = el("tr");
      var row = rows[r];
      for (var c = 0; c < row.length; c++) {
        var cell = row[c];
        var td = el("td");
        if (cell && typeof cell === "object" && cell.pill) {
          td.appendChild(el("span", pillClass(cell.level), cell.text));
        } else if (cell && typeof cell === "object" && cell.code) {
          td.appendChild(el("code", null, cell.code));
        } else {
          td.textContent = cell === undefined || cell === null ? "" : String(cell);
        }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    tbl.appendChild(tbody);
    return tbl;
  }

  function makeKpi(label, value, sub) {
    var box = el("div", "mvq-kpi");
    box.appendChild(el("span", "mvq-kpi-label", label));
    box.appendChild(el("strong", "mvq-kpi-val", value));
    box.appendChild(el("span", "mvq-kpi-sub", sub));
    return box;
  }

  function csvEscape(v) {
    var s = v === undefined || v === null ? "" : String(v);
    if (/[",\n\r]/.test(s)) {
      return "\"" + s.replace(/"/g, "\"\"") + "\"";
    }
    return s;
  }

  function downloadBlob(filename, content, mimeType) {
    var blob = new Blob([content], { type: mimeType });
    var url = URL.createObjectURL(blob);
    var a = el("a");
    a.setAttribute("href", url);
    a.setAttribute("download", filename);
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function copyText(text, btn, statusId) {
    function done(ok) {
      var orig = btn.getAttribute("data-orig-label") || btn.textContent;
      if (!btn.getAttribute("data-orig-label")) {
        btn.setAttribute("data-orig-label", orig);
      }
      btn.textContent = ok ? "Copied" : "Copy blocked";
      if (statusId) {
        setStatus(statusId, ok ? "Copied command to clipboard." : "Clipboard API unavailable; select text manually.");
      }
      window.setTimeout(function () {
        btn.textContent = orig;
      }, 1600);
    }

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done(true);
      }, function () {
        done(false);
      });
      return;
    }
    done(false);
  }

  /* -------------------- Tabs -------------------- */
  var tabButtons = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  var tabPanels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));

  function activateTab(tabId, focusTab) {
    state.tab = tabId;
    for (var i = 0; i < tabButtons.length; i++) {
      var btn = tabButtons[i];
      var active = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.setAttribute("tabindex", active ? "0" : "-1");
      if (active && focusTab) {
        btn.focus();
      }
    }
    for (var j = 0; j < tabPanels.length; j++) {
      var p = tabPanels[j];
      var show = p.id === "panel-" + tabId;
      if (show) {
        p.removeAttribute("hidden");
      } else {
        p.setAttribute("hidden", "");
      }
    }
  }

  for (var t = 0; t < tabButtons.length; t++) {
    tabButtons[t].addEventListener("click", function (ev) {
      activateTab(ev.currentTarget.getAttribute("data-tab"), false);
    });
    tabButtons[t].addEventListener("keydown", function (ev) {
      var idx = tabButtons.indexOf(ev.currentTarget);
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        activateTab(tabButtons[(idx + 1) % tabButtons.length].getAttribute("data-tab"), true);
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        activateTab(tabButtons[(idx - 1 + tabButtons.length) % tabButtons.length].getAttribute("data-tab"), true);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        activateTab(tabButtons[0].getAttribute("data-tab"), true);
      } else if (ev.key === "End") {
        ev.preventDefault();
        activateTab(tabButtons[tabButtons.length - 1].getAttribute("data-tab"), true);
      }
    });
  }

  /* -------------------- Derived Helpers -------------------- */
  function allVideoObjects() {
    var out = [];
    var pages = DATA.video_duration_meta.pages || [];
    for (var i = 0; i < pages.length; i++) {
      var vos = pages[i].videoobjects || [];
      for (var j = 0; j < vos.length; j++) {
        out.push(vos[j]);
      }
    }
    return out;
  }

  function allPosterRecords() {
    var out = [];
    var pages = DATA.video_poster_dims.pages || [];
    for (var i = 0; i < pages.length; i++) {
      var recs = pages[i].records || [];
      for (var j = 0; j < recs.length; j++) {
        var r = recs[j];
        var dev = 0;
        if (r.actual_ratio && r.declared_ratio) {
          dev = Math.abs(r.actual_ratio - r.declared_ratio) / r.declared_ratio;
        }
        out.push({
          page: pages[i].page,
          poster: r.poster,
          poster_path: r.poster_path,
          actual_wh: r.actual_wh || [],
          declared_wh: r.declared_wh || [],
          actual_ratio: r.actual_ratio,
          declared_ratio: r.declared_ratio,
          declared_source: r.declared_source,
          rel_deviation: r.rel_deviation !== undefined ? r.rel_deviation : dev,
          verdict: r.verdict,
          bytes: DATA.measured_poster_bytes[r.poster_path] || 0
        });
      }
    }
    return out;
  }

  function uniquePosterStats() {
    var byPath = {};
    var recs = allPosterRecords();
    for (var i = 0; i < recs.length; i++) {
      var r = recs[i];
      if (!byPath[r.poster_path]) {
        byPath[r.poster_path] = {
          poster_path: r.poster_path,
          bytes: DATA.measured_poster_bytes[r.poster_path] || 0,
          actual_wh: r.actual_wh,
          declared_wh: r.declared_wh,
          max_dev: r.rel_deviation || 0,
          uses: 0,
          pages: []
        };
      }
      var entry = byPath[r.poster_path];
      entry.uses += 1;
      if (entry.pages.indexOf(r.page) === -1) {
        entry.pages.push(r.page);
      }
      if ((r.rel_deviation || 0) > entry.max_dev) {
        entry.max_dev = r.rel_deviation || 0;
      }
    }
    return Object.keys(byPath).map(function (k) {
      return byPath[k];
    }).sort(function (a, b) {
      return b.bytes - a.bytes;
    });
  }

  function combinedImgFindings() {
    var rows = [];
    var w = DATA.img_alt_context.findings || [];
    for (var i = 0; i < w.length; i++) {
      rows.push({
        source: "W129-IMG-ALT-CONTEXT-AUDIT.json",
        level: w[i].level,
        law: w[i].law,
        path: w[i].path,
        line: w[i].line,
        detail: w[i].detail,
        isLive: String(w[i].path || "").indexOf("site/") === 0
      });
    }
    var h = DATA.image_hints_audit.findings || [];
    for (var j = 0; j < h.length; j++) {
      rows.push({
        source: "image-hints-audit.json",
        level: "error",
        law: h[j].law,
        path: "<synthetic-fixture>",
        line: h[j].line,
        detail: h[j].detail,
        isLive: false
      });
    }
    var ha = DATA.image_hints_audit.advisories || [];
    for (var k = 0; k < ha.length; k++) {
      rows.push({
        source: "image-hints-audit.json",
        level: "advisory",
        law: ha[k].law,
        path: "<synthetic-fixture>",
        line: ha[k].line,
        detail: ha[k].detail,
        isLive: false
      });
    }
    return rows;
  }

  function combinedOrphanItems() {
    var items = [];
    var pao = DATA.portfolio_asset_orphans;
    for (var i = 0; i < pao.findings.length; i++) {
      var f = pao.findings[i];
      items.push({
        source: "portfolio-asset-orphans",
        group: "o1",
        law: f.law,
        kind: f.kind,
        asset: f.asset,
        bytes: f.bytes || 0,
        detail: f.detail
      });
    }
    for (var j = 0; j < pao.advisories.length; j++) {
      var a = pao.advisories[j];
      items.push({
        source: "portfolio-asset-orphans",
        group: "o2",
        law: a.law,
        kind: a.kind,
        asset: a.asset,
        bytes: a.bytes || 0,
        detail: a.detail
      });
    }
    var w131 = DATA.w131_media_orphan;
    for (var d = 0; d < w131.dead.length; d++) {
      var dr = w131.dead[d];
      items.push({
        source: "W131-MEDIA-ORPHAN",
        group: "w131",
        law: "DEAD",
        kind: "dead_reference",
        asset: dr.token + " (" + dr.referenced_by + ":" + dr.line + ")",
        bytes: 0,
        detail: "Referenced in " + dr.referenced_by + " line " + dr.line + " but absent under site/media/."
      });
    }
    for (var g = 0; g < w131.a1_ghosts.length; g++) {
      var gp = w131.a1_ghosts[g];
      items.push({
        source: "W131-MEDIA-ORPHAN",
        group: "w131",
        law: "A1",
        kind: "basename_ghost",
        asset: gp,
        bytes: w131.bytes[gp] || 0,
        detail: "Basename ghost advisory under site/media/."
      });
    }
    for (var o = 0; o < w131.a2_outside.length; o++) {
      var op = w131.a2_outside[o];
      items.push({
        source: "W131-MEDIA-ORPHAN",
        group: "w131",
        law: "A2",
        kind: "outside_corpus",
        asset: op,
        bytes: w131.bytes[op] || 0,
        detail: "Referenced outside the primary site/ corpus."
      });
    }
    for (var v = 0; v < w131.a3_variants.length; v++) {
      var vp = w131.a3_variants[v];
      items.push({
        source: "W131-MEDIA-ORPHAN",
        group: "w131",
        law: "A3",
        kind: "variant_orphan",
        asset: vp,
        bytes: w131.bytes[vp] || 0,
        detail: "Captioned variant MP4 without direct HTML reference."
      });
    }
    return items.sort(function (x, y) {
      return y.bytes - x.bytes;
    });
  }

  /* ==================== LAB 01: VTT & Chapter-Cue Timeline ==================== */
  function buildVttChips() {
    var wrap = byId("vtt-file-chips");
    clearNode(wrap);
    var files = DATA.chapter_cue_audit.files;
    for (var i = 0; i < files.length; i++) {
      var src = files[i].source;
      var label = src.split("/").slice(-2).join("/");
      var btn = el("button", "mvq-chip", label + (files[i].clean ? "" : " *"));
      btn.setAttribute("type", "button");
      btn.setAttribute("data-vtt-idx", String(i));
      btn.setAttribute("aria-pressed", i === state.vttFileIndex ? "true" : "false");
      btn.addEventListener("click", function (ev) {
        state.vttFileIndex = Number(ev.currentTarget.getAttribute("data-vtt-idx"));
        renderLab1();
      });
      wrap.appendChild(btn);
    }
  }

  function renderLab1() {
    var reg = DATA.vtt_registry_parity;
    var cca = DATA.chapter_cue_audit;
    var cco = DATA.caption_cue_overlap;
    var fileObj = cca.files[state.vttFileIndex];
    var overlapObj = cco.results.find(function (x) {
      return x.file === fileObj.source;
    }) || { cues: 0, findings: [] };

    byId("vtt-file-label").textContent = fileObj.source;
    var layerNames = {
      both: "Both Auditors",
      chapter: "Chapter Audit (25)",
      overlap: "Overlap Linter (9)"
    };
    byId("vtt-layer-label").textContent = layerNames[state.vttLayer];

    var fChips = document.querySelectorAll("[data-vtt-idx]");
    for (var i = 0; i < fChips.length; i++) {
      fChips[i].setAttribute("aria-pressed", Number(fChips[i].getAttribute("data-vtt-idx")) === state.vttFileIndex ? "true" : "false");
    }
    var lChips = document.querySelectorAll("[data-vtt-layer]");
    for (var j = 0; j < lChips.length; j++) {
      lChips[j].setAttribute("aria-pressed", lChips[j].getAttribute("data-vtt-layer") === state.vttLayer ? "true" : "false");
    }
    var cChips = document.querySelectorAll("[data-vtt-cards]");
    for (var k = 0; k < cChips.length; k++) {
      cChips[k].setAttribute("aria-pressed", cChips[k].getAttribute("data-vtt-cards") === state.vttCardsFilter ? "true" : "false");
    }

    var kpis = byId("vtt-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("Registry Video Cards", String(reg.counts.video_cards), reg.counts.chaptered_cards + " chaptered · 0 V1-V7 errors"));
    kpis.appendChild(makeKpi("Sweep Files & Cues", cca.n_files + " / " + cca.total_cues, cca.n_clean + " clean · " + (cca.n_files - cca.n_clean) + " flagged"));
    kpis.appendChild(makeKpi("Chapter Audit Findings", String(fileObj.findings.length), cca.n_findings + " total across 8 fixtures"));
    kpis.appendChild(makeKpi("Overlap Linter Findings", String(overlapObj.findings.length), cco.findings + " total across 8 fixtures"));

    // Timeline SVG
    var cues = fileObj.cues || [];
    var maxT = 10;
    for (var c = 0; c < cues.length; c++) {
      maxT = Math.max(maxT, cues[c].start_s || 0, cues[c].end_s || 0);
    }
    maxT = Math.ceil(maxT / 5) * 5 + 2;

    var W = 780;
    var left = 84;
    var right = 24;
    var plotW = W - left - right;
    var rowH = 38;
    var top = 34;
    var H = top + Math.max(cues.length, 1) * rowH + 34;

    var svg = svgEl("svg", {
      class: "mvq-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": "WebVTT cue timeline for " + fileObj.source
    });

    // Grid ticks
    var step = maxT > 60 ? 15 : maxT > 25 ? 5 : 2;
    for (var sec = 0; sec <= maxT; sec += step) {
      var tx = left + (sec / maxT) * plotW;
      svg.appendChild(svgEl("line", { x1: tx, y1: top - 8, x2: tx, y2: H - 24, stroke: COLORS.line, "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: tx, y: H - 8, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, sec + "s"));
    }

    var chapByCue = {};
    for (var cf = 0; cf < fileObj.findings.length; cf++) {
      var f = fileObj.findings[cf];
      var ci = f.cue;
      if (!chapByCue[ci]) {
        chapByCue[ci] = [];
      }
      chapByCue[ci].push(f);
    }

    var ovlCount = overlapObj.findings.length;
    svg.appendChild(svgEl("text", {
      x: left,
      y: 16,
      fill: COLORS.fg2,
      "font-size": 11,
      "font-family": "monospace"
    }, fileObj.source + "  ·  " + cues.length + " cues  ·  chapter_audit=" + fileObj.findings.length + "  overlap_cli=" + ovlCount));

    for (var r = 0; r < cues.length; r++) {
      var cue = cues[r];
      var y = top + r * rowH;
      var s = cue.start_s || 0;
      var e = cue.end_s || 0;
      var inverted = e <= s;
      var cueFindings = chapByCue[cue.index] || [];
      var hasOverlap = cueFindings.some(function (x) {
        return x.kind === "cue_overlap" || x.kind === "nonpositive_duration" || x.kind === "non_monotonic_cue";
      });
      var hasGap = cueFindings.some(function (x) {
        return x.kind === "chapter_gap" || x.kind === "malformed_cue" || x.kind === "non_monotonic_end";
      });

      var fill = COLORS.em;
      if (state.vttLayer !== "overlap") {
        if (inverted || hasOverlap) {
          fill = COLORS.rd;
        } else if (hasGap) {
          fill = COLORS.am;
        }
      } else if (inverted) {
        fill = COLORS.rd;
      }

      svg.appendChild(svgEl("text", { x: left - 10, y: y + 18, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, "Cue " + (cue.index + 1)));

      var x0 = left + (Math.min(s, e) / maxT) * plotW;
      var x1 = left + (Math.max(s, e) / maxT) * plotW;
      var bw = Math.max(x1 - x0, 8);

      var rect = svgEl("rect", {
        class: "mvq-svg-bar",
        x: x0,
        y: y + 4,
        width: bw,
        height: 22,
        rx: 5,
        fill: fill,
        opacity: 0.9,
        tabindex: "0",
        role: "button",
        "aria-label": "Cue " + (cue.index + 1) + " from " + s + "s to " + e + "s"
      });
      (function (q, qf, inv) {
        function selectCue() {
          var box = byId("vtt-detail");
          clearNode(box);
          box.appendChild(el("strong", null, "Cue " + (q.index + 1) + ": " + q.start_s + "s → " + q.end_s + "s (" + q.duration_s + "s)"));
          box.appendChild(el("span", null, " — " + (q.title || "")));
          if (inv) {
            box.appendChild(el("div", null, "INVERSION / ZERO-LENGTH: end_s <= start_s."));
          }
          if (qf.length && state.vttLayer !== "overlap") {
            for (var n = 0; n < qf.length; n++) {
              var secTxt = qf[n].seconds !== undefined ? " (" + qf[n].seconds + "s)" : "";
              box.appendChild(el("div", null, "[chapter-cue-audit] " + qf[n].kind + secTxt + " — " + qf[n].detail));
            }
          }
          if (overlapObj.findings.length && state.vttLayer !== "chapter") {
            box.appendChild(el("div", null, "[caption-cue-overlap] file findings: " + overlapObj.findings.map(function (o) {
              return o.kind + "@" + o.seconds + "s (L" + o.line + ")";
            }).join(", ")));
          }
        }
        rect.addEventListener("click", selectCue);
        rect.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            selectCue();
          }
        });
      })(cue, cueFindings, inverted);
      svg.appendChild(rect);

      // Show overlap badge text
      var tag = s.toFixed(1) + "–" + e.toFixed(1) + "s";
      var txPos = x0 + bw + 6;
      var anchor = "start";
      if (txPos > W - 75) {
        txPos = x0 - 6;
        anchor = "end";
      }
      svg.appendChild(svgEl("text", { x: txPos, y: y + 19, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": anchor }, tag));
    }

    var wrap = byId("vtt-timeline-chart");
    clearNode(wrap);
    wrap.appendChild(svg);

    // Defect breakdown bar chart
    var kindCounts = {};
    if (state.vttLayer !== "overlap") {
      for (var fi = 0; fi < cca.files.length; fi++) {
        var fList = cca.files[fi].findings || [];
        for (var fj = 0; fj < fList.length; fj++) {
          var key = "ch:" + fList[fj].kind;
          kindCounts[key] = (kindCounts[key] || 0) + 1;
        }
      }
    }
    if (state.vttLayer !== "chapter") {
      for (var oi = 0; oi < cco.results.length; oi++) {
        var oList = cco.results[oi].findings || [];
        for (var oj = 0; oj < oList.length; oj++) {
          var oKey = "ovl:" + oList[oj].kind;
          kindCounts[oKey] = (kindCounts[oKey] || 0) + 1;
        }
      }
    }
    var kEntries = Object.keys(kindCounts).map(function (k) {
      return { k: k, v: kindCounts[k] };
    }).sort(function (a, b) {
      return b.v - a.v;
    });
    var dW = 460;
    var dH = Math.max(kEntries.length * 28 + 20, 80);
    var dSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 " + dW + " " + dH, role: "img", "aria-label": "WebVTT defect counts by rule kind" });
    var maxV = Math.max.apply(null, kEntries.map(function (x) { return x.v; }).concat([1]));
    for (var ke = 0; ke < kEntries.length; ke++) {
      var ky = 14 + ke * 28;
      var barW = (kEntries[ke].v / maxV) * 200;
      var isOvl = kEntries[ke].k.indexOf("ovl:") === 0;
      dSvg.appendChild(svgEl("text", { x: 185, y: ky + 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, kEntries[ke].k));
      dSvg.appendChild(svgEl("rect", { x: 194, y: ky + 2, width: barW, height: 15, rx: 4, fill: isOvl ? COLORS.cy : COLORS.rd }));
      dSvg.appendChild(svgEl("text", { x: 200 + barW, y: ky + 13, fill: COLORS.fg, "font-size": 10.5, "font-family": "monospace" }, kEntries[ke].v));
    }
    var dWrap = byId("vtt-defects-chart");
    clearNode(dWrap);
    dWrap.appendChild(dSvg);

    // Registry funnel chart
    var funnel = [
      { label: "pages_scanned", v: reg.counts.pages_scanned, c: COLORS.cy },
      { label: "video_cards", v: reg.counts.video_cards, c: COLORS.em },
      { label: "chaptered_cards", v: reg.counts.chaptered_cards, c: COLORS.em },
      { label: "manifest_entries", v: reg.counts.manifest_entries, c: COLORS.pu },
      { label: "registry_tracks", v: reg.counts.registry_tracks, c: COLORS.pu },
      { label: "out_of_scope_cards", v: reg.counts.out_of_scope_cards, c: COLORS.fg3 },
      { label: "pages_with_chapters_js", v: reg.counts.pages_with_chapters_js, c: COLORS.am },
      { label: "vtt_tracks", v: reg.counts.vtt_tracks, c: COLORS.cy }
    ];
    var fSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 460 244", role: "img", "aria-label": "VTT registry parity funnel" });
    for (var fn = 0; fn < funnel.length; fn++) {
      var fy = 14 + fn * 28;
      var fw = Math.max((funnel[fn].v / reg.counts.pages_scanned) * 220, 6);
      fSvg.appendChild(svgEl("text", { x: 175, y: fy + 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, funnel[fn].label));
      fSvg.appendChild(svgEl("rect", { x: 184, y: fy + 2, width: fw, height: 15, rx: 4, fill: funnel[fn].c }));
      fSvg.appendChild(svgEl("text", { x: 192 + fw, y: fy + 13, fill: COLORS.fg, "font-size": 10.5, "font-family": "monospace" }, funnel[fn].v));
    }
    var rWrap = byId("vtt-registry-chart");
    clearNode(rWrap);
    rWrap.appendChild(fSvg);

    // Filter cards
    var filteredCards = reg.cards.filter(function (card) {
      if (state.vttCardsFilter === "chaptered") { return card.chaptered; }
      if (state.vttCardsFilter === "out") { return !card.chaptered; }
      if (state.vttCardsFilter === "js") { return card.page_loads_chapters_js; }
      return true;
    });
    byId("vtt-active-badge").textContent = filteredCards.length + " CARDS · " + cca.n_files + " VTT";

    // Tables
    var tWrap = byId("vtt-tables");
    clearNode(tWrap);
    tWrap.appendChild(el("div", "mvq-table-title", "1. VTT Fixture Sweep Summary (N = 8 files, 33 cues)"));
    tWrap.appendChild(buildTable(
      "Combined chapter-cue-audit and caption-cue-overlap results.",
      ["File", "Cues", "Chapter Status", "Chapter Findings", "Overlap Findings"],
      cca.files.map(function (fl) {
        var ov = cco.results.find(function (x) { return x.file === fl.source; }) || { findings: [] };
        return [
          { code: fl.source },
          fl.cues.length,
          { pill: true, level: fl.clean ? "clean" : "warn", text: fl.clean ? "clean" : "flagged" },
          fl.findings.length,
          ov.findings.length
        ];
      })
    ));

    tWrap.appendChild(el("div", "mvq-table-title", "2. VTT Registry Laws (V1–V7)"));
    tWrap.appendChild(buildTable(
      "All 7 registry parity laws report zero findings.",
      ["ID", "Kind", "Law", "Count"],
      reg.laws.map(function (lw) {
        return [
          lw.id,
          { code: lw.kind },
          lw.law,
          { pill: true, level: reg.law_counts[lw.id] === 0 ? "ok" : "err", text: String(reg.law_counts[lw.id]) }
        ];
      })
    ));

    tWrap.appendChild(el("div", "mvq-table-title", "3. Filtered Registry Video Cards (" + filteredCards.length + " / " + reg.cards.length + ")"));
    tWrap.appendChild(buildTable(
      "Video cards extracted from site/ HTML pages.",
      ["Page", "Source MP4", "Chaptered", "chapters.js"],
      filteredCards.map(function (cd) {
        return [
          { code: cd.page },
          { code: shortPath(cd.src, 42) },
          cd.chaptered ? "yes" : "no",
          cd.page_loads_chapters_js ? "loaded" : "absent"
        ];
      })
    ));
  }

  /* ==================== LAB 02: Duration, Poster-Dims & Byte-Budget ==================== */
  function renderLab2() {
    var tol = state.vpTolerance;
    var ceilBytes = state.vpBudgetKb * 1000;
    byId("vp-tol-val").textContent = tol.toFixed(3) + " (" + (tol * 100).toFixed(1) + "%)";
    byId("vp-budget-val").textContent = state.vpBudgetKb + " KB";

    var durLabels = {
      all: "All VideoObjects (52)",
      PT12S: "PT12S (17)",
      "PT12.25S": "PT12.25S Advisory (11)",
      PT30S: "PT30S (23)",
      PT1M30S: "PT1M30S (1)"
    };
    byId("vp-dur-label").textContent = durLabels[state.vpDurationFilter];

    var dChips = document.querySelectorAll("[data-vp-dur]");
    for (var i = 0; i < dChips.length; i++) {
      dChips[i].setAttribute("aria-pressed", dChips[i].getAttribute("data-vp-dur") === state.vpDurationFilter ? "true" : "false");
    }

    var allVos = allVideoObjects();
    var filteredVos = state.vpDurationFilter === "all" ? allVos : allVos.filter(function (v) {
      return v.duration === state.vpDurationFilter;
    });
    var posterRecs = allPosterRecords();
    var mismatches = posterRecs.filter(function (r) {
      return (r.rel_deviation || 0) > tol;
    });
    var uniqPosters = uniquePosterStats();
    var overBudget = uniqPosters.filter(function (p) {
      return p.bytes > ceilBytes;
    });

    byId("vp-flag-badge").textContent = mismatches.length + " MISMATCH · " + overBudget.length + " OVER KB";

    var kpis = byId("vp-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("VideoObjects Checked", String(allVos.length), "0 errors · " + DATA.video_duration_meta.summary.advisories + " PT12.25S advisories"));
    kpis.appendChild(makeKpi("Posters Checked", String(posterRecs.length), mismatches.length + " exceed " + (tol * 100).toFixed(1) + "% tolerance"));
    kpis.appendChild(makeKpi("Over " + state.vpBudgetKb + " KB Ceiling", overBudget.length + " / " + uniqPosters.length, "live 34-file disk snapshot"));
    kpis.appendChild(makeKpi("Budget JSON Fixture", String(DATA.video_poster_budget.entries_seen) + " entry", "synthetic · 0 findings / 0 adv"));

    // Byte distribution bar chart (34 unique posters sorted desc)
    var W = 780;
    var left = 240;
    var right = 68;
    var plotW = W - left - right;
    var maxB = Math.max(64000, ceilBytes + 4000, uniqPosters[0].bytes + 4000);
    var rowH = 18;
    var top = 26;
    var H = top + uniqPosters.length * rowH + 28;

    var svg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Byte sizes of 34 unique video poster files compared to byte-budget ceiling" });

    for (var kb = 0; kb <= 60; kb += 15) {
      var gx = left + ((kb * 1000) / maxB) * plotW;
      if (gx <= W - right) {
        svg.appendChild(svgEl("line", { x1: gx, y1: top - 4, x2: gx, y2: H - 20, stroke: COLORS.line, "stroke-width": 1 }));
        svg.appendChild(svgEl("text", { x: gx, y: H - 6, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, kb + "KB"));
      }
    }

    for (var p = 0; p < uniqPosters.length; p++) {
      var up = uniqPosters[p];
      var py = top + p * rowH;
      var bw = Math.max((up.bytes / maxB) * plotW, 4);
      var isMis = up.max_dev > tol;
      var isOver = up.bytes > ceilBytes;
      var fill = isMis ? COLORS.rd : isOver ? COLORS.am : COLORS.em;
      var name = up.poster_path.split("/").pop();
      svg.appendChild(svgEl("text", { x: left - 8, y: py + 11, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, shortPath(name, 34)));
      var bar = svgEl("rect", {
        class: "mvq-svg-bar",
        x: left,
        y: py + 2,
        width: bw,
        height: 12,
        rx: 3,
        fill: fill,
        tabindex: "0",
        role: "button",
        "aria-label": name + " " + fmtKbDec(up.bytes)
      });
      (function (item) {
        function show() {
          var box = byId("vp-detail");
          clearNode(box);
          box.appendChild(el("strong", null, item.poster_path));
          box.appendChild(el("div", null, "Disk size: " + fmtKbDec(item.bytes) + " (" + item.bytes.toLocaleString() + " B) · Actual: " + item.actual_wh.join("x") + " · Declared: " + item.declared_wh.join("x") + " · Max aspect deviation: " + (item.max_dev * 100).toFixed(2) + "%"));
          box.appendChild(el("div", null, "Used on " + item.uses + " <video> element(s): " + item.pages.join(", ")));
        }
        bar.addEventListener("click", show);
        bar.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            show();
          }
        });
      })(up);
      svg.appendChild(bar);
      svg.appendChild(svgEl("text", { x: left + bw + 5, y: py + 11, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, fmtKbDec(up.bytes)));
    }

    var cx = left + (ceilBytes / maxB) * plotW;
    svg.appendChild(svgEl("line", { x1: cx, y1: top - 8, x2: cx, y2: H - 20, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "5 4" }));
    svg.appendChild(svgEl("text", { x: cx, y: 12, fill: COLORS.cy, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "ceiling " + state.vpBudgetKb + "KB"));

    var bwWrap = byId("vp-budget-chart");
    clearNode(bwWrap);
    bwWrap.appendChild(svg);

    // Duration histogram
    var dCounts = [
      { label: "PT12S", n: allVos.filter(function (x) { return x.duration === "PT12S"; }).length, c: COLORS.em },
      { label: "PT12.25S (A1)", n: allVos.filter(function (x) { return x.duration === "PT12.25S"; }).length, c: COLORS.am },
      { label: "PT30S", n: allVos.filter(function (x) { return x.duration === "PT30S"; }).length, c: COLORS.cy },
      { label: "PT1M30S", n: allVos.filter(function (x) { return x.duration === "PT1M30S"; }).length, c: COLORS.pu }
    ];
    var duSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 460 170", role: "img", "aria-label": "VideoObject ISO-8601 duration distribution" });
    for (var di = 0; di < dCounts.length; di++) {
      var dy = 20 + di * 34;
      var dw = Math.max((dCounts[di].n / 25) * 260, 8);
      duSvg.appendChild(svgEl("text", { x: 118, y: dy + 15, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, dCounts[di].label));
      duSvg.appendChild(svgEl("rect", { x: 128, y: dy + 2, width: dw, height: 20, rx: 5, fill: dCounts[di].c }));
      duSvg.appendChild(svgEl("text", { x: 136 + dw, y: dy + 16, fill: COLORS.fg, "font-size": 11, "font-family": "monospace" }, dCounts[di].n));
    }
    var duWrap = byId("vp-duration-chart");
    clearNode(duWrap);
    duWrap.appendChild(duSvg);

    // Poster resolution pair counts
    var pairMap = {};
    for (var pr = 0; pr < posterRecs.length; pr++) {
      var rec = posterRecs[pr];
      var pKey = rec.actual_wh.join("x") + " -> decl " + rec.declared_wh.join("x");
      if (!pairMap[pKey]) {
        pairMap[pKey] = { key: pKey, n: 0, mis: false };
      }
      pairMap[pKey].n += 1;
      if ((rec.rel_deviation || 0) > tol) {
        pairMap[pKey].mis = true;
      }
    }
    var pPairs = Object.keys(pairMap).map(function (k) { return pairMap[k]; }).sort(function (a, b) { return b.n - a.n; });
    var aSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 460 170", role: "img", "aria-label": "Poster actual vs declared resolution pairs" });
    for (var ai = 0; ai < pPairs.length; ai++) {
      var ay = 20 + ai * 34;
      var aw = Math.max((pPairs[ai].n / 55) * 190, 8);
      aSvg.appendChild(svgEl("text", { x: 208, y: ay + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, pPairs[ai].key));
      aSvg.appendChild(svgEl("rect", { x: 216, y: ay + 2, width: aw, height: 20, rx: 5, fill: pPairs[ai].mis ? COLORS.rd : COLORS.em }));
      aSvg.appendChild(svgEl("text", { x: 224 + aw, y: ay + 16, fill: COLORS.fg, "font-size": 11, "font-family": "monospace" }, pPairs[ai].n));
    }
    var aWrap = byId("vp-aspect-chart");
    clearNode(aWrap);
    aWrap.appendChild(aSvg);

    // Tables
    var tWrap = byId("vp-tables");
    clearNode(tWrap);
    tWrap.appendChild(el("div", "mvq-table-title", "1. Filtered VideoObjects (" + filteredVos.length + " / " + allVos.length + ")"));
    tWrap.appendChild(buildTable(
      "JSON-LD VideoObject durations from reports/video-duration-meta-2026-12-24.json.",
      ["Page", "Name", "Duration", "Seconds", "Advisory"],
      filteredVos.map(function (vo) {
        return [
          { code: vo.page },
          vo.name,
          { code: vo.duration },
          vo.seconds,
          { pill: true, level: vo.noninteger ? "warn" : "ok", text: vo.noninteger ? "A1 noninteger" : "ok" }
        ];
      })
    ));

    tWrap.appendChild(el("div", "mvq-table-title", "2. Video Poster Aspect Checks (" + posterRecs.length + ")"));
    tWrap.appendChild(buildTable(
      "Poster header dimensions vs declared width/height attributes.",
      ["Page", "Poster", "Actual", "Declared", "Dev %", "Status @ Tol"],
      posterRecs.map(function (r) {
        var fail = (r.rel_deviation || 0) > tol;
        return [
          { code: r.page },
          { code: shortPath(r.poster_path, 38) },
          r.actual_wh.join("x"),
          r.declared_wh.join("x"),
          ((r.rel_deviation || 0) * 100).toFixed(2) + "%",
          { pill: true, level: fail ? "err" : "ok", text: fail ? "mismatch" : "ok" }
        ];
      })
    ));
  }

  /* ==================== LAB 03: Srcset, Image-Hints & Alt-Context ==================== */
  function renderLab3() {
    var all = combinedImgFindings();
    var filtered = all.filter(function (f) {
      if (state.imgScope === "errors") { return f.level === "error"; }
      if (state.imgScope === "advisories") { return f.level === "advisory"; }
      if (state.imgScope === "live") { return f.isLive; }
      return true;
    });

    var scopeLabels = {
      all: "All W129 + Hints (" + all.length + ")",
      errors: "Errors Only (4)",
      advisories: "Advisories Only (6)",
      live: "Live site/ Only (4)"
    };
    byId("img-scope-label").textContent = scopeLabels[state.imgScope];
    byId("img-strict-label").textContent = state.imgStrict ? "Strict (--strict-advisories ON)" : "Default (advisories rc-neutral)";
    byId("img-strict-toggle").setAttribute("aria-pressed", state.imgStrict ? "true" : "false");
    byId("img-strict-toggle").textContent = state.imgStrict ? "--strict-advisories ON" : "--strict-advisories OFF";

    var liveErrors = all.filter(function (f) { return f.isLive && f.level === "error"; }).length;
    var liveAdvs = all.filter(function (f) { return f.isLive && f.level === "advisory"; }).length;
    var simRc = (liveErrors > 0 || (state.imgStrict && liveAdvs > 0)) ? 1 : 0;
    byId("img-rc-badge").textContent = "LIVE SITE SIM RC = " + simRc;

    var sChips = document.querySelectorAll("[data-img-scope]");
    for (var i = 0; i < sChips.length; i++) {
      sChips[i].setAttribute("aria-pressed", sChips[i].getAttribute("data-img-scope") === state.imgScope ? "true" : "false");
    }

    var cen = DATA.img_alt_context.census;
    var hcen = DATA.image_hints_audit.census;
    var ss = DATA.srcset_audit;

    var kpis = byId("img-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("W129 Repo Scan", cen.img_elements + " imgs", cen.files_scanned + " files · " + cen.anchors + " anchors"));
    kpis.appendChild(makeKpi("Live site/ A2 Advisories", String(liveAdvs), "0 live E1 errors (sim rc=" + simRc + ")"));
    kpis.appendChild(makeKpi("Hints Synthetic Fixture", hcen.images_seen + " imgs", DATA.image_hints_audit.findings.length + " err · " + DATA.image_hints_audit.advisories.length + " adv (rc=1)"));
    kpis.appendChild(makeKpi("Srcset Synthetic Fixture", ss.srcset_images + " / " + ss.images_seen, "S1=0 S2=0 S3=0 A1=0"));

    // W129 Alt-Context bar chart
    var altBars = [
      { label: "alt_present", v: cen.alt_present, c: COLORS.em },
      { label: "alt_generic", v: cen.alt_generic, c: COLORS.am },
      { label: "img_only_anchors", v: cen.img_only_anchors, c: COLORS.cy },
      { label: "alt_empty", v: cen.alt_empty, c: COLORS.fg3 },
      { label: "a2_figcaption_dup", v: cen.a2_figcaption_dup, c: COLORS.am },
      { label: "alt_missing", v: cen.alt_missing, c: COLORS.rd },
      { label: "e1_link_unnamed", v: cen.e1_link_unnamed, c: COLORS.rd },
      { label: "e3_generic_in_link", v: cen.e3_generic_in_link, c: COLORS.pu }
    ];
    var altSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 460 246", role: "img", "aria-label": "W129 alt-context census counts" });
    for (var ai = 0; ai < altBars.length; ai++) {
      var ay = 14 + ai * 28;
      var aw = Math.max((altBars[ai].v / 152) * 230, altBars[ai].v > 0 ? 6 : 0);
      altSvg.appendChild(svgEl("text", { x: 162, y: ay + 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, altBars[ai].label));
      altSvg.appendChild(svgEl("rect", { x: 170, y: ay + 2, width: aw, height: 15, rx: 4, fill: altBars[ai].c }));
      altSvg.appendChild(svgEl("text", { x: 178 + aw, y: ay + 13, fill: COLORS.fg, "font-size": 10.5, "font-family": "monospace" }, altBars[ai].v));
    }
    var altWrap = byId("img-alt-chart");
    clearNode(altWrap);
    altWrap.appendChild(altSvg);

    // Hints + srcset law matrix SVG
    var laws = [
      { label: "hints:images_seen", v: hcen.images_seen, c: COLORS.cy },
      { label: "hints:fold_images", v: hcen.fold_images, c: COLORS.cy },
      { label: "hints:decoding_async", v: hcen.decoding_async_declared, c: COLORS.em },
      { label: "hints:fetchpriority_high", v: hcen.fetchpriority_high_declared, c: COLORS.em },
      { label: "hints:errors (rc=1)", v: DATA.image_hints_audit.findings.length, c: COLORS.rd },
      { label: "hints:advisories", v: DATA.image_hints_audit.advisories.length, c: COLORS.am },
      { label: "srcset:S1+S2+S3", v: ss.by_law.S1 + ss.by_law.S2 + ss.by_law.S3, c: COLORS.em },
      { label: "srcset:A1", v: ss.advisory_by_law.A1, c: COLORS.em }
    ];
    var hSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 460 246", role: "img", "aria-label": "Image hints and srcset law summary" });
    for (var hi = 0; hi < laws.length; hi++) {
      var hy = 14 + hi * 28;
      var hw = laws[hi].v === 0 ? 4 : Math.max((laws[hi].v / 4) * 200, 14);
      hSvg.appendChild(svgEl("text", { x: 185, y: hy + 13, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, laws[hi].label));
      hSvg.appendChild(svgEl("rect", { x: 194, y: hy + 2, width: hw, height: 15, rx: 4, fill: laws[hi].c }));
      hSvg.appendChild(svgEl("text", { x: 202 + hw, y: hy + 13, fill: COLORS.fg, "font-size": 10.5, "font-family": "monospace" }, laws[hi].v));
    }
    var hWrap = byId("img-hints-chart");
    clearNode(hWrap);
    hWrap.appendChild(hSvg);

    // Interactive matrix SVG of filtered findings
    var mH = Math.max(filtered.length * 32 + 24, 72);
    var mSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 780 " + mH, role: "img", "aria-label": "Interactive image quality findings matrix" });
    if (!filtered.length) {
      mSvg.appendChild(svgEl("text", { x: 390, y: 40, fill: COLORS.fg3, "font-size": 12, "font-family": "monospace", "text-anchor": "middle" }, "No findings match this filter."));
    } else {
      for (var mi = 0; mi < filtered.length; mi++) {
        var row = filtered[mi];
        var my = 12 + mi * 32;
        var gFill = row.level === "error" ? COLORS.rd : COLORS.am;
        var bg = svgEl("rect", {
          class: "mvq-svg-bar",
          x: 8,
          y: my,
          width: 764,
          height: 26,
          rx: 6,
          fill: COLORS.panel,
          stroke: gFill,
          "stroke-width": 1,
          tabindex: "0",
          role: "button",
          "aria-label": row.law + " at " + row.path + ":" + row.line
        });
        (function (item) {
          function show() {
            var box = byId("img-detail");
            clearNode(box);
            box.appendChild(el("strong", null, "[" + item.level.toUpperCase() + "] " + item.law + " — " + item.path + ":" + item.line));
            box.appendChild(el("div", null, "Source: " + item.source + " · " + item.detail));
          }
          bg.addEventListener("click", show);
          bg.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              show();
            }
          });
        })(row);
        mSvg.appendChild(bg);
        mSvg.appendChild(svgEl("rect", { x: 14, y: my + 5, width: 6, height: 16, rx: 3, fill: gFill }));
        mSvg.appendChild(svgEl("text", { x: 28, y: my + 17, fill: gFill, "font-size": 10, "font-family": "monospace" }, row.level.toUpperCase()));
        mSvg.appendChild(svgEl("text", { x: 96, y: my + 17, fill: COLORS.fg, "font-size": 10.5, "font-family": "monospace" }, shortPath(row.law, 34)));
        mSvg.appendChild(svgEl("text", { x: 370, y: my + 17, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, shortPath(row.path + ":" + row.line, 44)));
        mSvg.appendChild(svgEl("text", { x: 758, y: my + 17, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, row.isLive ? "LIVE" : "FIXTURE"));
      }
    }
    var mWrap = byId("img-matrix-chart");
    clearNode(mWrap);
    mWrap.appendChild(mSvg);

    // Tables
    var tWrap = byId("img-tables");
    clearNode(tWrap);
    tWrap.appendChild(el("div", "mvq-table-title", "1. Filtered Findings (" + filtered.length + ")"));
    tWrap.appendChild(buildTable(
      "Combined W129 and image-hints-audit findings.",
      ["Level", "Law", "Path:Line", "Source", "Detail"],
      filtered.map(function (r) {
        return [
          { pill: true, level: r.level === "error" ? "err" : "warn", text: r.level },
          { code: r.law },
          { code: r.path + ":" + r.line },
          r.source,
          r.detail
        ];
      })
    ));

    tWrap.appendChild(el("div", "mvq-table-title", "2. W129 Census (20 keys)"));
    var cRows = Object.keys(cen).sort().map(function (k) {
      return [{ code: k }, cen[k]];
    });
    tWrap.appendChild(buildTable("Full census from reports/W129-IMG-ALT-CONTEXT-AUDIT.json.", ["Metric", "Count"], cRows));
  }

  /* ==================== LAB 04: Orphan Registry & 8 Script Cards ==================== */
  function renderScriptsGrid() {
    var grid = byId("orph-scripts-grid");
    clearNode(grid);
    var scripts = DATA.parity_scripts;
    for (var i = 0; i < scripts.length; i++) {
      var sc = scripts[i];
      var card = el("article", "mvq-script-card");
      var top = el("div", "mvq-script-top");
      top.appendChild(el("span", "mvq-script-path", sc.path));
      top.appendChild(el("span", "mvq-script-meta", sc.lines + "L · " + fmtBytes(sc.bytes)));
      card.appendChild(top);
      card.appendChild(el("h4", null, sc.title));
      card.appendChild(el("p", null, sc.summary));
      var pre = el("pre", null, sc.cmd);
      pre.id = "script-cmd-" + sc.id;
      card.appendChild(pre);
      var btn = el("button", "mvq-chip", "Copy CLI");
      btn.setAttribute("type", "button");
      btn.setAttribute("data-copy-target", pre.id);
      card.appendChild(btn);
      grid.appendChild(card);
    }
  }

  function renderLab4() {
    var allItems = combinedOrphanItems();
    var q = state.orphSearch.trim().toLowerCase();
    var filtered = allItems.filter(function (it) {
      if (state.orphMode !== "all" && it.group !== state.orphMode) {
        return false;
      }
      if (q) {
        var hay = (it.asset + " " + it.law + " " + it.kind + " " + it.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    var modeLabels = {
      all: "Combined Registry (27)",
      o1: "Repo O1 Orphans (10)",
      o2: "O2 Manifest-Only (12)",
      w131: "W131 Dead & Advisories (5)"
    };
    byId("orph-mode-label").textContent = modeLabels[state.orphMode];
    var mChips = document.querySelectorAll("[data-orph-mode]");
    for (var i = 0; i < mChips.length; i++) {
      mChips[i].setAttribute("aria-pressed", mChips[i].getAttribute("data-orph-mode") === state.orphMode ? "true" : "false");
    }

    var shownBytes = filtered.reduce(function (acc, x) { return acc + (x.bytes || 0); }, 0);
    byId("orph-bytes-label").textContent = fmtMbDec(shownBytes) + " shown";
    byId("orph-match-badge").textContent = filtered.length + " / " + allItems.length + " ITEMS";

    var w131 = DATA.w131_media_orphan.census;
    var pao = DATA.portfolio_asset_orphans.census;
    var kpis = byId("orph-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("W131 Media Assets", w131.referenced + " / " + w131.assets, fmtMbDec(w131.assets_bytes) + " · 0 orphans · 1 dead ref"));
    kpis.appendChild(makeKpi("Repo O1 Orphans", String(pao.orphan_count), fmtMbDec(pao.orphan_bytes) + " unreferenced"));
    kpis.appendChild(makeKpi("O2 Manifest-Only", String(pao.manifest_only_count), "in json/js only (advisory)"));
    kpis.appendChild(makeKpi("Parity Scripts Wired", DATA.n_parity_scripts + " CLIs", DATA.parity_scripts_lines_total.toLocaleString() + " lines (copy-only)"));

    // Top byte bars SVG (max 12 bars for clarity)
    var topBars = filtered.slice(0, 12);
    var maxB = Math.max.apply(null, topBars.map(function (x) { return x.bytes || 0; }).concat([1024]));
    var W = 780;
    var left = 290;
    var right = 92;
    var plotW = W - left - right;
    var bH = Math.max(topBars.length * 26 + 26, 70);
    var bSvg = svgEl("svg", { class: "mvq-svg", viewBox: "0 0 " + W + " " + bH, role: "img", "aria-label": "Top asset orphan and advisory byte sizes" });

    if (!topBars.length) {
      bSvg.appendChild(svgEl("text", { x: 390, y: 38, fill: COLORS.fg3, "font-size": 12, "font-family": "monospace", "text-anchor": "middle" }, "No assets match the current filter."));
    } else {
      for (var bi = 0; bi < topBars.length; bi++) {
        var item = topBars[bi];
        var by = 14 + bi * 26;
        var bw = item.bytes > 0 ? Math.max((item.bytes / maxB) * plotW, 6) : 2;
        var col = item.law === "O1" || item.law === "DEAD" ? COLORS.rd : item.group === "w131" ? COLORS.pu : COLORS.am;
        bSvg.appendChild(svgEl("text", { x: left - 10, y: by + 13, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, "[" + item.law + "] " + shortPath(item.asset, 36)));
        var bar = svgEl("rect", {
          class: "mvq-svg-bar",
          x: left,
          y: by + 2,
          width: bw,
          height: 15,
          rx: 4,
          fill: col,
          tabindex: "0",
          role: "button",
          "aria-label": item.asset + " " + fmtBytes(item.bytes)
        });
        (function (it) {
          function show() {
            var box = byId("orph-detail");
            clearNode(box);
            box.appendChild(el("strong", null, "[" + it.law + " · " + it.source + "] " + it.asset));
            box.appendChild(el("div", null, "Size: " + fmtBytes(it.bytes) + " (" + it.bytes.toLocaleString() + " B) · Kind: " + it.kind));
            box.appendChild(el("div", null, it.detail));
          }
          bar.addEventListener("click", show);
          bar.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              show();
            }
          });
        })(item);
        bSvg.appendChild(bar);
        bSvg.appendChild(svgEl("text", { x: left + bw + 6, y: by + 13, fill: COLORS.fg, "font-size": 9.8, "font-family": "monospace" }, fmtBytes(item.bytes)));
      }
    }
    var bWrap = byId("orph-bytes-chart");
    clearNode(bWrap);
    bWrap.appendChild(bSvg);

    // Tables
    var tWrap = byId("orph-tables");
    clearNode(tWrap);
    tWrap.appendChild(el("div", "mvq-table-title", "1. Filtered Orphan & Advisory Registry (" + filtered.length + ")"));
    tWrap.appendChild(buildTable(
      "Combined W131-MEDIA-ORPHAN-AUDIT and portfolio-asset-orphans entries.",
      ["Law", "Source", "Asset", "Bytes", "Detail"],
      filtered.map(function (it) {
        return [
          { pill: true, level: (it.law === "O1" || it.law === "DEAD") ? "err" : "warn", text: it.law },
          it.source,
          { code: it.asset },
          it.bytes.toLocaleString(),
          it.detail
        ];
      })
    ));

    tWrap.appendChild(el("div", "mvq-table-title", "2. Parity Scripts (8 CLIs, " + DATA.parity_scripts_lines_total + " lines)"));
    tWrap.appendChild(buildTable(
      "Read-only copy-only repro script catalog.",
      ["Script", "Lines", "Bytes", "Primary Lab"],
      DATA.parity_scripts.map(function (sc) {
        return [{ code: sc.path }, sc.lines, sc.bytes.toLocaleString(), sc.lab];
      })
    ));
  }

  /* -------------------- Provenance Table & Print Brief -------------------- */
  function renderProvenanceTable() {
    var wrap = byId("mvq-prov-table");
    clearNode(wrap);
    wrap.appendChild(buildTable(
      "All 11 read-only reports/*.json inputs bundled verbatim after path sanitization (pii_paths = 0).",
      ["Report Path", "Provenance", "Lab", "Primary N", "Unit", "Bytes"],
      DATA.sources.map(function (s) {
        return [
          { code: s.path },
          { pill: true, level: s.provenance === "site-audit" ? "site-audit" : "warn", text: s.provenance },
          s.lab,
          s.n_primary,
          s.unit,
          s.bytes.toLocaleString()
        ];
      })
    ));
  }

  function renderPrintBrief() {
    var root = byId("mvq-print-brief");
    clearNode(root);

    var grid = el("div", "mvq-print-grid");
    var boxes = [
      ["11 reports", "6 site-audit · 2 sweep · 3 synth"],
      ["N = 685", "primary audited items"],
      ["8 scripts", DATA.parity_scripts_lines_total + " lines (copy-only)"],
      ["34 posters", fmtBytes(Object.keys(DATA.measured_poster_bytes).reduce(function (a, k) { return a + DATA.measured_poster_bytes[k]; }, 0)) + " disk stat"]
    ];
    for (var i = 0; i < boxes.length; i++) {
      var b = el("div", "mvq-print-box");
      b.appendChild(el("strong", null, boxes[i][0]));
      b.appendChild(el("span", null, boxes[i][1]));
      grid.appendChild(b);
    }
    root.appendChild(grid);

    root.appendChild(el("h2", null, "1. Key Findings & Live Action Items"));
    root.appendChild(buildTable(
      "",
      ["Domain", "Report", "Status / Finding", "Action"],
      [
        ["VTT Registry", "vtt-registry-parity-audit.json", "49 video cards, 31 chaptered, 0 V1-V7 errors", "Keep parity gate active"],
        ["VTT Fixtures", "chapter-cue-audit / caption-cue-overlap", "25 chapter + 9 overlap findings in 3 defect fixtures", "Regression tests green"],
        ["Video Duration", "video-duration-meta-2026-12-24.json", "52 VideoObjects, 0 errors, 11 PT12.25S advisories", "Optional int-second round"],
        ["Poster Dims", "video-poster-dims-audit-2026-12-24.json", "1 aspect_mismatch: mcp-firewall-scan-walkthrough.html (832x480 vs 1280x720)", "Update width/height attrs"],
        ["Alt Context", "W129-IMG-ALT-CONTEXT-AUDIT.json", "1 E1 error (fixture), 4 live A2 figcaption dups", "Deduplicate 4 live alts"],
        ["Orphans (W131)", "W131-MEDIA-ORPHAN-AUDIT.json", "0 orphans, 1 dead ref (site/chapter-ticks.js:38)", "Remove stale token"],
        ["Orphans (Repo)", "portfolio-asset-orphans-2026-12-24.json", "10 O1 orphans (16.85 MB), 12 O2 manifest-only", "Prune preview + 2 captions"]
      ]
    ));

    root.appendChild(el("h2", null, "2. Source Provenance (11 reports/*.json, 97,232 bytes, pii_paths = 0)"));
    root.appendChild(buildTable(
      "",
      ["Path", "Provenance", "Primary N", "Bytes"],
      DATA.sources.map(function (s) {
        return [s.path, s.provenance, s.n_primary + " " + s.unit, s.bytes.toLocaleString()];
      })
    ));

    root.appendChild(el("h2", null, "3. Copy-Only Parity Scripts (8 CLIs, 2,637 lines)"));
    root.appendChild(buildTable(
      "",
      ["Script", "Lines", "Primary Lab"],
      DATA.parity_scripts.map(function (sc) {
        return [sc.path, sc.lines, sc.lab];
      })
    ));
    root.appendChild(el("p", null, "All figures derived offline from committed/live JSON reports with local home and pytest tmp paths sanitized. Companion poster bytes are live read-only stat() measurements across 34 unique files under site/media/."));
  }

  /* -------------------- Export Handlers -------------------- */
  function exportPayload(lab, fmt) {
    var filename = "media-video-qa-" + lab + "." + fmt;
    if (lab === "vtt-timeline") {
      var rows = DATA.chapter_cue_audit.files.map(function (fl) {
        var ov = DATA.caption_cue_overlap.results.find(function (x) { return x.file === fl.source; }) || { findings: [] };
        return {
          file: fl.source,
          clean: fl.clean,
          cues: fl.cues.length,
          chapter_findings: fl.findings.length,
          overlap_findings: ov.findings.length
        };
      });
      if (fmt === "json") {
        downloadBlob(filename, JSON.stringify({ registry_counts: DATA.vtt_registry_parity.counts, sweep: rows }, null, 2), "application/json");
      } else {
        var csv = ["file,clean,cues,chapter_findings,overlap_findings"].concat(rows.map(function (r) {
          return [r.file, r.clean, r.cues, r.chapter_findings, r.overlap_findings].map(csvEscape).join(",");
        })).join("\n") + "\n";
        downloadBlob(filename, csv, "text/csv;charset=utf-8");
      }
      setStatus("vtt-status", "Exported " + filename);
      return;
    }

    if (lab === "video-poster") {
      var recs = allPosterRecords();
      if (fmt === "json") {
        downloadBlob(filename, JSON.stringify({ tolerance: state.vpTolerance, ceiling_kb: state.vpBudgetKb, posters: recs, videoobjects: allVideoObjects() }, null, 2), "application/json");
      } else {
        var pCsv = ["page,poster_path,actual_wh,declared_wh,rel_deviation,bytes,verdict"].concat(recs.map(function (r) {
          return [r.page, r.poster_path, r.actual_wh.join("x"), r.declared_wh.join("x"), (r.rel_deviation || 0).toFixed(4), r.bytes, r.verdict].map(csvEscape).join(",");
        })).join("\n") + "\n";
        downloadBlob(filename, pCsv, "text/csv;charset=utf-8");
      }
      setStatus("vp-status", "Exported " + filename);
      return;
    }

    if (lab === "img-quality") {
      var fRows = combinedImgFindings();
      if (fmt === "json") {
        downloadBlob(filename, JSON.stringify({ strict_advisories: state.imgStrict, w129_census: DATA.img_alt_context.census, findings: fRows }, null, 2), "application/json");
      } else {
        var iCsv = ["level,law,path,line,source,detail"].concat(fRows.map(function (r) {
          return [r.level, r.law, r.path, r.line, r.source, r.detail].map(csvEscape).join(",");
        })).join("\n") + "\n";
        downloadBlob(filename, iCsv, "text/csv;charset=utf-8");
      }
      setStatus("img-status", "Exported " + filename);
      return;
    }

    var oRows = combinedOrphanItems();
    if (fmt === "json") {
      downloadBlob(filename, JSON.stringify({ w131_census: DATA.w131_media_orphan.census, repo_census: DATA.portfolio_asset_orphans.census, items: oRows, scripts: DATA.parity_scripts }, null, 2), "application/json");
    } else {
      var oCsv = ["law,source,kind,asset,bytes,detail"].concat(oRows.map(function (r) {
        return [r.law, r.source, r.kind, r.asset, r.bytes, r.detail].map(csvEscape).join(",");
      })).join("\n") + "\n";
      downloadBlob(filename, oCsv, "text/csv;charset=utf-8");
    }
    setStatus("orph-status", "Exported " + filename);
  }

  /* -------------------- Wire Static Controls -------------------- */
  var lBtns = document.querySelectorAll("[data-vtt-layer]");
  for (var a = 0; a < lBtns.length; a++) {
    lBtns[a].addEventListener("click", function (ev) {
      state.vttLayer = ev.currentTarget.getAttribute("data-vtt-layer");
      renderLab1();
    });
  }
  var cBtns = document.querySelectorAll("[data-vtt-cards]");
  for (var b = 0; b < cBtns.length; b++) {
    cBtns[b].addEventListener("click", function (ev) {
      state.vttCardsFilter = ev.currentTarget.getAttribute("data-vtt-cards");
      renderLab1();
    });
  }

  byId("vp-tol-slider").addEventListener("input", function (ev) {
    state.vpTolerance = Number(ev.currentTarget.value);
    renderLab2();
  });
  byId("vp-budget-slider").addEventListener("input", function (ev) {
    state.vpBudgetKb = Number(ev.currentTarget.value);
    renderLab2();
  });
  var durBtns = document.querySelectorAll("[data-vp-dur]");
  for (var d = 0; d < durBtns.length; d++) {
    durBtns[d].addEventListener("click", function (ev) {
      state.vpDurationFilter = ev.currentTarget.getAttribute("data-vp-dur");
      renderLab2();
    });
  }

  var imgBtns = document.querySelectorAll("[data-img-scope]");
  for (var e = 0; e < imgBtns.length; e++) {
    imgBtns[e].addEventListener("click", function (ev) {
      state.imgScope = ev.currentTarget.getAttribute("data-img-scope");
      renderLab3();
    });
  }
  byId("img-strict-toggle").addEventListener("click", function () {
    state.imgStrict = !state.imgStrict;
    renderLab3();
  });

  var orphBtns = document.querySelectorAll("[data-orph-mode]");
  for (var f = 0; f < orphBtns.length; f++) {
    orphBtns[f].addEventListener("click", function (ev) {
      state.orphMode = ev.currentTarget.getAttribute("data-orph-mode");
      renderLab4();
    });
  }
  byId("orph-search").addEventListener("input", function (ev) {
    state.orphSearch = ev.currentTarget.value;
    renderLab4();
  });

  var expBtns = document.querySelectorAll("[data-export]");
  for (var g = 0; g < expBtns.length; g++) {
    expBtns[g].addEventListener("click", function (ev) {
      exportPayload(ev.currentTarget.getAttribute("data-lab"), ev.currentTarget.getAttribute("data-export"));
    });
  }

  // Event delegation for copy buttons (handles both static and dynamically rendered script cards)
  document.addEventListener("click", function (ev) {
    var target = ev.target;
    if (!target || !target.getAttribute) {
      return;
    }
    var btn = target.closest("[data-copy-target]");
    if (!btn) {
      return;
    }
    var srcNode = byId(btn.getAttribute("data-copy-target"));
    if (srcNode) {
      var panel = btn.closest("[role='tabpanel']");
      var statusNode = panel ? panel.querySelector(".mvq-status-msg") : null;
      copyText(srcNode.textContent, btn, statusNode ? statusNode.id : null);
    }
  });

  /* -------------------- Initial Render -------------------- */
  buildVttChips();
  renderScriptsGrid();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
  renderProvenanceTable();
  renderPrintBrief();
})();
