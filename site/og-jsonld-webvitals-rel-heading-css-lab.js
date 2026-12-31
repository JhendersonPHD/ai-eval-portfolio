/* og-jsonld-webvitals-rel-heading-css-lab.js -- PF-58 / W121-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.OG_JSONLD_WEBVITALS_REL_HEADING_CSS_DATA;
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
    activeTab: "og-jsonld-parity-lab",
    ogFilter: "all",
    ogSearch: "",
    ogDurProbe: 30,
    wvFilter: "all",
    wvSearch: "",
    wvTotalCap: 300,
    rhFilter: "all",
    rhSearch: "",
    rhBlankCap: 8,
    cvFilter: "all",
    cvSearch: "",
    cvCrossCap: 30
  };

  var exportRows = {
    "og-jsonld-parity-lab": [],
    "webvitals-budget-lab": [],
    "ext-rel-heading-jump-lab": [],
    "css-var-usage-graph-lab": []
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
    var card = el("div", "ovc-kpi");
    card.appendChild(el("span", "ovc-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "ovc-kpi-label", label));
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
      var card = el("article", "ovc-cli-card");
      var top = el("div", "ovc-cli-top");
      top.appendChild(el("span", "ovc-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "ovc-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "ovc-cli-prov", cli.provenance));
      card.appendChild(el("p", "ovc-cli-role", cli.role));
      card.appendChild(el("pre", "ovc-cli-cmd", cli.cmd));
      var btn = el("button", "ovc-copy-btn", "Copy CLI");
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
    var td = el("td", "ovc-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: OpenGraph <-> VideoObject/JSON-LD Cross-Namespace Parity (W330)
     ========================================================================= */
  function renderView01() {
    var og = DATA.og_parity;
    var c = og.census;
    var dur = state.ogDurProbe;
    var inBand = dur >= 12 && dur <= 97;

    var outVal = document.getElementById("og-dur-probe-val");
    if (outVal) {
      outVal.textContent = dur + "s (" + (inBand ? "within 12s..97s" : "X3 conflict") + ")";
    }
    var badge = document.getElementById("og-status-badge");
    if (badge) {
      badge.textContent = "X3 PROBE: " + dur + "s " + (inBand ? "IN [12s, 97s] (PASS)" : "OUTSIDE [12s, 97s] (X3 FIRE)");
      badge.className = "ovc-badge " + (inBand ? "ovc-badge-cy" : "ovc-badge-warn");
    }

    var kpis = document.getElementById("og-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi(c.public_pages + " pub / " + c.draft_pages + " dr", "W330 sitemap-scoped pages (0 unmapped)", "ovc-kpi-val-cy"));
      kpis.appendChild(makeKpi(c.x1_count + " X1 \u00b7 " + c.x2_count + " X2", "Blocking parity findings (24 total)", "ovc-kpi-val-rd"));
      kpis.appendChild(makeKpi(c.x4_count + " X4 \u00b7 0 X3", "Branded-card advisories / duration errs", "ovc-kpi-val-am"));
      kpis.appendChild(makeKpi("0 M1\u2013M4 Err", "OG/Twitter meta clean (" + c.og_unique_assets + " assets)", "ovc-kpi-val-ok"));
    }

    // SVG 1: W330 Cross-Namespace Census Bars
    var slot1 = document.getElementById("og-census-svg");
    if (slot1) {
      clearNode(slot1);
      var w1 = 560;
      var h1 = 278;
      var svg1 = makeSvgRoot(
        w1, h1, "svg-ovc-og-census",
        "W330 OpenGraph and VideoObject cross-namespace parity census across 133 public pages",
        "Horizontal bar chart showing 133 public pages, 25 og:video pages, 17 VideoObject pages with 99 nodes, 4 dual-layer pages, 3 X1 unpaired errors, 21 X2 missing schema errors, and 14 X4 poster advisories."
      );
      var bars = [
        { label: "Public sitemap pages", val: c.public_pages, color: COLORS.cy, tag: "133" },
        { label: "VideoObject nodes (17p)", val: c.video_nodes_public, color: COLORS.pu, tag: "99 nodes" },
        { label: "Pages with og:video", val: c.pages_with_og_video, color: COLORS.em, tag: "25p" },
        { label: "X2 video card no schema", val: c.x2_count, color: COLORS.rd, tag: "21 ERR" },
        { label: "X4 poster_stale advisory", val: c.x4_count, color: COLORS.am, tag: "14 ADV" },
        { label: "Pages with both layers", val: c.pages_with_both, color: COLORS.cy, tag: "4p" },
        { label: "X1 og_video_unpaired", val: c.x1_count, color: COLORS.rd, tag: "3 ERR" }
      ];
      var left1 = 178;
      var maxW1 = 304;
      var maxV1 = 140;
      bars.forEach(function (b, idx) {
        var y = 22 + idx * 35;
        var bw = Math.max(6, Math.round((b.val / maxV1) * maxW1));
        svg1.appendChild(svgEl("text", { x: left1 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, b.label));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 3, width: maxW1, height: 18, rx: 4, fill: COLORS.panel2 }));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 3, width: bw, height: 18, rx: 4, fill: b.color }));
        svg1.appendChild(svgEl("text", { x: left1 + bw + 8, y: y + 16, fill: COLORS.fg, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, b.tag));
      });
      slot1.appendChild(svg1);
    }

    // SVG 2: Interactive X3 Duration Band & Dual-Layer Page Audit
    var slot2 = document.getElementById("og-probe-svg");
    if (slot2) {
      clearNode(slot2);
      var w2 = 560;
      var h2 = 278;
      var svg2 = makeSvgRoot(
        w2, h2, "svg-ovc-og-probe",
        "W330 interactive X3 duration conflict probe and dual-layer page parity breakdown",
        "Top track maps synthetic og:video:duration seconds (" + dur + "s) against the [12s, 97s] VideoObject ISO-8601 duration envelope; bottom cards audit all 4 live dual-layer portfolio pages."
      );
      svg2.appendChild(svgEl("text", { x: 18, y: 24, fill: COLORS.fg, "font-size": 11.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "Synthetic X3 Probe: og:video:duration (" + dur + "s) vs VideoObject [12s..97s]"));
      var tx = 24;
      var tw = 512;
      var ty = 44;
      svg2.appendChild(svgEl("rect", { x: tx, y: ty, width: tw, height: 22, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
      var bx1 = tx + Math.round((12 / 120) * tw);
      var bx2 = tx + Math.round((97 / 120) * tw);
      svg2.appendChild(svgEl("rect", { x: bx1, y: ty + 2, width: bx2 - bx1, height: 18, rx: 4, fill: "rgba(62, 224, 168, 0.24)", stroke: COLORS.em }));
      og.duration_probe_nodes.forEach(function (n) {
        var nx = tx + Math.round((n.seconds / 120) * tw);
        svg2.appendChild(svgEl("line", { x1: nx, y1: ty - 2, x2: nx, y2: ty + 24, stroke: COLORS.cy, "stroke-width": 1.5, "stroke-dasharray": "3,2" }));
        svg2.appendChild(svgEl("text", { x: nx, y: ty + 38, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, n.iso));
      });
      var px = tx + Math.round((dur / 120) * tw);
      svg2.appendChild(svgEl("circle", { cx: px, cy: ty + 11, r: 7, fill: inBand ? COLORS.em : COLORS.rd, stroke: COLORS.bg, "stroke-width": 2 }));
      svg2.appendChild(svgEl("text", { x: 24, y: 102, fill: inBand ? COLORS.em : COLORS.rd, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, inBand ? "VERDICT: PASS — og:video:duration " + dur + "s inside [12s, 97s] schema band" : "VERDICT: X3 duration_conflict — " + dur + "s outside [12s, 97s] schema band"));

      svg2.appendChild(svgEl("text", { x: 18, y: 132, fill: COLORS.fg2, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "Live Dual-Layer Pages (Both og:video & VideoObject JSON-LD):"));
      og.both_pages.forEach(function (bp, i) {
        var rowY = 144 + i * 31;
        var ok = bp.status === "PAIRED";
        svg2.appendChild(svgEl("rect", { x: 18, y: rowY, width: 524, height: 25, rx: 6, fill: COLORS.panel2, stroke: ok ? COLORS.em : COLORS.rd, "stroke-opacity": 0.6 }));
        svg2.appendChild(svgEl("text", { x: 28, y: rowY + 16, fill: COLORS.fg, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, shortLabel(bp.page, 38)));
        svg2.appendChild(svgEl("text", { x: 356, y: rowY + 16, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace" }, bp.video_nodes + " node" + (bp.video_nodes === 1 ? "" : "s")));
        svg2.appendChild(svgEl("text", { x: 530, y: rowY + 16, fill: ok ? COLORS.em : COLORS.rd, "font-size": 10.5, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, bp.status));
      });
      slot2.appendChild(svg2);
    }

    // Table & Export
    var rows = [];
    og.laws.forEach(function (l) {
      rows.push({
        group: "laws",
        prov: l.provenance,
        target: l.code + " " + l.name,
        verdict: l.severity.toUpperCase(),
        tone: l.severity === "error" && l.live_hits > 0 ? "ovc-tone-err" : (l.severity === "advisory" ? "ovc-tone-warn" : "ovc-tone-info"),
        metric: l.live_hits + " hits",
        detail: l.detail
      });
    });
    og.both_pages.forEach(function (bp) {
      rows.push({
        group: "both",
        prov: "Live dual-layer (W330)",
        target: bp.page,
        verdict: bp.status,
        tone: bp.status === "PAIRED" ? "ovc-tone-ok" : "ovc-tone-err",
        metric: bp.declared_videos + " og / " + bp.video_nodes + " VO",
        detail: bp.detail
      });
    });
    og.x2_pages.forEach(function (pg) {
      rows.push({
        group: "x2",
        prov: "Live X2 finding (W330)",
        target: pg,
        verdict: "X2 MISSING SCHEMA",
        tone: "ovc-tone-err",
        metric: "1 og / 0 VO",
        detail: "Public page declares og:video but has 0 VideoObject JSON-LD nodes."
      });
    });
    og.x4_pages.forEach(function (pg) {
      rows.push({
        group: "x4",
        prov: "Live X4 advisory (W330)",
        target: pg,
        verdict: "X4 POSTER_STALE",
        tone: "ovc-tone-warn",
        metric: "advisory",
        detail: "Branded og:image card basename differs from VideoObject thumbnailUrl (rc-neutral without --strict)."
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.ogFilter !== "all" && r.group !== state.ogFilter) {
        return false;
      }
      return matchesQuery([r.prov, r.target, r.verdict, r.metric, r.detail], state.ogSearch);
    });

    exportRows["og-jsonld-parity-lab"] = filtered.map(function (r) {
      return {
        provenance: r.prov,
        law_or_page: r.target,
        verdict: r.verdict,
        hits_or_nodes: r.metric,
        detail: r.detail,
        synthetic_x3_probe_sec: dur
      };
    });

    var tbody = document.getElementById("og-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No W330 parity rows match the current filter/search.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.prov },
            { text: r.target, code: true },
            { text: r.verdict, cls: r.tone },
            { text: r.metric, cls: "ovc-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 02: Lighthouse budget.json & CWV Category Headroom (W331)
     ========================================================================= */
  function renderView02() {
    var wv = DATA.webvitals;
    var s = wv.summary;
    var cap = state.wvTotalCap;
    var shownOver = wv.pages.filter(function (p) {
      return p.total > cap;
    }).length;

    var outVal = document.getElementById("wv-total-cap-val");
    if (outVal) {
      outVal.textContent = cap + " KiB" + (cap === 300 ? " (LH default)" : (cap >= 1396 ? " (>= ratchet)" : ""));
    }
    var badge = document.getElementById("wv-status-badge");
    if (badge) {
      badge.textContent = "TOTAL CEILING: " + cap + " KiB (" + shownOver + "/20 SHOWN OVER)";
      badge.className = "ovc-badge " + (shownOver === 0 ? "ovc-badge-ok" : "ovc-badge-cy");
    }

    var kpis = document.getElementById("wv-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi(s.pages_pass_both + " / " + s.page_count, "Pass default 300 KiB total + 125 KiB JS", "ovc-kpi-val-ok"));
      kpis.appendChild(makeKpi(s.default_findings_total + " Hits", "53 script_over + 23 total_over (default)", "ovc-kpi-val-rd"));
      kpis.appendChild(makeKpi("1,396 KiB", "--ratchet +10% total budget.json cap", "ovc-kpi-val-cy"));
      kpis.appendChild(makeKpi("0 KiB Media/Font", "1 canonical link/page, 0 CDN assets", "ovc-kpi-val-am"));
    }

    // SVG 3: Top-12 Heaviest Eager Pages Stacked Bars vs Active Total Ceiling
    var slot1 = document.getElementById("wv-pages-svg");
    if (slot1) {
      clearNode(slot1);
      var w1 = 560;
      var h1 = 296;
      var svg1 = makeSvgRoot(
        w1, h1, "svg-ovc-wv-pages",
        "W331 top 12 heaviest portfolio pages stacked by eager document, CSS, JS, and image KiB against the active total budget line",
        "Stacked horizontal bar chart comparing the 12 heaviest pages from index.html (1,269 KiB) to adversarial-guardrail-rag-eval.html (332 KiB) against the " + cap + " KiB interactive total budget threshold."
      );
      var left1 = 172;
      var maxW1 = 316;
      var scaleMax = 1400;
      var top12 = wv.pages.slice(0, 12);

      // Legend
      var leg = [
        { label: "doc", color: COLORS.cy, x: 172 },
        { label: "css", color: COLORS.pu, x: 222 },
        { label: "js", color: COLORS.am, x: 272 },
        { label: "img", color: COLORS.em, x: 316 }
      ];
      leg.forEach(function (l) {
        svg1.appendChild(svgEl("rect", { x: l.x, y: 8, width: 10, height: 10, rx: 2, fill: l.color }));
        svg1.appendChild(svgEl("text", { x: l.x + 14, y: 17, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, l.label));
      });

      top12.forEach(function (p, i) {
        var y = 26 + i * 21;
        svg1.appendChild(svgEl("text", { x: left1 - 6, y: y + 12, fill: p.total > cap ? COLORS.rd : COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(p.page, 25)));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: maxW1, height: 13, rx: 3, fill: COLORS.panel2 }));
        var curX = left1;
        var segs = [
          { v: p.doc, c: COLORS.cy },
          { v: p.css, c: COLORS.pu },
          { v: p.js, c: COLORS.am },
          { v: p.img, c: COLORS.em }
        ];
        segs.forEach(function (sg) {
          if (sg.v > 0) {
            var sw = Math.max(2, Math.round((sg.v / scaleMax) * maxW1));
            svg1.appendChild(svgEl("rect", { x: curX, y: y + 2, width: sw, height: 13, fill: sg.c }));
            curX += sw;
          }
        });
        svg1.appendChild(svgEl("text", { x: curX + 6, y: y + 12, fill: p.total > cap ? COLORS.rd : COLORS.em, "font-size": 9.8, "font-weight": 700, "font-family": "ui-monospace, monospace" }, p.total + "K"));
      });

      var capX = left1 + Math.round((Math.min(cap, scaleMax) / scaleMax) * maxW1);
      svg1.appendChild(svgEl("line", { x1: capX, y1: 22, x2: capX, y2: 280, stroke: COLORS.rd, "stroke-width": 2, "stroke-dasharray": "4,3" }));
      svg1.appendChild(svgEl("text", { x: Math.min(capX + 4, 496), y: 291, fill: COLORS.rd, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "Cap " + cap + " KiB"));
      slot1.appendChild(svg1);
    }

    // SVG 4: Category Maxima vs +10% Ratchet budget.json Envelope
    var slot2 = document.getElementById("wv-maxima-svg");
    if (slot2) {
      clearNode(slot2);
      var w2 = 560;
      var h2 = 296;
      var svg2 = makeSvgRoot(
        w2, h2, "svg-ovc-wv-maxima",
        "W331 Lighthouse resourceSizes measured maxima versus +10% ratchet budget.json envelope",
        "Paired horizontal bar chart comparing live measured KiB maxima against +10% ratchet ceilings across document, stylesheet, script, image, media, font, other, and total categories."
      );
      var left2 = 104;
      var maxW2 = 340;
      var scale2 = 1450;
      wv.categories.forEach(function (cat, i) {
        var y = 20 + i * 33;
        var mw = cat.max_kb > 0 ? Math.max(4, Math.round((cat.max_kb / scale2) * maxW2)) : 0;
        var rw = cat.ratchet_kb > 0 ? Math.max(4, Math.round((cat.ratchet_kb / scale2) * maxW2)) : 0;
        svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, cat.resourceType));
        svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: maxW2, height: 19, rx: 4, fill: COLORS.panel2 }));
        if (rw > 0) {
          svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: rw, height: 19, rx: 4, fill: "rgba(58, 214, 242, 0.25)", stroke: COLORS.cy }));
        }
        if (mw > 0) {
          svg2.appendChild(svgEl("rect", { x: left2, y: y + 5, width: mw, height: 13, rx: 3, fill: cat.resourceType === "total" ? COLORS.am : COLORS.em }));
        }
        var labelTxt = cat.max_kb === 0 ? "0 / 0 KiB (clean)" : cat.max_kb + " -> " + cat.ratchet_kb + " KiB";
        svg2.appendChild(svgEl("text", { x: left2 + rw + 8, y: y + 15, fill: cat.max_kb === 0 ? COLORS.fg3 : COLORS.fg, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, labelTxt));
      });
      slot2.appendChild(svg2);
    }

    // Table & Export
    var rows = [];
    wv.pages.forEach(function (p) {
      var head = cap - p.total;
      var pass = head >= 0;
      rows.push({
        group: p.group,
        prov: p.group === "over" ? "Live heavy page (W331)" : "Live clean baseline (W331)",
        target: p.page,
        stack: "doc " + p.doc + " / css " + p.css + " / js " + p.js + " / img " + p.img,
        total: p.total + " KiB",
        headroom: (head >= 0 ? "+" : "") + head + " KiB (" + (pass ? "PASS" : "OVER") + ")",
        tone: pass ? "ovc-tone-ok" : "ovc-tone-err"
      });
    });
    wv.categories.forEach(function (cat) {
      rows.push({
        group: "categories",
        prov: "Live category max (W331)",
        target: "resourceType: " + cat.resourceType,
        stack: "ratchet +10%: " + cat.ratchet_kb + " KiB" + (cat.default_kb ? " (default " + cat.default_kb + ")" : ""),
        total: cat.max_kb + " KiB",
        headroom: cat.note,
        tone: cat.max_kb === 0 ? "ovc-tone-ok" : "ovc-tone-info"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.wvFilter !== "all" && r.group !== state.wvFilter) {
        return false;
      }
      return matchesQuery([r.prov, r.target, r.stack, r.total, r.headroom], state.wvSearch);
    });

    exportRows["webvitals-budget-lab"] = filtered.map(function (r) {
      return {
        provenance: r.prov,
        page_or_resource_type: r.target,
        stack_or_ratchet: r.stack,
        total_or_max_kib: r.total,
        headroom_vs_cap: r.headroom,
        active_total_cap_kib: cap
      };
    });

    var tbody = document.getElementById("wv-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No W331 budget rows match the current filter/search.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.prov },
            { text: r.target, code: true },
            { text: r.stack, cls: "ovc-mono" },
            { text: r.total, cls: "ovc-mono" },
            { text: r.headroom, cls: r.tone }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 03: External Link rel Hygiene (W337) & Heading-Jump Audit (W335)
     ========================================================================= */
  function renderView03() {
    var rh = DATA.rel_heading;
    var rs = rh.rel_summary;
    var hs = rh.heading_summary;
    var cap = state.rhBlankCap;
    var overCap = rh.top_blank_pages.filter(function (p) {
      return p.blank > cap;
    }).length;

    var outVal = document.getElementById("rh-blank-cap-val");
    if (outVal) {
      outVal.textContent = cap + " blank links/page (" + overCap + " over)";
    }
    var badge = document.getElementById("rh-status-badge");
    if (badge) {
      badge.textContent = "W335: " + hs.jumps + " JUMPS \u00b7 CAP " + cap + " (" + overCap + " OVER)";
      badge.className = "ovc-badge " + (overCap > 0 ? "ovc-badge-warn" : "ovc-badge-ok");
    }

    var kpis = document.getElementById("rh-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 E1\u2013E2 / " + rs.blank_links + " A1", "W337 clean across " + rs.anchors.toLocaleString() + " anchors", "ovc-kpi-val-ok"));
      kpis.appendChild(makeKpi(overCap + " / 12 Top Over", "Pages above " + cap + " blank-link cap", overCap > 0 ? "ovc-kpi-val-am" : "ovc-kpi-val-ok"));
      kpis.appendChild(makeKpi(hs.jumps + " Jumps (h1\u2192h3)", "W335 live skips across " + hs.files + " files", "ovc-kpi-val-rd"));
      kpis.appendChild(makeKpi(hs.no_h1_files + " no_h1 \u00b7 h6=0", "Census-deferred roots & unused h6", "ovc-kpi-val-pu"));
    }

    // SVG 5: Top Pages by target=_blank Referer-Leak Volume vs Cap
    var slot1 = document.getElementById("rh-blank-svg");
    if (slot1) {
      clearNode(slot1);
      var w1 = 560;
      var h1 = 290;
      var svg1 = makeSvgRoot(
        w1, h1, "svg-ovc-rh-blank",
        "W337 top 12 portfolio pages by target=_blank noopener_only count against interactive advisory cap",
        "Horizontal bar chart ranking proof-matrix.html (33), index.html (21), audit.html (12), and 9 other pages by target=_blank noopener_only advisory volume against a " + cap + " links/page cap."
      );
      var left1 = 196;
      var maxW1 = 296;
      var maxB = 36;
      rh.top_blank_pages.forEach(function (p, i) {
        var y = 16 + i * 22;
        var bw = Math.max(4, Math.round((p.blank / maxB) * maxW1));
        var over = p.blank > cap;
        svg1.appendChild(svgEl("text", { x: left1 - 6, y: y + 13, fill: over ? COLORS.am : COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(p.page, 28)));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: maxW1, height: 14, rx: 3, fill: COLORS.panel2 }));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 14, rx: 3, fill: over ? COLORS.am : COLORS.em }));
        svg1.appendChild(svgEl("text", { x: left1 + bw + 6, y: y + 13, fill: COLORS.fg, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, p.blank + " A1"));
      });
      var cx = left1 + Math.round((Math.min(cap, maxB) / maxB) * maxW1);
      svg1.appendChild(svgEl("line", { x1: cx, y1: 12, x2: cx, y2: 278, stroke: COLORS.rd, "stroke-width": 2, "stroke-dasharray": "4,3" }));
      slot1.appendChild(svg1);
    }

    // SVG 6: H1-H6 Usage Census & Live Jump Callouts
    var slot2 = document.getElementById("rh-headings-svg");
    if (slot2) {
      clearNode(slot2);
      var w2 = 560;
      var h2 = 290;
      var svg2 = makeSvgRoot(
        w2, h2, "svg-ovc-rh-headings",
        "W335 h1 through h6 heading-level usage census and live h1 to h3 heading jumps across 141 HTML files",
        "Bar chart showing file counts per heading level (h1 137, h2 134, h3 104, h4 5, h5 2, h6 0) plus callout rows for the 2 live h1 to h3 heading jumps and 4 no_h1 census files."
      );
      var left2 = 56;
      var maxW2 = 420;
      rh.level_usage.forEach(function (lv, i) {
        var y = 16 + i * 25;
        var bw = lv.files > 0 ? Math.max(6, Math.round((lv.files / 141) * maxW2)) : 0;
        svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 14, fill: COLORS.fg, "font-size": 11, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, lv.level));
        svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: maxW2, height: 16, rx: 4, fill: COLORS.panel2 }));
        if (bw > 0) {
          svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 16, rx: 4, fill: i < 3 ? COLORS.cy : COLORS.pu }));
        }
        svg2.appendChild(svgEl("text", { x: left2 + bw + 8, y: y + 14, fill: lv.files === 0 ? COLORS.fg3 : COLORS.fg, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, lv.files + " files" + (lv.files === 0 ? " (never used)" : "")));
      });

      svg2.appendChild(svgEl("text", { x: 18, y: 184, fill: COLORS.rd, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "Live J1 Heading Jumps (2 files, both h1->h3):"));
      rh.heading_jumps.forEach(function (j, idx) {
        var jy = 194 + idx * 30;
        svg2.appendChild(svgEl("rect", { x: 18, y: jy, width: 524, height: 24, rx: 6, fill: COLORS.panel2, stroke: COLORS.rd, "stroke-opacity": 0.65 }));
        svg2.appendChild(svgEl("text", { x: 28, y: jy + 15, fill: COLORS.fg, "font-size": 10.2, "font-family": "ui-monospace, monospace" }, j.file + ":" + j.line));
        svg2.appendChild(svgEl("text", { x: 530, y: jy + 15, fill: COLORS.rd, "font-size": 10.2, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, j.pair + " (" + j.headings + " hdgs)"));
      });
      svg2.appendChild(svgEl("text", { x: 18, y: 274, fill: COLORS.fg3, "font-size": 10, "font-family": "ui-monospace, monospace" }, "Census-only no_h1 (4): " + rh.no_h1_files.join(", ")));
      slot2.appendChild(svg2);
    }

    // Table & Export
    var rows = [];
    rh.rel_laws.forEach(function (l) {
      rows.push({
        group: "rel",
        prov: l.provenance,
        target: l.code + " " + l.name,
        axis: "W337 " + l.severity.toUpperCase(),
        tone: l.live_hits > 0 ? "ovc-tone-warn" : "ovc-tone-info",
        metric: l.live_hits + " hits",
        detail: l.detail
      });
    });
    rh.top_blank_pages.forEach(function (p) {
      var over = p.blank > cap;
      rows.push({
        group: "rel",
        prov: "Live blank-link page (W337)",
        target: p.page,
        axis: over ? "ABOVE CAP" : "WITHIN CAP",
        tone: over ? "ovc-tone-warn" : "ovc-tone-ok",
        metric: p.blank + " blank / " + p.anchors + " a",
        detail: "All " + p.blank + " target=_blank links carry noopener_only (0 E1/E2); " + p.external_plain + " plain external links."
      });
    });
    rh.heading_jumps.forEach(function (j) {
      rows.push({
        group: "jumps",
        prov: "Live J1 jump (W335)",
        target: j.file,
        axis: "J1 " + j.pair,
        tone: "ovc-tone-err",
        metric: "line " + j.line,
        detail: "Skipped heading level at \"" + j.text + "\" (" + j.headings + " headings; absent: " + j.absent + ")."
      });
    });
    rh.no_h1_files.forEach(function (f) {
      rows.push({
        group: "jumps",
        prov: "Live no_h1 census (W335)",
        target: f,
        axis: "CENSUS no_h1",
        tone: "ovc-tone-info",
        metric: "0 h1",
        detail: "Deferred to census-only per W177/W335 parity law (unresolvable outline root)."
      });
    });
    rh.level_usage.forEach(function (lv) {
      rows.push({
        group: "levels",
        prov: "Live L1 census (W335)",
        target: "Heading level <" + lv.level + ">",
        axis: lv.files > 0 ? "ACTIVE LEVEL" : "NEVER USED",
        tone: lv.files > 0 ? "ovc-tone-ok" : "ovc-tone-info",
        metric: lv.files + " / 141 files",
        detail: lv.files > 0 ? "Present in " + lv.files + " HTML files across site/." : "Zero occurrences across the entire 141-page corpus."
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.rhFilter !== "all" && r.group !== state.rhFilter) {
        return false;
      }
      return matchesQuery([r.prov, r.target, r.axis, r.metric, r.detail], state.rhSearch);
    });

    exportRows["ext-rel-heading-jump-lab"] = filtered.map(function (r) {
      return {
        provenance: r.prov,
        law_page_or_level: r.target,
        axis_or_verdict: r.axis,
        count_or_line: r.metric,
        detail: r.detail,
        active_blank_cap: cap
      };
    });

    var tbody = document.getElementById("rh-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No W337/W335 rows match the current filter/search.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.prov },
            { text: r.target, code: true },
            { text: r.axis, cls: r.tone },
            { text: r.metric, cls: "ovc-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 04: CSS Custom-Property (--var) Usage & Dead-Token Graph (W338)
     ========================================================================= */
  function renderView04() {
    var cv = DATA.css_vars;
    var s = cv.summary;
    var cap = state.cvCrossCap;
    var overCap = cv.cross_file_sheets.filter(function (sh) {
      return sh.cross_file > cap;
    }).length;

    var outVal = document.getElementById("cv-cross-cap-val");
    if (outVal) {
      outVal.textContent = cap + " cross-file refs (" + overCap + " over)";
    }
    var badge = document.getElementById("cv-status-badge");
    if (badge) {
      badge.textContent = "CROSS-FILE CAP: " + cap + " REFS (" + overCap + " SHEETS OVER)";
      badge.className = "ovc-badge " + (overCap > 0 ? "ovc-badge-pu" : "ovc-badge-ok");
    }

    var kpis = document.getElementById("cv-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 F1\u2013F2 (CLEAN)", s.css_files + " CSS files \u00b7 " + s.declared_tokens_css.toLocaleString() + " CSS tokens", "ovc-kpi-val-ok"));
      kpis.appendChild(makeKpi(s.local_sites.toLocaleString() + " Local", "93.4% of " + s.reference_sites.toLocaleString() + " var() sites", "ovc-kpi-val-cy"));
      kpis.appendChild(makeKpi(s.cross_file_sites + " A1 / " + s.outside_css_sites + " A2", s.cross_file_sheets + " cross-file sheets \u00b7 3 runtime", "ovc-kpi-val-am"));
      kpis.appendChild(makeKpi(s.dead_in_css_tokens + " Dead-in-CSS", "--cyan, --ksl-bg, --l-glow-em, --primary", "ovc-kpi-val-pu"));
    }

    // SVG 7: Top 12 Cross-File Dependent Stylesheets vs Cap
    var slot1 = document.getElementById("cv-coupling-svg");
    if (slot1) {
      clearNode(slot1);
      var w1 = 560;
      var h1 = 290;
      var svg1 = makeSvgRoot(
        w1, h1, "svg-ovc-cv-coupling",
        "W338 top 12 cross-file CSS custom-property dependent stylesheets against coupling threshold",
        "Horizontal bar chart of the 12 highest cross-file var() sheets from meta-mcp-firewall-sim.css (114) and playground.css (110) down to joc.css (17) compared against a " + cap + " reference coupling cap."
      );
      var left1 = 196;
      var maxW1 = 296;
      var maxC = 120;
      cv.cross_file_sheets.forEach(function (sh, i) {
        var y = 16 + i * 22;
        var bw = Math.max(5, Math.round((sh.cross_file / maxC) * maxW1));
        var over = sh.cross_file > cap;
        svg1.appendChild(svgEl("text", { x: left1 - 6, y: y + 13, fill: over ? COLORS.pu : COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, shortLabel(sh.file, 28)));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: maxW1, height: 14, rx: 3, fill: COLORS.panel2 }));
        svg1.appendChild(svgEl("rect", { x: left1, y: y + 2, width: bw, height: 14, rx: 3, fill: over ? COLORS.pu : COLORS.cy }));
        svg1.appendChild(svgEl("text", { x: left1 + bw + 6, y: y + 13, fill: COLORS.fg, "font-size": 10, "font-weight": 700, "font-family": "ui-monospace, monospace" }, sh.cross_file + " A1"));
      });
      var cx = left1 + Math.round((Math.min(cap, maxC) / maxC) * maxW1);
      svg1.appendChild(svgEl("line", { x1: cx, y1: 12, x2: cx, y2: 278, stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3" }));
      slot1.appendChild(svg1);
    }

    // SVG 8: 11,190-Site Resolution Funnel & 4 Dead-in-CSS Tokens
    var slot2 = document.getElementById("cv-resolution-svg");
    if (slot2) {
      clearNode(slot2);
      var w2 = 560;
      var h2 = 290;
      var svg2 = makeSvgRoot(
        w2, h2, "svg-ovc-cv-resolution",
        "W338 11,190 var() reference resolution breakdown and 4 dead-in-CSS custom properties",
        "Top bars compare 10,454 local sites (93.4%), 726 cross-file sites (6.5%), 10 outside-CSS sites (0.1%), and 0 dangling sites; bottom cards list the 4 CSS tokens with zero CSS var() consumers."
      );
      var funnel = [
        { label: "Local CSS (same file)", val: s.local_sites, pct: "93.4%", color: COLORS.em },
        { label: "Cross-file CSS (A1)", val: s.cross_file_sites, pct: "6.5%", color: COLORS.pu },
        { label: "Outside CSS (A2 HTML/JS)", val: s.outside_css_sites, pct: "0.1%", color: COLORS.am },
        { label: "Dangling / Scope Gap", val: s.dangling_sites, pct: "0.0%", color: COLORS.rd }
      ];
      var left2 = 166;
      var maxW2 = 290;
      funnel.forEach(function (f, i) {
        var y = 16 + i * 28;
        var bw = f.val > 0 ? Math.max(8, Math.round((Math.log10(f.val + 1) / Math.log10(12000)) * maxW2)) : 0;
        svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, f.label));
        svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: maxW2, height: 16, rx: 4, fill: COLORS.panel2 }));
        if (bw > 0) {
          svg2.appendChild(svgEl("rect", { x: left2, y: y + 2, width: bw, height: 16, rx: 4, fill: f.color }));
        }
        svg2.appendChild(svgEl("text", { x: left2 + bw + 8, y: y + 14, fill: COLORS.fg, "font-size": 10.2, "font-weight": 700, "font-family": "ui-monospace, monospace" }, f.val.toLocaleString() + " (" + f.pct + ")"));
      });

      svg2.appendChild(svgEl("text", { x: 18, y: 146, fill: COLORS.am, "font-size": 11, "font-weight": 700, "font-family": "ui-monospace, monospace" }, "4 Dead-in-CSS Tokens (Declared in CSS, 0 CSS var() References):"));
      cv.dead_tokens.forEach(function (dt, idx) {
        var dy = 156 + idx * 31;
        svg2.appendChild(svgEl("rect", { x: 18, y: dy, width: 524, height: 25, rx: 6, fill: COLORS.panel2, stroke: COLORS.am, "stroke-opacity": 0.55 }));
        svg2.appendChild(svgEl("text", { x: 28, y: dy + 16, fill: COLORS.cy, "font-size": 10.5, "font-weight": 700, "font-family": "ui-monospace, monospace" }, dt.token));
        svg2.appendChild(svgEl("text", { x: 148, y: dy + 16, fill: COLORS.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, shortLabel(dt.sample_location, 38)));
        svg2.appendChild(svgEl("text", { x: 530, y: dy + 16, fill: COLORS.am, "font-size": 10, "font-weight": 700, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, dt.files + " sheet" + (dt.files === 1 ? "" : "s")));
      });
      slot2.appendChild(svg2);
    }

    // Table & Export
    var rows = [];
    cv.laws.forEach(function (l) {
      rows.push({
        group: "laws",
        prov: l.provenance,
        target: l.code + " " + l.name,
        cls: "W338 " + l.severity.toUpperCase(),
        tone: l.live_hits > 0 ? "ovc-tone-warn" : "ovc-tone-ok",
        metric: l.live_hits + " sites",
        detail: l.detail
      });
    });
    cv.cross_file_sheets.forEach(function (sh) {
      var over = sh.cross_file > cap;
      rows.push({
        group: "cross",
        prov: "Live cross-file sheet (W338)",
        target: sh.file,
        cls: over ? "A1 OVER CAP" : "A1 WITHIN CAP",
        tone: over ? "ovc-tone-warn" : "ovc-tone-info",
        metric: sh.cross_file + " cross / " + sh.declared + " decl",
        detail: "References " + sh.referenced + " unique tokens (" + sh.local + " local, " + sh.cross_file + " cross-file, " + sh.outside_css + " outside-CSS)."
      });
    });
    cv.outside_css_refs.forEach(function (o) {
      rows.push({
        group: "dead",
        prov: "Live A2 runtime ref (W338)",
        target: o.file + ":" + o.line + " " + o.token,
        cls: "A2 OUTSIDE_CSS",
        tone: "ovc-tone-warn",
        metric: "runtime",
        detail: o.detail
      });
    });
    cv.dead_tokens.forEach(function (dt) {
      rows.push({
        group: "dead",
        prov: "Live dead-in-CSS token",
        target: dt.token,
        cls: "DEAD IN CSS",
        tone: "ovc-tone-err",
        metric: dt.files + " sheet(s)",
        detail: dt.sample_location + " \u2014 " + dt.detail
      });
    });
    cv.top_local_sheets.forEach(function (sh) {
      rows.push({
        group: "local",
        prov: "Live local-dense sheet (W338)",
        target: sh.file,
        cls: "SELF-CONTAINED",
        tone: "ovc-tone-ok",
        metric: sh.local + " local / " + sh.declared + " decl",
        detail: "Declares " + sh.declared + " tokens, references " + sh.referenced + " (" + sh.cross_file + " cross-file, " + sh.outside_css + " outside-CSS)."
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.cvFilter !== "all" && r.group !== state.cvFilter) {
        return false;
      }
      return matchesQuery([r.prov, r.target, r.cls, r.metric, r.detail], state.cvSearch);
    });

    exportRows["css-var-usage-graph-lab"] = filtered.map(function (r) {
      return {
        provenance: r.prov,
        law_sheet_or_token: r.target,
        resolution_class: r.cls,
        sites_or_files: r.metric,
        detail: r.detail,
        active_cross_cap: cap
      };
    });

    var tbody = document.getElementById("cv-tbody");
    if (tbody) {
      clearNode(tbody);
      if (!filtered.length) {
        appendEmptyRow(tbody, 5, "No W338 CSS custom-property rows match the current filter/search.");
      } else {
        filtered.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.prov },
            { text: r.target, code: true },
            { text: r.cls, cls: r.tone },
            { text: r.metric, cls: "ovc-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     TABS, EXPORTS & EVENT WIRING
     ========================================================================= */
  var TAB_ORDER = [
    "og-jsonld-parity-lab",
    "webvitals-budget-lab",
    "ext-rel-heading-jump-lab",
    "css-var-usage-graph-lab"
  ];

  function activateTab(tabId, focusTab) {
    if (TAB_ORDER.indexOf(tabId) === -1) {
      tabId = TAB_ORDER[0];
    }
    state.activeTab = tabId;
    TAB_ORDER.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var on = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", on ? "true" : "false");
        btn.setAttribute("tabindex", on ? "0" : "-1");
        if (on && focusTab) {
          btn.focus();
        }
      }
      if (panel) {
        if (on) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
    });
  }

  function wireTabs() {
    var tabs = document.querySelectorAll('.ovc-tab[role="tab"]');
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var idx = TAB_ORDER.indexOf(tab.getAttribute("data-tab"));
        if (idx === -1) {
          return;
        }
        var nextIdx = null;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % TAB_ORDER.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = TAB_ORDER.length - 1;
        }
        if (nextIdx !== null) {
          ev.preventDefault();
          activateTab(TAB_ORDER[nextIdx], true);
        }
      });
    });
  }

  function wireFilterGroup(attrName, stateKey, renderFn) {
    var buttons = document.querySelectorAll("button[" + attrName + "]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state[stateKey] = btn.getAttribute(attrName);
        buttons.forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "og-jsonld-parity-lab": "og-status",
      "webvitals-budget-lab": "wv-status",
      "ext-rel-heading-jump-lab": "rh-status",
      "css-var-usage-graph-lab": "cv-status"
    };
    var btns = document.querySelectorAll("button[data-export][data-lab]");
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var sid = statusMap[lab] || "og-status";
        if (fmt === "json") {
          var payload = JSON.stringify({
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            lab: lab,
            row_count: rows.length,
            rows: rows
          }, null, 2) + "\n";
          downloadBlob("pf58-" + lab + ".json", payload, "application/json;charset=utf-8");
          announce(sid, "Exported " + rows.length + " rows to pf58-" + lab + ".json.");
          return;
        }
        if (!rows.length) {
          announce(sid, "No rows to export for current filter.");
          return;
        }
        var headers = Object.keys(rows[0]);
        var lines = [headers.map(safeCsvCell).join(",")];
        rows.forEach(function (row) {
          lines.push(headers.map(function (h) {
            return safeCsvCell(row[h]);
          }).join(","));
        });
        downloadBlob("pf58-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
        announce(sid, "Exported " + rows.length + " formula-safe CSV rows to pf58-" + lab + ".csv.");
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("og-cli-deck", "og-jsonld-parity-lab", "og-status");
    renderCliDeck("wv-cli-deck", "webvitals-budget-lab", "wv-status");
    renderCliDeck("rh-cli-deck", "ext-rel-heading-jump-lab", "rh-status");
    renderCliDeck("cv-cli-deck", "css-var-usage-graph-lab", "cv-status");

    wireFilterGroup("data-og-filter", "ogFilter", renderView01);
    wireFilterGroup("data-wv-filter", "wvFilter", renderView02);
    wireFilterGroup("data-rh-filter", "rhFilter", renderView03);
    wireFilterGroup("data-cv-filter", "cvFilter", renderView04);

    var ogSearch = document.getElementById("og-search");
    if (ogSearch) {
      ogSearch.addEventListener("input", function () {
        state.ogSearch = ogSearch.value;
        renderView01();
      });
    }
    var ogDur = document.getElementById("og-dur-probe");
    if (ogDur) {
      ogDur.addEventListener("input", function () {
        state.ogDurProbe = parseInt(ogDur.value, 10) || 30;
        renderView01();
      });
    }

    var wvSearch = document.getElementById("wv-search");
    if (wvSearch) {
      wvSearch.addEventListener("input", function () {
        state.wvSearch = wvSearch.value;
        renderView02();
      });
    }
    var wvCap = document.getElementById("wv-total-cap");
    if (wvCap) {
      wvCap.addEventListener("input", function () {
        state.wvTotalCap = parseInt(wvCap.value, 10) || 300;
        renderView02();
      });
    }

    var rhSearch = document.getElementById("rh-search");
    if (rhSearch) {
      rhSearch.addEventListener("input", function () {
        state.rhSearch = rhSearch.value;
        renderView03();
      });
    }
    var rhCap = document.getElementById("rh-blank-cap");
    if (rhCap) {
      rhCap.addEventListener("input", function () {
        state.rhBlankCap = parseInt(rhCap.value, 10) || 8;
        renderView03();
      });
    }

    var cvSearch = document.getElementById("cv-search");
    if (cvSearch) {
      cvSearch.addEventListener("input", function () {
        state.cvSearch = cvSearch.value;
        renderView04();
      });
    }
    var cvCap = document.getElementById("cv-cross-cap");
    if (cvCap) {
      cvCap.addEventListener("input", function () {
        state.cvCrossCap = parseInt(cvCap.value, 10) || 30;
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
