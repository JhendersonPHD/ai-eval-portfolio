/* responsive-srcset-fieldset-lab.js — PF-42 / W89-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.RESPONSIVE_SRCSET_FIELDSET_DATA;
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
    activeTab: "srcset-webp",
    swFilter: "all",
    swSearch: "",
    swViewport: 760,
    oaFilter: "all",
    oaSearch: "",
    oaMargin: 60,
    sfFilter: "all",
    sfSearch: "",
    sfAdvCap: 90,
    rwFilter: "all",
    rwSearch: "",
    rwWeightCap: 2500
  };

  var exportRows = {
    "srcset-webp": [],
    "og-aspect-lock": [],
    "skip-fieldset": [],
    "reports-weight-deck": []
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
    var t = String(s || "")
      .replace(/\.html$/, "")
      .replace(/\.py$/, "")
      .replace(/^site\//, "");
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
    var card = el("div", "rsf-kpi");
    card.appendChild(el("span", "rsf-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "rsf-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, ariaLabel) {
    return svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-label": ariaLabel
    });
  }

  function bindChipGroup(attrName, stateKey, onChange) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state[stateKey] = btn.getAttribute(attrName);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        onChange();
      });
    });
  }

  function pickCandidateWidth(vw, dpr) {
    var slotPx = vw <= 600 ? vw : (vw <= 1024 ? 760 : 1120);
    var target = slotPx * dpr;
    var cands = DATA.srcset_webp.candidates;
    for (var i = 0; i < cands.length; i += 1) {
      if (cands[i].w >= target) {
        return cands[i];
      }
    }
    return cands[cands.length - 1];
  }

  /* ================= VIEW 01: srcset (W166) & <picture> WebP (W167) ================= */
  function renderSrcsetWebp() {
    var sw = DATA.srcset_webp;
    var q = state.swSearch.trim().toLowerCase();
    var filtered = sw.scenarios.filter(function (s) {
      if (state.swFilter === "W166" && s.tool !== "W166") return false;
      if (state.swFilter === "W167" && s.tool !== "W167") return false;
      if (state.swFilter === "error" && s.errors === 0) return false;
      if (q && (s.tool + " " + s.file + " " + s.pattern + " " + s.laws.join(" ") + " " + s.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var cand1x = pickCandidateWidth(state.swViewport, 1);
    var cand2x = pickCandidateWidth(state.swViewport, 2);
    var savePct = Math.round(((cand1x.png_kb - cand1x.avif_kb) / cand1x.png_kb) * 100);

    var badge = document.getElementById("sw-status-badge");
    if (badge) {
      badge.textContent = "VW " + state.swViewport + "px -> 1x:" + cand1x.w + "w / 2x:" + cand2x.w + "w";
    }

    var kpis = document.getElementById("sw-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(cand1x.w + "w / " + cand2x.w + "w", "Selected 1x / 2x candidate", "rsf-kpi-val--cy"));
    kpis.appendChild(makeKpi(cand1x.avif_kb + " KB (-" + savePct + "%)", "AVIF vs " + cand1x.png_kb + " KB PNG", "rsf-kpi-val--ok"));
    kpis.appendChild(makeKpi(sw.w166_synth.errors + " err / " + sw.w166_synth.advisories + " adv", "W166 srcset CLI (7 imgs)", "rsf-kpi-val--am"));
    kpis.appendChild(makeKpi(sw.w167_synth.errors + " err / " + sw.w167_synth.advisories + " adv", "W167 <picture> CLI (6 pics)", "rsf-kpi-val--pu"));

    // SVG 1: srcset candidate picker
    var slot1 = document.getElementById("sw-srcset-svg");
    clearNode(slot1);
    var w = 560;
    var h = 270;
    var svg1 = makeSvgRoot(w, h, "Responsive srcset candidate selection across 400w, 800w, 1200w and 1600w at 1x and 2x DPR");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 84;
    var plotW = 420;
    var top = 34;
    var rowH = 48;
    var slotPx = state.swViewport <= 600 ? state.swViewport : (state.swViewport <= 1024 ? 760 : 1120);

    [400, 800, 1200, 1600].forEach(function (tick) {
      var tx = left + (tick / 1600) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: top - 10, x2: tx, y2: top + 4 * rowH - 8, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h - 10, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, tick + "w"));
    });

    sw.candidates.forEach(function (c, idx) {
      var y = top + idx * rowH;
      var is1x = c.w === cand1x.w;
      var is2x = c.w === cand2x.w;
      var barW = (c.w / 1600) * plotW;
      var fillCol = is1x && is2x ? COLORS.em : (is1x ? COLORS.cy : (is2x ? COLORS.pu : COLORS.grid));
      svg1.appendChild(svgEl("text", { x: left - 10, y: y + 20, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "monospace" }, c.w + "w"));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 6, width: plotW, height: 22, rx: 5, fill: COLORS.panel }));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 6, width: barW, height: 22, rx: 5, fill: fillCol }));
      var tag = (is1x ? "1x PICK " : "") + (is2x ? "2x PICK " : "") + c.webp_kb + "KB WebP";
      svg1.appendChild(svgEl("text", { x: left + 8, y: y + 21, fill: is1x || is2x ? COLORS.bg : COLORS.fg2, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, tag));
    });

    var x1 = left + (Math.min(slotPx, 1600) / 1600) * plotW;
    svg1.appendChild(svgEl("line", { x1: x1, y1: top - 14, x2: x1, y2: top + 4 * rowH - 6, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(x1 + 4, w - 110), y: 18, fill: COLORS.am, "font-size": 10, "font-family": "monospace" }, "slot=" + slotPx + "px"));
    slot1.appendChild(svg1);

    // SVG 2: AVIF vs WebP vs PNG transfer + W166/W167 findings
    var slot2 = document.getElementById("sw-picture-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Picture format transfer savings for AVIF, WebP and PNG alongside W166 and W167 finding totals");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars2 = [
      { label: "AVIF (" + cand1x.w + "w)", val: cand1x.avif_kb, max: cand1x.png_kb, unit: " KB", col: COLORS.em },
      { label: "WebP (" + cand1x.w + "w)", val: cand1x.webp_kb, max: cand1x.png_kb, unit: " KB", col: COLORS.cy },
      { label: "PNG fallback (" + cand1x.w + "w)", val: cand1x.png_kb, max: cand1x.png_kb, unit: " KB", col: COLORS.am },
      { label: "W166 srcset errors", val: sw.w166_synth.errors, max: 10, unit: " err", col: COLORS.rd },
      { label: "W166 srcset advisories", val: sw.w166_synth.advisories, max: 10, unit: " adv", col: COLORS.pu },
      { label: "W167 <picture> errors", val: sw.w167_synth.errors, max: 10, unit: " err", col: COLORS.rd },
      { label: "W167 <picture> advisories", val: sw.w167_synth.advisories, max: 10, unit: " adv", col: COLORS.pu }
    ];

    bars2.forEach(function (item, idx) {
      var y = 22 + idx * 34;
      svg2.appendChild(svgEl("text", { x: 16, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 2, width: 266, height: 16, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(8, (item.val / Math.max(item.max, 1)) * 266);
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 2, width: bw, height: 16, rx: 4, fill: item.col }));
      svg2.appendChild(svgEl("text", { x: 478, y: y + 14, fill: item.col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, item.val + item.unit));
    });
    slot2.appendChild(svg2);

    // Table
    var tbody = document.getElementById("sw-tbody");
    clearNode(tbody);
    exportRows["srcset-webp"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "rsf-empty", "No W166/W167 scenarios match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
      return;
    }
    filtered.forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", "rsf-mono", s.tool));
      var tdF = el("td");
      tdF.appendChild(el("code", "", s.file));
      tr.appendChild(tdF);
      tr.appendChild(el("td", "", s.pattern));
      tr.appendChild(el("td", "rsf-mono", s.laws.join(", ")));
      tr.appendChild(el("td", "rsf-mono", s.errors + " / " + s.advisories));
      var cls = s.status === "clean" ? "rsf-tone-ok" : (s.status === "error" ? "rsf-tone-err" : "rsf-tone-warn");
      tr.appendChild(el("td", cls, s.status.toUpperCase()));
      tbody.appendChild(tr);

      exportRows["srcset-webp"].push({
        tool: s.tool,
        fixture: s.file,
        pattern: s.pattern,
        laws: s.laws.join("; "),
        errors: s.errors,
        advisories: s.advisories,
        verdict: s.status
      });
    });
  }

  /* ================= VIEW 02: OG Safe-Margin (W164) & Aspect Lock (W165) ================= */
  function evalCardAtMargin(card, margin) {
    var breached = false;
    card.elements.forEach(function (box) {
      if (box.role === "title" || box.role === "logo") {
        if (box.x < margin || box.y < margin || (box.x + box.w) > (card.width - margin) || (box.y + box.h) > (card.height - margin)) {
          breached = true;
        }
      }
    });
    return breached;
  }

  function renderOgAspectLock() {
    var oa = DATA.og_aspect;
    var margin = state.oaMargin;
    var q = state.oaSearch.trim().toLowerCase();

    var filtered = oa.cards.filter(function (c) {
      var sqSafe = c.advisory_codes.indexOf("A1") === -1;
      if (state.oaFilter === "clean" && c.errors > 0) return false;
      if (state.oaFilter === "error" && c.errors === 0) return false;
      if (state.oaFilter === "square" && !sqSafe) return false;
      if (q && (c.name + " " + c.error_codes.join(" ") + " " + c.details.join(" ")).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var e5Count = oa.cards.filter(function (c) { return evalCardAtMargin(c, margin); }).length;
    var badge = document.getElementById("oa-status-badge");
    if (badge) {
      badge.textContent = "SAFE MARGIN: " + margin + "px (" + e5Count + "/6 breach E5)";
    }

    var kpis = document.getElementById("oa-kpis");
    clearNode(kpis);
    var w165 = oa.w165_live;
    kpis.appendChild(makeKpi(w165.protected + " / " + w165.media_total, "Live site/ media locked (W165)", "rsf-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(w165.errors) + " E1", "videos.html:106 unprotected", "rsf-kpi-val--rd"));
    kpis.appendChild(makeKpi(w165.a1_redundant + " A1 / " + w165.a2_pins_without_auto + " A2", "CSS aspect-ratio advisories", "rsf-kpi-val--am"));
    kpis.appendChild(makeKpi((6 - e5Count) + " / 6 safe", "OG cards inside " + margin + "px rect", e5Count <= 2 ? "rsf-kpi-val--cy" : "rsf-kpi-val--am"));

    // SVG 1: 1200x630 interactive crop geometry canvas
    var slot1 = document.getElementById("oa-crop-svg");
    clearNode(slot1);
    var w = 560;
    var h = 294;
    var svg1 = makeSvgRoot(w, h, "1200 by 630 Open Graph safe-margin crop simulator showing X 2:1, Square 1:1, interactive safe rect, and card bounding boxes");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var scale = 0.42;
    var ox = 28;
    var oy = 14;
    var cw = Math.round(1200 * scale);
    var ch = Math.round(630 * scale);

    // Full 1200x630 canvas
    svg1.appendChild(svgEl("rect", { x: ox, y: oy, width: cw, height: ch, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1.5 }));
    // X 2:1 crop (15px top/bottom)
    var xCropY = oy + Math.round(15 * scale);
    var xCropH = Math.round(600 * scale);
    svg1.appendChild(svgEl("rect", { x: ox, y: xCropY, width: cw, height: xCropH, fill: "none", stroke: COLORS.am, "stroke-width": 1, "stroke-dasharray": "5,3" }));
    // Square 1:1 center crop (630x630)
    var sqX = ox + Math.round(285 * scale);
    var sqW = Math.round(630 * scale);
    svg1.appendChild(svgEl("rect", { x: sqX, y: oy, width: sqW, height: ch, fill: "none", stroke: COLORS.pu, "stroke-width": 1, "stroke-dasharray": "3,3" }));
    // Interactive Safe Margin rect
    var smX = ox + Math.round(margin * scale);
    var smY = oy + Math.round(margin * scale);
    var smW = Math.round((1200 - margin * 2) * scale);
    var smH = Math.round((630 - margin * 2) * scale);
    svg1.appendChild(svgEl("rect", { x: smX, y: smY, width: smW, height: smH, fill: "rgba(62,224,168,0.06)", stroke: COLORS.em, "stroke-width": 1.8 }));

    // Draw first filtered card (default PF-42) bounding boxes
    var activeCard = filtered.length ? filtered[0] : oa.cards[0];
    var breachedActive = evalCardAtMargin(activeCard, margin);
    activeCard.elements.forEach(function (box) {
      var bx = ox + Math.round(box.x * scale);
      var by = oy + Math.round(box.y * scale);
      var bw = Math.round(box.w * scale);
      var bh = Math.round(box.h * scale);
      var col = box.role === "title" ? COLORS.cy : (box.role === "logo" ? COLORS.em : COLORS.fg3);
      if (breachedActive && (box.role === "title" || box.role === "logo")) {
        col = COLORS.rd;
      }
      svg1.appendChild(svgEl("rect", { x: bx, y: by, width: bw, height: bh, rx: 4, fill: COLORS.panel2, stroke: col, "stroke-width": 1.6 }));
      svg1.appendChild(svgEl("text", { x: bx + 6, y: by + 14, fill: col, "font-size": 9.5, "font-weight": "700", "font-family": "monospace" }, box.role.toUpperCase() + " (" + box.w + "x" + box.h + ")"));
    });

    svg1.appendChild(svgEl("text", { x: ox + 6, y: oy + ch + 13, fill: COLORS.em, "font-size": 9.2, "font-family": "monospace" }, "SAFE " + margin + "px"));
    svg1.appendChild(svgEl("text", { x: ox + 100, y: oy + ch + 13, fill: COLORS.am, "font-size": 9.2, "font-family": "monospace" }, "X 2:1 (-15px)"));
    svg1.appendChild(svgEl("text", { x: ox + 205, y: oy + ch + 13, fill: COLORS.pu, "font-size": 9.2, "font-family": "monospace" }, "1:1 SQUARE"));
    svg1.appendChild(svgEl("text", { x: ox + 305, y: oy + ch + 13, fill: COLORS.fg2, "font-size": 9.2, "font-family": "monospace" }, "Card: " + shortLabel(activeCard.name, 22)));
    slot1.appendChild(svg1);

    // SVG 2: Live W165 Media Aspect-Ratio Lock Breakdown
    var slot2 = document.getElementById("oa-lock-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Live W165 media aspect-ratio lock census across 165 media elements in site");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars = [
      { label: "Total media audited", val: w165.media_total, max: 170, col: COLORS.fg2 },
      { label: "Protected (attr pair valid)", val: w165.protected, max: 170, col: COLORS.em },
      { label: "<img> elements", val: w165.img_total, max: 170, col: COLORS.cy },
      { label: "<video> elements", val: w165.video_total, max: 170, col: COLORS.pu },
      { label: "A1 redundant CSS ratio", val: w165.a1_redundant, max: 170, col: COLORS.am },
      { label: "A2 CSS ratio omits auto", val: w165.a2_pins_without_auto, max: 170, col: COLORS.am },
      { label: "E1 unprotected (videos.html)", val: w165.unprotected, max: 10, col: COLORS.rd }
    ];
    bars.forEach(function (item, idx) {
      var y = 22 + idx * 37;
      svg2.appendChild(svgEl("text", { x: 16, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg2.appendChild(svgEl("rect", { x: 215, y: y + 2, width: 270, height: 16, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(item.val === 0 ? 4 : 10, (item.val / item.max) * 270);
      svg2.appendChild(svgEl("rect", { x: 215, y: y + 2, width: bw, height: 16, rx: 4, fill: item.col }));
      svg2.appendChild(svgEl("text", { x: 495, y: y + 14, fill: item.col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, String(item.val)));
    });
    slot2.appendChild(svg2);

    // Table
    var tbody = document.getElementById("oa-tbody");
    clearNode(tbody);
    exportRows["og-aspect-lock"] = [];
    filtered.forEach(function (c) {
      var br = evalCardAtMargin(c, margin);
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", c.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "rsf-mono", c.width + "x" + c.height));
      tr.appendChild(el("td", "rsf-mono", c.errors + " / " + c.advisories));
      var codes = c.error_codes.concat(c.advisory_codes);
      tr.appendChild(el("td", "rsf-mono", codes.length ? codes.join(", ") : "CLEAN"));
      tr.appendChild(el("td", br ? "rsf-tone-err" : "rsf-tone-ok", br ? "BREACH @" + margin + "px" : "SAFE @" + margin + "px"));
      tr.appendChild(el("td", "", c.details.length ? c.details[0] : "All title/logo boxes inside 60px safe rect and 1:1 square crop."));
      tbody.appendChild(tr);

      exportRows["og-aspect-lock"].push({
        item: c.name,
        canvas: c.width + "x" + c.height,
        errors: c.errors,
        advisories: c.advisories,
        laws: codes.join("; "),
        status_at_margin: br ? "BREACH" : "SAFE"
      });
    });

    // Always append live W165 E1 finding row
    w165.error_items.forEach(function (err) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", err.file + ":" + err.line));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "rsf-mono", "<" + err.tag + "> live"));
      tr.appendChild(el("td", "rsf-mono", "1 / 0"));
      tr.appendChild(el("td", "rsf-mono", err.code));
      tr.appendChild(el("td", "rsf-tone-err", "LIVE E1 ERROR"));
      tr.appendChild(el("td", "", err.detail));
      tbody.appendChild(tr);

      exportRows["og-aspect-lock"].push({
        item: err.file + ":" + err.line,
        canvas: "<" + err.tag + ">",
        errors: 1,
        advisories: 0,
        laws: err.code,
        status_at_margin: "LIVE_E1"
      });
    });
  }

  /* ================= VIEW 03: Skip-Link (W311) & Fieldset/Legend (W314) ================= */
  function renderSkipFieldset() {
    var sf = DATA.skip_fieldset;
    var w311 = sf.w311_live;
    var w314 = sf.w314_live;
    var q = state.sfSearch.trim().toLowerCase();

    var totalAdv = w311.advisories + w314.advisories;
    var overCap = totalAdv > state.sfAdvCap;
    var badge = document.getElementById("sf-status-badge");
    if (badge) {
      badge.textContent = "8 LIVE L7 | CAP: " + state.sfAdvCap + (overCap ? " (OVER)" : " (OK)");
    }

    var kpis = document.getElementById("sf-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(w311.claims + " claims / 0 err", "W311 live skip links (125p)", "rsf-kpi-val--ok"));
    kpis.appendChild(makeKpi(w311.k5_count + " K5 / " + w311.k7_count + " K7", "Safari focus + client-kit dual", "rsf-kpi-val--am"));
    kpis.appendChild(makeKpi(w314.named_fieldsets + " / " + w314.fieldsets, "Named fieldsets (110 ctrls)", "rsf-kpi-val--cy"));
    kpis.appendChild(makeKpi(w314.orphan_legends + " live L7", "Orphan <legend> in <div>", "rsf-kpi-val--rd"));

    // SVG 1: W311 Skip-link contract breakdown
    var slot1 = document.getElementById("sf-skip-svg");
    clearNode(slot1);
    var w = 560;
    var h = 270;
    var svg1 = makeSvgRoot(w, h, "Live W311 skip-link contract census showing zero errors across K1 through K9 and 89 K5 advisories");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var sBars = [
      { label: "Pages audited (site/)", val: w311.pages, max: 130, col: COLORS.fg2 },
      { label: "Pages with <main>", val: w311.main_pages, max: 130, col: COLORS.cy },
      { label: "Skip-link claims found", val: w311.claims, max: 130, col: COLORS.em },
      { label: "First-focusable OK", val: w311.first_focusable_ok, max: 130, col: COLORS.em },
      { label: "K5 missing tabindex=-1", val: w311.k5_count, max: 130, col: COLORS.am },
      { label: "K7 dual-target (client-kit)", val: w311.k7_count, max: 10, col: COLORS.pu },
      { label: "K1-K4/K6/K8/K9 errors", val: w311.errors, max: 10, col: COLORS.em }
    ];
    sBars.forEach(function (item, idx) {
      var y = 20 + idx * 34;
      svg1.appendChild(svgEl("text", { x: 16, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg1.appendChild(svgEl("rect", { x: 215, y: y + 2, width: 270, height: 15, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(item.val === 0 ? 4 : 10, (item.val / item.max) * 270);
      svg1.appendChild(svgEl("rect", { x: 215, y: y + 2, width: bw, height: 15, rx: 4, fill: item.col }));
      svg1.appendChild(svgEl("text", { x: 495, y: y + 14, fill: item.col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, String(item.val)));
    });
    slot1.appendChild(svg1);

    // SVG 2: W314 Fieldset pairing & live L7 orphan legends
    var slot2 = document.getElementById("sf-fieldset-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Live W314 fieldset and legend pairing audit showing 35 named fieldsets and 8 live L7 orphan legends");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var h3Count = w314.findings.filter(function (f) { return f.page === "h3-seam-lipsync-explorer.html"; }).length;
    var ossCount = w314.findings.filter(function (f) { return f.page === "oss-tools-hub.html"; }).length;
    var fBars = [
      { label: "Form controls in fieldsets", val: w314.controls, max: 120, col: COLORS.cy },
      { label: "Legend-named <fieldset>", val: w314.named_fieldsets, max: 40, col: COLORS.em },
      { label: "Files with form groups", val: w314.files_with_groups, max: 40, col: COLORS.pu },
      { label: "L1-L6 structural errors", val: w314.errors, max: 10, col: COLORS.em },
      { label: "L7 h3-seam-lipsync (L79-86)", val: h3Count, max: 10, col: COLORS.rd },
      { label: "L7 oss-tools-hub (L1208-15)", val: ossCount, max: 10, col: COLORS.rd },
      { label: "Total L7 orphan legends", val: w314.orphan_legends, max: 10, col: COLORS.am }
    ];
    fBars.forEach(function (item, idx) {
      var y = 20 + idx * 34;
      svg2.appendChild(svgEl("text", { x: 16, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, item.label));
      svg2.appendChild(svgEl("rect", { x: 220, y: y + 2, width: 265, height: 15, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(item.val === 0 ? 4 : 10, (item.val / item.max) * 265);
      svg2.appendChild(svgEl("rect", { x: 220, y: y + 2, width: bw, height: 15, rx: 4, fill: item.col }));
      svg2.appendChild(svgEl("text", { x: 495, y: y + 14, fill: item.col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, String(item.val)));
    });
    slot2.appendChild(svg2);

    // Table 1: 8 Live L7 orphan legends
    var l7Body = document.getElementById("sf-l7-tbody");
    clearNode(l7Body);
    exportRows["skip-fieldset"] = [];
    var l7Rows = w314.findings.filter(function (f) {
      if (state.sfFilter !== "all" && state.sfFilter !== "L7") return false;
      if (q && (f.code + " " + f.page + " " + f.excerpt + " " + f.detail).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });
    if (!l7Rows.length) {
      var trE = el("tr");
      var tdE = el("td", "rsf-empty", "No W314 L7 orphan-legend rows match the active filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      l7Body.appendChild(trE);
    } else {
      l7Rows.forEach(function (f) {
        var tr = el("tr");
        tr.appendChild(el("td", "rsf-tone-warn", f.code));
        var tdP = el("td");
        tdP.appendChild(el("code", "", f.page));
        tr.appendChild(tdP);
        tr.appendChild(el("td", "rsf-mono", String(f.line)));
        tr.appendChild(el("td", "rsf-mono", f.excerpt));
        tr.appendChild(el("td", "", f.detail));
        tr.appendChild(el("td", "rsf-tone-warn", f.severity.toUpperCase()));
        l7Body.appendChild(tr);

        exportRows["skip-fieldset"].push({
          tool: "W314",
          code: f.code,
          page: f.page,
          line: f.line,
          value: f.excerpt,
          detail: f.detail,
          severity: f.severity
        });
      });
    }

    // Table 2: W311 K7 + K5 sample
    var skipBody = document.getElementById("sf-skip-tbody");
    clearNode(skipBody);
    var skipItems = w311.k7_findings.concat(w311.k5_sample).filter(function (f) {
      if (state.sfFilter === "L7") return false;
      if (state.sfFilter === "K7" && f.code !== "K7") return false;
      if (state.sfFilter === "K5" && f.code !== "K5") return false;
      if (q && (f.code + " " + f.page + " " + f.value + " " + f.detail).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });
    if (!skipItems.length) {
      var trS = el("tr");
      var tdS = el("td", "rsf-empty", "No W311 skip-link rows match the active filter.");
      tdS.setAttribute("colspan", "5");
      trS.appendChild(tdS);
      skipBody.appendChild(trS);
    } else {
      skipItems.forEach(function (f) {
        var tr = el("tr");
        tr.appendChild(el("td", f.code === "K7" ? "rsf-tone-info" : "rsf-tone-warn", f.code));
        var tdP = el("td");
        tdP.appendChild(el("code", "", f.page));
        tr.appendChild(tdP);
        tr.appendChild(el("td", "rsf-mono", f.value));
        tr.appendChild(el("td", "", f.detail));
        tr.appendChild(el("td", "rsf-tone-warn", f.severity));
        skipBody.appendChild(tr);

        exportRows["skip-fieldset"].push({
          tool: "W311",
          code: f.code,
          page: f.page,
          line: 0,
          value: f.value,
          detail: f.detail,
          severity: f.severity
        });
      });
    }
  }

  /* ================= VIEW 04: 4 Reports & 14-Script SVG/Asset Weight Deck ================= */
  function renderReportsWeightDeck() {
    var rd = DATA.reports_deck;
    var q = state.rwSearch.trim().toLowerCase();
    var capKb = state.rwWeightCap;

    var overWeight = rd.top_weight_pages.filter(function (p) { return p.asset_kb > capKb; }).length;
    var badge = document.getElementById("rw-status-badge");
    if (badge) {
      badge.textContent = "WEIGHT CAP: " + capKb + " KB (" + overWeight + "/10 over)";
    }

    var filteredScripts = DATA.scripts.filter(function (s) {
      if (state.rwFilter === "l3" && s.scope !== "l3-portfolio/scripts/") return false;
      if (state.rwFilter === "repo" && s.scope !== "scripts/") return false;
      if (state.rwFilter === "clean" && s.rc !== 0) return false;
      if (q && (s.name + " " + s.wave + " " + s.summary + " " + s.desc).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var kpis = document.getElementById("rw-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("132 / 132", "MIME magic bytes matched (0 err)", "rsf-kpi-val--ok"));
    kpis.appendChild(makeKpi("113 / 114", "CSS custom props used (1 U1)", "rsf-kpi-val--cy"));
    kpis.appendChild(makeKpi("83 / 88", "Single-H1 pages (3 E1, 2 E2)", "rsf-kpi-val--am"));
    kpis.appendChild(makeKpi("186 / 435", "0 filename err / 0 asset-ref err", "rsf-kpi-val--pu"));

    // SVG 1: Top-10 heaviest pages vs interactive KB cap
    var slot1 = document.getElementById("rw-weight-svg");
    clearNode(slot1);
    var w = 560;
    var h = 290;
    var svg1 = makeSvgRoot(w, h, "Top ten heaviest portfolio pages compared against interactive KB transfer ceiling");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 186;
    var plotW = 326;
    var maxKb = 15000;
    var top = 24;
    var rowH = 24;
    var capX = left + (capKb / maxKb) * plotW;

    [0, 5000, 10000, 15000].forEach(function (tick) {
      var tx = left + (tick / maxKb) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: top - 4, x2: tx, y2: top + 10 * rowH, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: h - 6, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, (tick / 1000) + " MB"));
    });

    rd.top_weight_pages.forEach(function (pg, idx) {
      var y = top + idx * rowH;
      var over = pg.asset_kb > capKb;
      var col = over ? COLORS.am : COLORS.em;
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.2, "text-anchor": "end", "font-family": "monospace" }, shortLabel(pg.page, 24)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 3, width: plotW, height: 13, rx: 3, fill: COLORS.panel }));
      var bw = Math.max(6, (Math.min(pg.asset_kb, maxKb) / maxKb) * plotW);
      svg1.appendChild(svgEl("rect", { x: left, y: y + 3, width: bw, height: 13, rx: 3, fill: col }));
      svg1.appendChild(svgEl("text", { x: left + Math.min(bw + 5, plotW - 58), y: y + 13, fill: COLORS.fg2, "font-size": 8.6, "font-family": "monospace" }, pg.asset_kb.toFixed(0) + " KB"));
    });

    svg1.appendChild(svgEl("line", { x1: capX, y1: top - 8, x2: capX, y2: top + 10 * rowH + 2, stroke: COLORS.rd, "stroke-width": 1.6, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX + 4, w - 66), y: 14, fill: COLORS.rd, "font-size": 9.5, "font-family": "monospace" }, "cap=" + capKb));
    slot1.appendChild(svg1);

    // SVG 2: All 14 CLI scripts LOC & exit status
    var slot2 = document.getElementById("rw-cli-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "All 14 wired read-only CLI auditors lines of code colored by live exit code");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var maxLoc = 1100;
    var rH2 = 18.2;
    DATA.scripts.forEach(function (s, idx) {
      var y = 16 + idx * rH2;
      var col = s.rc === 0 ? COLORS.em : (s.rc === 1 ? COLORS.am : COLORS.rd);
      svg2.appendChild(svgEl("text", { x: 196, y: y + 11, fill: COLORS.fg2, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(s.name, 26)));
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 2, width: 280, height: 11, rx: 3, fill: COLORS.panel }));
      var bw = Math.max(8, (s.lines / maxLoc) * 280);
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 2, width: bw, height: 11, rx: 3, fill: col }));
      svg2.appendChild(svgEl("text", { x: 492, y: y + 11, fill: col, "font-size": 8.8, "font-family": "monospace" }, s.lines + "L rc=" + s.rc));
    });
    slot2.appendChild(svg2);

    // CLI Runbook Cards
    var grid = document.getElementById("rw-cli-grid");
    clearNode(grid);
    filteredScripts.forEach(function (s) {
      var card = el("article", "rsf-cli-card");
      var topRow = el("div", "rsf-cli-top");
      topRow.appendChild(el("span", "rsf-cli-name", s.name));
      topRow.appendChild(el("span", "rsf-cli-meta", s.wave + " \u00b7 " + s.lines + "L"));
      card.appendChild(topRow);
      card.appendChild(el("p", "rsf-cli-desc", s.desc));
      card.appendChild(el("pre", "rsf-cli-cmd", s.cmd));
      var btn = el("button", "rsf-cli-copy", "Copy read-only command");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(s.cmd).then(function () {
            btn.textContent = "Copied!";
            announce("rw-status", "Copied CLI command for " + s.name);
            window.setTimeout(function () {
              btn.textContent = "Copy read-only command";
            }, 1400);
          });
        } else {
          announce("rw-status", "CLI command: " + s.cmd);
        }
      });
      card.appendChild(btn);
      grid.appendChild(card);
    });

    // Reports table
    var repBody = document.getElementById("rw-reports-tbody");
    clearNode(repBody);
    rd.reports.forEach(function (r) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", "reports/" + r.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "rsf-mono", r.bytes + " B"));
      tr.appendChild(el("td", "rsf-mono", r.schema));
      tr.appendChild(el("td", "", r.scope));
      tr.appendChild(el("td", r.errors === 0 ? "rsf-tone-ok" : "rsf-tone-warn", r.errors + " / " + r.advisories));
      tr.appendChild(el("td", "", r.summary));
      repBody.appendChild(tr);
    });

    // Scripts table
    var scBody = document.getElementById("rw-scripts-tbody");
    clearNode(scBody);
    exportRows["reports-weight-deck"] = [];
    filteredScripts.forEach(function (s) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "rsf-mono", s.scope + " (" + s.wave + ")"));
      tr.appendChild(el("td", "rsf-mono", s.lines + " L / " + s.bytes + " B"));
      var rcCls = s.rc === 0 ? "rsf-tone-ok" : (s.rc === 1 ? "rsf-tone-warn" : "rsf-tone-err");
      tr.appendChild(el("td", rcCls, String(s.rc)));
      tr.appendChild(el("td", "", s.summary));
      scBody.appendChild(tr);

      exportRows["reports-weight-deck"].push({
        script: s.name,
        scope: s.scope,
        wave: s.wave,
        lines: s.lines,
        bytes: s.bytes,
        rc: s.rc,
        summary: s.summary
      });
    });
  }

  /* ================= Tabs & Export Wiring ================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (t) {
      var isSel = t.getAttribute("data-tab") === tabId;
      t.setAttribute("aria-selected", isSel ? "true" : "false");
      t.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = t.getAttribute("aria-controls");
      var panel = document.getElementById(panelId);
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && focusTab) {
        t.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = -1;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = tabs.length - 1;
        }
        if (nextIdx !== -1) {
          ev.preventDefault();
          activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
        }
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "srcset-webp": "sw-status",
      "og-aspect-lock": "oa-status",
      "skip-fieldset": "sf-status",
      "reports-weight-deck": "rw-status"
    };
    Array.prototype.slice.call(document.querySelectorAll("[data-export]")).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab] || "sw-status";
        if (fmt === "json") {
          downloadBlob("pf42-" + lab + ".json", JSON.stringify({ feature_id: "PF-42", lab: lab, rows: rows }, null, 2), "application/json");
          announce(statusId, "Exported " + rows.length + " rows as JSON.");
        } else {
          if (!rows.length) {
            announce(statusId, "No rows available for CSV export.");
            return;
          }
          var keys = Object.keys(rows[0]);
          var lines = [keys.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(keys.map(function (k) { return safeCsvCell(r[k]); }).join(","));
          });
          downloadBlob("pf42-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
        }
      });
    });
  }

  function wireControls() {
    bindChipGroup("data-sw-filter", "swFilter", renderSrcsetWebp);
    bindChipGroup("data-oa-filter", "oaFilter", renderOgAspectLock);
    bindChipGroup("data-sf-filter", "sfFilter", renderSkipFieldset);
    bindChipGroup("data-rw-filter", "rwFilter", renderReportsWeightDeck);

    var swSearch = document.getElementById("sw-search");
    if (swSearch) {
      swSearch.addEventListener("input", function () {
        state.swSearch = swSearch.value;
        renderSrcsetWebp();
      });
    }
    var swSlider = document.getElementById("sw-vw-slider");
    var swVal = document.getElementById("sw-vw-val");
    if (swSlider) {
      swSlider.addEventListener("input", function () {
        state.swViewport = Number(swSlider.value);
        if (swVal) swVal.textContent = state.swViewport + " px";
        renderSrcsetWebp();
      });
    }

    var oaSearch = document.getElementById("oa-search");
    if (oaSearch) {
      oaSearch.addEventListener("input", function () {
        state.oaSearch = oaSearch.value;
        renderOgAspectLock();
      });
    }
    var oaSlider = document.getElementById("oa-margin-slider");
    var oaVal = document.getElementById("oa-margin-val");
    if (oaSlider) {
      oaSlider.addEventListener("input", function () {
        state.oaMargin = Number(oaSlider.value);
        if (oaVal) oaVal.textContent = state.oaMargin + " px";
        renderOgAspectLock();
      });
    }

    var sfSearch = document.getElementById("sf-search");
    if (sfSearch) {
      sfSearch.addEventListener("input", function () {
        state.sfSearch = sfSearch.value;
        renderSkipFieldset();
      });
    }
    var sfSlider = document.getElementById("sf-adv-slider");
    var sfVal = document.getElementById("sf-adv-val");
    if (sfSlider) {
      sfSlider.addEventListener("input", function () {
        state.sfAdvCap = Number(sfSlider.value);
        if (sfVal) sfVal.textContent = state.sfAdvCap + " adv";
        renderSkipFieldset();
      });
    }

    var rwSearch = document.getElementById("rw-search");
    if (rwSearch) {
      rwSearch.addEventListener("input", function () {
        state.rwSearch = rwSearch.value;
        renderReportsWeightDeck();
      });
    }
    var rwSlider = document.getElementById("rw-weight-slider");
    var rwVal = document.getElementById("rw-weight-val");
    if (rwSlider) {
      rwSlider.addEventListener("input", function () {
        state.rwWeightCap = Number(rwSlider.value);
        if (rwVal) rwVal.textContent = state.rwWeightCap.toLocaleString() + " KB";
        renderReportsWeightDeck();
      });
    }
  }

  wireTabs();
  wireExports();
  wireControls();
  renderSrcsetWebp();
  renderOgAspectLock();
  renderSkipFieldset();
  renderReportsWeightDeck();
})();
