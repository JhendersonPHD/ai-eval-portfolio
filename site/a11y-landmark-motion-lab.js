/* ===========================================================================
 * a11y-landmark-motion-lab.js — PF-28 / W61-2
 * Zero-CDN, offline, textContent-only DOM construction.
 * Strict safe DOM APIs only: createElement, createElementNS, textContent.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.A11Y_LANDMARK_MOTION_LAB_DATA;
  if (!DATA) return;

  var SVG_NS = "http://www.w3.org/2000/svg";
  var LAB_IDS = ["landmark-order", "focus-motion", "svg-heading", "contrast-print"];

  var COL = {
    bg: "#07090e",
    panel: "#131a25",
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

  /* ---------- Safe DOM helpers (textContent-only) ---------- */
  function clear(el) {
    while (el && el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function h(tag, attrs, children) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          el.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children !== undefined && children !== null) {
      var list = Array.isArray(children) ? children : [children];
      list.forEach(function (c) {
        if (c === null || c === undefined || c === false) return;
        if (typeof c === "string" || typeof c === "number") {
          el.appendChild(document.createTextNode(String(c)));
        } else {
          el.appendChild(c);
        }
      });
    }
    return el;
  }

  function s(tag, attrs, text) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          el.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== undefined && text !== null) {
      el.textContent = String(text);
    }
    return el;
  }

  function makeSvg(w, ht, titleText) {
    var svg = s("svg", {
      viewBox: "0 0 " + w + " " + ht,
      role: "img",
      "aria-label": titleText
    });
    svg.appendChild(s("title", null, titleText));
    return svg;
  }

  function buildKpi(label, val, sub, tone) {
    var cls = "alm-kpi-val" + (tone ? " alm-kpi-val--" + tone : "");
    return h("div", { class: "alm-kpi" }, [
      h("span", { class: "alm-kpi-label" }, label),
      h("strong", { class: cls }, val),
      h("span", { class: "alm-kpi-sub" }, sub)
    ]);
  }

  function buildTable(caption, headers, rows) {
    var thead = h("thead", null, h("tr", null, headers.map(function (hd) {
      return h("th", { scope: "col" }, hd);
    })));
    var tbody = h("tbody", null, rows.map(function (r) {
      return h("tr", null, r.map(function (cell) {
        return h("td", null, cell);
      }));
    }));
    return h("table", { class: "alm-table" }, [
      h("caption", null, caption),
      thead,
      tbody
    ]);
  }

  function csvCell(v) {
    var str = String(v === null || v === undefined ? "" : v);
    if (/^[=+\-@\t\r]/.test(str)) {
      str = "'" + str;
    }
    if (/[",\n\r]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = h("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function setStatus(id, msg) {
    var el = document.getElementById(id);
    if (!el) return;
    if (el.textContent === msg) {
      /* Identical text on an aria-live region is not re-announced by AT:
         clear first, then restore on the next tick so repeat activations
         (skip link pressed twice, same export twice) still speak. */
      el.textContent = "";
      window.setTimeout(function () {
        el.textContent = msg;
      }, 30);
      return;
    }
    el.textContent = msg;
  }

  /* ---------- W929: skip-link feedback + reduced-motion note ---------- */
  var SKIP_FEEDBACK_TEXT = "Skipped to accessibility workbenches — focus moved to the main landmark.";
  var SKIP_MISSING_TEXT = "Skip link target not found — main landmark missing.";
  var REDUCED_MOTION_NOTE = "Reduced motion is on for this device: a11y-landmark-motion-lab.css disables animation, transitions, and smooth scrolling under @media (prefers-reduced-motion: reduce) (WCAG 2.3.3). The LAB 02 table below still lists the R1 baseline recorded in reduced-motion-audit.json — it is a static audit fixture, not live motion.";
  var REDUCED_MOTION_OFF_NOTE = "Reduced motion is off for this device: the motion guard in a11y-landmark-motion-lab.css is inactive, so animations and transitions run as authored.";

  function reducedMotionPreferred() {
    return typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function reducedMotionNote() {
    return reducedMotionPreferred() ? REDUCED_MOTION_NOTE : "";
  }

  /* Only in-page fragment hrefs are fed to querySelector: an empty, absent, or
     otherwise malformed href would throw a SyntaxError and kill the handler
     before any announcement. */
  function resolveSkipTarget(skip) {
    var href = skip.getAttribute("href");
    if (typeof href !== "string" || !/^#[A-Za-z][A-Za-z0-9_:.-]*$/.test(href)) return null;
    return document.querySelector(href);
  }

  function wireSkipLink() {
    var skip = document.querySelector(".alm-skip");
    if (!skip) return;
    skip.addEventListener("click", function (ev) {
      var target = resolveSkipTarget(skip);
      ev.preventDefault();
      if (!target) {
        setStatus("lm-status", SKIP_MISSING_TEXT);
        return;
      }
      target.setAttribute("tabindex", "-1");
      target.focus();
      setStatus("lm-status", SKIP_FEEDBACK_TEXT);
    });
  }

  /* fm-status lives inside the LAB 02 panel, which is hidden unless that tab is
     active; motion-status sits in the page header so the preference state is
     always visible and announced. */
  function announceMotionPreference() {
    var note = reducedMotionNote();
    setStatus("motion-status", note || REDUCED_MOTION_OFF_NOTE);
    setStatus("fm-status", note || REDUCED_MOTION_OFF_NOTE);
  }

  function wireMotionPreferenceChanges() {
    if (typeof window.matchMedia !== "function") return;
    var mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (!mq || typeof mq.addEventListener !== "function") return;
    mq.addEventListener("change", announceMotionPreference);
  }

  function trunc(str, maxLen) {
    var t = String(str || "");
    return t.length > maxLen ? t.slice(0, maxLen - 1) + "\u2026" : t;
  }

  /* ---------- Copy buttons ---------- */
  function copyText(text, btn, statusId) {
    var orig = btn.textContent;
    function done(ok) {
      btn.textContent = ok ? "Copied" : "Select manually";
      if (statusId) setStatus(statusId, ok ? "CLI copied to clipboard." : "Clipboard blocked — select text manually.");
      window.setTimeout(function () { btn.textContent = orig; }, 1600);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    } else {
      done(false);
    }
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-copy-target]");
    if (!btn) return;
    var pre = document.getElementById(btn.getAttribute("data-copy-target"));
    if (pre) copyText(pre.textContent, btn, null);
  });

  /* ---------- ARIA Tabs ---------- */
  function activateTab(tabId, focusTab) {
    LAB_IDS.forEach(function (id) {
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) tab.focus();
      }
      if (panel) {
        if (active) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "");
      }
    });
  }

  LAB_IDS.forEach(function (id, idx) {
    var tab = document.getElementById("tab-" + id);
    if (!tab) return;
    tab.addEventListener("click", function () {
      activateTab(id, false);
    });
    tab.addEventListener("keydown", function (ev) {
      var nextIdx = -1;
      if (ev.key === "ArrowRight") nextIdx = (idx + 1) % LAB_IDS.length;
      else if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length;
      else if (ev.key === "Home") nextIdx = 0;
      else if (ev.key === "End") nextIdx = LAB_IDS.length - 1;
      if (nextIdx >= 0) {
        ev.preventDefault();
        activateTab(LAB_IDS[nextIdx], true);
      }
    });
  });

  /* ---------- State ---------- */
  var state = {
    lmFilter: "all",
    lmQuery: "",
    fmDefects: {
      k1_pos_tabindex: false,
      a1_hidden_focus: false,
      f78_outline_none: false,
      r1_no_reduced: false,
      vp_no_zoom: false
    },
    svgFilter: "all",
    hdMode: "defect",
    cpFloor: 4.5,
    cpSev: "all",
    cpSheet: "all"
  };

  /* =====================================================================
   * LAB 01: ARIA Landmark Order & Skip-Link Matrix
   * ===================================================================== */
  function getFilteredLmPages() {
    var pages = DATA.aria_landmark_audit.pages;
    var q = state.lmQuery.trim().toLowerCase();
    return pages.filter(function (p) {
      if (q && p.page.toLowerCase().indexOf(q) === -1) return false;
      var r = p.by_role || {};
      if (state.lmFilter === "clean") return p.findings === 0;
      if (state.lmFilter === "complete") return r.banner > 0 && r.contentinfo > 0 && r.main > 0 && r.navigation > 0;
      if (state.lmFilter === "no-main") return !r.main;
      if (state.lmFilter === "no-banner") return !r.banner;
      if (state.lmFilter === "label-defect") {
        return DATA.aria_landmark_audit.findings.some(function (f) {
          return f.page === p.page && (f.rule.indexOf("L6") === 0 || f.rule.indexOf("L7") === 0);
        });
      }
      return true;
    });
  }

  function renderLab1() {
    var lm = DATA.aria_landmark_audit;
    var ls = DATA.landmark_skip_audit;
    var lg = DATA.html_lang_attr;
    var filtered = getFilteredLmPages();

    var activeBadge = document.getElementById("lm-active-badge");
    activeBadge.textContent = filtered.length + " PAGES";
    document.getElementById("lm-count-label").textContent = filtered.length + " shown";

    var filterNames = {
      all: "All Pages (89)",
      clean: "Zero Findings (14)",
      complete: "4 Core Roles (15)",
      "no-main": "Missing Main (23)",
      "no-banner": "Missing Banner (61)",
      "label-defect": "L6/L7 Label Defects (3)"
    };
    document.getElementById("lm-filter-label").textContent = filterNames[state.lmFilter] || "All";

    var kpis = document.getElementById("lm-kpis");
    clear(kpis);
    kpis.appendChild(buildKpi("Pages Audited", String(lm.census.pages), "site/ HTML census", "cy"));
    kpis.appendChild(buildKpi("Complete Core Roles", String(lm.census.pages_complete), "14 zero-finding + index.html", "em"));
    kpis.appendChild(buildKpi("Gate Findings", String(lm.census.findings), "L1-L9 (rc=" + lm.rc + ")", "rd"));
    kpis.appendChild(buildKpi("Advisories", String(lm.census.advisories), "A1-A8 census items", "am"));
    kpis.appendChild(buildKpi("HTML lang Clean", lg.pages_clean + "/" + lg.pages_judged, "1 fragment adv (rc=" + lg.rc + ")", "em"));
    kpis.appendChild(buildKpi("Skip Fixture", ls.findings.length + " err / " + ls.advisories.length + " adv", "SYNTHETIC bad fixture", "pu"));

    /* Chart 1: Gate + Advisory rule counts */
    var rc = lm.rule_counts;
    var ruleRows = [];
    Object.keys(rc.gate).forEach(function (k) {
      ruleRows.push({ label: k, count: rc.gate[k], kind: "gate" });
    });
    Object.keys(rc.advisory).forEach(function (k) {
      ruleRows.push({ label: k, count: rc.advisory[k], kind: "advisory" });
    });
    var maxRule = Math.max.apply(null, ruleRows.map(function (r) { return r.count; }).concat([1]));
    var cw1 = 760;
    var rh = 24;
    var ch1 = 36 + ruleRows.length * rh + 14;
    var svg1 = makeSvg(cw1, ch1, "ARIA landmark gate and advisory rule counts across 89 site pages");
    svg1.appendChild(s("text", { x: 10, y: 20, fill: COL.fg3, "font-size": 11, "font-family": "ui-monospace, monospace" }, "GATE RULES (L1-L9, coral) & ADVISORY RULES (A1-A8, amber) — CLICK BAR FOR DETAIL"));
    ruleRows.forEach(function (row, i) {
      var y = 34 + i * rh;
      var bw = Math.round((row.count / maxRule) * 410);
      var fill = row.kind === "gate" ? (row.count > 0 ? COL.rd : COL.line2) : (row.count > 0 ? COL.am : COL.line2);
      var g = s("g", { class: "alm-svg-click", tabindex: "0", role: "button", "aria-label": row.label + ": " + row.count + " " + row.kind });
      g.appendChild(s("rect", { class: "alm-bar-hit", x: 6, y: y, width: cw1 - 12, height: rh - 3, rx: 4, fill: "transparent" }));
      g.appendChild(s("text", { x: 12, y: y + 15, fill: row.count > 0 ? COL.fg : COL.fg3, "font-size": 11.5, "font-family": "ui-monospace, monospace" }, row.label));
      g.appendChild(s("rect", { x: 268, y: y + 4, width: 410, height: 13, rx: 3, fill: COL.panel }));
      if (bw > 0) g.appendChild(s("rect", { x: 268, y: y + 4, width: Math.max(bw, 4), height: 13, rx: 3, fill: fill }));
      g.appendChild(s("text", { x: 690, y: y + 15, fill: row.count > 0 ? fill : COL.fg3, "font-size": 11.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, String(row.count)));
      function pick() {
        var sample = (row.kind === "gate" ? lm.findings : lm.advisories).find(function (f) { return f.rule === row.label; });
        var detail = sample ? ("Example: " + sample.page + ":" + sample.line + " — " + sample.detail) : "0 occurrences across all 89 audited pages.";
        document.getElementById("lm-rule-detail").textContent = row.label + " [" + row.kind.toUpperCase() + "] · count=" + row.count + " · " + detail;
      }
      g.addEventListener("click", pick);
      g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(); } });
      svg1.appendChild(g);
    });
    var c1 = document.getElementById("lm-rules-chart");
    clear(c1);
    c1.appendChild(svg1);

    /* Chart 2: Page x Role Matrix (show up to 14 rows for legibility) */
    var roles = ["banner", "navigation", "main", "contentinfo", "region"];
    var shortRoles = ["BAN", "NAV", "MAIN", "INFO", "REG"];
    var sorted = filtered.slice().sort(function (a, b) {
      return (b.findings - a.findings) || a.page.localeCompare(b.page);
    });
    var slice = sorted.slice(0, 14);
    var mw = 480;
    var mh = 44 + Math.max(slice.length, 1) * 24 + 14;
    var svg2 = makeSvg(mw, mh, "Page by ARIA landmark role coverage matrix");
    svg2.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "PAGE (" + slice.length + "/" + filtered.length + " SHOWN)"));
    shortRoles.forEach(function (sr, j) {
      svg2.appendChild(s("text", { x: 244 + j * 40, y: 18, fill: COL.cy, "font-size": 10, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, sr));
    });
    svg2.appendChild(s("text", { x: 446, y: 18, fill: COL.fg3, "font-size": 10, "text-anchor": "end", "font-family": "ui-monospace, monospace" }, "ERR"));
    if (slice.length === 0) {
      svg2.appendChild(s("text", { x: 12, y: 50, fill: COL.fg3, "font-size": 12, "font-family": "ui-monospace, monospace" }, "No pages match the active filter/search."));
    } else {
      slice.forEach(function (p, i) {
        var y = 32 + i * 24;
        var g = s("g", { class: "alm-svg-click", tabindex: "0", role: "button", "aria-label": p.page + " findings " + p.findings });
        g.appendChild(s("rect", { class: "alm-bar-hit", x: 4, y: y, width: mw - 8, height: 21, rx: 4, fill: i % 2 === 0 ? "rgba(19,26,37,0.55)" : "transparent" }));
        g.appendChild(s("text", { x: 10, y: y + 14, fill: COL.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, trunc(p.page, 31)));
        roles.forEach(function (roleName, j) {
          var cnt = (p.by_role && p.by_role[roleName]) || 0;
          var cx = 244 + j * 40;
          g.appendChild(s("rect", {
            x: cx - 14, y: y + 3, width: 28, height: 15, rx: 3,
            fill: cnt > 0 ? (roleName === "region" ? COL.cy : COL.em) : COL.panel,
            stroke: cnt > 0 ? "none" : COL.line2
          }));
          g.appendChild(s("text", {
            x: cx, y: y + 14, "text-anchor": "middle", "font-size": 9.5, "font-weight": "700",
            fill: cnt > 0 ? COL.bg : COL.fg3, "font-family": "ui-monospace, monospace"
          }, String(cnt)));
        });
        g.appendChild(s("text", {
          x: 446, y: y + 14, "text-anchor": "end", "font-size": 10.5, "font-weight": "700",
          fill: p.findings === 0 ? COL.em : COL.rd, "font-family": "ui-monospace, monospace"
        }, String(p.findings)));
        function pickPage() {
          document.getElementById("lm-page-detail").textContent =
            p.page + " · landmarks=" + p.landmarks + " · named=" + p.named + " · findings=" + p.findings + " · roles=" + JSON.stringify(p.by_role);
        }
        g.addEventListener("click", pickPage);
        g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickPage(); } });
        svg2.appendChild(g);
      });
    }
    var c2 = document.getElementById("lm-matrix-chart");
    clear(c2);
    c2.appendChild(svg2);

    /* Chart 3: HTML lang & synthetic skip fixture */
    var items3 = [
      { label: "lang=en clean pages (site-audit)", val: lg.pages_clean, max: 89, col: COL.em },
      { label: "lang fragment adv A1 (page.html)", val: lg.advisories, max: 89, col: COL.am },
      { label: "lang errors L1-L5 (site-audit)", val: lg.errors, max: 89, col: COL.line2 },
      { label: "skip main_multiple (SYNTHETIC)", val: ls.by_law.main_multiple || 0, max: 3, col: COL.rd },
      { label: "skip nav_unlabeled (SYNTHETIC)", val: ls.by_law.nav_unlabeled || 0, max: 3, col: COL.rd },
      { label: "skip skip_dead_target (SYNTHETIC)", val: ls.by_law.skip_dead_target || 0, max: 3, col: COL.rd },
      { label: "skip_link_not_first (SYNTHETIC)", val: ls.by_code.skip_link_not_first || 0, max: 3, col: COL.pu }
    ];
    var svg3 = makeSvg(480, 232, "HTML lang attribute audit and synthetic skip-link fixture counts");
    svg3.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "SITE-AUDIT (html-lang-attr) vs. SYNTHETIC BAD FIXTURE (landmark-skip)"));
    items3.forEach(function (it, i) {
      var y = 34 + i * 27;
      var bw = it.val > 0 ? Math.max(Math.round((it.val / it.max) * 160), 10) : 0;
      svg3.appendChild(s("text", { x: 10, y: y + 14, fill: COL.fg2, "font-size": 10.8, "font-family": "ui-monospace, monospace" }, it.label));
      svg3.appendChild(s("rect", { x: 266, y: y + 3, width: 160, height: 14, rx: 3, fill: COL.panel }));
      if (bw > 0) svg3.appendChild(s("rect", { x: 266, y: y + 3, width: bw, height: 14, rx: 3, fill: it.col }));
      svg3.appendChild(s("text", { x: 438, y: y + 14, fill: it.val > 0 ? it.col : COL.fg3, "font-size": 11, "font-weight": "700", "font-family": "ui-monospace, monospace" }, String(it.val)));
    });
    var c3 = document.getElementById("lm-lang-skip-chart");
    clear(c3);
    c3.appendChild(svg3);

    /* Tables */
    var tblWrap = document.getElementById("lm-tables");
    clear(tblWrap);
    tblWrap.appendChild(buildTable(
      "ARIA Landmark Rules (17 total: 9 gate + 8 advisory)",
      ["Rule", "Tier", "Count"],
      ruleRows.map(function (r) { return [h("code", null, r.label), r.kind.toUpperCase(), String(r.count)]; })
    ));
    tblWrap.appendChild(buildTable(
      "Filtered Site Pages (" + filtered.length + " of " + lm.pages.length + ")",
      ["Page", "Landmarks", "Named", "Findings", "Roles"],
      filtered.map(function (p) {
        return [h("code", null, p.page), String(p.landmarks), String(p.named), String(p.findings), JSON.stringify(p.by_role)];
      })
    ));
    tblWrap.appendChild(buildTable(
      "Synthetic Skip-Link Fixture Findings (landmark-skip-audit.json, SYNTHETIC)",
      ["Severity", "Law", "Line", "Detail"],
      ls.findings.map(function (f) { return ["ERROR", h("code", null, f.law), String(f.line), f.detail]; })
        .concat(ls.advisories.map(function (f) { return ["ADVISORY", h("code", null, f.law), String(f.line), f.detail]; }))
    ));
    tblWrap.appendChild(buildTable(
      "HTML lang Laws (html-lang-attr-2026-12-24.json)",
      ["Code", "Rule", "Count"],
      Object.keys(lg.laws).map(function (k) {
        return [h("code", null, k), lg.laws[k], String(lg.findings_by_code[k] || 0)];
      })
    ));
  }

  /* =====================================================================
   * LAB 02: Focus-Order, aria-hidden Trap & Reduced-Motion Guard
   * ===================================================================== */
  var FM_DEFS = [
    { key: "k1_pos_tabindex", code: "K1", label: "tabindex > 0", wcag: "2.4.3 Focus Order", detail: "Positive tabindex overrides DOM tab order; keep interactive elements in natural source order with tabindex=0 or -1." },
    { key: "a1_hidden_focus", code: "A1", label: "Focusable in aria-hidden", wcag: "2.1.1 / 4.1.2", detail: "Focusable descendant inside aria-hidden='true' traps keyboard users with no AX name (html_aria_hidden_focus_cli.py)." },
    { key: "f78_outline_none", code: "F78", label: "outline: none w/o ring", wcag: "2.4.7 Focus Visible", detail: "Suppresses browser focus outline without providing an explicit :focus-visible replacement (css_focus_visible_audit_cli.py)." },
    { key: "r1_no_reduced", code: "R1", label: "Missing reduced-motion", wcag: "2.3.3 / Motion", detail: "Animation/transition rules present without @media (prefers-reduced-motion: reduce) fallback (reduced-motion-audit.json)." },
    { key: "vp_no_zoom", code: "VP", label: "user-scalable=no", wcag: "1.4.4 Resize Text", detail: "Viewport meta blocks pinch-zoom or omits width=device-width (html_meta_viewport_lint_cli.py)." }
  ];

  function renderLab2() {
    var fo = DATA.focus_order_audit;
    var rm = DATA.reduced_motion_audit;
    var activeKeys = FM_DEFS.filter(function (d) { return state.fmDefects[d.key]; });
    var simRc = activeKeys.length > 0 ? 1 : 0;

    var rcBadge = document.getElementById("fm-rc-badge");
    rcBadge.textContent = "SIM RC = " + simRc;
    rcBadge.setAttribute("class", "alm-badge " + (simRc === 0 ? "alm-badge--audit" : "alm-badge--err"));

    document.getElementById("fm-focus-state").textContent =
      activeKeys.length === 0 ? "Clean baseline (0 injected)" : activeKeys.length + " simulated defect(s) active";

    var kpis = document.getElementById("fm-kpis");
    clear(kpis);
    kpis.appendChild(buildKpi("Focus Fixture", String(fo.elements_seen), "elements_seen (c.html SYNTH)", "pu"));
    kpis.appendChild(buildKpi("Baseline K1-K4", "0", "0 errors · 0 advisories", "em"));
    kpis.appendChild(buildKpi("Motion Fixture", rm.motion_rules + " / " + rm.rules_seen, "motion/total rules (c.css SYNTH)", "pu"));
    kpis.appendChild(buildKpi("Reduced Blocks", String(rm.reduced_blocks), rm.keyframes_seen + " @keyframes guarded", "em"));
    kpis.appendChild(buildKpi("Simulated Defects", String(activeKeys.length), activeKeys.length ? "local what-if only" : "baseline clean", activeKeys.length ? "rd" : "cy"));

    /* Flow SVG */
    var stages = [
      { title: "1. DOM Order", sub: "K1-K4 / Tab", bad: state.fmDefects.k1_pos_tabindex, okText: "Natural order", badText: "tabindex>0" },
      { title: "2. aria-hidden", sub: "A1-A3 AX Tree", bad: state.fmDefects.a1_hidden_focus, okText: "No hidden traps", badText: "Focus trapped" },
      { title: "3. Focus Ring", sub: "F78 / 2.4.7", bad: state.fmDefects.f78_outline_none, okText: ":focus-visible", badText: "No ring" },
      { title: "4. Reduced Motion", sub: "R1-R3 CSS", bad: state.fmDefects.r1_no_reduced, okText: "Guard active", badText: "No fallback" },
      { title: "5. Viewport", sub: "W296 Zoom", bad: state.fmDefects.vp_no_zoom, okText: "Zoom enabled", badText: "Zoom blocked" }
    ];
    var fw = 540;
    var fh = 230;
    var svgF = makeSvg(fw, fh, "Focus-order, aria-hidden, focus-visible, reduced-motion and viewport gate pipeline");
    svgF.appendChild(s("text", { x: 12, y: 20, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "INTERACTIVE GATE PIPELINE (GREEN = PASS, CORAL = SIMULATED FAILURE)"));
    stages.forEach(function (st, i) {
      var colIdx = i % 3;
      var rowIdx = Math.floor(i / 3);
      var bx = 16 + colIdx * 172;
      var by = 40 + rowIdx * 96;
      var stroke = st.bad ? COL.rd : COL.em;
      var fill = st.bad ? "rgba(255,133,147,0.14)" : "rgba(62,224,168,0.10)";
      svgF.appendChild(s("rect", { x: bx, y: by, width: 154, height: 74, rx: 10, fill: fill, stroke: stroke, "stroke-width": 1.6 }));
      svgF.appendChild(s("text", { x: bx + 12, y: by + 24, fill: COL.fg, "font-size": 12, "font-weight": "700", "font-family": "system-ui, sans-serif" }, st.title));
      svgF.appendChild(s("text", { x: bx + 12, y: by + 42, fill: COL.fg3, "font-size": 10, "font-family": "ui-monospace, monospace" }, st.sub));
      svgF.appendChild(s("text", { x: bx + 12, y: by + 60, fill: stroke, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, st.bad ? "FAIL · " + st.badText : "PASS · " + st.okText));
      if (colIdx < 2 && i < stages.length - 1) {
        svgF.appendChild(s("line", { x1: bx + 154, y1: by + 37, x2: bx + 172, y2: by + 37, stroke: COL.cy, "stroke-width": 1.5 }));
      }
    });
    var cf = document.getElementById("fm-flow-chart");
    clear(cf);
    cf.appendChild(svgF);

    /* Gauge SVG */
    var laws = [
      { label: "K1 positive_tabindex (baseline)", base: fo.by_law.K1, sim: state.fmDefects.k1_pos_tabindex ? 1 : 0 },
      { label: "K2-K4 focus-order (baseline)", base: fo.by_law.K2 + fo.by_law.K3 + fo.by_law.K4, sim: 0 },
      { label: "A1 aria-hidden trap (sim)", base: 0, sim: state.fmDefects.a1_hidden_focus ? 1 : 0 },
      { label: "F78 outline suppression (sim)", base: 0, sim: state.fmDefects.f78_outline_none ? 1 : 0 },
      { label: "R1 reduced-motion guard (baseline)", base: rm.by_law.R1, sim: state.fmDefects.r1_no_reduced ? 1 : 0 },
      { label: "R2-R3 motion rules (baseline)", base: rm.by_law.R2 + rm.by_law.R3, sim: 0 },
      { label: "W296 viewport zoom lock (sim)", base: 0, sim: state.fmDefects.vp_no_zoom ? 1 : 0 }
    ];
    var svgG = makeSvg(520, 232, "Committed baseline versus simulated focus and motion rule counts");
    svgG.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "BASELINE (COMMITTED JSON = 0) vs. SIMULATED INJECTIONS"));
    laws.forEach(function (lw, i) {
      var y = 34 + i * 27;
      var active = lw.sim > 0;
      svgG.appendChild(s("text", { x: 10, y: y + 14, fill: active ? COL.fg : COL.fg2, "font-size": 10.8, "font-family": "ui-monospace, monospace" }, lw.label));
      svgG.appendChild(s("rect", { x: 274, y: y + 3, width: 170, height: 14, rx: 3, fill: COL.panel }));
      svgG.appendChild(s("rect", { x: 274, y: y + 3, width: active ? 155 : 18, height: 14, rx: 3, fill: active ? COL.rd : COL.em }));
      svgG.appendChild(s("text", { x: 454, y: y + 14, fill: active ? COL.rd : COL.em, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, active ? "SIM:1" : "BASE:0"));
    });
    var cg = document.getElementById("fm-gauge-chart");
    clear(cg);
    cg.appendChild(svgG);

    var detail = document.getElementById("fm-detail");
    if (activeKeys.length === 0) {
      detail.textContent = "Clean baseline active: focus-order-audit.json (K1-K4=0, A1=0) and reduced-motion-audit.json (R1-R3=0, A1=0). Click any defect chip to simulate failures.";
    } else {
      detail.textContent = activeKeys.map(function (d) { return d.code + " (" + d.wcag + "): " + d.detail; }).join("  |  ");
    }

    var tw = document.getElementById("fm-tables");
    clear(tw);
    tw.appendChild(buildTable(
      "Committed Focus-Order Fixture (focus-order-audit.json, SYNTHETIC)",
      ["Key", "Value"],
      [
        ["file", h("code", null, fo.file)],
        ["elements_seen", String(fo.elements_seen)],
        ["anchors_seen", String(fo.anchors_seen)],
        ["by_law", JSON.stringify(fo.by_law)],
        ["advisory_by_law", JSON.stringify(fo.advisory_by_law)]
      ]
    ));
    tw.appendChild(buildTable(
      "Committed Reduced-Motion Fixture (reduced-motion-audit.json, SYNTHETIC)",
      ["Key", "Value"],
      [
        ["file", h("code", null, rm.file)],
        ["rules_seen", String(rm.rules_seen)],
        ["motion_rules", String(rm.motion_rules)],
        ["reduced_blocks", String(rm.reduced_blocks)],
        ["keyframes_seen", String(rm.keyframes_seen)],
        ["by_law", JSON.stringify(rm.by_law)]
      ]
    ));
    tw.appendChild(buildTable(
      "Interactive Simulator Contract Matrix",
      ["Code", "Scenario", "WCAG", "Status"],
      FM_DEFS.map(function (d) {
        return [h("code", null, d.code), d.label, d.wcag, state.fmDefects[d.key] ? "SIMULATED FAIL" : "PASS (0)"];
      })
    ));
  }

  /* =====================================================================
   * LAB 03: Inline-SVG <title>/viewBox & Heading-Hierarchy Inspector
   * ===================================================================== */
  function getFilteredW128() {
    var findings = DATA.w128_svg_viewbox_aria.findings;
    return findings.filter(function (f) {
      if (state.svgFilter === "error") return f.level === "error";
      if (state.svgFilter === "advisory") return f.level === "advisory";
      if (state.svgFilter === "site") return f.path.indexOf("site/") === 0;
      if (state.svgFilter === "fixtures") return f.path.indexOf("site/") !== 0;
      return true;
    });
  }

  function renderLab3() {
    var w128 = DATA.w128_svg_viewbox_aria;
    var sa = DATA.svg_aria_label_audit;
    var st = DATA.inline_svg_title_audit;
    var hd = DATA.heading_hierarchy_audit;
    var filtered = getFilteredW128();

    document.getElementById("svg-active-badge").textContent = filtered.length + " W128 ITEMS";
    var fnames = {
      all: "All W128 Findings (35)",
      error: "Errors Only (13)",
      advisory: "Advisories Only (22)",
      site: "site/ Only (5)",
      fixtures: "ops/tools/projects (30)"
    };
    document.getElementById("svg-filter-label").textContent = fnames[state.svgFilter] || "All";
    document.getElementById("hd-mode-label").textContent =
      state.hdMode === "defect" ? "Synthetic M1 Defect (d.md)" : "Compliant H1 -> H2 -> H3 Tree";

    var w128Errs = w128.findings.filter(function (f) { return f.level === "error"; }).length;
    var w128Advs = w128.findings.filter(function (f) { return f.level === "advisory"; }).length;
    var kpis = document.getElementById("svg-kpis");
    clear(kpis);
    kpis.appendChild(buildKpi("W128 Total SVGs", String(w128.census.svg_elements), w128.census.inline_svg_elements + " inline + " + w128.census.standalone_svg_elements + " file", "cy"));
    kpis.appendChild(buildKpi("W128 Findings", w128Errs + " err / " + w128Advs + " adv", "across 406 scanned files", "rd"));
    kpis.appendChild(buildKpi("svg-aria-label", sa.svgs + " SVGs", sa.violations + " violations (site/index.html)", "am"));
    kpis.appendChild(buildKpi("inline-svg-title", st.counts.total + " SVGs", "0 unnamed (excl. oss-tools-hub)", "em"));
    kpis.appendChild(buildKpi("Heading Fixture", hd.census.h1_total + " H1s / " + hd.census.docs_total + " doc", "M1=" + (hd.by_law.M1 || 0) + " (SYNTHETIC)", "pu"));

    /* Chart 1: Three-auditor census comparison */
    var groups = [
      { name: "W128 (repo root)", total: w128.census.svg_elements, named: w128.census.with_accessible_name, dec: w128.census.aria_hidden, issue: w128Errs },
      { name: "svg-aria-label (site/ 89p)", total: sa.svgs, named: sa.named, dec: sa.decorative, issue: sa.violations },
      { name: "inline-svg-title (89p excl hub)", total: st.counts.total, named: st.counts.named, dec: st.counts.hidden_own, issue: st.counts.unnamed }
    ];
    var svgC = makeSvg(760, 178, "Three-auditor inline SVG census comparison");
    svgC.appendChild(s("text", { x: 12, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "TOTAL (cyan) · NAMED (emerald) · DECORATIVE/HIDDEN (purple) · ERRORS/VIOLATIONS (coral)"));
    var maxSvg = 375;
    groups.forEach(function (g, i) {
      var y = 34 + i * 46;
      svgC.appendChild(s("text", { x: 12, y: y + 16, fill: COL.fg, "font-size": 11.5, "font-weight": "600", "font-family": "ui-monospace, monospace" }, g.name));
      var series = [
        { k: "total", v: g.total, c: COL.cy, dy: 0 },
        { k: "named", v: g.named, c: COL.em, dy: 9 },
        { k: "dec", v: g.dec, c: COL.pu, dy: 18 },
        { k: "issue", v: g.issue, c: COL.rd, dy: 27 }
      ];
      series.forEach(function (se) {
        var bw = se.v > 0 ? Math.max(Math.round((se.v / maxSvg) * 430), 6) : 0;
        svgC.appendChild(s("rect", { x: 256, y: y + se.dy, width: 430, height: 6, rx: 2, fill: COL.panel }));
        if (bw > 0) svgC.appendChild(s("rect", { x: 256, y: y + se.dy, width: bw, height: 6, rx: 2, fill: se.c }));
        svgC.appendChild(s("text", { x: 696, y: y + se.dy + 6, fill: se.v > 0 ? se.c : COL.fg3, "font-size": 8.8, "font-family": "ui-monospace, monospace" }, se.k + ":" + se.v));
      });
    });
    var cc = document.getElementById("svg-census-chart");
    clear(cc);
    cc.appendChild(svgC);

    /* Chart 2: W128 findings by law (filtered) */
    var byLaw = {};
    filtered.forEach(function (f) {
      if (!byLaw[f.law]) byLaw[f.law] = { law: f.law, level: f.level, count: 0, items: [] };
      byLaw[f.law].count += 1;
      byLaw[f.law].items.push(f);
    });
    var lawList = Object.keys(byLaw).map(function (k) { return byLaw[k]; }).sort(function (a, b) { return b.count - a.count; });
    var maxL = Math.max.apply(null, lawList.map(function (l) { return l.count; }).concat([1]));
    var svgL = makeSvg(520, Math.max(120, 42 + lawList.length * 32), "W128 SVG findings grouped by law");
    svgL.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "FILTERED W128 LAWS (" + filtered.length + " FINDINGS) — CLICK BAR FOR FILES"));
    lawList.forEach(function (lw, i) {
      var y = 32 + i * 32;
      var bw = Math.max(Math.round((lw.count / maxL) * 180), 8);
      var col = lw.level === "error" ? COL.rd : COL.am;
      var g = s("g", { class: "alm-svg-click", tabindex: "0", role: "button", "aria-label": lw.law + " count " + lw.count });
      g.appendChild(s("rect", { class: "alm-bar-hit", x: 6, y: y, width: 508, height: 27, rx: 4, fill: "transparent" }));
      g.appendChild(s("text", { x: 12, y: y + 17, fill: COL.fg2, "font-size": 10.2, "font-family": "ui-monospace, monospace" }, trunc(lw.law, 34)));
      g.appendChild(s("rect", { x: 280, y: y + 6, width: 180, height: 14, rx: 3, fill: COL.panel }));
      g.appendChild(s("rect", { x: 280, y: y + 6, width: bw, height: 14, rx: 3, fill: col }));
      g.appendChild(s("text", { x: 472, y: y + 17, fill: col, "font-size": 11, "font-weight": "700", "font-family": "ui-monospace, monospace" }, String(lw.count)));
      function pickLaw() {
        var paths = lw.items.slice(0, 5).map(function (it) { return it.path + ":" + it.line; }).join(", ");
        document.getElementById("svg-detail").textContent =
          lw.law + " [" + lw.level.toUpperCase() + "] · " + lw.count + " finding(s) · " + lw.items[0].detail + " · Files: " + paths;
      }
      g.addEventListener("click", pickLaw);
      g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickLaw(); } });
      svgL.appendChild(g);
    });
    var cl = document.getElementById("svg-laws-chart");
    clear(cl);
    cl.appendChild(svgL);

    /* Chart 3: Heading Hierarchy Outline Tree */
    var nodes = state.hdMode === "defect"
      ? [
        { lvl: 1, txt: "H1 #1 — Title A (line 1)", bad: false },
        { lvl: 1, txt: "H1 #2 — \"B\" (line 3) [M1: duplicate H1]", bad: true }
      ]
      : [
        { lvl: 1, txt: "H1 — Page Title (exactly one)", bad: false },
        { lvl: 2, txt: "H2 — Section Heading (depth +1)", bad: false },
        { lvl: 3, txt: "H3 — Subsection (no skipped level)", bad: false },
        { lvl: 2, txt: "H2 — Next Section Heading", bad: false }
      ];
    var svgH = makeSvg(480, 195, "Heading hierarchy outline comparison");
    svgH.appendChild(s("text", { x: 12, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, state.hdMode === "defect" ? "SYNTHETIC FIXTURE d.md (M1=1, rc=1)" : "COMPLIANT SINGLE-H1 OUTLINE (M1=0, rc=0)"));
    nodes.forEach(function (nd, i) {
      var x = 18 + (nd.lvl - 1) * 44;
      var y = 38 + i * 36;
      var stroke = nd.bad ? COL.rd : COL.em;
      if (nd.lvl > 1) {
        svgH.appendChild(s("line", { x1: x - 20, y1: y - 10, x2: x - 20, y2: y + 13, stroke: COL.line2, "stroke-width": 1.5 }));
        svgH.appendChild(s("line", { x1: x - 20, y1: y + 13, x2: x, y2: y + 13, stroke: COL.line2, "stroke-width": 1.5 }));
      }
      svgH.appendChild(s("rect", { x: x, y: y, width: 452 - x, height: 26, rx: 6, fill: nd.bad ? "rgba(255,133,147,0.14)" : "rgba(62,224,168,0.10)", stroke: stroke, "stroke-width": 1.3 }));
      svgH.appendChild(s("text", { x: x + 10, y: y + 17, fill: nd.bad ? COL.rd : COL.fg, "font-size": 10.8, "font-family": "ui-monospace, monospace" }, nd.txt));
    });
    var ch = document.getElementById("hd-tree-chart");
    clear(ch);
    ch.appendChild(svgH);

    /* Tables */
    var tw = document.getElementById("svg-tables");
    clear(tw);
    tw.appendChild(buildTable(
      "Three-Auditor Inline-SVG Census Summary",
      ["Auditor Report", "Scope", "Total SVGs", "Named", "Decorative/Hidden", "Violations"],
      [
        ["W128-SVG-VIEWBOX-ARIA-AUDIT.json", "repo root (406 files)", String(w128.census.svg_elements), String(w128.census.with_accessible_name), String(w128.census.aria_hidden), String(w128Errs) + " err / " + w128Advs + " adv"],
        ["svg-aria-label-audit-2026-12-24.json", "site/ (89 pages)", String(sa.svgs), String(sa.named), String(sa.decorative), String(sa.violations)],
        ["portfolio-inline-svg-title-audit-2026-12-25.json", "site/ excl. oss-tools-hub.html", String(st.counts.total), String(st.counts.named), String(st.counts.hidden_own), String(st.counts.unnamed)]
      ]
    ));
    tw.appendChild(buildTable(
      "Filtered W128 Findings (" + filtered.length + " of " + w128.findings.length + ")",
      ["Level", "Law", "Path:Line", "Detail"],
      filtered.map(function (f) {
        return [f.level.toUpperCase(), h("code", null, f.law), h("code", null, f.path + ":" + f.line), f.detail];
      })
    ));
    var svgPages = sa.results.filter(function (r) { return r.svgs > 0; });
    tw.appendChild(buildTable(
      "svg-aria-label Pages Containing Inline SVGs (" + svgPages.length + ")",
      ["Page", "SVGs", "Named", "Decorative", "Violations"],
      svgPages.map(function (r) {
        return [h("code", null, r.page), String(r.svgs), String(r.named), String(r.decorative), JSON.stringify(r.violations)];
      })
    ));
    tw.appendChild(buildTable(
      "Heading Hierarchy Synthetic Fixture (heading-hierarchy-audit.json, SYNTHETIC)",
      ["Law", "Line", "Page", "Detail"],
      hd.findings.map(function (f) {
        return [h("code", null, f.law), String(f.line), h("code", null, f.page), f.detail];
      })
    ));
  }

  /* =====================================================================
   * LAB 04: Dark-Contrast Tokens, CSS-Dupes & @media print Parity Panel
   * ===================================================================== */
  function getFilteredCpFindings() {
    return DATA.w130_dark_contrast.findings.filter(function (f) {
      if (state.cpSev !== "all" && f.level !== state.cpSev) return false;
      if (state.cpSheet !== "all" && f.file !== state.cpSheet) return false;
      return true;
    });
  }

  function initSheetChips() {
    var box = document.getElementById("cp-sheet-chips");
    clear(box);
    var measured = DATA.w130_dark_contrast.sheets.filter(function (sh) { return sh.measured; });
    var opts = [{ file: "all", label: "All Measured (6)" }].concat(measured.map(function (sh) {
      return { file: sh.file, label: sh.file.replace("site/", "") + " (" + sh.pairs + ")" };
    }));
    opts.forEach(function (opt) {
      var btn = h("button", {
        type: "button",
        class: "alm-chip",
        "data-cp-sheet": opt.file,
        "aria-pressed": state.cpSheet === opt.file ? "true" : "false"
      }, opt.label);
      btn.addEventListener("click", function () {
        state.cpSheet = opt.file;
        Array.prototype.forEach.call(box.querySelectorAll(".alm-chip"), function (b) {
          b.setAttribute("aria-pressed", b.getAttribute("data-cp-sheet") === opt.file ? "true" : "false");
        });
        renderLab4();
      });
      box.appendChild(btn);
    });
  }

  function renderLab4() {
    var w130 = DATA.w130_dark_contrast;
    var cd = DATA.css_dupes_audit;
    var filtered = getFilteredCpFindings();
    var belowFloor = filtered.filter(function (f) { return f.ratio < state.cpFloor; }).length;

    var floorTag = state.cpFloor >= 7 ? "AAA Normal Text" : (state.cpFloor >= 4.5 ? "AA Normal Text" : "UI / Large Text");
    document.getElementById("cp-floor-val").textContent = state.cpFloor.toFixed(1) + ":1 (" + floorTag + ")";
    document.getElementById("cp-filter-label").textContent =
      (state.cpSev === "all" ? "All " : state.cpSev.toUpperCase() + " ") + filtered.length + " Findings (" + belowFloor + " < floor)";
    document.getElementById("cp-sheet-label").textContent = state.cpSheet === "all" ? "All Stylesheets" : state.cpSheet;

    var kpis = document.getElementById("cp-kpis");
    clear(kpis);
    kpis.appendChild(buildKpi("Contrast Pairs", String(w130.census.pairs), w130.census.sheets_measured + " of " + w130.census.files + " sheets measured", "cy"));
    kpis.appendChild(buildKpi("W130 Errors", String(w130.census.errors), "E1/E2/E3 contrast fails", "rd"));
    kpis.appendChild(buildKpi("W130 Advisories", String(w130.census.advisories), "AA-not-AAA & accent", "am"));
    kpis.appendChild(buildKpi("Below Floor", String(belowFloor), "of " + filtered.length + " filtered items", belowFloor > 0 ? "rd" : "em"));
    kpis.appendChild(buildKpi("CSS Dupes Fixture", String(cd.findings.length), "D1 unused --d (SYNTHETIC)", "pu"));
    kpis.appendChild(buildKpi("Dec 25 Scripts", String(DATA.n_parity_scripts), DATA.parity_scripts_lines_total.toLocaleString() + " lines (copy-only)", "em"));

    /* Chart 1: Contrast ratios vs slider floor */
    var sorted = filtered.slice().sort(function (a, b) { return a.ratio - b.ratio; });
    var rw = 760;
    var rh = 24;
    var ch = 48 + Math.max(sorted.length, 1) * rh + 16;
    var maxRatio = 8.0;
    var plotX = 300;
    var plotW = 390;
    var svgR = makeSvg(rw, ch, "W130 dark-contrast token pair ratios versus active WCAG floor");
    svgR.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "TOKEN PAIR (" + sorted.length + " SHOWN) — CYAN LINE = " + state.cpFloor.toFixed(1) + ":1 FLOOR"));
    var floorX = plotX + Math.round((state.cpFloor / maxRatio) * plotW);
    if (sorted.length === 0) {
      svgR.appendChild(s("text", { x: 14, y: 60, fill: COL.fg3, "font-size": 12, "font-family": "ui-monospace, monospace" }, "No findings match the active severity and stylesheet filters."));
    } else {
      sorted.forEach(function (f, i) {
        var y = 34 + i * rh;
        var bw = Math.max(Math.round((Math.min(f.ratio, maxRatio) / maxRatio) * plotW), 4);
        var col = f.ratio < state.cpFloor ? (f.level === "error" ? COL.rd : COL.am) : COL.em;
        var g = s("g", { class: "alm-svg-click", tabindex: "0", role: "button", "aria-label": f.token + " on " + f.surface + " ratio " + f.ratio });
        g.appendChild(s("rect", { class: "alm-bar-hit", x: 6, y: y, width: rw - 12, height: rh - 3, rx: 3, fill: "transparent" }));
        g.appendChild(s("text", { x: 10, y: y + 14, fill: COL.fg2, "font-size": 10, "font-family": "ui-monospace, monospace" }, trunc(f.file.replace("site/", "") + " " + f.token, 39)));
        g.appendChild(s("rect", { x: plotX, y: y + 4, width: plotW, height: 13, rx: 3, fill: COL.panel }));
        g.appendChild(s("rect", { x: plotX, y: y + 4, width: bw, height: 13, rx: 3, fill: col }));
        g.appendChild(s("text", { x: plotX + plotW + 10, y: y + 14, fill: col, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, f.ratio.toFixed(2) + ":1"));
        function pickPair() {
          document.getElementById("cp-detail").textContent =
            f.code + " [" + f.level.toUpperCase() + "] · " + f.file + ":" + f.line + " · " + f.token + " on " + f.surface +
            " (" + f.theme + ", role=" + f.role + ") · ratio=" + f.ratio.toFixed(2) + ":1 vs floor=" + f.floor + ":1" + (f.note ? " · " + f.note : "");
        }
        g.addEventListener("click", pickPair);
        g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pickPair(); } });
        svgR.appendChild(g);
      });
      svgR.appendChild(s("line", { x1: floorX, y1: 28, x2: floorX, y2: ch - 12, stroke: COL.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
      svgR.appendChild(s("text", { x: floorX, y: ch - 3, fill: COL.cy, "font-size": 9.5, "text-anchor": "middle", "font-family": "ui-monospace, monospace" }, state.cpFloor.toFixed(1) + ":1"));
    }
    var cr = document.getElementById("cp-ratio-chart");
    clear(cr);
    cr.appendChild(svgR);

    /* Chart 2: Measured sheets pair counts */
    var measured = w130.sheets.filter(function (sh) { return sh.measured; });
    var maxP = Math.max.apply(null, measured.map(function (sh) { return sh.pairs; }).concat([1]));
    var svgS = makeSvg(480, 210, "Measured CSS stylesheet contrast pair counts");
    svgS.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "MEASURED SHEETS (6 OF 25) · LIGHT THEME = CYAN, DARK ONLY = PURPLE"));
    measured.forEach(function (sh, i) {
      var y = 34 + i * 28;
      var bw = Math.max(Math.round((sh.pairs / maxP) * 185), 8);
      var col = sh.has_light ? COL.cy : COL.pu;
      svgS.appendChild(s("text", { x: 10, y: y + 14, fill: COL.fg2, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, sh.file.replace("site/", "")));
      svgS.appendChild(s("rect", { x: 222, y: y + 3, width: 185, height: 14, rx: 3, fill: COL.panel }));
      svgS.appendChild(s("rect", { x: 222, y: y + 3, width: bw, height: 14, rx: 3, fill: col }));
      svgS.appendChild(s("text", { x: 416, y: y + 14, fill: col, "font-size": 10.5, "font-weight": "700", "font-family": "ui-monospace, monospace" }, sh.pairs + "p"));
    });
    var cs = document.getElementById("cp-sheets-chart");
    clear(cs);
    cs.appendChild(svgS);

    /* Chart 3: Unresolved tokens + CSS dupes */
    var svgU = makeSvg(480, 210, "Unresolved contrast tokens and synthetic CSS custom property dupe finding");
    svgU.appendChild(s("text", { x: 10, y: 18, fill: COL.fg3, "font-size": 10.5, "font-family": "ui-monospace, monospace" }, "UNRESOLVED TOKENS (5) & CSS-DUPES FIXTURE (1 SYNTHETIC)"));
    var uRows = w130.unresolved.map(function (u) {
      return { left: u.file.replace("site/", "") + " " + u.token, right: u.reason, col: COL.am };
    }).concat([{ left: "a.css --d (css-dupes SYNTH)", right: "D1 unused prop", col: COL.pu }]);
    uRows.forEach(function (ur, i) {
      var y = 34 + i * 28;
      svgU.appendChild(s("rect", { x: 10, y: y, width: 460, height: 22, rx: 4, fill: COL.panel, stroke: COL.line }));
      svgU.appendChild(s("text", { x: 18, y: y + 15, fill: COL.fg, "font-size": 10.2, "font-family": "ui-monospace, monospace" }, trunc(ur.left, 34)));
      svgU.appendChild(s("text", { x: 462, y: y + 15, fill: ur.col, "font-size": 9.8, "font-weight": "700", "text-anchor": "end", "font-family": "ui-monospace, monospace" }, ur.right));
    });
    var cu = document.getElementById("cp-unresolved-chart");
    clear(cu);
    cu.appendChild(svgU);

    /* 8 Dec 25 Script Runbook Cards */
    var sg = document.getElementById("cp-scripts-grid");
    clear(sg);
    DATA.parity_scripts.forEach(function (sc, idx) {
      var cmdId = "alm-sc-cmd-" + idx;
      var copyBtn = h("button", { type: "button", class: "alm-chip", "data-copy-target": cmdId }, "Copy Runbook");
      sg.appendChild(h("article", { class: "alm-script-card" }, [
        h("div", { class: "alm-script-top" }, [
          h("span", { class: "alm-script-name" }, sc.name),
          h("span", { class: "alm-badge alm-badge--sample" }, sc.axis + " · " + sc.tag)
        ]),
        h("p", { class: "alm-script-desc" }, sc.description),
        h("pre", { class: "alm-script-cmd", id: cmdId }, sc.cmd),
        h("div", { class: "alm-script-foot" }, [
          h("span", { class: "alm-script-meta" }, sc.lines.toLocaleString() + "L · " + sc.bytes.toLocaleString() + "B · copy-only"),
          copyBtn
        ])
      ]));
    });

    /* Tables */
    var tw = document.getElementById("cp-tables");
    clear(tw);
    tw.appendChild(buildTable(
      "W130 Dark-Contrast Findings (" + filtered.length + " of " + w130.findings.length + ")",
      ["Level", "Code", "File:Line", "Token / Surface", "Ratio / Floor"],
      filtered.map(function (f) {
        return [
          f.level.toUpperCase(),
          h("code", null, f.code),
          h("code", null, f.file + ":" + f.line),
          h("code", null, f.token + " / " + f.surface),
          f.ratio.toFixed(2) + ":1 / " + f.floor + ":1"
        ];
      })
    ));
    tw.appendChild(buildTable(
      "W130 Unresolved Tokens (5)",
      ["File", "Token", "Role", "Reason", "Value"],
      w130.unresolved.map(function (u) {
        return [h("code", null, u.file), h("code", null, u.token), u.role, u.reason, h("code", null, trunc(u.value, 48))];
      })
    ));
    tw.appendChild(buildTable(
      "Measured CSS Stylesheets (6 of 25)",
      ["File", "Light Theme", "Pairs", "Rows"],
      measured.map(function (sh) {
        return [h("code", null, sh.file), sh.has_light ? "yes" : "dark-only", String(sh.pairs), String(sh.rows.length)];
      })
    ));
    tw.appendChild(buildTable(
      "CSS Dupes Synthetic Fixture (css-dupes-audit.json, SYNTHETIC)",
      ["Law", "Kind", "Page:Line", "Detail"],
      cd.findings.map(function (f) {
        return [h("code", null, f.law), f.kind, h("code", null, f.page + ":" + f.line), f.detail];
      })
    ));
    tw.appendChild(buildTable(
      "8 Dec 25 l3-portfolio/scripts/*.py Parity Runbooks (4,812 Lines)",
      ["Script", "Axis / Tag", "Lines", "Bytes", "Copy-Only Command"],
      DATA.parity_scripts.map(function (sc) {
        return [h("code", null, sc.repo_path), sc.axis + " (" + sc.tag + ")", String(sc.lines), String(sc.bytes), h("code", null, sc.cmd)];
      })
    ));
  }

  /* =====================================================================
   * Provenance Registry & <=2-Page Print Brief
   * ===================================================================== */
  function renderProvenanceAndPrint() {
    var pt = document.getElementById("alm-prov-table");
    clear(pt);
    pt.appendChild(buildTable(
      "11 Read-Only reports/*.json Inputs (" + DATA.sources_total_bytes.toLocaleString() + " bytes · pii_paths = 0)",
      ["Report Path", "Lab", "Provenance", "Primary N", "Bytes", "Summary"],
      DATA.sources.map(function (src) {
        return [
          h("code", null, src.path),
          src.lab.toUpperCase(),
          h("span", { class: "alm-badge " + (src.provenance === "site-audit" ? "alm-badge--audit" : "alm-badge--synth") }, src.provenance.toUpperCase()),
          String(src.n_primary),
          src.bytes.toLocaleString(),
          src.note
        ];
      })
    ));

    var pb = document.getElementById("alm-print-brief");
    clear(pb);
    var lm = DATA.aria_landmark_audit;
    var w128 = DATA.w128_svg_viewbox_aria;
    var w130 = DATA.w130_dark_contrast;
    var st = DATA.inline_svg_title_audit;
    var lg = DATA.html_lang_attr;

    pb.appendChild(h("div", { class: "alm-pb-grid" }, [
      h("div", { class: "alm-pb-kpi" }, [h("strong", null, "11 Reports"), h("span", null, "6 site-audit · 5 synthetic · 244,401 B")]),
      h("div", { class: "alm-pb-kpi" }, [h("strong", null, "N = 1,076"), h("span", null, "primary audited items (pii_paths=0)")]),
      h("div", { class: "alm-pb-kpi" }, [h("strong", null, "8 Dec 25 CLIs"), h("span", null, "4,812 lines (copy-only runbooks)")]),
      h("div", { class: "alm-pb-kpi" }, [h("strong", null, lm.census.pages_complete + "/" + lm.census.pages), h("span", null, "pages with 4 core ARIA landmarks")])
    ]));

    pb.appendChild(h("h2", { class: "alm-pb-h2" }, "Page 1 — Executive WCAG 2.2 AA & Landmark Audit Summary"));
    pb.appendChild(h("table", { class: "alm-pb-table" }, [
      h("thead", null, h("tr", null, [h("th", null, "Surface"), h("th", null, "Provenance"), h("th", null, "Key Metrics"), h("th", null, "Gate Findings")])),
      h("tbody", null, [
        h("tr", null, [h("td", null, "ARIA Landmarks (89p)"), h("td", null, "SITE-AUDIT"), h("td", null, "399 landmarks, 15 complete, 14 zero-finding"), h("td", null, "145 gate / 412 adv (rc=1)")]),
        h("tr", null, [h("td", null, "HTML lang Attribute"), h("td", null, "SITE-AUDIT"), h("td", null, "88/88 judged clean en"), h("td", null, "0 errors / 1 fragment adv (rc=0)")]),
        h("tr", null, [h("td", null, "Skip-Link Fixture"), h("td", null, "SYNTHETIC"), h("td", null, "2 main, 2 nav negative fixture"), h("td", null, "3 errors / 1 adv (rc=1)")]),
        h("tr", null, [h("td", null, "Focus & Motion"), h("td", null, "SYNTHETIC"), h("td", null, "c.html (9 elem), c.css (4 rules)"), h("td", null, "0 errors (baseline clean fixtures)")]),
        h("tr", null, [h("td", null, "Inline SVG Title/ARIA"), h("td", null, "SITE-AUDIT"), h("td", null, "W128: 375 SVGs · svg-aria-label: 153 · title: " + st.counts.total), h("td", null, "W128: 13 err / 22 adv · title: 0")]),
        h("tr", null, [h("td", null, "Heading Hierarchy"), h("td", null, "SYNTHETIC"), h("td", null, "d.md (2 headings, 2 H1s)"), h("td", null, "M1 = 1 duplicate H1")]),
        h("tr", null, [h("td", null, "Dark Contrast Tokens"), h("td", null, "SITE-AUDIT"), h("td", null, w130.census.pairs + " pairs / 6 of 25 CSS sheets"), h("td", null, "13 err / 11 adv / 5 unresolved")]),
        h("tr", null, [h("td", null, "CSS Dupes Custom Props"), h("td", null, "SYNTHETIC"), h("td", null, "a.css (1 unused custom prop)"), h("td", null, "D1 = 1 (clean=false)")])
      ])
    ]));

    pb.appendChild(h("h2", { class: "alm-pb-h2" }, "Top Priority Remediation Actions (Live site/ Findings)"));
    pb.appendChild(h("table", { class: "alm-pb-table" }, [
      h("thead", null, h("tr", null, [h("th", null, "Rule"), h("th", null, "Count"), h("th", null, "Scope / Recommended Fix")])),
      h("tbody", null, [
        h("tr", null, [h("td", null, "L3 banner_missing / L4 contentinfo_missing"), h("td", null, "61 / 31"), h("td", null, "Ensure top-level <header>/<footer> live in <body> context, not nested inside <article>/<section>.")]),
        h("tr", null, [h("td", null, "L1 main_missing / L5 navigation_missing"), h("td", null, "23 / 27"), h("td", null, "Wrap primary workspace in a single <main> landmark and add labelled <nav aria-label>.")]),
        h("tr", null, [h("td", null, "L6/L7 duplicate landmark labels"), h("td", null, "2 / 1"), h("td", null, "Label duplicate <nav> on index.html & audit-sprint.html; disambiguate regions on oss-tools-hub.html.")]),
        h("tr", null, [h("td", null, "W130 E2_ui_pair_below_31 & E1/E3"), h("td", null, "9 / 1 / 3"), h("td", null, "Raise low-contrast border tokens (--s-border 1.28:1, --s-border-strong 2.57:1) toward 3.0:1 UI floor.")]),
        h("tr", null, [h("td", null, "svg-aria-label undeclared_svg"), h("td", null, "8"), h("td", null, "Add role='img' + accessible name or aria-hidden='true' on 8 SVGs in site/index.html.")]),
        h("tr", null, [h("td", null, "html-lang-attr A1 fragment"), h("td", null, "1"), h("td", null, "site/page.html lacks <html> root (fragment). All 88 judged full pages pass lang='en'.")])
      ])
    ]));

    pb.appendChild(h("h2", { class: "alm-pb-h2 alm-pb-break" }, "Page 2 — 11 Source Reports & 8 Dec 25 Runbook Parity Matrix"));
    pb.appendChild(h("table", { class: "alm-pb-table" }, [
      h("thead", null, h("tr", null, [h("th", null, "Report Path"), h("th", null, "Prov."), h("th", null, "N"), h("th", null, "Bytes")])),
      h("tbody", null, DATA.sources.map(function (src) {
        return h("tr", null, [h("td", null, src.path), h("td", null, src.provenance.toUpperCase()), h("td", null, String(src.n_primary)), h("td", null, src.bytes.toLocaleString())]);
      }))
    ]));

    pb.appendChild(h("table", { class: "alm-pb-table" }, [
      h("thead", null, h("tr", null, [h("th", null, "Dec 25 Script (l3-portfolio/scripts/)"), h("th", null, "Axis"), h("th", null, "Lines"), h("th", null, "Purpose")])),
      h("tbody", null, DATA.parity_scripts.map(function (sc) {
        return h("tr", null, [h("td", null, sc.name), h("td", null, sc.axis), h("td", null, String(sc.lines)), h("td", null, sc.description)]);
      }))
    ]));
    pb.appendChild(h("p", { class: "alm-pb-foot" }, "Generated offline from committed read-only reports/*.json snapshots (PF-28 / W61-2). Zero external CDNs, zero cookies, pii_paths = 0. Complete W128 total SVGs = " + w128.census.svg_elements + "; lang clean = " + lg.pages_clean + "/" + lg.pages_judged + "."));
  }

  /* =====================================================================
   * Offline CSV / JSON Blob Exports
   * ===================================================================== */
  function buildExportData(lab) {
    if (lab === "landmark-order") {
      var pages = getFilteredLmPages();
      return {
        filename: "pf28-landmark-order-" + state.lmFilter,
        headers: ["page", "landmarks", "named", "findings", "banner", "navigation", "main", "contentinfo", "region"],
        rows: pages.map(function (p) {
          var r = p.by_role || {};
          return [p.page, p.landmarks, p.named, p.findings, r.banner || 0, r.navigation || 0, r.main || 0, r.contentinfo || 0, r.region || 0];
        }),
        json: { schema: DATA.schema, lab: lab, filter: state.lmFilter, query: state.lmQuery, pages: pages, rule_counts: DATA.aria_landmark_audit.rule_counts, landmark_skip_synthetic: DATA.landmark_skip_audit, html_lang_attr: DATA.html_lang_attr },
        statusId: "lm-status"
      };
    }
    if (lab === "focus-motion") {
      return {
        filename: "pf28-focus-motion-sim",
        headers: ["code", "scenario", "wcag", "simulated_active", "source"],
        rows: FM_DEFS.map(function (d) {
          return [d.code, d.label, d.wcag, state.fmDefects[d.key] ? 1 : 0, "interactive-simulator"];
        }),
        json: { schema: DATA.schema, lab: lab, committed_focus_synthetic: DATA.focus_order_audit, committed_motion_synthetic: DATA.reduced_motion_audit, simulated_defects: state.fmDefects },
        statusId: "fm-status"
      };
    }
    if (lab === "svg-heading") {
      var wRows = getFilteredW128();
      return {
        filename: "pf28-svg-heading-" + state.svgFilter,
        headers: ["level", "law", "path", "line", "detail"],
        rows: wRows.map(function (f) { return [f.level, f.law, f.path, f.line, f.detail]; }),
        json: { schema: DATA.schema, lab: lab, filter: state.svgFilter, w128_findings: wRows, svg_aria_label_summary: { pages: DATA.svg_aria_label_audit.pages, svgs: DATA.svg_aria_label_audit.svgs, named: DATA.svg_aria_label_audit.named, decorative: DATA.svg_aria_label_audit.decorative, violations: DATA.svg_aria_label_audit.violations }, inline_svg_title: DATA.inline_svg_title_audit, heading_hierarchy_synthetic: DATA.heading_hierarchy_audit },
        statusId: "svg-status"
      };
    }
    var cpRows = getFilteredCpFindings();
    return {
      filename: "pf28-contrast-print-" + state.cpSev,
      headers: ["level", "code", "file", "line", "theme", "token", "surface", "role", "ratio", "floor"],
      rows: cpRows.map(function (f) { return [f.level, f.code, f.file, f.line, f.theme, f.token, f.surface, f.role, f.ratio, f.floor]; }),
      json: { schema: DATA.schema, lab: lab, floor_guide: state.cpFloor, severity: state.cpSev, sheet: state.cpSheet, findings: cpRows, unresolved: DATA.w130_dark_contrast.unresolved, css_dupes_synthetic: DATA.css_dupes_audit, parity_scripts: DATA.parity_scripts },
      statusId: "cp-status"
    };
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-export]");
    if (!btn) return;
    var kind = btn.getAttribute("data-export");
    var lab = btn.getAttribute("data-lab");
    var payload = buildExportData(lab);
    if (kind === "csv") {
      var lines = [payload.headers.map(csvCell).join(",")].concat(
        payload.rows.map(function (r) { return r.map(csvCell).join(","); })
      );
      downloadBlob(payload.filename + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
      setStatus(payload.statusId, "Exported " + payload.rows.length + " rows to " + payload.filename + ".csv");
    } else {
      downloadBlob(payload.filename + ".json", JSON.stringify(payload.json, null, 2) + "\n", "application/json;charset=utf-8");
      setStatus(payload.statusId, "Exported JSON snapshot to " + payload.filename + ".json");
    }
  });

  /* ---------- Wire Controls ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("[data-lm-filter]"), function (btn) {
    btn.addEventListener("click", function () {
      state.lmFilter = btn.getAttribute("data-lm-filter");
      Array.prototype.forEach.call(document.querySelectorAll("[data-lm-filter]"), function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderLab1();
    });
  });
  document.getElementById("lm-search").addEventListener("input", function (ev) {
    state.lmQuery = ev.target.value || "";
    renderLab1();
  });

  Array.prototype.forEach.call(document.querySelectorAll("[data-fm-defect]"), function (btn) {
    btn.addEventListener("click", function () {
      var k = btn.getAttribute("data-fm-defect");
      state.fmDefects[k] = !state.fmDefects[k];
      btn.setAttribute("aria-pressed", state.fmDefects[k] ? "true" : "false");
      renderLab2();
    });
  });
  document.getElementById("fm-reset-sim").addEventListener("click", function () {
    Object.keys(state.fmDefects).forEach(function (k) { state.fmDefects[k] = false; });
    Array.prototype.forEach.call(document.querySelectorAll("[data-fm-defect]"), function (b) {
      b.setAttribute("aria-pressed", "false");
    });
    setStatus("fm-status", "Reset to clean synthetic fixture baseline (rc=0).");
    renderLab2();
  });

  Array.prototype.forEach.call(document.querySelectorAll("[data-svg-filter]"), function (btn) {
    btn.addEventListener("click", function () {
      state.svgFilter = btn.getAttribute("data-svg-filter");
      Array.prototype.forEach.call(document.querySelectorAll("[data-svg-filter]"), function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderLab3();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-hd-mode]"), function (btn) {
    btn.addEventListener("click", function () {
      state.hdMode = btn.getAttribute("data-hd-mode");
      Array.prototype.forEach.call(document.querySelectorAll("[data-hd-mode]"), function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderLab3();
    });
  });

  document.getElementById("cp-floor-slider").addEventListener("input", function (ev) {
    state.cpFloor = parseFloat(ev.target.value) || 4.5;
    renderLab4();
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-cp-sev]"), function (btn) {
    btn.addEventListener("click", function () {
      state.cpSev = btn.getAttribute("data-cp-sev");
      Array.prototype.forEach.call(document.querySelectorAll("[data-cp-sev]"), function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderLab4();
    });
  });

  /* ---------- Initial Render ---------- */
  wireSkipLink();
  var motionNote = reducedMotionNote();
  if (motionNote) setStatus("fm-status", motionNote);
  setStatus("motion-status", motionNote || REDUCED_MOTION_OFF_NOTE);
  wireMotionPreferenceChanges();
  initSheetChips();
  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
  renderProvenanceAndPrint();
})();
