/* datalist-dialog-time-output-contrast-lab.js -- PF-54 / W113-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.DATALIST_DIALOG_TIME_OUTPUT_CONTRAST_DATA;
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
    activeTab: "datalist-dialog-aria-lab",
    dlFilter: "all",
    dlSearch: "",
    dlOptionCap: 10,
    toFilter: "all",
    toSearch: "",
    toForTarget: 60,
    atFilter: "all",
    atSearch: "",
    atIdCap: 80,
    hcFilter: "all",
    hcSearch: "",
    hcContrastFloor: 4.5
  };

  var exportRows = {
    "datalist-dialog-aria-lab": [],
    "time-output-binding-lab": [],
    "anchor-target-hygiene-lab": [],
    "headings-css-contrast-lab": []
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
    var card = el("div", "ddt-kpi");
    card.appendChild(el("span", "ddt-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "ddt-kpi-label", label));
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
      var card = el("article", "ddt-cli-card");
      var top = el("div", "ddt-cli-top");
      top.appendChild(el("span", "ddt-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "ddt-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "ddt-cli-prov", cli.provenance));
      card.appendChild(el("p", "ddt-cli-role", cli.role));
      card.appendChild(el("pre", "ddt-cli-cmd", cli.cmd));
      var btn = el("button", "ddt-copy-btn", "Copy CLI");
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
    var td = el("td", "ddt-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  /* =========================================================================
     VIEW 01: <datalist> Option Grammar (W181) & <dialog> ARIA (W182)
     ========================================================================= */
  function renderView01() {
    var dd = DATA.datalist_dialog;
    var w181 = dd.w181_census;
    var w182 = dd.w182_census;
    var cap = state.dlOptionCap;
    var withinCap = w181.dogfood_options_pf54 <= cap;

    var outVal = document.getElementById("dl-option-cap-val");
    if (outVal) {
      outVal.textContent = cap + " options";
    }
    var badge = document.getElementById("dl-status-badge");
    if (badge) {
      badge.textContent = "SUGGESTION CAP: " + cap + " (" + w181.dogfood_options_pf54 + (withinCap ? " DOGFOOD OK)" : " OVER CAP)");
      badge.className = "ddt-badge " + (withinCap ? "ddt-badge-cy" : "ddt-badge-warn");
    }

    var kpis = document.getElementById("dl-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 err / 6 opts", "W181 live (1 dogfooded datalist)", "ddt-kpi-val-ok"));
      kpis.appendChild(makeKpi("13 vs 9 types", "WHATWG list-supporting vs ignored", "ddt-kpi-val-cy"));
      kpis.appendChild(makeKpi(w182.surfaces + " surfaces", "W182 live (2 native + 3 role=dialog)", "ddt-kpi-val-pu"));
      kpis.appendChild(makeKpi("0 err / 1 N8", "W182 videos.html:97 aria-modal adv", "ddt-kpi-val-am"));
    }

    // SVG 01: W181 D1-D9 + Input-Type Support + Dogfood Cap
    var slot1 = document.getElementById("dl-datalist-svg");
    if (slot1) {
      clearNode(slot1);
      var svg1 = makeSvgRoot(
        560,
        280,
        "svg-ddt-01-datalist",
        "W181 datalist law taxonomy and WHATWG input type support chart",
        "Horizontal bar breakdown of W181 D1-D9 errors vs advisories, 13 list-supporting vs 9 list-ignoring input types, and PF-54 dogfooded 6-option datalist against the interactive suggestion cap."
      );
      var bars = [
        { label: "W181 Error Laws (D1/D2/D4/D7/D8/D9)", val: 6, max: 20, color: COLORS.rd, note: "6 blocking laws (rc=1)" },
        { label: "W181 Advisory Laws (D3/D5/D6)", val: 3, max: 20, color: COLORS.am, note: "3 advisories" },
        { label: "WHATWG List-Supporting Types", val: 13, max: 20, color: COLORS.em, note: "13 types (text..color)" },
        { label: "WHATWG List-Ignoring Types (D8)", val: 9, max: 20, color: COLORS.pu, note: "9 types (password..reset)" },
        { label: "PF-54 Dogfooded <datalist> Options", val: w181.dogfood_options_pf54, max: 20, color: withinCap ? COLORS.cy : COLORS.am, note: w181.dogfood_options_pf54 + " / cap " + cap }
      ];
      var left = 230;
      var width = 235;
      var tickX = left + Math.round((cap / 20) * width);
      svg1.appendChild(svgEl("line", { x1: tickX, y1: 22, x2: tickX, y2: 248, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg1.appendChild(svgEl("text", { x: tickX, y: 16, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "cap=" + cap));

      bars.forEach(function (b, i) {
        var y = 34 + i * 44;
        var bw = Math.max(8, Math.round((b.val / b.max) * width));
        svg1.appendChild(svgEl("text", { x: left - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(b.label, 34)));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: width, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 22, rx: 5, fill: b.color }));
        svg1.appendChild(svgEl("text", { x: left + width + 8, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, b.note));
      });
      svg1.appendChild(svgEl("text", { x: 14, y: 266, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Live site pre-PF-54: 137p, 0 datalists, 0 err | PF-54 dogfood: 1 datalist, 6 opts, 0 err/adv"));
      slot1.appendChild(svg1);
    }

    // SVG 02: W182 Dialog Surfaces & AccName 1.2 Funnel
    var slot2 = document.getElementById("dl-dialog-svg");
    if (slot2) {
      clearNode(slot2);
      var svg2 = makeSvgRoot(
        560,
        280,
        "svg-ddt-02-dialog",
        "W182 dialog accessible-name computability and live surface audit",
        "Shows live dialog surfaces on index.html (3 surfaces, 0 advisories) and videos.html (2 surfaces, 1 N8 advisory) alongside the AccName 1.2 name precedence ladder and N1-N9 counts."
      );
      var rows2 = [
        { label: "index.html (1 native + 2 role=dialog)", val: 3, max: 5, color: COLORS.em, tag: "3 labelledby · 0 N1-N9" },
        { label: "videos.html (1 native + 1 role=dialog)", val: 2, max: 5, color: COLORS.am, tag: "2 labelledby · 1 N8 adv" },
        { label: "Total Resolving aria-labelledby", val: 5, max: 5, color: COLORS.cy, tag: "5/5 annunciable (0 N2)" },
        { label: "W182 Error Laws (N1/N2/N4/N9)", val: 0, max: 5, color: COLORS.em, tag: "0 live errors (rc=0)" },
        { label: "W182 Advisory Laws (N3/N5/N6/N7/N8)", val: 1, max: 5, color: COLORS.am, tag: "1 live (N8 line 97)" }
      ];
      var left2 = 228;
      var width2 = 175;
      rows2.forEach(function (r, idx) {
        var y = 30 + idx * 45;
        var bw = r.val === 0 ? 6 : Math.max(12, Math.round((r.val / r.max) * width2));
        svg2.appendChild(svgEl("text", { x: left2 - 8, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(r.label, 34)));
        svg2.appendChild(svgEl("rect", { x: left2, y: y, width: width2, height: 22, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg2.appendChild(svgEl("rect", { x: left2, y: y, width: bw, height: 22, rx: 5, fill: r.color }));
        svg2.appendChild(svgEl("text", { x: left2 + width2 + 8, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace" }, r.tag));
      });
      svg2.appendChild(svgEl("text", { x: 14, y: 266, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "AccName 1.2 order: aria-labelledby > aria-label > native own text | N4/N9 check describedby/details"));
      slot2.appendChild(svg2);
    }

    // Table Twin & Export
    var tbody = document.getElementById("dl-tbody");
    var rows = [];
    if (state.dlFilter === "all" || state.dlFilter === "live") {
      dd.live_surfaces.forEach(function (s) {
        if (matchesQuery([s.page, s.status, s.detail], state.dlSearch)) {
          rows.push({
            provenance: "Live W182 site scan",
            subject: s.page,
            state: s.status,
            hits: s.surfaces + " surfaces",
            detail: s.detail,
            tone: s.advisories ? "ddt-tone-warn" : "ddt-tone-ok"
          });
        }
      });
    }
    if (state.dlFilter === "all" || state.dlFilter === "w181") {
      dd.w181_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.dlSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            hits: String(l.live_hits) + " live",
            detail: l.detail,
            tone: l.severity === "error" ? "ddt-tone-err" : "ddt-tone-warn"
          });
        }
      });
    }
    if (state.dlFilter === "all" || state.dlFilter === "w182") {
      dd.w182_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.dlSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            hits: String(l.live_hits) + " live",
            detail: l.detail,
            tone: l.live_hits > 0 ? "ddt-tone-warn" : (l.severity === "error" ? "ddt-tone-err" : "ddt-tone-info")
          });
        }
      });
    }
    exportRows["datalist-dialog-aria-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W181/W182 laws or live surfaces match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "ddt-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.hits, cls: "ddt-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 02: <time datetime> ISO-8601 (W183) & <output for> Binding (W184)
     ========================================================================= */
  function renderView02() {
    var to = DATA.time_output;
    var targetPct = state.toForTarget;
    var pagesPass = to.live_output_pages.filter(function (p) {
      return p.outputs > 0 && Math.round((p.with_for / p.outputs) * 100) >= targetPct;
    }).length;

    var outVal = document.getElementById("to-for-target-val");
    if (outVal) {
      outVal.textContent = targetPct + "% min";
    }
    var badge = document.getElementById("to-status-badge");
    if (badge) {
      badge.textContent = "FOR-BIND GATE: " + targetPct + "% (" + pagesPass + " / " + to.live_output_pages.length + " PAGES PASS)";
      badge.className = "ddt-badge " + (pagesPass >= 4 ? "ddt-badge-pu" : "ddt-badge-warn");
    }

    var kpis = document.getElementById("to-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("0 err / 1 date", "W183 live (PF-54 2026-12-25)", "ddt-kpi-val-ok"));
      kpis.appendChild(makeKpi("30+4 outputs", "W184 live (7 pre-PF-54 + PF-54)", "ddt-kpi-val-cy"));
      kpis.appendChild(makeKpi("21 / 34 for=", "Explicit IDREF binding (61.8%)", "ddt-kpi-val-pu"));
      kpis.appendChild(makeKpi("30 O5 / 4 clean", "Pre-PF-54 no-form vs PF-54 form", "ddt-kpi-val-am"));
    }

    // SVG 03: W183 Datetime Grammar & Law Split
    var slot3 = document.getElementById("to-time-svg");
    if (slot3) {
      clearNode(slot3);
      var svg3 = makeSvgRoot(
        560,
        280,
        "svg-ddt-03-time",
        "W183 HTML datetime ISO-8601 grammar forms and T1-T8 law classification",
        "Visualizes the 7 accepted WHATWG datetime string grammar shapes alongside W183 error laws T1-T4 and advisory laws T5-T8."
      );
      var forms = [
        { name: "Date", ex: "2026-12-25", rule: "Dogfooded on PF-54", color: COLORS.em },
        { name: "Global DT", ex: "2026-12-25T16:00:00Z", rule: "Canonical RFC 3339", color: COLORS.em },
        { name: "ISO Week", ex: "2026-W52", rule: "T2 checks 52 vs 53 wks", color: COLORS.cy },
        { name: "Duration", ex: "PT15M / P3D", rule: "T1 rejects PT1.5H", color: COLORS.cy },
        { name: "Naive Local", ex: "2026-12-25T16:00", rule: "T7 advisory (no offset)", color: COLORS.am },
        { name: "Space + z", ex: "2026-12-25 16:00z", rule: "T6 advisory (noncanon)", color: COLORS.am },
        { name: "Bad Instant", ex: "2023-02-29 / +0530", rule: "T2 / T1 error (rc=1)", color: COLORS.rd }
      ];
      forms.forEach(function (f, idx) {
        var y = 18 + idx * 34;
        svg3.appendChild(svgEl("rect", { x: 14, y: y, width: 532, height: 27, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg3.appendChild(svgEl("rect", { x: 14, y: y, width: 6, height: 27, rx: 3, fill: f.color }));
        svg3.appendChild(svgEl("text", { x: 28, y: y + 17, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "font-family": "sans-serif" }, f.name));
        svg3.appendChild(svgEl("text", { x: 120, y: y + 17, fill: f.color, "font-size": 10.5, "font-family": "monospace" }, f.ex));
        svg3.appendChild(svgEl("text", { x: 332, y: y + 17, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, f.rule));
      });
      svg3.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "W183 live: 0 errors, 0 advisories | Tags: <time>, <del>, <ins> (T5 flags foreign datetime)"));
      slot3.appendChild(svg3);
    }

    // SVG 04: W184 Live <output> Per-Page Explicit for= Ratio vs Gate
    var slot4 = document.getElementById("to-output-svg");
    if (slot4) {
      clearNode(slot4);
      var svg4 = makeSvgRoot(
        560,
        280,
        "svg-ddt-04-output",
        "W184 live output for-binding coverage across 8 portfolio pages",
        "Horizontal bar chart comparing explicit output[for] coverage percentage across 7 pre-PF-54 pages and PF-54 against the interactive target gate slider."
      );
      var left4 = 218;
      var width4 = 225;
      var gateX = left4 + Math.round((targetPct / 100) * width4);
      svg4.appendChild(svgEl("line", { x1: gateX, y1: 18, x2: gateX, y2: 248, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg4.appendChild(svgEl("text", { x: gateX, y: 13, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "gate=" + targetPct + "%"));

      to.live_output_pages.forEach(function (p, idx) {
        var y = 24 + idx * 28;
        var pct = p.outputs ? Math.round((p.with_for / p.outputs) * 100) : 0;
        var pass = pct >= targetPct;
        var bw = pct === 0 ? 6 : Math.max(8, Math.round((pct / 100) * width4));
        var col = p.form_associated > 0 ? COLORS.em : (pass ? COLORS.cy : COLORS.am);
        svg4.appendChild(svgEl("text", { x: left4 - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "font-family": "monospace", "text-anchor": "end" }, shortLabel(p.page.replace(".html", ""), 30)));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: width4, height: 19, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg4.appendChild(svgEl("rect", { x: left4, y: y, width: bw, height: 19, rx: 4, fill: col }));
        svg4.appendChild(svgEl("text", { x: left4 + width4 + 8, y: y + 13, fill: COLORS.fg, "font-size": 9.5, "font-family": "monospace" }, p.with_for + "/" + p.outputs + " (" + (p.o5_advisories ? p.o5_advisories + " O5" : "0 O5") + ")"));
      });
      svg4.appendChild(svgEl("text", { x: 14, y: 268, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Green: form-associated (0 O5) | Cyan: 100% explicit for= | Amber: omitted for= + O5"));
      slot4.appendChild(svg4);
    }

    // Table Twin & Export
    var tbody = document.getElementById("to-tbody");
    var rows = [];
    if (state.toFilter === "all" || state.toFilter === "w183") {
      to.w183_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.sample, l.detail], state.toSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: l.sample,
            detail: l.detail,
            tone: l.severity === "error" ? "ddt-tone-err" : "ddt-tone-warn"
          });
        }
      });
    }
    if (state.toFilter === "all" || state.toFilter === "w184") {
      to.w184_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.severity, l.detail], state.toSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            state: l.severity.toUpperCase(),
            metric: String(l.live_hits) + " live",
            detail: l.detail,
            tone: l.live_hits > 0 ? "ddt-tone-warn" : (l.severity === "error" ? "ddt-tone-err" : "ddt-tone-info")
          });
        }
      });
    }
    if (state.toFilter === "all" || state.toFilter === "pages") {
      to.live_output_pages.forEach(function (p) {
        var pct = p.outputs ? Math.round((p.with_for / p.outputs) * 100) : 0;
        var pass = pct >= targetPct;
        if (matchesQuery([p.page, p.provenance, String(p.outputs)], state.toSearch)) {
          rows.push({
            provenance: p.provenance,
            subject: p.page,
            state: (pass ? "PASS " : "BELOW ") + pct + "% for=",
            metric: p.outputs + " out / " + p.o5_advisories + " O5",
            detail: p.form_associated > 0
              ? "All " + p.form_associated + " slider outputs wrapped in <form> with explicit for= (0 O1-O8)."
              : p.with_for + " explicit for= tokens, 0 form-associated (" + p.o5_advisories + " O5 advisories, 0 errors).",
            tone: p.o5_advisories === 0 ? "ddt-tone-ok" : (pass ? "ddt-tone-info" : "ddt-tone-warn")
          });
        }
      });
    }
    exportRows["time-output-binding-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W183/W184 laws or output pages match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "ddt-mono" },
            { text: r.subject, code: true },
            { text: r.state, cls: r.tone },
            { text: r.metric, cls: "ddt-mono" },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 03: Anchor-Target & Duplicate-ID Hygiene (W329) + OG/Twitter Parity
     ========================================================================= */
  function renderView03() {
    var ah = DATA.anchor_hygiene;
    var c = ah.w329_census;
    var og = ah.og_twitter_census;
    var cap = state.atIdCap;
    var overCap = ah.top_id_pages.filter(function (p) {
      return p.ids > cap;
    }).length;

    var outVal = document.getElementById("at-id-cap-val");
    if (outVal) {
      outVal.textContent = cap + " IDs";
    }
    var badge = document.getElementById("at-status-badge");
    if (badge) {
      badge.textContent = "ID CEILING: " + cap + " (" + overCap + " / 10 OVER)";
      badge.className = "ddt-badge " + (overCap === 0 ? "ddt-badge-ok" : "ddt-badge-warn");
    }

    var kpis = document.getElementById("at-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi(c.ids.toLocaleString() + " IDs", "W329 live unique across " + c.pages + " pages", "ddt-kpi-val-ok"));
      kpis.appendChild(makeKpi(c.frag_refs + " #frags", c.href_refs.toLocaleString() + " hrefs · 0 bare # · 0 <a name>", "ddt-kpi-val-cy"));
      kpis.appendChild(makeKpi("0 D1 / 0 D2", "0 duplicate IDs · 0 shadowed <a name>", "ddt-kpi-val-ok"));
      kpis.appendChild(makeKpi(og.png_1200x630 + " PNG OG", "1200x630 cards + " + og.webp_16x9 + " WEBP · 0 TW err", "ddt-kpi-val-pu"));
    }

    // SVG 05: Top-10 ID-Dense Pages vs Ceiling Slider
    var slot5 = document.getElementById("at-anchor-svg");
    if (slot5) {
      clearNode(slot5);
      var svg5 = makeSvgRoot(
        560,
        290,
        "svg-ddt-05-anchor",
        "W329 top 10 ID-dense pages and fragment links",
        "Horizontal bar chart of the 10 most ID-dense portfolio HTML pages (67 to 121 unique IDs each) compared against the interactive per-page ID density alert ceiling."
      );
      var left5 = 198;
      var width5 = 248;
      var maxId = 130;
      var capX = left5 + Math.round((cap / maxId) * width5);
      svg5.appendChild(svgEl("line", { x1: capX, y1: 18, x2: capX, y2: 266, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg5.appendChild(svgEl("text", { x: capX, y: 13, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, "cap=" + cap));

      ah.top_id_pages.forEach(function (p, idx) {
        var y = 22 + idx * 24;
        var bw = Math.max(8, Math.round((p.ids / maxId) * width5));
        var col = p.ids > cap ? COLORS.am : COLORS.em;
        svg5.appendChild(svgEl("text", { x: left5 - 8, y: y + 13, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace", "text-anchor": "end" }, shortLabel(p.page.replace(".html", ""), 26)));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: width5, height: 17, rx: 4, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg5.appendChild(svgEl("rect", { x: left5, y: y, width: bw, height: 17, rx: 4, fill: col }));
        svg5.appendChild(svgEl("text", { x: left5 + width5 + 8, y: y + 12, fill: COLORS.fg, "font-size": 9.3, "font-family": "monospace" }, p.ids + " IDs · " + p.frags + "#"));
      });
      svg5.appendChild(svgEl("text", { x: 14, y: 281, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Live W329 census: 137 pages, 4,083 IDs, 311 #frag refs, 0 D1/D2/A1/A2 (clean: true)"));
      slot5.appendChild(svg5);
    }

    // SVG 06: W329 Laws + OG/Twitter Asset Spec
    var slot6 = document.getElementById("at-og-svg");
    if (slot6) {
      clearNode(slot6);
      var svg6 = makeSvgRoot(
        560,
        290,
        "svg-ddt-06-og-hygiene",
        "W329 anchor hygiene laws and OG/Twitter card asset breakdown",
        "Summarizes W329 D1/D2/A1/A2 zero-hit clean status alongside live OG-image asset dimensions (64 PNG 1200x630 and 27 WEBP) and Twitter card fallback counts."
      );
      var cards = [
        { label: "W329 D1 duplicate_id", val: 0, max: 137, color: COLORS.em, note: "0 errors (4,083 unique)" },
        { label: "W329 D2 name_shadowed_by_id", val: 0, max: 137, color: COLORS.em, note: "0 errors (0 <a name>)" },
        { label: "W329 A1/A2 invalid/dup name", val: 0, max: 137, color: COLORS.em, note: "0 advisories (--strict OK)" },
        { label: "OG PNG 1200x630 Hi-Res Cards", val: og.png_1200x630, max: 137, color: COLORS.cy, note: og.png_1200x630 + " assets (1.90:1)" },
        { label: "OG WEBP 16:9 Video Posters", val: og.webp_16x9, max: 137, color: COLORS.pu, note: og.webp_16x9 + " assets (0 G4-G9)" },
        { label: "Twitter Card M1-M4 Clean", val: 136, max: 137, color: COLORS.em, note: "0 err · 33 fallback adv" }
      ];
      var left6 = 205;
      var width6 = 185;
      cards.forEach(function (item, idx) {
        var y = 24 + idx * 40;
        var bw = item.val === 0 ? 6 : Math.max(10, Math.round((item.val / item.max) * width6));
        svg6.appendChild(svgEl("text", { x: left6 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(item.label, 30)));
        svg6.appendChild(svgEl("rect", { x: left6, y: y, width: width6, height: 21, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg6.appendChild(svgEl("rect", { x: left6, y: y, width: bw, height: 21, rx: 5, fill: item.color }));
        svg6.appendChild(svgEl("text", { x: left6 + width6 + 8, y: y + 14, fill: COLORS.fg, "font-size": 9.5, "font-family": "monospace" }, item.note));
      });
      svg6.appendChild(svgEl("text", { x: 14, y: 280, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "Note: 1 site-wide G1 og_meta_missing is owner-gated site/page.html (untouched by PF-54)."));
      slot6.appendChild(svg6);
    }

    // Table Twin & Export
    var tbody = document.getElementById("at-tbody");
    var rows = [];
    if (state.atFilter === "all" || state.atFilter === "laws") {
      ah.w329_laws.forEach(function (l) {
        if (matchesQuery([l.code, l.slug, l.blast_radius, l.detail], state.atSearch)) {
          rows.push({
            provenance: l.provenance,
            subject: l.code + " " + l.slug,
            metric: l.blast_radius,
            status: "0 live (" + l.severity + ")",
            detail: l.detail,
            tone: l.severity === "error" ? "ddt-tone-err" : "ddt-tone-warn"
          });
        }
      });
    }
    if (state.atFilter === "all" || state.atFilter === "pages") {
      ah.top_id_pages.forEach(function (p) {
        var over = p.ids > cap;
        if (matchesQuery([p.page, String(p.ids), String(p.frags)], state.atSearch)) {
          rows.push({
            provenance: "Live W329 site scan",
            subject: p.page,
            metric: p.ids + " IDs / " + p.frags + " #frags",
            status: over ? "OVER CAP (" + cap + ")" : "WITHIN CAP",
            detail: p.hrefs + " total hrefs scanned; 0 duplicate IDs, 0 shadowed <a name>, 0 whitespace IDs.",
            tone: over ? "ddt-tone-warn" : "ddt-tone-ok"
          });
        }
      });
    }
    if (state.atFilter === "all" || state.atFilter === "og") {
      var ogRows = [
        {
          provenance: "Live check_og_image_dims",
          subject: "og:image 1200x630 PNGs",
          metric: og.png_1200x630 + " / " + og.unique_assets + " assets",
          status: "CLEAN (1.90:1)",
          detail: "All 64 PNG social cards meet hi-res 1200x630 spec; PF-54 adds a 65th verified 1200x630 PNG card.",
          tone: "ddt-tone-ok"
        },
        {
          provenance: "Live check_og_image_dims",
          subject: "og:image G1 site finding",
          metric: "1 G1 (page.html)",
          status: "OWNER-GATED",
          detail: og.og_error_detail + "; all 136 other pages ship resolvable crawler-safe og:image assets.",
          tone: "ddt-tone-warn"
        },
        {
          provenance: "Live check_og_twitter_meta",
          subject: "Twitter M1-M4 & Canonical",
          metric: "0 findings / 33 adv",
          status: "PASS (rc=0)",
          detail: "137 scanned (1 fragment skipped): 0 errors; 33 fallback advisories (11 title, 11 desc, 11 image).",
          tone: "ddt-tone-ok"
        }
      ];
      ogRows.forEach(function (r) {
        if (matchesQuery([r.subject, r.metric, r.status, r.detail], state.atSearch)) {
          rows.push(r);
        }
      });
    }
    exportRows["anchor-target-hygiene-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No W329 anchor hygiene or OG/Twitter rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "ddt-mono" },
            { text: r.subject, code: true },
            { text: r.metric, cls: "ddt-mono" },
            { text: r.status, cls: r.tone },
            { text: r.detail }
          ]);
        });
      }
    }
  }

  /* =========================================================================
     VIEW 04: Heading Hierarchy (W177), CSS Custom Props (W176) & Contrast (W162)
     ========================================================================= */
  function renderView04() {
    var hc = DATA.headings_css_contrast;
    var w177 = hc.w177_census;
    var w176 = hc.w176_census;
    var w162 = hc.w162_census;
    var floor = state.hcContrastFloor;

    var passSample = w162.sampled_dark_pairs.filter(function (p) {
      return p.ratio >= floor;
    }).length;
    var tierLabel = floor >= 7.0 ? "AAA" : (floor >= 4.5 ? "AA" : "UI");

    var outVal = document.getElementById("hc-contrast-floor-val");
    if (outVal) {
      outVal.textContent = floor.toFixed(1) + ":1 (" + tierLabel + ")";
    }
    var badge = document.getElementById("hc-status-badge");
    if (badge) {
      badge.textContent = "FLOOR: " + floor.toFixed(1) + ":1 " + tierLabel + " (" + passSample + " / " + w162.sampled_dark_pairs.length + " PASS)";
      badge.className = "ddt-badge " + (passSample >= 11 ? "ddt-badge-cy" : "ddt-badge-warn");
    }

    var kpis = document.getElementById("hc-kpis");
    if (kpis) {
      clearNode(kpis);
      kpis.appendChild(makeKpi("178 / 178 PASS", "W162 style.css text SC 1.4.3 (0 err)", "ddt-kpi-val-ok"));
      kpis.appendChild(makeKpi("196 UI hairlines", "W162 SC 1.4.11 borders (--advisory-ui)", "ddt-kpi-val-am"));
      kpis.appendChild(makeKpi("109 / 137 clean", "W177 headings (56 viol on 28 pages)", "ddt-kpi-val-cy"));
      kpis.appendChild(makeKpi("1,184 / 1,192", "W176 CSS vars used (99.3%, 8 U1)", "ddt-kpi-val-pu"));
    }

    // SVG 07: W162 Dark Contrast Ratios vs Interactive WCAG Floor
    var slot7 = document.getElementById("hc-contrast-svg");
    if (slot7) {
      clearNode(slot7);
      var svg7 = makeSvgRoot(
        560,
        320,
        "svg-ddt-07-contrast",
        "W162 site/style.css dark-theme contrast ratios against interactive WCAG floor",
        "Horizontal bar chart of 14 real dark-theme pairs from site/style.css ranging from 1.16:1 hairline borders to 16.55:1 body text compared against the interactive contrast floor slider."
      );
      var left7 = 166;
      var width7 = 285;
      var maxRatio = 17.0;
      var floorX = left7 + Math.round((floor / maxRatio) * width7);
      svg7.appendChild(svgEl("line", { x1: floorX, y1: 18, x2: floorX, y2: 298, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "4 3" }));
      svg7.appendChild(svgEl("text", { x: floorX, y: 13, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace", "text-anchor": "middle" }, floor.toFixed(1) + ":1"));

      w162.sampled_dark_pairs.forEach(function (p, idx) {
        var y = 20 + idx * 20;
        var bw = Math.max(8, Math.round((p.ratio / maxRatio) * width7));
        var pass = p.ratio >= floor;
        var col = pass ? (p.criterion === "ui" ? COLORS.cy : COLORS.em) : COLORS.rd;
        svg7.appendChild(svgEl("text", { x: left7 - 8, y: y + 11, fill: COLORS.fg2, "font-size": 9.2, "font-family": "monospace", "text-anchor": "end" }, shortLabel(p.selector, 22)));
        svg7.appendChild(svgEl("rect", { x: left7, y: y, width: width7, height: 14, rx: 3, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg7.appendChild(svgEl("rect", { x: left7, y: y, width: bw, height: 14, rx: 3, fill: col }));
        svg7.appendChild(svgEl("text", { x: left7 + width7 + 8, y: y + 11, fill: COLORS.fg, "font-size": 9, "font-family": "monospace" }, p.ratio.toFixed(2) + ":1 " + p.criterion));
      });
      svg7.appendChild(svgEl("text", { x: 14, y: 312, fill: COLORS.fg3, "font-size": 9.3, "font-family": "monospace" }, "Dark min text: 4.96:1 (.fc-num) | Light min text: 4.79:1 | Print min text: 4.79:1 | 84 translucent unresolved"));
      slot7.appendChild(svg7);
    }

    // SVG 08: W177 Heading/Landmark Violations & W176 CSS Custom Properties
    var slot8 = document.getElementById("hc-headings-svg");
    if (slot8) {
      clearNode(slot8);
      var svg8 = makeSvgRoot(
        560,
        320,
        "svg-ddt-08-headings-css",
        "W177 heading and landmark violations alongside W176 CSS custom property audit",
        "Combines the 56 live W177 heading and landmark violations (26 nav_missing, 22 main_missing, 4 h1_missing, 2 h1_multiple, 2 heading_skip) with W176 CSS custom property utilization (99.3% used, 8 U1 unused, 18 A1 cross-file duplicates)."
      );
      var items8 = [
        { label: "W177 nav_missing (H3)", val: 26, max: 30, color: COLORS.am, note: "26 pages" },
        { label: "W177 main_missing (H3)", val: 22, max: 30, color: COLORS.am, note: "22 pages" },
        { label: "W177 h1_missing (H1)", val: 4, max: 30, color: COLORS.rd, note: "4 pages" },
        { label: "W177 h1_multiple (H1)", val: 2, max: 30, color: COLORS.rd, note: "2 pages" },
        { label: "W177 heading_skip (H2)", val: 2, max: 30, color: COLORS.rd, note: "2 h1->h3 skips" },
        { label: "W176 Unused Tokens (U1)", val: 8, max: 30, color: COLORS.pu, note: "8 / 1,192 (0.7%)" },
        { label: "W176 Cross-File Dups (A1)", val: 18, max: 30, color: COLORS.cy, note: "18 advisories" },
        { label: "PF-54 Dogfooded Audit", val: 21, max: 30, color: COLORS.em, note: "21/21 vars · 0 W177" }
      ];
      var left8 = 186;
      var width8 = 235;
      items8.forEach(function (it, idx) {
        var y = 20 + idx * 34;
        var bw = Math.max(10, Math.round((it.val / it.max) * width8));
        svg8.appendChild(svgEl("text", { x: left8 - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "sans-serif", "text-anchor": "end" }, shortLabel(it.label, 27)));
        svg8.appendChild(svgEl("rect", { x: left8, y: y, width: width8, height: 21, rx: 5, fill: COLORS.panel2, stroke: COLORS.grid }));
        svg8.appendChild(svgEl("rect", { x: left8, y: y, width: bw, height: 21, rx: 5, fill: it.color }));
        svg8.appendChild(svgEl("text", { x: left8 + width8 + 8, y: y + 14, fill: COLORS.fg, "font-size": 9.8, "font-family": "monospace" }, it.note));
      });
      svg8.appendChild(svgEl("text", { x: 14, y: 308, fill: COLORS.fg3, "font-size": 9.3, "font-family": "monospace" }, "W176 live: 73 CSS, 137 HTML, 13,355 var() refs | W177 live: 109/137 clean (79.6%)"));
      slot8.appendChild(svg8);
    }

    // Table Twin & Export
    var tbody = document.getElementById("hc-tbody");
    var rows = [];
    if (state.hcFilter === "all" || state.hcFilter === "contrast") {
      w162.sampled_dark_pairs.forEach(function (p) {
        var pass = p.ratio >= floor;
        if (matchesQuery([p.selector, p.criterion, p.fg, p.bg, p.detail], state.hcSearch)) {
          rows.push({
            provenance: "Live W162 style.css",
            subject: p.selector,
            metric: p.ratio.toFixed(2) + ":1 (" + p.fg_hex + " / " + p.bg_hex + ")",
            verdict: (pass ? "PASS >= " : "BELOW ") + floor.toFixed(1) + ":1",
            detail: "[" + p.criterion.toUpperCase() + "] " + p.fg + " on " + p.bg + " \u2014 " + p.detail,
            tone: pass ? "ddt-tone-ok" : "ddt-tone-err"
          });
        }
      });
    }
    if (state.hcFilter === "all" || state.hcFilter === "headings") {
      w177.by_kind.forEach(function (h) {
        if (matchesQuery([h.kind, h.law, h.detail], state.hcSearch)) {
          rows.push({
            provenance: "Live W177 site scan",
            subject: h.law + " " + h.kind,
            metric: h.count + " violations",
            verdict: "AUDIT FINDING",
            detail: h.detail,
            tone: h.law === "H3" ? "ddt-tone-warn" : "ddt-tone-err"
          });
        }
      });
    }
    if (state.hcFilter === "all" || state.hcFilter === "cssvars") {
      w176.unused_tokens.forEach(function (u) {
        if (matchesQuery([u.token, u.source, u.detail], state.hcSearch)) {
          rows.push({
            provenance: "Live W176 CSS scan",
            subject: u.token,
            metric: u.files + (u.files === 1 ? " file" : " files") + " (0 refs)",
            verdict: "U1 UNUSED",
            detail: u.source + " \u2014 " + u.detail,
            tone: "ddt-tone-warn"
          });
        }
      });
    }
    exportRows["headings-css-contrast-lab"] = rows;

    if (tbody) {
      clearNode(tbody);
      if (!rows.length) {
        appendEmptyRow(tbody, 5, "No contrast, heading, or CSS custom-property rows match the active filter.");
      } else {
        rows.forEach(function (r) {
          appendTableRow(tbody, [
            { text: r.provenance, cls: "ddt-mono" },
            { text: r.subject, code: true },
            { text: r.metric, cls: "ddt-mono" },
            { text: r.verdict, cls: r.tone },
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
    "datalist-dialog-aria-lab",
    "time-output-binding-lab",
    "anchor-target-hygiene-lab",
    "headings-css-contrast-lab"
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
      "datalist-dialog-aria-lab": "dl-status",
      "time-output-binding-lab": "to-status",
      "anchor-target-hygiene-lab": "at-status",
      "headings-css-contrast-lab": "hc-status"
    };
    var btns = document.querySelectorAll("[data-export]");
    Array.prototype.forEach.call(btns, function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = ["provenance", "subject", "state_or_metric", "hits_or_verdict", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            var line = [
              r.provenance || "",
              r.subject || "",
              r.state || r.metric || "",
              r.hits || r.status || r.verdict || "",
              r.detail || ""
            ];
            lines.push(line.map(safeCsvCell).join(","));
          });
          downloadBlob("pf54-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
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
          downloadBlob("pf54-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON rows.");
        }
      });
    });
  }

  function wireControls() {
    wireChipGroup("data-dl-filter", function (v) { state.dlFilter = v; renderView01(); });
    wireChipGroup("data-to-filter", function (v) { state.toFilter = v; renderView02(); });
    wireChipGroup("data-at-filter", function (v) { state.atFilter = v; renderView03(); });
    wireChipGroup("data-hc-filter", function (v) { state.hcFilter = v; renderView04(); });

    var dlSearch = document.getElementById("dl-search");
    if (dlSearch) {
      dlSearch.addEventListener("input", function () { state.dlSearch = dlSearch.value.trim(); renderView01(); });
    }
    var toSearch = document.getElementById("to-search");
    if (toSearch) {
      toSearch.addEventListener("input", function () { state.toSearch = toSearch.value.trim(); renderView02(); });
    }
    var atSearch = document.getElementById("at-search");
    if (atSearch) {
      atSearch.addEventListener("input", function () { state.atSearch = atSearch.value.trim(); renderView03(); });
    }
    var hcSearch = document.getElementById("hc-search");
    if (hcSearch) {
      hcSearch.addEventListener("input", function () { state.hcSearch = hcSearch.value.trim(); renderView04(); });
    }

    var dlSlider = document.getElementById("dl-option-cap");
    if (dlSlider) {
      dlSlider.addEventListener("input", function () { state.dlOptionCap = Number(dlSlider.value); renderView01(); });
    }
    var toSlider = document.getElementById("to-for-target");
    if (toSlider) {
      toSlider.addEventListener("input", function () { state.toForTarget = Number(toSlider.value); renderView02(); });
    }
    var atSlider = document.getElementById("at-id-cap");
    if (atSlider) {
      atSlider.addEventListener("input", function () { state.atIdCap = Number(atSlider.value); renderView03(); });
    }
    var hcSlider = document.getElementById("hc-contrast-floor");
    if (hcSlider) {
      hcSlider.addEventListener("input", function () { state.hcContrastFloor = Number(hcSlider.value); renderView04(); });
    }

    // Prevent Enter key inside slider forms from reloading page
    ["ddt-dl-form", "ddt-to-form", "ddt-at-form", "ddt-hc-form"].forEach(function (fid) {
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
    renderCliDeck("dl-cli-deck", "datalist-dialog-aria-lab", "dl-status");
    renderCliDeck("to-cli-deck", "time-output-binding-lab", "to-status");
    renderCliDeck("at-cli-deck", "anchor-target-hygiene-lab", "at-status");
    renderCliDeck("hc-cli-deck", "headings-css-contrast-lab", "hc-status");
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
