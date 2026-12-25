/* eval-schema-transcript-lab.js -- PF-44 / W93-2 zero-CDN interactive controller.
   Strict textContent / createElement / createElementNS("http://www.w3.org/2000/svg")
   DOM safety: zero dynamic markup sinks, zero style mutations, zero external URLs. */
(function () {
  "use strict";

  var DATA = window.EVAL_SCHEMA_TRANSCRIPT_DATA;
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
    activeTab: "eval-run-schema-gate",
    esFilter: "all",
    esSearch: "",
    esTol: 0.02,
    jmFilter: "all",
    jmSearch: "",
    jmDecCap: 6,
    tvFilter: "all",
    tvSearch: "",
    tvWpm: 150,
    jkFilter: "all",
    jkSearch: "",
    jkTtftSlo: 500
  };

  var exportRows = {
    "eval-run-schema-gate": [],
    "json-md-hygiene-matrix": [],
    "transcript-video-coverage-deck": [],
    "judge-kv-shots-explorer": []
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
    var t = String(s || "")
      .replace(/^runs\//, "")
      .replace(/^fixtures\//, "")
      .replace(/^site\/media\/social\/og\//, "og/")
      .replace(/\/results\.json$/, "")
      .replace(/\.json$/, "")
      .replace(/\.vtt$/, "");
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
    var card = el("div", "est-kpi");
    card.appendChild(el("span", "est-kpi-val" + (toneClass ? " " + toneClass : ""), value));
    card.appendChild(el("span", "est-kpi-label", label));
    return card;
  }

  function makeSvgRoot(w, h, ariaLabel) {
    return svgEl("svg", {
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-label": ariaLabel
    });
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

  function classifyDiff(item, tol) {
    var delta = item.new - item.old;
    if (Math.abs(delta) <= tol + 1e-12) {
      return { delta: delta, status: "same" };
    }
    if (item.direction === "lower") {
      return { delta: delta, status: delta < 0 ? "improved" : "regressed" };
    }
    return { delta: delta, status: delta > 0 ? "improved" : "regressed" };
  }

  /* ================= VIEW 01: Eval-Run Validator, Diff & Benchmark Schema Gate ================= */
  function renderEvalSchemaGate() {
    var eg = DATA.eval_schema_gate;
    var q = state.esSearch.trim().toLowerCase();
    var tol = state.esTol;

    var filtered = eg.findings.filter(function (row) {
      if (state.esFilter !== "all" && row.auditor !== state.esFilter) {
        return false;
      }
      if (q && (row.auditor + " " + row.rule + " " + row.target + " " + row.path + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var diffRes = eg.diff_scenarios.map(function (s) {
      var c = classifyDiff(s, tol);
      return { item: s, delta: c.delta, status: c.status };
    });
    var regCount = diffRes.filter(function (d) { return d.status === "regressed"; }).length;
    var impCount = diffRes.filter(function (d) { return d.status === "improved"; }).length;
    var sameCount = diffRes.filter(function (d) { return d.status === "same"; }).length;

    var badge = document.getElementById("es-status-badge");
    if (badge) {
      badge.textContent = "TOL " + tol.toFixed(2) + " -> " + regCount + " REGRESSED / " + impCount + " IMPROVED";
    }

    var kpis = document.getElementById("es-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(eg.runs_total + " runs", "validate_eval_runs.py scope", "est-kpi-val--cy"));
    kpis.appendChild(makeKpi(eg.metrics_index_valid_files + " / " + eg.schema_files_total, "Valid results.json (2 C1 empty)", "est-kpi-val--ok"));
    kpis.appendChild(makeKpi(String(eg.schema_violations_total), "Benchmark schema findings (15 units)", "est-kpi-val--am"));
    kpis.appendChild(makeKpi(regCount + " reg / " + sameCount + " same", "Diff gate @ tol=" + tol.toFixed(2), regCount > 0 ? "est-kpi-val--rd" : "est-kpi-val--ok"));

    // SVG 1: Eval-Run & Schema Rule Breakdown
    var slot1 = document.getElementById("es-rules-svg");
    clearNode(slot1);
    var w = 560;
    var h = 276;
    var svg1 = makeSvgRoot(w, h, "Eval-run and benchmark schema audit counts by rule category");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars1 = [
      { label: "readme-missing (runs/)", val: eg.runs_by_rule["readme-missing"] || 0, max: 260, col: COLORS.am },
      { label: "results-missing (runs/)", val: eg.runs_by_rule["results-missing"] || 0, max: 260, col: COLORS.pu },
      { label: "valid results.json (OK)", val: eg.metrics_index_valid_files, max: 260, col: COLORS.em },
      { label: "cross-study diff leaves", val: eg.cross_study_diff.metrics_total, max: 260, col: COLORS.cy },
      { label: "schema missing_units", val: eg.schema_by_kind.missing_units || 0, max: 260, col: COLORS.am },
      { label: "parse_error / C1 empty", val: eg.metrics_index_c1_errors, max: 260, col: COLORS.rd }
    ];

    bars1.forEach(function (b, idx) {
      var y = 20 + idx * 41;
      svg1.appendChild(svgEl("text", { x: 14, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, b.label));
      svg1.appendChild(svgEl("rect", { x: 196, y: y + 3, width: 288, height: 18, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(8, (b.val / b.max) * 288);
      svg1.appendChild(svgEl("rect", { x: 196, y: y + 3, width: bw, height: 18, rx: 4, fill: b.col }));
      svg1.appendChild(svgEl("text", { x: 492, y: y + 16, fill: b.col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, String(b.val)));
    });
    slot1.appendChild(svg1);

    // SVG 2: Interactive diff_eval_results.py Regression Delta Chart
    var slot2 = document.getElementById("es-diff-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Interactive eval results diff deltas compared against tolerance band");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var zeroX = 330;
    var scaleX = 220; // +/- 0.80 -> 220px
    var tolPx = (tol / 0.8) * scaleX;
    svg2.appendChild(svgEl("rect", { x: zeroX - tolPx, y: 18, width: Math.max(2, tolPx * 2), height: 242, fill: "rgba(58, 214, 242, 0.12)" }));
    svg2.appendChild(svgEl("line", { x1: zeroX, y1: 14, x2: zeroX, y2: 264, stroke: COLORS.cy, "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
    svg2.appendChild(svgEl("text", { x: zeroX, y: 12, fill: COLORS.cy, "font-size": 9.5, "text-anchor": "middle", "font-family": "monospace" }, "0 (tol=+/-" + tol.toFixed(2) + ")"));

    diffRes.forEach(function (d, idx) {
      var y = 24 + idx * 24;
      var col = d.status === "improved" ? COLORS.em : (d.status === "regressed" ? COLORS.rd : COLORS.fg3);
      var lbl = d.item.key.replace(/^headline\./, "");
      svg2.appendChild(svgEl("text", { x: 10, y: y + 12, fill: COLORS.fg2, "font-size": 9.5, "font-family": "monospace" }, shortLabel(lbl, 22)));
      var clamped = Math.max(-0.8, Math.min(0.8, d.delta));
      var px = Math.max(4, Math.abs(clamped / 0.8) * scaleX);
      var bx = clamped >= 0 ? zeroX : zeroX - px;
      svg2.appendChild(svgEl("rect", { x: bx, y: y + 3, width: px, height: 12, rx: 3, fill: col }));
      var sign = d.delta >= 0 ? "+" : "";
      svg2.appendChild(svgEl("text", { x: w - 8, y: y + 12, fill: col, "font-size": 9.5, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, sign + d.delta.toFixed(3) + " " + d.status.slice(0, 3).toUpperCase()));
    });
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("es-tbody");
    clearNode(tbody);
    exportRows["eval-run-schema-gate"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "est-empty", "No eval-run or benchmark schema findings match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "est-mono", row.auditor));
        var tdR = el("td");
        tdR.appendChild(el("code", "", row.rule));
        tr.appendChild(tdR);
        var tdT = el("td");
        tdT.appendChild(el("code", "", row.target));
        tr.appendChild(tdT);
        var tdP = el("td");
        tdP.appendChild(el("code", "", row.path));
        tr.appendChild(tdP);
        tr.appendChild(el("td", row.severity === "error" ? "est-tone-err" : "est-tone-warn", row.severity.toUpperCase()));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["eval-run-schema-gate"].push({
          auditor: row.auditor,
          rule: row.rule,
          target: row.target,
          path: row.path,
          severity: row.severity,
          detail: row.detail
        });
      });
    }

    // Table 2: Auditor rollup
    var rbody = document.getElementById("es-rollup-tbody");
    clearNode(rbody);
    eg.auditors.forEach(function (a) {
      var tr = el("tr");
      tr.appendChild(el("td", "est-mono", a.id));
      var tdS = el("td");
      tdS.appendChild(el("code", "", a.script));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "est-mono", a.checked));
      tr.appendChild(el("td", a.findings === 0 ? "est-tone-ok" : "est-tone-err", String(a.findings)));
      tr.appendChild(el("td", a.rc === 0 ? "est-tone-ok" : "est-tone-warn", "rc=" + a.rc));
      rbody.appendChild(tr);
    });
  }

  /* ================= VIEW 02: JSON Precision, JSONL Record & Markdown Hygiene Matrix ================= */
  function renderHygieneMatrix() {
    var hm = DATA.hygiene_matrix;
    var q = state.jmSearch.trim().toLowerCase();
    var decCap = state.jmDecCap;

    var filtered = hm.findings.filter(function (row) {
      if (state.jmFilter !== "all" && row.auditor !== state.jmFilter) {
        return false;
      }
      if (q && (row.auditor + " " + row.kind + " " + row.file + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var topFiles = hm.precision.top_files;
    var breaching = topFiles.filter(function (f) {
      return f.kind === "parse_error" || f.max_decimals > decCap;
    }).length;

    var badge = document.getElementById("jm-status-badge");
    if (badge) {
      badge.textContent = "CAP " + decCap + "d -> " + breaching + "/" + topFiles.length + " TOP FILES BREACH";
    }

    var kpis = document.getElementById("jm-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(hm.precision.violations_total.toLocaleString(), "runs/ precision findings (>6d)", "est-kpi-val--am"));
    kpis.appendChild(makeKpi(hm.jsonl.files + " files / " + hm.jsonl.violations_total + " err", "JSONL records (" + hm.jsonl.records + " recs)", "est-kpi-val--pu"));
    kpis.appendChild(makeKpi(hm.md_link_rel.markdown_links + " / 0 err", "MD link rel & scheme (rc=0)", "est-kpi-val--ok"));
    kpis.appendChild(makeKpi(hm.md_code_blocks.violations_total + " code / " + hm.md_tables.violations_total + " tbl", "MD code blocks & pipe tables", "est-kpi-val--cy"));

    // SVG 3: Top Precision-Noise Files vs Interactive Decimal Cap
    var slot1 = document.getElementById("jm-precision-svg");
    clearNode(slot1);
    var w = 560;
    var h = 276;
    var svg1 = makeSvgRoot(w, h, "Top JSON precision-noise files max fractional digits compared to interactive decimal cap");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 192;
    var plotW = 290;
    var maxDec = 18;
    var topRows = topFiles.slice(0, 8);
    topRows.forEach(function (f, idx) {
      var y = 24 + idx * 30;
      var over = f.kind === "parse_error" || f.max_decimals > decCap;
      var col = over ? COLORS.rd : COLORS.em;
      svg1.appendChild(svgEl("text", { x: left - 8, y: y + 14, fill: COLORS.fg2, "font-size": 9.8, "text-anchor": "end", "font-family": "monospace" }, shortLabel(f.file, 26)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: plotW, height: 16, rx: 4, fill: COLORS.panel }));
      var dVal = f.max_decimals || 0;
      var bw = Math.max(6, (Math.min(dVal, maxDec) / maxDec) * plotW);
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw, height: 16, rx: 4, fill: col }));
      svg1.appendChild(svgEl("text", { x: left + plotW + 8, y: y + 14, fill: col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, dVal + "d (" + f.violations + ")"));
    });

    var capX = left + (Math.min(decCap, maxDec) / maxDec) * plotW;
    svg1.appendChild(svgEl("line", { x1: capX, y1: 16, x2: capX, y2: 266, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(capX + 5, w - 70), y: 14, fill: COLORS.cy, "font-size": 10, "font-family": "monospace" }, "cap=" + decCap + "d"));
    slot1.appendChild(svg1);

    // SVG 4: Repo-Wide JSONL & Markdown Hygiene Matrix
    var slot2 = document.getElementById("jm-md-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Repo-wide JSONL and Markdown hygiene findings across 4 auditors");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var bars2 = [
      { label: "MD link rel (1,636 links)", val: hm.md_link_rel.findings_total, max: 30, col: COLORS.em, tag: "0 CLEAN" },
      { label: "MD code blocks (449 blks)", val: hm.md_code_blocks.violations_total, max: 30, col: COLORS.am, tag: "3 (2 py, 1 json)" },
      { label: "JSONL blank_line (71 files)", val: hm.jsonl.by_kind.blank_line || 0, max: 30, col: COLORS.pu, tag: "8 blank lines" },
      { label: "JSONL parse_error (fixtures)", val: hm.jsonl.by_kind.parse_error || 0, max: 30, col: COLORS.rd, tag: "7 parse err" },
      { label: "MD table column_mismatch", val: hm.md_tables.by_kind.column_mismatch || 0, max: 30, col: COLORS.rd, tag: "21 col mismatch" },
      { label: "MD table delimiter_mismatch", val: hm.md_tables.by_kind.delimiter_mismatch || 0, max: 30, col: COLORS.am, tag: "1 delim" }
    ];

    bars2.forEach(function (b, idx) {
      var y = 20 + idx * 41;
      svg2.appendChild(svgEl("text", { x: 14, y: y + 16, fill: COLORS.fg2, "font-size": 10.5, "font-family": "sans-serif" }, b.label));
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 3, width: 224, height: 18, rx: 4, fill: COLORS.panel }));
      var bw = b.val === 0 ? 4 : Math.max(8, (b.val / b.max) * 224);
      svg2.appendChild(svgEl("rect", { x: 204, y: y + 3, width: bw, height: 18, rx: 4, fill: b.col }));
      svg2.appendChild(svgEl("text", { x: 436, y: y + 16, fill: b.col, "font-size": 10, "font-weight": "700", "font-family": "monospace" }, b.tag));
    });
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("jm-tbody");
    clearNode(tbody);
    exportRows["json-md-hygiene-matrix"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "est-empty", "No JSONL or Markdown hygiene findings match the current filter.");
      tdE.setAttribute("colspan", "6");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "est-mono", row.auditor));
        var tdK = el("td");
        tdK.appendChild(el("code", "", row.kind));
        tr.appendChild(tdK);
        var tdF = el("td");
        tdF.appendChild(el("code", "", row.file));
        tr.appendChild(tdF);
        tr.appendChild(el("td", "est-mono", row.line ? String(row.line) : "-"));
        tr.appendChild(el("td", row.count === 0 ? "est-tone-ok" : "est-tone-warn", String(row.count)));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["json-md-hygiene-matrix"].push({
          auditor: row.auditor,
          kind: row.kind,
          file: row.file,
          line: row.line,
          count: row.count,
          detail: row.detail
        });
      });
    }

    // Table 2: Rollup
    var rbody = document.getElementById("jm-rollup-tbody");
    clearNode(rbody);
    hm.auditors.forEach(function (a) {
      var tr = el("tr");
      tr.appendChild(el("td", "est-mono", a.id));
      var tdS = el("td");
      tdS.appendChild(el("code", "", a.script));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "est-mono", a.checked));
      tr.appendChild(el("td", a.findings === 0 ? "est-tone-ok" : "est-tone-err", String(a.findings)));
      tr.appendChild(el("td", a.rc === 0 ? "est-tone-ok" : "est-tone-warn", "rc=" + a.rc));
      rbody.appendChild(tr);
    });
  }

  /* ================= VIEW 03: Transcript, Chapter-Cue, Flagship & Video Coverage Deck ================= */
  function renderTranscriptVideoDeck() {
    var tv = DATA.transcript_video_deck;
    var q = state.tvSearch.trim().toLowerCase();
    var wpm = state.tvWpm;
    var slotLimit = tv.transcript_audit.slot_s + tv.transcript_audit.slot_tolerance_s;

    var filtered = tv.rows.filter(function (row) {
      if (state.tvFilter !== "all" && row.category !== state.tvFilter) {
        return false;
      }
      if (q && (row.category + " " + row.target + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var trEntries = tv.transcript_audit.entries.map(function (e) {
      var est = (e.words / wpm) * 60.0;
      return { entry: e, est: est, fits: est <= slotLimit };
    });
    var fitCount = trEntries.filter(function (x) { return x.fits; }).length;

    var badge = document.getElementById("tv-status-badge");
    if (badge) {
      badge.textContent = wpm + " WPM -> " + fitCount + "/" + trEntries.length + " FIT 30S";
    }

    var kpis = document.getElementById("tv-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(fitCount + " / " + trEntries.length + " fit", "30s transcripts @ " + wpm + " WPM", fitCount === trEntries.length ? "est-kpi-val--ok" : "est-kpi-val--rd"));
    kpis.appendChild(makeKpi(tv.chapter_cue.n_clean + " / " + tv.chapter_cue.n_files + " VTT", "Clean chapter-cue files (33 cues)", "est-kpi-val--cy"));
    kpis.appendChild(makeKpi(tv.flagship_coverage.targets_with_card + " / " + tv.flagship_coverage.targets_audited, "Flagship cards (12/12 explainers)", "est-kpi-val--ok"));
    kpis.appendChild(makeKpi(tv.video_deepdive.cards_with_video_trigger + " / " + tv.video_deepdive.cards_audited, "Video triggers (50/50 deep-dives)", "est-kpi-val--am"));

    // SVG 5: 30s Transcript Slot Fit vs WPM
    var slot1 = document.getElementById("tv-slot-svg");
    clearNode(slot1);
    var w = 560;
    var h = 276;
    var svg1 = makeSvgRoot(w, h, "Estimated reading duration in seconds for 3 explainer transcripts at interactive WPM");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 136;
    var plotW = 330;
    var maxSec = 40;
    [0, 10, 20, 30, 40].forEach(function (tick) {
      var tx = left + (tick / maxSec) * plotW;
      svg1.appendChild(svgEl("line", { x1: tx, y1: 28, x2: tx, y2: 244, stroke: COLORS.grid, "stroke-width": 1 }));
      svg1.appendChild(svgEl("text", { x: tx, y: 262, fill: COLORS.fg3, "font-size": 10, "text-anchor": "middle", "font-family": "monospace" }, tick + "s"));
    });

    trEntries.forEach(function (x, idx) {
      var y = 44 + idx * 66;
      var col = x.fits ? COLORS.em : COLORS.rd;
      svg1.appendChild(svgEl("text", { x: left - 10, y: y + 18, fill: COLORS.fg2, "font-size": 11, "text-anchor": "end", "font-family": "monospace" }, x.entry.slug));
      svg1.appendChild(svgEl("text", { x: left - 10, y: y + 34, fill: COLORS.fg3, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, x.entry.words + "w · FK " + x.entry.flesch_ease));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 4, width: plotW, height: 28, rx: 6, fill: COLORS.panel }));
      var bw = Math.min(plotW, (x.est / maxSec) * plotW);
      svg1.appendChild(svgEl("rect", { x: left, y: y + 4, width: bw, height: 28, rx: 6, fill: col }));
      svg1.appendChild(svgEl("text", { x: left + plotW + 8, y: y + 22, fill: col, "font-size": 11, "font-weight": "700", "font-family": "monospace" }, x.est.toFixed(1) + "s"));
    });

    var slotX = left + (30 / maxSec) * plotW;
    var tolX = left + (slotLimit / maxSec) * plotW;
    svg1.appendChild(svgEl("line", { x1: slotX, y1: 24, x2: slotX, y2: 246, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("line", { x1: tolX, y1: 24, x2: tolX, y2: 246, stroke: COLORS.am, "stroke-width": 1.5, "stroke-dasharray": "2,3" }));
    svg1.appendChild(svgEl("text", { x: slotX - 4, y: 18, fill: COLORS.cy, "font-size": 9.5, "text-anchor": "end", "font-family": "monospace" }, "30s slot"));
    svg1.appendChild(svgEl("text", { x: tolX + 4, y: 18, fill: COLORS.am, "font-size": 9.5, "font-family": "monospace" }, "32s max"));
    slot1.appendChild(svg1);

    // SVG 6: Chapter-Cue Findings & Flagship/Video Coverage
    var slot2 = document.getElementById("tv-coverage-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Chapter-cue finding distribution and flagship explainer and video coverage rates");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var items2 = [
      { label: "Flagship explainers (12/12)", val: 100, col: COLORS.em, tag: "12/12 (100%)" },
      { label: "Index deep-dive targets (50/50)", val: 100, col: COLORS.em, tag: "50/50 (100%)" },
      { label: "Flagship index cards (11/12)", val: 91.7, col: COLORS.cy, tag: "11/12 (91.7%)" },
      { label: "Clean VTT chapter files (5/8)", val: 62.5, col: COLORS.am, tag: "5/8 (25 fix err)" },
      { label: "Index video triggers (14/50)", val: 28.0, col: COLORS.pu, tag: "14/50 (36 static)" },
      { label: "Transcript target-kw hits", val: 50.0, col: COLORS.cy, tag: "5/10 fixture kw" }
    ];

    items2.forEach(function (it, idx) {
      var y = 20 + idx * 41;
      svg2.appendChild(svgEl("text", { x: 14, y: y + 16, fill: COLORS.fg2, "font-size": 10.2, "font-family": "sans-serif" }, it.label));
      svg2.appendChild(svgEl("rect", { x: 214, y: y + 3, width: 224, height: 18, rx: 4, fill: COLORS.panel }));
      var bw = Math.max(8, (it.val / 100) * 224);
      svg2.appendChild(svgEl("rect", { x: 214, y: y + 3, width: bw, height: 18, rx: 4, fill: it.col }));
      svg2.appendChild(svgEl("text", { x: 446, y: y + 16, fill: it.col, "font-size": 9.8, "font-weight": "700", "font-family": "monospace" }, it.tag));
    });
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("tv-tbody");
    clearNode(tbody);
    exportRows["transcript-video-coverage-deck"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "est-empty", "No transcript, VTT, or video coverage rows match the current filter.");
      tdE.setAttribute("colspan", "5");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "est-mono", row.category));
        var tdT = el("td");
        tdT.appendChild(el("code", "", row.target));
        tr.appendChild(tdT);
        tr.appendChild(el("td", row.status === "clean" ? "est-tone-ok" : "est-tone-warn", row.status.toUpperCase()));
        tr.appendChild(el("td", "est-mono", row.metric));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["transcript-video-coverage-deck"].push({
          category: row.category,
          target: row.target,
          status: row.status,
          metric: row.metric,
          detail: row.detail
        });
      });
    }

    // Table 2: Rollup
    var rbody = document.getElementById("tv-rollup-tbody");
    clearNode(rbody);
    tv.auditors.forEach(function (a) {
      var tr = el("tr");
      tr.appendChild(el("td", "est-mono", a.id));
      var tdS = el("td");
      tdS.appendChild(el("code", "", a.script));
      tr.appendChild(tdS);
      tr.appendChild(el("td", "est-mono", a.checked));
      tr.appendChild(el("td", a.findings === 0 ? "est-tone-ok" : "est-tone-warn", String(a.findings)));
      tr.appendChild(el("td", a.rc === 0 ? "est-tone-ok" : "est-tone-warn", "rc=" + a.rc));
      rbody.appendChild(tr);
    });
  }

  /* ================= VIEW 04: Interactive Judge-Drift, KV-SLO & Portfolio-Shots Explorer ================= */
  function renderJudgeKvShots() {
    var jk = DATA.judge_kv_shots;
    var kv = jk.kv_slo;
    var jd = jk.judge_drift;
    var ps = jk.portfolio_shots;
    var q = state.jkSearch.trim().toLowerCase();
    var ttftSlo = state.jkTtftSlo;

    var filtered = jk.rows.filter(function (row) {
      if (state.jkFilter !== "all" && row.surface !== state.jkFilter) {
        return false;
      }
      if (q && (row.surface + " " + row.item + " " + row.metric + " " + row.detail).toLowerCase().indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    var ttftViol = kv.rows.filter(function (r) { return r.ttft_ms > ttftSlo; }).length;
    var badge = document.getElementById("jk-status-badge");
    if (badge) {
      badge.textContent = "TTFT SLO " + ttftSlo + "ms -> " + ttftViol + "/" + kv.rows.length + " VIOL";
    }

    var kpis = document.getElementById("jk-kpis");
    clearNode(kpis);
    kpis.appendChild(makeKpi(ttftViol + " / " + kv.rows.length + " TTFT", "Breaching " + ttftSlo + "ms SLO (" + kv.summary.tpot_violations + " TPOT)", ttftViol > 0 ? "est-kpi-val--rd" : "est-kpi-val--ok"));
    kpis.appendChild(makeKpi("alpha " + jd.reliability.alpha.toFixed(3), "Judge-Drift BLOCK (" + (jd.position_flip_rate * 100).toFixed(1) + "% flips)", "est-kpi-val--am"));
    kpis.appendChild(makeKpi("80.0% -> 23.6%", "KV prefix-hit decay (bucket 1..4)", "est-kpi-val--pu"));
    kpis.appendChild(makeKpi(ps.og_sample_clean + "/" + ps.og_sample_count + " OG / " + ps.default_findings + " F", "OG cards clean · runs/ 48 PNGs", "est-kpi-val--cy"));

    // SVG 7: KV-SLO 14-Request TTFT Envelope vs Interactive SLO Line
    var slot1 = document.getElementById("jk-kv-svg");
    clearNode(slot1);
    var w = 560;
    var h = 276;
    var svg1 = makeSvgRoot(w, h, "KV-SLO 14 live request TTFT latency bars compared against interactive TTFT SLO line");
    svg1.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var left = 112;
    var plotW = 368;
    var maxMs = 700;
    kv.rows.forEach(function (r, idx) {
      var y = 20 + idx * 17.5;
      var over = r.ttft_ms > ttftSlo;
      var col = over ? COLORS.rd : (r.pressure_warning ? COLORS.am : COLORS.em);
      svg1.appendChild(svgEl("text", { x: left - 6, y: y + 11, fill: COLORS.fg2, "font-size": 9, "text-anchor": "end", "font-family": "monospace" }, r.request_id + " " + r.host.slice(0, 7)));
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: plotW, height: 11, rx: 3, fill: COLORS.panel }));
      var bw = Math.max(5, (Math.min(r.ttft_ms, maxMs) / maxMs) * plotW);
      svg1.appendChild(svgEl("rect", { x: left, y: y + 2, width: bw, height: 11, rx: 3, fill: col }));
      svg1.appendChild(svgEl("text", { x: left + plotW + 6, y: y + 11, fill: col, "font-size": 8.8, "font-weight": "700", "font-family": "monospace" }, r.ttft_ms.toFixed(0) + "ms"));
    });

    var sloX = left + (Math.min(ttftSlo, maxMs) / maxMs) * plotW;
    svg1.appendChild(svgEl("line", { x1: sloX, y1: 14, x2: sloX, y2: 266, stroke: COLORS.cy, "stroke-width": 2, "stroke-dasharray": "4,3" }));
    svg1.appendChild(svgEl("text", { x: Math.min(sloX + 4, w - 80), y: 13, fill: COLORS.cy, "font-size": 9.5, "font-family": "monospace" }, "SLO=" + ttftSlo + "ms"));
    slot1.appendChild(svg1);

    // SVG 8: Judge-Drift Pairwise Kappa & Rubric Alpha
    var slot2 = document.getElementById("jk-judge-svg");
    clearNode(slot2);
    var svg2 = makeSvgRoot(w, h, "Judge-drift pairwise Cohen kappa and Krippendorff alpha across rubric order variants");
    svg2.appendChild(svgEl("rect", { x: 0, y: 0, width: w, height: h, fill: COLORS.bg }));

    var jRows = [];
    jd.agreement.forEach(function (a) {
      jRows.push({ label: a.rater_a.slice(0, 6) + " vs " + a.rater_b.slice(0, 11), val: a.kappa, tag: "k=" + a.kappa.toFixed(3) });
    });
    jd.rubrics.forEach(function (r) {
      jRows.push({ label: "rubric: " + r.variant, val: r.alpha, tag: "a=" + r.alpha.toFixed(3) });
    });

    var zX = 338; // maps [-1, +1] -> [208, 468], span 130px each side
    var span = 130;
    svg2.appendChild(svgEl("line", { x1: zX, y1: 18, x2: zX, y2: 256, stroke: COLORS.grid, "stroke-width": 1.5 }));
    var okX = zX + 0.6 * span;
    svg2.appendChild(svgEl("line", { x1: okX, y1: 18, x2: okX, y2: 256, stroke: COLORS.em, "stroke-width": 1.5, "stroke-dasharray": "3,3" }));
    svg2.appendChild(svgEl("text", { x: zX, y: 13, fill: COLORS.fg3, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "0.0"));
    svg2.appendChild(svgEl("text", { x: okX, y: 13, fill: COLORS.em, "font-size": 9, "text-anchor": "middle", "font-family": "monospace" }, "+0.60"));

    jRows.forEach(function (jr, idx) {
      var y = 26 + idx * 33;
      var col = jr.val >= 0.6 ? COLORS.em : (jr.val >= 0.4 ? COLORS.am : COLORS.rd);
      svg2.appendChild(svgEl("text", { x: 12, y: y + 14, fill: COLORS.fg2, "font-size": 10, "font-family": "monospace" }, jr.label));
      var cVal = Math.max(-1, Math.min(1, jr.val));
      var px = Math.max(4, Math.abs(cVal) * span);
      var bx = cVal >= 0 ? zX : zX - px;
      svg2.appendChild(svgEl("rect", { x: bx, y: y + 3, width: px, height: 16, rx: 4, fill: col }));
      svg2.appendChild(svgEl("text", { x: w - 8, y: y + 14, fill: col, "font-size": 10, "font-weight": "700", "text-anchor": "end", "font-family": "monospace" }, jr.tag));
    });
    slot2.appendChild(svg2);

    // Table 1
    var tbody = document.getElementById("jk-tbody");
    clearNode(tbody);
    exportRows["judge-kv-shots-explorer"] = [];
    if (!filtered.length) {
      var trE = el("tr");
      var tdE = el("td", "est-empty", "No Judge-Drift, KV-SLO, or Portfolio-Shots rows match the current filter.");
      tdE.setAttribute("colspan", "5");
      trE.appendChild(tdE);
      tbody.appendChild(trE);
    } else {
      filtered.forEach(function (row) {
        var tr = el("tr");
        tr.appendChild(el("td", "est-mono", row.surface));
        var tdI = el("td");
        tdI.appendChild(el("code", "", row.item));
        tr.appendChild(tdI);
        var cls = row.status === "clean" ? "est-tone-ok" : (row.status === "warn" ? "est-tone-warn" : "est-tone-err");
        tr.appendChild(el("td", cls, row.status.toUpperCase()));
        tr.appendChild(el("td", "est-mono", row.metric));
        tr.appendChild(el("td", "", row.detail));
        tbody.appendChild(tr);

        exportRows["judge-kv-shots-explorer"].push({
          surface: row.surface,
          item: row.item,
          status: row.status,
          metric: row.metric,
          detail: row.detail
        });
      });
    }
  }

  function renderCliDeck() {
    var grid = document.getElementById("jk-cli-grid");
    var tbody = document.getElementById("jk-scripts-tbody");
    clearNode(grid);
    clearNode(tbody);

    DATA.scripts.forEach(function (s) {
      var card = el("article", "est-cli-card");
      var top = el("div", "est-cli-top");
      top.appendChild(el("span", "est-cli-name", s.name));
      top.appendChild(el("span", "est-cli-meta", s.lines + "L · rc=" + s.rc));
      card.appendChild(top);
      card.appendChild(el("p", "est-cli-desc", s.summary));
      card.appendChild(el("pre", "est-cli-cmd", s.cmd));

      var btn = el("button", "est-cli-copy", "Copy read-only command");
      btn.setAttribute("type", "button");
      btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(s.cmd).then(function () {
            btn.textContent = "Copied (" + s.name + ")";
            announce("jk-status", "Copied read-only CLI command for " + s.name);
          }).catch(function () {
            announce("jk-status", "Clipboard unavailable; select command text directly.");
          });
        } else {
          announce("jk-status", "Command ready: " + s.cmd);
        }
      });
      card.appendChild(btn);
      grid.appendChild(card);

      var tr = el("tr");
      var tdN = el("td");
      tdN.appendChild(el("code", "", s.name));
      tr.appendChild(tdN);
      tr.appendChild(el("td", "est-mono", s.group));
      tr.appendChild(el("td", "est-mono", s.lines + " / " + s.bytes.toLocaleString()));
      tr.appendChild(el("td", s.rc === 0 ? "est-tone-ok" : "est-tone-warn", "rc=" + s.rc));
      tr.appendChild(el("td", "", s.summary));
      tbody.appendChild(tr);
    });
  }

  /* ================= Tabs & Exports ================= */
  function activateTab(tabId, focusTab) {
    state.activeTab = tabId;
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (tab) {
      var isSel = tab.getAttribute("data-tab") === tabId;
      tab.setAttribute("aria-selected", isSel ? "true" : "false");
      tab.setAttribute("tabindex", isSel ? "0" : "-1");
      var panelId = tab.getAttribute("aria-controls");
      var panel = panelId ? document.getElementById(panelId) : null;
      if (panel) {
        if (isSel) {
          panel.removeAttribute("hidden");
        } else {
          panel.setAttribute("hidden", "");
        }
      }
      if (isSel && focusTab) {
        tab.focus();
      }
    });
  }

  function bindTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (tab, idx) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-tab"), false);
      });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = idx;
        if (ev.key === "ArrowRight") {
          nextIdx = (idx + 1) % tabs.length;
        } else if (ev.key === "ArrowLeft") {
          nextIdx = (idx - 1 + tabs.length) % tabs.length;
        } else if (ev.key === "Home") {
          nextIdx = 0;
        } else if (ev.key === "End") {
          nextIdx = tabs.length - 1;
        } else {
          return;
        }
        ev.preventDefault();
        activateTab(tabs[nextIdx].getAttribute("data-tab"), true);
      });
    });
  }

  function bindExports() {
    var statusMap = {
      "eval-run-schema-gate": "es-status",
      "json-md-hygiene-matrix": "jm-status",
      "transcript-video-coverage-deck": "tv-status",
      "judge-kv-shots-explorer": "jk-status"
    };
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-export]"));
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var fmt = btn.getAttribute("data-export");
        var lab = btn.getAttribute("data-lab");
        var rows = exportRows[lab] || [];
        var sid = statusMap[lab] || "es-status";
        if (!rows.length) {
          announce(sid, "No rows to export under current filter.");
          return;
        }
        if (fmt === "json") {
          downloadBlob("pf44-" + lab + ".json", JSON.stringify(rows, null, 2), "application/json");
          announce(sid, "Exported " + rows.length + " rows as JSON.");
        } else {
          var cols = Object.keys(rows[0]);
          var lines = [cols.map(safeCsvCell).join(",")];
          rows.forEach(function (r) {
            lines.push(cols.map(function (c) { return safeCsvCell(r[c]); }).join(","));
          });
          downloadBlob("pf44-" + lab + ".csv", lines.join("\n") + "\n", "text/csv;charset=utf-8");
          announce(sid, "Exported " + rows.length + " formula-safe CSV rows.");
        }
      });
    });
  }

  function bindControls() {
    bindChipGroup("data-es-filter", "esFilter", renderEvalSchemaGate);
    bindChipGroup("data-jm-filter", "jmFilter", renderHygieneMatrix);
    bindChipGroup("data-tv-filter", "tvFilter", renderTranscriptVideoDeck);
    bindChipGroup("data-jk-filter", "jkFilter", renderJudgeKvShots);

    var esSearch = document.getElementById("es-search");
    if (esSearch) {
      esSearch.addEventListener("input", function () {
        state.esSearch = esSearch.value;
        renderEvalSchemaGate();
      });
    }
    var esTol = document.getElementById("es-tol-slider");
    var esTolVal = document.getElementById("es-tol-val");
    if (esTol) {
      esTol.addEventListener("input", function () {
        state.esTol = parseFloat(esTol.value);
        if (esTolVal) {
          esTolVal.textContent = state.esTol.toFixed(2);
        }
        renderEvalSchemaGate();
      });
    }

    var jmSearch = document.getElementById("jm-search");
    if (jmSearch) {
      jmSearch.addEventListener("input", function () {
        state.jmSearch = jmSearch.value;
        renderHygieneMatrix();
      });
    }
    var jmDec = document.getElementById("jm-dec-slider");
    var jmDecVal = document.getElementById("jm-dec-val");
    if (jmDec) {
      jmDec.addEventListener("input", function () {
        state.jmDecCap = parseInt(jmDec.value, 10);
        if (jmDecVal) {
          jmDecVal.textContent = state.jmDecCap + " decimals";
        }
        renderHygieneMatrix();
      });
    }

    var tvSearch = document.getElementById("tv-search");
    if (tvSearch) {
      tvSearch.addEventListener("input", function () {
        state.tvSearch = tvSearch.value;
        renderTranscriptVideoDeck();
      });
    }
    var tvWpm = document.getElementById("tv-wpm-slider");
    var tvWpmVal = document.getElementById("tv-wpm-val");
    if (tvWpm) {
      tvWpm.addEventListener("input", function () {
        state.tvWpm = parseInt(tvWpm.value, 10);
        if (tvWpmVal) {
          tvWpmVal.textContent = state.tvWpm + " WPM";
        }
        renderTranscriptVideoDeck();
      });
    }

    var jkSearch = document.getElementById("jk-search");
    if (jkSearch) {
      jkSearch.addEventListener("input", function () {
        state.jkSearch = jkSearch.value;
        renderJudgeKvShots();
      });
    }
    var jkTtft = document.getElementById("jk-ttft-slider");
    var jkTtftVal = document.getElementById("jk-ttft-val");
    if (jkTtft) {
      jkTtft.addEventListener("input", function () {
        state.jkTtftSlo = parseInt(jkTtft.value, 10);
        if (jkTtftVal) {
          jkTtftVal.textContent = state.jkTtftSlo + " ms";
        }
        renderJudgeKvShots();
      });
    }
  }

  function init() {
    bindTabs();
    bindExports();
    bindControls();
    renderEvalSchemaGate();
    renderHygieneMatrix();
    renderTranscriptVideoDeck();
    renderJudgeKvShots();
    renderCliDeck();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
