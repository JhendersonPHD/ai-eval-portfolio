/* ===========================================================================
 * media-font-budget-lab.js — Zero-CDN offline interactive engine for
 * site/media-font-budget-lab.html (PF-34 / W73-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.MEDIA_FONT_BUDGET_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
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

  var LAB_IDS = ["preload-fonts", "video-vtt", "crop-cls", "svg-runbooks"];

  var state = {
    pfFilter: "all",
    pfSearch: "",
    pfHeroMaxKb: 300,
    pfFontMaxKb: 150,
    vvFilter: "all",
    vvSearch: "",
    ccFilter: "all",
    ccSearch: "",
    ccWasteMax: 20,
    cliFilter: "all",
    cliSearch: ""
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

  function fmtKb(bytes) {
    return (Number(bytes || 0) / 1024).toFixed(1) + " KiB";
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    return str.length <= maxLen ? str : str.slice(0, maxLen - 1) + "\u2026";
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  function shortAsset(p) {
    return String(p || "")
      .replace(/^site\/media\/charts\//, "")
      .replace(/^site\/media\//, "")
      .replace(/^media\/charts\//, "")
      .replace(/^media\//, "")
      .replace(/^tools\//, "")
      .replace(/^fixtures\/vtt-syntax\//, "")
      .replace(/\.html$/, "")
      .split("/")
      .pop();
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "mfb-svg",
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
      var cls = "mfb-kpi-val" + (it.tone ? " mfb-kpi-val--" + it.tone : "");
      var card = el("div", { class: "mfb-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "mfb-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  function renderEmptyRow(tbody, colspan, msg) {
    var tr = el("tr");
    tr.appendChild(el("td", { colspan: String(colspan), class: "mfb-empty" }, msg));
    tbody.appendChild(tr);
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    return "\"" + s.replace(/"/g, "\"\"") + "\"";
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function exportCsv(filename, headers, rows, statusId) {
    var lines = [headers.map(csvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(r.map(csvCell).join(","));
    });
    downloadBlob(filename, lines.join("\n") + "\n", "text/csv;charset=utf-8");
    setStatus(statusId, "Exported " + rows.length + " rows to " + filename);
  }

  function exportJson(filename, payload, statusId) {
    downloadBlob(filename, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    setStatus(statusId, "Exported JSON snapshot to " + filename);
  }

  /* ---------------- Reusable Horizontal Bar SVG ---------------- */
  function drawBarChart(targetId, titleText, items, opts) {
    var slot = byId(targetId);
    if (!slot) { return; }
    clear(slot);
    var rowH = (opts && opts.rowH) || 26;
    var labelW = (opts && opts.labelW) || 190;
    var padTop = (opts && opts.padTop) || 22;
    var padRight = (opts && opts.padRight) || 74;
    var W = 560;
    var H = Math.max(120, padTop + items.length * rowH + 22);
    var svg = makeSvg(W, H, titleText);
    var barArea = W - labelW - padRight;
    var maxVal = (opts && opts.maxVal) || 1;
    items.forEach(function (it) {
      if (it.value > maxVal) { maxVal = it.value; }
    });
    if (opts && opts.refLine !== undefined && opts.refLine > maxVal) {
      maxVal = opts.refLine * 1.05;
    }

    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: W, height: H, rx: 8, fill: COLORS.bg }));

    items.forEach(function (it, idx) {
      var y = padTop + idx * rowH;
      var bw = Math.max(2, (Math.max(0, it.value) / maxVal) * barArea);
      svg.appendChild(svgEl("text", {
        x: labelW - 10,
        y: y + 14,
        "text-anchor": "end",
        fill: COLORS.fg2,
        "font-size": "11",
        "font-family": "ui-monospace, Menlo, monospace"
      }, trunc(it.label, (opts && opts.maxChars) || 26)));

      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: barArea,
        height: 14,
        rx: 4,
        fill: COLORS.panel,
        stroke: COLORS.line,
        "stroke-width": "1"
      }));
      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: bw.toFixed(1),
        height: 14,
        rx: 4,
        fill: it.color || COLORS.cy
      }));
      svg.appendChild(svgEl("text", {
        x: labelW + barArea + 8,
        y: y + 14,
        fill: COLORS.fg,
        "font-size": "11",
        "font-family": "ui-monospace, Menlo, monospace"
      }, it.display !== undefined ? it.display : String(it.value)));
    });

    if (opts && opts.refLine !== undefined && opts.refLine <= maxVal) {
      var rx = labelW + (opts.refLine / maxVal) * barArea;
      svg.appendChild(svgEl("line", {
        x1: rx.toFixed(1),
        y1: padTop - 6,
        x2: rx.toFixed(1),
        y2: H - 14,
        stroke: COLORS.am,
        "stroke-width": "1.5",
        "stroke-dasharray": "4 3"
      }));
      svg.appendChild(svgEl("text", {
        x: rx.toFixed(1),
        y: padTop - 10,
        "text-anchor": rx > W - 90 ? "end" : "middle",
        fill: COLORS.am,
        "font-size": "10",
        "font-family": "ui-monospace, Menlo, monospace"
      }, opts.refLabel || String(opts.refLine)));
    }

    slot.appendChild(svg);
  }

  /* ---------------- Tab Switching (ARIA + Keyboard) ---------------- */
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
          panel.setAttribute("tabindex", "0");
        } else {
          panel.setAttribute("hidden", "");
          panel.removeAttribute("tabindex");
        }
      }
    });
  }

  function initTabs() {
    var tablist = document.querySelector(".mfb-tablist");
    if (!tablist) { return; }
    LAB_IDS.forEach(function (id, idx) {
      var btn = byId("tab-" + id);
      if (!btn) { return; }
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        var nextIdx = -1;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % LAB_IDS.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = LAB_IDS.length - 1;
        }
        if (nextIdx >= 0) {
          ev.preventDefault();
          activateTab(LAB_IDS[nextIdx], true);
        }
      });
    });
  }

  /* ---------------- LAB 01: Preload, Fonts & Base-Href ---------------- */
  function getPfRows() {
    var pf = DATA.preload_font_budget;
    var heroCapBytes = state.pfHeroMaxKb * 1024;
    var fontCapBytes = state.pfFontMaxKb * 1024;
    var q = state.pfSearch.trim().toLowerCase();

    return pf.pages.filter(function (p) {
      var hasHero = p.stats.hero_assets > 0;
      var overCap = p.stats.hero_bytes > heroCapBytes || p.stats.font_bytes > fontCapBytes;
      var hasAdv = p.advisories.length > 0;
      if (state.pfFilter === "hero" && !hasHero) { return false; }
      if (state.pfFilter === "over" && !overCap) { return false; }
      if (state.pfFilter === "advisory" && !hasAdv) { return false; }
      if (q && p.file.toLowerCase().indexOf(q) === -1) { return false; }
      return true;
    }).map(function (p) {
      var status = "OK";
      var tone = "mfb-sev-ok";
      if (p.advisories.length > 0) {
        status = "ADV: " + p.advisories[0].kind;
        tone = "mfb-sev-warn";
      } else if (p.stats.hero_bytes > heroCapBytes) {
        status = "OVER HERO CAP";
        tone = "mfb-sev-err";
      } else if (p.stats.font_bytes > fontCapBytes) {
        status = "OVER FONT CAP";
        tone = "mfb-sev-err";
      }
      return {
        file: p.file,
        heroBytes: p.stats.hero_bytes,
        fontBytes: p.stats.font_bytes,
        preloads: p.stats.preload_hints,
        advisories: p.advisories.length,
        status: status,
        tone: tone
      };
    });
  }

  function renderPreloadFonts() {
    var pf = DATA.preload_font_budget;
    var heroCapBytes = state.pfHeroMaxKb * 1024;
    var withHero = pf.pages.filter(function (p) { return p.stats.hero_assets > 0; });
    var overCount = pf.pages.filter(function (p) { return p.stats.hero_bytes > heroCapBytes; }).length;
    var totalHeroBytes = pf.pages.reduce(function (acc, p) { return acc + p.stats.hero_bytes; }, 0);
    var rows = getPfRows();

    renderKpis("pf-kpis", [
      { value: fmtInt(pf.counts.pages), label: "Live HTML pages scanned", tone: "cy" },
      { value: fmtInt(withHero.length), label: "Pages with hero asset", tone: "em" },
      { value: fmtInt(overCount), label: "Over " + state.pfHeroMaxKb + " KiB cap", tone: overCount > 0 ? "rd" : "em" },
      { value: fmtKb(totalHeroBytes), label: "Total measured hero bytes", tone: "pu" }
    ]);

    var badge = byId("pf-status-badge");
    if (badge) {
      badge.textContent = overCount > 0
        ? overCount + " OVER CAP + " + pf.counts.advisories + " ADV"
        : "0 FINDINGS + " + pf.counts.advisories + " ADV";
      badge.className = "mfb-badge " + (overCount > 0 ? "mfb-badge--warn" : "mfb-badge--ok");
    }

    var topHero = withHero.slice().sort(function (a, b) {
      return b.stats.hero_bytes - a.stats.hero_bytes;
    }).slice(0, 14).map(function (p) {
      var kb = p.stats.hero_bytes / 1024;
      return {
        label: p.file.replace(/\.html$/, ""),
        value: Number(kb.toFixed(1)),
        display: kb.toFixed(1) + " KiB",
        color: p.stats.hero_bytes > heroCapBytes ? COLORS.rd : (p.advisories.length ? COLORS.am : COLORS.cy)
      };
    });
    drawBarChart(
      "pf-hero-svg",
      "Top 14 portfolio HTML pages by measured hero asset KiB versus interactive cap",
      topHero,
      { refLine: state.pfHeroMaxKb, refLabel: state.pfHeroMaxKb + " KiB", labelW: 205, maxChars: 28, padRight: 78 }
    );

    var fontScripts = DATA.parity_scripts.filter(function (s) {
      return s.category === "Fonts & Preload";
    }).map(function (s) {
      return {
        label: s.wave + " " + s.name.replace(/_cli\.py$/, "").replace(/^portfolio_/, "").replace(/^html_/, "").replace(/^css_/, ""),
        value: s.lines,
        display: s.lines + " L (" + s.flag_count + "f)",
        color: COLORS.pu
      };
    });
    drawBarChart(
      "pf-auditor-svg",
      "Lines of code and flag counts for the four font-display, preload, and base-href auditors",
      fontScripts,
      { rowH: 36, labelW: 220, maxChars: 30, padRight: 92 }
    );

    var tbody = byId("pf-table-body");
    var cnt = byId("pf-table-count");
    if (cnt) { cnt.textContent = fmtInt(rows.length); }
    if (!tbody) { return; }
    clear(tbody);
    if (!rows.length) {
      renderEmptyRow(tbody, 5, "No pages match the active filter.");
      return;
    }
    rows.slice().sort(function (a, b) { return b.heroBytes - a.heroBytes || a.file.localeCompare(b.file); }).forEach(function (r) {
      var tr = el("tr");
      var tdFile = el("td");
      tdFile.appendChild(el("code", null, r.file));
      tr.appendChild(tdFile);
      tr.appendChild(el("td", null, r.heroBytes ? fmtKb(r.heroBytes) : "0"));
      tr.appendChild(el("td", null, r.fontBytes ? fmtKb(r.fontBytes) : "0"));
      tr.appendChild(el("td", null, String(r.preloads)));
      tr.appendChild(el("td", { class: r.tone }, r.status));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 02: Video, VTT & Chapters ---------------- */
  function buildVideoVttRows() {
    var rows = [];
    DATA.video_poster_caption_parity.findings.forEach(function (f) {
      rows.push({
        bucket: "manifest",
        provenance: "SITE-AUDIT",
        source: "video-poster-caption-parity.json",
        law: f.rule,
        target: f.slug,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    DATA.keyframe_bitrate_budget.findings.forEach(function (f) {
      rows.push({
        bucket: "keyframes",
        provenance: "SYNTHETIC-FIXTURE",
        source: "keyframe-bitrate-budget-audit.json",
        law: f.law + " / " + f.kind,
        target: f.video,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    DATA.keyframe_bitrate_budget.advisories.forEach(function (a) {
      rows.push({
        bucket: "keyframes",
        provenance: "SYNTHETIC-FIXTURE",
        source: "keyframe-bitrate-budget-audit.json",
        law: a.law + " / " + a.kind,
        target: a.video,
        detail: a.detail,
        tone: "mfb-sev-warn"
      });
    });
    DATA.video_object_parity.findings.forEach(function (f) {
      rows.push({
        bucket: "videoobject",
        provenance: "SYNTHETIC-FIXTURE",
        source: "video-object-parity-audit.json",
        law: f.law + " / " + f.kind,
        target: shortAsset(f.file) + ":" + f.line,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    DATA.vtt_syntax_audit.findings.forEach(function (f) {
      rows.push({
        bucket: "vtt",
        provenance: "SYNTHETIC-FIXTURE",
        source: "vtt-syntax-audit.json",
        law: f.kind,
        target: shortAsset(f.file) + ":" + f.line,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    DATA.vtt_syntax_audit.advisories.forEach(function (a) {
      rows.push({
        bucket: "vtt",
        provenance: "SYNTHETIC-FIXTURE",
        source: "vtt-syntax-audit.json",
        law: "ADV / " + a.kind,
        target: shortAsset(a.file) + ":" + a.line,
        detail: a.detail,
        tone: "mfb-sev-warn"
      });
    });
    DATA.chapter_timestamp_laws.findings.forEach(function (f) {
      rows.push({
        bucket: "chapters",
        provenance: "SYNTHETIC-FIXTURE",
        source: "chapter-timestamp-laws.json",
        law: f.law + " / " + f.kind,
        target: f.file + " #" + f.index,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    return rows;
  }

  function getVvRows() {
    var all = buildVideoVttRows();
    var q = state.vvSearch.trim().toLowerCase();
    return all.filter(function (r) {
      if (state.vvFilter !== "all" && r.bucket !== state.vvFilter) { return false; }
      if (q) {
        var hay = (r.provenance + " " + r.source + " " + r.law + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function renderVideoVtt() {
    var vpcp = DATA.video_poster_caption_parity;
    var kf = DATA.keyframe_bitrate_budget;
    var vo = DATA.video_object_parity;
    var vtt = DATA.vtt_syntax_audit;
    var ch = DATA.chapter_timestamp_laws;
    var rows = getVvRows();

    renderKpis("vv-kpis", [
      { value: fmtInt(vpcp.findings.length), label: "Live manifest gaps (14 entries)", tone: "am" },
      { value: fmtInt(kf.findings.length) + " / " + fmtInt(kf.advisories.length), label: "Keyframe fixture F / A (6 vids)", tone: "cy" },
      { value: fmtInt(vtt.findings.length) + " / " + fmtInt(vtt.advisories.length), label: "VTT syntax fixture F / A (8 cues)", tone: "pu" },
      { value: fmtInt(vo.findings.length + ch.findings.length), label: "VideoObject + Chapter findings", tone: "rd" }
    ]);

    var bitrateItems = kf.videos.map(function (v) {
      var mbps = Number(v.total_mbps || v.implied_mbps || 0);
      var tone = v.over_ceiling ? COLORS.rd : (v.under_floor ? COLORS.am : COLORS.em);
      return {
        label: v.id + " (" + v.class + ")",
        value: Number(mbps.toFixed(2)),
        display: mbps.toFixed(2) + " Mbps",
        color: tone
      };
    });
    drawBarChart(
      "vv-bitrate-svg",
      "Synthetic fixture total video bitrate in Mbps across 6 test clips",
      bitrateItems,
      { rowH: 30, labelW: 215, maxChars: 28, padRight: 86 }
    );

    var lawBars = [
      { label: "Live dims_missing", value: vpcp.counts.dims_missing, color: COLORS.am },
      { label: "Live captions_missing", value: vpcp.counts.captions_field_missing, color: COLORS.rd },
      { label: "VTT syntax findings", value: vtt.findings.length, color: COLORS.pu },
      { label: "Keyframe findings", value: kf.findings.length, color: COLORS.cy },
      { label: "Chapter law findings", value: ch.findings.length, color: COLORS.em },
      { label: "VideoObject findings", value: vo.findings.length, color: COLORS.cy }
    ];
    drawBarChart(
      "vv-laws-svg",
      "Finding counts across live manifest parity and four synthetic video/VTT fixtures",
      lawBars,
      { rowH: 30, labelW: 195, maxChars: 26, padRight: 52 }
    );

    var tbody = byId("vv-table-body");
    var cnt = byId("vv-table-count");
    if (cnt) { cnt.textContent = fmtInt(rows.length); }
    if (!tbody) { return; }
    clear(tbody);
    if (!rows.length) {
      renderEmptyRow(tbody, 5, "No video, VTT, or chapter findings match the active filter.");
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.provenance));
      var tdSrc = el("td");
      tdSrc.appendChild(el("code", null, r.source));
      tr.appendChild(tdSrc);
      var tdLaw = el("td", { class: r.tone });
      tdLaw.appendChild(el("code", null, r.law));
      tr.appendChild(tdLaw);
      tr.appendChild(el("td", null, trunc(r.target, 38)));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 03: Image Crop, CLS & Alt-Text ---------------- */
  function buildCropClsRows() {
    var rows = [];
    DATA.image_crop_fit.findings.forEach(function (f) {
      var over = Number(f.waste_pct || 0) > state.ccWasteMax;
      rows.push({
        bucket: "crop-f",
        provenance: "SITE-AUDIT",
        source: "image-crop-fit.json",
        law: f.code + " (" + Number(f.waste_pct).toFixed(1) + "%)",
        target: shortAsset(f.src),
        detail: f.detail,
        wastePct: Number(f.waste_pct || 0),
        tone: over ? "mfb-sev-err" : "mfb-sev-ok"
      });
    });
    DATA.image_crop_fit.advisories.forEach(function (a) {
      rows.push({
        bucket: "crop-a",
        provenance: "SITE-AUDIT",
        source: "image-crop-fit.json",
        law: a.code,
        target: a.page + " -> " + shortAsset(a.src),
        detail: a.detail,
        tone: "mfb-sev-warn"
      });
    });
    DATA.cls_dimension_lint.findings.forEach(function (f) {
      rows.push({
        bucket: "cls",
        provenance: "SYNTHETIC-FIXTURE",
        source: "cls-dimension-lint-audit.json",
        law: f.law + " / " + f.kind,
        target: shortAsset(f.file) + ":" + f.line,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    DATA.alt_text_quality.findings.forEach(function (f) {
      rows.push({
        bucket: "alt",
        provenance: "SYNTHETIC-FIXTURE",
        source: "alt-text-quality-audit.json",
        law: f.law,
        target: "line " + f.line,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    return rows;
  }

  function getCcRows() {
    var all = buildCropClsRows();
    var q = state.ccSearch.trim().toLowerCase();
    return all.filter(function (r) {
      if (state.ccFilter !== "all" && r.bucket !== state.ccFilter) { return false; }
      if (q) {
        var hay = (r.provenance + " " + r.source + " " + r.law + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function renderCropCls() {
    var ic = DATA.image_crop_fit;
    var cls = DATA.cls_dimension_lint;
    var alt = DATA.alt_text_quality;
    var overCap = ic.findings.filter(function (f) { return Number(f.waste_pct || 0) > state.ccWasteMax; }).length;
    var rows = getCcRows();

    renderKpis("cc-kpis", [
      { value: fmtInt(ic.pages) + " / " + fmtInt(ic.images), label: "Live pages / images audited", tone: "cy" },
      { value: fmtInt(overCap) + " / " + fmtInt(ic.findings_total), label: "C3 findings > " + state.ccWasteMax + "% waste", tone: overCap > 0 ? "rd" : "em" },
      { value: fmtInt(cls.findings.length), label: "CLS fixture findings (L1-L4)", tone: "am" },
      { value: fmtInt(alt.findings.length), label: "Alt-text fixture findings (9 imgs)", tone: "pu" }
    ]);

    var badge = byId("cc-status-badge");
    if (badge) {
      badge.textContent = overCap + " OVER " + state.ccWasteMax + "% + 18 ADV";
      badge.className = "mfb-badge " + (overCap > 0 ? "mfb-badge--warn" : "mfb-badge--ok");
    }

    var cropItems = ic.findings.slice().sort(function (a, b) {
      return Number(b.waste_pct) - Number(a.waste_pct);
    }).map(function (f) {
      var pct = Number(f.waste_pct || 0);
      return {
        label: shortAsset(f.src),
        value: pct,
        display: pct.toFixed(1) + "%",
        color: pct > state.ccWasteMax ? COLORS.rd : COLORS.em
      };
    });
    drawBarChart(
      "cc-crop-svg",
      "Live image-crop-fit C3 empty-box waste percentage against interactive cap",
      cropItems,
      { refLine: state.ccWasteMax, refLabel: state.ccWasteMax + "%", rowH: 30, labelW: 205, maxChars: 27, padRight: 64 }
    );

    var lawItems = [];
    Object.keys(cls.by_law).sort().forEach(function (k) {
      lawItems.push({ label: "CLS " + k, value: cls.by_law[k], color: COLORS.am });
    });
    Object.keys(alt.by_law).sort().forEach(function (k) {
      lawItems.push({ label: k, value: alt.by_law[k], color: COLORS.pu });
    });
    drawBarChart(
      "cc-laws-svg",
      "Synthetic CLS L1-L4 and alt-text quality finding counts by law",
      lawItems,
      { rowH: 23, labelW: 190, maxChars: 25, padRight: 48 }
    );

    var tbody = byId("cc-table-body");
    var cnt = byId("cc-table-count");
    if (cnt) { cnt.textContent = fmtInt(rows.length); }
    if (!tbody) { return; }
    clear(tbody);
    if (!rows.length) {
      renderEmptyRow(tbody, 5, "No image-crop, CLS, or alt-text rows match the active filter.");
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.provenance));
      var tdSrc = el("td");
      tdSrc.appendChild(el("code", null, r.source));
      tr.appendChild(tdSrc);
      var tdLaw = el("td", { class: r.tone });
      tdLaw.appendChild(el("code", null, r.law));
      tr.appendChild(tdLaw);
      tr.appendChild(el("td", null, trunc(r.target, 38)));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 04: SVG Budget & WebP CLIs ---------------- */
  function getFilteredScripts() {
    var q = state.cliSearch.trim().toLowerCase();
    return DATA.parity_scripts.filter(function (s) {
      if (state.cliFilter !== "all" && s.category !== state.cliFilter) { return false; }
      if (q) {
        var hay = (s.name + " " + s.wave + " " + s.category + " " + s.laws + " " + s.summary + " " + s.flags.join(" ")).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function buildBudgetFindingsRows() {
    var rows = [];
    DATA.asset_budget_linter.findings.forEach(function (f) {
      rows.push({
        provenance: "SITE-AUDIT",
        source: "asset-budget-linter-audit.json",
        law: f.law,
        target: shortAsset(f.asset),
        detail: f.detail,
        tone: f.law === "D1_oversized_asset" ? "mfb-sev-err" : "mfb-sev-warn"
      });
    });
    DATA.inline_svg_budget.findings.forEach(function (f) {
      rows.push({
        provenance: "SYNTHETIC-FIXTURE",
        source: "inline-svg-budget.json",
        law: f.law + " / " + f.kind,
        target: f.page + ":" + f.line,
        detail: f.detail,
        tone: "mfb-sev-err"
      });
    });
    return rows;
  }

  function copyText(text, statusId, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus(statusId, "Copied " + label + " command.");
      }).catch(function () {
        setStatus(statusId, "Clipboard unavailable — copy manually from card.");
      });
    } else {
      setStatus(statusId, "Clipboard API unavailable — copy manually from card.");
    }
  }

  function renderSvgRunbooks() {
    var ab = DATA.asset_budget_linter;
    var svgDoc = DATA.inline_svg_budget;
    var scripts = getFilteredScripts();
    var findingRows = buildBudgetFindingsRows();

    renderKpis("sb-kpis", [
      { value: fmtInt(ab.assets), label: "Live assets (" + (ab.bytes_total / 1048576).toFixed(2) + " MiB)", tone: "cy" },
      { value: fmtInt(ab.findings.length) + " / " + fmtInt(ab.advisories.length), label: "Asset-budget F / A (150 KiB cap)", tone: "am" },
      { value: fmtInt(svgDoc.findings.length) + " / " + fmtInt(svgDoc.advisories.length), label: "Inline-SVG fixture F / A (16 KiB)", tone: "pu" },
      { value: fmtInt(scripts.length) + " / 8", label: "Visible read-only CLI auditors", tone: "em" }
    ]);

    var topAssets = ab.per_asset.slice().sort(function (a, b) {
      return b.bytes - a.bytes;
    }).slice(0, 12).map(function (a) {
      var kb = a.bytes / 1024;
      return {
        label: shortAsset(a.path),
        value: Number(kb.toFixed(1)),
        display: kb.toFixed(1) + " KiB",
        color: kb > ab.max_kib ? COLORS.rd : (a.format === "svg" ? COLORS.pu : COLORS.cy)
      };
    });
    drawBarChart(
      "sb-assets-svg",
      "Top 12 live portfolio media assets by KiB versus 150 KiB budget cap",
      topAssets,
      { refLine: ab.max_kib, refLabel: ab.max_kib + " KiB", rowH: 23, labelW: 200, maxChars: 26, padRight: 78 }
    );

    var cliBars = DATA.parity_scripts.map(function (s) {
      return {
        label: s.wave + " " + s.name.replace(/_cli\.py$/, "").replace(/^portfolio_/, "").replace(/^html_/, "").replace(/^css_/, ""),
        value: s.lines,
        display: s.lines + " L / " + s.flag_count + "f",
        color: s.category === "Fonts & Preload" ? COLORS.cy : (s.category === "Media & Aspect" ? COLORS.em : COLORS.pu)
      };
    });
    drawBarChart(
      "sb-cli-svg",
      "Lines of code and CLI flags across the eight read-only media, font, SVG and WebP auditors",
      cliBars,
      { rowH: 29, labelW: 215, maxChars: 28, padRight: 86 }
    );

    var grid = byId("cli-card-grid");
    if (grid) {
      clear(grid);
      if (!scripts.length) {
        grid.appendChild(el("p", { class: "mfb-empty" }, "No auditors match the current filter."));
      } else {
        scripts.forEach(function (s) {
          var card = el("article", { class: "mfb-cli-card" });
          var head = el("div", { class: "mfb-cli-head" });
          var titleWrap = el("div");
          titleWrap.appendChild(el("h3", { class: "mfb-cli-title" }, s.name));
          titleWrap.appendChild(el("p", { class: "mfb-cli-sub" }, s.wave + " \u00b7 " + s.category + " \u00b7 " + s.lines + "L \u00b7 " + fmtInt(s.bytes) + " B"));
          head.appendChild(titleWrap);
          head.appendChild(el("span", { class: "mfb-badge mfb-badge--info" }, s.laws));
          card.appendChild(head);
          card.appendChild(el("p", { class: "mfb-cli-desc" }, s.summary));
          card.appendChild(el("pre", { class: "mfb-cli-cmd" }, s.command));
          var foot = el("div", { class: "mfb-cli-foot" });
          foot.appendChild(el("span", { class: "mfb-cli-flags" }, "Flags (" + s.flag_count + "): " + s.flags.join(" ")));
          var copyBtn = el("button", { type: "button", class: "mfb-btn mfb-btn--sm" }, "Copy CLI");
          copyBtn.addEventListener("click", function () {
            copyText(s.command, "sb-status", s.name);
          });
          foot.appendChild(copyBtn);
          card.appendChild(foot);
          grid.appendChild(card);
        });
      }
    }

    var fb = byId("sb-findings-body");
    var fc = byId("sb-findings-count");
    if (fc) { fc.textContent = fmtInt(findingRows.length); }
    if (fb) {
      clear(fb);
      findingRows.forEach(function (r) {
        var tr = el("tr");
        tr.appendChild(el("td", null, r.provenance));
        var tdSrc = el("td");
        tdSrc.appendChild(el("code", null, r.source));
        tr.appendChild(tdSrc);
        var tdLaw = el("td", { class: r.tone });
        tdLaw.appendChild(el("code", null, r.law));
        tr.appendChild(tdLaw);
        tr.appendChild(el("td", null, trunc(r.target, 34)));
        tr.appendChild(el("td", null, r.detail));
        fb.appendChild(tr);
      });
    }

    var cb = byId("cli-table-body");
    var cc = byId("cli-table-count");
    if (cc) { cc.textContent = fmtInt(scripts.length); }
    if (cb) {
      clear(cb);
      if (!scripts.length) {
        renderEmptyRow(cb, 6, "No scripts match the active filter.");
      } else {
        scripts.forEach(function (s) {
          var tr = el("tr");
          var tdN = el("td");
          tdN.appendChild(el("code", null, s.name));
          tr.appendChild(tdN);
          tr.appendChild(el("td", null, s.category));
          tr.appendChild(el("td", null, fmtInt(s.lines)));
          tr.appendChild(el("td", null, fmtInt(s.bytes)));
          tr.appendChild(el("td", null, String(s.flag_count)));
          var tdCmd = el("td");
          tdCmd.appendChild(el("code", null, s.command));
          tr.appendChild(tdCmd);
          cb.appendChild(tr);
        });
      }
    }
  }

  /* ---------------- Print Brief Tables ---------------- */
  function renderPrintBrief() {
    var sb = byId("print-sources-body");
    if (sb) {
      clear(sb);
      DATA.sources.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.path.replace(/^reports\//, "")));
        tr.appendChild(el("td", null, s.provenance === "SITE-AUDIT" ? "LIVE" : "FIXTURE"));
        tr.appendChild(el("td", null, String(s.n_primary)));
        tr.appendChild(el("td", null, s.findings + " / " + s.advisories));
        sb.appendChild(tr);
      });
    }
    var sc = byId("print-scripts-body");
    if (sc) {
      clear(sc);
      DATA.parity_scripts.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.name));
        tr.appendChild(el("td", null, String(s.lines)));
        tr.appendChild(el("td", null, String(s.flag_count)));
        sc.appendChild(tr);
      });
    }
  }

  /* ---------------- Wire Exports ---------------- */
  function initExports() {
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        if (lab === "preload-fonts") {
          var pfRows = getPfRows();
          if (fmt === "csv") {
            exportCsv(
              "pf34-preload-font-budget.csv",
              ["page", "hero_bytes", "font_bytes", "preload_hints", "advisories", "status"],
              pfRows.map(function (r) { return [r.file, r.heroBytes, r.fontBytes, r.preloads, r.advisories, r.status]; }),
              "pf-status"
            );
          } else {
            exportJson("pf34-preload-font-budget.json", { lab: lab, hero_cap_kib: state.pfHeroMaxKb, rows: pfRows }, "pf-status");
          }
        } else if (lab === "video-vtt") {
          var vvRows = getVvRows();
          if (fmt === "csv") {
            exportCsv(
              "pf34-video-vtt-parity.csv",
              ["provenance", "source", "law", "target", "detail"],
              vvRows.map(function (r) { return [r.provenance, r.source, r.law, r.target, r.detail]; }),
              "vv-status"
            );
          } else {
            exportJson("pf34-video-vtt-parity.json", { lab: lab, rows: vvRows }, "vv-status");
          }
        } else if (lab === "crop-cls") {
          var ccRows = getCcRows();
          if (fmt === "csv") {
            exportCsv(
              "pf34-image-crop-cls-alt.csv",
              ["provenance", "source", "law", "target", "detail"],
              ccRows.map(function (r) { return [r.provenance, r.source, r.law, r.target, r.detail]; }),
              "cc-status"
            );
          } else {
            exportJson("pf34-image-crop-cls-alt.json", { lab: lab, max_waste_pct: state.ccWasteMax, rows: ccRows }, "cc-status");
          }
        } else if (lab === "svg-runbooks") {
          var scripts = getFilteredScripts();
          var findings = buildBudgetFindingsRows();
          if (fmt === "csv") {
            exportCsv(
              "pf34-svg-budget-and-clis.csv",
              ["record_type", "name_or_law", "category_or_source", "metric", "detail_or_command"],
              scripts.map(function (s) {
                return ["SCRIPT", s.name, s.category, s.lines + "L/" + s.flag_count + "f", s.command];
              }).concat(findings.map(function (f) {
                return [f.provenance, f.law, f.source, f.target, f.detail];
              })),
              "sb-status"
            );
          } else {
            exportJson("pf34-svg-budget-and-clis.json", { lab: lab, scripts: scripts, findings: findings }, "sb-status");
          }
        }
      });
    });
  }

  /* ---------------- Wire Controls ---------------- */
  function bindChipGroup(attr, onPick) {
    var btns = Array.prototype.slice.call(document.querySelectorAll("[" + attr + "]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attr);
        btns.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onPick(val);
      });
    });
  }

  function initControls() {
    var pfHero = byId("pf-hero-max");
    if (pfHero) {
      pfHero.addEventListener("input", function () {
        state.pfHeroMaxKb = Number(pfHero.value);
        byId("pf-hero-val").textContent = String(state.pfHeroMaxKb);
        renderPreloadFonts();
      });
    }
    var pfFont = byId("pf-font-max");
    if (pfFont) {
      pfFont.addEventListener("input", function () {
        state.pfFontMaxKb = Number(pfFont.value);
        byId("pf-font-val").textContent = String(state.pfFontMaxKb);
        renderPreloadFonts();
      });
    }
    var pfSearch = byId("pf-search");
    if (pfSearch) {
      pfSearch.addEventListener("input", function () {
        state.pfSearch = pfSearch.value;
        renderPreloadFonts();
      });
    }
    bindChipGroup("data-pf-filter", function (v) { state.pfFilter = v; renderPreloadFonts(); });

    var vvSearch = byId("vv-search");
    if (vvSearch) {
      vvSearch.addEventListener("input", function () {
        state.vvSearch = vvSearch.value;
        renderVideoVtt();
      });
    }
    bindChipGroup("data-vv-filter", function (v) { state.vvFilter = v; renderVideoVtt(); });

    var ccWaste = byId("cc-waste-max");
    if (ccWaste) {
      ccWaste.addEventListener("input", function () {
        state.ccWasteMax = Number(ccWaste.value);
        byId("cc-waste-val").textContent = String(state.ccWasteMax);
        renderCropCls();
      });
    }
    var ccSearch = byId("cc-search");
    if (ccSearch) {
      ccSearch.addEventListener("input", function () {
        state.ccSearch = ccSearch.value;
        renderCropCls();
      });
    }
    bindChipGroup("data-cc-filter", function (v) { state.ccFilter = v; renderCropCls(); });

    var cliSearch = byId("cli-search");
    if (cliSearch) {
      cliSearch.addEventListener("input", function () {
        state.cliSearch = cliSearch.value;
        renderSvgRunbooks();
      });
    }
    bindChipGroup("data-cli-filter", function (v) { state.cliFilter = v; renderSvgRunbooks(); });
  }

  /* ---------------- Boot ---------------- */
  initTabs();
  initControls();
  initExports();
  renderPreloadFonts();
  renderVideoVtt();
  renderCropCls();
  renderSvgRunbooks();
  renderPrintBrief();
})();
