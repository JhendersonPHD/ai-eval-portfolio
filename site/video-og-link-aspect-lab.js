/* ===========================================================================
 * video-og-link-aspect-lab.js — Zero-CDN offline interactive engine for
 * site/video-og-link-aspect-lab.html (PF-39 / W83-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Zero HTML sinks, zero inline CSS mutations, zero external CDNs.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.VIDEO_OG_LINK_ASPECT_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    line: "#233046",
    fg: "#eef2f8",
    fg2: "#c4cede",
    fg3: "#99a9c2",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff8593"
  };

  var LAB_IDS = ["video-caption", "og-social", "external-links", "aspect-drift"];

  var state = {
    vcFilter: "all",
    vcSearch: "",
    vcBudgetKiB: 64,
    osFilter: "all",
    osSearch: "",
    osMinRatio: 1.9,
    elFilter: "all",
    elSearch: "",
    elCap: 10,
    adTarget: "16x9",
    adDir: "all",
    adSearch: "",
    adTolPct: 1.0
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

  function fmtKiB(bytes) {
    return ((Number(bytes) || 0) / 1024).toFixed(1) + " KiB";
  }

  function trunc(s, maxLen) {
    var str = String(s || "");
    return str.length <= maxLen ? str : str.slice(0, maxLen - 1) + "\u2026";
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "vla-svg",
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
      var cls = "vla-kpi-val" + (it.tone ? " vla-kpi-val--" + it.tone : "");
      var card = el("div", { class: "vla-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "vla-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  function populateTable(bodyId, countId, rows, toneFn) {
    var body = byId(bodyId);
    var countEl = byId(countId);
    if (countEl) { countEl.textContent = String(rows.length); }
    if (!body) { return; }
    clear(body);
    if (!rows.length) {
      var trEmpty = el("tr");
      var tdEmpty = el("td", { colspan: "5", class: "vla-empty" }, "No rows match the active filter and search query.");
      trEmpty.appendChild(tdEmpty);
      body.appendChild(trEmpty);
      return;
    }
    rows.forEach(function (r) {
      var tr = el("tr");
      var tClass = toneFn ? toneFn(r.c2 || r.c1) : "";
      tr.appendChild(el("td", { class: "vla-mono" }, r.c1));
      tr.appendChild(el("td", { class: tClass }, r.c2));
      var td3 = el("td");
      td3.appendChild(el("code", null, r.c3));
      tr.appendChild(td3);
      tr.appendChild(el("td", { class: "vla-mono" }, r.c4));
      tr.appendChild(el("td", null, r.c5));
      body.appendChild(tr);
    });
  }

  function matchesSearch(q, parts) {
    if (!q) { return true; }
    var needle = q.trim().toLowerCase();
    if (!needle) { return true; }
    return parts.join(" ").toLowerCase().indexOf(needle) !== -1;
  }

  function sevTone(s) {
    var u = String(s || "").toUpperCase();
    if (u.indexOf("PASS") !== -1 || u.indexOf("CLEAN") !== -1 || u.indexOf("OK") !== -1) { return "vla-tone-ok"; }
    if (u.indexOf("ERR") !== -1 || u.indexOf("FAIL") !== -1 || u.indexOf("OVER") !== -1 || u.indexOf("DRIFT") !== -1 || u.indexOf("E2") !== -1 || u.indexOf("L1") !== -1) { return "vla-tone-err"; }
    if (u.indexOf("WARN") !== -1 || u.indexOf("ADV") !== -1 || u.indexOf("A2") !== -1 || u.indexOf("A8") !== -1 || u.indexOf("FIND") !== -1) { return "vla-tone-warn"; }
    return "vla-tone-info";
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      s = '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function triggerDownload(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  var lastRows = {
    "video-caption": [],
    "og-social": [],
    "external-links": [],
    "aspect-drift": []
  };

  function exportLab(labId, fmt) {
    var rows = lastRows[labId] || [];
    var statusMap = {
      "video-caption": "vc-status",
      "og-social": "os-status",
      "external-links": "el-status",
      "aspect-drift": "ad-status"
    };
    var fname = "pf39-" + labId + "." + fmt;
    if (fmt === "csv") {
      var lines = ["col1,col2,col3,col4,col5"];
      rows.forEach(function (r) {
        lines.push([csvCell(r.c1), csvCell(r.c2), csvCell(r.c3), csvCell(r.c4), csvCell(r.c5)].join(","));
      });
      triggerDownload(fname, lines.join("\n") + "\n", "text/csv;charset=utf-8");
    } else {
      var payload = {
        schema: DATA.schema,
        feature_id: DATA.feature_id,
        lab: labId,
        row_count: rows.length,
        rows: rows.map(function (r) {
          return { group: r.c1, status: r.c2, key: r.c3, target: r.c4, detail: r.c5 };
        })
      };
      triggerDownload(fname, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    }
    setStatus(statusMap[labId], "Exported " + rows.length + " rows as " + fname);
  }

  /* ---------------- Shared Horizontal Bar Chart ---------------- */
  function renderHBarSvg(containerId, titleText, items, opts) {
    var box = byId(containerId);
    if (!box) { return; }
    clear(box);
    var cfg = opts || {};
    var w = 560;
    var rowH = cfg.rowH || 28;
    var topPad = 24;
    var botPad = 30;
    var leftPad = cfg.leftPad || 184;
    var rightPad = 76;
    var chartW = w - leftPad - rightPad;
    var safeItems = items.length ? items : [{ label: "(no matching data)", value: 0, valLabel: "0", color: COLORS.line }];
    var h = Math.max(170, topPad + botPad + safeItems.length * rowH);
    var rawMax = safeItems.reduce(function (m, it) { return Math.max(m, Number(it.value) || 0); }, 0);
    var maxVal = cfg.maxVal || Math.max(1, rawMax, cfg.threshold || 0);

    var svg = makeSvg(w, h, titleText);
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, rx: 8, fill: COLORS.bg }));

    var ticks = 4;
    for (var i = 0; i <= ticks; i++) {
      var frac = i / ticks;
      var gx = leftPad + frac * chartW;
      svg.appendChild(svgEl("line", {
        x1: gx, y1: topPad - 4, x2: gx, y2: h - botPad + 2,
        stroke: COLORS.line, "stroke-width": 1
      }));
      var tickVal = cfg.decimals ? (maxVal * frac).toFixed(cfg.decimals) : Math.round(maxVal * frac);
      svg.appendChild(svgEl("text", {
        x: gx, y: h - 10, fill: COLORS.fg3, "font-size": 10,
        "text-anchor": "middle", "font-family": "monospace"
      }, String(tickVal) + (cfg.tickSuffix || "")));
    }

    safeItems.forEach(function (it, idx) {
      var y = topPad + idx * rowH;
      var val = Number(it.value) || 0;
      var barW = Math.max(0, Math.min(1, val / maxVal) * chartW);
      svg.appendChild(svgEl("text", {
        x: leftPad - 8, y: y + 14, fill: COLORS.fg2, "font-size": 10.5,
        "text-anchor": "end", "font-family": "monospace"
      }, trunc(it.label, cfg.labelMax || 26)));
      svg.appendChild(svgEl("rect", {
        x: leftPad, y: y + 3, width: chartW, height: 15, rx: 4,
        fill: "#121a28"
      }));
      svg.appendChild(svgEl("rect", {
        x: leftPad, y: y + 3, width: barW, height: 15, rx: 4,
        fill: it.color || COLORS.cy
      }));
      svg.appendChild(svgEl("text", {
        x: leftPad + chartW + 8, y: y + 14, fill: COLORS.fg, "font-size": 10.5,
        "text-anchor": "start", "font-family": "monospace"
      }, it.valLabel || String(val)));
    });

    if (cfg.threshold !== undefined) {
      var tx = leftPad + Math.max(0, Math.min(1, cfg.threshold / maxVal) * chartW);
      svg.appendChild(svgEl("line", {
        x1: tx, y1: topPad - 8, x2: tx, y2: h - botPad + 2,
        stroke: COLORS.am, "stroke-width": 2, "stroke-dasharray": "4,3"
      }));
      svg.appendChild(svgEl("text", {
        x: tx, y: 12, fill: COLORS.am, "font-size": 10,
        "text-anchor": tx > w - 120 ? "end" : "middle", "font-family": "monospace"
      }, cfg.thresholdLabel || ("gate " + cfg.threshold)));
    }

    box.appendChild(svg);
  }

  /* ---------------- LAB 01: Video Captions & Posters ---------------- */
  function renderVideoCaption() {
    var vc = DATA.video_caption;
    var capBytes = state.vcBudgetKiB * 1024;
    var posters = vc.poster_budgets.entries;
    var overCount = posters.filter(function (p) { return p.bytes > capBytes; }).length;
    var aspectOff = posters.filter(function (p) { return !p.aspect_ok; }).length;

    byId("vc-budget-val").textContent = state.vcBudgetKiB + " KiB";
    var badge = byId("vc-status-badge");
    badge.textContent = overCount + " OVER " + state.vcBudgetKiB + " KiB CAP";
    badge.className = "vla-badge " + (overCount > 0 ? "vla-badge--warn" : "vla-badge--ok");

    renderKpis("vc-kpis", [
      { value: vc.w163_census.videos + " / " + vc.w163_census.media_without_language_track, label: "W163 <video> / missing <track>", tone: "am" },
      { value: vc.video_sitemap.coverage, label: "Video sitemap coverage (CLEAN)", tone: "em" },
      { value: vc.faststart.videoobjects + " VOs", label: "Faststart manifest (0 findings)", tone: "cy" },
      { value: overCount + " / " + aspectOff, label: "Over " + state.vcBudgetKiB + " KiB / 16:9 drift", tone: overCount > 0 ? "rd" : "pu" }
    ]);

    var pageBars = vc.w163_pages.slice(0, 10).map(function (p) {
      return {
        label: p.page.replace("case-studies/", "cs/"),
        value: p.videos,
        valLabel: p.videos + " A2",
        color: p.videos >= 4 ? COLORS.am : COLORS.cy
      };
    });
    renderHBarSvg("vc-pages-svg", "Top pages with missing video caption tracks under W163 A2", pageBars, {
      leftPad: 196, labelMax: 27, rowH: 26, maxVal: 16
    });

    var sortedPosters = posters.slice().sort(function (a, b) { return b.bytes - a.bytes; }).slice(0, 10);
    var posterBars = sortedPosters.map(function (p) {
      var kib = p.bytes / 1024;
      var over = p.bytes > capBytes;
      return {
        label: p.slug,
        value: Number(kib.toFixed(1)),
        valLabel: kib.toFixed(1) + " KiB",
        color: over ? COLORS.rd : (!p.aspect_ok ? COLORS.am : COLORS.em)
      };
    });
    renderHBarSvg("vc-posters-svg", "Heaviest WebP posters compared with the active byte-budget slider", posterBars, {
      leftPad: 196, labelMax: 26, rowH: 26,
      maxVal: Math.max(72, state.vcBudgetKiB + 4),
      tickSuffix: "K",
      threshold: state.vcBudgetKiB,
      thresholdLabel: "cap " + state.vcBudgetKiB + " KiB"
    });

    var rows = [];
    vc.w163_pages.forEach(function (p) {
      rows.push({
        group: "w163",
        c1: "W163",
        c2: "A2 ADV",
        c3: p.videos + " <video>",
        c4: p.page,
        c5: p.detail
      });
    });
    posters.forEach(function (p) {
      var over = p.bytes > capBytes;
      var sev = over ? "OVER CAP" : (!p.aspect_ok ? "DRIFT 2.5%" : "PASS");
      rows.push({
        group: "posters",
        c1: "poster-budget",
        c2: sev,
        c3: p.width + "x" + p.height,
        c4: p.poster,
        c5: fmtKiB(p.bytes) + " (ratio " + p.ratio + ", drift " + p.aspect_drift_pct + "% vs 16:9)"
      });
    });
    vc.meta_parity.violations.forEach(function (v) {
      rows.push({
        group: "violations",
        c1: "video-meta",
        c2: "ERR",
        c3: v.kind,
        c4: v.file + ":" + v.line,
        c5: v.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.vcFilter !== "all" && r.group !== state.vcFilter) { return false; }
      return matchesSearch(state.vcSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["video-caption"] = filtered;
    populateTable("vc-table-body", "vc-table-count", filtered, sevTone);
  }

  /* ---------------- LAB 02: OG-URL & Social Cards ---------------- */
  function renderOgSocial() {
    var os = DATA.og_social;
    var samples = os.social_card_assets.samples;
    var underRatio = samples.filter(function (a) { return a.ratio < state.osMinRatio; }).length;
    var dimEntries = Object.keys(os.social_card_assets.dim_buckets).map(function (k) {
      return { dim: k, count: os.social_card_assets.dim_buckets[k] };
    });

    byId("os-ratio-val").textContent = state.osMinRatio.toFixed(2);
    byId("os-status-badge").textContent = "MIN RATIO: " + state.osMinRatio.toFixed(2) + " (" + underRatio + "/" + samples.length + " OFF)";

    renderKpis("os-kpis", [
      { value: os.w310_census.abs_https_pages + " / " + os.w310_census.canonical_pages, label: "W310 og:url HTTPS OK (0 err)", tone: "em" },
      { value: String(os.og_canonical_parity.total_findings), label: "OG-canonical parity findings", tone: "am" },
      { value: String(os.social_card_parity.total_findings), label: "Twitter parity findings (T1-T4)", tone: "cy" },
      { value: underRatio + " / " + samples.length, label: "Sample assets < " + state.osMinRatio.toFixed(2), tone: underRatio > 0 ? "rd" : "em" }
    ]);

    var kindItems = [];
    Object.keys(os.og_canonical_parity.counts_by_kind).forEach(function (k) {
      kindItems.push({
        label: k.replace("_parity_mismatch", "_mismatch").replace("canonical_not_in_sitemap", "not_in_sitemap"),
        value: os.og_canonical_parity.counts_by_kind[k],
        valLabel: String(os.og_canonical_parity.counts_by_kind[k]),
        color: COLORS.cy
      });
    });
    Object.keys(os.social_card_parity.by_law).forEach(function (k) {
      kindItems.push({
        label: k,
        value: os.social_card_parity.by_law[k],
        valLabel: String(os.social_card_parity.by_law[k]),
        color: COLORS.am
      });
    });
    kindItems.sort(function (a, b) { return b.value - a.value; });
    renderHBarSvg("os-kinds-svg", "OG-canonical and Twitter social-card findings grouped by kind", kindItems.slice(0, 10), {
      leftPad: 196, labelMax: 27, rowH: 26, maxVal: 80
    });

    var dimBars = dimEntries.map(function (d) {
      var parts = d.dim.split("x");
      var r = Number(parts[0]) / Number(parts[1]);
      var ok = r >= state.osMinRatio;
      return {
        label: d.dim + " (" + r.toFixed(3) + ")",
        value: d.count,
        valLabel: d.count + (ok ? " OK" : " A8"),
        color: ok ? COLORS.em : COLORS.rd
      };
    });
    renderHBarSvg("os-dims-svg", "Social-card image reference counts by pixel dimensions and ratio gate", dimBars, {
      leftPad: 196, labelMax: 26, rowH: 34, maxVal: 130
    });

    var rows = [];
    os.og_canonical_parity.notable.forEach(function (n) {
      rows.push({
        group: "canonical",
        c1: n.source,
        c2: n.law || "WARN",
        c3: n.kind,
        c4: n.page,
        c5: n.detail
      });
    });
    os.social_card_parity.samples.forEach(function (s) {
      rows.push({
        group: "parity",
        c1: s.source,
        c2: s.law.split(" ")[0],
        c3: s.kind,
        c4: s.page,
        c5: s.detail
      });
    });
    samples.forEach(function (a) {
      var ok = a.ratio >= state.osMinRatio;
      rows.push({
        group: "assets",
        c1: "asset-audit",
        c2: ok ? "PASS" : "A8 DRIFT",
        c3: a.width + "x" + a.height,
        c4: a.asset.replace("media/social/", ""),
        c5: "ratio " + a.ratio.toFixed(4) + " (" + a.format + ", " + fmtKiB(a.bytes) + ", " + a.surface + ")"
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.osFilter !== "all" && r.group !== state.osFilter) { return false; }
      return matchesSearch(state.osSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["og-social"] = filtered;
    populateTable("os-table-body", "os-table-count", filtered, sevTone);
  }

  /* ---------------- LAB 03: External Rel & Zero-Leak ---------------- */
  function renderExternalLinks() {
    var elData = DATA.external_links;
    var hotPages = elData.w309_top_pages.filter(function (p) { return p.e2_count >= state.elCap; }).length;

    byId("el-cap-val").textContent = state.elCap + " links";
    byId("el-status-badge").textContent = hotPages + " PAGES >= " + state.elCap + " E2";

    renderKpis("el-kpis", [
      { value: elData.w309_counts.E2 + " E2", label: "W309 missing noreferrer (0 full_pair)", tone: "am" },
      { value: elData.w278_blank_guarded + " / " + elData.w278_blank_links, label: "W278 noopener guarded (4 J3)", tone: "cy" },
      { value: String(elData.third_party_origins.third_party_origins_count), label: "3rd-party script/font/CSS origins", tone: "em" },
      { value: elData.leak_hygiene.findings_total + " L1", label: "Redacted home-path hits (33 files)", tone: "rd" }
    ]);

    var pageBars = elData.w309_top_pages.slice(0, 10).map(function (p) {
      return {
        label: p.page.replace("site/", "").replace("case-studies/", "cs/"),
        value: p.e2_count,
        valLabel: p.e2_count + " E2",
        color: p.e2_count >= state.elCap ? COLORS.rd : COLORS.cy
      };
    });
    renderHBarSvg("el-pages-svg", "Top pages with W309 E2 external target=_blank missing noreferrer", pageBars, {
      leftPad: 196, labelMax: 27, rowH: 26,
      maxVal: 36,
      threshold: state.elCap,
      thresholdLabel: "alert " + state.elCap
    });

    var leakBars = elData.leak_hygiene.top_files.slice(0, 10).map(function (f) {
      return {
        label: f.file,
        value: f.count,
        valLabel: f.count + " L1",
        color: f.count >= 9 ? COLORS.rd : COLORS.am
      };
    });
    renderHBarSvg("el-leaks-svg", "Top reports/ files with redacted L1 home-path findings", leakBars, {
      leftPad: 204, labelMax: 28, rowH: 26, maxVal: 16
    });

    var rows = [];
    elData.w309_top_pages.forEach(function (p) {
      var over = p.e2_count >= state.elCap;
      rows.push({
        group: "w309",
        c1: "W309",
        c2: over ? "ERR E2" : "ADV E2",
        c3: p.e2_count + " links",
        c4: p.page,
        c5: "target=_blank has noopener without noreferrer (total site: 212 github.com, 1 syntheticlabs.xyz)"
      });
    });
    elData.w278_j3_advisories.forEach(function (j) {
      rows.push({
        group: "w278",
        c1: "W278",
        c2: "ADV J3",
        c3: j.law,
        c4: j.page + ":" + j.line,
        c5: j.detail
      });
    });
    elData.leak_hygiene.top_files.forEach(function (f) {
      rows.push({
        group: "leak",
        c1: "leak-hygiene",
        c2: "L1 ERR",
        c3: f.count + " hits",
        c4: "reports/" + f.file,
        c5: f.detail
      });
    });

    var filtered = rows.filter(function (r) {
      if (state.elFilter !== "all" && r.group !== state.elFilter) { return false; }
      return matchesSearch(state.elSearch, [r.c1, r.c2, r.c3, r.c4, r.c5]);
    });
    lastRows["external-links"] = filtered;
    populateTable("el-table-body", "el-table-count", filtered, sevTone);
  }

  /* ---------------- LAB 04: Aspect Drift & 15 CLIs ---------------- */
  function renderAspectDrift() {
    var ad = DATA.aspect_drift;
    var assets = ad.sim_assets;
    var targetKey = state.adTarget === "16x9" ? "drift_16x9_pct" : "drift_og_pct";
    var targetName = state.adTarget === "16x9" ? "16:9 (1.7778)" : "OG 1200x630 (1.9048)";

    var overDrift = assets.filter(function (a) { return a[targetKey] > state.adTolPct; }).length;
    byId("ad-tol-val").textContent = state.adTolPct.toFixed(1) + "%";
    var badge = byId("ad-status-badge");
    badge.textContent = overDrift + " / " + assets.length + " OVER " + state.adTolPct.toFixed(1) + "%";
    badge.className = "vla-badge " + (overDrift > 0 ? "vla-badge--warn" : "vla-badge--ok");

    renderKpis("ad-kpis", [
      { value: ad.w162_census.imgs_total + " / " + ad.w162_census.imgs_audited, label: "W162 <img> total / srcset audited", tone: "cy" },
      { value: overDrift + " / " + assets.length, label: "Assets > " + state.adTolPct.toFixed(1) + "% vs " + state.adTarget, tone: overDrift > 0 ? "am" : "em" },
      { value: DATA.n_parity_scripts + " CLIs", label: fmtInt(DATA.parity_scripts_lines_total) + "L / " + fmtKiB(DATA.parity_scripts_bytes_total), tone: "pu" },
      { value: DATA.l3_scripts_total + " scripts", label: "Live l3-portfolio/scripts/*.py count", tone: "em" }
    ]);

    var driftBars = assets.slice().sort(function (a, b) { return b[targetKey] - a[targetKey]; }).slice(0, 10).map(function (a) {
      var d = a[targetKey];
      var over = d > state.adTolPct;
      return {
        label: a.name.replace(".webp", "").replace(".png", ""),
        value: d,
        valLabel: d.toFixed(2) + "%",
        color: over ? COLORS.rd : COLORS.em
      };
    });
    renderHBarSvg("ad-drift-svg", "Simulated aspect-ratio drift percentage against " + targetName, driftBars, {
      leftPad: 196, labelMax: 26, rowH: 26,
      maxVal: Math.max(10.5, state.adTolPct + 1),
      decimals: 1,
      tickSuffix: "%",
      threshold: state.adTolPct,
      thresholdLabel: "tol " + state.adTolPct.toFixed(1) + "%"
    });

    var clisFiltered = DATA.parity_scripts.filter(function (s) {
      if (state.adDir !== "all" && s.dir !== state.adDir) { return false; }
      return matchesSearch(state.adSearch, [s.name, s.dir, s.wave_tag, s.purpose]);
    });
    var cliBars = clisFiltered.slice().sort(function (a, b) { return b.lines - a.lines; }).slice(0, 10).map(function (s) {
      return {
        label: s.name.replace(".py", ""),
        value: s.lines,
        valLabel: s.lines + "L",
        color: s.rc === 0 ? COLORS.em : COLORS.am
      };
    });
    renderHBarSvg("ad-clis-svg", "Read-only CLI auditor script sizes in lines of Python", cliBars, {
      leftPad: 204, labelMax: 27, rowH: 26, maxVal: 900
    });

    // Render copy-only CLI cards
    var cardGrid = byId("ad-cli-cards");
    clear(cardGrid);
    clisFiltered.forEach(function (s) {
      var card = el("article", { class: "vla-cli-card" });
      var top = el("div", { class: "vla-cli-top" });
      top.appendChild(el("span", { class: "vla-cli-name" }, s.name));
      top.appendChild(el("span", { class: "vla-cli-tag " + (s.rc === 0 ? "vla-cli-tag--ok" : "vla-cli-tag--warn") }, s.wave_tag + " · rc=" + s.rc));
      card.appendChild(top);
      card.appendChild(el("div", { class: "vla-cli-meta" }, s.dir + "/ · " + fmtInt(s.lines) + " lines · " + fmtInt(s.bytes) + " B"));
      card.appendChild(el("p", { class: "vla-cli-desc" }, s.purpose));
      card.appendChild(el("pre", { class: "vla-cli-cmd" }, s.cmd));
      var btn = el("button", { type: "button", class: "vla-copy-btn", "data-copy-cmd": s.cmd }, "Copy CLI command");
      card.appendChild(btn);
      cardGrid.appendChild(card);
    });

    var rows = [];
    assets.forEach(function (a) {
      var d = a[targetKey];
      var over = d > state.adTolPct;
      if (!matchesSearch(state.adSearch, [a.name, a.group, a.source, a.width + "x" + a.height])) { return; }
      rows.push({
        c1: a.group,
        c2: over ? "DRIFT" : "PASS",
        c3: a.name,
        c4: d.toFixed(2) + "%",
        c5: a.width + "x" + a.height + " (ratio " + a.ratio.toFixed(4) + " vs " + targetName + "; " + fmtKiB(a.bytes) + ")"
      });
    });
    clisFiltered.forEach(function (s) {
      rows.push({
        c1: s.dir,
        c2: s.status,
        c3: s.name,
        c4: s.lines + "L / " + s.bytes + "B",
        c5: s.wave_tag + " (rc=" + s.rc + "): " + s.purpose
      });
    });

    lastRows["aspect-drift"] = rows;
    populateTable("ad-table-body", "ad-table-count", rows, sevTone);
  }

  /* ---------------- Print Brief Tables ---------------- */
  function renderPrintBrief() {
    var gBody = byId("print-gates-body");
    if (gBody) {
      clear(gBody);
      var gateRows = [
        ["W163 caption-lang", "56 <video>, 0 <track>, 56 A2", "WARN (0E)"],
        ["Faststart / sitemap", "24/24 entries, 25 VideoObjects", "CLEAN"],
        ["Poster budgets", "24 WebP, 889.4 KiB, 1 ratio off", "1 FINDING"],
        ["W310 og:url identity", "121/121 HTTPS canonical match", "CLEAN"],
        ["OG/Twitter parity", "140 canonical + 83 Twitter", "FINDINGS"],
        ["W309 external rel", "213 E2 (0 full_pair noopener+nr)", "FINDINGS"],
        ["W278 external links", "213/213 noopener, 4 J3 adv", "WARN"],
        ["Third-party origins", "0 external origins, 113 C1 adv", "CLEAN"],
        ["Leak hygiene (L1)", "81 redacted hits / 33 files", "FINDINGS"],
        ["W162 aspect drift", "109 <img>, 0 srcset/picture", "CLEAN (0 aud)"]
      ];
      gateRows.forEach(function (r) {
        var tr = el("tr");
        r.forEach(function (cell) { tr.appendChild(el("td", null, cell)); });
        gBody.appendChild(tr);
      });
    }
    var cBody = byId("print-clis-body");
    if (cBody) {
      clear(cBody);
      DATA.parity_scripts.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.name));
        tr.appendChild(el("td", null, s.wave_tag));
        tr.appendChild(el("td", null, String(s.lines)));
        tr.appendChild(el("td", null, String(s.rc)));
        cBody.appendChild(tr);
      });
    }
  }

  /* ---------------- Tabs & Events ---------------- */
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
        if (active) { panel.removeAttribute("hidden"); }
        else { panel.setAttribute("hidden", ""); }
      }
    });
  }

  function wireTabs() {
    LAB_IDS.forEach(function (id, idx) {
      var tab = byId("tab-" + id);
      if (!tab) { return; }
      tab.addEventListener("click", function () { activateTab(id, false); });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") { nextIdx = (idx + 1) % LAB_IDS.length; }
        else if (ev.key === "ArrowLeft") { nextIdx = (idx - 1 + LAB_IDS.length) % LAB_IDS.length; }
        else if (ev.key === "Home") { nextIdx = 0; }
        else if (ev.key === "End") { nextIdx = LAB_IDS.length - 1; }
        else { return; }
        ev.preventDefault();
        activateTab(LAB_IDS[nextIdx], true);
      });
    });
  }

  function wireChips(attr, onPick) {
    var btns = document.querySelectorAll("[" + attr + "]");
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

  function wireCopyDelegation() {
    document.addEventListener("click", function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest("[data-copy-cmd]") : null;
      if (!btn) { return; }
      var cmd = btn.getAttribute("data-copy-cmd") || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(cmd).then(function () {
          setStatus("ad-status", "Copied CLI command to clipboard.");
        }, function () {
          setStatus("ad-status", "Copy blocked by browser context; select command text manually.");
        });
      } else {
        setStatus("ad-status", "Clipboard API unavailable; select command text manually.");
      }
    });
  }

  function init() {
    wireTabs();
    wireCopyDelegation();

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    wireChips("data-vc-filter", function (v) { state.vcFilter = v; renderVideoCaption(); });
    byId("vc-search").addEventListener("input", function (e) { state.vcSearch = e.target.value; renderVideoCaption(); });
    byId("vc-budget-slider").addEventListener("input", function (e) { state.vcBudgetKiB = Number(e.target.value); renderVideoCaption(); });

    wireChips("data-os-filter", function (v) { state.osFilter = v; renderOgSocial(); });
    byId("os-search").addEventListener("input", function (e) { state.osSearch = e.target.value; renderOgSocial(); });
    byId("os-ratio-slider").addEventListener("input", function (e) { state.osMinRatio = Number(e.target.value); renderOgSocial(); });

    wireChips("data-el-filter", function (v) { state.elFilter = v; renderExternalLinks(); });
    byId("el-search").addEventListener("input", function (e) { state.elSearch = e.target.value; renderExternalLinks(); });
    byId("el-cap-slider").addEventListener("input", function (e) { state.elCap = Number(e.target.value); renderExternalLinks(); });

    wireChips("data-ad-target", function (v) { state.adTarget = v; renderAspectDrift(); });
    wireChips("data-ad-dir", function (v) { state.adDir = v; renderAspectDrift(); });
    byId("ad-search").addEventListener("input", function (e) { state.adSearch = e.target.value; renderAspectDrift(); });
    byId("ad-tol-slider").addEventListener("input", function (e) { state.adTolPct = Number(e.target.value); renderAspectDrift(); });

    renderVideoCaption();
    renderOgSocial();
    renderExternalLinks();
    renderAspectDrift();
    renderPrintBrief();
  }

  init();
})();
