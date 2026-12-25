/* casestudy-jsonld-atom-syndication-lab.js -- PF-49 / W103-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.CASESTUDY_JSONLD_ATOM_DATA;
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
    activeTab: "jsonld-schema-lab",
    jlFilter: "all",
    jlSearch: "",
    jlHeadlineCap: 110,
    ogFilter: "all",
    ogSearch: "",
    ogTitleCap: 60,
    mdFilter: "all",
    mdSearch: "",
    mdMinWords: 1000,
    asFilter: "all",
    asSearch: "",
    asSummaryCap: 240
  };

  var exportRows = {
    "jsonld-schema-lab": [],
    "og-social-studio-lab": [],
    "markdown-template-deck-lab": [],
    "atom-sitemap-parity-lab": []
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

  function truncateWordBoundary(text, cap) {
    var t = String(text || "");
    if (cap <= 0 || t.length <= cap) {
      return { shown: t, truncated: false };
    }
    var slice = t.slice(0, cap);
    var sp = slice.lastIndexOf(" ");
    if (sp >= Math.floor(cap * 0.7)) {
      slice = slice.slice(0, sp);
    }
    return { shown: slice + "\u2026", truncated: true };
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
    var card = el("div", "csa-kpi");
    card.appendChild(el("span", "csa-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "csa-kpi-label", label));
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
    return svg;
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

  function appendTableRow(tbody, cells) {
    var tr = el("tr");
    cells.forEach(function (c) {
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

  function renderCliDeck(gridId, viewId, statusId) {
    var grid = document.getElementById(gridId);
    if (!grid) {
      return;
    }
    clearNode(grid);
    var items = DATA.clis.filter(function (c) {
      return c.view === viewId;
    });
    items.forEach(function (cli) {
      var card = el("article", "csa-cli-card");
      var top = el("div", "csa-cli-top");
      top.appendChild(el("span", "csa-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "csa-cli-size", cli.lines + "L \u00b7 " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("p", "csa-cli-role", cli.role));
      card.appendChild(el("span", "csa-cli-prov", cli.provenance));
      card.appendChild(el("pre", "csa-cli-cmd", cli.cmd));
      var btn = el("button", "csa-copy-btn", "Copy CLI");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(cli.cmd).then(function () {
            announce(statusId, "Copied " + cli.name + " command.");
          }, function () {
            announce(statusId, "Clipboard unavailable; command shown in card.");
          });
        } else {
          announce(statusId, "Copy command directly from " + cli.name + " card.");
        }
      });
      card.appendChild(btn);
      grid.appendChild(card);
    });
  }

  /* ================= VIEW 01: Case-Study JSON-LD, Article & Breadcrumb Schema ================= */
  function renderJsonldSchema() {
    var cfg = DATA.jsonld_schema;
    var q = state.jlSearch.trim().toLowerCase();
    var cap = state.jlHeadlineCap;

    var liveArticles = cfg.records.filter(function (r) {
      return r.group === "article";
    });
    var withinCap = liveArticles.filter(function (r) {
      return r.headline_len <= cap;
    }).length;

    var badge = document.getElementById("jl-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + "c -> " + withinCap + "/" + liveArticles.length + " FIT";
    }

    var kpis = document.getElementById("jl-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("1 / 49 Clean", "Live check_article_ld.py (66 findings, 4 adv)", "csa-kpi-val--am"));
    kpis.appendChild(makeKpi("2 / 2 Clean", "Live check_breadcrumb_list.py (100% HTTPS)", "csa-kpi-val--ok"));
    kpis.appendChild(makeKpi(withinCap + " / " + liveArticles.length + " Fit", "Sampled Article headlines <= " + cap + " chars", withinCap >= 6 ? "csa-kpi-val--ok" : "csa-kpi-val--rd"));
    kpis.appendChild(makeKpi("21 Laws", "build_case_study_jsonld.py (\\u003c + roundtrip)", "csa-kpi-val--cy"));

    renderJsonldLawsSvg(cfg);
    renderJsonldHeadlinesSvg(liveArticles, cap);

    var filtered = cfg.records.filter(function (r) {
      if (state.jlFilter !== "all" && r.group !== state.jlFilter) {
        return false;
      }
      if (q) {
        var hay = (r.source + " " + r.target + " " + r.schema_type + " " + r.laws + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["jsonld-schema-lab"] = filtered.map(function (r) {
      var hlVerdict = r.headline_len > 0 ? (r.headline_len + "c (" + (r.headline_len <= cap ? "OK" : "+" + (r.headline_len - cap) + " over") + ")") : "N/A";
      return {
        provenance: r.source,
        target: r.target,
        schema_type: r.schema_type,
        headline: hlVerdict,
        verdict: r.laws,
        detail: r.detail
      };
    });

    var tbody = document.getElementById("jl-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "csa-empty", "No matching JSON-LD Article or BreadcrumbList rows.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        var hlText = r.headline_len > 0 ? (r.headline_len + "c" + (r.headline_len > cap ? " (>" + cap + ")" : "")) : "\u2014";
        var tone = r.severity === "ok" ? "csa-tone-ok" : (r.severity === "warn" ? "csa-tone-warn" : "csa-tone-err");
        if (r.group === "article" && r.headline_len > cap && r.severity === "ok") {
          tone = "csa-tone-warn";
        }
        appendTableRow(tbody, [
          { text: r.source },
          { text: r.target, code: true },
          { text: r.schema_type, cls: "csa-mono" },
          { text: hlText, cls: "csa-mono" },
          { text: r.laws, cls: tone },
          { text: r.detail }
        ]);
      });
    }
  }

  function renderJsonldLawsSvg(cfg) {
    var slot = document.getElementById("jl-laws-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-jsonld-laws",
      "Live check_article_ld.py findings across 49 portfolio pages",
      "Horizontal bar chart showing 33 date_published_missing, 22 image_missing, 8 headline_oversized, 3 author_missing errors and 4 headline_short advisories."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var left = 186;
    var right = 492;
    var barMax = right - left;
    var maxVal = 35;

    [0, 10, 20, 30].forEach(function (tick) {
      var x = left + (tick / maxVal) * barMax;
      svg.appendChild(svgEl("line", { x1: x, y1: 24, x2: x, y2: 222, stroke: COLORS.grid, "stroke-dasharray": "3 3" }));
      svg.appendChild(svgEl("text", { x: x, y: 240, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, String(tick)));
    });

    cfg.article_law_totals.forEach(function (item, idx) {
      var y = 34 + idx * 38;
      var bw = Math.max(4, (item.count / maxVal) * barMax);
      var fill = item.severity === "advisory" ? COLORS.am : (item.count >= 20 ? COLORS.rd : COLORS.pu);
      svg.appendChild(svgEl("text", { x: left - 10, y: y + 15, fill: COLORS.fg2, "font-size": 11, "font-family": "monospace", "text-anchor": "end" }, item.code + " " + shortLabel(item.law, 20)));
      svg.appendChild(svgEl("rect", { x: left, y: y, width: barMax, height: 22, rx: 4, fill: COLORS.panel2 }));
      svg.appendChild(svgEl("rect", { x: left, y: y, width: bw.toFixed(1), height: 22, rx: 4, fill: fill }));
      svg.appendChild(svgEl("text", { x: left + bw + 8, y: y + 15, fill: COLORS.fg, "font-size": 11, "font-family": "monospace", "font-weight": "700" }, item.count + (item.severity === "advisory" ? " adv" : " err")));
    });

    svg.appendChild(svgEl("text", { x: left, y: 16, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "Live site/ scan (49 Article/TechArticle pages \u00b7 2/2 BreadcrumbList clean)"));
    slot.appendChild(svg);
  }

  function renderJsonldHeadlinesSvg(articles, cap) {
    var slot = document.getElementById("jl-headlines-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-jsonld-headlines",
      "Sampled TechArticle headline lengths against interactive cap",
      "Horizontal bar chart comparing 10 live portfolio Article/TechArticle headline lengths (63 to 184 chars) against the interactive headline max-chars gate (" + cap + " chars)."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var left = 166;
    var right = 508;
    var barMax = right - left;
    var maxChars = 200;

    [0, 60, 110, 160, 200].forEach(function (tick) {
      var x = left + (tick / maxChars) * barMax;
      svg.appendChild(svgEl("line", { x1: x, y1: 24, x2: x, y2: 232, stroke: COLORS.grid, "stroke-dasharray": "2 3" }));
      svg.appendChild(svgEl("text", { x: x, y: 248, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tick + "c"));
    });

    articles.forEach(function (item, idx) {
      var y = 28 + idx * 20;
      var bw = Math.min(barMax, (item.headline_len / maxChars) * barMax);
      var ok = item.headline_len <= cap;
      var lbl = item.target.replace("case-studies/", "").replace(".html", "");
      svg.appendChild(svgEl("text", { x: left - 8, y: y + 12, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, shortLabel(lbl, 22)));
      svg.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw.toFixed(1), height: 13, rx: 3, fill: ok ? COLORS.em : COLORS.rd }));
      svg.appendChild(svgEl("text", { x: left + bw + 6, y: y + 12, fill: ok ? COLORS.em : COLORS.rd, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, item.headline_len + "c"));
    });

    var capX = left + (cap / maxChars) * barMax;
    svg.appendChild(svgEl("line", { x1: capX.toFixed(1), y1: 20, x2: capX.toFixed(1), y2: 234, stroke: COLORS.am, "stroke-width": 2 }));
    svg.appendChild(svgEl("text", { x: Math.min(capX + 4, right - 54), y: 15, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, "GATE " + cap + "c"));
    slot.appendChild(svg);
  }

  /* ================= VIEW 02: OG-Card Preview, Length-Budget & Social Meta Studio ================= */
  function renderOgStudio() {
    var cfg = DATA.og_studio;
    var q = state.ogSearch.trim().toLowerCase();
    var cap = state.ogTitleCap;

    var livePages = cfg.pages.filter(function (p) {
      return p.group === "live";
    });
    var fitCount = livePages.filter(function (p) {
      return p.og_title <= cap;
    }).length;

    var badge = document.getElementById("og-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + "c -> " + fitCount + "/" + livePages.length + " LIVE FIT";
    }

    var kpis = document.getElementById("og-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("132 Pages / 823 Rows", "Live check_og_card_lengths.py (300 L1/L2)", "csa-kpi-val--am"));
    kpis.appendChild(makeKpi("0 Twitter Errors", "Live check_og_twitter_meta.py (33 adv)", "csa-kpi-val--ok"));
    kpis.appendChild(makeKpi(fitCount + " / " + livePages.length + " Fit", "Sampled live og:title <= " + cap + " chars", fitCount >= 5 ? "csa-kpi-val--ok" : "csa-kpi-val--rd"));
    kpis.appendChild(makeKpi("1200x630 (40:21)", "PF-49 OG PNG verified (<256 KiB)", "csa-kpi-val--cy"));

    renderOgLengthsSvg(livePages, cap);
    renderOgPreviewSvg(cap);

    var filtered = cfg.pages.filter(function (p) {
      if (state.ogFilter !== "all" && p.group !== state.ogFilter) {
        return false;
      }
      if (q) {
        var hay = (p.provenance + " " + p.page + " " + p.label + " " + p.dims + " " + p.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["og-social-studio-lab"] = filtered.map(function (p) {
      var verdict = (p.og_title <= cap && p.og_desc <= 160 && p.dims === "1200x630") ? "PASS (<=" + cap + "c)" : (p.group === "ratio" ? "SYNTHETIC CHECK" : "TRUNCATED (+" + Math.max(0, p.og_title - cap) + "c)");
      return {
        provenance: p.provenance,
        page: p.page,
        titles: p.og_title + "c / " + p.tw_title + "c",
        descs: p.og_desc + "c / " + p.tw_desc + "c",
        dims: p.dims + " (" + p.ratio + ")",
        verdict: verdict + " — " + p.detail
      };
    });

    var tbody = document.getElementById("og-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "csa-empty", "No matching OG-card length or aspect-ratio rows.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (p) {
        var passTitle = p.og_title <= cap;
        var passDesc = p.og_desc <= 160;
        var isGoodDims = p.dims === "1200x630" || p.dims === "1200x675";
        var tone = (passTitle && passDesc && isGoodDims) ? "csa-tone-ok" : (p.group === "ratio" ? "csa-tone-warn" : "csa-tone-err");
        var vPrefix = (passTitle && passDesc && isGoodDims) ? "CLEAN: " : (p.group === "ratio" ? "FIXTURE: " : "OVER CAP: ");
        appendTableRow(tbody, [
          { text: p.provenance },
          { text: p.page, code: true },
          { text: p.og_title + "c / " + p.tw_title + "c", cls: "csa-mono" },
          { text: p.og_desc + "c / " + p.tw_desc + "c", cls: "csa-mono" },
          { text: p.dims + " (" + p.ratio + ")", cls: "csa-mono" },
          { text: vPrefix + p.detail, cls: tone }
        ]);
      });
    }
  }

  function renderOgLengthsSvg(pages, cap) {
    var slot = document.getElementById("og-lengths-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-og-lengths",
      "OG title character lengths compared to interactive cap",
      "Horizontal bar chart of 10 live portfolio og:title lengths (45 to 184 chars) with active cap at " + cap + " chars and X/Twitter 70-char reference."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var left = 148;
    var right = 508;
    var barMax = right - left;
    var maxChars = 190;

    [0, 60, 70, 120, 180].forEach(function (tick) {
      var x = left + (tick / maxChars) * barMax;
      svg.appendChild(svgEl("line", { x1: x, y1: 24, x2: x, y2: 232, stroke: COLORS.grid, "stroke-dasharray": "2 3" }));
      svg.appendChild(svgEl("text", { x: x, y: 248, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tick + "c"));
    });

    pages.forEach(function (p, idx) {
      var y = 28 + idx * 20;
      var bw = Math.min(barMax, (p.og_title / maxChars) * barMax);
      var ok = p.og_title <= cap;
      var fill = ok ? COLORS.em : (p.og_title <= 70 ? COLORS.am : COLORS.rd);
      svg.appendChild(svgEl("text", { x: left - 8, y: y + 12, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, shortLabel(p.label, 19)));
      svg.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw.toFixed(1), height: 13, rx: 3, fill: fill }));
      svg.appendChild(svgEl("text", { x: left + bw + 6, y: y + 12, fill: fill, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, p.og_title + "c"));
    });

    var capX = left + (cap / maxChars) * barMax;
    svg.appendChild(svgEl("line", { x1: capX.toFixed(1), y1: 20, x2: capX.toFixed(1), y2: 234, stroke: COLORS.cy, "stroke-width": 2 }));
    svg.appendChild(svgEl("text", { x: capX + 4, y: 15, fill: COLORS.cy, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, "CAP " + cap + "c"));
    slot.appendChild(svg);
  }

  function renderOgPreviewSvg(cap) {
    var slot = document.getElementById("og-preview-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var pf49Title = "Case-Study JSON-LD, OG & Atom Syndication Lab \u2014 PF-49";
    var legacyTitle = "CS 35 \u2014 Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Probe";
    var t1 = truncateWordBoundary(pf49Title, cap);
    var t2 = truncateWordBoundary(legacyTitle, cap);

    var svg = makeSvgRoot(
      w,
      h,
      "svg-og-preview",
      "Zero-CDN 1200x630 OG social-card unfurl mockup",
      "Side-by-side offline preview comparing PF-49 dogfooded 53-char title (untruncated at " + cap + "c) against legacy 94-char title with word-boundary truncation."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    // Card 1: PF-49 clean 1200x630
    svg.appendChild(svgEl("rect", { x: 16, y: 16, width: 256, height: 228, rx: 10, fill: COLORS.panel, stroke: t1.truncated ? COLORS.am : COLORS.em, "stroke-width": 1.5 }));
    svg.appendChild(svgEl("rect", { x: 26, y: 26, width: 236, height: 124, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
    svg.appendChild(svgEl("rect", { x: 36, y: 36, width: 216, height: 104, rx: 4, fill: "none", stroke: COLORS.em, "stroke-dasharray": "4 3" }));
    svg.appendChild(svgEl("text", { x: 144, y: 78, fill: COLORS.em, "font-size": 12, "font-family": "monospace", "font-weight": "700", "text-anchor": "middle" }, "1200x630 (40:21 SAFE)"));
    svg.appendChild(svgEl("text", { x: 144, y: 98, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "summary_large_image \u00b7 PF-49"));
    svg.appendChild(svgEl("text", { x: 28, y: 168, fill: COLORS.cy, "font-size": 10, "font-family": "monospace" }, "JONATHONHENDERSONPHD.COM"));
    svg.appendChild(svgEl("text", { x: 28, y: 186, fill: COLORS.fg, "font-size": 10.5, "font-family": "sans-serif", "font-weight": "700" }, shortLabel(t1.shown, 36)));
    svg.appendChild(svgEl("text", { x: 28, y: 204, fill: COLORS.fg2, "font-size": 9.5, "font-family": "sans-serif" }, "Zero-CDN lab uniting 18 publishing CLIs..."));
    svg.appendChild(svgEl("text", { x: 28, y: 229, fill: t1.truncated ? COLORS.am : COLORS.em, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, t1.truncated ? "TRUNCATED @ " + cap + "c (53c)" : "PASS: 53c <= " + cap + "c (0 L1/L2)"));

    // Card 2: Legacy 94c truncated
    svg.appendChild(svgEl("rect", { x: 288, y: 16, width: 256, height: 228, rx: 10, fill: COLORS.panel, stroke: t2.truncated ? COLORS.rd : COLORS.em, "stroke-width": 1.5 }));
    svg.appendChild(svgEl("rect", { x: 298, y: 26, width: 236, height: 124, rx: 6, fill: COLORS.panel2, stroke: COLORS.grid }));
    svg.appendChild(svgEl("rect", { x: 308, y: 36, width: 216, height: 104, rx: 4, fill: "none", stroke: COLORS.pu, "stroke-dasharray": "4 3" }));
    svg.appendChild(svgEl("text", { x: 416, y: 78, fill: COLORS.pu, "font-size": 12, "font-family": "monospace", "font-weight": "700", "text-anchor": "middle" }, "1200x630 LEGACY CARD"));
    svg.appendChild(svgEl("text", { x: 416, y: 98, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, "og:title 94c \u00b7 og:desc 299c"));
    svg.appendChild(svgEl("text", { x: 300, y: 168, fill: COLORS.cy, "font-size": 10, "font-family": "monospace" }, "JONATHONHENDERSONPHD.COM"));
    svg.appendChild(svgEl("text", { x: 300, y: 186, fill: COLORS.fg, "font-size": 10.5, "font-family": "sans-serif", "font-weight": "700" }, shortLabel(t2.shown, 36)));
    svg.appendChild(svgEl("text", { x: 300, y: 204, fill: COLORS.fg2, "font-size": 9.5, "font-family": "sans-serif" }, "Word-boundary backoff >=70% cap"));
    svg.appendChild(svgEl("text", { x: 300, y: 229, fill: t2.truncated ? COLORS.rd : COLORS.em, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, t2.truncated ? "L1 CUT @ " + cap + "c (94c raw)" : "PASS: 94c <= " + cap + "c"));

    slot.appendChild(svg);
  }

  /* ================= VIEW 03: Markdown Case-Study Template, Filter Index & Metric-Bars ================= */
  function renderMarkdownDeck() {
    var cfg = DATA.markdown_deck;
    var q = state.mdSearch.trim().toLowerCase();
    var minW = state.mdMinWords;

    var passDocs = cfg.corpus.filter(function (c) {
      return c.words >= minW;
    }).length;

    var badge = document.getElementById("md-status-badge");
    if (badge) {
      badge.textContent = ">=" + minW.toLocaleString() + "w -> " + passDocs + "/" + cfg.corpus.length + " KEPT";
    }

    var kpis = document.getElementById("md-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("39 Docs / 89,603w", "Live case_study_stats.py (33 MD + 6 HTML)", "csa-kpi-val--ok"));
    kpis.appendChild(makeKpi("7 Registered", "case_study_template.py evidence blocks", "csa-kpi-val--cy"));
    kpis.appendChild(makeKpi(passDocs + " / " + cfg.corpus.length + " Kept", "Sampled docs >= " + minW.toLocaleString() + " words", passDocs >= 6 ? "csa-kpi-val--ok" : "csa-kpi-val--am"));
    kpis.appendChild(makeKpi("529 H / 482 Links", "3 live MD->HTML builds verified rc=0", "csa-kpi-val--pu"));

    renderMdWordsSvg(cfg.corpus, minW);
    renderMetricBarsSvg(cfg.metric_bars);

    var filtered = cfg.corpus.filter(function (c) {
      if (state.mdFilter === "html" && c.group !== "html") {
        return false;
      }
      if (state.mdFilter === "md" && c.group !== "md") {
        return false;
      }
      if (state.mdFilter === "templated" && !c.templated) {
        return false;
      }
      if (q) {
        var hay = (c.label + " " + c.name + " " + c.provenance + " " + c.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["markdown-template-deck-lab"] = filtered.map(function (c) {
      var kept = c.words >= minW;
      return {
        study: c.label,
        document: c.name,
        words: c.words,
        headings_links: c.headings + "H / " + c.in_links + "in / " + c.out_links + "out",
        gate_status: (kept ? "KEPT (>=" + minW + "w)" : "SKIPPED (<" + minW + "w)") + (c.templated ? " [Templated]" : ""),
        detail: c.provenance + ": " + c.detail
      };
    });

    var tbody = document.getElementById("md-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "csa-empty", "No matching case-study corpus documents.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (c) {
        var kept = c.words >= minW;
        appendTableRow(tbody, [
          { text: c.label, cls: "csa-mono" },
          { text: c.name, code: true },
          { text: c.words.toLocaleString() + "w", cls: "csa-mono" },
          { text: c.headings + "H \u00b7 " + c.in_links + " in / " + c.out_links + " out", cls: "csa-mono" },
          { text: (kept ? "KEPT" : "BELOW GATE") + (c.templated ? " \u00b7 TMPL" : ""), cls: kept ? "csa-tone-ok" : "csa-tone-warn" },
          { text: c.detail }
        ]);
      });
    }
  }

  function renderMdWordsSvg(corpus, minW) {
    var slot = document.getElementById("md-words-svg");
    clearNode(slot);
    var w = 560;
    var h = 280;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-md-words",
      "Case-study word counts from case_study_stats.py",
      "Horizontal bar chart of 13 live case-study word counts (423 to 6,256 words) against the interactive --min-words gate (" + minW + " words)."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var left = 112;
    var right = 502;
    var barMax = right - left;
    var maxW = 6500;

    [0, 1500, 3000, 4500, 6000].forEach(function (tick) {
      var x = left + (tick / maxW) * barMax;
      svg.appendChild(svgEl("line", { x1: x, y1: 22, x2: x, y2: 254, stroke: COLORS.grid, "stroke-dasharray": "2 3" }));
      svg.appendChild(svgEl("text", { x: x, y: 268, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "middle" }, tick === 0 ? "0" : (tick / 1000).toFixed(1) + "k"));
    });

    corpus.forEach(function (c, idx) {
      var y = 26 + idx * 17.4;
      var bw = Math.max(3, (c.words / maxW) * barMax);
      var kept = c.words >= minW;
      var fill = !kept ? COLORS.fg3 : (c.group === "html" ? COLORS.cy : COLORS.em);
      svg.appendChild(svgEl("text", { x: left - 8, y: y + 10, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, c.label));
      svg.appendChild(svgEl("rect", { x: left, y: y + 1, width: bw.toFixed(1), height: 11, rx: 2.5, fill: fill }));
      svg.appendChild(svgEl("text", { x: left + bw + 5, y: y + 10, fill: fill, "font-size": 9.5, "font-family": "monospace", "font-weight": "700" }, c.words.toLocaleString() + "w"));
    });

    var gateX = left + (minW / maxW) * barMax;
    svg.appendChild(svgEl("line", { x1: gateX.toFixed(1), y1: 18, x2: gateX.toFixed(1), y2: 256, stroke: COLORS.am, "stroke-width": 2 }));
    svg.appendChild(svgEl("text", { x: Math.min(gateX + 4, right - 74), y: 14, fill: COLORS.am, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, "MIN " + minW + "w"));
    slot.appendChild(svg);
  }

  function renderMetricBarsSvg(bars) {
    var slot = document.getElementById("md-metrics-svg");
    clearNode(slot);
    var w = 560;
    var h = 280;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-md-metrics",
      "Case-study before and after normalized metric comparison bars",
      "Seven per-row normalized before/after engineering outcome bars mirroring case_study_metric_bars_svg.py with explicit BETTER, WORSE, and FLAT text delta badges."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    svg.appendChild(svgEl("rect", { x: 170, y: 8, width: 10, height: 8, rx: 2, fill: "#64748b" }));
    svg.appendChild(svgEl("text", { x: 184, y: 16, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "Before"));
    svg.appendChild(svgEl("rect", { x: 244, y: 8, width: 10, height: 8, rx: 2, fill: COLORS.pu }));
    svg.appendChild(svgEl("text", { x: 258, y: 16, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "After (per-row normalized)"));

    var left = 170;
    var maxW = 240;

    bars.forEach(function (m, idx) {
      var y = 28 + idx * 35;
      var hi = Math.max(m.before, m.after, 0.0001);
      var wB = (m.before / hi) * maxW;
      var wA = (m.after / hi) * maxW;
      var badgeColor = m.verdict === "BETTER" ? COLORS.em : (m.verdict === "WORSE" ? COLORS.rd : COLORS.fg3);
      var afterColor = m.verdict === "WORSE" ? COLORS.rd : (m.verdict === "FLAT" ? COLORS.cy : COLORS.pu);

      svg.appendChild(svgEl("text", { x: left - 8, y: y + 15, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, shortLabel(m.label, 22)));
      svg.appendChild(svgEl("rect", { x: left, y: y + 2, width: Math.max(2, wB).toFixed(1), height: 9, rx: 2, fill: "#64748b" }));
      svg.appendChild(svgEl("rect", { x: left, y: y + 14, width: Math.max(2, wA).toFixed(1), height: 9, rx: 2, fill: afterColor }));
      svg.appendChild(svgEl("text", { x: left + maxW + 10, y: y + 11, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, m.before + " -> " + m.after + m.unit));
      svg.appendChild(svgEl("text", { x: w - 12, y: y + 23, fill: badgeColor, "font-size": 10, "font-family": "monospace", "font-weight": "700", "text-anchor": "end" }, m.verdict + " " + m.delta_text));
    });

    slot.appendChild(svg);
  }

  /* ================= VIEW 04: Atom Feed Reader, Entry Verifier & Sitemap/Robots Parity ================= */
  function renderAtomSitemap() {
    var cfg = DATA.atom_sitemap;
    var q = state.asSearch.trim().toLowerCase();
    var cap = state.asSummaryCap;

    var overCap = cfg.live_feed_summary_lengths.filter(function (len) {
      return len > cap;
    }).length;
    var underCap = cfg.live_feed_entries - overCap;

    var badge = document.getElementById("as-status-badge");
    if (badge) {
      badge.textContent = "CAP " + cap + "c -> " + overCap + "/45 TRUNCATED";
    }

    var kpis = document.getElementById("as-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("45 Entries / 0 Viol", "Live check_feed_items.py (rc=0, Atom 1.0)", "csa-kpi-val--ok"));
    kpis.appendChild(makeKpi(overCap + " > " + cap + "c (" + underCap + " OK)", "Live summary-length sweep (5 >400c reader)", overCap <= 5 ? "csa-kpi-val--ok" : "csa-kpi-val--am"));
    kpis.appendChild(makeKpi("125 URLs / 0 Err", "Live check_sitemap_lastmod_priority (w/ PF-49)", "csa-kpi-val--ok"));
    kpis.appendChild(makeKpi("5 Allow / 3 Block", "site/robots.txt cite-not-scrape policy", "csa-kpi-val--cy"));

    renderAtomFeedSvg(cfg.live_feed_summary_lengths, cap);
    renderSitemapParitySvg(cfg);

    var filtered = cfg.records.filter(function (r) {
      if (state.asFilter !== "all" && r.group !== state.asFilter) {
        return false;
      }
      if (q) {
        var hay = (r.source + " " + r.target + " " + r.status + " " + r.detail).toLowerCase();
        return hay.indexOf(q) !== -1;
      }
      return true;
    });

    exportRows["atom-sitemap-parity-lab"] = filtered.map(function (r) {
      var dynStatus = r.status;
      if (r.group === "atom") {
        dynStatus = r.metric > cap ? ("TRUNCATED @ " + cap + "c (+" + (r.metric - cap) + "c)") : ("FITS <= " + cap + "c");
      }
      return {
        provenance: r.source,
        target: r.target,
        metric: r.metric + " " + r.unit,
        date: r.updated,
        status: dynStatus,
        detail: r.detail
      };
    });

    var tbody = document.getElementById("as-tbody");
    clearNode(tbody);
    if (!filtered.length) {
      var tr = el("tr");
      var td = el("td", "csa-empty", "No matching Atom feed, sitemap, or robots parity rows.");
      td.setAttribute("colspan", "6");
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      filtered.forEach(function (r) {
        var statusText = r.status;
        var tone = r.tone === "ok" ? "csa-tone-ok" : (r.tone === "warn" ? "csa-tone-warn" : (r.tone === "info" ? "csa-tone-info" : "csa-tone-err"));
        if (r.group === "atom") {
          if (r.metric > cap) {
            statusText = "OVER " + cap + "c (+" + (r.metric - cap) + "c)";
            tone = r.metric > 400 ? "csa-tone-err" : "csa-tone-warn";
          } else {
            statusText = "FITS <=" + cap + "c";
            tone = "csa-tone-ok";
          }
        }
        appendTableRow(tbody, [
          { text: r.source },
          { text: r.target, code: true },
          { text: r.metric + " " + r.unit, cls: "csa-mono" },
          { text: r.updated, cls: "csa-mono" },
          { text: statusText, cls: tone },
          { text: r.detail }
        ]);
      });
    }
  }

  function renderAtomFeedSvg(lengths, cap) {
    var slot = document.getElementById("as-feed-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var sorted = lengths.slice().sort(function (a, b) {
      return b - a;
    });
    var over = sorted.filter(function (v) {
      return v > cap;
    }).length;

    var svg = makeSvgRoot(
      w,
      h,
      "svg-atom-feed",
      "Live site/feed.xml summary length distribution across 45 Atom entries",
      "Sorted vertical bar chart of all 45 live Atom entry summary lengths (58 to 661 chars) with interactive --summary-chars threshold at " + cap + " chars (" + over + " truncated)."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var left = 46;
    var right = 544;
    var top = 26;
    var bottom = 224;
    var plotH = bottom - top;
    var maxL = 700;

    [0, 200, 400, 600].forEach(function (tick) {
      var y = bottom - (tick / maxL) * plotH;
      svg.appendChild(svgEl("line", { x1: left, y1: y, x2: right, y2: y, stroke: COLORS.grid, "stroke-dasharray": "2 3" }));
      svg.appendChild(svgEl("text", { x: left - 6, y: y + 4, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, tick + "c"));
    });

    var step = (right - left) / sorted.length;
    sorted.forEach(function (val, idx) {
      var bh = (val / maxL) * plotH;
      var x = left + idx * step + 1;
      var y = bottom - bh;
      var fill = val > 400 ? COLORS.rd : (val > cap ? COLORS.am : COLORS.em);
      svg.appendChild(svgEl("rect", { x: x.toFixed(1), y: y.toFixed(1), width: Math.max(3, step - 2).toFixed(1), height: bh.toFixed(1), rx: 1.5, fill: fill }));
    });

    var capY = bottom - (cap / maxL) * plotH;
    svg.appendChild(svgEl("line", { x1: left, y1: capY.toFixed(1), x2: right, y2: capY.toFixed(1), stroke: COLORS.cy, "stroke-width": 2 }));
    svg.appendChild(svgEl("text", { x: right - 4, y: Math.max(16, capY - 5), fill: COLORS.cy, "font-size": 10, "font-family": "monospace", "font-weight": "700", "text-anchor": "end" }, "--summary-chars " + cap + "c (" + over + "/45 over)"));
    svg.appendChild(svgEl("text", { x: left, y: 246, fill: COLORS.fg3, "font-size": 10, "font-family": "monospace" }, "45 live site/feed.xml entries sorted longest (661c CS 31) -> shortest (58c)"));
    slot.appendChild(svg);
  }

  function renderSitemapParitySvg(cfg) {
    var slot = document.getElementById("as-sitemap-svg");
    clearNode(slot);
    var w = 560;
    var h = 260;
    var svg = makeSvgRoot(
      w,
      h,
      "svg-sitemap-parity",
      "Live site/sitemap.xml priority tiers and lastmod freshness distribution",
      "Dual panel chart showing 6 sitemap priority tiers (1.0 through 0.6 across 125 URLs including PF-49) and 6 daily lastmod buckets from 2026-12-20 to 2026-12-25."
    );
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    // Left sub-chart: Priority tiers
    svg.appendChild(svgEl("text", { x: 18, y: 20, fill: COLORS.cy, "font-size": 10.5, "font-family": "monospace", "font-weight": "700" }, "Priority Gradient (125 URLs, 0 A1)"));
    var pLeft = 58;
    var pMaxW = 172;
    cfg.sitemap_priorities.forEach(function (t, idx) {
      var y = 34 + idx * 33;
      var bw = Math.max(4, (t.count / 60) * pMaxW);
      var fill = t.priority === "0.8" ? COLORS.em : (t.priority === "0.7" ? COLORS.cy : COLORS.pu);
      svg.appendChild(svgEl("text", { x: pLeft - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5, "font-family": "monospace", "text-anchor": "end" }, t.priority));
      svg.appendChild(svgEl("rect", { x: pLeft, y: y + 2, width: bw.toFixed(1), height: 18, rx: 3, fill: fill }));
      svg.appendChild(svgEl("text", { x: pLeft + bw + 6, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, String(t.count)));
    });

    // Divider
    svg.appendChild(svgEl("line", { x1: 280, y1: 14, x2: 280, y2: 244, stroke: COLORS.grid }));

    // Right sub-chart: lastmod dates
    svg.appendChild(svgEl("text", { x: 296, y: 20, fill: COLORS.em, "font-size": 10.5, "font-family": "monospace", "font-weight": "700" }, "lastmod Freshness (2026-12)"));
    var dLeft = 368;
    var dMaxW = 148;
    cfg.sitemap_lastmods.forEach(function (d, idx) {
      var y = 34 + idx * 33;
      var bw = Math.max(6, (d.count / 36) * dMaxW);
      var fill = d.date === "2026-12-25" ? COLORS.em : COLORS.am;
      svg.appendChild(svgEl("text", { x: dLeft - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace", "text-anchor": "end" }, d.date.slice(5)));
      svg.appendChild(svgEl("rect", { x: dLeft, y: y + 2, width: bw.toFixed(1), height: 18, rx: 3, fill: fill }));
      svg.appendChild(svgEl("text", { x: dLeft + bw + 6, y: y + 15, fill: COLORS.fg, "font-size": 10, "font-family": "monospace", "font-weight": "700" }, String(d.count)));
    });

    svg.appendChild(svgEl("text", { x: 18, y: 248, fill: COLORS.fg3, "font-size": 9.5, "font-family": "monospace" }, "check_sitemap_lastmod_priority: 0 findings, 0 advisories \u00b7 robots.txt: 5 cite-allow / 3 scrape-block"));
    slot.appendChild(svg);
  }

  /* ================= Tabs & Exports ================= */
  function activateTab(tabId, moveFocus) {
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
      if (isSel && moveFocus) {
        t.focus();
      }
    });
  }

  function setupTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (t, idx) {
      t.addEventListener("click", function () {
        activateTab(t.getAttribute("data-tab"), false);
      });
      t.addEventListener("keydown", function (ev) {
        var next = null;
        if (ev.key === "ArrowRight") {
          next = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          next = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          next = 0;
        } else if (ev.key === "End") {
          next = tabs.length - 1;
        }
        if (next !== null) {
          ev.preventDefault();
          activateTab(tabs[next].getAttribute("data-tab"), true);
        }
      });
    });
  }

  function setupExports() {
    var statusMap = {
      "jsonld-schema-lab": "jl-status",
      "og-social-studio-lab": "og-status",
      "markdown-template-deck-lab": "md-status",
      "atom-sitemap-parity-lab": "as-status"
    };
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-export]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var sid = statusMap[lab] || "jl-status";
        if (fmt === "json") {
          var payload = JSON.stringify({
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            lab: lab,
            rows: rows
          }, null, 2);
          downloadBlob("pf49-" + lab + ".json", payload, "application/json;charset=utf-8");
          announce(sid, "Exported " + rows.length + " rows to pf49-" + lab + ".json.");
        } else {
          var keys = rows.length ? Object.keys(rows[0]) : ["provenance", "target", "detail"];
          var lines = [keys.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(keys.map(function (k) {
              return safeCsvCell(r[k]);
            }).join(","));
          });
          downloadBlob("pf49-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(sid, "Exported " + rows.length + " formula-safe rows to pf49-" + lab + ".csv.");
        }
      });
    });
  }

  function init() {
    setupTabs();
    setupExports();

    renderCliDeck("jl-cli-grid", "jsonld-schema-lab", "jl-status");
    renderCliDeck("og-cli-grid", "og-social-studio-lab", "og-status");
    renderCliDeck("md-cli-grid", "markdown-template-deck-lab", "md-status");
    renderCliDeck("as-cli-grid", "atom-sitemap-parity-lab", "as-status");

    bindChipGroup("data-jl-filter", "jlFilter", renderJsonldSchema);
    bindChipGroup("data-og-filter", "ogFilter", renderOgStudio);
    bindChipGroup("data-md-filter", "mdFilter", renderMarkdownDeck);
    bindChipGroup("data-as-filter", "asFilter", renderAtomSitemap);

    var jlSearch = document.getElementById("jl-search");
    if (jlSearch) {
      jlSearch.addEventListener("input", function () {
        state.jlSearch = jlSearch.value;
        renderJsonldSchema();
      });
    }
    var jlSlider = document.getElementById("jl-headline-slider");
    var jlVal = document.getElementById("jl-headline-val");
    if (jlSlider) {
      jlSlider.addEventListener("input", function () {
        state.jlHeadlineCap = parseInt(jlSlider.value, 10);
        if (jlVal) {
          jlVal.textContent = state.jlHeadlineCap + " chars";
        }
        renderJsonldSchema();
      });
    }

    var ogSearch = document.getElementById("og-search");
    if (ogSearch) {
      ogSearch.addEventListener("input", function () {
        state.ogSearch = ogSearch.value;
        renderOgStudio();
      });
    }
    var ogSlider = document.getElementById("og-cap-slider");
    var ogVal = document.getElementById("og-cap-val");
    if (ogSlider) {
      ogSlider.addEventListener("input", function () {
        state.ogTitleCap = parseInt(ogSlider.value, 10);
        if (ogVal) {
          var tag = state.ogTitleCap <= 60 ? " (OG/FB)" : (state.ogTitleCap <= 70 ? " (X/LI)" : " (Loose)");
          ogVal.textContent = state.ogTitleCap + " chars" + tag;
        }
        renderOgStudio();
      });
    }

    var mdSearch = document.getElementById("md-search");
    if (mdSearch) {
      mdSearch.addEventListener("input", function () {
        state.mdSearch = mdSearch.value;
        renderMarkdownDeck();
      });
    }
    var mdSlider = document.getElementById("md-minwords-slider");
    var mdVal = document.getElementById("md-minwords-val");
    if (mdSlider) {
      mdSlider.addEventListener("input", function () {
        state.mdMinWords = parseInt(mdSlider.value, 10);
        if (mdVal) {
          mdVal.textContent = state.mdMinWords.toLocaleString() + " words";
        }
        renderMarkdownDeck();
      });
    }

    var asSearch = document.getElementById("as-search");
    if (asSearch) {
      asSearch.addEventListener("input", function () {
        state.asSearch = asSearch.value;
        renderAtomSitemap();
      });
    }
    var asSlider = document.getElementById("as-summary-slider");
    var asVal = document.getElementById("as-summary-val");
    if (asSlider) {
      asSlider.addEventListener("input", function () {
        state.asSummaryCap = parseInt(asSlider.value, 10);
        if (asVal) {
          asVal.textContent = state.asSummaryCap + " chars";
        }
        renderAtomSitemap();
      });
    }

    renderJsonldSchema();
    renderOgStudio();
    renderMarkdownDeck();
    renderAtomSitemap();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
