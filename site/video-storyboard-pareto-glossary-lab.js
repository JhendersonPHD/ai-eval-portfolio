/* video-storyboard-pareto-glossary-lab.js -- PF-53 / W111-2 zero-CDN controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.VIDEO_STORYBOARD_PARETO_GLOSSARY_DATA;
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
    activeTab: "video-chapter-validator-lab",
    vcFilter: "all",
    vcSearch: "",
    vcMinGap: 10,
    shFilter: "all",
    shSearch: "",
    shHookKb: 280,
    ppFilter: "all",
    ppSearch: "",
    ppTargetPct: 80,
    egFilter: "all",
    egSearch: "",
    egScrollPct: 45
  };

  var exportRows = {
    "video-chapter-validator-lab": [],
    "storyboard-hook-pipeline-lab": [],
    "pareto-passrate-badges-lab": [],
    "evalcard-impact-glossary-lab": []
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
    var card = el("div", "vpg-kpi");
    card.appendChild(el("span", "vpg-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "vpg-kpi-label", label));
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
      var card = el("article", "vpg-cli-card");
      var top = el("div", "vpg-cli-top");
      top.appendChild(el("span", "vpg-cli-name", cli.dir + "/" + cli.name));
      top.appendChild(el("span", "vpg-cli-size", cli.wave + " \u00b7 " + cli.lines + "L / " + cli.bytes.toLocaleString() + "B"));
      card.appendChild(top);
      card.appendChild(el("span", "vpg-cli-prov", cli.provenance));
      card.appendChild(el("p", "vpg-cli-role", cli.role));
      card.appendChild(el("pre", "vpg-cli-cmd", cli.cmd));
      var btn = el("button", "vpg-copy-btn", "Copy CLI");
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
    var td = el("td", "vpg-empty", msg);
    td.setAttribute("colspan", String(colSpan));
    tr.appendChild(td);
    tbody.appendChild(tr);
  }

  function evalChapterMarker(ch, minGap) {
    if (ch.law_base === "X1") {
      return { law: "X1", verdict: "FAIL X1", tone: "err", gap: null, detail: "Malformed timestamp string (CJK full-width colon fails closed)" };
    }
    if (ch.law_base === "B1" || ch.start_s >= ch.duration_s || ch.start_s < 0) {
      var over = (ch.start_s - ch.duration_s).toFixed(1);
      return { law: "B1", verdict: "FAIL B1", tone: "err", gap: ch.prev_s === null ? null : ch.start_s - ch.prev_s, detail: "Marker at " + ch.start_s + "s exceeds clip duration " + ch.duration_s + "s (+" + over + "s overrun)" };
    }
    if (ch.prev_s !== null) {
      var gap = ch.start_s - ch.prev_s;
      if (gap <= 0) {
        return { law: "M1", verdict: "FAIL M1", tone: "err", gap: gap, detail: "Non-monotonic duplicate start (" + ch.start_s + "s <= " + ch.prev_s + "s)" };
      }
      if (gap < minGap) {
        var shortBy = (minGap - gap).toFixed(1);
        return { law: "G1", verdict: "FAIL G1", tone: "warn", gap: gap, detail: "Gap " + gap.toFixed(1) + "s < min-gap " + minGap.toFixed(1) + "s (short " + shortBy + "s)" };
      }
      return { law: "PASS", verdict: "PASS", tone: "ok", gap: gap, detail: "Strictly monotonic +" + gap.toFixed(1) + "s gap (>= " + minGap.toFixed(1) + "s floor)" };
    }
    return { law: "PASS", verdict: "PASS", tone: "ok", gap: 0, detail: "Opening marker at 0.0s (A1 clean)" };
  }

  /* =========================================================================
     VIEW 01: Video-Asset Validator, Overview-Video Spec & Chapter Laws
     ========================================================================= */
  function renderView01() {
    var vc = DATA.video_chapters;
    var minGap = state.vcMinGap;
    var evals = vc.chapter_markers.map(function (ch) {
      return evalChapterMarker(ch, minGap);
    });
    var passChapters = evals.filter(function (e) {
      return e.law === "PASS";
    }).length;
    var flagChapters = evals.length - passChapters;

    var gapEl = document.getElementById("vc-min-gap-val");
    if (gapEl) {
      gapEl.textContent = minGap.toFixed(1) + "s";
    }
    var badge = document.getElementById("vc-status-badge");
    if (badge) {
      badge.textContent = "G1 MIN-GAP: " + minGap + "s (" + passChapters + " PASS / " + flagChapters + " FLAG)";
      badge.className = "vpg-badge " + (flagChapters <= 3 ? "vpg-badge--ok" : "vpg-badge--warn");
    }

    var kpis = document.getElementById("vc-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("42 / 42 OK", "Live <video> assets on disk (0 broken)", "vpg-kpi-val--ok"));
    kpis.appendChild(makeKpi("24 Manifest", "23 30s specs + 1 H3 hook (21.55 MB)", "vpg-kpi-val--cy"));
    kpis.appendChild(makeKpi(passChapters + " / " + evals.length + " Pass", "Chapter markers @ G1 >= " + minGap + "s", flagChapters <= 3 ? "vpg-kpi-val--ok" : "vpg-kpi-val--am"));
    kpis.appendChild(makeKpi("136p / 0 Err", "Live OG/Twitter meta + 1200x630 PNG", "vpg-kpi-val--pu"));

    // SVG 1: Live Top-12 Manifest Video Assets
    var slot1 = document.getElementById("vc-manifest-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-vpg-video-manifest-bytes",
      "Live manifest video MP4 byte sizes across top portfolio recordings",
      "Horizontal bar chart of the 12 largest live MP4 recordings registered in site/media/videos/manifest.json, verifying all 42/42 <video> assets exist on disk with zero broken or stale entries."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W350 Live Manifest MP4 Weight (Top 12 of 24 Entries, 0 Broken / 0 Stale)"));

    var pL = 166;
    var pR = 96;
    var pW = w1 - pL - pR;
    var topY = 28;
    var rH = 23;
    var maxKb = 1000;

    vc.manifest_videos.forEach(function (v, idx) {
      var y = topY + idx * rH;
      var kb = v.mp4_bytes / 1024;
      var clamped = Math.min(kb, maxKb);
      var bw = Math.max(8, (clamped / maxKb) * pW);
      var isH3 = v.duration_s < 20;
      var col = isH3 ? COLORS.pu : (kb > 850 ? COLORS.cy : COLORS.em);
      svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(v.short, 23)));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: pW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 3, width: bw, height: 13, fill: col, rx: 3 }));
      var sizeStr = kb >= 1024 ? (kb / 1024).toFixed(2) + "M" : kb.toFixed(0) + "K";
      svg1.appendChild(svgEl("text", { x: pL + pW + 6, y: y + 13, fill: col, "font-size": 8.9, "font-weight": "700", "font-family": "monospace" }, sizeStr + " \u00b7 " + v.duration_s + "s"));
    });
    svg1.appendChild(svgEl("text", { x: 14, y: h1 - 8, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "Scale capped 1,000 KiB (H3 12.25s hook = 4.58 MiB) | 40 in-manifest + 2 exempt = 42/42 OK"));
    slot1.appendChild(svg1);

    // SVG 2: Chapter-Timestamp Law Checker (W183)
    var slot2 = document.getElementById("vc-chapters-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-vpg-chapter-timestamp-laws",
      "Chapter timestamp marker gaps and W183 law checks",
      "Horizontal bar chart plotting inter-marker timestamp gaps for 10 synthetic chapter-timestamp-laws/v1 markers against the interactive G1 minimum gap floor of " + minGap + " seconds, flagging G1 shortfalls alongside B1, M1, and X1 fail-closed violations."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W183 Chapter-Timestamp Laws (X1/M1/G1/B1 vs --min-gap-s " + minGap + "s)"));

    var cL = 176;
    var cR = 96;
    var cW = w2 - cL - cR;
    var maxGap = 20;
    var gateX = cL + (Math.min(minGap, maxGap) / maxGap) * cW;
    svg2.appendChild(svgEl("line", { x1: gateX, y1: 26, x2: gateX, y2: 298, stroke: COLORS.pu, "stroke-width": 1.8, "stroke-dasharray": "4 3" }));

    vc.chapter_markers.forEach(function (ch, idx) {
      var ev = evals[idx];
      var y = 30 + idx * 26;
      var gapVal = ev.gap === null ? 0 : Math.max(0, Math.min(ev.gap, maxGap));
      var bw = ev.law === "PASS" && ev.gap === 0 ? 18 : Math.max(6, (gapVal / maxGap) * cW);
      var col = ev.tone === "ok" ? COLORS.em : (ev.tone === "warn" ? COLORS.am : COLORS.rd);
      svg2.appendChild(svgEl("text", { x: cL - 6, y: y + 14, fill: COLORS.fg2, "font-size": 8.9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(ch.id + " " + ch.title, 25)));
      svg2.appendChild(svgEl("rect", { x: cL, y: y + 4, width: cW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: cL, y: y + 4, width: bw, height: 13, fill: col, rx: 3 }));
      var lbl = ev.gap !== null && ev.law !== "X1" && ev.law !== "B1" && ev.law !== "M1"
        ? (ev.gap === 0 ? "0.0s OK" : ev.gap.toFixed(1) + "s " + ev.law)
        : ev.verdict;
      svg2.appendChild(svgEl("text", { x: cL + cW + 6, y: y + 14, fill: col, "font-size": 8.9, "font-weight": "700", "font-family": "monospace" }, lbl));
    });
    svg2.appendChild(svgEl("text", { x: gateX, y: h2 - 8, fill: COLORS.pu, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "G1 min-gap " + minGap + "s"));
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("vc-tbody");
    clearNode(tbody);
    var rows = [];

    vc.manifest_videos.forEach(function (v) {
      if (state.vcFilter !== "all" && state.vcFilter !== "videos") {
        return;
      }
      if (!matchesQuery([v.slug, v.short, String(v.duration_s)], state.vcSearch)) {
        return;
      }
      var kb = (v.mp4_bytes / 1024).toFixed(1);
      var pkb = (v.poster_bytes / 1024).toFixed(1);
      var detail = "1280x720 H.264 +faststart (" + v.scenes + " scene specs); WebP poster " + pkb + " KiB verified on disk & manifest";
      rows.push({
        provenance: v.provenance,
        item: v.slug,
        metric: kb + " KiB MP4 / " + v.duration_s + "s",
        verdict: "ON DISK OK",
        detail: detail
      });
      appendTableRow(tbody, [
        { text: v.provenance },
        { text: v.slug, code: true },
        { text: kb + " KiB / " + v.duration_s + "s", cls: "vpg-mono" },
        { text: "ON DISK OK", cls: "vpg-tone-ok" },
        { text: detail }
      ]);
    });

    vc.chapter_markers.forEach(function (ch, idx) {
      if (state.vcFilter !== "all" && state.vcFilter !== "chapters") {
        return;
      }
      var ev = evals[idx];
      if (!matchesQuery([ch.id, ch.clip, ch.title, ev.law, ev.detail], state.vcSearch)) {
        return;
      }
      var toneCls = ev.tone === "ok" ? "vpg-tone-ok" : (ev.tone === "warn" ? "vpg-tone-warn" : "vpg-tone-err");
      var metricStr = ch.start_s >= 0 ? "t=" + ch.start_s + "s (dur=" + ch.duration_s + "s)" : "unparseable start_s";
      rows.push({
        provenance: ch.provenance,
        item: ch.id + " " + ch.title,
        metric: metricStr,
        verdict: ev.verdict,
        detail: ch.clip + " — " + ev.detail
      });
      appendTableRow(tbody, [
        { text: ch.provenance },
        { text: ch.id + ": " + ch.title, code: true },
        { text: metricStr, cls: "vpg-mono" },
        { text: ev.verdict, cls: toneCls },
        { text: ch.clip + " — " + ev.detail }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No manifest videos or chapter markers match the current filter.");
    }
    exportRows["video-chapter-validator-lab"] = rows;
  }

  /* =========================================================================
     VIEW 02: Storyboard, Hook-Clip Parity & Pipeline Architecture Diagrammer
     ========================================================================= */
  function renderView02() {
    var sh = DATA.storyboard_hooks_pipeline;
    var capBytes = state.shHookKb * 1024;
    var overHooks = sh.hooks.filter(function (h) {
      return h.mp4_bytes > capBytes;
    }).length;
    var passHooks = sh.hooks.length - overHooks;

    var capEl = document.getElementById("sh-hook-kb-val");
    if (capEl) {
      capEl.textContent = state.shHookKb + " KiB";
    }
    var badge = document.getElementById("sh-status-badge");
    if (badge) {
      badge.textContent = "HOOK CAP: " + state.shHookKb + " KiB (" + passHooks + " PASS / " + overHooks + " OVER)";
      badge.className = "vpg-badge " + (overHooks === 0 ? "vpg-badge--ok" : "vpg-badge--warn");
    }

    var totalWords = sh.storyboards.reduce(function (a, b) {
      return a + b.words;
    }, 0);
    var wps = (totalWords / 30).toFixed(2);

    var kpis = document.getElementById("sh-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(passHooks + " / 8 Pass", "12s hooks <= " + state.shHookKb + " KiB budget", overHooks === 0 ? "vpg-kpi-val--ok" : "vpg-kpi-val--am"));
    kpis.appendChild(makeKpi("17 Embeds / 0 Err", "H1-H3 parity across 9 embedded slugs", "vpg-kpi-val--ok"));
    kpis.appendChild(makeKpi("10 Storyboards", "30s pacing: " + totalWords + "w (" + wps + " wps <= 2.5)", "vpg-kpi-val--cy"));
    kpis.appendChild(makeKpi("5 Stages / 4 Arrows", "W274 Ingest->Report (294ms E2E)", "vpg-kpi-val--pu"));

    // SVG 3: Live 12s Hook-Clip Byte Parity (W230)
    var slot1 = document.getElementById("sh-hooks-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-vpg-hook-clip-parity",
      "Live 12-second social-hook clip byte sizes against budget ceiling",
      "Horizontal bar chart auditing all 8 live 12-second 1280x720 hook MP4 clips from site/media/hooks/hooks.json against the interactive " + state.shHookKb + " KiB budget ceiling, with embed counts and zero H1-H3 findings."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W230 Live 12s Hook Clips (8/8 H1-H3 Clean vs " + state.shHookKb + " KiB Cap)"));

    var pL = 156;
    var pR = 112;
    var pW = w1 - pL - pR;
    var maxKb = 320;
    var tickX = pL + (Math.min(state.shHookKb, maxKb) / maxKb) * pW;
    svg1.appendChild(svgEl("line", { x1: tickX, y1: 28, x2: tickX, y2: 274, stroke: COLORS.pu, "stroke-width": 1.8, "stroke-dasharray": "4 3" }));

    sh.hooks.forEach(function (h, idx) {
      var y = 34 + idx * 29;
      var kb = h.mp4_bytes / 1024;
      var over = h.mp4_bytes > capBytes;
      var bw = Math.max(8, (Math.min(kb, maxKb) / maxKb) * pW);
      var col = over ? COLORS.am : COLORS.em;
      svg1.appendChild(svgEl("text", { x: pL - 6, y: y + 14, fill: over ? COLORS.am : COLORS.fg2, "font-size": 9.1, "text-anchor": "end", "font-family": "monospace" }, shortLabel(h.short, 21)));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 4, width: pW, height: 14, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("rect", { x: pL, y: y + 4, width: bw, height: 14, fill: col, rx: 3 }));
      svg1.appendChild(svgEl("text", { x: pL + pW + 6, y: y + 14, fill: col, "font-size": 8.9, "font-weight": "700", "font-family": "monospace" }, kb.toFixed(0) + "K \u00b7 " + h.embeds + "x " + (over ? "OVER" : "PASS")));
    });
    svg1.appendChild(svgEl("text", { x: tickX, y: 294, fill: COLORS.pu, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "budget " + state.shHookKb + " KiB"));
    svg1.appendChild(svgEl("text", { x: 14, y: h1 - 10, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "All 8 hooks verified: 12.0s exact, 1280x720, preload=none, own WebP poster (26-47 KiB)."));
    slot1.appendChild(svg1);

    // SVG 4: W274 5-Stage Pipeline Architecture + W279 30s Storyboard Beats
    var slot2 = document.getElementById("sh-pipeline-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-vpg-pipeline-and-storyboard",
      "Five-stage evaluation pipeline architecture and 30-second storyboard beat pacing",
      "Two-band graphic displaying the W274 five-stage Ingest to Eval to Judge to Gate to Report architecture with four directional arrows in the upper band and four monotonic W279 30-second storyboard narration beats in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 20, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace" }, "A. pipeline_architecture_svg.py (W274 L1-L8: 5 Stages, 4 Arrows)"));

    var boxW = 88;
    var boxH = 66;
    var gap = 22;
    var startX = 16;
    var boxY = 38;
    sh.pipeline_stages.forEach(function (st, idx) {
      var x = startX + idx * (boxW + gap);
      var accent = st.color === "em" ? COLORS.em : (st.color === "am" ? COLORS.am : (st.color === "pu" ? COLORS.pu : COLORS.cy));
      var g = svgEl("g", {});
      g.appendChild(svgEl("title", {}, st.label + " \u2014 " + st.note));
      g.appendChild(svgEl("rect", { x: x, y: boxY, width: boxW, height: boxH, rx: 8, fill: COLORS.panel, stroke: accent, "stroke-width": 1.6 }));
      g.appendChild(svgEl("text", { x: x + boxW / 2, y: boxY + 24, fill: COLORS.fg, "font-size": 10.5, "font-weight": "700", "text-anchor": "middle", "font-family": "sans-serif" }, st.label));
      g.appendChild(svgEl("text", { x: x + boxW / 2, y: boxY + 41, fill: accent, "font-size": 9, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, st.latency_ms + " ms"));
      g.appendChild(svgEl("text", { x: x + boxW / 2, y: boxY + 56, fill: COLORS.fg3, "font-size": 8, "text-anchor": "middle", "font-family": "monospace" }, "S" + (idx + 1)));
      svg2.appendChild(g);
      if (idx < sh.pipeline_stages.length - 1) {
        var x1 = x + boxW;
        var x2 = x + boxW + gap - 6;
        var cy = boxY + boxH / 2;
        svg2.appendChild(svgEl("line", { x1: x1, y1: cy, x2: x2, y2: cy, stroke: COLORS.fg2, "stroke-width": 1.8 }));
        svg2.appendChild(svgEl("polygon", { points: x2 + "," + (cy - 5) + " " + (x2 + 7) + "," + cy + " " + x2 + "," + (cy + 5), fill: COLORS.fg2 }));
      }
    });
    svg2.appendChild(svgEl("text", { x: 14, y: 124, fill: COLORS.fg3, "font-size": 8.8, "font-family": "monospace" }, "L2 integer coords | L3 n-1=4 arrows | L4 per-stage <title> | L5 final stage = emerald"));

    svg2.appendChild(svgEl("line", { x1: 14, y1: 142, x2: 546, y2: 142, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 162, fill: COLORS.fg2, "font-size": 10.2, "font-family": "monospace" }, "B. storyboard_html.py 30.0s Beat Timeline (W279 ~150 WPM / <= 2.5 wps)"));

    var sbCols = [COLORS.rd, COLORS.cy, COLORS.em, COLORS.pu];
    var barX = 14;
    var barW = 532;
    sh.storyboards.forEach(function (sb, idx) {
      var segX = barX + (sb.t_start / 30) * barW;
      var segW = ((sb.t_end - sb.t_start) / 30) * barW;
      svg2.appendChild(svgEl("rect", { x: segX, y: 176, width: Math.max(8, segW - 2), height: 34, fill: sbCols[idx], rx: 4, opacity: 0.88 }));
      svg2.appendChild(svgEl("text", { x: segX + segW / 2, y: 191, fill: COLORS.bg, "font-size": 9, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, sb.id + " (" + (sb.t_end - sb.t_start).toFixed(1) + "s)"));
      svg2.appendChild(svgEl("text", { x: segX + segW / 2, y: 204, fill: COLORS.bg, "font-size": 8.3, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, sb.words + " words"));
    });

    sh.storyboards.forEach(function (sb, idx) {
      var y = 228 + idx * 23;
      var pace = (sb.words / (sb.t_end - sb.t_start)).toFixed(2);
      svg2.appendChild(svgEl("text", { x: 14, y: y + 10, fill: sbCols[idx], "font-size": 9, "font-weight": "700", "font-family": "monospace" }, sb.id + " [" + sb.t_start.toFixed(1) + "-" + sb.t_end.toFixed(1) + "s]"));
      svg2.appendChild(svgEl("text", { x: 132, y: y + 10, fill: COLORS.fg2, "font-size": 9, "font-family": "sans-serif" }, shortLabel(sb.shot + " — " + sb.on_screen, 46)));
      svg2.appendChild(svgEl("text", { x: 546, y: y + 10, fill: COLORS.em, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, pace + " wps OK"));
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("sh-tbody");
    clearNode(tbody);
    var rows = [];

    sh.hooks.forEach(function (h) {
      if (state.shFilter !== "all" && state.shFilter !== "hooks") {
        return;
      }
      if (!matchesQuery([h.slug, h.short, h.deep_dive], state.shSearch)) {
        return;
      }
      var kb = (h.mp4_bytes / 1024).toFixed(1);
      var pkb = (h.poster_bytes / 1024).toFixed(1);
      var over = h.mp4_bytes > capBytes;
      var verdict = over ? "OVER CAP" : "PASS H1-H3";
      var detail = "12.0s 1280x720, poster " + pkb + " KiB, embedded on " + h.embeds + " page(s) -> " + h.deep_dive;
      rows.push({
        provenance: h.provenance,
        item: h.slug,
        metric: kb + " KiB MP4 / " + h.embeds + " embeds",
        verdict: verdict,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: h.provenance },
        { text: h.slug, code: true },
        { text: kb + " KiB / " + h.embeds + "x", cls: "vpg-mono" },
        { text: verdict, cls: over ? "vpg-tone-warn" : "vpg-tone-ok" },
        { text: detail }
      ]);
    });

    sh.storyboards.forEach(function (sb) {
      if (state.shFilter !== "all" && state.shFilter !== "storyboard") {
        return;
      }
      if (!matchesQuery([sb.id, sb.shot, sb.on_screen, sb.caption], state.shSearch)) {
        return;
      }
      var dur = (sb.t_end - sb.t_start).toFixed(1);
      var pace = (sb.words / (sb.t_end - sb.t_start)).toFixed(2);
      rows.push({
        provenance: sb.provenance,
        item: sb.id + " " + sb.shot,
        metric: sb.t_start + "-" + sb.t_end + "s (" + dur + "s, " + pace + " wps)",
        verdict: "MONOTONIC OK",
        detail: sb.on_screen + " | \"" + sb.caption + "\""
      });
      appendTableRow(tbody, [
        { text: sb.provenance },
        { text: sb.id + ": " + sb.shot, code: true },
        { text: dur + "s / " + pace + " wps", cls: "vpg-mono" },
        { text: "MONOTONIC OK", cls: "vpg-tone-info" },
        { text: sb.on_screen + " — \"" + sb.caption + "\"" }
      ]);
    });

    sh.pipeline_stages.forEach(function (st) {
      if (state.shFilter !== "all" && state.shFilter !== "pipeline") {
        return;
      }
      if (!matchesQuery([st.id, st.label, st.note], state.shSearch)) {
        return;
      }
      rows.push({
        provenance: st.provenance,
        item: "Stage: " + st.label,
        metric: st.latency_ms + " ms",
        verdict: "L1-L8 OK",
        detail: st.note
      });
      appendTableRow(tbody, [
        { text: st.provenance },
        { text: st.id + " (" + st.label + ")", code: true },
        { text: st.latency_ms + " ms", cls: "vpg-mono" },
        { text: "L1-L8 OK", cls: "vpg-tone-ok" },
        { text: st.note }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No hooks, storyboard beats, or pipeline stages match the current filter.");
    }
    exportRows["storyboard-hook-pipeline-lab"] = rows;
  }

  /* =========================================================================
     VIEW 03: Pareto Frontier, Pass-Rate Bars & Metric-Strip/Badge Telemetry
     ========================================================================= */
  function renderView03() {
    var pp = DATA.pareto_passrate_badges;
    var targetPct = state.ppTargetPct;
    var targetFrac = targetPct / 100;

    var goodSuites = pp.pass_rate_suites.filter(function (s) {
      return s.pass_rate >= targetFrac;
    }).length;
    var frontierMeets = pp.pareto_models.filter(function (m) {
      return m.frontier && m.accuracy_pct >= targetPct;
    }).length;

    var valEl = document.getElementById("pp-target-pct-val");
    if (valEl) {
      valEl.textContent = "\u2265 " + targetPct + "%";
    }
    var badge = document.getElementById("pp-status-badge");
    if (badge) {
      badge.textContent = "TARGET GATE: " + targetPct + "% (" + goodSuites + " / " + pp.pass_rate_suites.length + " GOOD)";
      badge.className = "vpg-badge " + (goodSuites >= 5 ? "vpg-badge--ok" : "vpg-badge--warn");
    }

    var kpis = document.getElementById("pp-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("4 / 8 Frontier", frontierMeets + " frontier models >= " + targetPct + "% acc", "vpg-kpi-val--ok"));
    kpis.appendChild(makeKpi(goodSuites + " / 8 GOOD", "Suites meeting --target " + targetPct + "%", goodSuites >= 5 ? "vpg-kpi-val--ok" : "vpg-kpi-val--am"));
    kpis.appendChild(makeKpi("$0.08/Mtok", "Cheapest frontier: Local-MoE-Q4 (84.5%)", "vpg-kpi-val--cy"));
    kpis.appendChild(makeKpi("10.6:1..16.5:1", "5 Obsidian 44px badges (>= 4.5:1 AA)", "vpg-kpi-val--pu"));

    // SVG 5: Pareto Frontier Scatter (W301)
    var slot1 = document.getElementById("pp-pareto-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-vpg-pareto-frontier",
      "Eval cost versus accuracy Pareto frontier chart",
      "Scatter plot mirroring pareto_svg.py across 8 synthetic models showing 4 non-dominated frontier points connected in emerald, 4 dominated points in muted slate, and the interactive " + targetPct + "% accuracy gate."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "W301 Pareto Frontier: Cost ($/Mtok) vs Accuracy (%) | Gate >= " + targetPct + "%"));

    var ml = 56;
    var mr = 24;
    var mt = 32;
    var mb = 44;
    var pw = w1 - ml - mr;
    var ph = h1 - mt - mb;
    var maxCost = 10.5;
    var minAcc = 70;
    var maxAcc = 100;

    function xPos(cost) {
      return ml + (cost / maxCost) * pw;
    }
    function yPos(acc) {
      return mt + ((maxAcc - acc) / (maxAcc - minAcc)) * ph;
    }

    // 5x5 grid ticks
    [0, 2.5, 5.0, 7.5, 10.0].forEach(function (c) {
      var gx = xPos(c);
      svg1.appendChild(svgEl("line", { x1: gx, y1: mt, x2: gx, y2: mt + ph, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: gx, y: mt + ph + 15, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "middle", "font-family": "monospace" }, "$" + c.toFixed(1)));
    });
    [70, 77.5, 85, 92.5, 100].forEach(function (a) {
      var gy = yPos(a);
      svg1.appendChild(svgEl("line", { x1: ml, y1: gy, x2: ml + pw, y2: gy, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: ml - 6, y: gy + 3, fill: COLORS.fg3, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, a + "%"));
    });

    // Interactive accuracy target line
    if (targetPct >= minAcc && targetPct <= maxAcc) {
      var ty = yPos(targetPct);
      svg1.appendChild(svgEl("line", { x1: ml, y1: ty, x2: ml + pw, y2: ty, stroke: COLORS.pu, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));
      svg1.appendChild(svgEl("text", { x: ml + pw - 4, y: ty - 5, fill: COLORS.pu, "font-size": 8.8, "text-anchor": "end", "font-family": "monospace" }, "target " + targetPct + "%"));
    }

    // Frontier polyline
    var frontierPts = pp.pareto_models.filter(function (m) {
      return m.frontier;
    }).sort(function (a, b) {
      return a.cost_usd_per_mtok - b.cost_usd_per_mtok;
    });
    var polyPoints = frontierPts.map(function (m) {
      return xPos(m.cost_usd_per_mtok).toFixed(1) + "," + yPos(m.accuracy_pct).toFixed(1);
    }).join(" ");
    svg1.appendChild(svgEl("polyline", { points: polyPoints, fill: "none", stroke: COLORS.em, "stroke-width": 2.2 }));

    pp.pareto_models.forEach(function (m) {
      var cx = xPos(m.cost_usd_per_mtok);
      var cy = yPos(m.accuracy_pct);
      var col = m.frontier ? (m.accuracy_pct >= targetPct ? COLORS.em : COLORS.am) : COLORS.fg3;
      var g = svgEl("g", {});
      g.appendChild(svgEl("title", {}, m.model + ": $" + m.cost_usd_per_mtok + "/Mtok, " + m.accuracy_pct + "% acc"));
      g.appendChild(svgEl("circle", { cx: cx, cy: cy, r: m.frontier ? 6 : 4.5, fill: col, stroke: COLORS.bg, "stroke-width": 1.4 }));
      var lblX = cx > ml + pw - 110 ? cx - 9 : cx + 9;
      var anchor = cx > ml + pw - 110 ? "end" : "start";
      g.appendChild(svgEl("text", { x: lblX, y: cy + (m.frontier ? -8 : 13), fill: m.frontier ? COLORS.fg : COLORS.fg3, "font-size": 8.5, "text-anchor": anchor, "font-family": "monospace" }, shortLabel(m.model, 18)));
      svg1.appendChild(g);
    });
    svg1.appendChild(svgEl("text", { x: ml + pw / 2, y: h1 - 8, fill: COLORS.fg2, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "cost (USD / 1M tokens) — emerald = non-dominated frontier"));
    slot1.appendChild(svg1);

    // SVG 6: Pass-Rate Bars (W304) + 44px Metric Badges (W269)
    var slot2 = document.getElementById("pp-bars-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-vpg-passrate-and-badges",
      "Horizontal pass-rate bars against target gate and WCAG AA metric badges",
      "Two-band chart displaying 8 input-ordered pass_rate_bars.py suites against the interactive " + targetPct + "% target threshold in the upper band and 5 crisp 44px metrics_badge_svg.py WCAG AA badges in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "A. pass_rate_bars.py (W304 Input Order vs --target " + targetPct + "%)"));

    var bL = 178;
    var bR = 88;
    var bW = w2 - bL - bR;
    var tX = bL + targetFrac * bW;
    svg2.appendChild(svgEl("line", { x1: tX, y1: 26, x2: tX, y2: 214, stroke: COLORS.pu, "stroke-width": 1.6, "stroke-dasharray": "4 3" }));

    pp.pass_rate_suites.forEach(function (s, idx) {
      var y = 28 + idx * 23;
      var pct = s.pass_rate * 100;
      var ok = s.pass_rate >= targetFrac;
      var bw = Math.max(8, s.pass_rate * bW);
      var col = ok ? COLORS.em : COLORS.cy;
      svg2.appendChild(svgEl("text", { x: bL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 8.9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(s.name, 25)));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bW, height: 13, fill: COLORS.panel2, rx: 3 }));
      svg2.appendChild(svgEl("rect", { x: bL, y: y + 3, width: bw, height: 13, fill: col, rx: 3 }));
      svg2.appendChild(svgEl("text", { x: bL + bW + 6, y: y + 13, fill: col, "font-size": 8.9, "font-weight": "700", "font-family": "monospace" }, pct.toFixed(1) + "% " + (ok ? "GOOD" : "ACC")));
    });

    svg2.appendChild(svgEl("line", { x1: 14, y1: 226, x2: 546, y2: 226, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 244, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "B. metrics_badge_svg.py (W269 44px crispEdges, WCAG AA >= 4.5:1)"));

    var badgeW = 100;
    var badgeGap = 8;
    pp.metric_badges.forEach(function (bd, i) {
      var x = 14 + i * (badgeW + badgeGap);
      var col = bd.variant === "ok" ? COLORS.em : (bd.variant === "accent" ? COLORS.cy : (bd.variant === "warn" ? COLORS.am : COLORS.fg));
      var g = svgEl("g", {});
      g.appendChild(svgEl("title", {}, bd.label + ": " + bd.value + " \u2014 " + bd.note));
      g.appendChild(svgEl("rect", { x: x, y: 256, width: badgeW, height: 44, rx: 6, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1.2, "shape-rendering": "crispEdges" }));
      g.appendChild(svgEl("text", { x: x + badgeW / 2, y: 272, fill: COLORS.fg2, "font-size": 8.2, "text-anchor": "middle", "font-family": "sans-serif" }, bd.label));
      g.appendChild(svgEl("text", { x: x + badgeW / 2, y: 290, fill: col, "font-size": 9.8, "font-weight": "700", "text-anchor": "middle", "font-family": "monospace" }, bd.value));
      svg2.appendChild(g);
    });
    svg2.appendChild(svgEl("text", { x: 14, y: h2 - 8, fill: COLORS.fg3, "font-size": 8.6, "font-family": "monospace" }, "Panel #0e131c contrast: ok 11.4:1 | accent 10.9:1 | warn 10.6:1 | neutral 16.5:1 (all AA PASS)"));
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("pp-tbody");
    clearNode(tbody);
    var rows = [];

    pp.pareto_models.forEach(function (m) {
      if (state.ppFilter !== "all" && state.ppFilter !== "pareto") {
        return;
      }
      if (!matchesQuery([m.model, m.frontier ? "frontier" : "dominated"], state.ppSearch)) {
        return;
      }
      var verdict = m.frontier ? (m.accuracy_pct >= targetPct ? "FRONTIER PASS" : "FRONTIER <GATE") : "DOMINATED";
      var tone = m.frontier ? (m.accuracy_pct >= targetPct ? "vpg-tone-ok" : "vpg-tone-warn") : "vpg-tone-info";
      var detail = m.frontier
        ? "Non-dominated on cost-vs-accuracy Pareto envelope"
        : "Dominated by lower-cost & higher-accuracy frontier member";
      rows.push({
        provenance: m.provenance,
        item: m.model,
        metric: "$" + m.cost_usd_per_mtok.toFixed(2) + "/Mtok | " + m.accuracy_pct.toFixed(1) + "%",
        verdict: verdict,
        detail: detail
      });
      appendTableRow(tbody, [
        { text: m.provenance },
        { text: m.model, code: true },
        { text: "$" + m.cost_usd_per_mtok.toFixed(2) + " / " + m.accuracy_pct.toFixed(1) + "%", cls: "vpg-mono" },
        { text: verdict, cls: tone },
        { text: detail }
      ]);
    });

    pp.pass_rate_suites.forEach(function (s) {
      if (state.ppFilter !== "all" && state.ppFilter !== "passrate") {
        return;
      }
      if (!matchesQuery([s.name, s.provenance], state.ppSearch)) {
        return;
      }
      var pct = (s.pass_rate * 100).toFixed(1) + "%";
      var ok = s.pass_rate >= targetFrac;
      var verdict = ok ? "GOOD (>= " + targetPct + "%)" : "ACCENT (< " + targetPct + "%)";
      rows.push({
        provenance: s.provenance,
        item: s.name,
        metric: pct + " (n=" + s.n + ")",
        verdict: verdict,
        detail: "Input-order bar rendered by pass_rate_bars.py against dashed --target " + targetPct + "%"
      });
      appendTableRow(tbody, [
        { text: s.provenance },
        { text: s.name, code: true },
        { text: pct + " (n=" + s.n + ")", cls: "vpg-mono" },
        { text: ok ? "GOOD" : "ACCENT", cls: ok ? "vpg-tone-ok" : "vpg-tone-info" },
        { text: "Evaluated against --target " + targetPct + "% gate" }
      ]);
    });

    pp.metric_badges.forEach(function (bd) {
      if (state.ppFilter !== "all" && state.ppFilter !== "badges") {
        return;
      }
      if (!matchesQuery([bd.label, bd.value, bd.variant, bd.note], state.ppSearch)) {
        return;
      }
      rows.push({
        provenance: bd.provenance,
        item: bd.label + ": " + bd.value,
        metric: bd.contrast_aa.toFixed(1) + ":1 AA (" + bd.variant + ")",
        verdict: "WCAG AA PASS",
        detail: bd.note
      });
      appendTableRow(tbody, [
        { text: bd.provenance },
        { text: bd.label + " (" + bd.value + ")", code: true },
        { text: bd.contrast_aa.toFixed(1) + ":1 (" + bd.variant + ")", cls: "vpg-mono" },
        { text: "WCAG AA PASS", cls: "vpg-tone-ok" },
        { text: bd.note }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No Pareto models, pass-rate suites, or metric badges match the current filter.");
    }
    exportRows["pareto-passrate-badges-lab"] = rows;
  }

  /* =========================================================================
     VIEW 04: Eval Card, Impact Tile, One-Pager, Reading-Progress & Glossary
     ========================================================================= */
  function readingPercent(st, sh, ch) {
    var denom = sh - ch;
    if (denom <= 0) {
      return 100.0;
    }
    var pct = (st / denom) * 100;
    if (pct < 0) {
      pct = 0;
    }
    if (pct > 100) {
      pct = 100;
    }
    return Math.round(pct * 10) / 10;
  }

  function renderView04() {
    var eg = DATA.evalcard_impact_glossary;
    var spec = eg.reading_progress_spec;
    var denom = spec.scroll_height_px - spec.client_height_px;
    var scrollTop = Math.round((state.egScrollPct / 100) * denom);
    var pct = readingPercent(scrollTop, spec.scroll_height_px, spec.client_height_px);

    var valEl = document.getElementById("eg-scroll-pct-val");
    if (valEl) {
      valEl.textContent = pct.toFixed(1) + "%";
    }
    var badge = document.getElementById("eg-status-badge");
    if (badge) {
      badge.textContent = "SCROLL: " + pct.toFixed(1) + "% (" + scrollTop.toLocaleString() + " / " + denom.toLocaleString() + " PX)";
    }

    var kpis = document.getElementById("eg-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi("4 Eval Cards", "Pinned SHA-256 + [lo, hi] CI pair law", "vpg-kpi-val--cy"));
    kpis.appendChild(makeKpi("4 Impact Tiles", "100% directional wins (8x ctx, -86.9% TTFA)", "vpg-kpi-val--ok"));
    kpis.appendChild(makeKpi(pct.toFixed(1) + "% Read", "W61 readingPercent() · 5.38:1 WCAG 1.4.11", "vpg-kpi-val--pu"));
    kpis.appendChild(makeKpi("9 Live Terms", "notes/plain-english-glossary.json (0 dups)", "vpg-kpi-val--ok"));

    // SVG 7: Eval Card Scores + CIs & Reading-Progress Bar (W302 + W61)
    var slot1 = document.getElementById("eg-evalcard-svg");
    clearNode(slot1);
    var w1 = 560;
    var h1 = 330;
    var svg1 = makeSvgRoot(
      w1,
      h1,
      "svg-vpg-evalcard-and-progress",
      "Eval card benchmark scores with confidence intervals and reading progress bar",
      "Two-band chart showing 4 eval_card_md.py benchmark tasks with 95% confidence interval whiskers in the upper band and the W61 reading_progress_component.py live progress bar at " + pct.toFixed(1) + "% with WCAG 1.4.11 contrast telemetry in the lower band."
    );
    svg1.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "A. eval_card_md.py (W302 Benchmark Scores + [ci_low, ci_high] Pair Law)"));

    var cL = 190;
    var cR = 104;
    var cW = w1 - cL - cR;
    eg.eval_cards.forEach(function (ec, idx) {
      var y = 34 + idx * 34;
      var sx = cL + (ec.score / 100) * cW;
      var lx = cL + (ec.ci_low / 100) * cW;
      var hx = cL + (ec.ci_high / 100) * cW;
      svg1.appendChild(svgEl("text", { x: cL - 6, y: y + 13, fill: COLORS.fg2, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, shortLabel(ec.task, 27)));
      svg1.appendChild(svgEl("rect", { x: cL, y: y + 4, width: cW, height: 12, fill: COLORS.panel2, rx: 3 }));
      svg1.appendChild(svgEl("line", { x1: lx, y1: y + 10, x2: hx, y2: y + 10, stroke: COLORS.cy, "stroke-width": 2.4 }));
      svg1.appendChild(svgEl("line", { x1: lx, y1: y + 5, x2: lx, y2: y + 15, stroke: COLORS.cy, "stroke-width": 1.6 }));
      svg1.appendChild(svgEl("line", { x1: hx, y1: y + 5, x2: hx, y2: y + 15, stroke: COLORS.cy, "stroke-width": 1.6 }));
      svg1.appendChild(svgEl("circle", { cx: sx, cy: y + 10, r: 4.5, fill: COLORS.em }));
      svg1.appendChild(svgEl("text", { x: cL + cW + 6, y: y + 13, fill: COLORS.em, "font-size": 8.9, "font-weight": "700", "font-family": "monospace" }, ec.score.toFixed(1) + "% [" + ec.ci_low.toFixed(0) + "," + ec.ci_high.toFixed(0) + "]"));
      svg1.appendChild(svgEl("text", { x: cL, y: y + 26, fill: COLORS.fg3, "font-size": 8, "font-family": "monospace" }, ec.dataset_hash + " | failure_modes=" + ec.failure_modes));
    });

    svg1.appendChild(svgEl("line", { x1: 14, y1: 184, x2: 546, y2: 184, stroke: COLORS.grid, "stroke-width": 1 }));
    svg1.appendChild(svgEl("text", { x: 14, y: 204, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "B. reading_progress_component.py (W61 role=progressbar & WCAG 1.4.11)"));

    var barW = 532;
    var fillW = Math.max(4, (pct / 100) * barW);
    svg1.appendChild(svgEl("rect", { x: 14, y: 218, width: barW, height: 18, fill: COLORS.panel2, stroke: COLORS.grid, rx: 9 }));
    svg1.appendChild(svgEl("rect", { x: 14, y: 218, width: fillW, height: 18, fill: COLORS.cy, rx: 9 }));
    svg1.appendChild(svgEl("text", { x: 14, y: 256, fill: COLORS.cy, "font-size": 9.6, "font-weight": "700", "font-family": "monospace" }, "readingPercent(" + scrollTop + ", " + spec.scroll_height_px + ", " + spec.client_height_px + ") = " + pct.toFixed(1) + "% (aria-valuenow=" + pct.toFixed(1) + ")"));
    svg1.appendChild(svgEl("text", { x: 14, y: 276, fill: COLORS.fg2, "font-size": 9, "font-family": "monospace" }, "Self-contrast law: #1d4ed8 fill vs #e5e7eb track = 5.38:1 (>= 3.0:1 PASS)"));
    svg1.appendChild(svgEl("text", { x: 14, y: 294, fill: COLORS.em, "font-size": 9, "font-family": "monospace" }, "Fill vs #ffffff bg = 6.70:1 PASS | prefers-reduced-motion: transition: none"));
    slot1.appendChild(svg1);

    // SVG 8: Impact Tiles + Live 9-Term Plain-English Glossary Categories
    var slot2 = document.getElementById("eg-glossary-svg");
    clearNode(slot2);
    var w2 = 560;
    var h2 = 330;
    var svg2 = makeSvgRoot(
      w2,
      h2,
      "svg-vpg-impact-and-glossary",
      "Before-and-after impact tiles and live nine-term plain-English glossary coverage",
      "Two-band graphic displaying 4 directional impact-tile/v1 before/after deltas in the upper band and all 9 live plain-English terms from notes/plain-english-glossary.json mapped as accessible zero-JS tooltip pills in the lower band."
    );
    svg2.appendChild(svgEl("text", { x: 14, y: 18, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "A. impact_tile_html.py + one_pager_card_html.py (4 Directional Tiles)"));

    var tileW = 126;
    var tileGap = 9;
    eg.impact_tiles.forEach(function (tl, i) {
      var x = 14 + i * (tileW + tileGap);
      var col = tl.better === "lower" ? COLORS.cy : COLORS.em;
      var sign = tl.delta_pct > 0 ? "+" : "";
      svg2.appendChild(svgEl("rect", { x: x, y: 30, width: tileW, height: 84, rx: 8, fill: COLORS.panel, stroke: col, "stroke-width": 1.3 }));
      svg2.appendChild(svgEl("text", { x: x + 8, y: 48, fill: COLORS.fg2, "font-size": 8.5, "font-family": "sans-serif" }, shortLabel(tl.label, 17)));
      svg2.appendChild(svgEl("text", { x: x + 8, y: 69, fill: col, "font-size": 12, "font-weight": "700", "font-family": "monospace" }, sign + tl.delta_pct.toFixed(1) + "%"));
      svg2.appendChild(svgEl("text", { x: x + 8, y: 86, fill: COLORS.fg3, "font-size": 8.2, "font-family": "monospace" }, tl.before + "->" + tl.after + " " + tl.unit));
      svg2.appendChild(svgEl("text", { x: x + 8, y: 102, fill: COLORS.fg3, "font-size": 7.8, "font-family": "monospace" }, tl.better + " better"));
    });

    svg2.appendChild(svgEl("line", { x1: 14, y1: 132, x2: 546, y2: 132, stroke: COLORS.grid, "stroke-width": 1 }));
    svg2.appendChild(svgEl("text", { x: 14, y: 152, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, "B. glossary_tooltip_cards_html.py (9 Live Terms, Input Order, 0 Dups)"));

    var pillW = 170;
    var pillH = 42;
    var pillGapX = 11;
    var pillGapY = 10;
    var catCols = [COLORS.em, COLORS.cy, COLORS.pu, COLORS.cy, COLORS.am, COLORS.em, COLORS.pu, COLORS.pu, COLORS.rd];
    eg.glossary_terms.forEach(function (gt, idx) {
      var colIdx = idx % 3;
      var rowIdx = Math.floor(idx / 3);
      var x = 14 + colIdx * (pillW + pillGapX);
      var y = 166 + rowIdx * (pillH + pillGapY);
      var ac = catCols[idx] || COLORS.cy;
      var g = svgEl("g", {});
      g.appendChild(svgEl("title", {}, gt.term + " (" + gt.expansion + "): " + gt.explanation));
      g.appendChild(svgEl("rect", { x: x, y: y, width: pillW, height: pillH, rx: 7, fill: COLORS.panel, stroke: COLORS.grid, "stroke-width": 1.2 }));
      g.appendChild(svgEl("rect", { x: x + 1, y: y + 6, width: 4, height: pillH - 12, rx: 2, fill: ac }));
      g.appendChild(svgEl("text", { x: x + 12, y: y + 18, fill: COLORS.fg, "font-size": 9.6, "font-weight": "700", "font-family": "monospace" }, gt.term));
      g.appendChild(svgEl("text", { x: x + 12, y: y + 33, fill: ac, "font-size": 8.1, "font-family": "sans-serif" }, gt.category + " \u00b7 <abbr>"));
      svg2.appendChild(g);
    });
    slot2.appendChild(svg2);

    // Table twin & export rows
    var tbody = document.getElementById("eg-tbody");
    clearNode(tbody);
    var rows = [];

    eg.eval_cards.forEach(function (ec) {
      if (state.egFilter !== "all" && state.egFilter !== "evalcard") {
        return;
      }
      if (!matchesQuery([ec.task, ec.dataset_hash, ec.note], state.egSearch)) {
        return;
      }
      var ciStr = "[" + ec.ci_low.toFixed(1) + ", " + ec.ci_high.toFixed(1) + "]";
      rows.push({
        provenance: ec.provenance,
        item: ec.task,
        metric: ec.score.toFixed(1) + "% (" + ec.dataset_hash + ")",
        status: "CI " + ciStr,
        detail: "failure_modes=" + ec.failure_modes + " — " + ec.note
      });
      appendTableRow(tbody, [
        { text: ec.provenance },
        { text: ec.task, code: true },
        { text: ec.score.toFixed(1) + "%", cls: "vpg-mono" },
        { text: "CI " + ciStr, cls: "vpg-tone-info" },
        { text: ec.dataset_hash + " — " + ec.note }
      ]);
    });

    eg.impact_tiles.forEach(function (tl) {
      if (state.egFilter !== "all" && state.egFilter !== "impact") {
        return;
      }
      if (!matchesQuery([tl.id, tl.label, tl.summary], state.egSearch)) {
        return;
      }
      var deltaStr = tl.before + " -> " + tl.after + " " + tl.unit + " (" + (tl.delta_pct > 0 ? "+" : "") + tl.delta_pct.toFixed(1) + "%)";
      rows.push({
        provenance: tl.provenance,
        item: tl.label + " (" + tl.id + ")",
        metric: deltaStr,
        status: tl.better.toUpperCase() + " WIN",
        detail: tl.summary
      });
      appendTableRow(tbody, [
        { text: tl.provenance },
        { text: tl.label, code: true },
        { text: deltaStr, cls: "vpg-mono" },
        { text: tl.better.toUpperCase() + " WIN", cls: "vpg-tone-ok" },
        { text: tl.summary }
      ]);
    });

    eg.glossary_terms.forEach(function (gt) {
      if (state.egFilter !== "all" && state.egFilter !== "glossary") {
        return;
      }
      if (!matchesQuery([gt.term, gt.expansion, gt.category, gt.aliases, gt.explanation], state.egSearch)) {
        return;
      }
      rows.push({
        provenance: gt.provenance,
        item: gt.term + " (" + gt.expansion + ")",
        metric: gt.category,
        status: "PLAIN-EN OK",
        detail: gt.explanation
      });
      appendTableRow(tbody, [
        { text: gt.provenance },
        { text: gt.term, code: true },
        { text: gt.category, cls: "vpg-mono" },
        { text: "PLAIN-EN OK", cls: "vpg-tone-ok" },
        { text: gt.expansion + ": " + gt.explanation }
      ]);
    });

    if (rows.length === 0) {
      appendEmptyRow(tbody, 5, "No eval cards, impact tiles, or glossary terms match the current filter.");
    }
    exportRows["evalcard-impact-glossary-lab"] = rows;
  }

  /* =========================================================================
     TABS, EXPORTS & EVENT WIRING
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.vpg-tab[role="tab"]'));
    tabs.forEach(function (btn) {
      var isSel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", isSel ? "true" : "false");
      btn.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = btn.getAttribute("aria-controls");
      var panel = document.getElementById(panelId);
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && focusTab) {
        btn.focus();
      }
    });
  }

  function wireTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.vpg-tab[role="tab"]'));
    tabs.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        activateTab(btn.getAttribute("data-tab"), false);
      });
      btn.addEventListener("keydown", function (ev) {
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

  function wireFilterChips(attrName, stateKey, renderFn) {
    var chips = Array.prototype.slice.call(document.querySelectorAll("[" + attrName + "]"));
    chips.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        state[stateKey] = val;
        chips.forEach(function (other) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        });
        renderFn();
      });
    });
  }

  function wireExports() {
    var statusMap = {
      "video-chapter-validator-lab": "vc-status",
      "storyboard-hook-pipeline-lab": "sh-status",
      "pareto-passrate-badges-lab": "pp-status",
      "evalcard-impact-glossary-lab": "eg-status"
    };
    var btns = Array.prototype.slice.call(document.querySelectorAll("[data-export]"));
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var statusId = statusMap[lab];
        if (fmt === "csv") {
          var headers = rows.length > 0 ? Object.keys(rows[0]) : ["provenance", "item", "metric", "verdict", "detail"];
          var lines = [headers.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(headers.map(function (h) {
              return safeCsvCell(r[h]);
            }).join(","));
          });
          downloadBlob("pf53-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " formula-safe CSV rows (" + lab + ").");
        } else {
          var payload = {
            schema: DATA.schema,
            feature_id: DATA.feature_id,
            wave: DATA.wave,
            measured_date: DATA.measured_date,
            view: lab,
            row_count: rows.length,
            rows: rows
          };
          downloadBlob("pf53-" + lab + ".json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
          announce(statusId, "Exported " + rows.length + " JSON records (" + lab + ").");
        }
      });
    });
  }

  function init() {
    wireTabs();
    wireExports();

    renderCliDeck("vc-cli-deck", "video-chapter-validator-lab", "vc-status");
    renderCliDeck("sh-cli-deck", "storyboard-hook-pipeline-lab", "sh-status");
    renderCliDeck("pp-cli-deck", "pareto-passrate-badges-lab", "pp-status");
    renderCliDeck("eg-cli-deck", "evalcard-impact-glossary-lab", "eg-status");

    wireFilterChips("data-vc-filter", "vcFilter", renderView01);
    wireFilterChips("data-sh-filter", "shFilter", renderView02);
    wireFilterChips("data-pp-filter", "ppFilter", renderView03);
    wireFilterChips("data-eg-filter", "egFilter", renderView04);

    var vcSearch = document.getElementById("vc-search");
    if (vcSearch) {
      vcSearch.addEventListener("input", function () {
        state.vcSearch = vcSearch.value;
        renderView01();
      });
    }
    var vcSlider = document.getElementById("vc-min-gap");
    if (vcSlider) {
      vcSlider.addEventListener("input", function () {
        state.vcMinGap = parseInt(vcSlider.value, 10) || 10;
        renderView01();
      });
    }

    var shSearch = document.getElementById("sh-search");
    if (shSearch) {
      shSearch.addEventListener("input", function () {
        state.shSearch = shSearch.value;
        renderView02();
      });
    }
    var shSlider = document.getElementById("sh-hook-kb");
    if (shSlider) {
      shSlider.addEventListener("input", function () {
        state.shHookKb = parseInt(shSlider.value, 10) || 280;
        renderView02();
      });
    }

    var ppSearch = document.getElementById("pp-search");
    if (ppSearch) {
      ppSearch.addEventListener("input", function () {
        state.ppSearch = ppSearch.value;
        renderView03();
      });
    }
    var ppSlider = document.getElementById("pp-target-pct");
    if (ppSlider) {
      ppSlider.addEventListener("input", function () {
        state.ppTargetPct = parseInt(ppSlider.value, 10) || 80;
        renderView03();
      });
    }

    var egSearch = document.getElementById("eg-search");
    if (egSearch) {
      egSearch.addEventListener("input", function () {
        state.egSearch = egSearch.value;
        renderView04();
      });
    }
    var egSlider = document.getElementById("eg-scroll-pct");
    if (egSlider) {
      egSlider.addEventListener("input", function () {
        state.egScrollPct = parseInt(egSlider.value, 10) || 0;
        renderView04();
      });
    }

    renderView01();
    renderView02();
    renderView03();
    renderView04();
    activateTab("video-chapter-validator-lab", false);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
