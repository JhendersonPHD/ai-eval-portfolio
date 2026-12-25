/* ===========================================================================
   static-site-observatory.js — Offline zero-CDN controller for
   site/static-site-observatory.html (PF-26 / W57-2).
   Strict textContent-only DOM construction; zero HTML-string sinks,
   zero inline styles, and zero inline event handlers.
   =========================================================================== */
(function () {
  "use strict";

  const DATA = window.STATIC_SITE_OBSERVATORY_DATA;
  if (!DATA) return;

  const SVG_NS = "http://www.w3.org/2000/svg";
  const TAB_ORDER = [
    "contrast-css",
    "fonts-media-favicon",
    "svg-tables",
    "security-origins"
  ];

  const state = {
    activeTab: "contrast-css",
    ccFilter: "all",
    ccSearch: "",
    fmfFilter: "favicon-missing",
    stFilter: "tables",
    soFilter: "all"
  };

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        const v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = String(v);
        else node.setAttribute(k, v === true ? "" : String(v));
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach(function (c) {
        if (c === null || c === undefined || c === false) return;
        node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      });
    }
    return node;
  }

  function s(tag, attrs, children) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        const v = attrs[k];
        if (v === null || v === undefined) return;
        if (k === "text") node.textContent = String(v);
        else node.setAttribute(k, String(v));
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach(function (c) {
        if (c === null || c === undefined || c === false) return;
        node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      });
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function fmt(n) {
    return Number(n).toLocaleString("en-US");
  }

  function csvCell(v) {
    const str = String(v === null || v === undefined ? "" : v);
    const safe = /^[=+\-@]/.test(str) ? "'" + str : str;
    return '"' + safe.replace(/"/g, '""') + '"';
  }

  function downloadBlob(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function copyText(text, btn) {
    const original = btn.textContent;
    function done(ok) {
      btn.textContent = ok ? "Copied" : "Copy blocked";
      window.setTimeout(function () {
        btn.textContent = original;
      }, 1500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done(true);
      }).catch(function () {
        done(false);
      });
    } else {
      done(false);
    }
  }

  function makeKpi(value, label, tone) {
    return el("div", { class: "sso-kpi" }, [
      el("div", { class: "sso-kpi-val" + (tone ? " sso-kpi-val--" + tone : ""), text: value }),
      el("div", { class: "sso-kpi-lbl", text: label })
    ]);
  }

  function makeTable(title, caption, headers, rows) {
    const frag = document.createDocumentFragment();
    if (title) frag.appendChild(el("div", { class: "sso-table-title", text: title }));
    const theadRow = el("tr", null, headers.map(function (h) {
      return el("th", { scope: "col", text: h });
    }));
    const tbodyRows = rows.map(function (r) {
      return el("tr", null, r.map(function (cell) {
        return el("td", null, typeof cell === "object" && cell !== null ? cell : String(cell));
      }));
    });
    const tbl = el("table", { class: "sso-table" }, [
      caption ? el("caption", { text: caption }) : null,
      el("thead", null, theadRow),
      el("tbody", null, tbodyRows)
    ]);
    frag.appendChild(tbl);
    return frag;
  }

  function renderCliCards(containerId, group) {
    const wrap = document.getElementById(containerId);
    if (!wrap) return;
    clear(wrap);
    const items = DATA.parity_clis.filter(function (c) {
      return c.group === group;
    });
    items.forEach(function (cli) {
      const btn = el("button", { type: "button", class: "sso-chip", text: "Copy Cmd" });
      btn.addEventListener("click", function () {
        copyText(cli.sample_cmd, btn);
      });
      const card = el("article", { class: "sso-cli-card" }, [
        el("div", { class: "sso-cli-top" }, [
          el("div", { class: "sso-cli-title", text: cli.label }),
          el("span", { class: "sso-cli-lines", text: cli.lines + " L" })
        ]),
        el("p", { class: "sso-cli-desc", text: cli.summary }),
        el("pre", { class: "sso-cli-cmd", text: cli.sample_cmd }),
        el("div", { class: "sso-cli-foot" }, [
          el("span", { class: "sso-cli-meta", text: cli.script + " · " + cli.flags.length + " flags" }),
          btn
        ])
      ]);
      wrap.appendChild(card);
    });
  }

  function makeHorizontalBarsSvg(titleId, titleText, rows, maxVal, width, labelW) {
    const rowH = 34;
    const padTop = 18;
    const padBot = 24;
    const padRight = 72;
    const w = width || 560;
    const lw = labelW || 195;
    const barArea = w - lw - padRight;
    const h = padTop + rows.length * rowH + padBot;
    const safeMax = Math.max(maxVal || 1, 1);

    const svg = s("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId
    }, [
      s("title", { id: titleId, text: titleText })
    ]);

    rows.forEach(function (r, idx) {
      const y = padTop + idx * rowH;
      const bw = Math.max(r.value > 0 ? 4 : 0, Math.round((r.value / safeMax) * barArea));
      svg.appendChild(s("text", {
        x: lw - 10,
        y: y + 17,
        "text-anchor": "end",
        fill: "#c2cbda",
        "font-size": "11.5",
        "font-family": "ui-monospace, monospace",
        text: r.label
      }));
      svg.appendChild(s("rect", {
        x: lw,
        y: y + 4,
        width: barArea,
        height: 18,
        rx: 4,
        fill: "#182130"
      }));
      if (bw > 0) {
        svg.appendChild(s("rect", {
          x: lw,
          y: y + 4,
          width: bw,
          height: 18,
          rx: 4,
          fill: r.color || "#3ad6f2"
        }));
      }
      if (r.secondaryValue && r.secondaryValue > 0) {
        const bw2 = Math.max(3, Math.round((r.secondaryValue / safeMax) * barArea));
        svg.appendChild(s("rect", {
          x: Math.min(lw + bw, w - padRight - bw2),
          y: y + 4,
          width: bw2,
          height: 18,
          rx: 4,
          fill: r.secondaryColor || "#f7b955"
        }));
      }
      svg.appendChild(s("text", {
        x: lw + barArea + 8,
        y: y + 17,
        fill: "#eef2f8",
        "font-size": "11",
        "font-family": "ui-monospace, monospace",
        text: r.valueText || String(r.value)
      }));
    });

    svg.appendChild(s("line", {
      x1: lw,
      y1: padTop - 4,
      x2: lw,
      y2: h - padBot + 4,
      stroke: "#31425e",
      "stroke-width": 1
    }));

    return svg;
  }

  /* ==================== GATE 01: DARK CONTRAST & CSS PROPS ==================== */
  function renderGate01() {
    const dt = DATA.dark_token_parity;
    const cu = DATA.css_unused_custom_prop;

    // Chart A: Dark-token parity per CSS file
    const parityWrap = document.getElementById("cc-parity-chart");
    clear(parityWrap);
    const maxTok = Math.max.apply(null, dt.files.map(function (f) { return f.base_tokens; }).concat([10]));
    parityWrap.appendChild(makeHorizontalBarsSvg(
      "cc-parity-svg-title",
      "Base CSS custom properties and missing dark mode alt blocks per stylesheet",
      dt.files.map(function (f) {
        const short = f.file.replace("site/", "");
        return {
          label: short,
          value: f.base_tokens,
          color: f.alt_blocks > 0 ? "#3ee0a8" : (f.base_tokens > 0 ? "#3ad6f2" : "#31425e"),
          valueText: f.base_tokens + " / alt:" + f.alt_blocks
        };
      }),
      maxTok,
      540,
      195
    ));

    // Chart B: CSS custom-prop lifecycle & advisories
    const propsWrap = document.getElementById("cc-props-chart");
    clear(propsWrap);
    const advMap = cu.advisories_by_rule;
    const propRows = [
      { label: "Live tokens", value: cu.census.live_tokens, color: "#3ee0a8", valueText: String(cu.census.live_tokens) },
      { label: "A1 dangling w/fb", value: advMap["A1 dangling_with_fallback"] || 0, color: "#f7b955", valueText: String(advMap["A1 dangling_with_fallback"] || 0) },
      { label: "A2 redundant fb", value: advMap["A2 redundant_fallback"] || 0, color: "#f7b955", valueText: String(advMap["A2 redundant_fallback"] || 0) },
      { label: "A6 html-only", value: advMap["A6 html_only_declared"] || 0, color: "#b794ff", valueText: String(advMap["A6 html_only_declared"] || 0) },
      { label: "Dangling targets", value: cu.census.dangling_targets, color: "#f7b955", valueText: String(cu.census.dangling_targets) },
      { label: "L1 dead (gate)", value: cu.census.dead_tokens, color: "#ff7b89", valueText: String(cu.census.dead_tokens) }
    ];
    propsWrap.appendChild(makeHorizontalBarsSvg(
      "cc-props-svg-title",
      "CSS custom-property lifecycle counts and advisory rules from css-unused-custom-prop audit",
      propRows,
      cu.census.live_tokens,
      540,
      155
    ));

    // KPIs
    const kpis = document.getElementById("cc-kpis");
    clear(kpis);
    [
      makeKpi(dt.counts.files + " CSS / " + dt.tokens.length + " tok", "Dark-token parity scope", "cy"),
      makeKpi(dt.counts.findings + " / " + dt.counts.advisories, "Alt-scope findings / advisories", "am"),
      makeKpi(cu.census.live_tokens + " / " + cu.census.distinct_declared, "Live / declared custom props", "em"),
      makeKpi(String(cu.census.dead_tokens), "L1 unused dead tokens (gate)", "rd"),
      makeKpi(String(cu.census.unlinked_css_files || 0), "Unlinked CSS files", "em")
    ].forEach(function (k) { kpis.appendChild(k); });

    renderGate01Filtered();
    renderCliCards("cli-grid-contrast-css", "contrast-css");

    // Accessible tables
    const tw = document.getElementById("cc-tables");
    clear(tw);
    tw.appendChild(makeTable(
      "Dark-Token Parity Audit (4 CSS files, 0 errors)",
      "Per-stylesheet counts from reports/dark-token-parity-audit.json",
      ["Stylesheet", "Base Tokens", "Alt Tokens", "Alt Blocks", "Neutral Tokens"],
      dt.files.map(function (f) {
        return [f.file, f.base_tokens, f.alt_tokens, f.alt_blocks, f.neutral_tokens];
      })
    ));
    const gateRows = Object.keys(cu.rule_counts.gate).map(function (k) {
      return ["Gate", k, cu.rule_counts.gate[k], cu.rules[k] || ""];
    });
    const advRows = Object.keys(cu.rule_counts.advisory).map(function (k) {
      return ["Advisory", k, cu.rule_counts.advisory[k], cu.rules[k] || ""];
    });
    tw.appendChild(makeTable(
      "CSS Custom-Property Rule Summary (24 CSS, 89 HTML, 40 JS)",
      "Rule counts from reports/css-unused-custom-prop-2026-12-24.json",
      ["Tier", "Rule", "Count", "Description"],
      gateRows.concat(advRows)
    ));
  }

  function renderGate01Filtered() {
    const dt = DATA.dark_token_parity;
    const cu = DATA.css_unused_custom_prop;
    const q = state.ccSearch.trim().toLowerCase();
    const filt = state.ccFilter;

    const deadList = document.getElementById("cc-token-list");
    clear(deadList);
    cu.tokens_dead.forEach(function (t) {
      deadList.appendChild(el("span", { class: "sso-tag sso-tag--rd", text: "dead: " + t }));
    });
    cu.tokens_dangling.slice(0, 12).forEach(function (t) {
      deadList.appendChild(el("span", { class: "sso-tag sso-tag--warn", text: "dangling: " + t }));
    });
    if (cu.tokens_dangling.length > 12) {
      deadList.appendChild(el("span", { class: "sso-tag", text: "+" + (cu.tokens_dangling.length - 12) + " more dangling" }));
    }

    const rows = [];
    dt.findings.forEach(function (f) {
      rows.push({ rule: "dark:" + f.kind, title: f.file + " (" + f.selector + ")", meta: f.detail, tone: "warn" });
    });
    cu.findings.forEach(function (f) {
      rows.push({ rule: f.rule, title: f.name + " @ " + f.declared_at, meta: f.detail, tone: "rd" });
    });
    cu.advisories_sample.forEach(function (a) {
      rows.push({ rule: a.rule, title: a.name + " @ " + a.source + ":" + a.line, meta: a.detail, tone: "pu" });
    });

    const filtered = rows.filter(function (r) {
      if (filt === "L1" && r.rule.indexOf("L1") !== 0) return false;
      if (filt === "A1" && r.rule.indexOf("A1") !== 0) return false;
      if (filt === "A2" && r.rule.indexOf("A2") !== 0) return false;
      if (filt === "html" && !/^A[456]/.test(r.rule)) return false;
      if (q && (r.rule + " " + r.title + " " + r.meta).toLowerCase().indexOf(q) === -1) return false;
      return true;
    });

    const box = document.getElementById("cc-findings-box");
    clear(box);
    if (!filtered.length) {
      box.appendChild(el("div", { class: "sso-row-item" }, [
        el("span", { class: "sso-row-meta", text: "No sampled rows match the active filter and search term." })
      ]));
    } else {
      filtered.slice(0, 40).forEach(function (r) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("div", null, [
            el("span", { class: "sso-tag sso-tag--" + r.tone, text: r.rule }),
            document.createTextNode(" "),
            el("span", { class: "sso-row-main", text: r.title })
          ]),
          el("div", { class: "sso-row-meta", text: r.meta })
        ]));
      });
    }

    const labelMap = {
      all: "All rules",
      L1: "L1 Dead tokens",
      A1: "A1 Dangling w/ fallback",
      A2: "A2 Redundant fallback",
      html: "A4–A6 Inline/HTML"
    };
    document.getElementById("cc-rule-label").textContent = labelMap[filt] || filt;
    document.getElementById("cc-match-count").textContent = filtered.length + " sampled match" + (filtered.length === 1 ? "" : "es");
    document.getElementById("cc-filter-badge").textContent = filt === "all" && !q ? "Showing all findings" : "Filtered: " + filtered.length;
  }

  /* ==================== GATE 02: FONTS, LAZY IMAGES & FAVICONS ==================== */
  function renderGate02() {
    const fp = DATA.font_preload_coverage;
    const il = DATA.img_lazy_audit;
    const fv = DATA.favicon_link_parity;

    const gaugeWrap = document.getElementById("fmf-gauge-chart");
    clear(gaugeWrap);
    gaugeWrap.appendChild(makeHorizontalBarsSvg(
      "fmf-gauge-svg-title",
      "Percentage coverage for system fonts, clean image lazy-loading, and favicon link parity",
      [
        { label: "Zero webfont CDN", value: 89, color: "#3ee0a8", valueText: "89/89 (100%)" },
        { label: "Images gate clean", value: 61, color: "#3ee0a8", valueText: "61/61 (100%)" },
        { label: "Favicon link parity", value: fv.pages_with_icon_link, color: "#3ad6f2", valueText: fv.pages_with_icon_link + "/" + fv.pages_scanned + " (" + Math.round((fv.pages_with_icon_link / fv.pages_scanned) * 100) + "%)" },
        { label: "Favicon F2 missing", value: fv.pages_without_icon_link, color: "#ff7b89", valueText: fv.pages_without_icon_link + "/" + fv.pages_scanned }
      ],
      89,
      540,
      165
    ));

    const imgWrap = document.getElementById("fmf-img-chart");
    clear(imgWrap);
    imgWrap.appendChild(makeHorizontalBarsSvg(
      "fmf-img-svg-title",
      "Image lazy loading counts and hero LCP lazy risk advisories",
      [
        { label: "Imgs checked", value: il.summary.imgs_checked, color: "#3ad6f2", valueText: String(il.summary.imgs_checked) },
        { label: "Rendered imgs", value: il.summary.rendered_imgs, color: "#3ee0a8", valueText: String(il.summary.rendered_imgs) },
        { label: "Below-fold imgs", value: il.summary.below_fold_imgs, color: "#b794ff", valueText: String(il.summary.below_fold_imgs) },
        { label: "LCP lazy risk adv.", value: il.summary.advisories, color: "#f7b955", valueText: String(il.summary.advisories) },
        { label: "Fold hero imgs", value: il.fold_imgs, color: "#3ad6f2", valueText: String(il.fold_imgs) }
      ],
      il.summary.imgs_checked,
      540,
      155
    ));

    const kpis = document.getElementById("fmf-kpis");
    clear(kpis);
    [
      makeKpi(fp.census.font_preloads + " / " + fp.census.face_urls, "Preloads / @font-face URLs (zero CDN)", "em"),
      makeKpi(il.summary.findings + " / " + il.summary.advisories, "Image findings / LCP advisories", "am"),
      makeKpi(fv.pages_with_icon_link + " / " + fv.pages_scanned, "Pages with local icon link", "cy"),
      makeKpi(String(fv.errors), "F2 iconless pages (no fallback)", "rd"),
      makeKpi(String(fv.icon_links_remote), "Remote favicon hrefs", "em")
    ].forEach(function (k) { kpis.appendChild(k); });

    renderGate02Filtered();
    renderCliCards("cli-grid-fonts-media-favicon", "fonts-media-favicon");

    const tw = document.getElementById("fmf-tables");
    clear(tw);
    tw.appendChild(makeTable(
      "Favicon Parity Missing-Icon Pages (F2 = " + fv.findings.length + ", root_favicon_ico = " + fv.root_favicon_ico + ")",
      "Sanitized findings from reports/favicon-link-parity-2026-12-24.json",
      ["Code", "Page", "Detail"],
      fv.findings.map(function (f) {
        return [f.code, f.page, f.detail];
      })
    ));
    tw.appendChild(makeTable(
      "Image Lazy-Loading LCP Advisories (N = " + il.advisories.length + ")",
      "Advisories from reports/img-lazy-audit-2026-12-24.json",
      ["Page", "Line", "Src", "Verdict"],
      il.advisories.map(function (a) {
        return [a.page, a.line, a.src, a.verdict];
      })
    ));
  }

  function renderGate02Filtered() {
    const fp = DATA.font_preload_coverage;
    const il = DATA.img_lazy_audit;
    const fv = DATA.favicon_link_parity;
    const box = document.getElementById("fmf-detail-box");
    const title = document.getElementById("fmf-list-title");
    const sub = document.getElementById("fmf-list-sub");
    const lbl = document.getElementById("fmf-view-label");
    clear(box);

    if (state.fmfFilter === "favicon-missing") {
      lbl.textContent = "Missing favicon (" + fv.findings.length + ")";
      title.textContent = "Pages Missing Icon Links (F2 iconless_page_no_fallback)";
      sub.textContent = "Snapshot root sanitized to '" + fv.root + "'. 66 pages already carry local favicon links (0 remote, 0 inline, 0 empty href).";
      fv.findings.forEach(function (f) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("span", { class: "sso-row-main", text: f.page }),
          el("span", { class: "sso-tag sso-tag--rd", text: f.code + " · " + f.law })
        ]));
      });
    } else if (state.fmfFilter === "lcp-risk") {
      lbl.textContent = "LCP lazy risk (" + il.advisories.length + ")";
      title.textContent = "Hero / Above-Fold Images with Lazy-Loading Risk";
      sub.textContent = "All 10 items are advisories (0 gate failures). Consider eager loading + fetchpriority=high on true LCP images.";
      il.advisories.forEach(function (a) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("div", null, [
            el("span", { class: "sso-row-main", text: a.page + ":" + a.line }),
            el("div", { class: "sso-row-meta", text: a.src })
          ]),
          el("span", { class: "sso-tag sso-tag--warn", text: a.verdict })
        ]));
      });
    } else if (state.fmfFilter === "with-imgs") {
      lbl.textContent = "Pages w/ images (" + il.pages_with_imgs.length + ")";
      title.textContent = "Pages Carrying Audited <img> Elements";
      sub.textContent = "Per-page lazy vs. eager/default image counts from img-lazy-audit-2026-12-24.json.";
      il.pages_with_imgs.forEach(function (p) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("span", { class: "sso-row-main", text: p.page }),
          el("span", { class: "sso-row-meta", text: p.img_count + " img · lazy:" + p.lazy_count + " · eager:" + p.eager_or_default + " · below-fold:" + p.below_fold_imgs })
        ]));
      });
    } else {
      lbl.textContent = "Zero-webfont pages (" + fp.pages.length + ")";
      title.textContent = "Font-Preload Coverage (89 Pages, 0 Webfont Dependencies)";
      sub.textContent = "First 35 of 89 pages shown. All 89 pages use native system font stacks with 0 unresolved stylesheets.";
      fp.pages.slice(0, 35).forEach(function (p) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("span", { class: "sso-row-main", text: p.page }),
          el("span", { class: "sso-row-meta", text: "css:" + p.css_count + " · @font-face:" + p.faces + " · preloads:" + p.preloads + " · unresolved:" + p.unresolved })
        ]));
      });
    }
  }

  /* ==================== GATE 03: SVG A11Y, VIEWBOX & TABLES ==================== */
  function renderGate03() {
    const sv = DATA.inline_svg_a11y;
    const vb = DATA.svg_viewbox_budget;
    const tc = DATA.table_caption_a11y;

    const svgWrap = document.getElementById("st-svg-chart");
    clear(svgWrap);
    svgWrap.appendChild(makeHorizontalBarsSvg(
      "st-svg-a11y-title",
      "Inline SVG accessibility outcomes and SVG viewBox budget advisories",
      [
        { label: "Decorative SVGs", value: sv.svgs_decorative, color: "#3ad6f2", valueText: String(sv.svgs_decorative) },
        { label: "Named SVGs", value: sv.svgs_named, color: "#3ee0a8", valueText: String(sv.svgs_named) },
        { label: "Over budget (adv)", value: vb.summary.by_law.over_budget || 0, color: "#f7b955", valueText: String(vb.summary.by_law.over_budget || 0) },
        { label: "S1 violations", value: sv.svgs_violation, color: "#ff7b89", valueText: String(sv.svgs_violation) },
        { label: "Runtime viewBox", value: vb.summary.by_law.viewbox_runtime || 0, color: "#b794ff", valueText: String(vb.summary.by_law.viewbox_runtime || 0) },
        { label: "Templated viewBox", value: vb.summary.by_law.viewbox_templated || 0, color: "#b794ff", valueText: String(vb.summary.by_law.viewbox_templated || 0) }
      ],
      sv.svgs_decorative,
      540,
      155
    ));

    const tblWrap = document.getElementById("st-table-chart");
    clear(tblWrap);
    tblWrap.appendChild(makeHorizontalBarsSvg(
      "st-table-a11y-title",
      "Table caption labelling and th scope coverage across 89 pages",
      [
        { label: "T6 missing scope", value: tc.census.rules.T6 || 0, color: "#ff7b89", valueText: String(tc.census.rules.T6 || 0) },
        { label: "Scoped <th>", value: tc.census.th_scoped, color: "#3ee0a8", valueText: tc.census.th_scoped + "/" + tc.census.th },
        { label: "T1 unlabelled tbl", value: tc.census.rules.T1 || 0, color: "#f7b955", valueText: tc.census.rules.T1 + "/" + tc.census.tables },
        { label: "Labelled tables", value: tc.census.labelled_tables, color: "#3ad6f2", valueText: String(tc.census.labelled_tables) },
        { label: "T5 findings", value: tc.census.rules.T5 || 0, color: "#b794ff", valueText: String(tc.census.rules.T5 || 0) }
      ],
      tc.census.rules.T6 || 1,
      540,
      155
    ));

    const kpis = document.getElementById("st-kpis");
    clear(kpis);
    [
      makeKpi(sv.svgs_named + " + " + sv.svgs_decorative, "Named + decorative SVGs (of " + sv.svgs_total + ")", "em"),
      makeKpi(String(sv.svgs_violation), "S1 svg_missing_role violations", "rd"),
      makeKpi(vb.svg_files + " / " + vb.inline_blocks, "SVG files / inline blocks (0 errors)", "cy"),
      makeKpi(tc.census.labelled_tables + " / " + tc.census.tables, "Labelled / total HTML tables", "am"),
      makeKpi(tc.census.th_scoped + " / " + tc.census.th, "Scoped / total <th> headers", "am")
    ].forEach(function (k) { kpis.appendChild(k); });

    renderGate03Filtered();
    renderCliCards("cli-grid-svg-tables", "svg-tables");

    const tw = document.getElementById("st-tables");
    clear(tw);
    tw.appendChild(makeTable(
      "Inline-SVG S1 Violations (" + sv.findings.length + ")",
      "Findings from reports/inline-svg-a11y.json",
      ["Law", "Code", "Page", "Line", "Detail"],
      sv.findings.map(function (f) {
        return [f.law, f.code, f.page, f.line, f.detail];
      })
    ));
    tw.appendChild(makeTable(
      "SVG ViewBox Budget Advisories (" + vb.findings.length + ", 0 errors)",
      "Advisories from reports/svg-viewbox-budget-2026-12-24.json",
      ["Law", "Severity", "Where", "Detail"],
      vb.findings.map(function (f) {
        return [f.law, f.severity, f.where, f.detail];
      })
    ));
    tw.appendChild(makeTable(
      "Top 25 Pages by Unlabelled Table Count",
      "Sorted summary from reports/table-caption-a11y-audit-2026-12-24.json",
      ["Page", "Tables", "Labelled", "Unlabelled (T1)", "<th> Total", "Unscoped (T6)"],
      tc.pages.slice(0, 25).map(function (p) {
        return [p.page, p.tables, p.labelled, p.unlabelled, p.th, p.unscoped_th];
      })
    ));
  }

  function renderGate03Filtered() {
    const sv = DATA.inline_svg_a11y;
    const vb = DATA.svg_viewbox_budget;
    const tc = DATA.table_caption_a11y;
    const box = document.getElementById("st-detail-box");
    const title = document.getElementById("st-list-title");
    const sub = document.getElementById("st-list-sub");
    const lbl = document.getElementById("st-view-label");
    clear(box);

    if (state.stFilter === "tables") {
      lbl.textContent = "Table caption gaps (" + tc.pages.length + " pages)";
      title.textContent = "Top Pages with Unlabelled Tables & Unscoped <th> Headers";
      sub.textContent = "Showing top 30 of " + tc.pages.length + " pages containing tables (" + tc.census.tables + " tables total, " + fmt(tc.findings_total) + " raw findings).";
      tc.pages.slice(0, 30).forEach(function (p) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("span", { class: "sso-row-main", text: p.page }),
          el("span", { class: "sso-row-meta", text: "tbl:" + p.tables + " (T1:" + p.unlabelled + ") · th:" + p.th + " (T6:" + p.unscoped_th + ")" })
        ]));
      });
    } else if (state.stFilter === "svg-s1") {
      lbl.textContent = "SVG S1 violations (" + sv.findings.length + ")";
      title.textContent = "Inline-SVG Accessibility Violations (S1 svg_missing_role)";
      sub.textContent = "All 8 violations sit on index.html decorative/icon SVGs lacking role='img' or aria-hidden='true'.";
      sv.findings.forEach(function (f) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("div", null, [
            el("span", { class: "sso-tag sso-tag--rd", text: f.law + " · " + f.code }),
            document.createTextNode(" "),
            el("span", { class: "sso-row-main", text: f.page + ":" + f.line })
          ]),
          el("div", { class: "sso-row-meta", text: f.detail })
        ]));
      });
    } else {
      lbl.textContent = "ViewBox advisories (" + vb.findings.length + ")";
      title.textContent = "SVG ViewBox & Size Budget Advisories (0 Errors)";
      sub.textContent = "Caps: " + fmt(vb.max_file_bytes) + " B/file, " + fmt(vb.max_inline_chars) + " inline chars. Total SVG files: " + fmt(vb.svg_file_bytes) + " B.";
      vb.findings.forEach(function (f) {
        box.appendChild(el("div", { class: "sso-row-item" }, [
          el("div", null, [
            el("span", { class: "sso-tag sso-tag--warn", text: f.law }),
            document.createTextNode(" "),
            el("span", { class: "sso-row-main", text: f.where })
          ]),
          el("div", { class: "sso-row-meta", text: f.detail })
        ]));
      });
    }
  }

  /* ==================== GATE 04: SECURITY HEADERS & ORIGINS ==================== */
  function renderGate04() {
    const sh = DATA.security_headers;
    const tp = DATA.third_party_origins;

    const originsWrap = document.getElementById("so-origins-chart");
    clear(originsWrap);
    originsWrap.appendChild(makeHorizontalBarsSvg(
      "so-origins-svg-title",
      "Third-party origins zero-CDN verification across 53 scanned portfolio pages",
      [
        { label: "Pages scanned", value: tp.scanned, color: "#3ad6f2", valueText: tp.scanned + " (1 skipped)" },
        { label: "Clean (0 external)", value: tp.scanned - tp.findings.length, color: "#3ee0a8", valueText: (tp.scanned - tp.findings.length) + "/" + tp.scanned + " (100%)" },
        { label: "External origins", value: Object.keys(tp.origins).length, color: "#ff7b89", valueText: "0" },
        { label: "C1 csp_meta adv.", value: tp.csp_meta_missing_count, color: "#f7b955", valueText: String(tp.csp_meta_missing_count) }
      ],
      tp.scanned,
      540,
      155
    ));

    const kpis = document.getElementById("so-kpis");
    clear(kpis);
    [
      makeKpi(sh.counts.sites + " profiles", "Synthetic security-header fixtures", "pu"),
      makeKpi(sh.counts.findings + " / " + sh.counts.advisories, "Fixture findings / advisories", "am"),
      makeKpi(tp.scanned + " / " + (tp.scanned + tp.skipped.length), "Pages scanned for origins", "cy"),
      makeKpi(String(Object.keys(tp.origins).length), "Third-party external origins", "em"),
      makeKpi(String(tp.findings.length), "Origin policy violations", "em")
    ].forEach(function (k) { kpis.appendChild(k); });

    // Rule kind pills
    const kindWrap = document.getElementById("so-kind-pills");
    clear(kindWrap);
    Object.keys(sh.by_kind).sort().forEach(function (k) {
      kindWrap.appendChild(el("span", {
        class: "sso-tag " + (k.indexOf("missing") !== -1 || k.indexOf("wildcard") !== -1 || k.indexOf("unsafe") !== -1 ? "sso-tag--rd" : "sso-tag--warn"),
        text: k + ": " + sh.by_kind[k]
      }));
    });

    // Complete 10-CLI index table
    const cliWrap = document.getElementById("so-cli-index-wrap");
    clear(cliWrap);
    cliWrap.appendChild(makeTable(
      null,
      "Complete 10-script copy-only parity index mapped to Static Site Observatory (7,088 total lines)",
      ["Script", "Lines", "Schema", "Flags", "Copy-Only Command"],
      DATA.parity_clis.map(function (c) {
        return [
          el("code", { text: c.script }),
          c.lines,
          c.schema,
          c.flags.length,
          el("code", { text: c.sample_cmd })
        ];
      })
    ));

    renderGate04Filtered();

    const tw = document.getElementById("so-tables");
    clear(tw);
    tw.appendChild(makeTable(
      "Security-Header Fixture Findings (" + sh.findings.length + ", SYNTHETIC)",
      "Findings from reports/security-headers-audit.json",
      ["Site Fixture", "Header", "Directive", "Kind", "Detail"],
      sh.findings.map(function (f) {
        return [f.site, f.header || "-", f.directive || "-", f.kind, f.detail];
      })
    ));
    tw.appendChild(makeTable(
      "Third-Party Origins Sample (first 25 of " + tp.scanned + " scanned pages, SITE-AUDIT)",
      "Sample from reports/third-party-origins.json (skipped: " + tp.skipped.join(", ") + ")",
      ["Page", "External Origins", "Findings", "CSP Meta", "Advisories"],
      tp.pages_sample.map(function (p) {
        return [p.page, p.origins_count, p.findings_count, p.csp_meta ? "present" : "missing", p.advisories.join(", ") || "none"];
      })
    ));
  }

  function renderGate04Filtered() {
    const sh = DATA.security_headers;
    const sites = sh.sites.filter(function (site) {
      if (state.soFilter === "clean") return site.findings === 0 && site.advisories === 0;
      if (state.soFilter === "findings") return site.findings > 0;
      return true;
    });
    const labelMap = {
      all: "All 10 profiles",
      clean: "Clean baseline (" + sites.length + ")",
      findings: "With findings (" + sites.length + ")"
    };
    document.getElementById("so-view-label").textContent = labelMap[state.soFilter] || state.soFilter;

    const chartWrap = document.getElementById("so-headers-chart");
    clear(chartWrap);
    const maxSum = 4;
    chartWrap.appendChild(makeHorizontalBarsSvg(
      "so-headers-svg-title",
      "Security header findings and advisories per synthetic fixture profile",
      sites.map(function (site) {
        return {
          label: site.name,
          value: site.findings,
          secondaryValue: site.advisories,
          color: site.findings === 0 ? "#3ee0a8" : "#ff7b89",
          secondaryColor: "#f7b955",
          valueText: site.findings + "F / " + site.advisories + "A"
        };
      }),
      maxSum,
      540,
      180
    ));
  }

  /* ==================== PRINT BRIEF (<= 2 PAGES) ==================== */
  function renderPrintBrief() {
    const wrap = document.getElementById("sso-print-brief");
    if (!wrap) return;
    clear(wrap);

    wrap.appendChild(el("h2", { class: "sso-pb-heading", text: "1. Live Audit Summary — 10 reports/*.json Inputs (9 Site-Audit + 1 Synthetic Fixture, N = " + fmt(DATA.n_primary_total) + ")" }));
    const dt = DATA.dark_token_parity;
    const cu = DATA.css_unused_custom_prop;
    const fp = DATA.font_preload_coverage;
    const il = DATA.img_lazy_audit;
    const fv = DATA.favicon_link_parity;
    const sv = DATA.inline_svg_a11y;
    const vb = DATA.svg_viewbox_budget;
    const tc = DATA.table_caption_a11y;
    const sh = DATA.security_headers;
    const tp = DATA.third_party_origins;

    const rows = [
      ["dark-token-parity-audit.json", "SITE-AUDIT", "4 CSS / 68 tok", dt.counts.findings + "F / " + dt.counts.advisories + "A", "0 errors; 3 alt_scope_missing, 1 print advisory"],
      ["css-unused-custom-prop-2026-12-24.json", "SITE-AUDIT", "168 declared", cu.census.dead_tokens + "F / " + cu.census.advisories + "A", "161 live, 7 L1 dead, 20 dangling, 0 unlinked CSS"],
      ["font-preload-coverage-audit-2026-12-24.json", "SITE-AUDIT", fp.census.pages + " pages", "0F / " + fp.census.advisories + "A", "System font stack; 0 @font-face, 0 external font CDN"],
      ["img-lazy-audit-2026-12-24.json", "SITE-AUDIT", il.summary.imgs_checked + " imgs", "0F / " + il.summary.advisories + "A", "60 rendered, 29 below-fold, 10 hero_lcp_lazy_risk"],
      ["favicon-link-parity-2026-12-24.json", "SITE-AUDIT", fv.pages_scanned + " pages", fv.errors + "F / 0A", "66 local icon links (0 remote); 23 F2 snapshot gaps"],
      ["inline-svg-a11y.json", "SITE-AUDIT", sv.svgs_total + " SVGs", sv.findings_total + "F / 0A", "44 named, 78 decorative, 8 S1 on index.html"],
      ["svg-viewbox-budget-2026-12-24.json", "SITE-AUDIT", vb.svg_files + " files / " + vb.inline_blocks + " blk", "0F / " + vb.summary.advisories + "A", "11 over_budget, 4 runtime, 3 templated"],
      ["table-caption-a11y-audit-2026-12-24.json", "SITE-AUDIT", tc.census.tables + " tables", fmt(tc.findings_total) + "F / 0A", "11 labelled (176 T1); 229/845 th scoped (616 T6)"],
      ["security-headers-audit.json", "SYNTHETIC", sh.counts.sites + " fixtures", sh.counts.findings + "F / " + sh.counts.advisories + "A", "2 clean, 8 defect profiles across 20 rule kinds"],
      ["third-party-origins.json", "SITE-AUDIT", tp.scanned + " pages", "0F / " + tp.advisories_total + "A", "0 external origins; 53 C1 csp_meta_missing advisories"]
    ];
    const t1 = el("table", { class: "sso-pb-table" }, [
      el("thead", null, el("tr", null, ["Report", "Provenance", "Scope", "F/A", "Headline Result"].map(function (h) { return el("th", { scope: "col", text: h }); }))),
      el("tbody", null, rows.map(function (r) {
        return el("tr", null, r.map(function (c) { return el("td", { text: c }); }));
      }))
    ]);
    wrap.appendChild(t1);

    wrap.appendChild(el("h2", { class: "sso-pb-heading", text: "2. Copy-Only Auditor CLI Parity Directory — 10 scripts/*.py (" + fmt(DATA.parity_cli_lines_total) + " Lines)" }));
    const t2 = el("table", { class: "sso-pb-table" }, [
      el("thead", null, el("tr", null, ["Script Path", "Lines", "Schema", "Read-Only Invocation"].map(function (h) { return el("th", { scope: "col", text: h }); }))),
      el("tbody", null, DATA.parity_clis.map(function (c) {
        return el("tr", null, [c.script, String(c.lines), c.schema, c.sample_cmd].map(function (v) { return el("td", { text: v }); }));
      }))
    ]);
    wrap.appendChild(t2);
    wrap.appendChild(el("p", {
      class: "sso-lede",
      text: "Triad complete (PF-24 cli-mobile-telemetry-lab.html · PF-25 case-study-taxonomy-lab.html · PF-26 static-site-observatory.html). Unified Cmd/Ctrl+K search index synced to 82 entries. Zero external CDNs, pii_paths=0, $0.00 offline."
    }));
  }

  /* ==================== EXPORT HANDLERS ==================== */
  function buildExportData(lab) {
    if (lab === "contrast-css") {
      return {
        json: { dark_token_parity: DATA.dark_token_parity, css_unused_custom_prop: DATA.css_unused_custom_prop },
        headers: ["source", "rule_or_file", "count_or_line", "detail"],
        rows: DATA.dark_token_parity.findings.map(function (f) {
          return ["dark-token-parity", f.file, f.line, f.detail];
        }).concat(DATA.css_unused_custom_prop.findings.map(function (f) {
          return ["css-unused-custom-prop", f.rule, f.line, f.name + ": " + f.detail];
        }))
      };
    }
    if (lab === "fonts-media-favicon") {
      return {
        json: { font_preload_coverage: DATA.font_preload_coverage, img_lazy_audit: DATA.img_lazy_audit, favicon_link_parity: DATA.favicon_link_parity },
        headers: ["source", "code_or_verdict", "page", "detail"],
        rows: DATA.favicon_link_parity.findings.map(function (f) {
          return ["favicon-link-parity", f.code, f.page, f.detail];
        }).concat(DATA.img_lazy_audit.advisories.map(function (a) {
          return ["img-lazy-audit", a.verdict, a.page, a.src + ":" + a.line];
        }))
      };
    }
    if (lab === "svg-tables") {
      return {
        json: { inline_svg_a11y: DATA.inline_svg_a11y, svg_viewbox_budget: DATA.svg_viewbox_budget, table_caption_a11y: DATA.table_caption_a11y },
        headers: ["source", "law_or_metric", "location", "detail"],
        rows: DATA.inline_svg_a11y.findings.map(function (f) {
          return ["inline-svg-a11y", f.law, f.page + ":" + f.line, f.detail];
        }).concat(DATA.svg_viewbox_budget.findings.map(function (f) {
          return ["svg-viewbox-budget", f.law, f.where, f.detail];
        })).concat(DATA.table_caption_a11y.pages.slice(0, 25).map(function (p) {
          return ["table-caption-a11y", "T1:" + p.unlabelled + "/T6:" + p.unscoped_th, p.page, "tables=" + p.tables + ",th=" + p.th];
        }))
      };
    }
    return {
      json: { security_headers: DATA.security_headers, third_party_origins: DATA.third_party_origins, parity_clis: DATA.parity_clis },
      headers: ["source", "name", "findings", "advisories"],
      rows: DATA.security_headers.sites.map(function (site) {
        return ["security-headers-synthetic", site.name, site.findings, site.advisories];
      }).concat([["third-party-origins-site-audit", "scanned=" + DATA.third_party_origins.scanned, DATA.third_party_origins.findings.length, DATA.third_party_origins.advisories_total]])
    };
  }

  /* ==================== TABS & EVENTS ==================== */
  function selectTab(tabId, focusTab) {
    if (TAB_ORDER.indexOf(tabId) === -1) return;
    state.activeTab = tabId;
    TAB_ORDER.forEach(function (id) {
      const btn = document.getElementById("tab-" + id);
      const panel = document.getElementById("panel-" + id);
      const active = id === tabId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.setAttribute("tabindex", active ? "0" : "-1");
      if (active) panel.removeAttribute("hidden");
      else panel.setAttribute("hidden", "");
      if (active && focusTab) btn.focus();
    });
  }

  function wireTabs() {
    document.querySelectorAll(".sso-tab").forEach(function (btn) {
      btn.addEventListener("click", function () {
        selectTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
        const idx = TAB_ORDER.indexOf(btn.getAttribute("data-tab"));
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          selectTab(TAB_ORDER[(idx + 1) % TAB_ORDER.length], true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          selectTab(TAB_ORDER[(idx - 1 + TAB_ORDER.length) % TAB_ORDER.length], true);
        } else if (ev.key === "Home") {
          ev.preventDefault();
          selectTab(TAB_ORDER[0], true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          selectTab(TAB_ORDER[TAB_ORDER.length - 1], true);
        }
      });
    });
  }

  function wireControls() {
    document.querySelectorAll("[data-cc-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ccFilter = btn.getAttribute("data-cc-filter");
        document.querySelectorAll("[data-cc-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderGate01Filtered();
      });
    });
    const ccSearch = document.getElementById("cc-search");
    if (ccSearch) {
      ccSearch.addEventListener("input", function () {
        state.ccSearch = ccSearch.value || "";
        renderGate01Filtered();
      });
    }

    document.querySelectorAll("[data-fmf-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.fmfFilter = btn.getAttribute("data-fmf-filter");
        document.querySelectorAll("[data-fmf-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderGate02Filtered();
      });
    });

    document.querySelectorAll("[data-st-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.stFilter = btn.getAttribute("data-st-filter");
        document.querySelectorAll("[data-st-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderGate03Filtered();
      });
    });

    document.querySelectorAll("[data-so-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.soFilter = btn.getAttribute("data-so-filter");
        document.querySelectorAll("[data-so-filter]").forEach(function (b) {
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        renderGate04Filtered();
      });
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const lab = btn.getAttribute("data-lab");
        const kind = btn.getAttribute("data-export");
        const payload = buildExportData(lab);
        const statusEl = document.getElementById("status-" + lab);
        if (kind === "json") {
          downloadBlob("static-site-observatory-" + lab + ".json", JSON.stringify(payload.json, null, 2), "application/json");
          if (statusEl) statusEl.textContent = "Exported JSON (" + lab + ")";
        } else {
          const lines = [payload.headers.map(csvCell).join(",")].concat(
            payload.rows.map(function (r) { return r.map(csvCell).join(","); })
          );
          downloadBlob("static-site-observatory-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          if (statusEl) statusEl.textContent = "Exported CSV (" + payload.rows.length + " rows)";
        }
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = document.getElementById(btn.getAttribute("data-copy-target"));
        if (target) copyText(target.textContent || "", btn);
      });
    });
  }

  renderGate01();
  renderGate02();
  renderGate03();
  renderGate04();
  renderPrintBrief();
  wireTabs();
  wireControls();
})();
