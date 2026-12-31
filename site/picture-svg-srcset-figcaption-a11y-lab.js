/* picture-svg-srcset-figcaption-a11y-lab.js -- PF-57 / W119-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.PICTURE_SVG_SRCSET_FIGCAPTION_DATA;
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
    activeTab: "picture-format-ladder-lab",
    pfFilter: "all",
    pfSearch: "",
    pfRankCap: 2,
    svFilter: "all",
    svSearch: "",
    svDensityCap: 10,
    rsFilter: "all",
    rsSearch: "",
    rsViewport: 760,
    fcFilter: "all",
    fcSearch: "",
    fcMaxChars: 300
  };

  var exportRows = {
    "picture-format-ladder-lab": [],
    "svg-role-title-conformance-lab": [],
    "responsive-srcset-sizes-matrix-lab": [],
    "figcaption-bounds-readability-lab": []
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
    var card = el("div", "pmv-kpi");
    card.appendChild(el("span", "pmv-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "pmv-kpi-label", label));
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
      var card = el("article", "pmv-cli-card");
      var top = el("div", "pmv-cli-top");
      top.appendChild(el("span", "pmv-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "pmv-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "pmv-cli-prov", cli.provenance));
      card.appendChild(el("p", "pmv-cli-role", cli.role));
      card.appendChild(el("pre", "pmv-cli-cmd", cli.cmd));
      var btn = el("button", "pmv-copy-btn", "Copy CLI");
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
    var td = el("td", "pmv-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  function rankLabel(cap) {
    if (cap === 0) {
      return "rank <= 0 (avif only)";
    }
    if (cap === 1) {
      return "rank <= 1 (avif/jxl)";
    }
    if (cap === 2) {
      return "rank <= 2 (avif/jxl/webp)";
    }
    if (cap < 9) {
      return "rank <= " + cap + " (+heic/heif)";
    }
    return "rank <= 9 (all 13 subtypes)";
  }

  /* =========================================================================
     VIEW 01: <picture> Format-Ladder Verifier (W194, O1-O5 / A1-A2)
     ========================================================================= */
  function renderView01() {
    var p = DATA.picture_ladder;
    var cap = state.pfRankCap;
    var inModern = p.ladder.filter(function (c) {
      return c.rank <= cap;
    }).length;

    var outVal = document.getElementById("pf-rank-cap-val");
    if (outVal) {
      outVal.textContent = rankLabel(cap);
    }
    var badge = document.getElementById("pf-status-badge");
    if (badge) {
      badge.textContent = "MODERN CUTOFF: RANK <= " + cap + " (" + inModern + " / 13 CODECS)";
      badge.className = "pmv-badge " + (cap <= 3 ? "pmv-badge-cy" : "pmv-badge-warn");
    }

    var kpis = document.getElementById("pf-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("137 HTML · 0 <picture>", "Live W194 site/ baseline (100.0%)", "pmv-kpi-val-ok"));
      kpis.appendChild(makeKpi("0 O1-O5 · 0 A1-A2", "clean_strict = true (rc = 0)", "pmv-kpi-val-cy"));
      kpis.appendChild(makeKpi(inModern + " / 13 Subtypes", "Within rank <= " + cap + " cutoff", "pmv-kpi-val-pu"));
      kpis.appendChild(makeKpi("5 Errors · 1 Pass", "Synthetic W194 contract probes", "pmv-kpi-val-am"));
    }

    // SVG 01: W194 Codec Priority Ladder
    var slot1 = document.getElementById("pf-ladder-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        280,
        "svg-pmv-01-format-ladder",
        "W194 picture format ladder priority ranks across modern and fallback image codecs",
        "Horizontal priority chart of W194 codec tiers from avif rank 0 through jxl rank 1, webp rank 2, heic/heif rank 3, and universal fallback subtypes at rank 9 relative to the interactive modern rank cutoff."
      );
      var tiers = [
        { label: "image/avif (1st choice)", rank: 0, priority: 10, note: "rank 0 · 1 subtype" },
        { label: "image/jxl (JPEG XL)", rank: 1, priority: 9, note: "rank 1 · 1 subtype" },
        { label: "image/webp (broad modern)", rank: 2, priority: 8, note: "rank 2 · 1 subtype" },
        { label: "image/heic + heif", rank: 3, priority: 7, note: "rank 3 · 2 subtypes" },
        { label: "png / jpeg / jpg / gif", rank: 9, priority: 2, note: "rank 9 · 4 raster" },
        { label: "apng / bmp / svg+xml / tiff", rank: 9, priority: 2, note: "rank 9 · 4 universal" }
      ];
      var left = 204;
      var width = 200;
      tiers.forEach(function (t, i) {
        var y = 26 + i * 38;
        var bw = Math.max(16, Math.round((t.priority / 10) * width));
        var active = t.rank <= cap;
        var col = active ? (t.rank === 0 ? COLORS.em : (t.rank <= 2 ? COLORS.cy : COLORS.pu)) : COLORS.am;
        svg1.appendChild(svgEl("text", { x: left - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace", "text-anchor": "end" }, shortLabel(t.label, 28)));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: width, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 22, rx: 5, fill: col }));
        svg1.appendChild(svgEl("text", { x: left + width + 8, y: y + 15, fill: active ? COLORS.fg : COLORS.fg3, "font-size": 9.6, "font-family": "monospace" }, t.note + (active ? " [IN]" : " [FB]")));
      });
      svg1.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "W194 non-decreasing rank law: rank(source[i+1]) >= rank(source[i]) | Cutoff <= " + cap + " (" + inModern + " subtypes)"));
      slot1.appendChild(svg1);
    }

    // SVG 02: W194 Synthetic Contract Probes
    var slot2 = document.getElementById("pf-probes-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        280,
        "svg-pmv-02-picture-probes",
        "W194 O1 through O5 contract enforcement probes for picture elements",
        "Shows the clean modern-first picture probe alongside five O1 to O5 error probes that picture_source_fallback_cli rejects with exit code 1."
      );
      p.probes.forEach(function (pr, idx) {
        var y = 18 + idx * 39;
        var isPass = pr.law === "PASS";
        var col = isPass ? COLORS.em : COLORS.rd;
        svg2.appendChild(svgEl("rect", { x: 14, y: y, width: 532, height: 31, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg2.appendChild(svgEl("rect", { x: 14, y: y, width: 6, height: 31, rx: 3, fill: col }));
        svg2.appendChild(svgEl("text", { x: 28, y: y + 19, fill: col, "font-size": 10.5, "font-weight": "700", "font-family": "monospace" }, pr.law));
        svg2.appendChild(svgEl("text", { x: 82, y: y + 19, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, shortLabel(pr.label, 44)));
        svg2.appendChild(svgEl("text", { x: 536, y: y + 19, fill: col, "font-size": 9.6, "font-weight": "700", "font-family": "monospace", "text-anchor": "end" }, isPass ? "rc=0 PASS" : "rc=1 BLOCKED"));
      });
      svg2.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "Synthetic contract probes (live site/ has 0 <picture> -> 100.0% ordered) | A1 no-alt & A2 unranked = advisories"));
      slot2.appendChild(svg2);
    }

    // Table Twin & Export
    var tbody = document.getElementById("pf-tbody");
    var rows = [];
    if (state.pfFilter === "all" || state.pfFilter === "laws") {
      p.laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.pfSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: "pmv-tone-ok"
          });
        }
      });
    }
    if (state.pfFilter === "all" || state.pfFilter === "ladder") {
      p.ladder.forEach(function (c) {
        if (matchesQuery([c.subtype, c.mime, c.tier, c.savings_note], state.pfSearch)) {
          var inCut = c.rank <= cap;
          rows.push({
            provenance: "W194 FORMAT_RANK",
            subject: c.mime,
            state: inCut ? "MODERN (<= " + cap + ")" : c.tier,
            metric: "rank " + c.rank,
            detail: c.savings_note,
            tone: inCut ? "pmv-tone-info" : "pmv-tone-warn"
          });
        }
      });
    }
    if (state.pfFilter === "all" || state.pfFilter === "probes") {
      p.probes.forEach(function (pr) {
        if (matchesQuery([pr.label, pr.law, pr.severity, pr.detail], state.pfSearch)) {
          rows.push({
            provenance: pr.provenance,
            subject: pr.label,
            state: pr.law + " (" + pr.severity + ")",
            metric: "min rank " + pr.min_rank,
            detail: pr.detail,
            tone: pr.law === "PASS" ? "pmv-tone-ok" : "pmv-tone-err"
          });
        }
      });
    }
    exportRows["picture-format-ladder-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W194 picture laws, MIME subtypes, or contract probes match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "pmv-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "pmv-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 02: SVG Role & <title> Conformance (W195 + W336 check_svg_title_a11y)
     ========================================================================= */
  function renderView02() {
    var s = DATA.svg_conformance;
    var t195 = s.w195_totals;
    var t336 = s.w336_totals;
    var cap = state.svDensityCap;
    var overPages = s.top_static_pages.filter(function (pg) {
      return pg.svgs > cap;
    }).length;

    var outVal = document.getElementById("sv-density-cap-val");
    if (outVal) {
      outVal.textContent = cap + " SVGs/page";
    }
    var badge = document.getElementById("sv-status-badge");
    if (badge) {
      badge.textContent = "DENSITY CAP: " + cap + " SVGS/PAGE (" + overPages + " OVER)";
      badge.className = "pmv-badge " + (overPages === 0 ? "pmv-badge-ok" : "pmv-badge-cy");
    }

    var kpis = document.getElementById("sv-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("200 Static · 0 Err", "W195: 61 named / 134 dec / 4 und", "pmv-kpi-val-ok"));
      kpis.appendChild(makeKpi("12 Runtime CDATA", "W336: 3 pages (0 R1/R2/R3)", "pmv-kpi-val-cy"));
      kpis.appendChild(makeKpi("212 Raw Roots", "34 static + 3 runtime pages", "pmv-kpi-val-pu"));
      kpis.appendChild(makeKpi(overPages + " Pages > " + cap, "Top: index (71), videos (47)", "pmv-kpi-val-am"));
    }

    // SVG 03: Static vs Runtime SVG Taxonomy
    var slot3 = document.getElementById("sv-taxonomy-svg");
    if (slot3) {
      clearNode(slot3);
      var svg3 = makeSvgRoot(
        560,
        280,
        "svg-pmv-03-svg-population",
        "W195 static and W336 runtime CDATA inline SVG conformance taxonomy",
        "Horizontal bar chart comparing 134 decorative static SVGs, 61 named static SVGs, 12 named runtime script CDATA SVGs, 4 undeclared static SVGs, and 1 other-role SVG across 140 pages with zero violations."
      );
      var rows3 = [
        { label: "W195 Decorative (aria-hidden)", val: t195.decorative, max: 140, color: COLORS.cy, tag: "134 static (0 R1/R2)" },
        { label: "W195 Named Informative", val: t195.named, max: 140, color: COLORS.em, tag: "61 static (0 R3/R5)" },
        { label: "W336 Runtime <script> CDATA", val: t336.runtime_roots, max: 140, color: COLORS.pu, tag: "12 named / 3 pages (0 R1)" },
        { label: "W195 Undeclared (no title)", val: t195.undeclared, max: 140, color: COLORS.am, tag: "4 (arch 2, recruiter 2)" },
        { label: "W195 Other Registered Role", val: t195.other, max: 140, color: COLORS.fg2, tag: "1 (architecture-map)" }
      ];
      var left3 = 212;
      var width3 = 180;
      rows3.forEach(function (r, idx) {
        var y = 28 + idx * 45;
        var bw = Math.max(10, Math.round((r.val / r.max) * width3));
        svg3.appendChild(svgEl("text", { x: left3 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.2, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(r.label, 30)));
        svg3.appendChild(svgEl("rect", { x: left3, y: y, width: width3, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg3.appendChild(svgEl("rect", { x: left3, y: y, width: bw, height: 22, rx: 5, fill: r.color }));
        svg3.appendChild(svgEl("text", { x: left3 + width3 + 8, y: y + 15, fill: COLORS.fg, "font-size": 9.8, "font-family": "monospace" }, r.tag));
      });
      svg3.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "W195 R1-R6/A1-A3 = 0 | W336 runtime R1/R2/R3 = 0 | 200 static + 12 CDATA = 212 total roots"));
      slot3.appendChild(svg3);
    }

    // SVG 04: Top Pages by SVG Count vs Density Cap
    var slot4 = document.getElementById("sv-pages-svg");
    if (slot4) {
      clearNode(slot4);
      var svg4 = makeSvgRoot(
        560,
        280,
        "svg-pmv-04-svg-pages",
        "Top portfolio pages by inline SVG count against interactive density cap",
        "Horizontal bar chart of the highest SVG-density pages in W195 and W336 compared against the interactive per-page SVG density threshold."
      );
      var left4 = 228;
      var width4 = 195;
      var maxCnt = 80;
      var tickX4 = left4 + Math.round((cap / maxCnt) * width4);
      svg4.appendChild(svgEl("line", { x1: tickX4, y1: 18, x2: tickX4, y2: 248, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg4.appendChild(svgEl("text", { x: tickX4, y: 14, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "cap=" + cap));

      var sample = [
        { name: "index.html", svgs: 71, note: "71 (68 dec, 3 nam)" },
        { name: "videos.html", svgs: 47, note: "47 (47 dec)" },
        { name: "jepa-vs-llm (4s + 10rt)", svgs: 14, note: "14 (10 CDATA)" },
        { name: "qwen4-3toad-mtp-cache", svgs: 8, note: "8 (5 nam, 3 dec)" },
        { name: "h3-video-eval-walkthrough", svgs: 7, note: "7 (7 nam)" },
        { name: "rdna4-moe-speculative", svgs: 7, note: "7 (4 nam, 3 dec)" },
        { name: "oss-tools-hub (4s + 1rt)", svgs: 5, note: "5 (1 CDATA)" }
      ];
      sample.forEach(function (pg, idx) {
        var y = 26 + idx * 32;
        var bw = Math.max(8, Math.round((pg.svgs / maxCnt) * width4));
        var isOver = pg.svgs > cap;
        svg4.appendChild(svgEl("text", { x: left4 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, shortLabel(pg.name, 28)));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: width4, height: 20, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: bw, height: 20, rx: 4, fill: isOver ? COLORS.am : COLORS.em }));
        svg4.appendChild(svgEl("text", { x: left4 + width4 + 8, y: y + 14, fill: isOver ? COLORS.am : COLORS.fg, "font-size": 9.4, "font-family": "monospace" }, pg.note));
      });
      svg4.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "34/140 pages carry static SVGs; 3 pages carry runtime CDATA SVGs; 0 conformance errors"));
      slot4.appendChild(svg4);
    }

    // Table Twin & Export
    var tbody = document.getElementById("sv-tbody");
    var rows = [];
    if (state.svFilter === "all" || state.svFilter === "laws") {
      s.laws.forEach(function (l) {
        if (matchesQuery([l.cli, l.code, l.slug, l.severity, l.detail], state.svSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.cli + " " + l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: "pmv-tone-ok"
          });
        }
      });
    }
    if (state.svFilter === "all" || state.svFilter === "pages") {
      s.top_static_pages.forEach(function (pg) {
        if (matchesQuery([pg.file, String(pg.svgs), pg.undeclared > 0 ? "undeclared" : ""], state.svSearch)) {
          var isOver = pg.svgs > cap;
          rows.push({
            provenance: "Live W195 static page",
            subject: pg.file,
            state: isOver ? "OVER CAP (" + pg.svgs + ")" : "WITHIN CAP",
            metric: pg.svgs + " (n:" + pg.named + " d:" + pg.decorative + " u:" + pg.undeclared + ")",
            detail: "0 W195 findings · other=" + pg.other + " · density cap=" + cap + "/page.",
            tone: isOver ? "pmv-tone-warn" : "pmv-tone-ok"
          });
        }
      });
    }
    if (state.svFilter === "all" || state.svFilter === "runtime") {
      s.runtime_cdata_pages.forEach(function (rt) {
        if (matchesQuery([rt.file, rt.lines, rt.detail], state.svSearch)) {
          rows.push({
            provenance: "Live W336 CDATA scan",
            subject: rt.file + ":" + rt.lines,
            state: "RUNTIME NAMED (0 ERR)",
            metric: rt.runtime_roots + " runtime / " + rt.static_roots + " static",
            detail: rt.detail,
            tone: "pmv-tone-info"
          });
        }
      });
    }
    exportRows["svg-role-title-conformance-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W195/W336 SVG conformance laws or page rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "pmv-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "pmv-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 03: Responsive srcset/sizes Viewport Matrix (W197 + W405)
     ========================================================================= */
  function pickCandidate(widths, neededPx) {
    for (var i = 0; i < widths.length; i += 1) {
      if (widths[i] >= neededPx) {
        return widths[i];
      }
    }
    return widths[widths.length - 1];
  }

  function renderView03() {
    var rs = DATA.srcset_sizes;
    var vw = state.rsViewport;
    var slotRule = vw <= 768 ? "100vw" : "50vw";
    var slotPx = vw <= 768 ? vw : Math.round(vw * 0.5);
    var pick1x = pickCandidate(rs.candidate_widths, slotPx);
    var pick2x = pickCandidate(rs.candidate_widths, slotPx * 2);

    var outVal = document.getElementById("rs-viewport-val");
    if (outVal) {
      outVal.textContent = vw + "px (" + slotRule + " = " + slotPx + "px slot)";
    }
    var badge = document.getElementById("rs-status-badge");
    if (badge) {
      badge.textContent = "VIEWPORT: " + vw + "px (1x: " + pick1x + "w / 2x: " + pick2x + "w)";
      badge.className = "pmv-badge pmv-badge-cy";
    }

    var kpis = document.getElementById("rs-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("140p · 164 Tags", "Live site/ W197 clean (0 R1-R5)", "pmv-kpi-val-ok"));
      kpis.appendChild(makeKpi("2 Live R1 (tools/)", "33p proof · W104 X3=4/X4=4/X5=1", "pmv-kpi-val-rd"));
      kpis.appendChild(makeKpi(slotPx + "px (" + slotRule + ")", "Layout slot at " + vw + "px viewport", "pmv-kpi-val-cy"));
      kpis.appendChild(makeKpi(pick1x + "w / " + pick2x + "w", "Selected 1x vs 2x srcset candidate", "pmv-kpi-val-pu"));
    }

    // SVG 05: Responsive Viewport x DPR Candidate Matrix
    var slot5 = document.getElementById("rs-viewport-svg");
    if (slot5) {
      clearNode(slot5);
      var svg5 = makeSvgRoot(
        560,
        280,
        "svg-pmv-05-srcset-viewport",
        "Responsive srcset and sizes candidate width selection across viewport and DPR",
        "Compares required pixel width at 1x and 2x DPR for the interactive viewport slider against the 400w, 800w, 1200w, and 1600w candidate ladder."
      );
      var left5 = 178;
      var width5 = 250;
      var maxW = 1920;
      var cands = rs.candidate_widths;
      cands.forEach(function (cw) {
        var tx = left5 + Math.round((cw / maxW) * width5);
        svg5.appendChild(svgEl("line", { x1: tx, y1: 18, x2: tx, y2: 248, stroke: COLORS.grid, "stroke-width": 1, "stroke-dasharray": "3 3" }));
        svg5.appendChild(svgEl("text", { x: tx, y: 14, fill: COLORS.fg3, "font-size": 9, "font-family": "monospace", "text-anchor": "middle" }, cw + "w"));
      });

      var bars5 = [
        { label: "Active " + vw + "px @ 1x", px: slotPx, pick: pick1x, col: COLORS.em },
        { label: "Active " + vw + "px @ 2x", px: Math.min(maxW, slotPx * 2), pick: pick2x, col: COLORS.cy },
        { label: "Mobile 390px @ 2x", px: 780, pick: 800, col: COLORS.pu },
        { label: "Tablet 768px @ 2x", px: 1536, pick: 1600, col: COLORS.pu },
        { label: "Laptop 1024px @ 2x", px: 1024, pick: 1200, col: COLORS.am },
        { label: "Desktop 1440px @ 2x", px: 1440, pick: 1600, col: COLORS.am }
      ];
      bars5.forEach(function (b, idx) {
        var y = 26 + idx * 36;
        var bw = Math.max(10, Math.round((b.px / maxW) * width5));
        svg5.appendChild(svgEl("text", { x: left5 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, shortLabel(b.label, 24)));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: width5, height: 20, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: bw, height: 20, rx: 4, fill: b.col }));
        svg5.appendChild(svgEl("text", { x: left5 + width5 + 8, y: y + 14, fill: COLORS.fg, "font-size": 9.4, "font-family": "monospace" }, b.px + "px -> " + b.pick + "w"));
      });
      svg5.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "Synthetic simulator: sizes='(max-width:768px) 100vw, 50vw' | W197 R1 requires w-descriptors with sizes"));
      slot5.appendChild(svg5);
    }

    // SVG 06: Live site/ vs Cross-Corpus tools/ R1 Proof & Auto Preconditions
    var slot6 = document.getElementById("rs-corpus-svg");
    if (slot6) {
      clearNode(slot6);
      var svg6 = makeSvgRoot(
        560,
        280,
        "svg-pmv-06-w197-crosscorpus",
        "W197 live site versus tools cross-corpus proof and sizes equals auto preconditions",
        "Displays live clean site/ counts against tools/ where two R1 density-plus-sizes errors and W104 delegated tallies fire, plus the R2 through R5 sizes=auto precondition rules."
      );
      var rows6 = [
        { name: "site/ (140p, 164 tags)", desc: "0 srcset / 0 sizes / 0 auto", verdict: "rc=0 CLEAN", color: COLORS.em },
        { name: "tools/ R1 Proof (33p)", desc: "check_srcset_example:20 & srcset_example:21", verdict: "2 R1 ERRORS", color: COLORS.rd },
        { name: "Delegated W104 (tools/)", desc: "X3=4 ascending, X4=4 no-sizes, X5=1 grammar", verdict: "DELEGATED", color: COLORS.am },
        { name: "W197 R2 Auto + Lazy", desc: "sizes='auto' requires loading='lazy' on <img>", verdict: "ERROR GATE", color: COLORS.cy },
        { name: "W197 R3 Auto Leading", desc: "exact 'auto' or 'auto,' prefix (no media query)", verdict: "ERROR GATE", color: COLORS.cy },
        { name: "W197 R4/R5 Picture+Dim", desc: "<picture> <img> auto parity; dims avoid 300x150", verdict: "ERR / ADV", color: COLORS.pu }
      ];
      rows6.forEach(function (r, idx) {
        var y = 18 + idx * 39;
        svg6.appendChild(svgEl("rect", { x: 14, y: y, width: 532, height: 31, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg6.appendChild(svgEl("rect", { x: 14, y: y, width: 6, height: 31, rx: 3, fill: r.color }));
        svg6.appendChild(svgEl("text", { x: 28, y: y + 19, fill: COLORS.fg, "font-size": 10.2, "font-weight": "700", "font-family": "sans-serif" }, r.name));
        svg6.appendChild(svgEl("text", { x: 186, y: y + 19, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, shortLabel(r.desc, 38)));
        svg6.appendChild(svgEl("text", { x: 536, y: y + 19, fill: r.color, "font-size": 9.5, "font-weight": "700", "font-family": "monospace", "text-anchor": "end" }, r.verdict));
      });
      svg6.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "W197 imports W104 parse_srcset/sizes_error/sfw_scan (zero duplicate parsers; SFW fail-closed rc=3)"));
      slot6.appendChild(svg6);
    }

    // Table Twin & Export
    var tbody = document.getElementById("rs-tbody");
    var rows = [];
    if (state.rsFilter === "all" || state.rsFilter === "laws") {
      rs.laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.rsSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: "site:" + l.site_hits + " / tools:" + l.tools_hits,
            detail: l.detail,
            tone: l.tools_hits > 0 && l.severity === "error" ? "pmv-tone-err" : (l.severity === "delegated" ? "pmv-tone-info" : "pmv-tone-ok")
          });
        }
      });
    }
    if (state.rsFilter === "all" || state.rsFilter === "crosscorpus") {
      rs.cross_corpus_rows.forEach(function (cc) {
        if (matchesQuery([cc.corpus, cc.where, cc.law, cc.detail], state.rsSearch)) {
          rows.push({
            provenance: cc.corpus,
            subject: cc.where,
            state: cc.severity,
            metric: cc.law,
            detail: cc.detail,
            tone: cc.severity === "ERROR" ? "pmv-tone-err" : (cc.severity === "PASS" ? "pmv-tone-ok" : "pmv-tone-warn")
          });
        }
      });
    }
    if (state.rsFilter === "all" || state.rsFilter === "viewports") {
      rs.viewport_matrix.forEach(function (vp) {
        if (matchesQuery([vp.profile, vp.slot_rule, String(vp.picked_w)], state.rsSearch)) {
          rows.push({
            provenance: vp.provenance,
            subject: vp.profile,
            state: vp.slot_rule + " (" + vp.slot_px + "px)",
            metric: vp.needed_px + "px -> " + vp.picked_w + "w",
            detail: "Requested " + vp.needed_px + " device px; selects " + vp.picked_w + "w from [400w, 800w, 1200w, 1600w].",
            tone: "pmv-tone-info"
          });
        }
      });
    }
    exportRows["responsive-srcset-sizes-matrix-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W197 srcset/sizes laws, cross-corpus rows, or viewport profiles match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "pmv-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "pmv-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 04: <figcaption> Bounds & Readability Auditor (W198 + W343)
     ========================================================================= */
  function renderView04() {
    var fc = DATA.figcaption_bounds;
    var live = fc.w198_live;
    var cap = state.fcMaxChars;
    var l1Over = fc.l1_captions.filter(function (c) {
      return c.chars > cap;
    }).length;

    var outVal = document.getElementById("fc-max-chars-val");
    if (outVal) {
      outVal.textContent = cap + " chars (editorial flag)";
    }
    var badge = document.getElementById("fc-status-badge");
    if (badge) {
      badge.textContent = "--MAX-CHARS " + cap + " (" + l1Over + " L1 OVER)";
      badge.className = "pmv-badge " + (l1Over === 0 ? "pmv-badge-ok" : "pmv-badge-pu");
    }

    var kpis = document.getElementById("fc-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 / 287 F1-F4", "WHATWG placement 100% clean", "pmv-kpi-val-ok"));
      kpis.appendChild(makeKpi("55 C1 · 15 Pages", "Glued inline-span boundaries", "pmv-kpi-val-rd"));
      kpis.appendChild(makeKpi(l1Over + " L1 > " + cap + "c", "286 caps: p50 99 / p90 165 / max 495", "pmv-kpi-val-pu"));
      kpis.appendChild(makeKpi("1 A1 Advisory", "architecture-map.html:254 unnamed", "pmv-kpi-val-am"));
    }

    // SVG 07: Length Distribution & Top-5 L1 Captions vs Interactive --max-chars
    var slot7 = document.getElementById("fc-dist-svg");
    if (slot7) {
      clearNode(slot7);
      var svg7 = makeSvgRoot(
        560,
        280,
        "svg-pmv-07-figcaption-dist",
        "W198 figcaption length quantiles and top five longest captions against max-chars ceiling",
        "Horizontal bar chart comparing live corpus min 44, p50 99, p90 165, and the five longest case-study captions (328 to 495 chars) against the interactive --max-chars editorial ceiling."
      );
      var left7 = 224;
      var width7 = 200;
      var maxC = 520;
      var tickX7 = left7 + Math.round((cap / maxC) * width7);
      svg7.appendChild(svgEl("line", { x1: tickX7, y1: 18, x2: tickX7, y2: 248, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg7.appendChild(svgEl("text", { x: tickX7, y: 14, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, cap + "c"));

      var bars7 = [
        { label: "Corpus p50 (median)", chars: live.p50_chars, kind: "q" },
        { label: "Corpus p90", chars: live.p90_chars, kind: "q" },
        { label: "zero-flicker-viseme:210", chars: 328, kind: "l1" },
        { label: "rdna4-moe-speculative:193", chars: 348, kind: "l1" },
        { label: "qwen4-3toad-mtp:255", chars: 426, kind: "l1" },
        { label: "qwen4-3toad-mtp:139", chars: 475, kind: "l1" },
        { label: "qwen4-3toad-mtp:330 (max)", chars: 495, kind: "l1" }
      ];
      bars7.forEach(function (b, idx) {
        var y = 26 + idx * 32;
        var bw = Math.max(10, Math.round((b.chars / maxC) * width7));
        var over = b.chars > cap;
        var col = b.kind === "q" ? COLORS.cy : (over ? COLORS.rd : COLORS.em);
        svg7.appendChild(svgEl("text", { x: left7 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, shortLabel(b.label, 28)));
        svg7.appendChild(svgEl("rect", { x: left7, y: y, width: width7, height: 20, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg7.appendChild(svgEl("rect", { x: left7, y: y, width: bw, height: 20, rx: 4, fill: col }));
        svg7.appendChild(svgEl("text", { x: left7 + width7 + 8, y: y + 14, fill: over ? COLORS.rd : COLORS.fg, "font-size": 9.4, "font-family": "monospace" }, b.chars + "c" + (b.kind === "l1" ? (over ? " L1 FAIL" : " PASS") : " (min 44c)")));
      });
      svg7.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "Editorial flag (--max-chars " + cap + "): " + l1Over + " / 5 L1 active | At 500c -> 0 L1 (flag-driven proof)"));
      slot7.appendChild(svg7);
    }

    // SVG 08: Placement vs C1 Glued-Word Breakdown
    var slot8 = document.getElementById("fc-axes-svg");
    if (slot8) {
      clearNode(slot8);
      var svg8 = makeSvgRoot(
        560,
        280,
        "svg-pmv-08-figcaption-laws",
        "W198 figcaption placement pass rate versus C1 glued-word defects by page",
        "Compares zero F1 through F4 placement breaches against the 55 live C1 glued-word errors led by index.html (24), architecture-map.html (18), and 13 walkthrough pages, plus L1 and A1 counts."
      );
      var rows8 = [
        { label: "C1 index.html (glued spans)", val: 24, max: 30, color: COLORS.rd, tag: "24 C1 errors" },
        { label: "C1 architecture-map.html", val: 18, max: 30, color: COLORS.rd, tag: "18 C1 (+1 A1)" },
        { label: "C1 13 Walkthrough/Demo Pages", val: 13, max: 30, color: COLORS.am, tag: "13 C1 (1 each)" },
        { label: "L1 Over --max-chars " + cap, val: l1Over, max: 30, color: l1Over > 0 ? COLORS.pu : COLORS.em, tag: l1Over + " L1 active" },
        { label: "A1 Unnamed <figure> (arch)", val: 1, max: 30, color: COLORS.cy, tag: "1 A1 advisory" },
        { label: "F1-F4 Placement Breaches", val: 0, max: 30, color: COLORS.em, tag: "0 / 287 PASS" }
      ];
      var left8 = 216;
      var width8 = 200;
      rows8.forEach(function (r, idx) {
        var y = 26 + idx * 37;
        var bw = r.val === 0 ? 6 : Math.max(10, Math.round((r.val / r.max) * width8));
        svg8.appendChild(svgEl("text", { x: left8 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(r.label, 30)));
        svg8.appendChild(svgEl("rect", { x: left8, y: y, width: width8, height: 21, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg8.appendChild(svgEl("rect", { x: left8, y: y, width: bw, height: 21, rx: 4, fill: r.color }));
        svg8.appendChild(svgEl("text", { x: left8 + width8 + 8, y: y + 15, fill: COLORS.fg, "font-size": 9.6, "font-family": "monospace" }, r.tag));
      });
      svg8.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.4, "font-family": "monospace" }, "PF-57 dogfoods W198: all 8 <figure>/<figcaption> cards pass F1-F4, C1-C2, L1-L2, A1 (0 findings)"));
      slot8.appendChild(svg8);
    }

    // Table Twin & Export
    var tbody = document.getElementById("fc-tbody");
    var rows = [];
    if (state.fcFilter === "all" || state.fcFilter === "laws") {
      fc.laws.forEach(function (l) {
        if (matchesQuery([l.axis, l.code, l.slug, l.severity, l.detail], state.fcSearch)) {
          var liveCount = l.code === "L1" ? l1Over : l.live_hits;
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.axis + " · " + l.severity.toUpperCase(),
            metric: String(liveCount) + " active",
            detail: l.detail,
            tone: liveCount > 0 ? (l.severity === "error" ? "pmv-tone-err" : "pmv-tone-warn") : "pmv-tone-ok"
          });
        }
      });
    }
    if (state.fcFilter === "all" || state.fcFilter === "glued") {
      fc.glued_and_advisory_pages.forEach(function (g) {
        if (matchesQuery([g.page, g.law, g.severity, g.detail], state.fcSearch)) {
          rows.push({
            provenance: "Live W198 site scan",
            subject: g.page,
            state: g.law + " · " + g.severity,
            metric: g.count + " hit" + (g.count === 1 ? "" : "s"),
            detail: g.detail,
            tone: g.severity === "ERROR" ? "pmv-tone-err" : "pmv-tone-warn"
          });
        }
      });
    }
    if (state.fcFilter === "all" || state.fcFilter === "length") {
      fc.l1_captions.forEach(function (c) {
        if (matchesQuery([c.where, String(c.chars), c.detail], state.fcSearch)) {
          var over = c.chars > cap;
          rows.push({
            provenance: "Live W198 L1 caption",
            subject: c.where,
            state: over ? "L1 OVER (" + cap + "c)" : "PASS <= " + cap + "c",
            metric: c.chars + " chars (" + (over ? "+" + (c.chars - cap) : "OK") + ")",
            detail: c.detail,
            tone: over ? "pmv-tone-err" : "pmv-tone-ok"
          });
        }
      });
    }
    exportRows["figcaption-bounds-readability-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W198 figcaption laws, glued-word pages, or L1 caption rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "pmv-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "pmv-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     Tab Switching, Filters, Sliders & Formula-Safe CSV/JSON Export
     ========================================================================= */
  var TABS = [
    "picture-format-ladder-lab",
    "svg-role-title-conformance-lab",
    "responsive-srcset-sizes-matrix-lab",
    "figcaption-bounds-readability-lab"
  ];

  function activateTab(tabId, moveFocus) {
    state.activeTab = tabId;
    TABS.forEach(function (id) {
      var btn = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
        if (active && moveFocus) {
          btn.focus();
        }
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
  }

  function wireTabs() {
    TABS.forEach(function (id, idx) {
      var btn = document.getElementById("tab-" + id);
      if (!btn) {
        return;
      }
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          activateTab(TABS[(idx + 1) % TABS.length], true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          activateTab(TABS[(idx - 1 + TABS.length) % TABS.length], true);
        } else if (ev.key === "Home") {
          ev.preventDefault();
          activateTab(TABS[0], true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          activateTab(TABS[TABS.length - 1], true);
        }
      });
    });
  }

  function wireChipGroup(attrName, onSelect) {
    var btns = document.querySelectorAll("[" + attrName + "]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        Array.prototype.forEach.call(btns, function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        onSelect(val);
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "picture-format-ladder-lab": "pf-status",
      "svg-role-title-conformance-lab": "sv-status",
      "responsive-srcset-sizes-matrix-lab": "rs-status",
      "figcaption-bounds-readability-lab": "fc-status"
    };
    var btns = document.querySelectorAll("[data-export]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = ["provenance", "subject", "state_or_scope", "metric_or_verdict", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            var line = [
              r.provenance || "",
              r.subject || "",
              r.state || "",
              r.metric || "",
              r.detail || ""
            ];
            lines.push(line.map(safeCsvCell).join(","));
          });
          downloadBlob("pf57-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf57-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function wireControls() {
    wireChipGroup("data-pf-filter", function (v) { state.pfFilter = v; renderView01(); });
    wireChipGroup("data-sv-filter", function (v) { state.svFilter = v; renderView02(); });
    wireChipGroup("data-rs-filter", function (v) { state.rsFilter = v; renderView03(); });
    wireChipGroup("data-fc-filter", function (v) { state.fcFilter = v; renderView04(); });

    var pfSearch = document.getElementById("pf-search");
    if (pfSearch) {
      pfSearch.addEventListener("input", function () { state.pfSearch = pfSearch.value.trim(); renderView01(); });
    }
    var svSearch = document.getElementById("sv-search");
    if (svSearch) {
      svSearch.addEventListener("input", function () { state.svSearch = svSearch.value.trim(); renderView02(); });
    }
    var rsSearch = document.getElementById("rs-search");
    if (rsSearch) {
      rsSearch.addEventListener("input", function () { state.rsSearch = rsSearch.value.trim(); renderView03(); });
    }
    var fcSearch = document.getElementById("fc-search");
    if (fcSearch) {
      fcSearch.addEventListener("input", function () { state.fcSearch = fcSearch.value.trim(); renderView04(); });
    }

    var pfSlider = document.getElementById("pf-rank-cap");
    if (pfSlider) {
      pfSlider.addEventListener("input", function () { state.pfRankCap = Number(pfSlider.value); renderView01(); });
    }
    var svSlider = document.getElementById("sv-density-cap");
    if (svSlider) {
      svSlider.addEventListener("input", function () { state.svDensityCap = Number(svSlider.value); renderView02(); });
    }
    var rsSlider = document.getElementById("rs-viewport");
    if (rsSlider) {
      rsSlider.addEventListener("input", function () { state.rsViewport = Number(rsSlider.value); renderView03(); });
    }
    var fcSlider = document.getElementById("fc-max-chars");
    if (fcSlider) {
      fcSlider.addEventListener("input", function () { state.fcMaxChars = Number(fcSlider.value); renderView04(); });
    }

    ["pmv-pf-form", "pmv-sv-form", "pmv-rs-form", "pmv-fc-form"].forEach(function (fid) {
      var f = document.getElementById(fid);
      if (f) {
        f.addEventListener("submit", function (ev) {
          ev.preventDefault();
        });
      }
    });
  }

  function init() {
    wireTabs();
    wireControls();
    wireExports();
    renderCliDeck("pf-cli-deck", "picture-format-ladder-lab", "pf-status");
    renderCliDeck("sv-cli-deck", "svg-role-title-conformance-lab", "sv-status");
    renderCliDeck("rs-cli-deck", "responsive-srcset-sizes-matrix-lab", "rs-status");
    renderCliDeck("fc-cli-deck", "figcaption-bounds-readability-lab", "fc-status");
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
