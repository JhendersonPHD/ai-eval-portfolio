/* ===========================================================================
   release-gate-sim.js — Zero-CDN interactive CI release-readiness gate
   controller for site/release-gate-sim.html (PF-10 / W25-2).
   Pure DOM + inline SVG + Blob JSON/CSV/YAML export. No network calls.
   =========================================================================== */
(function () {
  "use strict";

  const DATA = window.RELEASE_GATE_SIM_DATA;
  if (!DATA) return;

  const SVG_NS = "http://www.w3.org/2000/svg";

  const DEFAULTS = {
    minAcc: 0.05,
    maxLatMs: 100,
    maxCostPct: 35,
    maxSpread: 10.0,
    zeroLeak: true,
    blockMasked: false,
    allowWaived: true,
    simCleanSplit: false,
    simCleanRelease: false,
    rw: { accuracy: 1, latency: 0, cost: 3, format: 0 },
    selectedTask: "hallucination_rate",
    selectedModel: "gpt-fixture-c",
    selectedTrace: "agent-debate",
    selectedSuite: "adversarial-redteam",
  };

  const state = Object.assign({}, DEFAULTS, { rw: Object.assign({}, DEFAULTS.rw) });

  function el(id) {
    return document.getElementById(id);
  }

  function esc(val) {
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtSigned(n, digits) {
    const fixed = Number(n).toFixed(digits);
    return Number(n) > 0 ? "+" + fixed : fixed;
  }

  function setStatus(id, msg) {
    const node = el(id);
    if (!node) return;
    node.textContent = msg;
    window.clearTimeout(node._rgsTimer);
    node._rgsTimer = window.setTimeout(function () {
      node.textContent = "";
    }, 3400);
  }

  function downloadBlob(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  function csvCell(v) {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  function toCsv(headers, rows) {
    const lines = [headers.map(csvCell).join(",")];
    rows.forEach(function (r) {
      lines.push(r.map(csvCell).join(","));
    });
    return lines.join("\n") + "\n";
  }

  function svgOpen(idPrefix, titleText, descText, w, h) {
    const tId = idPrefix + "-title";
    const dId = idPrefix + "-desc";
    return (
      '<svg xmlns="' + SVG_NS + '" viewBox="0 0 ' + w + " " + h +
      '" role="img" aria-labelledby="' + esc(tId) + " " + esc(dId) + '">' +
      '<title id="' + esc(tId) + '">' + esc(titleText) + "</title>" +
      '<desc id="' + esc(dId) + '">' + esc(descText) + "</desc>"
    );
  }

  function setPressedGroup(selector, attr, val) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute(attr) === String(val) ? "true" : "false");
    });
  }

  /* =========================================================================
     Policy Evaluation Engine (Deterministic SHIP / HOLD / BLOCK)
     ========================================================================= */
  function evaluatePolicy() {
    const wf = DATA.benchmark_waterfall;
    const sv = DATA.seed_variance;
    const tl = DATA.trace_latency;
    const cb = DATA.cost_breakdown;
    const sl = DATA.split_leakage;
    const cs = DATA.contamination_spans;
    const rg = DATA.release_gate;

    const effectiveLeaked = state.simCleanSplit ? 0 : sl.leaked.length;
    const effectiveRegressed = state.simCleanRelease ? 0 : wf.n_regressed;
    const effectiveWaived = state.simCleanRelease ? 0 : rg.counts.blocking_waived;

    const latDeltaMs = tl.candidate_p95_ms - tl.baseline_ref_ms;
    const costDeltaPct = ((cb.grand_total - cb.baseline_budget_usd) / cb.baseline_budget_usd) * 100;
    const widestModel = sv.models.reduce(function (a, b) {
      return b.spread > a.spread ? b : a;
    }, sv.models[0]);

    const checks = [
      {
        id: "split_leakage",
        name: "Zero Split-Leakage Audit",
        status:
          effectiveLeaked === 0
            ? "PASS"
            : state.zeroLeak
              ? "FAIL"
              : "WARN",
        measured: state.simCleanSplit
          ? "0/6 leaked (what-if)"
          : effectiveLeaked + "/" + sl.total_eval + " leaked (" + (sl.overall_rate * 100).toFixed(1) + "%)",
        threshold: state.zeroLeak ? "0 leaked (hard fail)" : "warn only",
        detail:
          effectiveLeaked === 0
            ? "What-if clean split active; zero train/eval overlap simulated."
            : "Exact: " + sl.counts.exact + ", normalized: " + sl.counts.normalized + ", contained: " + sl.counts.contained + "; " + sl.violations.length + " malformed lines.",
      },
      {
        id: "net_delta",
        name: "Benchmark Net Delta Floor",
        status: wf.net_delta >= state.minAcc ? "PASS" : "FAIL",
        measured: fmtSigned(wf.net_delta, 3) + " (" + fmtSigned(wf.net_pct, 1) + "%)",
        threshold: ">= " + fmtSigned(state.minAcc, 3),
        detail: "Baseline " + wf.baseline_total.toFixed(2) + " -> Candidate " + wf.candidate_total.toFixed(2) + " across " + wf.n_tasks + " tasks.",
      },
      {
        id: "masked_regression",
        name: "Masked Task Regression (Trap Law)",
        status:
          effectiveRegressed === 0
            ? "PASS"
            : state.blockMasked
              ? "FAIL"
              : "WARN",
        measured: state.simCleanRelease
          ? "0 regressed (what-if)"
          : effectiveRegressed + " regressed (" + wf.worst.task + " " + fmtSigned(wf.worst.delta, 3) + ")",
        threshold: state.blockMasked ? "0 regressed (blocking)" : "advisory warning",
        detail:
          effectiveRegressed === 0
            ? "What-if resolved masked per-task regression."
            : "Positive net hides " + wf.trap.hidden_magnitude.toFixed(3) + " regression on " + wf.worst.task + ".",
      },
      {
        id: "latency_p95",
        name: "Trace p95 Latency Regression",
        status: latDeltaMs <= state.maxLatMs ? "PASS" : "FAIL",
        measured: "+" + latDeltaMs.toFixed(0) + " ms (" + tl.candidate_p95_ms.toFixed(0) + " vs " + tl.baseline_ref_ms.toFixed(0) + " ms ref)",
        threshold: "<= +" + state.maxLatMs.toFixed(0) + " ms",
        detail: "Candidate trace " + tl.candidate_p95_trace + " vs p50 reference " + tl.baseline_ref_trace + ".",
      },
      {
        id: "cost_budget",
        name: "Eval Cost / 1k Budget Delta",
        status: costDeltaPct <= state.maxCostPct ? "PASS" : "FAIL",
        measured: fmtSigned(costDeltaPct, 1) + "% ($" + cb.grand_total.toFixed(2) + " vs $" + cb.baseline_budget_usd.toFixed(2) + ")",
        threshold: "<= +" + state.maxCostPct.toFixed(0) + "%",
        detail: "Judge calls represent $" + cb.component_totals.judge_calls.toFixed(2) + " (" + ((cb.component_totals.judge_calls / cb.grand_total) * 100).toFixed(1) + "% of spend).",
      },
      {
        id: "seed_variance",
        name: "Seed-Variance Spread Ceiling",
        status: widestModel.spread <= state.maxSpread ? "PASS" : "WARN",
        measured: widestModel.model + " spread " + widestModel.spread.toFixed(1) + " pts",
        threshold: "<= " + state.maxSpread.toFixed(1) + " pts",
        detail: "IQR " + widestModel.iqr.toFixed(1) + " across 5 seeds; narrowest model is " + sv.narrowest_spread_model + " (0.0 pts).",
      },
      {
        id: "release_waiver",
        name: "Release Checklist & Contamination",
        status:
          effectiveWaived === 0
            ? "PASS"
            : state.allowWaived
              ? "WARN"
              : "FAIL",
        measured: state.simCleanRelease
          ? "0 waivers (what-if) · contam " + cs.summary.contaminated + "/" + cs.max_contaminated
          : effectiveWaived + " waived · contam " + cs.summary.contaminated + "/" + cs.max_contaminated,
        threshold: state.allowWaived ? "signed waiver allowed" : "0 waivers",
        detail:
          effectiveWaived === 0
            ? "What-if resolved waived defect; contamination gate PASS (" + cs.summary.contaminated + " <= " + cs.max_contaminated + ")."
            : "Signed waiver on no-crit-defects (exp 2027-01-09); contamination pairs " + cs.summary.contaminated + " <= " + cs.max_contaminated + ".",
      },
    ];

    const fails = checks.filter(function (c) { return c.status === "FAIL"; });
    const warns = checks.filter(function (c) { return c.status === "WARN"; });

    let verdict = "SHIP";
    let reason = "All " + checks.length + " checks PASS with zero hard failures or active warnings.";
    if (fails.length > 0) {
      verdict = "BLOCK";
      reason =
        fails.length + " blocking gate" + (fails.length === 1 ? "" : "s") +
        " failed (" + fails.map(function (c) { return c.name; }).join(", ") + ")" +
        (warns.length ? "; " + warns.length + " warning(s) also active." : ".");
    } else if (warns.length > 0) {
      verdict = "HOLD";
      reason =
        "0 blocking failures, " + warns.length + " warning" + (warns.length === 1 ? "" : "s") +
        " require review (" + warns.map(function (c) { return c.name; }).join(", ") + ").";
    }

    return {
      verdict: verdict,
      reason: reason,
      checks: checks,
      fails: fails,
      warns: warns,
      latDeltaMs: latDeltaMs,
      costDeltaPct: costDeltaPct,
      widestModel: widestModel,
      whatIfActive: state.simCleanSplit || state.simCleanRelease,
    };
  }

  /* =========================================================================
     Rubric Sensitivity Math (exact normalized composite + competition rank)
     ========================================================================= */
  function computeRubric() {
    const rs = DATA.rubric_sensitivity;
    const baseW = rs.scenarios.baseline.weights_normalised;
    const sumRaw = rs.criteria.reduce(function (s, k) { return s + state.rw[k]; }, 0);
    const altW = {};
    rs.criteria.forEach(function (k) {
      altW[k] = sumRaw > 0 ? state.rw[k] / sumRaw : 0.25;
    });

    const rows = rs.models.map(function (m) {
      let compB = 0;
      let compA = 0;
      rs.criteria.forEach(function (k) {
        compB += baseW[k] * m.scores[k];
        compA += altW[k] * m.scores[k];
      });
      return {
        model: m.model,
        scores: m.scores,
        composite_baseline: Math.round(compB * 10000) / 10000,
        composite_alt: Math.round(compA * 10000) / 10000,
        delta_composite: Math.round((compA - compB) * 10000) / 10000,
      };
    });

    function assignRanks(arr, key) {
      const sorted = arr.slice().sort(function (a, b) { return b[key] - a[key]; });
      sorted.forEach(function (item, idx) {
        if (idx > 0 && sorted[idx - 1][key] === item[key]) {
          item._rankTmp = sorted[idx - 1]._rankTmp;
        } else {
          item._rankTmp = idx + 1;
        }
      });
      return arr.map(function (item) { return item._rankTmp; });
    }

    const ranksB = assignRanks(rows, "composite_baseline");
    const ranksA = assignRanks(rows, "composite_alt");
    let maxShift = 0;
    rows.forEach(function (r, idx) {
      r.rank_baseline = ranksB[idx];
      r.rank_alt = ranksA[idx];
      r.shift = r.rank_baseline - r.rank_alt;
      r.band = r.shift > 0 ? "improved" : r.shift < 0 ? "regressed" : "unchanged";
      if (Math.abs(r.shift) > maxShift) maxShift = Math.abs(r.shift);
      delete r._rankTmp;
    });

    return { altW: altW, rows: rows, maxShift: maxShift, zeroSum: sumRaw === 0 };
  }

  /* =========================================================================
     Renderers: Policy Deck, 4 SVG Panels, Governance Table, YAML
     ========================================================================= */
  function renderPolicyDeck(evalRes) {
    el("pol-min-acc-val").textContent = fmtSigned(state.minAcc, 3);
    el("pol-max-lat-val").textContent = "+" + state.maxLatMs.toFixed(0) + " ms";
    el("pol-max-cost-val").textContent = "+" + state.maxCostPct.toFixed(0) + "%";
    el("pol-max-spread-val").textContent = state.maxSpread.toFixed(1) + " pts";

    const banner = el("rgs-verdict-banner");
    banner.setAttribute("data-verdict", evalRes.verdict);
    el("rgs-verdict-badge").textContent = evalRes.verdict;
    el("rgs-verdict-reason").textContent = evalRes.reason;
    el("rgs-whatif-pill").hidden = !evalRes.whatIfActive;

    el("rgs-gate-list").innerHTML = evalRes.checks
      .map(function (c) {
        return (
          '<div class="rgs-gate-item" data-status="' + esc(c.status) + '">' +
          '<div class="rgs-gate-info">' +
          "<strong>" + esc(c.name) + "</strong>" +
          "<span>" + esc(c.measured) + " &middot; rule: " + esc(c.threshold) + " &mdash; " + esc(c.detail) + "</span>" +
          "</div>" +
          '<span class="rgs-gate-pill rgs-gate-pill--' + esc(c.status) + '">' + esc(c.status) + "</span>" +
          "</div>"
        );
      })
      .join("");
  }

  function renderWaterfall() {
    const wf = DATA.benchmark_waterfall;
    const W = 900;
    const H = 330;
    const padL = 68;
    const padR = 26;
    const padT = 36;
    const padB = 64;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const reqTotal = wf.baseline_total + state.minAcc;
    const yLo = Math.min(wf.axis.lo, reqTotal - 0.015, 1.94);
    const yHi = Math.max(wf.axis.hi, reqTotal + 0.015, 2.22);
    function yPos(v) {
      return padT + ((yHi - v) / (yHi - yLo)) * plotH;
    }

    const bars = [{ kind: "anchor", label: "baseline", val0: yLo, val1: wf.baseline_total, runAfter: wf.baseline_total, color: "#7c90ad", text: wf.baseline_total.toFixed(2) }];
    wf.tasks.forEach(function (t) {
      const col = t.direction === "improvement" ? "#3ee0a8" : t.direction === "regression" ? "#ff7b89" : "#3ad6f2";
      const glyph = t.glyph === "up" ? "▲" : t.glyph === "down" ? "▼" : "—";
      bars.push({
        kind: "delta",
        label: t.task,
        val0: t.cum_before,
        val1: t.cum_after,
        runAfter: t.cum_after,
        color: col,
        text: glyph + " " + fmtSigned(t.delta, 2),
        task: t,
      });
    });
    bars.push({ kind: "anchor", label: "candidate", val0: yLo, val1: wf.candidate_total, runAfter: wf.candidate_total, color: "#5c769c", text: wf.candidate_total.toFixed(2) });

    const stepX = plotW / bars.length;
    const barW = Math.min(82, stepX * 0.62);

    const desc =
      "Baseline total " + wf.baseline_total.toFixed(2) + " moves across " + wf.n_tasks + " tasks to candidate total " +
      wf.candidate_total.toFixed(2) + " (net " + fmtSigned(wf.net_delta, 3) + "). " +
      wf.tasks.map(function (t) { return t.task + " " + fmtSigned(t.delta, 2) + " " + t.direction; }).join(", ") +
      ". Policy floor " + reqTotal.toFixed(3) + ".";

    let s = svgOpen("rgs-wf-svg", "Benchmark Delta Waterfall from baseline to candidate", desc, W, H);

    // Grid lines
    for (let i = 0; i <= 5; i++) {
      const gv = yLo + ((yHi - yLo) * i) / 5;
      const gy = yPos(gv);
      s += '<line x1="' + padL + '" y1="' + gy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + gy.toFixed(1) + '" stroke="#233046" stroke-width="1"/>';
      s += '<text x="' + (padL - 10) + '" y="' + (gy + 4).toFixed(1) + '" fill="#95a5bd" font-size="11" font-family="ui-monospace, monospace" text-anchor="end">' + gv.toFixed(2) + "</text>";
    }

    // Policy min-delta line (pill placed in header row so it never overlaps bars)
    const floorY = yPos(reqTotal);
    const floorPass = wf.candidate_total >= reqTotal;
    s += '<line x1="' + padL + '" y1="' + floorY.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + floorY.toFixed(1) + '" stroke="#f7b955" stroke-width="2" stroke-dasharray="6,5"/>';
    s += '<rect x="' + (W - padR - 196) + '" y="7" width="196" height="20" rx="4" fill="#131a25" stroke="#f7b955" stroke-width="1"/>';
    s += '<text x="' + (W - padR - 98) + '" y="21" fill="#f7b955" font-size="10.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">Floor ' + reqTotal.toFixed(2) + (floorPass ? " (PASS)" : " (FAIL)") + "</text>";

    // Bars & connectors
    bars.forEach(function (b, idx) {
      const cx = padL + idx * stepX + stepX / 2;
      const x = cx - barW / 2;
      const top = yPos(Math.max(b.val0, b.val1));
      const bot = yPos(Math.min(b.val0, b.val1));
      const h = Math.max(4, bot - top);
      const selected = b.task && b.task.task === state.selectedTask;

      if (idx < bars.length - 1) {
        const nextCx = padL + (idx + 1) * stepX + stepX / 2;
        const connY = yPos(b.runAfter);
        s += '<line x1="' + (x + barW).toFixed(1) + '" y1="' + connY.toFixed(1) + '" x2="' + (nextCx - barW / 2).toFixed(1) + '" y2="' + connY.toFixed(1) + '" stroke="#6f83a0" stroke-width="1.2" stroke-dasharray="3,3"/>';
      }

      s += '<rect x="' + x.toFixed(1) + '" y="' + top.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="4" fill="' + b.color + '" opacity="' + (selected ? "1" : "0.88") + '"' + (selected ? ' stroke="#eef2f8" stroke-width="2"' : "") + "/>";
      s += '<text x="' + cx.toFixed(1) + '" y="' + (top - 8).toFixed(1) + '" fill="#eef2f8" font-size="11.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">' + esc(b.text) + "</text>";
      if (b.kind === "delta") {
        s += '<text x="' + cx.toFixed(1) + '" y="' + (bot + 14).toFixed(1) + '" fill="#95a5bd" font-size="10" font-family="ui-monospace, monospace" text-anchor="middle">(' + b.runAfter.toFixed(2) + ")</text>";
      }
      const shortLbl = b.label.length > 14 ? b.label.replace("_rate", "").replace("_score", "") : b.label;
      s += '<text x="' + cx.toFixed(1) + '" y="' + (H - padB + 26).toFixed(1) + '" fill="' + (selected ? "#eef2f8" : "#c2cbda") + '" font-size="11" font-weight="' + (selected ? "700" : "500") + '" font-family="ui-monospace, monospace" text-anchor="middle">' + esc(shortLbl) + "</text>";
    });

    s += '<text x="' + padL + '" y="20" fill="#95a5bd" font-size="11" font-family="ui-monospace, monospace">Cumulative Score Total (axis floor disclosed: ' + yLo.toFixed(2) + ")</text>";
    s += "</svg>";
    el("wf-chart").innerHTML = s;

    const badge = el("wf-status-badge");
    badge.className = "rgs-badge " + (floorPass ? (wf.n_regressed ? "rgs-badge--warn" : "rgs-badge--pass") : "rgs-badge--fail");
    badge.textContent = "NET " + fmtSigned(wf.net_delta, 3) + (floorPass ? "" : " (BELOW FLOOR)") + " · " + wf.n_regressed + " TRAP";

    // Task chips
    el("wf-chips").innerHTML = wf.tasks
      .map(function (t) {
        const active = t.task === state.selectedTask;
        return '<button type="button" class="rgs-chip" data-wf-task="' + esc(t.task) + '" aria-pressed="' + (active ? "true" : "false") + '">' + esc(t.task) + "</button>";
      })
      .join("");

    const sel = wf.tasks.find(function (t) { return t.task === state.selectedTask; }) || wf.tasks[0];
    el("wf-detail").innerHTML =
      "<strong>" + esc(sel.task) + "</strong> (" + (sel.higher_is_better ? "higher is better" : "lower is better") + "): " +
      "baseline <code>" + sel.baseline.toFixed(2) + "</code> &rarr; candidate <code>" + sel.candidate.toFixed(2) + "</code> " +
      "(delta <code>" + fmtSigned(sel.delta, 2) + "</code>, <code>" + fmtSigned(sel.delta_pct, 1) + "%</code>, share of net <code>" + sel.share_of_net.toFixed(1) + "%</code>, verdict: <strong>" + esc(sel.direction.toUpperCase()) + "</strong>). " +
      (wf.trap.flagged ? "Trap Law active: " + esc(wf.trap.note) : "");

    // Table twin
    let tbl = '<table class="rgs-table"><caption>Benchmark delta waterfall (baseline 2.01 &rarr; candidate 2.11, N = 5 tasks)</caption>';
    tbl += '<thead><tr><th scope="col">Task</th><th scope="col" class="num">Baseline</th><th scope="col" class="num">Candidate</th><th scope="col" class="num">Delta</th><th scope="col" class="num">% Change</th><th scope="col" class="num">Share of Net</th><th scope="col">Direction</th></tr></thead><tbody>';
    wf.tasks.forEach(function (t) {
      tbl += "<tr><td><code>" + esc(t.task) + "</code></td><td class=\"num\">" + t.baseline.toFixed(2) + "</td><td class=\"num\">" + t.candidate.toFixed(2) + "</td><td class=\"num\">" + fmtSigned(t.delta, 2) + "</td><td class=\"num\">" + fmtSigned(t.delta_pct, 1) + "%</td><td class=\"num\">" + t.share_of_net.toFixed(1) + "%</td><td>" + esc(t.direction) + "</td></tr>";
    });
    tbl += "<tr><td><strong>TOTAL</strong></td><td class=\"num\"><strong>" + wf.baseline_total.toFixed(2) + "</strong></td><td class=\"num\"><strong>" + wf.candidate_total.toFixed(2) + "</strong></td><td class=\"num\"><strong>" + fmtSigned(wf.net_delta, 2) + "</strong></td><td class=\"num\"><strong>" + fmtSigned(wf.net_pct, 1) + "%</strong></td><td class=\"num\"><strong>100.0%</strong></td><td><strong>" + wf.n_improved + " improved / " + wf.n_regressed + " regressed / " + wf.n_tie + " tie</strong></td></tr>";
    tbl += "</tbody></table>";
    el("wf-table").innerHTML = tbl;
  }

  function renderBoxplot() {
    const sv = DATA.seed_variance;
    const W = 900;
    const H = 300;
    const padL = 148;
    const padR = 46;
    const padT = 30;
    const padB = 46;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const xLo = 55;
    const xHi = 92;
    function xPos(v) {
      return padL + ((v - xLo) / (xHi - xLo)) * plotW;
    }

    const rowH = plotH / sv.models.length;
    const desc =
      "Multi-seed score distributions for " + sv.n_models + " models (" + sv.n_rows + " total rows). " +
      sv.models.map(function (m) {
        return m.model + " min " + m.min + " median " + m.median + " max " + m.max + " spread " + m.spread;
      }).join("; ") + ".";

    let s = svgOpen("rgs-bp-svg", "Multi-Seed Variance Boxplot", desc, W, H);

    // X grid ticks
    for (let v = 55; v <= 90; v += 5) {
      const gx = xPos(v);
      s += '<line x1="' + gx.toFixed(1) + '" y1="' + padT + '" x2="' + gx.toFixed(1) + '" y2="' + (H - padB) + '" stroke="#233046" stroke-width="1"/>';
      s += '<text x="' + gx.toFixed(1) + '" y="' + (H - padB + 18) + '" fill="#95a5bd" font-size="11" font-family="ui-monospace, monospace" text-anchor="middle">' + v + "</text>";
    }

    sv.models.forEach(function (m, idx) {
      const cy = padT + idx * rowH + rowH / 2;
      const exceeds = m.spread > state.maxSpread;
      const zeroVar = m.spread === 0;
      const col = exceeds ? "#ff7b89" : zeroVar ? "#f7b955" : "#3ee0a8";
      const selected = m.model === state.selectedModel;

      // Label
      s += '<text x="' + (padL - 12) + '" y="' + (cy - 3).toFixed(1) + '" fill="' + (selected ? "#eef2f8" : "#c2cbda") + '" font-size="12" font-weight="' + (selected ? "700" : "500") + '" font-family="ui-monospace, monospace" text-anchor="end">' + esc(m.model) + "</text>";
      s += '<text x="' + (padL - 12) + '" y="' + (cy + 12).toFixed(1) + '" fill="' + col + '" font-size="10.5" font-family="ui-monospace, monospace" text-anchor="end">spread ' + m.spread.toFixed(1) + (zeroVar ? " (0-var!)" : "") + "</text>";

      // Whisker line & caps
      s += '<line x1="' + xPos(m.min).toFixed(1) + '" y1="' + cy.toFixed(1) + '" x2="' + xPos(m.max).toFixed(1) + '" y2="' + cy.toFixed(1) + '" stroke="' + col + '" stroke-width="2"/>';
      s += '<line x1="' + xPos(m.min).toFixed(1) + '" y1="' + (cy - 10).toFixed(1) + '" x2="' + xPos(m.min).toFixed(1) + '" y2="' + (cy + 10).toFixed(1) + '" stroke="' + col + '" stroke-width="2"/>';
      s += '<line x1="' + xPos(m.max).toFixed(1) + '" y1="' + (cy - 10).toFixed(1) + '" x2="' + xPos(m.max).toFixed(1) + '" y2="' + (cy + 10).toFixed(1) + '" stroke="' + col + '" stroke-width="2"/>';

      // IQR box
      if (m.q3 > m.q1) {
        const bx = xPos(m.q1);
        const bw = Math.max(2, xPos(m.q3) - bx);
        s += '<rect x="' + bx.toFixed(1) + '" y="' + (cy - 15).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="30" rx="4" fill="#131a25" stroke="' + (selected ? "#eef2f8" : col) + '" stroke-width="' + (selected ? "2.4" : "1.8") + '"/>';
      }

      // Median bar
      s += '<line x1="' + xPos(m.median).toFixed(1) + '" y1="' + (cy - 17).toFixed(1) + '" x2="' + xPos(m.median).toFixed(1) + '" y2="' + (cy + 17).toFixed(1) + '" stroke="#eef2f8" stroke-width="3"/>';

      // Individual seed dots
      m.points.forEach(function (pt, pIdx) {
        const dy = ((pIdx % 3) - 1) * 5;
        s += '<circle cx="' + xPos(pt.score).toFixed(1) + '" cy="' + (cy + dy).toFixed(1) + '" r="3.6" fill="#3ad6f2" stroke="#07090e" stroke-width="1"/>';
      });
    });

    s += '<text x="' + (padL + plotW / 2) + '" y="' + (H - 8) + '" fill="#95a5bd" font-size="11" font-family="ui-monospace, monospace" text-anchor="middle">Benchmark Score (points, n = 5 seeds per model; policy max spread = ' + state.maxSpread.toFixed(1) + " pts)</text>";
    s += "</svg>";
    el("bp-chart").innerHTML = s;

    const widest = sv.models.reduce(function (a, b) { return b.spread > a.spread ? b : a; }, sv.models[0]);
    const badge = el("bp-status-badge");
    badge.className = "rgs-badge " + (widest.spread > state.maxSpread ? "rgs-badge--warn" : "rgs-badge--pass");
    badge.textContent = "MAX SPREAD: " + widest.spread.toFixed(1) + " / " + state.maxSpread.toFixed(1);

    el("bp-chips").innerHTML = sv.models
      .map(function (m) {
        const active = m.model === state.selectedModel;
        return '<button type="button" class="rgs-chip" data-bp-model="' + esc(m.model) + '" aria-pressed="' + (active ? "true" : "false") + '">' + esc(m.model) + "</button>";
      })
      .join("");

    const sel = sv.models.find(function (m) { return m.model === state.selectedModel; }) || sv.models[0];
    el("bp-detail").innerHTML =
      "<strong>" + esc(sel.model) + "</strong> (<code>n = " + sel.n_seeds + "</code> seeds): " +
      "min <code>" + sel.min.toFixed(1) + "</code>, Q1 <code>" + sel.q1.toFixed(1) + "</code>, median <code>" + sel.median.toFixed(1) + "</code>, " +
      "Q3 <code>" + sel.q3.toFixed(1) + "</code>, max <code>" + sel.max.toFixed(1) + "</code> (IQR <code>" + sel.iqr.toFixed(1) + "</code>, spread <code>" + sel.spread.toFixed(1) + "</code>). " +
      (sel.spread === 0 ? "<strong>Zero-variance notice:</strong> all 5 seeds returned 88.0 identically — verify temperature/seed wiring or cached outputs." : sel.spread > state.maxSpread ? "Exceeds current policy max spread ceiling of " + state.maxSpread.toFixed(1) + " pts." : "Clears current policy max spread ceiling.");

    let tbl = '<table class="rgs-table"><caption>Multi-seed variance summary (N = 20 rows across 4 models)</caption>';
    tbl += '<thead><tr><th scope="col">Model</th><th scope="col" class="num">Seeds</th><th scope="col" class="num">Min</th><th scope="col" class="num">Q1</th><th scope="col" class="num">Median</th><th scope="col" class="num">Q3</th><th scope="col" class="num">Max</th><th scope="col" class="num">IQR</th><th scope="col" class="num">Spread</th></tr></thead><tbody>';
    sv.models.forEach(function (m) {
      tbl += "<tr><td><code>" + esc(m.model) + "</code></td><td class=\"num\">" + m.n_seeds + "</td><td class=\"num\">" + m.min.toFixed(1) + "</td><td class=\"num\">" + m.q1.toFixed(1) + "</td><td class=\"num\">" + m.median.toFixed(1) + "</td><td class=\"num\">" + m.q3.toFixed(1) + "</td><td class=\"num\">" + m.max.toFixed(1) + "</td><td class=\"num\">" + m.iqr.toFixed(1) + "</td><td class=\"num\">" + m.spread.toFixed(1) + "</td></tr>";
    });
    tbl += "</tbody></table>";
    el("bp-table").innerHTML = tbl;
  }

  function renderSlope() {
    const res = computeRubric();
    const rs = DATA.rubric_sensitivity;
    const sumRaw = rs.criteria.reduce(function (s, k) { return s + state.rw[k]; }, 0);
    rs.criteria.forEach(function (k) {
      const pct = sumRaw > 0 ? (state.rw[k] / sumRaw) * 100 : 25;
      el("rw-" + k + "-val").textContent = state.rw[k] + " (" + pct.toFixed(1) + "%)";
    });

    const W = 600;
    const H = 310;
    const xL = 160;
    const xR = 440;
    const padT = 40;
    const padB = 34;
    const yLo = 0.30;
    const yHi = 0.96;
    function yPos(v) {
      return padT + ((yHi - v) / (yHi - yLo)) * (H - padT - padB);
    }

    const desc =
      "Slope chart comparing equal-weight baseline rubric against interactive alternative rubric for 5 models. " +
      res.rows.map(function (r) {
        return r.model + " rank " + r.rank_baseline + " to " + r.rank_alt + " (" + r.band + ")";
      }).join("; ") + ".";

    let s = svgOpen("rgs-sl-svg", "Rubric-Weight Sensitivity Slope Chart", desc, W, H);
    s += '<line x1="' + xL + '" y1="' + padT + '" x2="' + xL + '" y2="' + (H - padB) + '" stroke="#31425e" stroke-width="2"/>';
    s += '<line x1="' + xR + '" y1="' + padT + '" x2="' + xR + '" y2="' + (H - padB) + '" stroke="#31425e" stroke-width="2"/>';
    s += '<text x="' + xL + '" y="22" fill="#c2cbda" font-size="11.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">Baseline (equal 25%)</text>';
    s += '<text x="' + xR + '" y="22" fill="#3ad6f2" font-size="11.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">' + (res.zeroSum ? "Alternative (fallback equal)" : "Alternative (normalized)") + "</text>";

    res.rows.forEach(function (r) {
      const y0 = yPos(r.composite_baseline);
      const y1 = yPos(r.composite_alt);
      const col = r.band === "improved" ? "#3ee0a8" : r.band === "regressed" ? "#ff7b89" : "#7c90ad";
      s += '<line x1="' + xL + '" y1="' + y0.toFixed(1) + '" x2="' + xR + '" y2="' + y1.toFixed(1) + '" stroke="' + col + '" stroke-width="2.6" opacity="0.9"/>';
      s += '<circle cx="' + xL + '" cy="' + y0.toFixed(1) + '" r="4.5" fill="' + col + '"/>';
      s += '<circle cx="' + xR + '" cy="' + y1.toFixed(1) + '" r="4.5" fill="' + col + '"/>';
      s += '<text x="' + (xL - 10) + '" y="' + (y0 + 4).toFixed(1) + '" fill="#eef2f8" font-size="11" font-family="ui-monospace, monospace" text-anchor="end">#' + r.rank_baseline + " " + esc(r.model) + " " + r.composite_baseline.toFixed(3) + "</text>";
      const shiftTxt = r.shift > 0 ? "▲" + r.shift : r.shift < 0 ? "▼" + Math.abs(r.shift) : "—";
      s += '<text x="' + (xR + 10) + '" y="' + (y1 + 4).toFixed(1) + '" fill="' + col + '" font-size="11" font-weight="700" font-family="ui-monospace, monospace" text-anchor="start">#' + r.rank_alt + " " + esc(r.model) + " " + r.composite_alt.toFixed(3) + " (" + shiftTxt + ")</text>";
    });

    s += "</svg>";
    el("sl-chart").innerHTML = s;

    const badge = el("sl-status-badge");
    badge.className = "rgs-badge " + (res.maxShift >= 2 ? "rgs-badge--warn" : res.maxShift === 0 ? "rgs-badge--pass" : "rgs-badge--sample");
    badge.textContent = "MAX SHIFT: " + res.maxShift + " RANK" + (res.maxShift === 1 ? "" : "S");

    const winnerB = res.rows.find(function (r) { return r.rank_baseline === 1; });
    const winnerA = res.rows.find(function (r) { return r.rank_alt === 1; });
    el("sl-detail").innerHTML =
      "<strong>Rank reversal check:</strong> Baseline #1 is <code>" + esc(winnerB.model) + "</code> (<code>" + winnerB.composite_baseline.toFixed(4) + "</code>); " +
      "Alternative #1 is <code>" + esc(winnerA.model) + "</code> (<code>" + winnerA.composite_alt.toFixed(4) + "</code>). " +
      (res.maxShift === 0 ? "Zero rank movement across all 5 models." : "Max absolute shift is <strong>" + res.maxShift + " ranks</strong> — rubric weight choices invert deployment winners.") +
      (res.zeroSum ? " (All sliders 0: fell back to equal weights.)" : "");

    let tbl = '<table class="rgs-table"><caption>Rubric weight sensitivity ranks (N = 5 models x 4 criteria)</caption>';
    tbl += '<thead><tr><th scope="col">Model</th><th scope="col" class="num">Base Score</th><th scope="col" class="num">Alt Score</th><th scope="col" class="num">Delta</th><th scope="col" class="num">Base Rank</th><th scope="col" class="num">Alt Rank</th><th scope="col" class="num">Shift</th><th scope="col">Band</th></tr></thead><tbody>';
    res.rows.forEach(function (r) {
      tbl += "<tr><td><code>" + esc(r.model) + "</code></td><td class=\"num\">" + r.composite_baseline.toFixed(4) + "</td><td class=\"num\">" + r.composite_alt.toFixed(4) + "</td><td class=\"num\">" + fmtSigned(r.delta_composite, 4) + "</td><td class=\"num\">#" + r.rank_baseline + "</td><td class=\"num\">#" + r.rank_alt + "</td><td class=\"num\">" + fmtSigned(r.shift, 0) + "</td><td>" + esc(r.band) + "</td></tr>";
    });
    tbl += "</tbody></table>";
    el("sl-table").innerHTML = tbl;
  }

  function renderLatencyAndCost() {
    const tl = DATA.trace_latency;
    const cb = DATA.cost_breakdown;

    // ---- 4A: Trace Latency Waterfall ----
    const LW = 560;
    const LH = 285;
    const lpL = 114;
    const lpR = 24;
    const lpT = 30;
    const lpB = 42;
    const maxLatCap = tl.baseline_ref_ms + state.maxLatMs;
    const xMax = Math.max(960, maxLatCap + 50);
    function lx(ms) {
      return lpL + (ms / xMax) * (LW - lpL - lpR);
    }

    const spanColors = {
      plan: "#3ad6f2",
      retrieval: "#3ad6f2",
      direct: "#3ad6f2",
      tool_a: "#3ee0a8",
      tool_b: "#3ee0a8",
      rerank: "#3ee0a8",
      synth: "#b794ff",
      answer: "#b794ff",
    };

    const lDesc =
      "Trace latency waterfall for " + tl.summary.n_traces + " traces. " +
      tl.traces_detail.map(function (t) { return t.trace + " " + t.total_ms + " ms"; }).join(", ") +
      ". Policy cap " + maxLatCap + " ms.";

    let ls = svgOpen("rgs-lt-svg", "Agent Trace Latency Waterfall", lDesc, LW, LH);
    for (let ms = 0; ms <= xMax; ms += 200) {
      const gx = lx(ms);
      ls += '<line x1="' + gx.toFixed(1) + '" y1="' + lpT + '" x2="' + gx.toFixed(1) + '" y2="' + (LH - lpB) + '" stroke="#233046" stroke-width="1"/>';
      ls += '<text x="' + gx.toFixed(1) + '" y="' + (LH - lpB + 16) + '" fill="#95a5bd" font-size="10.5" font-family="ui-monospace, monospace" text-anchor="middle">' + ms + "</text>";
    }

    let rowY = lpT + 6;
    tl.traces_detail.forEach(function (tr) {
      const over = tr.total_ms > maxLatCap;
      ls += '<text x="' + (lpL - 10) + '" y="' + (rowY + 13) + '" fill="' + (over ? "#ff7b89" : "#eef2f8") + '" font-size="11" font-weight="700" font-family="ui-monospace, monospace" text-anchor="end">' + esc(tr.trace) + "</text>";
      tr.spans.forEach(function (sp) {
        const sx = lx(sp.start_ms);
        const sw = Math.max(4, lx(sp.end_ms) - sx);
        const col = spanColors[sp.span] || "#7c90ad";
        ls += '<rect x="' + sx.toFixed(1) + '" y="' + rowY + '" width="' + sw.toFixed(1) + '" height="18" rx="4" fill="' + col + '" opacity="0.9"/>';
        if (sw >= 42) {
          ls += '<text x="' + (sx + sw / 2).toFixed(1) + '" y="' + (rowY + 13) + '" fill="#07090e" font-size="9.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">' + esc(sp.span) + "</text>";
        }
        rowY += 22;
      });
      ls += '<text x="' + (lx(tr.total_ms) + 6).toFixed(1) + '" y="' + (rowY - 9) + '" fill="' + (over ? "#ff7b89" : "#95a5bd") + '" font-size="10" font-family="ui-monospace, monospace">' + tr.total_ms.toFixed(0) + "ms</text>";
      rowY += 12;
    });

    const capX = lx(maxLatCap);
    const latPass = tl.candidate_p95_ms <= maxLatCap;
    ls += '<line x1="' + capX.toFixed(1) + '" y1="' + lpT + '" x2="' + capX.toFixed(1) + '" y2="' + (LH - lpB) + '" stroke="#ff7b89" stroke-width="2" stroke-dasharray="5,4"/>';
    ls += '<text x="' + Math.min(LW - lpR, capX - 4).toFixed(1) + '" y="' + (lpT - 10) + '" fill="#ff7b89" font-size="10.5" font-weight="700" font-family="ui-monospace, monospace" text-anchor="end">Cap ' + maxLatCap.toFixed(0) + "ms" + (latPass ? " (OK)" : " (BREACH)") + "</text>";
    ls += '<text x="' + (lpL + (LW - lpL - lpR) / 2) + '" y="' + (LH - 8) + '" fill="#95a5bd" font-size="10.5" font-family="ui-monospace, monospace" text-anchor="middle">Elapsed Time (ms) &mdash; p50=780ms, p95=850ms</text>';
    ls += "</svg>";
    el("lt-chart").innerHTML = ls;

    el("lt-detail").innerHTML =
      "Candidate p95 (<code>agent-debate</code>: <code>" + tl.candidate_p95_ms.toFixed(0) + " ms</code>) vs ref (<code>agent-search</code>: <code>" + tl.baseline_ref_ms.toFixed(0) + " ms</code>) = <code>+" + (tl.candidate_p95_ms - tl.baseline_ref_ms).toFixed(0) + " ms</code>. Policy cap: <code>" + maxLatCap.toFixed(0) + " ms</code> (<strong>" + (latPass ? "PASS" : "FAIL") + "</strong>).";

    // ---- 4B: Cost Breakdown Stacked Bar ----
    const CW = 560;
    const CH = 285;
    const cpL = 136;
    const cpR = 32;
    const cpT = 32;
    const cpB = 46;
    const cPlotW = CW - cpL - cpR;
    const suiteBudgetMax = (cb.baseline_budget_usd * (1 + state.maxCostPct / 100)) / cb.n_suites;
    const cMax = Math.max(38, suiteBudgetMax + 6);
    function cxPos(usd) {
      return cpL + (usd / cMax) * cPlotW;
    }

    const compColors = {
      input_tokens: "#3ad6f2",
      output_tokens: "#3ee0a8",
      judge_calls: "#f7b955",
      compute: "#b794ff",
      storage: "#7c90ad",
    };

    const cDesc =
      "Stacked cost breakdown across " + cb.n_suites + " eval suites totaling $" + cb.grand_total.toFixed(2) + ". " +
      cb.suites.map(function (st) { return st.suite + " $" + st.total.toFixed(2); }).join(", ") + ".";

    let cs = svgOpen("rgs-cb-svg", "Eval Cost Breakdown Stacked Bar", cDesc, CW, CH);
    for (let u = 0; u <= 40; u += 10) {
      if (u > cMax) break;
      const gx = cxPos(u);
      cs += '<line x1="' + gx.toFixed(1) + '" y1="' + cpT + '" x2="' + gx.toFixed(1) + '" y2="' + (CH - cpB) + '" stroke="#233046" stroke-width="1"/>';
      cs += '<text x="' + gx.toFixed(1) + '" y="' + (CH - cpB + 16) + '" fill="#95a5bd" font-size="10.5" font-family="ui-monospace, monospace" text-anchor="middle">$' + u + "</text>";
    }

    const cRowH = (CH - cpT - cpB) / cb.suites.length;
    cb.suites.forEach(function (st, idx) {
      const cy = cpT + idx * cRowH + cRowH / 2;
      const shortSuite = st.suite.length > 18 ? st.suite.replace("adversarial-", "adv-").replace("citation-", "cite-") : st.suite;
      cs += '<text x="' + (cpL - 10) + '" y="' + (cy + 4).toFixed(1) + '" fill="#eef2f8" font-size="11" font-weight="600" font-family="ui-monospace, monospace" text-anchor="end">' + esc(shortSuite) + "</text>";
      st.segments.forEach(function (seg) {
        if (seg.cost <= 0) return;
        const bx = cxPos(seg.start);
        const bw = Math.max(2, cxPos(seg.start + seg.cost) - bx);
        cs += '<rect x="' + bx.toFixed(1) + '" y="' + (cy - 14).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="28" fill="' + compColors[seg.component] + '"/>';
      });
      cs += '<text x="' + (cxPos(st.total) + 6).toFixed(1) + '" y="' + (cy + 4).toFixed(1) + '" fill="#c2cbda" font-size="10.5" font-family="ui-monospace, monospace">$' + st.total.toFixed(2) + "</text>";
    });

    const totalBudgetUsd = cb.baseline_budget_usd * (1 + state.maxCostPct / 100);
    const costPass = cb.grand_total <= totalBudgetUsd;
    const avgCapX = cxPos(suiteBudgetMax);
    cs += '<line x1="' + avgCapX.toFixed(1) + '" y1="' + cpT + '" x2="' + avgCapX.toFixed(1) + '" y2="' + (CH - cpB) + '" stroke="#f7b955" stroke-width="2" stroke-dasharray="5,4"/>';
    cs += '<text x="' + avgCapX.toFixed(1) + '" y="' + (cpT - 10) + '" fill="#f7b955" font-size="10" font-weight="700" font-family="ui-monospace, monospace" text-anchor="middle">Avg cap $' + suiteBudgetMax.toFixed(2) + "</text>";
    cs += '<text x="' + (cpL + cPlotW / 2) + '" y="' + (CH - 8) + '" fill="#95a5bd" font-size="10.5" font-family="ui-monospace, monospace" text-anchor="middle">USD per suite &mdash; Total $' + cb.grand_total.toFixed(2) + " / $" + totalBudgetUsd.toFixed(2) + " cap</text>";
    cs += "</svg>";
    el("cb-chart").innerHTML = cs;

    el("cb-detail").innerHTML =
      "Total spend <code>$" + cb.grand_total.toFixed(2) + "</code> vs policy cap <code>$" + totalBudgetUsd.toFixed(2) + "</code> (<strong>" + (costPass ? "PASS" : "FAIL") + "</strong>). Top cost driver: <code>judge_calls</code> (<code>$" + cb.component_totals.judge_calls.toFixed(2) + "</code>).";

    // Combined accessible tables
    let t = '<table class="rgs-table"><caption>Trace spans (N = 8 spans across 3 traces)</caption>';
    t += '<thead><tr><th scope="col">Trace</th><th scope="col">Span</th><th scope="col" class="num">Start (ms)</th><th scope="col" class="num">Duration (ms)</th><th scope="col" class="num">End (ms)</th></tr></thead><tbody>';
    tl.traces_detail.forEach(function (tr) {
      tr.spans.forEach(function (sp) {
        t += "<tr><td><code>" + esc(tr.trace) + "</code></td><td><code>" + esc(sp.span) + "</code></td><td class=\"num\">" + sp.start_ms.toFixed(0) + "</td><td class=\"num\">" + sp.dur_ms.toFixed(0) + "</td><td class=\"num\">" + sp.end_ms.toFixed(0) + "</td></tr>";
      });
    });
    t += "</tbody></table>";

    t += '<table class="rgs-table"><caption>Eval cost breakdown by suite (USD, grand total $76.10)</caption>';
    t += '<thead><tr><th scope="col">Suite</th><th scope="col" class="num">Input</th><th scope="col" class="num">Output</th><th scope="col" class="num">Judge</th><th scope="col" class="num">Compute</th><th scope="col" class="num">Storage</th><th scope="col" class="num">Total</th></tr></thead><tbody>';
    cb.suites.forEach(function (st) {
      const m = {};
      st.segments.forEach(function (seg) { m[seg.component] = seg.cost; });
      t += "<tr><td><code>" + esc(st.suite) + "</code></td><td class=\"num\">$" + m.input_tokens.toFixed(2) + "</td><td class=\"num\">$" + m.output_tokens.toFixed(2) + "</td><td class=\"num\">$" + m.judge_calls.toFixed(2) + "</td><td class=\"num\">$" + m.compute.toFixed(2) + "</td><td class=\"num\">$" + m.storage.toFixed(2) + "</td><td class=\"num\"><strong>$" + st.total.toFixed(2) + "</strong></td></tr>";
    });
    t += "</tbody></table>";
    el("lc-table").innerHTML = t;
  }

  function renderGovernanceTable() {
    let t = '<table class="rgs-table"><caption>Eight committed offline SYNTHETIC source fixtures</caption>';
    t += '<thead><tr><th scope="col">Fixture</th><th scope="col">Repository Path</th><th scope="col">Sample Size (N)</th><th scope="col">Provenance</th><th scope="col">CLI Reproducer</th></tr></thead><tbody>';
    DATA.sources.forEach(function (src) {
      t += "<tr><td><strong>" + esc(src.id) + "</strong></td><td><code>" + esc(src.path) + "</code></td><td>" + esc(src.n_label) + "</td><td>" + esc(src.provenance.toUpperCase()) + "</td><td><code>" + esc(src.tool_cmd) + "</code></td></tr>";
    });
    t += "</tbody></table>";
    el("gov-table").innerHTML = t;
  }

  function buildYaml(evalRes) {
    const rb = computeRubric();
    const lines = [
      "name: ai-eval-release-gate",
      "on:",
      "  pull_request:",
      "    branches: [main]",
      "env:",
      "  MIN_NET_ACC_DELTA: \"" + fmtSigned(state.minAcc, 3) + "\"",
      "  MAX_P95_LAT_REGRESSION_MS: \"" + state.maxLatMs.toFixed(0) + "\"",
      "  MAX_COST_DELTA_PCT: \"" + state.maxCostPct.toFixed(0) + "\"",
      "  MAX_SEED_SPREAD_PTS: \"" + state.maxSpread.toFixed(1) + "\"",
      "  ZERO_SPLIT_LEAKAGE_HARD_FAIL: \"" + String(state.zeroLeak) + "\"",
      "  BLOCK_MASKED_TASK_REGRESSION: \"" + String(state.blockMasked) + "\"",
      "  ALLOW_SIGNED_WAIVERS: \"" + String(state.allowWaived) + "\"",
      "  SIM_VERDICT_PREVIEW: \"" + evalRes.verdict + "\"",
      "jobs:",
      "  release-readiness-gate:",
      "    runs-on: ubuntu-latest",
      "    steps:",
      "      - uses: actions/checkout@v4",
      "      - uses: actions/setup-python@v5",
      "        with:",
      "          python-version: \"3.12\"",
      "      - name: Split leakage audit (offline, zero keys)",
      "        run: |",
      "          python3 tools/split_leakage_audit_md.py \\",
      "            tools/split_leakage_audit_train_example.jsonl \\",
      "            tools/split_leakage_audit_eval_example.jsonl --json" + (state.zeroLeak ? "  # fails CI on any leaked record" : "  # advisory mode"),
      "      - name: Contamination leak-span gate",
      "        run: python3 tools/contamination_leak_span_report.py tools/contamination_leak_span_example.jsonl --max-contaminated 2 --json",
      "      - name: Benchmark delta waterfall (Trap Law)",
      "        run: python3 tools/benchmark_delta_waterfall_html.py tools/benchmark_delta_waterfall_example.csv --json",
      "      - name: Seed-variance boxplot",
      "        run: python3 tools/csv_seed_variance_boxplot_html.py tools/csv_seed_variance_boxplot_example.csv --json",
      "      - name: Rubric-weight sensitivity slope (alt w=" + DATA.rubric_sensitivity.criteria.map(function (k) { return rb.altW[k].toFixed(2); }).join("/") + ")",
      "        run: python3 tools/rubric_weight_sensitivity_slope_html.py tools/rubric_weight_sensitivity_example.csv --json",
      "      - name: Trace latency waterfall & cost breakdown",
      "        run: |",
      "          python3 tools/trace_latency_waterfall_svg.py tools/trace_latency_waterfall_example.jsonl --json",
      "          python3 tools/cost_breakdown_stacked_bar.py tools/cost_breakdown_stacked_bar_example.csv --json",
      "      - name: Final release-readiness checklist gate",
      "        run: python3 tools/release_readiness_gate_html.py tools/release_readiness_gate_example.json --json",
    ];
    return lines.join("\n") + "\n";
  }

  function renderAll() {
    const evalRes = evaluatePolicy();
    renderPolicyDeck(evalRes);
    renderWaterfall();
    renderBoxplot();
    renderSlope();
    renderLatencyAndCost();
    el("rgs-yaml-pre").textContent = buildYaml(evalRes);
  }

  /* =========================================================================
     Presets, Sliders, Toggles & Exports
     ========================================================================= */
  function syncInputsFromState() {
    el("pol-min-acc").value = String(state.minAcc);
    el("pol-max-lat").value = String(state.maxLatMs);
    el("pol-max-cost").value = String(state.maxCostPct);
    el("pol-max-spread").value = String(state.maxSpread);
    el("pol-zero-leak").checked = state.zeroLeak;
    el("pol-block-masked").checked = state.blockMasked;
    el("pol-allow-waived").checked = state.allowWaived;
    el("pol-sim-clean-split").checked = state.simCleanSplit;
    el("pol-sim-clean-release").checked = state.simCleanRelease;
    DATA.rubric_sensitivity.criteria.forEach(function (k) {
      el("rw-" + k).value = String(state.rw[k]);
    });
  }

  function applyPreset(name) {
    if (name === "block") {
      Object.assign(state, {
        minAcc: 0.05,
        maxLatMs: 100,
        maxCostPct: 35,
        maxSpread: 10.0,
        zeroLeak: true,
        blockMasked: false,
        allowWaived: true,
        simCleanSplit: false,
        simCleanRelease: false,
      });
    } else if (name === "hold") {
      Object.assign(state, {
        minAcc: 0.05,
        maxLatMs: 100,
        maxCostPct: 35,
        maxSpread: 10.0,
        zeroLeak: true,
        blockMasked: false,
        allowWaived: true,
        simCleanSplit: true,
        simCleanRelease: false,
      });
    } else if (name === "ship") {
      Object.assign(state, {
        minAcc: 0.05,
        maxLatMs: 100,
        maxCostPct: 35,
        maxSpread: 12.0,
        zeroLeak: true,
        blockMasked: false,
        allowWaived: true,
        simCleanSplit: true,
        simCleanRelease: true,
      });
    }
    setPressedGroup("[data-preset]", "data-preset", name);
    syncInputsFromState();
    renderAll();
  }

  function bindEvents() {
    el("pol-min-acc").addEventListener("input", function (e) {
      state.minAcc = Number(e.target.value);
      renderAll();
    });
    el("pol-max-lat").addEventListener("input", function (e) {
      state.maxLatMs = Number(e.target.value);
      renderAll();
    });
    el("pol-max-cost").addEventListener("input", function (e) {
      state.maxCostPct = Number(e.target.value);
      renderAll();
    });
    el("pol-max-spread").addEventListener("input", function (e) {
      state.maxSpread = Number(e.target.value);
      renderAll();
    });
    el("pol-zero-leak").addEventListener("change", function (e) {
      state.zeroLeak = e.target.checked;
      renderAll();
    });
    el("pol-block-masked").addEventListener("change", function (e) {
      state.blockMasked = e.target.checked;
      renderAll();
    });
    el("pol-allow-waived").addEventListener("change", function (e) {
      state.allowWaived = e.target.checked;
      renderAll();
    });
    el("pol-sim-clean-split").addEventListener("change", function (e) {
      state.simCleanSplit = e.target.checked;
      renderAll();
    });
    el("pol-sim-clean-release").addEventListener("change", function (e) {
      state.simCleanRelease = e.target.checked;
      renderAll();
    });

    document.querySelectorAll("[data-preset]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyPreset(btn.getAttribute("data-preset"));
      });
    });

    el("btn-reset-policy").addEventListener("click", function () {
      state.rw = Object.assign({}, DEFAULTS.rw);
      state.selectedTask = DEFAULTS.selectedTask;
      state.selectedModel = DEFAULTS.selectedModel;
      applyPreset("block");
      setPressedGroup("[data-rubric]", "data-rubric", "fixture");
      setStatus("rgs-export-status", "Reset policy & rubric defaults.");
    });

    // Rubric sliders & presets
    DATA.rubric_sensitivity.criteria.forEach(function (k) {
      el("rw-" + k).addEventListener("input", function (e) {
        state.rw[k] = Number(e.target.value);
        setPressedGroup("[data-rubric]", "data-rubric", "custom");
        renderSlope();
        el("rgs-yaml-pre").textContent = buildYaml(evaluatePolicy());
      });
    });

    document.querySelectorAll("[data-rubric]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const key = btn.getAttribute("data-rubric");
        const map = {
          fixture: { accuracy: 1, latency: 0, cost: 3, format: 0 },
          accuracy: { accuracy: 4, latency: 1, cost: 1, format: 0 },
          latency: { accuracy: 1, latency: 4, cost: 1, format: 0 },
          balanced: { accuracy: 1, latency: 1, cost: 1, format: 1 },
        };
        if (map[key]) {
          state.rw = Object.assign({}, map[key]);
          setPressedGroup("[data-rubric]", "data-rubric", key);
          syncInputsFromState();
          renderSlope();
          el("rgs-yaml-pre").textContent = buildYaml(evaluatePolicy());
        }
      });
    });

    // Delegated chip highlights
    el("wf-chips").addEventListener("click", function (e) {
      const btn = e.target.closest("[data-wf-task]");
      if (!btn) return;
      state.selectedTask = btn.getAttribute("data-wf-task");
      renderWaterfall();
    });

    el("bp-chips").addEventListener("click", function (e) {
      const btn = e.target.closest("[data-bp-model]");
      if (!btn) return;
      state.selectedModel = btn.getAttribute("data-bp-model");
      renderBoxplot();
    });

    // Exports (JSON, CSV, YAML copy & download)
    el("btn-export-json").addEventListener("click", function () {
      const evalRes = evaluatePolicy();
      const payload = {
        schema: "l3-portfolio/release-gate-sim-snapshot/v1",
        provenance: "synthetic",
        what_if_active: evalRes.whatIfActive,
        policy: {
          min_net_acc_delta: state.minAcc,
          max_p95_lat_regression_ms: state.maxLatMs,
          max_cost_delta_pct: state.maxCostPct,
          max_seed_spread_pts: state.maxSpread,
          zero_split_leakage_hard_fail: state.zeroLeak,
          block_masked_regression: state.blockMasked,
          allow_signed_waivers: state.allowWaived,
          sim_clean_split: state.simCleanSplit,
          sim_clean_release: state.simCleanRelease,
        },
        verdict: evalRes.verdict,
        reason: evalRes.reason,
        checks: evalRes.checks,
        rubric: computeRubric(),
        sources: DATA.sources.map(function (s) { return s.path; }),
      };
      downloadBlob("release-gate-sim-snapshot.json", JSON.stringify(payload, null, 2) + "\n", "application/json;charset=utf-8");
      setStatus("rgs-export-status", "Exported release-gate-sim-snapshot.json");
    });

    el("btn-export-csv").addEventListener("click", function () {
      const evalRes = evaluatePolicy();
      const headers = ["check_id", "check_name", "status", "measured", "threshold", "detail", "verdict", "provenance"];
      const rows = evalRes.checks.map(function (c) {
        return [c.id, c.name, c.status, c.measured, c.threshold, c.detail, evalRes.verdict, "synthetic"];
      });
      downloadBlob("release-gate-sim-report.csv", toCsv(headers, rows), "text/csv;charset=utf-8");
      setStatus("rgs-export-status", "Exported release-gate-sim-report.csv");
    });

    el("btn-copy-yaml").addEventListener("click", function () {
      const txt = el("rgs-yaml-pre").textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(
          function () { setStatus("rgs-yaml-status", "Copied release-gate.yml."); },
          function () { setStatus("rgs-yaml-status", "Clipboard blocked — select YAML below."); }
        );
      } else {
        setStatus("rgs-yaml-status", "Select YAML text below to copy.");
      }
    });

    el("btn-download-yaml").addEventListener("click", function () {
      const txt = el("rgs-yaml-pre").textContent;
      downloadBlob("release-gate.yml", txt, "text/yaml;charset=utf-8");
      setStatus("rgs-yaml-status", "Downloaded release-gate.yml");
    });
  }

  renderGovernanceTable();
  syncInputsFromState();
  bindEvents();
  renderAll();
})();
