/* ===========================================================================
 * case-study-readability-lab.js — Zero-CDN offline interactive engine for
 * site/case-study-readability-lab.html (PF-33 / W71-2).
 * Uses createElement, createElementNS, and textContent exclusively.
 * Formula-safe CSV and JSON Blob export.
 * =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CASE_STUDY_READABILITY_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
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

  var LAB_IDS = ["skim-read", "toc-cards", "unit-claims", "html-runbooks"];

  var state = {
    srFilter: "all",
    srSearch: "",
    srGapMax: 300,
    srSentMax: 40,
    tcFilter: "all",
    tcSearch: "",
    ucFilter: "all",
    ucSearch: "",
    cliFilter: "all",
    cliSearch: ""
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

  function trunc(s, maxLen) {
    var str = String(s || "");
    return str.length <= maxLen ? str : str.slice(0, maxLen - 1) + "\u2026";
  }

  function setStatus(id, msg) {
    var node = byId(id);
    if (node) { node.textContent = msg; }
  }

  function shortSlug(name) {
    return String(name || "")
      .replace(/^case-studies\//, "")
      .replace(/^case-study-\d+-/, "")
      .replace(/^tools\/card_length_examples\//, "")
      .replace(/^tools\//, "")
      .replace(/\.(md|html)$/, "");
  }

  function makeSvg(w, h, titleText) {
    var svg = svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      class: "csr-svg",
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
      var cls = "csr-kpi-val" + (it.tone ? " csr-kpi-val--" + it.tone : "");
      var card = el("div", { class: "csr-kpi" });
      card.appendChild(el("span", { class: cls }, it.value));
      card.appendChild(el("span", { class: "csr-kpi-lbl" }, it.label));
      box.appendChild(card);
    });
  }

  /* ---------------- Formula-Safe CSV / JSON Export ---------------- */
  function csvCell(val) {
    var s = String(val === null || val === undefined ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) {
      s = "'" + s;
    }
    return "\"" + s.replace(/"/g, "\"\"") + "\"";
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function exportCsv(filename, headers, rows, statusId) {
    var lines = [headers.map(csvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(r.map(csvCell).join(","));
    });
    downloadBlob(filename, lines.join("\n") + "\n", "text/csv;charset=utf-8");
    setStatus(statusId, "Exported " + rows.length + " rows to " + filename);
  }

  function exportJson(filename, payload, statusId) {
    downloadBlob(filename, JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
    setStatus(statusId, "Exported JSON snapshot to " + filename);
  }

  /* ---------------- Reusable Horizontal Bar SVG ---------------- */
  function drawBarChart(targetId, titleText, items, opts) {
    var slot = byId(targetId);
    if (!slot) { return; }
    clear(slot);
    var rowH = (opts && opts.rowH) || 26;
    var labelW = (opts && opts.labelW) || 190;
    var padTop = (opts && opts.padTop) || 20;
    var padRight = (opts && opts.padRight) || 68;
    var W = 560;
    var H = Math.max(120, padTop + items.length * rowH + 20);
    var svg = makeSvg(W, H, titleText);
    var maxVal = (opts && opts.maxVal) || 1;
    items.forEach(function (it) { if (it.value > maxVal) { maxVal = it.value; } });
    var plotW = W - labelW - padRight;

    items.forEach(function (it, idx) {
      var y = padTop + idx * rowH;
      var bw = Math.max(it.value > 0 ? 3 : 0, Math.round((it.value / maxVal) * plotW));
      svg.appendChild(svgEl("text", {
        x: labelW - 8,
        y: y + 14,
        "text-anchor": "end",
        fill: COLORS.fg2,
        "font-size": "11",
        "font-family": "ui-monospace, Menlo, monospace"
      }, trunc(it.label, (opts && opts.maxLabel) || 26)));
      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: plotW,
        height: 14,
        rx: 4,
        fill: COLORS.line
      }));
      svg.appendChild(svgEl("rect", {
        x: labelW,
        y: y + 3,
        width: bw,
        height: 14,
        rx: 4,
        fill: it.color || COLORS.cy
      }));
      svg.appendChild(svgEl("text", {
        x: labelW + plotW + 6,
        y: y + 14,
        fill: COLORS.fg,
        "font-size": "11",
        "font-weight": "700",
        "font-family": "ui-monospace, Menlo, monospace"
      }, it.valText || fmtInt(it.value)));
    });

    if (opts && opts.threshold !== undefined && opts.threshold !== null) {
      var tx = labelW + Math.round((Math.min(opts.threshold, maxVal) / maxVal) * plotW);
      svg.appendChild(svgEl("line", {
        x1: tx,
        y1: padTop - 6,
        x2: tx,
        y2: padTop + items.length * rowH,
        stroke: COLORS.am,
        "stroke-width": "1.5",
        "stroke-dasharray": "4 3"
      }));
      svg.appendChild(svgEl("text", {
        x: Math.min(tx, W - 90),
        y: padTop - 8,
        fill: COLORS.am,
        "font-size": "10",
        "font-family": "ui-monospace, Menlo, monospace"
      }, opts.thresholdLabel || String(opts.threshold)));
    }
    slot.appendChild(svg);
  }

  /* ---------------- LAB 01: Skimmability & Readability ---------------- */
  function buildLab1Rows() {
    var rows = [];
    DATA.case_study_skimmability.findings.forEach(function (f) {
      rows.push({
        source: "case-study-skimmability.json",
        law: f.law,
        target: f.file + ":" + f.line,
        measure: f.words + " words",
        words: f.words,
        detail: f.name + " — " + f.detail
      });
    });
    DATA.case_study_readability.findings.forEach(function (f) {
      rows.push({
        source: "case-study-readability.json",
        law: f.law,
        target: f.page + " [s#" + f.sentence_index + "]",
        measure: f.words + " words",
        words: f.words,
        detail: trunc(f.preview, 96)
      });
    });
    DATA.case_study_readability.advisories.forEach(function (a) {
      rows.push({
        source: "case-study-readability.json",
        law: a.law,
        target: a.page,
        measure: a.reading_time_min + " min (cap " + a.cap_min + "m)",
        words: a.reading_time_min,
        detail: "Reading time exceeds cap_min=" + a.cap_min + " minutes."
      });
    });
    return rows;
  }

  var lab1AllRows = buildLab1Rows();

  function filterLab1Rows() {
    var q = state.srSearch.trim().toLowerCase();
    return lab1AllRows.filter(function (r) {
      if (state.srFilter !== "all" && r.law !== state.srFilter) { return false; }
      if (r.law === "V1" && r.words <= state.srGapMax) { return false; }
      if (r.law === "R1" && r.words <= state.srSentMax) { return false; }
      if (q) {
        var hay = (r.source + " " + r.law + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function renderLab1() {
    var skim = DATA.case_study_skimmability;
    var rd = DATA.case_study_readability;
    var filtered = filterLab1Rows();

    var v1Over = skim.cards.filter(function (c) { return c.worst_gap_words > state.srGapMax; }).length;
    var r1Over = rd.findings.filter(function (f) { return f.words > state.srSentMax; }).length;

    renderKpis("sr-kpis", [
      { value: fmtInt(skim.files), label: "MD case studies audited (live)", tone: "cy" },
      { value: fmtInt(v1Over) + " / " + fmtInt(skim.files), label: "Docs over " + state.srGapMax + "w visual gap", tone: v1Over > 0 ? "am" : "em" },
      { value: fmtInt(r1Over), label: "HTML sentences > " + state.srSentMax + "w (R1)", tone: r1Over > 0 ? "rd" : "em" },
      { value: fmtInt(rd.advisories.length) + " adv", label: "Pages over 15m read cap (A1)", tone: "pu" }
    ]);

    setStatus("sr-status-badge", fmtInt(filtered.length) + " MATCHING ROWS");

    var topCards = skim.cards.slice().sort(function (a, b) {
      return b.worst_gap_words - a.worst_gap_words;
    }).slice(0, 14);
    drawBarChart(
      "sr-gaps-svg",
      "Top 14 markdown case studies by worst visual prose gap against current threshold",
      topCards.map(function (c) {
        var over = c.worst_gap_words > state.srGapMax;
        return {
          label: shortSlug(c.file),
          value: c.worst_gap_words,
          valText: c.worst_gap_words + "w",
          color: over ? COLORS.am : COLORS.em
        };
      }),
      {
        labelW: 195,
        padTop: 26,
        rowH: 24,
        threshold: state.srGapMax,
        thresholdLabel: "gap cap " + state.srGapMax + "w"
      }
    );

    drawBarChart(
      "sr-read-svg",
      "Six live case-study HTML pages: average sentence length in words and reading time in minutes",
      rd.rows.map(function (row) {
        return {
          label: shortSlug(row.page),
          value: row.avg_sentence_words,
          valText: row.avg_sentence_words.toFixed(1) + "w · " + row.reading_time_min + "m",
          color: row.over_cap ? COLORS.rd : (row.avg_sentence_words > state.srSentMax ? COLORS.am : COLORS.cy)
        };
      }),
      {
        labelW: 195,
        padTop: 26,
        padRight: 96,
        rowH: 34,
        threshold: state.srSentMax,
        thresholdLabel: "sent cap " + state.srSentMax + "w"
      }
    );

    byId("sr-table-count").textContent = fmtInt(filtered.length);
    var tbody = byId("sr-table-body");
    clear(tbody);
    if (!filtered.length) {
      var er = el("tr");
      var ec = el("td", { colspan: "5", class: "csr-empty" }, "No rows match the active filters and thresholds.");
      er.appendChild(ec);
      tbody.appendChild(er);
      return;
    }
    filtered.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.source));
      var lawCls = r.law === "R1" ? "csr-sev-err" : (r.law === "A1" ? "csr-sev-warn" : "csr-sev-ok");
      if (r.law === "V1" || r.law === "P1") { lawCls = "csr-sev-warn"; }
      tr.appendChild(el("td", { class: lawCls }, r.law));
      var tdT = el("td");
      tdT.appendChild(el("code", null, r.target));
      tr.appendChild(tdT);
      tr.appendChild(el("td", null, r.measure));
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 02: TOC-Depth, Reading-Time & Card Lengths ---------------- */
  function buildLab2Rows() {
    var rows = [];
    DATA.case_study_reading_cards.cards.forEach(function (c) {
      rows.push({
        group: "reading-cards",
        provenance: "SITE-AUDIT",
        source: "case-study-reading-cards-audit.json",
        law: c.findings.length ? c.findings.join("; ") : "OK",
        target: c.page,
        detail: c.body_words + "w, " + c.reading_minutes + "m, " + c.words_per_h2.toFixed(1) + " w/h2, FK " + c.fk_grade_level + ", exec_summary=" + c.exec_summary
      });
    });
    DATA.toc_depth_audit.findings.forEach(function (f) {
      rows.push({
        group: "toc",
        provenance: "SYNTHETIC-FIXTURE",
        source: "toc-depth-audit.json",
        law: f.law + " " + f.kind,
        target: f.file + ":" + f.line,
        detail: f.detail
      });
    });
    DATA.toc_depth_audit.advisories.forEach(function (a) {
      rows.push({
        group: "toc",
        provenance: "SYNTHETIC-FIXTURE",
        source: "toc-depth-audit.json",
        law: a.advisory + " " + a.kind,
        target: a.file + ":" + a.line,
        detail: a.detail
      });
    });
    DATA.reading_time_badges.findings.forEach(function (f) {
      rows.push({
        group: "badges",
        provenance: "SYNTHETIC-FIXTURE",
        source: "reading-time-badges-audit.json",
        law: f.law + " " + f.kind,
        target: f.file,
        detail: f.detail
      });
    });
    DATA.card_lengths_audit.findings.forEach(function (f) {
      rows.push({
        group: "cards",
        provenance: "SYNTHETIC-FIXTURE",
        source: "card-lengths-audit.json",
        law: f.law + " " + f.kind,
        target: f.page + ":" + f.line,
        detail: f.detail
      });
    });
    DATA.card_lengths_audit.advisories.forEach(function (a) {
      rows.push({
        group: "cards",
        provenance: "SYNTHETIC-FIXTURE",
        source: "card-lengths-audit.json",
        law: a.law + " " + a.kind,
        target: a.page + ":" + a.line,
        detail: a.detail
      });
    });
    return rows;
  }

  var lab2AllRows = buildLab2Rows();

  function filterLab2Rows() {
    var q = state.tcSearch.trim().toLowerCase();
    return lab2AllRows.filter(function (r) {
      if (state.tcFilter !== "all" && r.group !== state.tcFilter) { return false; }
      if (q) {
        var hay = (r.provenance + " " + r.source + " " + r.law + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function renderLab2() {
    var rc = DATA.case_study_reading_cards;
    var toc = DATA.toc_depth_audit;
    var rb = DATA.reading_time_badges;
    var cl = DATA.card_lengths_audit;
    var filtered = filterLab2Rows();

    renderKpis("tc-kpis", [
      { value: fmtInt(rc.pages) + " live", label: "HTML reading cards (" + rc.findings_total + " R4)", tone: "cy" },
      { value: fmtInt(toc.findings.length) + " + " + fmtInt(toc.advisories.length) + "a", label: "TOC-depth fixture (3 docs)", tone: "am" },
      { value: fmtInt(rb.findings.length) + " / " + fmtInt(rb.documents.length), label: "Badge fixture findings (230 wpm)", tone: "pu" },
      { value: fmtInt(cl.matrix.length) + " checks", label: "Card-length fixture (" + cl.findings.length + "f / " + cl.advisories.length + "a)", tone: "em" }
    ]);

    setStatus("tc-status-badge", fmtInt(filtered.length) + " ROWS SHOWN");

    drawBarChart(
      "tc-live-svg",
      "Six live reading cards showing words per H2 heading and exec_summary flag",
      rc.cards.map(function (c) {
        return {
          label: shortSlug(c.page),
          value: c.words_per_h2,
          valText: c.words_per_h2.toFixed(0) + " w/h2" + (c.exec_summary ? "" : " (no exec)"),
          color: c.exec_summary ? COLORS.em : COLORS.am
        };
      }),
      { labelW: 190, padTop: 22, padRight: 112, rowH: 34 }
    );

    drawBarChart(
      "tc-fixture-svg",
      "Synthetic fixture card-length surface checks colored by verdict",
      cl.matrix.slice(0, 12).map(function (m) {
        var col = m.verdict === "fits" ? COLORS.em : (m.verdict === "unjudged" ? COLORS.pu : COLORS.rd);
        return {
          label: shortSlug(m.page) + " · " + m.surface,
          value: m.length,
          valText: m.length + "c (" + m.verdict.replace("truncated_by_", "-") + ")",
          color: col
        };
      }),
      { labelW: 215, padTop: 20, padRight: 94, rowH: 23, maxLabel: 30 }
    );

    byId("tc-table-count").textContent = fmtInt(filtered.length);
    var tbody = byId("tc-table-body");
    clear(tbody);
    if (!filtered.length) {
      var er = el("tr");
      er.appendChild(el("td", { colspan: "5", class: "csr-empty" }, "No rows match the active filter."));
      tbody.appendChild(er);
      return;
    }
    filtered.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.provenance));
      tr.appendChild(el("td", null, r.source));
      var cls = r.law === "OK" ? "csr-sev-ok" : (/^A\d/.test(r.law) ? "csr-sev-warn" : "csr-sev-err");
      tr.appendChild(el("td", { class: cls }, r.law));
      var tdT = el("td");
      tdT.appendChild(el("code", null, r.target));
      tr.appendChild(tdT);
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 03: Table-Unit Alignment & Metric-Claim Consistency ---------------- */
  function buildLab3Rows() {
    var rows = [];
    var mc = DATA.case_study_metric_claims;
    rows.push({
      group: "claims",
      provenance: "SITE-AUDIT",
      source: "case-study-metric-claims-audit.json",
      law: mc.findings_total === 0 ? "0 FINDINGS" : mc.findings_total + " FINDINGS",
      target: mc.pages + " pages / " + mc.figures + " figures",
      detail: mc.verified_figures + " verified figures, " + mc.unverified_figures + " unverified figures, " + mc.bars_checked + " bars checked."
    });
    DATA.bench_delta_summary.sweep.forEach(function (s) {
      rows.push({
        group: "sweep",
        provenance: "SWEEP-AUDIT",
        source: "bench-delta-summary-2026-12-24.json",
        law: "rc=" + s.rc,
        target: s.label,
        detail: (s.summary || s.stderr || "") + " [" + s.baseline + " vs " + s.candidate + "]"
      });
    });
    DATA.table_unit_alignment.findings.forEach(function (f) {
      rows.push({
        group: "units",
        provenance: "SYNTHETIC-FIXTURE",
        source: "table-unit-alignment-audit.json",
        law: f.law,
        target: f.file + ":" + f.line + (f.column_label ? " (" + f.column_label + ")" : ""),
        detail: f.detail
      });
    });
    DATA.table_unit_alignment.advisories.forEach(function (a) {
      rows.push({
        group: "units",
        provenance: "SYNTHETIC-FIXTURE",
        source: "table-unit-alignment-audit.json",
        law: a.law,
        target: a.file + ":" + a.line + (a.column_label ? " (" + a.column_label + ")" : ""),
        detail: a.detail
      });
    });
    DATA.md_citation_links.findings.forEach(function (f) {
      rows.push({
        group: "citations",
        provenance: "SYNTHETIC-FIXTURE",
        source: "md-citation-links-audit.json",
        law: f.law + " " + f.kind,
        target: f.file + ":" + f.line,
        detail: f.detail
      });
    });
    DATA.md_citation_links.advisories.forEach(function (a) {
      rows.push({
        group: "citations",
        provenance: "SYNTHETIC-FIXTURE",
        source: "md-citation-links-audit.json",
        law: a.advisory + " " + a.kind,
        target: a.file + ":" + a.line,
        detail: a.detail
      });
    });
    DATA.metric_consistency.findings.forEach(function (f) {
      rows.push({
        group: "consistency",
        provenance: "SYNTHETIC-FIXTURE",
        source: "metric-consistency-audit.json",
        law: f.law,
        target: "line " + f.line + " (" + f.stat + ")",
        detail: f.detail
      });
    });
    return rows;
  }

  var lab3AllRows = buildLab3Rows();

  function filterLab3Rows() {
    var q = state.ucSearch.trim().toLowerCase();
    return lab3AllRows.filter(function (r) {
      if (state.ucFilter !== "all" && r.group !== state.ucFilter) { return false; }
      if (q) {
        var hay = (r.provenance + " " + r.source + " " + r.law + " " + r.target + " " + r.detail).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function parseMetricsCount(summary) {
    var m = /:\s*(\d+)\s+metrics/.exec(String(summary || ""));
    return m ? Number(m[1]) : 0;
  }

  function renderLab3() {
    var mc = DATA.case_study_metric_claims;
    var bd = DATA.bench_delta_summary;
    var tu = DATA.table_unit_alignment;
    var mcon = DATA.metric_consistency;
    var filtered = filterLab3Rows();

    renderKpis("uc-kpis", [
      { value: mc.verified_figures + " / " + mc.figures, label: "Live verified figures (0 err)", tone: "em" },
      { value: fmtInt(bd.sweep.length) + " pairs", label: "Bench-delta sweep (2026-12-24)", tone: "cy" },
      { value: tu.counts.findings + "f / " + tu.counts.advisories + "a", label: "Table-unit fixture (" + tu.columns_judged + " cols)", tone: "am" },
      { value: mcon.census.stats_matched + " / " + mcon.census.summary_stats, label: "Consistency fixture stats matched", tone: "pu" }
    ]);

    setStatus("uc-status-badge", fmtInt(filtered.length) + " LEDGER ROWS");

    drawBarChart(
      "uc-sweep-svg",
      "Bench-delta six-pair sweep metric counts and return codes",
      bd.sweep.map(function (s) {
        var count = parseMetricsCount(s.summary);
        var col = s.rc === 0 ? COLORS.em : (s.rc === 1 ? COLORS.pu : COLORS.am);
        return {
          label: s.label,
          value: count > 0 ? Math.log10(count + 1) : 0.25,
          valText: (count > 0 ? fmtInt(count) + "m" : "0m") + " · rc=" + s.rc,
          color: col
        };
      }),
      { labelW: 195, padTop: 22, padRight: 108, rowH: 34 }
    );

    drawBarChart(
      "uc-laws-svg",
      "Findings and advisories grouped across live metric claims and three synthetic fixtures",
      [
        { label: "Live claims verified", value: mc.verified_figures, valText: mc.verified_figures + " figs", color: COLORS.em },
        { label: "Live claims unverified", value: mc.unverified_figures, valText: mc.unverified_figures + " figs", color: COLORS.am },
        { label: "Table-unit findings", value: tu.counts.findings, valText: tu.counts.findings + " find", color: COLORS.rd },
        { label: "Table-unit advisories", value: tu.counts.advisories, valText: tu.counts.advisories + " adv", color: COLORS.pu },
        { label: "MD citation findings", value: DATA.md_citation_links.findings.length, valText: DATA.md_citation_links.findings.length + " find", color: COLORS.rd },
        { label: "MD citation advisories", value: DATA.md_citation_links.advisories.length, valText: DATA.md_citation_links.advisories.length + " adv", color: COLORS.pu },
        { label: "Consistency findings", value: mcon.findings.length, valText: mcon.findings.length + " find", color: COLORS.am }
      ],
      { labelW: 195, padTop: 20, padRight: 74, rowH: 28 }
    );

    byId("uc-table-count").textContent = fmtInt(filtered.length);
    var tbody = byId("uc-table-body");
    clear(tbody);
    if (!filtered.length) {
      var er = el("tr");
      er.appendChild(el("td", { colspan: "5", class: "csr-empty" }, "No rows match the active filter."));
      tbody.appendChild(er);
      return;
    }
    filtered.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", null, r.provenance));
      tr.appendChild(el("td", null, r.source));
      var cls = (r.law === "0 FINDINGS" || r.law === "rc=0") ? "csr-sev-ok" : ((/^A\d/.test(r.law) || r.law === "rc=1") ? "csr-sev-warn" : "csr-sev-err");
      tr.appendChild(el("td", { class: cls }, r.law));
      var tdT = el("td");
      tdT.appendChild(el("code", null, r.target));
      tr.appendChild(tdT);
      tr.appendChild(el("td", null, r.detail));
      tbody.appendChild(tr);
    });
  }

  /* ---------------- LAB 04: Structural HTML CLI Runbooks ---------------- */
  function filterLab4Scripts() {
    var q = state.cliSearch.trim().toLowerCase();
    return DATA.parity_scripts.filter(function (s) {
      if (state.cliFilter !== "all" && s.category !== state.cliFilter) { return false; }
      if (q) {
        var hay = (s.name + " " + s.category + " " + s.summary + " " + s.waves.join(" ") + " " + s.flags.join(" ")).toLowerCase();
        if (hay.indexOf(q) === -1) { return false; }
      }
      return true;
    });
  }

  function copyText(text, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        setStatus("cli-status", "Copied command for " + label);
      }, function () {
        setStatus("cli-status", "Clipboard unavailable — command ready in card for " + label);
      });
    } else {
      setStatus("cli-status", "Clipboard API unavailable — copy manually from " + label);
    }
  }

  function renderLab4() {
    var scripts = filterLab4Scripts();
    var totalLines = scripts.reduce(function (acc, s) { return acc + s.lines; }, 0);
    var totalFlags = scripts.reduce(function (acc, s) { return acc + s.flag_count; }, 0);

    renderKpis("cli-kpis", [
      { value: fmtInt(scripts.length) + " / " + DATA.n_parity_scripts, label: "Visible HTML auditors", tone: "cy" },
      { value: fmtInt(totalLines), label: "Lines of stdlib Python", tone: "em" },
      { value: fmtInt(totalFlags), label: "CLI flags extracted (AST/RE)", tone: "pu" },
      { value: "Read-only", label: "Zero mutation runbooks", tone: "am" }
    ]);

    setStatus("cli-status-badge", fmtInt(totalLines) + " LINES");

    drawBarChart(
      "cli-footprint-svg",
      "Lines of code and CLI flag count for the filtered structural HTML auditors",
      scripts.map(function (s) {
        return {
          label: s.name.replace(/_cli\.py$/, ""),
          value: s.lines,
          valText: s.lines + "L · " + s.flag_count + "f",
          color: COLORS.pu
        };
      }),
      { labelW: 215, padTop: 20, padRight: 88, rowH: 26, maxLabel: 30 }
    );

    var grid = byId("cli-card-grid");
    clear(grid);
    scripts.forEach(function (s) {
      var card = el("article", { class: "csr-cli-card" });
      var head = el("div", { class: "csr-cli-head" });
      head.appendChild(el("h3", { class: "csr-cli-name" }, s.name));
      head.appendChild(el("span", { class: "csr-cli-meta" }, s.lines + "L · " + fmtInt(s.bytes) + "B"));
      card.appendChild(head);
      card.appendChild(el("p", { class: "csr-cli-desc" }, s.summary));
      card.appendChild(el("pre", { class: "csr-cli-cmd" }, s.command));
      var foot = el("div", { class: "csr-cli-foot" });
      foot.appendChild(el("span", { class: "csr-cli-tags" }, s.category + (s.waves.length ? " · " + s.waves.join(", ") : "")));
      var copyBtn = el("button", { type: "button", class: "csr-btn" }, "Copy CLI");
      copyBtn.addEventListener("click", function () { copyText(s.command, s.name); });
      foot.appendChild(copyBtn);
      card.appendChild(foot);
      grid.appendChild(card);
    });

    byId("cli-table-count").textContent = fmtInt(scripts.length);
    var tbody = byId("cli-table-body");
    clear(tbody);
    scripts.forEach(function (s) {
      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", null, s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", null, s.category));
      tr.appendChild(el("td", null, fmtInt(s.lines)));
      tr.appendChild(el("td", null, fmtInt(s.bytes)));
      tr.appendChild(el("td", null, String(s.flag_count)));
      var tdC = el("td");
      tdC.appendChild(el("code", null, s.command));
      tr.appendChild(tdC);
      tbody.appendChild(tr);
    });
  }

  /* ---------------- Print Brief ---------------- */
  function renderPrintBrief() {
    var srcBody = byId("print-sources-body");
    if (srcBody) {
      clear(srcBody);
      DATA.sources.forEach(function (src) {
        var tr = el("tr");
        tr.appendChild(el("td", null, src.path));
        tr.appendChild(el("td", null, src.provenance));
        tr.appendChild(el("td", null, fmtInt(src.n_primary)));
        tr.appendChild(el("td", null, fmtInt(src.bytes)));
        srcBody.appendChild(tr);
      });
    }
    var scrBody = byId("print-scripts-body");
    if (scrBody) {
      clear(scrBody);
      DATA.parity_scripts.forEach(function (s) {
        var tr = el("tr");
        tr.appendChild(el("td", null, s.name));
        tr.appendChild(el("td", null, fmtInt(s.lines)));
        tr.appendChild(el("td", null, String(s.flag_count)));
        scrBody.appendChild(tr);
      });
    }
  }

  /* ---------------- ARIA Tabs & Keyboard Navigation ---------------- */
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
        var next = null;
        if (ev.key === "ArrowRight") { next = LAB_IDS[(idx + 1) % LAB_IDS.length]; }
        else if (ev.key === "ArrowLeft") { next = LAB_IDS[(idx - 1 + LAB_IDS.length) % LAB_IDS.length]; }
        else if (ev.key === "Home") { next = LAB_IDS[0]; }
        else if (ev.key === "End") { next = LAB_IDS[LAB_IDS.length - 1]; }
        if (next) {
          ev.preventDefault();
          activateTab(next, true);
        }
      });
    });
  }

  /* ---------------- Wire Filters, Sliders & Exports ---------------- */
  function wireChipGroup(attrName, onPick) {
    var btns = document.querySelectorAll("[" + attrName + "]");
    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute(attrName);
        btns.forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
        onPick(val);
      });
    });
  }

  function wireExports() {
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        if (lab === "skim-read") {
          var rows1 = filterLab1Rows();
          if (fmt === "csv") {
            exportCsv("pf33-skimmability-readability.csv", ["source", "law", "target", "measure", "detail"], rows1.map(function (r) { return [r.source, r.law, r.target, r.measure, r.detail]; }), "sr-status");
          } else {
            exportJson("pf33-skimmability-readability.json", { wave: DATA.wave, feature_id: DATA.feature_id, rows: rows1 }, "sr-status");
          }
        } else if (lab === "toc-cards") {
          var rows2 = filterLab2Rows();
          if (fmt === "csv") {
            exportCsv("pf33-toc-reading-cards.csv", ["provenance", "source", "law", "target", "detail"], rows2.map(function (r) { return [r.provenance, r.source, r.law, r.target, r.detail]; }), "tc-status");
          } else {
            exportJson("pf33-toc-reading-cards.json", { wave: DATA.wave, feature_id: DATA.feature_id, rows: rows2 }, "tc-status");
          }
        } else if (lab === "unit-claims") {
          var rows3 = filterLab3Rows();
          if (fmt === "csv") {
            exportCsv("pf33-table-units-metric-claims.csv", ["provenance", "source", "law", "target", "detail"], rows3.map(function (r) { return [r.provenance, r.source, r.law, r.target, r.detail]; }), "uc-status");
          } else {
            exportJson("pf33-table-units-metric-claims.json", { wave: DATA.wave, feature_id: DATA.feature_id, rows: rows3 }, "uc-status");
          }
        } else if (lab === "html-runbooks") {
          var rows4 = filterLab4Scripts();
          if (fmt === "csv") {
            exportCsv("pf33-structural-html-auditors.csv", ["name", "category", "lines", "bytes", "flags", "command"], rows4.map(function (s) { return [s.name, s.category, s.lines, s.bytes, s.flag_count, s.command]; }), "cli-status");
          } else {
            exportJson("pf33-structural-html-auditors.json", { wave: DATA.wave, feature_id: DATA.feature_id, scripts: rows4 }, "cli-status");
          }
        }
      });
    });
  }

  wireTabs();
  wireExports();

  wireChipGroup("data-sr-filter", function (v) { state.srFilter = v; renderLab1(); });
  wireChipGroup("data-tc-filter", function (v) { state.tcFilter = v; renderLab2(); });
  wireChipGroup("data-uc-filter", function (v) { state.ucFilter = v; renderLab3(); });
  wireChipGroup("data-cli-filter", function (v) { state.cliFilter = v; renderLab4(); });

  byId("sr-gap-max").addEventListener("input", function (e) {
    state.srGapMax = Number(e.target.value);
    byId("sr-gap-val").textContent = String(state.srGapMax);
    renderLab1();
  });
  byId("sr-sent-max").addEventListener("input", function (e) {
    state.srSentMax = Number(e.target.value);
    byId("sr-sent-val").textContent = String(state.srSentMax);
    renderLab1();
  });
  byId("sr-search").addEventListener("input", function (e) { state.srSearch = e.target.value; renderLab1(); });
  byId("tc-search").addEventListener("input", function (e) { state.tcSearch = e.target.value; renderLab2(); });
  byId("uc-search").addEventListener("input", function (e) { state.ucSearch = e.target.value; renderLab3(); });
  byId("cli-search").addEventListener("input", function (e) { state.cliSearch = e.target.value; renderLab4(); });

  renderLab1();
  renderLab2();
  renderLab3();
  renderLab4();
  renderPrintBrief();
})();
