/* ===========================================================================
   benchmark-seed-delta-h3-lra-pacing-lab.js -- Pure-DOM zero-CDN interactive
   controller for PF-62 / W129-2. Strict textContent + createElementNS only:
   ZERO HTML-string DOM sinks, ZERO inline style mutations, ZERO external URLs
   beyond the W3C SVG namespace, formula-safe CSV/JSON Blob export, ARIA tabs
   with ArrowLeft/ArrowRight/Home/End keyboard navigation, and 8 accessible
   inline SVGs (<title> + <desc id> + aria-labelledby + aria-describedby).
   =========================================================================== */
(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DATA = window.BENCHMARK_SEED_DELTA_H3_DATA;
  if (!DATA) {
    return;
  }

  var state = {
    tab: "benchmark-seed-fields-lab",
    w342: { filter: "all", query: "", minFindings: 3 },
    w343: { filter: "all", query: "", threshPct: 5 },
    w344: { filter: "all", query: "", minNodes: 5 },
    h3: { filter: "all", query: "", maxLra: 10.0 }
  };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) {
      node.className = cls;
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
      for (var i = 0; i < keys.length; i += 1) {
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

  function makeSvgRoot(idPrefix, width, height, titleText, descText) {
    var titleId = idPrefix + "-title";
    var descId = idPrefix + "-desc";
    var svg = svgEl("svg", {
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-labelledby": titleId,
      "aria-describedby": descId,
      focusable: "false"
    });
    svg.appendChild(svgEl("title", { id: titleId }, titleText));
    svg.appendChild(svgEl("desc", { id: descId }, descText));
    return svg;
  }

  function trunc(str, maxLen) {
    var s = String(str || "");
    if (s.length <= maxLen) {
      return s;
    }
    return s.slice(0, maxLen - 1) + "\u2026";
  }

  function csvSafeCell(val) {
    var s = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, mime, content) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function renderKpis(containerId, items) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    clearNode(box);
    for (var i = 0; i < items.length; i += 1) {
      var card = el("div", "bsd-kpi");
      card.appendChild(el("span", "bsd-kpi-label", items[i].label));
      card.appendChild(el("strong", "bsd-kpi-val", items[i].val));
      card.appendChild(el("span", "bsd-kpi-sub", items[i].sub));
      box.appendChild(card);
    }
  }

  function renderCliDeck(containerId, viewId, statusId) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    clearNode(box);
    var list = DATA.clis.filter(function (c) {
      return c.view_id === viewId;
    });
    for (var i = 0; i < list.length; i += 1) {
      (function (cli) {
        var card = el("article", "bsd-cli-card");
        var top = el("div", "bsd-cli-top");
        top.appendChild(el("span", "bsd-cli-name", cli.rel_path));
        top.appendChild(el("span", "bsd-cli-meta", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes + "B"));
        card.appendChild(top);
        card.appendChild(el("p", "bsd-cli-desc", cli.summary));
        card.appendChild(el("pre", "bsd-cli-cmd", cli.cmd));
        var btn = el("button", "bsd-copy-btn", "Copy CLI command");
        btn.type = "button";
        btn.addEventListener("click", function () {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(cli.cmd).then(function () {
              setStatus(statusId, "Copied " + cli.name + " command.");
            }, function () {
              setStatus(statusId, "Command ready: " + cli.name);
            });
          } else {
            setStatus(statusId, "Command ready: " + cli.name);
          }
        });
        card.appendChild(btn);
        box.appendChild(card);
      })(list[i]);
    }
  }

  function appendTableRows(tbodyId, rows, colCount) {
    var tbody = document.getElementById(tbodyId);
    if (!tbody) {
      return;
    }
    clearNode(tbody);
    if (!rows.length) {
      var trEmpty = el("tr");
      var tdEmpty = el("td", "bsd-empty", "No matching records for the active filter and search query.");
      tdEmpty.colSpan = colCount;
      trEmpty.appendChild(tdEmpty);
      tbody.appendChild(trEmpty);
      return;
    }
    for (var i = 0; i < rows.length; i += 1) {
      var r = rows[i];
      var tr = el("tr");
      for (var c = 0; c < r.cells.length; c += 1) {
        var cell = r.cells[c];
        var td = el("td", cell.cls || "");
        if (cell.code) {
          td.appendChild(el("code", "", cell.text));
        } else {
          td.textContent = String(cell.text);
        }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  /* =========================================================================
     VIEW 01: W342 Benchmark Seed-Fields Provenance Gate
     ========================================================================= */
  function getW342Rows() {
    var f = state.w342.filter;
    var q = state.w342.query.trim().toLowerCase();
    var out = [];
    var laws = DATA.w342.laws;
    var manifests = DATA.w342.top_manifests;
    var probes = DATA.w342.probes;

    if (f === "all" || f === "errors" || f === "advisories") {
      for (var i = 0; i < laws.length; i += 1) {
        var lw = laws[i];
        if (f === "errors" && lw.severity !== "error") {
          continue;
        }
        if (f === "advisories" && lw.severity !== "advisory") {
          continue;
        }
        out.push({
          cat: lw.severity === "error" ? "W342 Error Law" : "W342 Advisory",
          key: lw.code + " (" + lw.name + ")",
          sev: lw.severity.toUpperCase(),
          sevTone: lw.severity === "error" ? "bsd-tone-err" : "bsd-tone-warn",
          count: String(lw.count),
          detail: lw.rule,
          raw: lw
        });
      }
    }
    if (f === "all" || f === "manifests") {
      for (var j = 0; j < manifests.length; j += 1) {
        var m = manifests[j];
        var hit = m.total >= state.w342.minFindings;
        out.push({
          cat: hit ? "Spotlight (>=" + state.w342.minFindings + ")" : "Manifest",
          key: m.file,
          sev: m.codes.join(", "),
          sevTone: m.errors > 0 ? "bsd-tone-err" : "bsd-tone-warn",
          count: m.total + " (" + m.errors + "E/" + m.advisories + "A)",
          detail: m.sample_message,
          raw: m
        });
      }
    }
    if (f === "all" || f === "probes") {
      for (var k = 0; k < probes.length; k += 1) {
        var pr = probes[k];
        out.push({
          cat: "Synthetic Probe",
          key: pr.id,
          sev: pr.code,
          sevTone: "bsd-tone-info",
          count: "probe",
          detail: pr.detail,
          raw: pr
        });
      }
    }
    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.cat + " " + row.key + " " + row.sev + " " + row.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderW342Charts() {
    var lawsSlot = document.getElementById("w342-laws-svg");
    var manSlot = document.getElementById("w342-manifests-svg");
    if (!lawsSlot || !manSlot) {
      return;
    }
    var laws = DATA.w342.laws;
    var maxC = 200;
    var W = 540;
    var H = 260;
    var svg1 = makeSvgRoot(
      "svg-bsd-w342-laws",
      W,
      H,
      "W342 Provenance Findings by Rule Code",
      "Horizontal bar chart comparing E0 through E4 blocking errors and A1 through A2 disclosed advisories across 231 scanned JSON files."
    );
    var left = 132;
    var plotW = 340;
    for (var g = 0; g <= 4; g += 1) {
      var gx = left + (plotW * g) / 4;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 18, x2: gx, y2: 224, class: "bsd-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 244, "text-anchor": "middle", class: "bsd-svg-sub" }, String(g * 50)));
    }
    for (var i = 0; i < laws.length; i += 1) {
      var lw = laws[i];
      var y = 26 + i * 28;
      var bw = Math.max(4, Math.round((lw.count / maxC) * plotW));
      var cls = lw.severity === "error" ? (lw.code === "E0" || lw.code === "E4" ? "bsd-bar-rd" : "bsd-bar-am") : "bsd-bar-cy";
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 13, "text-anchor": "end", class: "bsd-svg-lbl" }, lw.code + " " + trunc(lw.name, 14)));
      svg1.appendChild(svgEl("rect", { x: left, y: y, width: bw, height: 18, rx: 4, class: cls }));
      svg1.appendChild(svgEl("text", { x: left + bw + 6, y: y + 13, class: "bsd-svg-val" }, String(lw.count)));
    }
    clearNode(lawsSlot);
    lawsSlot.appendChild(svg1);

    // Chart 2: Spotlight manifests vs minFindings cutoff
    var mans = DATA.w342.top_manifests.slice(0, 10);
    var svg2 = makeSvgRoot(
      "svg-bsd-w342-manifests",
      W,
      H,
      "Top W342 Spotlight Manifests vs Triage Cutoff",
      "Horizontal bar chart showing finding counts for top runs/ manifests compared against the interactive min-findings triage slider."
    );
    var left2 = 186;
    var plotW2 = 290;
    for (var mIdx = 0; mIdx <= 4; mIdx += 1) {
      var mx = left2 + (plotW2 * mIdx) / 4;
      svg2.appendChild(svgEl("line", { x1: mx, y1: 18, x2: mx, y2: 226, class: "bsd-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: mx, y: 246, "text-anchor": "middle", class: "bsd-svg-sub" }, String(mIdx)));
    }
    var cutX = left2 + (plotW2 * state.w342.minFindings) / 4;
    svg2.appendChild(svgEl("line", { x1: cutX, y1: 14, x2: cutX, y2: 228, class: "bsd-svg-ref" }));
    for (var j = 0; j < mans.length; j += 1) {
      var man = mans[j];
      var y2 = 22 + j * 20;
      var bw2 = Math.max(8, Math.round((man.total / 4) * plotW2));
      var active = man.total >= state.w342.minFindings;
      var bCls = active ? (man.codes.indexOf("E0") !== -1 ? "bsd-bar-rd" : "bsd-bar-em") : "bsd-bar-dim";
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y2 + 12, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(man.file, 26)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y2 + 1, width: bw2, height: 14, rx: 3, class: bCls }));
      svg2.appendChild(svgEl("text", { x: left2 + bw2 + 6, y: y2 + 12, class: "bsd-svg-val" }, man.total + " [" + man.codes.join(",") + "]"));
    }
    clearNode(manSlot);
    manSlot.appendChild(svg2);
  }

  function renderW342() {
    var meta = DATA.w342.report_meta;
    var hitCount = DATA.w342.top_manifests.filter(function (m) {
      return m.total >= state.w342.minFindings;
    }).length;
    var out = document.getElementById("w342-min-val");
    if (out) {
      out.textContent = "min=" + state.w342.minFindings + " (" + hitCount + "/" + DATA.w342.top_manifests.length + " spotlight manifests)";
    }
    var badge = document.getElementById("w342-status-badge");
    if (badge) {
      badge.textContent = "MIN FINDINGS >=" + state.w342.minFindings + ": " + hitCount + " SPOTLIGHT";
    }
    renderKpis("w342-kpis", [
      { label: "Files / Manifests", val: meta.files_scanned + " / " + meta.manifests, sub: meta.unparseable + " E0 unparseable JSON" },
      { label: "Blocking E0-E4", val: String(meta.errors_total), sub: "E1=" + meta.by_code.E1 + " E2=" + meta.by_code.E2 + " E3=" + meta.by_code.E3 + " E4=" + meta.by_code.E4 },
      { label: "Disclosed A1-A2", val: String(meta.advisories_total), sub: "A1=" + meta.by_code.A1 + " seed_policy, A2=" + meta.by_code.A2 },
      { label: "Strict Mode Total", val: String(meta.findings_total), sub: meta.unique_files_with_findings + " unique files flagged" }
    ]);
    renderW342Charts();
    var rows = getW342Rows();
    appendTableRows("w342-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.cat },
          { text: r.key, code: true },
          { text: r.sev, cls: r.sevTone },
          { text: r.count, cls: "bsd-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 02: W343 Eval Delta GFM Regression Comparator
     ========================================================================= */
  function classifyW343Row(r, thresh) {
    if (r.pct === null || r.pct === undefined) {
      return "EQUAL";
    }
    var absP = Math.abs(r.pct);
    if (absP <= DATA.w343.report_meta.noise_pct) {
      return "EQUAL";
    }
    var worse = (r.direction === "higher" && r.pct < 0) || (r.direction === "lower" && r.pct > 0);
    if (worse && absP > thresh) {
      return "REGRESSION";
    }
    if (!worse && absP > thresh) {
      return "IMPROVED";
    }
    return "MOVED";
  }

  function getW343Rows() {
    var f = state.w343.filter;
    var q = state.w343.query.trim().toLowerCase();
    var thresh = state.w343.threshPct;
    var out = [];

    if (f !== "laws") {
      for (var i = 0; i < DATA.w343.rows.length; i += 1) {
        var r = DATA.w343.rows[i];
        var liveStatus = classifyW343Row(r, thresh);
        if (f === "regressions" && liveStatus !== "REGRESSION") {
          continue;
        }
        if (f === "improvements" && liveStatus !== "IMPROVED") {
          continue;
        }
        if (f === "noise" && liveStatus !== "EQUAL" && liveStatus !== "MOVED") {
          continue;
        }
        var pctLabel = r.pct === null ? "0.00%" : (r.pct > 0 ? "+" : "") + r.pct.toFixed(2) + "%";
        out.push({
          tier: liveStatus === "REGRESSION" ? "G1 REGRESSION" : (liveStatus === "IMPROVED" ? "A1 IMPROVED" : (liveStatus === "EQUAL" ? "A2 EQUAL" : "MOVED")),
          tone: liveStatus === "REGRESSION" ? "bsd-tone-err" : (liveStatus === "IMPROVED" ? "bsd-tone-ok" : "bsd-tone-warn"),
          key: r.key,
          pair: r.baseline + " -> " + r.candidate,
          pct: pctLabel,
          detail: r.direction + "-is-better | delta=" + r.delta + " | live gate +-" + thresh + "%: " + liveStatus,
          raw: r
        });
      }
    }
    if (f === "all" || f === "laws") {
      for (var j = 0; j < DATA.w343.laws.length; j += 1) {
        var lw = DATA.w343.laws[j];
        out.push({
          tier: lw.code + " LAW",
          tone: lw.severity === "error" ? "bsd-tone-err" : "bsd-tone-info",
          key: lw.name,
          pair: "count=" + lw.count,
          pct: lw.severity,
          detail: lw.rule,
          raw: lw
        });
      }
      for (var k = 0; k < DATA.w343.probes.length; k += 1) {
        var pr = DATA.w343.probes[k];
        out.push({
          tier: "SYNTHETIC PROBE",
          tone: "bsd-tone-info",
          key: pr.id + " (" + pr.code + ")",
          pair: "contract",
          pct: "probe",
          detail: pr.detail,
          raw: pr
        });
      }
    }
    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.tier + " " + row.key + " " + row.pair + " " + row.pct + " " + row.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderW343Charts(counts) {
    var dSlot = document.getElementById("w343-deltas-svg");
    var tSlot = document.getElementById("w343-tiers-svg");
    if (!dSlot || !tSlot) {
      return;
    }
    var thresh = state.w343.threshPct;
    var W = 540;
    var H = 260;

    // Pick top 6 regressions + top 4 improvements
    var sampleRows = DATA.w343.rows.slice(0, 10);
    var svg1 = makeSvgRoot(
      "svg-bsd-w343-deltas",
      W,
      H,
      "W343 Diverging Eval Metric Deltas vs Threshold",
      "Diverging bar chart of signed percentage deltas between hosted_loose and hosted_strict against the live regression gate threshold."
    );
    var labelW = 190;
    var midX = 355;
    var halfW = 145;
    var capPct = 160;
    svg1.appendChild(svgEl("line", { x1: midX, y1: 16, x2: midX, y2: 228, class: "bsd-svg-axis" }));
    var thPx = Math.min(halfW, (thresh / capPct) * halfW);
    svg1.appendChild(svgEl("line", { x1: midX - thPx, y1: 16, x2: midX - thPx, y2: 228, class: "bsd-svg-ref-rd" }));
    svg1.appendChild(svgEl("line", { x1: midX + thPx, y1: 16, x2: midX + thPx, y2: 228, class: "bsd-svg-ref" }));
    svg1.appendChild(svgEl("text", { x: midX - thPx, y: 246, "text-anchor": "middle", class: "bsd-svg-sub" }, "-" + thresh + "%"));
    svg1.appendChild(svgEl("text", { x: midX, y: 246, "text-anchor": "middle", class: "bsd-svg-sub" }, "0%"));
    svg1.appendChild(svgEl("text", { x: midX + thPx, y: 246, "text-anchor": "middle", class: "bsd-svg-sub" }, "+" + thresh + "%"));

    for (var i = 0; i < sampleRows.length; i += 1) {
      var r = sampleRows[i];
      var y = 20 + i * 20;
      var st = classifyW343Row(r, thresh);
      var pct = r.pct || 0;
      var clamped = Math.max(-capPct, Math.min(capPct, pct));
      var wPx = Math.max(4, Math.round((Math.abs(clamped) / capPct) * halfW));
      var bx = clamped >= 0 ? midX : midX - wPx;
      var cls = st === "REGRESSION" ? "bsd-bar-rd" : (st === "IMPROVED" ? "bsd-bar-em" : "bsd-bar-am");
      svg1.appendChild(svgEl("text", { x: labelW - 6, y: y + 12, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(r.key, 26)));
      svg1.appendChild(svgEl("rect", { x: bx, y: y + 1, width: wPx, height: 14, rx: 3, class: cls }));
      var lblX = clamped >= 0 ? midX + wPx + 5 : bx - 5;
      var anchor = clamped >= 0 ? "start" : "end";
      svg1.appendChild(svgEl("text", { x: lblX, y: y + 12, "text-anchor": anchor, class: "bsd-svg-sub" }, (pct > 0 ? "+" : "") + pct.toFixed(1) + "%"));
    }
    clearNode(dSlot);
    dSlot.appendChild(svg1);

    // Chart 2: Tier counts
    var tiers = [
      { label: "G1 Regressions", count: counts.reg, cls: "bsd-bar-rd" },
      { label: "A1 Improvements", count: counts.imp, cls: "bsd-bar-em" },
      { label: "MOVED (In-Band)", count: counts.mov, cls: "bsd-bar-am" },
      { label: "A2 Equal / Noise", count: counts.eq, cls: "bsd-bar-cy" },
      { label: "G2 Unpaired Drift", count: 0, cls: "bsd-bar-dim" },
      { label: "G3/G4 NonFin/Zero", count: 0, cls: "bsd-bar-dim" }
    ];
    var svg2 = makeSvgRoot(
      "svg-bsd-w343-tiers",
      W,
      H,
      "W343 Verdict Tier Tally",
      "Horizontal bar chart of G1 regressions, A1 improvements, moved, equal, and structural guard counts across 46 paired metrics."
    );
    var left2 = 158;
    var plotW2 = 310;
    for (var g2 = 0; g2 <= 4; g2 += 1) {
      var gx2 = left2 + (plotW2 * g2) / 4;
      svg2.appendChild(svgEl("line", { x1: gx2, y1: 18, x2: gx2, y2: 224, class: "bsd-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx2, y: 244, "text-anchor": "middle", class: "bsd-svg-sub" }, String(g2 * 10)));
    }
    for (var j = 0; j < tiers.length; j += 1) {
      var t = tiers[j];
      var y2 = 28 + j * 31;
      var bw2 = t.count === 0 ? 4 : Math.max(6, Math.round((t.count / 40) * plotW2));
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y2 + 14, "text-anchor": "end", class: "bsd-svg-lbl" }, t.label));
      svg2.appendChild(svgEl("rect", { x: left2, y: y2, width: bw2, height: 20, rx: 4, class: t.cls }));
      svg2.appendChild(svgEl("text", { x: left2 + bw2 + 8, y: y2 + 14, class: "bsd-svg-val" }, String(t.count)));
    }
    clearNode(tSlot);
    tSlot.appendChild(svg2);
  }

  function renderW343() {
    var thresh = state.w343.threshPct;
    var counts = { reg: 0, imp: 0, mov: 0, eq: 0 };
    for (var i = 0; i < DATA.w343.rows.length; i += 1) {
      var st = classifyW343Row(DATA.w343.rows[i], thresh);
      if (st === "REGRESSION") {
        counts.reg += 1;
      } else if (st === "IMPROVED") {
        counts.imp += 1;
      } else if (st === "EQUAL") {
        counts.eq += 1;
      } else {
        counts.mov += 1;
      }
    }
    var out = document.getElementById("w343-thresh-val");
    if (out) {
      out.textContent = "\u00b1" + thresh + "% \u2192 " + counts.reg + " G1 regressions";
    }
    var badge = document.getElementById("w343-status-badge");
    if (badge) {
      badge.textContent = "GATE +-" + thresh + "%: " + counts.reg + " G1 / " + counts.imp + " A1";
    }
    renderKpis("w343-kpis", [
      { label: "Paired Metrics", val: String(DATA.w343.report_meta.counts.paired), sub: "0 added, 0 removed (0 G2)" },
      { label: "Live G1 Regressions", val: String(counts.reg), sub: "At +-" + thresh + "% gate (baseline=6 @ 5%)" },
      { label: "Live A1 Improvements", val: String(counts.imp), sub: "Peak +366.67% on q2 exact_match" },
      { label: "Noise / Moved", val: counts.eq + " / " + counts.mov, sub: "Noise band +-0.5%, rc=" + (counts.reg > 0 ? 1 : 0) }
    ]);
    renderW343Charts(counts);
    var rows = getW343Rows();
    appendTableRows("w343-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.tier, cls: r.tone },
          { text: r.key, code: true },
          { text: r.pair, cls: "bsd-mono" },
          { text: r.pct, cls: "bsd-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 03: W344 JSON-LD @type Slice Summary (Schema v2 / 5a040e3)
     ========================================================================= */
  function getW344Rows() {
    var f = state.w344.filter;
    var q = state.w344.query.trim().toLowerCase();
    var minN = state.w344.minNodes;
    var out = [];

    if (f === "all" || f === "types" || f === "declared") {
      for (var i = 0; i < DATA.w344.type_rollup.length; i += 1) {
        var t = DATA.w344.type_rollup[i];
        if (f === "declared" && t.declared === 0) {
          continue;
        }
        var inSlice = t.nodes >= minN;
        out.push({
          kind: inSlice ? "@type (In Slice)" : "@type (Below Cutoff)",
          tone: inSlice ? "bsd-tone-ok" : "bsd-tone-warn",
          name: t.type,
          nodes: String(t.nodes),
          split: t.declared + " decl / " + t.embedded + " emb",
          detail: t.page_count + " pages; sample: " + t.sample_pages.join(", "),
          raw: t
        });
      }
    }
    if (f === "all" || f === "pages") {
      for (var j = 0; j < DATA.w344.top_pages.length; j += 1) {
        var pg = DATA.w344.top_pages[j];
        out.push({
          kind: "Top Page (" + pg.blocks + "b)",
          tone: "bsd-tone-info",
          name: pg.page,
          nodes: String(pg.nodes),
          split: pg.declared + " decl / " + pg.embedded + " emb",
          detail: pg.type_count + " types: " + pg.types.join(", "),
          raw: pg
        });
      }
    }
    if (f === "all" || f === "probes") {
      for (var k = 0; k < DATA.w344.probes.length; k += 1) {
        var pr = DATA.w344.probes[k];
        out.push({
          kind: "Synthetic Probe",
          tone: "bsd-tone-info",
          name: pr.id + " (" + pr.code + ")",
          nodes: "v2",
          split: "filters",
          detail: pr.detail,
          raw: pr
        });
      }
    }
    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.kind + " " + row.name + " " + row.split + " " + row.detail).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderW344Charts(sliceTypes) {
    var tSlot = document.getElementById("w344-types-svg");
    var pSlot = document.getElementById("w344-pages-svg");
    if (!tSlot || !pSlot) {
      return;
    }
    var W = 540;
    var H = 260;
    var topTypes = DATA.w344.type_rollup.slice(0, 10);
    var maxN = 150;
    var svg1 = makeSvgRoot(
      "svg-bsd-w344-types",
      W,
      H,
      "W344 Schema v2 JSON-LD @type Rollup",
      "Stacked horizontal bar chart of declared and embedded JSON-LD nodes across the top 10 schema.org types with min-node slice cutoff."
    );
    var left = 148;
    var plotW = 326;
    for (var g = 0; g <= 3; g += 1) {
      var gx = left + (plotW * g) / 3;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 16, x2: gx, y2: 226, class: "bsd-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 245, "text-anchor": "middle", class: "bsd-svg-sub" }, String(g * 50)));
    }
    var cutX = left + Math.min(plotW, (state.w344.minNodes / maxN) * plotW);
    svg1.appendChild(svgEl("line", { x1: cutX, y1: 12, x2: cutX, y2: 228, class: "bsd-svg-ref" }));

    for (var i = 0; i < topTypes.length; i += 1) {
      var t = topTypes[i];
      var y = 20 + i * 20;
      var inSlice = t.nodes >= state.w344.minNodes;
      var declW = Math.round((t.declared / maxN) * plotW);
      var embW = Math.round((t.embedded / maxN) * plotW);
      var totW = Math.max(4, declW + embW);
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 12, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(t.type, 19)));
      if (declW > 0) {
        svg1.appendChild(svgEl("rect", { x: left, y: y + 1, width: declW, height: 14, rx: 2, class: inSlice ? "bsd-bar-em" : "bsd-bar-dim" }));
      }
      if (embW > 0) {
        svg1.appendChild(svgEl("rect", { x: left + declW, y: y + 1, width: embW, height: 14, rx: 2, class: inSlice ? "bsd-bar-cy" : "bsd-bar-dim" }));
      }
      svg1.appendChild(svgEl("text", { x: left + totW + 6, y: y + 12, class: "bsd-svg-val" }, t.nodes + " (" + t.declared + "d/" + t.embedded + "e)"));
    }
    clearNode(tSlot);
    tSlot.appendChild(svg1);

    // Chart 2: Top pages + v1->v2 growth
    var pages = DATA.w344.top_pages.slice(0, 8);
    var svg2 = makeSvgRoot(
      "svg-bsd-w344-pages",
      W,
      H,
      "Top JSON-LD Pages in Schema v2 Census",
      "Horizontal bar chart of total JSON-LD nodes per top page in site/, led by index.html (154 nodes) and videos.html (98 nodes)."
    );
    var left2 = 178;
    var plotW2 = 296;
    for (var g2 = 0; g2 <= 4; g2 += 1) {
      var gx2 = left2 + (plotW2 * g2) / 4;
      svg2.appendChild(svgEl("line", { x1: gx2, y1: 16, x2: gx2, y2: 224, class: "bsd-svg-grid" }));
      svg2.appendChild(svgEl("text", { x: gx2, y: 244, "text-anchor": "middle", class: "bsd-svg-sub" }, String(g2 * 40)));
    }
    for (var j = 0; j < pages.length; j += 1) {
      var pg = pages[j];
      var y2 = 22 + j * 25;
      var bw2 = Math.max(5, Math.round((pg.nodes / 160) * plotW2));
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y2 + 13, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(pg.page, 24)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y2, width: bw2, height: 17, rx: 3, class: j < 2 ? "bsd-bar-pu" : "bsd-bar-cy" }));
      svg2.appendChild(svgEl("text", { x: left2 + bw2 + 6, y: y2 + 13, class: "bsd-svg-val" }, pg.nodes + "n / " + pg.type_count + "t"));
    }
    clearNode(pSlot);
    pSlot.appendChild(svg2);
  }

  function renderW344() {
    var v2 = DATA.w344.v2_live_baseline;
    var v1 = DATA.w344.v1_inventory_meta;
    var sliceTypes = DATA.w344.type_rollup.filter(function (t) {
      return t.nodes >= state.w344.minNodes;
    });
    var sliceNodeSum = 0;
    for (var i = 0; i < sliceTypes.length; i += 1) {
      sliceNodeSum += sliceTypes[i].nodes;
    }
    var out = document.getElementById("w344-min-val");
    if (out) {
      out.textContent = "min=" + state.w344.minNodes + " nodes (" + sliceTypes.length + "/" + v2.type_count + " @types, " + sliceNodeSum + "n)";
    }
    var badge = document.getElementById("w344-status-badge");
    if (badge) {
      badge.textContent = "MIN NODES >=" + state.w344.minNodes + ": " + sliceTypes.length + "/" + v2.type_count + " TYPES";
    }
    renderKpis("w344-kpis", [
      { label: "v2 Live Census", val: v2.pages_scanned + "p / " + v2.nodes + "n", sub: v2.blocks + " blocks, " + v2.blocks_unparseable + " unparseable (0 N1)" },
      { label: "Declared / Embedded", val: v2.declared + " / " + v2.embedded, sub: v2.type_count + " unique schema.org @types" },
      { label: "v1 -> v2 Growth", val: v1.nodes + " -> " + v2.nodes, sub: "v1 inventory: " + v1.pages_scanned + "p / " + v1.type_count + " types" },
      { label: "Active --types Slice", val: sliceTypes.length + " types", sub: sliceNodeSum + " nodes >= " + state.w344.minNodes + " (commit " + v2.commit_ref + ")" }
    ]);
    renderW344Charts(sliceTypes);
    var rows = getW344Rows();
    appendTableRows("w344-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.kind, cls: r.tone },
          { text: r.name, code: true },
          { text: r.nodes, cls: "bsd-mono" },
          { text: r.split, cls: "bsd-mono" },
          { text: r.detail }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     VIEW 04: SFW H3 Caption-CPS (W813), Audio LRA (W814), Safe-Title & Pacing
     ========================================================================= */
  function getH3Rows() {
    var f = state.h3.filter;
    var q = state.h3.query.trim().toLowerCase();
    var cap = state.h3.maxLra;
    var out = [];

    if (f === "all" || f === "audio") {
      for (var i = 0; i < DATA.h3.audio_lra.rows.length; i += 1) {
        var r = DATA.h3.audio_lra.rows[i];
        var lraBreach = r.lra_lu > cap;
        out.push({
          gate: "W814 Audio LRA",
          asset: r.stem,
          m1: "LRA " + r.lra_lu.toFixed(1) + " LU | " + r.i_lufs.toFixed(1) + " LUFS",
          m2: "TP " + r.true_peak_dbfs.toFixed(1) + " dBFS | bind " + r.binding_margin.toFixed(1),
          verdict: (lraBreach ? "LRA BREACH (>" + cap.toFixed(1) + ") | " : "LRA OK | ") + r.verdict.toUpperCase() + " (" + r.binding_limit + ")",
          tone: lraBreach || r.verdict === "over" ? "bsd-tone-err" : (r.verdict === "tight" ? "bsd-tone-warn" : "bsd-tone-ok"),
          raw: r
        });
      }
    }
    if (f === "all" || f === "caption") {
      for (var j = 0; j < DATA.h3.caption_cps.files.length; j += 1) {
        var cf = DATA.h3.caption_cps.files[j];
        out.push({
          gate: "W813 Caption CPS",
          asset: cf.name,
          m1: cf.cues + " cues | worst " + cf.worst_cps.toFixed(1) + " CPS",
          m2: cf.cps_over_budget + " over | " + cf.tight_gap + " tight_gap | " + cf.cue_under_hold + " hold",
          verdict: cf.cps_over_budget > 0 ? "FINAL-HOLD OVER (>20 CPS) | 0 UNDER-HOLD" : "PASS",
          tone: "bsd-tone-warn",
          raw: cf
        });
      }
    }
    if (f === "all" || f === "safetitle") {
      for (var k = 0; k < DATA.h3.safe_title.elements.length; k += 1) {
        var elBox = DATA.h3.safe_title.elements[k];
        var mText = elBox.margins_pct ? ("L=" + elBox.margins_pct.left + "% R=" + elBox.margins_pct.right + "% T=" + elBox.margins_pct.top + "%") : "chrome (excluded L1-L4)";
        out.push({
          gate: "H3 Safe-Title",
          asset: elBox.box_id + " (" + elBox.target + ")",
          m1: elBox.kind + (elBox.family ? " / " + elBox.family : ""),
          m2: mText,
          verdict: elBox.verdict === "cross_breach" ? "CROSS-ASPECT BREACH (5.208% < 6.0%)" : elBox.verdict.toUpperCase(),
          tone: elBox.verdict === "cross_breach" ? "bsd-tone-err" : "bsd-tone-ok",
          raw: elBox
        });
      }
    }
    if (f === "all" || f === "pacing") {
      for (var p = 0; p < DATA.h3.transition_pacing.rows.length; p += 1) {
        var pr = DATA.h3.transition_pacing.rows[p];
        out.push({
          gate: "H3 Pacing",
          asset: pr.preset,
          m1: pr.shots + " shots | hook " + pr.hook_span_s + "s | mean " + pr.mean_span_s + "s",
          m2: "slope " + pr.cadence_slope_s_per_shot + " s/shot | " + pr.jump_cut_class_count + " jump_class",
          verdict: "OK (rc=0, seams 100% contiguous)",
          tone: "bsd-tone-ok",
          raw: pr
        });
      }
    }
    if (!q) {
      return out;
    }
    return out.filter(function (row) {
      return (row.gate + " " + row.asset + " " + row.m1 + " " + row.m2 + " " + row.verdict).toLowerCase().indexOf(q) !== -1;
    });
  }

  function renderH3Charts(lraBreaches) {
    var lraSlot = document.getElementById("h3-lra-svg");
    var gateSlot = document.getElementById("h3-gates-svg");
    if (!lraSlot || !gateSlot) {
      return;
    }
    var cap = state.h3.maxLra;
    var W = 540;
    var H = 290;
    var sortedAud = DATA.h3.audio_lra.rows.slice().sort(function (a, b) {
      return b.lra_lu - a.lra_lu;
    });
    var topAud = sortedAud.slice(0, 12);
    var maxLu = 15.0;
    var svg1 = makeSvgRoot(
      "svg-bsd-h3-lra",
      W,
      H,
      "W814 SFW H3 Clip LRA vs Live MaxLRA Cap",
      "Horizontal bar chart of loudness range (LRA LU) across top 12 SFW H3 clips compared against the live MaxLRA dynamics-band cap."
    );
    var left = 204;
    var plotW = 276;
    for (var g = 0; g <= 5; g += 1) {
      var gx = left + (plotW * g) / 5;
      svg1.appendChild(svgEl("line", { x1: gx, y1: 14, x2: gx, y2: 258, class: "bsd-svg-grid" }));
      svg1.appendChild(svgEl("text", { x: gx, y: 276, "text-anchor": "middle", class: "bsd-svg-sub" }, (g * 3) + " LU"));
    }
    var capX = left + (cap / maxLu) * plotW;
    svg1.appendChild(svgEl("line", { x1: capX, y1: 10, x2: capX, y2: 260, class: "bsd-svg-ref-rd" }));
    svg1.appendChild(svgEl("text", { x: capX, y: 10, "text-anchor": "middle", class: "bsd-svg-sub" }, "cap " + cap.toFixed(1)));

    for (var i = 0; i < topAud.length; i += 1) {
      var r = topAud[i];
      var y = 18 + i * 20;
      var bw = Math.max(4, Math.round((r.lra_lu / maxLu) * plotW));
      var cls = r.lra_lu > cap ? "bsd-bar-rd" : (r.verdict === "over" ? "bsd-bar-am" : "bsd-bar-em");
      svg1.appendChild(svgEl("text", { x: left - 6, y: y + 12, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(r.stem, 28)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 1, width: bw, height: 14, rx: 3, class: cls }));
      svg1.appendChild(svgEl("text", { x: left + bw + 6, y: y + 12, class: "bsd-svg-val" }, r.lra_lu.toFixed(1) + " LU"));
    }
    clearNode(lraSlot);
    lraSlot.appendChild(svg1);

    // Chart 2: Multi-gate normalized ratio chart (W813 CPS, Safe-Title, Pacing)
    var gateBars = [
      { lbl: "W813 judge_scale worst CPS", val: 44.0, cap: 20.0, unit: "44.0/20 CPS", cls: "bsd-bar-rd" },
      { lbl: "W813 jepa_fog worst CPS", val: 42.0, cap: 20.0, unit: "42.0/20 CPS", cls: "bsd-bar-rd" },
      { lbl: "W813 rag_amber worst CPS", val: 21.5, cap: 20.0, unit: "21.5/20 CPS", cls: "bsd-bar-am" },
      { lbl: "W813 Corpus Mean CPS", val: 19.66, cap: 20.0, unit: "19.66/20 CPS", cls: "bsd-bar-em" },
      { lbl: "Safe-Title 16x9 Side %", val: 5.208, cap: 6.0, unit: "5.21% vs 6% min", cls: "bsd-bar-rd" },
      { lbl: "Safe-Title Mean Margin", val: 30.39, cap: 30.39, unit: "30.39% (OK)", cls: "bsd-bar-cy" },
      { lbl: "Pacing Hook Span (max)", val: 2.0, cap: 2.0, unit: "2.0s / 2.0s OK", cls: "bsd-bar-em" },
      { lbl: "Pacing Contiguous Seams", val: 11, cap: 11, unit: "11/11 (0.0s gap)", cls: "bsd-bar-pu" }
    ];
    var svg2 = makeSvgRoot(
      "svg-bsd-h3-gates",
      W,
      H,
      "SFW H3 Caption CPS, Safe-Title and Pacing Gate Ratios",
      "Horizontal telemetry chart summarizing W813 caption CPS peaks vs 20 CPS cap, safe-title 5.208% cross-aspect side breach, and 11/11 contiguous pacing seams."
    );
    var left2 = 186;
    var plotW2 = 224;
    svg2.appendChild(svgEl("line", { x1: left2 + Math.round(plotW2 * 0.45), y1: 16, x2: left2 + Math.round(plotW2 * 0.45), y2: 260, class: "bsd-svg-ref" }));
    svg2.appendChild(svgEl("text", { x: left2 + Math.round(plotW2 * 0.45), y: 276, "text-anchor": "middle", class: "bsd-svg-sub" }, "1.0x budget/law"));
    for (var j = 0; j < gateBars.length; j += 1) {
      var gb = gateBars[j];
      var y2 = 20 + j * 30;
      var ratio = Math.min(2.2, gb.val / gb.cap);
      var bw2 = Math.max(8, Math.round((ratio / 2.2) * plotW2));
      svg2.appendChild(svgEl("text", { x: left2 - 8, y: y2 + 13, "text-anchor": "end", class: "bsd-svg-lbl" }, trunc(gb.lbl, 26)));
      svg2.appendChild(svgEl("rect", { x: left2, y: y2, width: bw2, height: 18, rx: 3, class: gb.cls }));
      svg2.appendChild(svgEl("text", { x: left2 + bw2 + 6, y: y2 + 13, class: "bsd-svg-val" }, gb.unit));
    }
    clearNode(gateSlot);
    gateSlot.appendChild(svg2);
  }

  function renderH3() {
    var cap = state.h3.maxLra;
    var lraBreaches = DATA.h3.audio_lra.rows.filter(function (r) {
      return r.lra_lu > cap;
    }).length;
    var out = document.getElementById("h3-lra-val");
    if (out) {
      out.textContent = cap.toFixed(1) + " LU \u2192 " + lraBreaches + "/16 clips over cap";
    }
    var badge = document.getElementById("h3-status-badge");
    if (badge) {
      badge.textContent = "MAX LRA " + cap.toFixed(1) + " LU: " + lraBreaches + "/16 BREACH";
    }
    var cc = DATA.h3.caption_cps;
    var aud = DATA.h3.audio_lra;
    var st = DATA.h3.safe_title;
    var tp = DATA.h3.transition_pacing;
    renderKpis("h3-kpis", [
      { label: "W813 Caption CPS", val: cc.cps_census.cps_mean.toFixed(2) + " mean", sub: cc.totals.cues + " cues | " + cc.totals.cps_over_budget + " over | 0 under-hold" },
      { label: "W814 Audio LRA", val: lraBreaches + "/16 > " + cap.toFixed(1) + " LU", sub: "max " + aud.lra.distribution.max + " LU | mean bind " + aud.margin_census.binding.mean + " dB" },
      { label: "Safe-Title Gate", val: st.totals.findings + " breach / " + st.totals.title_family + " title", sub: "caption_band_16x9 5.208% < 6.0% | 0px dx" },
      { label: "Transition Pacing", val: tp.seams.n_contiguous + "/" + tp.seams.n_pairs + " seams", sub: tp.totals.presets + " presets / " + tp.totals.shots + " shots | rc=" + tp.rc }
    ]);
    renderH3Charts(lraBreaches);
    var rows = getH3Rows();
    appendTableRows("h3-tbody", rows.map(function (r) {
      return {
        cells: [
          { text: r.gate },
          { text: r.asset, code: true },
          { text: r.m1, cls: "bsd-mono" },
          { text: r.m2, cls: "bsd-mono" },
          { text: r.verdict, cls: r.tone }
        ]
      };
    }), 5);
  }

  /* =========================================================================
     Export Handlers (Formula-Safe CSV & JSON Blob)
     ========================================================================= */
  function exportLab(labId, fmt) {
    var rows = [];
    var headers = [];
    var statusId = "w342-status";
    if (labId === "benchmark-seed-fields-lab") {
      headers = ["category", "code_or_path", "severity", "count", "detail"];
      rows = getW342Rows().map(function (r) { return [r.cat, r.key, r.sev, r.count, r.detail]; });
      statusId = "w342-status";
    } else if (labId === "eval-delta-summary-lab") {
      headers = ["tier", "metric_key", "baseline_to_candidate", "signed_pct", "detail"];
      rows = getW343Rows().map(function (r) { return [r.tier, r.key, r.pair, r.pct, r.detail]; });
      statusId = "w343-status";
    } else if (labId === "jsonld-slice-v2-lab") {
      headers = ["kind", "type_or_page", "nodes", "declared_embedded", "detail"];
      rows = getW344Rows().map(function (r) { return [r.kind, r.name, r.nodes, r.split, r.detail]; });
      statusId = "w344-status";
    } else {
      headers = ["gate", "asset_or_preset", "primary_metric", "secondary_metric", "verdict"];
      rows = getH3Rows().map(function (r) { return [r.gate, r.asset, r.m1, r.m2, r.verdict]; });
      statusId = "h3-status";
    }
    if (fmt === "csv") {
      var lines = [headers.map(csvSafeCell).join(",")];
      for (var i = 0; i < rows.length; i += 1) {
        lines.push(rows[i].map(csvSafeCell).join(","));
      }
      downloadBlob("pf62-" + labId + ".csv", "text/csv;charset=utf-8", lines.join("\n") + "\n");
      setStatus(statusId, "Exported " + rows.length + " formula-safe CSV rows.");
    } else {
      var obj = {
        schema: DATA.schema,
        feature_id: DATA.feature_id,
        lab: labId,
        count: rows.length,
        headers: headers,
        rows: rows
      };
      downloadBlob("pf62-" + labId + ".json", "application/json;charset=utf-8", JSON.stringify(obj, null, 2) + "\n");
      setStatus(statusId, "Exported " + rows.length + " JSON rows.");
    }
  }

  /* =========================================================================
     ARIA Tab Controller + Event Wiring
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.tab = tabId;
    var tabs = document.querySelectorAll('.bsd-tab[role="tab"]');
    for (var i = 0; i < tabs.length; i += 1) {
      var btn = tabs[i];
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      var panel = document.getElementById(btn.getAttribute("aria-controls"));
      if (panel) {
        panel.hidden = !isSel;
      }
      if (isSel && focusTab) {
        btn.focus();
      }
    }
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.bsd-tab[role="tab"]'));
    for (var i = 0; i < tabs.length; i += 1) {
      (function (idx, btn) {
        btn.addEventListener("click", function () {
          activateTab(btn.getAttribute("data-tab"), false);
        });
        btn.addEventListener("keydown", function (ev) {
          var next = -1;
          if (ev.key === "ArrowRight") {
            next = (idx + 1) % tabs.length;
          } else if (ev.key === "ArrowLeft") {
            next = (idx - 1 + tabs.length) % tabs.length;
          } else if (ev.key === "Home") {
            next = 0;
          } else if (ev.key === "End") {
            next = tabs.length - 1;
          }
          if (next !== -1) {
            ev.preventDefault();
            activateTab(tabs[next].getAttribute("data-tab"), true);
          }
        });
      })(i, tabs[i]);
    }
  }

  function wireFilterChips(attrName, onChange) {
    var chips = document.querySelectorAll("[" + attrName + "]");
    for (var i = 0; i < chips.length; i += 1) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var val = btn.getAttribute(attrName);
          for (var j = 0; j < chips.length; j += 1) {
            chips[j].setAttribute("aria-pressed", chips[j] === btn ? "true" : "false");
          }
          onChange(val);
        });
      })(chips[i]);
    }
  }

  function init() {
    wireTabs();

    renderCliDeck("w342-cli-deck", "benchmark-seed-fields-lab", "w342-status");
    renderCliDeck("w343-cli-deck", "eval-delta-summary-lab", "w343-status");
    renderCliDeck("w344-cli-deck", "jsonld-slice-v2-lab", "w344-status");
    renderCliDeck("h3-cli-deck", "h3-cps-lra-safe-pacing-lab", "h3-status");

    wireFilterChips("data-w342-filter", function (v) { state.w342.filter = v; renderW342(); });
    wireFilterChips("data-w343-filter", function (v) { state.w343.filter = v; renderW343(); });
    wireFilterChips("data-w344-filter", function (v) { state.w344.filter = v; renderW344(); });
    wireFilterChips("data-h3-filter", function (v) { state.h3.filter = v; renderH3(); });

    var s342 = document.getElementById("w342-search");
    if (s342) { s342.addEventListener("input", function () { state.w342.query = s342.value; renderW342(); }); }
    var sl342 = document.getElementById("w342-min-slider");
    if (sl342) { sl342.addEventListener("input", function () { state.w342.minFindings = parseInt(sl342.value, 10) || 1; renderW342(); }); }

    var s343 = document.getElementById("w343-search");
    if (s343) { s343.addEventListener("input", function () { state.w343.query = s343.value; renderW343(); }); }
    var sl343 = document.getElementById("w343-thresh-slider");
    if (sl343) { sl343.addEventListener("input", function () { state.w343.threshPct = parseInt(sl343.value, 10) || 5; renderW343(); }); }

    var s344 = document.getElementById("w344-search");
    if (s344) { s344.addEventListener("input", function () { state.w344.query = s344.value; renderW344(); }); }
    var sl344 = document.getElementById("w344-min-slider");
    if (sl344) { sl344.addEventListener("input", function () { state.w344.minNodes = parseInt(sl344.value, 10) || 1; renderW344(); }); }

    var sh3 = document.getElementById("h3-search");
    if (sh3) { sh3.addEventListener("input", function () { state.h3.query = sh3.value; renderH3(); }); }
    var slh3 = document.getElementById("h3-lra-slider");
    if (slh3) { slh3.addEventListener("input", function () { state.h3.maxLra = parseFloat(slh3.value) || 10.0; renderH3(); }); }

    var exports = document.querySelectorAll("[data-export]");
    for (var i = 0; i < exports.length; i += 1) {
      (function (btn) {
        btn.addEventListener("click", function () {
          exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
        });
      })(exports[i]);
    }

    renderW342();
    renderW343();
    renderW344();
    renderH3();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
