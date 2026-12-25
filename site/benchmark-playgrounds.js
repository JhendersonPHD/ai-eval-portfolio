/* benchmark-playgrounds.js — Interactive zero-CDN client logic for
 * site/benchmark-playgrounds.html. Reads window.BENCHMARK_PLAYGROUNDS_DATA
 * loaded offline from site/benchmark-playgrounds-data.js.
 * Zero network fetches, zero external libraries.
 */
(function () {
  "use strict";

  const DATA = window.BENCHMARK_PLAYGROUNDS_DATA;
  if (!DATA) return;

  const TAB_ORDER = ["pass-at-k", "pareto", "calibration", "rag-failure"];
  const COLORS = {
    bg: "#07090e",
    panel: "#0e131c",
    grid: "#233046",
    axis: "#31425e",
    fg: "#eef2f8",
    muted: "#95a5bd",
    cy: "#3ad6f2",
    em: "#3ee0a8",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89",
    dim: "#6e7681",
  };

  function esc(val) {
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtPct(v, digits) {
    return (v * 100).toFixed(digits == null ? 1 : digits) + "%";
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  /* Wilson 95% CI (z = 1.959963984540054) */
  function wilson95(p, n) {
    if (n <= 0) return [0, 0];
    const z = 1.959963984540054;
    const z2 = z * z;
    const denom = 1 + z2 / n;
    const center = (p + z2 / (2 * n)) / denom;
    const half = (z / denom) * Math.sqrt((p * (1 - p)) / n + z2 / (4 * n * n));
    return [clamp(center - half, 0, 1), clamp(center + half, 0, 1)];
  }

  /* Exact unbiased pass@k = 1 - C(n-c, k) / C(n, k) */
  function passAtK(n, c, k) {
    if (k <= 0) return 0;
    if (n - c < k) return 1;
    let miss = 1.0;
    for (let i = 0; i < k; i++) {
      miss *= (n - c - i) / (n - i);
    }
    return clamp(1 - miss, 0, 1);
  }

  /* Binomial simulated pass@k given trial count n and per-trial p */
  function simPassAtK(p, k) {
    return clamp(1 - Math.pow(1 - p, k), 0, 1);
  }

  /* Safe CSV field quoting */
  function csvCell(v) {
    const s = v == null ? "" : String(v);
    if (/[",\n\r]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function rowsToCsv(headers, rows) {
    const out = [headers.map(csvCell).join(",")];
    rows.forEach(function (r) {
      out.push(r.map(csvCell).join(","));
    });
    return out.join("\n") + "\n";
  }

  function triggerDownload(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1500);
  }

  function flashStatus(elId, msg) {
    const el = document.getElementById(elId);
    if (!el) return;
    el.textContent = msg;
    window.clearTimeout(el._t);
    el._t = window.setTimeout(function () {
      el.textContent = "";
    }, 3500);
  }

  /* ---------- Accessible Tabs ---------- */
  const state = {
    activeTab: "pass-at-k",
    pk: { mode: "aggregate", maxK: 6, simN: 20, simP: 0.64 },
    pa: { minPass: 0.50, maxCost: 5.50, showDom: true, selectedId: "agent-pro" },
    ca: { system: "calibrated", tau: 0.50 },
    rf: { metric: "recall_at_k", chunk: "all", minRecall: 0.80, selectedCat: "hallucination" },
  };

  function activateTab(tabId, focusTab) {
    if (TAB_ORDER.indexOf(tabId) === -1) tabId = TAB_ORDER[0];
    state.activeTab = tabId;
    TAB_ORDER.forEach(function (id) {
      const btn = document.getElementById("tab-" + id);
      const panel = document.getElementById("panel-" + id);
      const active = id === tabId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.setAttribute("tabindex", active ? "0" : "-1");
      panel.hidden = !active;
      if (active && focusTab) btn.focus();
    });
    if (history.replaceState) {
      history.replaceState(null, "", "#" + tabId);
    }
  }

  TAB_ORDER.forEach(function (id, idx) {
    const btn = document.getElementById("tab-" + id);
    btn.addEventListener("click", function () {
      activateTab(id, false);
    });
    btn.addEventListener("keydown", function (e) {
      let nextIdx = -1;
      if (e.key === "ArrowRight") nextIdx = (idx + 1) % TAB_ORDER.length;
      else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = TAB_ORDER.length - 1;
      if (nextIdx !== -1) {
        e.preventDefault();
        activateTab(TAB_ORDER[nextIdx], true);
      }
    });
  });

  /* ---------- LAB 01: Pass@k Confidence Explorer ---------- */
  function buildPassAtKRows() {
    const pkData = DATA.pass_at_k;
    const mode = state.pk.mode;
    const maxK = state.pk.maxK;
    const simN = state.pk.simN;
    const simP = state.pk.simP;
    const rows = [];

    for (let k = 1; k <= maxK; k++) {
      let fixtureVal = null;
      let contributors = 0;
      let ciLow = null;
      let ciHigh = null;

      if (mode === "aggregate") {
        const hit = pkData.curve.find(function (pt) { return pt.k === k; });
        if (hit) {
          fixtureVal = hit.mean / 100;
          contributors = hit.contributors;
          const totalN = pkData.summary.total_trials;
          const ci = wilson95(fixtureVal, totalN);
          ciLow = ci[0];
          ciHigh = ci[1];
        }
      } else {
        const prob = pkData.problems.find(function (p) { return p.name === mode; });
        if (prob && k <= prob.n_trials) {
          fixtureVal = passAtK(prob.n_trials, prob.n_correct, k);
          contributors = 1;
          const ci = wilson95(fixtureVal, prob.n_trials);
          ciLow = ci[0];
          ciHigh = ci[1];
        }
      }

      const simVal = simPassAtK(simP, k);
      const simCi = wilson95(simVal, simN);
      rows.push({
        k: k,
        fixture: fixtureVal,
        contributors: contributors,
        fixtureCiLow: ciLow,
        fixtureCiHigh: ciHigh,
        sim: simVal,
        simCiLow: simCi[0],
        simCiHigh: simCi[1],
      });
    }
    return rows;
  }

  function renderPassAtK() {
    const pkData = DATA.pass_at_k;
    const mode = state.pk.mode;
    const rows = buildPassAtKRows();
    const maxK = state.pk.maxK;

    document.getElementById("pk-max-k-val").textContent = "k = " + maxK;
    document.getElementById("pk-sim-n-val").textContent = "n = " + state.pk.simN;
    document.getElementById("pk-sim-p-val").textContent = Math.round(state.pk.simP * 100) + "%";
    document.getElementById("pk-cli").textContent = pkData.cli;
    document.getElementById("pk-caveat").textContent = "Provenance note (SYNTHETIC): " + pkData.caveat;

    const badge = document.getElementById("pk-sample-badge");
    if (mode === "aggregate") {
      badge.textContent = "N = 3 problems / 12 trials";
    } else {
      const pObj = pkData.problems.find(function (p) { return p.name === mode; });
      badge.textContent = "N = 1 problem / " + pObj.n_trials + " trials (" + pObj.n_correct + " pass)";
    }

    const fix1 = rows[0].fixture;
    const fix1Ci = fix1 != null ? "[" + fmtPct(rows[0].fixtureCiLow) + ", " + fmtPct(rows[0].fixtureCiHigh) + "]" : "—";
    const simLast = rows[rows.length - 1];
    const simWidth = (simLast.simCiHigh - simLast.simCiLow) * 100;
    const fixWidth = fix1 != null ? (rows[0].fixtureCiHigh - rows[0].fixtureCiLow) * 100 : 0;

    document.getElementById("pk-kpis").innerHTML =
      '<div class="bp-kpi bp-kpi--cy"><strong>' + (fix1 != null ? fmtPct(fix1) : "—") + '</strong><span>Fixture pass@1</span></div>' +
      '<div class="bp-kpi bp-kpi--am"><strong>' + esc(fix1Ci) + '</strong><span>Fixture 95% Wilson</span></div>' +
      '<div class="bp-kpi bp-kpi--em"><strong>' + fmtPct(simLast.sim) + '</strong><span>Sim pass@' + maxK + '</span></div>' +
      '<div class="bp-kpi"><strong>&plusmn;' + (simWidth / 2).toFixed(1) + ' pt</strong><span>Sim CI half-width (vs ' + (fixWidth / 2).toFixed(1) + ' pt)</span></div>';

    /* Inline SVG */
    const W = 640, H = 310, ML = 56, MR = 24, MT = 22, MB = 48;
    const PW = W - ML - MR, PH = H - MT - MB;
    const xOf = function (k) { return maxK <= 1 ? ML + PW / 2 : ML + ((k - 1) / (maxK - 1)) * PW; };
    const yOf = function (v) { return MT + (1 - v) * PH; };

    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="pk-svg-t pk-svg-d">';
    svg += '<title id="pk-svg-t">Pass@k curve and Wilson 95% confidence band</title>';
    svg += '<desc id="pk-svg-d">Synthetic pass@k curve for ' + esc(mode) + ' from k=1 to k=' + maxK + ' compared with simulated n=' + state.pk.simN + ' trials at p=' + Math.round(state.pk.simP * 100) + '%.</desc>';

    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      const y = yOf(t).toFixed(1);
      svg += '<line x1="' + ML + '" y1="' + y + '" x2="' + (W - MR) + '" y2="' + y + '" stroke="' + COLORS.grid + '"/>';
      svg += '<text x="' + (ML - 8) + '" y="' + (parseFloat(y) + 4) + '" text-anchor="end" font-size="11" fill="' + COLORS.muted + '">' + Math.round(t * 100) + '%</text>';
    });
    const xStep = maxK <= 8 ? 1 : 2;
    for (let k = 1; k <= maxK; k += xStep) {
      const x = xOf(k).toFixed(1);
      svg += '<text x="' + x + '" y="' + (H - MB + 18) + '" text-anchor="middle" font-size="11" fill="' + COLORS.muted + '">' + k + '</text>';
    }
    svg += '<rect x="' + ML + '" y="' + MT + '" width="' + PW + '" height="' + PH + '" fill="none" stroke="' + COLORS.axis + '"/>';
    svg += '<text x="' + (ML + PW / 2) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="12" fill="' + COLORS.muted + '">k (samples per problem)</text>';
    svg += '<text x="16" y="' + (MT + PH / 2) + '" text-anchor="middle" font-size="12" fill="' + COLORS.muted + '" transform="rotate(-90 16 ' + (MT + PH / 2) + ')">pass@k</text>';

    /* Simulated Wilson band */
    if (rows.length > 1) {
      const upper = rows.map(function (r) { return xOf(r.k).toFixed(1) + "," + yOf(r.simCiHigh).toFixed(1); });
      const lower = rows.slice().reverse().map(function (r) { return xOf(r.k).toFixed(1) + "," + yOf(r.simCiLow).toFixed(1); });
      svg += '<polygon points="' + upper.concat(lower).join(" ") + '" fill="rgba(247,185,85,0.16)" stroke="none"/>';
    }
    /* Simulated line */
    const simPts = rows.map(function (r) { return xOf(r.k).toFixed(1) + "," + yOf(r.sim).toFixed(1); }).join(" ");
    svg += '<polyline points="' + simPts + '" fill="none" stroke="' + COLORS.em + '" stroke-width="2" stroke-dasharray="5 4"/>';
    rows.forEach(function (r) {
      svg += '<circle cx="' + xOf(r.k).toFixed(1) + '" cy="' + yOf(r.sim).toFixed(1) + '" r="3.5" fill="' + COLORS.em + '"/>';
    });

    /* Fixture curve */
    const fixRows = rows.filter(function (r) { return r.fixture != null; });
    if (fixRows.length > 0) {
      if (fixRows.length > 1) {
        const fp = fixRows.map(function (r) { return xOf(r.k).toFixed(1) + "," + yOf(r.fixture).toFixed(1); }).join(" ");
        svg += '<polyline points="' + fp + '" fill="none" stroke="' + COLORS.cy + '" stroke-width="2.6"/>';
      }
      fixRows.forEach(function (r) {
        const x = xOf(r.k).toFixed(1);
        const y = yOf(r.fixture).toFixed(1);
        svg += '<line x1="' + x + '" y1="' + yOf(r.fixtureCiLow).toFixed(1) + '" x2="' + x + '" y2="' + yOf(r.fixtureCiHigh).toFixed(1) + '" stroke="' + COLORS.am + '" stroke-width="1.5" opacity="0.8"/>';
        svg += '<circle cx="' + x + '" cy="' + y + '" r="4.8" fill="' + COLORS.cy + '" stroke="' + COLORS.bg + '" stroke-width="1.2"/>';
      });
    }
    svg += "</svg>";
    document.getElementById("pk-chart").innerHTML = svg;

    /* Table twin */
    let tbl = '<table class="bp-table"><caption>Pass@k fixture estimates (runs/pass-at-k-curve/pass_at_k_curve.json) paired with simulated n=' + state.pk.simN + ' Wilson 95% confidence bounds.</caption>';
    tbl += '<thead><tr><th scope="col">k</th><th scope="col">Fixture pass@k</th><th scope="col">Fixture 95% CI</th><th scope="col">Contributors</th><th scope="col">Sim pass@k</th><th scope="col">Sim 95% CI</th></tr></thead><tbody>';
    rows.forEach(function (r) {
      tbl += '<tr><th scope="row">k=' + r.k + '</th>' +
        '<td class="num">' + (r.fixture != null ? fmtPct(r.fixture, 2) : "—") + '</td>' +
        '<td class="num">' + (r.fixture != null ? "[" + fmtPct(r.fixtureCiLow, 1) + ", " + fmtPct(r.fixtureCiHigh, 1) + "]" : "—") + '</td>' +
        '<td class="num">' + (r.contributors || "—") + '</td>' +
        '<td class="num">' + fmtPct(r.sim, 2) + '</td>' +
        '<td class="num">[' + fmtPct(r.simCiLow, 1) + ", " + fmtPct(r.simCiHigh, 1) + ']</td></tr>';
    });
    tbl += "</tbody></table>";
    document.getElementById("pk-table").innerHTML = tbl;
  }

  /* ---------- LAB 02: Cost-Quality Pareto Frontier ---------- */
  function renderPareto() {
    const pa = DATA.pareto;
    const minPass = state.pa.minPass;
    const maxCost = state.pa.maxCost;
    const showDom = state.pa.showDom;

    document.getElementById("pa-min-pass-val").textContent = Math.round(minPass * 100) + "%";
    document.getElementById("pa-max-cost-val").textContent = "$" + maxCost.toFixed(2);
    document.getElementById("pa-cli").textContent = pa.cli.replace("--min-pass 0.50", "--min-pass " + minPass.toFixed(2));
    document.getElementById("pa-caveat").textContent = "Provenance note (SYNTHETIC): " + pa.caveat;

    const eligibleFrontier = pa.configs.filter(function (c) {
      return c.on_frontier && c.pass_rate >= minPass - 1e-12 && c.cost <= maxCost + 1e-12;
    });
    const bestPass = eligibleFrontier.reduce(function (m, c) { return Math.max(m, c.pass_rate); }, 0);
    const verdictPass = eligibleFrontier.length > 0 && bestPass >= minPass - 1e-12;
    const badge = document.getElementById("pa-verdict-badge");
    badge.textContent = verdictPass ? "PASS" : "FAIL";
    badge.className = "bp-badge " + (verdictPass ? "bp-badge--pass" : "bp-badge--fail");

    const bestEligible = eligibleFrontier.slice().sort(function (a, b) {
      return b.pass_rate - a.pass_rate || a.cost - b.cost;
    })[0];

    document.getElementById("pa-kpis").innerHTML =
      '<div class="bp-kpi bp-kpi--cy"><strong>' + pa.census.n_frontier + ' / ' + pa.census.n_configs + '</strong><span>On Pareto frontier</span></div>' +
      '<div class="bp-kpi ' + (verdictPass ? "bp-kpi--em" : "bp-kpi--rd") + '"><strong>' + eligibleFrontier.length + '</strong><span>Eligible in gate &amp; budget</span></div>' +
      '<div class="bp-kpi"><strong>' + (bestEligible ? fmtPct(bestEligible.pass_rate, 0) : "—") + '</strong><span>Best eligible pass rate</span></div>' +
      '<div class="bp-kpi"><strong>' + (bestEligible ? esc(bestEligible.id) : "None") + '</strong><span>Top pick</span></div>';

    /* Inline SVG scatter */
    const W = 640, H = 320, ML = 56, MR = 24, MT = 22, MB = 48;
    const PW = W - ML - MR, PH = H - MT - MB;
    const maxX = 5.6;
    const xOf = function (cost) { return ML + (cost / maxX) * PW; };
    const yOf = function (pr) { return MT + (1 - (pr - 0.45) / 0.55) * PH; };

    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="pa-svg-t pa-svg-d">';
    svg += '<title id="pa-svg-t">Agent evaluation cost-vs-quality Pareto frontier</title>';
    svg += '<desc id="pa-svg-d">Scatter of 8 synthetic agent configurations: 6 on the frontier, 2 dominated. Gate min-pass ' + Math.round(minPass * 100) + '%, max budget $' + maxCost.toFixed(2) + '.</desc>';

    /* Grid */
    [0.5, 0.6, 0.7, 0.8, 0.9, 1.0].forEach(function (t) {
      const y = yOf(t).toFixed(1);
      svg += '<line x1="' + ML + '" y1="' + y + '" x2="' + (W - MR) + '" y2="' + y + '" stroke="' + COLORS.grid + '"/>';
      svg += '<text x="' + (ML - 8) + '" y="' + (parseFloat(y) + 4) + '" text-anchor="end" font-size="11" fill="' + COLORS.muted + '">' + Math.round(t * 100) + '%</text>';
    });
    [0, 1, 2, 3, 4, 5].forEach(function (c) {
      const x = xOf(c).toFixed(1);
      svg += '<line x1="' + x + '" y1="' + MT + '" x2="' + x + '" y2="' + (H - MB) + '" stroke="' + COLORS.grid + '"/>';
      svg += '<text x="' + x + '" y="' + (H - MB + 18) + '" text-anchor="middle" font-size="11" fill="' + COLORS.muted + '">$' + c.toFixed(0) + '</text>';
    });

    /* Eligible shaded box */
    const bx1 = xOf(Math.min(maxCost, maxX));
    const by1 = yOf(minPass);
    svg += '<rect x="' + ML + '" y="' + MT + '" width="' + Math.max(0, bx1 - ML).toFixed(1) + '" height="' + Math.max(0, by1 - MT).toFixed(1) + '" fill="rgba(62,224,168,0.08)"/>';
    svg += '<line x1="' + ML + '" y1="' + by1.toFixed(1) + '" x2="' + (W - MR) + '" y2="' + by1.toFixed(1) + '" stroke="' + COLORS.em + '" stroke-dasharray="6 4" stroke-width="1.3"/>';
    svg += '<line x1="' + bx1.toFixed(1) + '" y1="' + MT + '" x2="' + bx1.toFixed(1) + '" y2="' + (H - MB) + '" stroke="' + COLORS.am + '" stroke-dasharray="6 4" stroke-width="1.3"/>';
    svg += '<rect x="' + ML + '" y="' + MT + '" width="' + PW + '" height="' + PH + '" fill="none" stroke="' + COLORS.axis + '"/>';
    svg += '<text x="' + (ML + PW / 2) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="12" fill="' + COLORS.muted + '">cost (USD)</text>';
    svg += '<text x="16" y="' + (MT + PH / 2) + '" text-anchor="middle" font-size="12" fill="' + COLORS.muted + '" transform="rotate(-90 16 ' + (MT + PH / 2) + ')">pass rate</text>';

    /* Frontier polyline */
    const fPts = pa.frontier.map(function (f) { return xOf(f.cost).toFixed(1) + "," + yOf(f.pass_rate).toFixed(1); }).join(" ");
    svg += '<polyline points="' + fPts + '" fill="none" stroke="' + COLORS.cy + '" stroke-width="2.2"/>';

    /* Points (offset twin slightly only in visual label so both clickable) */
    pa.configs.forEach(function (c) {
      if (!c.on_frontier && !showDom) return;
      let cx = xOf(c.cost);
      let cy = yOf(c.pass_rate);
      if (c.id === "agent-twin") {
        cx += 9;
        cy -= 8;
      }
      const eligible = c.on_frontier && c.pass_rate >= minPass - 1e-12 && c.cost <= maxCost + 1e-12;
      const fill = !c.on_frontier ? COLORS.dim : (eligible ? COLORS.em : COLORS.am);
      const sel = c.id === state.pa.selectedId;
      const r = sel ? 8.5 : 6.2;
      const label = c.id + ": $" + c.cost.toFixed(2) + ", pass " + Math.round(c.pass_rate * 100) + "%";
      svg += '<g class="bp-point-btn" role="button" tabindex="0" data-pa-id="' + esc(c.id) + '" aria-label="' + esc(label) + '">';
      svg += '<circle cx="' + cx.toFixed(1) + '" cy="' + cy.toFixed(1) + '" r="' + r + '" fill="' + fill + '" stroke="' + (sel ? COLORS.fg : COLORS.bg) + '" stroke-width="' + (sel ? 2.4 : 1.3) + '"/>';
      const tx = c.cost > 4.2 ? cx - 10 : cx + 10;
      const anchor = c.cost > 4.2 ? "end" : "start";
      const ty = c.id === "agent-twin" ? cy - 2 : cy + 4;
      svg += '<text x="' + tx.toFixed(1) + '" y="' + ty.toFixed(1) + '" text-anchor="' + anchor + '" font-size="10.5" fill="' + COLORS.fg + '">' + esc(c.id) + '</text>';
      svg += "</g>";
    });
    svg += "</svg>";
    const chartEl = document.getElementById("pa-chart");
    chartEl.innerHTML = svg;

    chartEl.querySelectorAll("[data-pa-id]").forEach(function (node) {
      node.addEventListener("click", function () {
        state.pa.selectedId = node.getAttribute("data-pa-id");
        renderPareto();
      });
      node.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          state.pa.selectedId = node.getAttribute("data-pa-id");
          renderPareto();
        }
      });
    });

    /* Selected config detail */
    const picked = pa.configs.find(function (c) { return c.id === state.pa.selectedId; }) || pa.configs[0];
    const domStr = picked.dominated_by.length ? picked.dominated_by.join(", ") : "None (Pareto-optimal)";
    const note = picked.id === "agent-pro" || picked.id === "agent-twin"
      ? " Note: visually offset on plot to avoid overlapping its exact ($2.40, 86%) tie partner."
      : "";
    document.getElementById("pa-detail").innerHTML =
      "<strong>" + esc(picked.id) + "</strong> &mdash; " +
      "cost <code>$" + picked.cost.toFixed(2) + "</code>, pass rate <code>" + fmtPct(picked.pass_rate, 0) + "</code>, " +
      "tokens <code>" + picked.tokens.toLocaleString() + "</code>.<br>" +
      "Frontier status: <strong>" + (picked.on_frontier ? "On frontier" : "Dominated") + "</strong> &middot; " +
      "Dominated by: <code>" + esc(domStr) + "</code>." + esc(note);

    /* Table twin */
    let tbl = '<table class="bp-table"><caption>All 8 agent configs (id-sorted) from runs/agent-eval-pareto-frontier/result.json.</caption>';
    tbl += '<thead><tr><th scope="col">Config ID</th><th scope="col">Cost (USD)</th><th scope="col">Pass Rate</th><th scope="col">Tokens</th><th scope="col">Frontier</th><th scope="col">Eligible</th><th scope="col">Dominated By</th></tr></thead><tbody>';
    pa.configs.forEach(function (c) {
      const eligible = c.on_frontier && c.pass_rate >= minPass - 1e-12 && c.cost <= maxCost + 1e-12;
      const cls = c.id === state.pa.selectedId ? ' class="is-selected"' : (eligible ? ' class="is-highlight"' : "");
      tbl += '<tr' + cls + '><th scope="row">' + esc(c.id) + '</th>' +
        '<td class="num">$' + c.cost.toFixed(2) + '</td>' +
        '<td class="num">' + fmtPct(c.pass_rate, 0) + '</td>' +
        '<td class="num">' + c.tokens.toLocaleString() + '</td>' +
        '<td>' + (c.on_frontier ? "Yes" : "No") + '</td>' +
        '<td>' + (eligible ? "PASS" : "—") + '</td>' +
        '<td>' + esc(c.dominated_by.length ? c.dominated_by.join(", ") : "—") + '</td></tr>';
    });
    tbl += "</tbody></table>";
    document.getElementById("pa-table").innerHTML = tbl;
  }

  /* ---------- LAB 03: Calibration & Abstention Sweeper ---------- */
  function getCalBins(sysId) {
    const cal = DATA.calibration;
    if (sysId === "grounding_iou") {
      const sys = cal.systems.find(function (s) { return s.id === "grounding_iou"; });
      return {
        n: 48,
        bins: sys.bins.filter(function (b) { return b.n > 0; }).map(function (b) {
          return {
            bin: b.bin,
            range: b.range,
            n: b.n,
            correct: b.correct,
            mean_conf: b.mean_confidence,
            accuracy: b.accuracy,
          };
        }),
        desc: sys.description,
        cli: cal.cli_giou,
        label: "N = 48 IoU records",
      };
    }

    const sys = cal.systems.find(function (s) { return s.id === sysId; });
    const buckets = [];
    for (let i = 0; i < 10; i++) {
      buckets.push({ bin: i, range: (i * 0.1).toFixed(1) + "–" + ((i + 1) * 0.1).toFixed(1), n: 0, correct: 0, confSum: 0 });
    }
    cal.levels.forEach(function (lv) {
      let conf = lv.p;
      if (sysId === "overconfident") conf = 0.5 + 0.5 * lv.p;
      else if (sysId === "blind") conf = cal.blind_confidence;
      const bIdx = Math.min(Math.floor(conf * 10), 9);
      buckets[bIdx].n += lv.n;
      buckets[bIdx].correct += lv.correct;
      buckets[bIdx].confSum += conf * lv.n;
    });

    const active = buckets.filter(function (b) { return b.n > 0; }).map(function (b) {
      const mc = b.confSum / b.n;
      const acc = b.correct / b.n;
      return { bin: b.bin, range: b.range, n: b.n, correct: b.correct, mean_conf: mc, accuracy: acc };
    });

    return {
      n: cal.n_items,
      bins: active,
      desc: sys.description,
      cli: cal.cli,
      label: "N = 240 items",
    };
  }

  function evalAtTau(model, tau) {
    let totalAnswered = 0;
    let totalCorrect = 0;
    let fullEce = 0;
    let answeredEceSum = 0;
    let brierSum = 0;

    model.bins.forEach(function (b) {
      const gap = Math.abs(b.accuracy - b.mean_conf);
      fullEce += (b.n / model.n) * gap;
      if (b.mean_conf >= tau - 1e-12) {
        totalAnswered += b.n;
        totalCorrect += b.correct;
        answeredEceSum += b.n * gap;
        /* Exact item-level squared error inside bin with uniform conf */
        brierSum += b.correct * Math.pow(b.mean_conf - 1, 2) + (b.n - b.correct) * Math.pow(b.mean_conf, 2);
      }
    });

    const coverage = totalAnswered / model.n;
    return {
      tau: tau,
      answered: totalAnswered,
      abstained: model.n - totalAnswered,
      coverage: coverage,
      abstention: 1 - coverage,
      selectiveAcc: totalAnswered > 0 ? totalCorrect / totalAnswered : null,
      fullEce: fullEce,
      answeredEce: totalAnswered > 0 ? answeredEceSum / totalAnswered : null,
      brier: totalAnswered > 0 ? brierSum / totalAnswered : null,
    };
  }

  function renderCalibration() {
    const model = getCalBins(state.ca.system);
    const tau = state.ca.tau;
    const now = evalAtTau(model, tau);

    document.getElementById("ca-tau-val").textContent = "τ = " + tau.toFixed(2);
    document.getElementById("ca-sample-badge").textContent = model.label;
    document.getElementById("ca-system-desc").textContent = model.desc;
    document.getElementById("ca-cli").textContent = model.cli;
    document.getElementById("ca-caveat").textContent = "Provenance note (SYNTHETIC): " + DATA.calibration.caveat;

    document.getElementById("ca-kpis").innerHTML =
      '<div class="bp-kpi bp-kpi--cy"><strong>' + now.answered + ' / ' + model.n + '</strong><span>Answered items</span></div>' +
      '<div class="bp-kpi bp-kpi--am"><strong>' + fmtPct(now.coverage, 1) + '</strong><span>Coverage (' + fmtPct(now.abstention, 1) + ' abstain)</span></div>' +
      '<div class="bp-kpi bp-kpi--em"><strong>' + (now.selectiveAcc != null ? fmtPct(now.selectiveAcc, 1) : "—") + '</strong><span>Selective accuracy</span></div>' +
      '<div class="bp-kpi bp-kpi--rd"><strong>' + (now.answeredEce != null ? now.answeredEce.toFixed(4) : "—") + '</strong><span>Answered ECE (full ' + now.fullEce.toFixed(4) + ')</span></div>' +
      '<div class="bp-kpi"><strong>' + (now.brier != null ? now.brier.toFixed(4) : "—") + '</strong><span>Answered Brier</span></div>';

    /* Reliability SVG */
    const W = 520, H = 310, ML = 54, MR = 20, MT = 20, MB = 46;
    const PW = W - ML - MR, PH = H - MT - MB;
    const xOf = function (v) { return ML + v * PW; };
    const yOf = function (v) { return MT + (1 - v) * PH; };

    let rSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="ca-rel-t ca-rel-d">';
    rSvg += '<title id="ca-rel-t">Reliability diagram at abstention threshold tau ' + tau.toFixed(2) + '</title>';
    rSvg += '<desc id="ca-rel-d">Empirical accuracy against mean bin confidence for ' + esc(state.ca.system) + ' (' + model.label + '). Full ECE ' + now.fullEce.toFixed(4) + '.</desc>';

    /* Shaded abstention zone */
    rSvg += '<rect x="' + ML + '" y="' + MT + '" width="' + (tau * PW).toFixed(1) + '" height="' + PH + '" fill="rgba(149,165,189,0.09)"/>';
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      rSvg += '<line x1="' + ML + '" y1="' + yOf(t).toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yOf(t).toFixed(1) + '" stroke="' + COLORS.grid + '"/>';
      rSvg += '<line x1="' + xOf(t).toFixed(1) + '" y1="' + MT + '" x2="' + xOf(t).toFixed(1) + '" y2="' + (H - MB) + '" stroke="' + COLORS.grid + '"/>';
      rSvg += '<text x="' + (ML - 7) + '" y="' + (yOf(t) + 4).toFixed(1) + '" text-anchor="end" font-size="10.5" fill="' + COLORS.muted + '">' + t.toFixed(2) + '</text>';
      rSvg += '<text x="' + xOf(t).toFixed(1) + '" y="' + (H - MB + 16) + '" text-anchor="middle" font-size="10.5" fill="' + COLORS.muted + '">' + t.toFixed(2) + '</text>';
    });
    rSvg += '<line x1="' + ML + '" y1="' + (H - MB) + '" x2="' + (W - MR) + '" y2="' + MT + '" stroke="' + COLORS.em + '" stroke-dasharray="6 4" stroke-width="1.6"/>';
    rSvg += '<line x1="' + xOf(tau).toFixed(1) + '" y1="' + MT + '" x2="' + xOf(tau).toFixed(1) + '" y2="' + (H - MB) + '" stroke="' + COLORS.cy + '" stroke-width="1.5" stroke-dasharray="4 3"/>';
    rSvg += '<rect x="' + ML + '" y="' + MT + '" width="' + PW + '" height="' + PH + '" fill="none" stroke="' + COLORS.axis + '"/>';
    rSvg += '<text x="' + (ML + PW / 2) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '">mean bin confidence</text>';
    rSvg += '<text x="14" y="' + (MT + PH / 2) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '" transform="rotate(-90 14 ' + (MT + PH / 2) + ')">empirical accuracy</text>';

    if (model.bins.length > 1) {
      const pts = model.bins.map(function (b) { return xOf(b.mean_conf).toFixed(1) + "," + yOf(b.accuracy).toFixed(1); }).join(" ");
      rSvg += '<polyline points="' + pts + '" fill="none" stroke="' + COLORS.cy + '" stroke-width="2" opacity="0.7"/>';
    }
    model.bins.forEach(function (b) {
      const active = b.mean_conf >= tau - 1e-12;
      const rad = 4 + Math.min(6, Math.sqrt(b.n) * 0.55);
      rSvg += '<circle cx="' + xOf(b.mean_conf).toFixed(1) + '" cy="' + yOf(b.accuracy).toFixed(1) + '" r="' + rad.toFixed(1) + '" fill="' + (active ? COLORS.cy : COLORS.dim) + '" stroke="' + COLORS.bg + '" stroke-width="1.3"/>';
    });
    rSvg += "</svg>";
    document.getElementById("ca-reliability-chart").innerHTML = rSvg;

    /* Sweep SVG */
    const sweepRows = [];
    for (let i = 0; i <= 20; i++) {
      sweepRows.push(evalAtTau(model, Math.round(i * 5) / 100));
    }

    let sSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="ca-sw-t ca-sw-d">';
    sSvg += '<title id="ca-sw-t">Threshold sweep of selective accuracy and coverage</title>';
    sSvg += '<desc id="ca-sw-d">Coverage and selective accuracy across tau from 0.00 to 1.00. At tau ' + tau.toFixed(2) + ', coverage is ' + fmtPct(now.coverage) + '.</desc>';
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      sSvg += '<line x1="' + ML + '" y1="' + yOf(t).toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yOf(t).toFixed(1) + '" stroke="' + COLORS.grid + '"/>';
      sSvg += '<text x="' + (ML - 7) + '" y="' + (yOf(t) + 4).toFixed(1) + '" text-anchor="end" font-size="10.5" fill="' + COLORS.muted + '">' + Math.round(t * 100) + '%</text>';
      sSvg += '<text x="' + xOf(t).toFixed(1) + '" y="' + (H - MB + 16) + '" text-anchor="middle" font-size="10.5" fill="' + COLORS.muted + '">' + t.toFixed(2) + '</text>';
    });
    sSvg += '<rect x="' + ML + '" y="' + MT + '" width="' + PW + '" height="' + PH + '" fill="none" stroke="' + COLORS.axis + '"/>';
    const covPts = sweepRows.map(function (r) { return xOf(r.tau).toFixed(1) + "," + yOf(r.coverage).toFixed(1); }).join(" ");
    sSvg += '<polyline points="' + covPts + '" fill="none" stroke="' + COLORS.am + '" stroke-width="2.4"/>';
    const accPts = sweepRows.filter(function (r) { return r.selectiveAcc != null; }).map(function (r) {
      return xOf(r.tau).toFixed(1) + "," + yOf(r.selectiveAcc).toFixed(1);
    }).join(" ");
    if (accPts) sSvg += '<polyline points="' + accPts + '" fill="none" stroke="' + COLORS.em + '" stroke-width="2.4"/>';
    sSvg += '<line x1="' + xOf(tau).toFixed(1) + '" y1="' + MT + '" x2="' + xOf(tau).toFixed(1) + '" y2="' + (H - MB) + '" stroke="' + COLORS.cy + '" stroke-width="2" stroke-dasharray="5 3"/>';
    sSvg += '<circle cx="' + xOf(tau).toFixed(1) + '" cy="' + yOf(now.coverage).toFixed(1) + '" r="4.8" fill="' + COLORS.am + '" stroke="' + COLORS.bg + '" stroke-width="1.2"/>';
    if (now.selectiveAcc != null) {
      sSvg += '<circle cx="' + xOf(tau).toFixed(1) + '" cy="' + yOf(now.selectiveAcc).toFixed(1) + '" r="4.8" fill="' + COLORS.em + '" stroke="' + COLORS.bg + '" stroke-width="1.2"/>';
    }
    sSvg += '<text x="' + (ML + PW / 2) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '">confidence threshold (&tau;)</text>';
    sSvg += '<text x="14" y="' + (MT + PH / 2) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '" transform="rotate(-90 14 ' + (MT + PH / 2) + ')">rate</text>';
    sSvg += "</svg>";
    document.getElementById("ca-sweep-chart").innerHTML = sSvg;

    /* Table twin: active bins + selected tau summary */
    let tbl = '<table class="bp-table"><caption>Non-empty reliability bins for ' + esc(state.ca.system) + ' (' + model.label + '); dimmed rows abstain when conf &lt; ' + tau.toFixed(2) + '.</caption>';
    tbl += '<thead><tr><th scope="col">Bin</th><th scope="col">n</th><th scope="col">Correct</th><th scope="col">Mean Conf</th><th scope="col">Accuracy</th><th scope="col">|Gap|</th><th scope="col">Status at &tau;</th></tr></thead><tbody>';
    model.bins.forEach(function (b) {
      const active = b.mean_conf >= tau - 1e-12;
      const gap = Math.abs(b.accuracy - b.mean_conf);
      tbl += '<tr class="' + (active ? "" : "is-abstained") + '"><th scope="row">' + esc(b.range) + '</th>' +
        '<td class="num">' + b.n + '</td>' +
        '<td class="num">' + b.correct + '</td>' +
        '<td class="num">' + b.mean_conf.toFixed(4) + '</td>' +
        '<td class="num">' + b.accuracy.toFixed(4) + '</td>' +
        '<td class="num">' + gap.toFixed(4) + '</td>' +
        '<td>' + (active ? "Answer" : "Abstain") + '</td></tr>';
    });
    tbl += "</tbody></table>";
    document.getElementById("ca-table").innerHTML = tbl;
  }

  /* ---------- LAB 04: RAG Chunk-Overlap & Failure Treemap ---------- */
  function renderRagFailure() {
    const rf = DATA.rag_failure;
    const metric = state.rf.metric;
    const chunkFilter = state.rf.chunk;
    const minRecall = state.rf.minRecall;

    document.getElementById("rf-min-recall-val").textContent = minRecall.toFixed(2);
    document.getElementById("rf-cli").textContent = rf.cli_rag + "\n" + rf.cli_treemap;
    document.getElementById("rf-caveat").textContent = "Provenance note (SYNTHETIC): " + rf.caveat;

    const sizes = chunkFilter === "all" ? [256, 512, 1024] : [parseInt(chunkFilter, 10)];
    const sizeColors = { 256: COLORS.cy, 512: COLORS.am, 1024: COLORS.em };
    const configs = rf.rag.configs.filter(function (c) { return sizes.indexOf(c.chunk_size) !== -1; });
    const best = configs.slice().sort(function (a, b) {
      return b[metric] - a[metric] || a.token_cost - b.token_cost;
    })[0];
    const passCount = configs.filter(function (c) { return c.recall_at_k >= minRecall - 1e-12; }).length;

    document.getElementById("rf-kpis").innerHTML =
      '<div class="bp-kpi bp-kpi--am"><strong>' + best.chunk_size + ' / ' + best.overlap + '</strong><span>Best config</span></div>' +
      '<div class="bp-kpi bp-kpi--em"><strong>' + best.recall_at_k.toFixed(2) + '</strong><span>Top Recall@5</span></div>' +
      '<div class="bp-kpi bp-kpi--cy"><strong>' + passCount + ' / ' + configs.length + '</strong><span>Pass &ge; ' + minRecall.toFixed(2) + '</span></div>';

    /* RAG SVG */
    const W = 520, H = 290, ML = 54, MR = 20, MT = 20, MB = 46;
    const PW = W - ML - MR, PH = H - MT - MB;
    const xOf = function (ov) { return ML + (ov / 128) * PW; };
    const yMin = metric === "recall_at_k" ? 0.55 : 0.2;
    const yMax = metric === "recall_at_k" ? 0.95 : 0.9;
    const yOf = function (v) { return MT + (1 - (v - yMin) / (yMax - yMin)) * PH; };

    let gSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="rf-rag-t rf-rag-d">';
    gSvg += '<title id="rf-rag-t">RAG chunk-overlap recall curve</title>';
    gSvg += '<desc id="rf-rag-d">Line chart of ' + esc(metric) + ' against chunk overlap in tokens for chunk sizes ' + sizes.join(", ") + '.</desc>';

    for (let i = 0; i <= 4; i++) {
      const val = yMin + (i / 4) * (yMax - yMin);
      gSvg += '<line x1="' + ML + '" y1="' + yOf(val).toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yOf(val).toFixed(1) + '" stroke="' + COLORS.grid + '"/>';
      gSvg += '<text x="' + (ML - 7) + '" y="' + (yOf(val) + 4).toFixed(1) + '" text-anchor="end" font-size="10.5" fill="' + COLORS.muted + '">' + val.toFixed(2) + '</text>';
    }
    [0, 32, 64, 128].forEach(function (ov) {
      gSvg += '<line x1="' + xOf(ov).toFixed(1) + '" y1="' + MT + '" x2="' + xOf(ov).toFixed(1) + '" y2="' + (H - MB) + '" stroke="' + COLORS.grid + '"/>';
      gSvg += '<text x="' + xOf(ov).toFixed(1) + '" y="' + (H - MB + 16) + '" text-anchor="middle" font-size="10.5" fill="' + COLORS.muted + '">' + ov + '</text>';
    });
    if (metric === "recall_at_k" && minRecall >= yMin && minRecall <= yMax) {
      gSvg += '<line x1="' + ML + '" y1="' + yOf(minRecall).toFixed(1) + '" x2="' + (W - MR) + '" y2="' + yOf(minRecall).toFixed(1) + '" stroke="' + COLORS.rd + '" stroke-dasharray="6 4" stroke-width="1.5"/>';
    }
    gSvg += '<rect x="' + ML + '" y="' + MT + '" width="' + PW + '" height="' + PH + '" fill="none" stroke="' + COLORS.axis + '"/>';
    sizes.forEach(function (cs) {
      const grp = rf.rag.configs.filter(function (c) { return c.chunk_size === cs; }).sort(function (a, b) { return a.overlap - b.overlap; });
      const col = sizeColors[cs];
      const pts = grp.map(function (c) { return xOf(c.overlap).toFixed(1) + "," + yOf(c[metric]).toFixed(1); }).join(" ");
      gSvg += '<polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="2.4"/>';
      grp.forEach(function (c) {
        const isBest = c.chunk_size === best.chunk_size && c.overlap === best.overlap;
        gSvg += '<circle cx="' + xOf(c.overlap).toFixed(1) + '" cy="' + yOf(c[metric]).toFixed(1) + '" r="' + (isBest ? 6 : 4) + '" fill="' + col + '" stroke="' + (isBest ? COLORS.fg : COLORS.bg) + '" stroke-width="' + (isBest ? 2 : 1.1) + '"/>';
      });
    });
    gSvg += '<text x="' + (ML + PW / 2) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '">overlap (tokens)</text>';
    gSvg += '<text x="14" y="' + (MT + PH / 2) + '" text-anchor="middle" font-size="11.5" fill="' + COLORS.muted + '" transform="rotate(-90 14 ' + (MT + PH / 2) + ')">' + (metric === "recall_at_k" ? "recall@5" : "recall / 1k tok") + '</text>';
    gSvg += "</svg>";
    document.getElementById("rf-rag-chart").innerHTML = gSvg;

    /* Failure Taxonomy Proportional Treemap SVG */
    const cats = rf.failures.categories;
    const total = rf.failures.total;
    const catColors = [COLORS.pu, COLORS.cy, COLORS.am, COLORS.em, COLORS.rd, COLORS.muted];
    const TW = 520, TH = 220, TX = 12, TY = 16, TPW = TW - 24, TPH = TH - 52;
    let tSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + TW + ' ' + TH + '" role="img" aria-labelledby="rf-tm-t rf-tm-d">';
    tSvg += '<title id="rf-tm-t">Eval failure taxonomy proportional treemap</title>';
    tSvg += '<desc id="rf-tm-d">Proportional slice-and-dice treemap of ' + total + ' synthetic failure records across ' + cats.length + ' categories. Largest: ' + esc(rf.failures.top_name) + ' (' + rf.failures.top_pct.toFixed(1) + '%).</desc>';

    let prefix = 0;
    let prevX = TX;
    cats.forEach(function (cat, i) {
      prefix += cat.count;
      const nextX = i === cats.length - 1 ? TX + TPW : Math.round(TX + (prefix / total) * TPW);
      const cw = Math.max(0, nextX - prevX);
      const sel = cat.name === state.rf.selectedCat;
      const fill = catColors[i % catColors.length];
      tSvg += '<g class="bp-treemap-cell" role="button" tabindex="0" data-rf-cat="' + esc(cat.name) + '" aria-label="' + esc(cat.name + ": " + cat.count + " failures, " + cat.pct.toFixed(1) + "%") + '">';
      tSvg += '<rect x="' + prevX + '" y="' + TY + '" width="' + cw + '" height="' + TPH + '" fill="' + fill + '" fill-opacity="' + (sel ? "0.95" : "0.72") + '" stroke="' + (sel ? COLORS.fg : COLORS.bg) + '" stroke-width="' + (sel ? "2.4" : "1.5") + '" rx="3"/>';
      if (cw >= 64) {
        tSvg += '<text x="' + (prevX + cw / 2).toFixed(1) + '" y="' + (TY + TPH / 2 - 4) + '" text-anchor="middle" font-size="11.5" font-weight="700" fill="#07090e">' + esc(cat.name.replace("_", " ")) + '</text>';
        tSvg += '<text x="' + (prevX + cw / 2).toFixed(1) + '" y="' + (TY + TPH / 2 + 13) + '" text-anchor="middle" font-size="11" font-weight="700" fill="#07090e">' + cat.pct.toFixed(1) + '%</text>';
      } else if (cw >= 30) {
        tSvg += '<text x="' + (prevX + cw / 2).toFixed(1) + '" y="' + (TY + TPH / 2 + 4) + '" text-anchor="middle" font-size="10" font-weight="700" fill="#07090e">' + cat.count + '</text>';
      }
      tSvg += "</g>";
      prevX = nextX;
    });
    tSvg += '<text x="' + (TW / 2) + '" y="' + (TH - 12) + '" text-anchor="middle" font-size="11" fill="' + COLORS.muted + '">total = ' + total + ' synthetic failure records (area proportional to count)</text>';
    tSvg += "</svg>";
    const tmWrap = document.getElementById("rf-treemap-chart");
    tmWrap.innerHTML = tSvg;

    /* Category chips */
    const chipWrap = document.getElementById("rf-cat-chips");
    chipWrap.innerHTML = cats.map(function (c) {
      return '<button type="button" class="bp-chip" data-rf-cat="' + esc(c.name) + '" aria-pressed="' + (c.name === state.rf.selectedCat ? "true" : "false") + '">' + esc(c.name) + ' (' + c.count + ')</button>';
    }).join("");

    function bindCatSelect(root) {
      root.querySelectorAll("[data-rf-cat]").forEach(function (el) {
        el.addEventListener("click", function () {
          state.rf.selectedCat = el.getAttribute("data-rf-cat");
          renderRagFailure();
        });
        el.addEventListener("keydown", function (e) {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            state.rf.selectedCat = el.getAttribute("data-rf-cat");
            renderRagFailure();
          }
        });
      });
    }
    bindCatSelect(tmWrap);
    bindCatSelect(chipWrap);

    const activeCat = cats.find(function (c) { return c.name === state.rf.selectedCat; }) || cats[0];
    document.getElementById("rf-detail").innerHTML =
      "<strong>" + esc(activeCat.name) + "</strong> &mdash; <code>" + activeCat.count + " / " + total + "</code> records (<code>" + activeCat.pct.toFixed(1) + "%</code>).<br>" +
      "Recommended gate: " + esc(activeCat.mitigation);

    /* Combined table twin */
    let tbl = '<table class="bp-table"><caption>RAG chunk-overlap configs (N=12) from runs/rag-chunk-overlap-recall/curve.html.</caption>';
    tbl += '<thead><tr><th scope="col">Chunk / Overlap</th><th scope="col">Recall@5</th><th scope="col">Token Cost</th><th scope="col">Recall / 1k</th><th scope="col">Gate (&ge;' + minRecall.toFixed(2) + ')</th></tr></thead><tbody>';
    configs.forEach(function (c) {
      const isBest = c.chunk_size === best.chunk_size && c.overlap === best.overlap;
      tbl += '<tr class="' + (isBest ? "is-highlight" : "") + '"><th scope="row">' + c.chunk_size + ' / ' + c.overlap + '</th>' +
        '<td class="num">' + c.recall_at_k.toFixed(4) + '</td>' +
        '<td class="num">' + c.token_cost + '</td>' +
        '<td class="num">' + c.recall_per_1k.toFixed(4) + '</td>' +
        '<td>' + (c.recall_at_k >= minRecall - 1e-12 ? "PASS" : "FAIL") + '</td></tr>';
    });
    tbl += "</tbody></table>";

    tbl += '<table class="bp-table" style="margin-top:10px"><caption>Failure taxonomy slices (N=88) from runs/failure-taxonomy-treemap/failure_taxonomy_treemap.json.</caption>';
    tbl += '<thead><tr><th scope="col">Category</th><th scope="col">Count</th><th scope="col">Share (%)</th><th scope="col">Mitigation</th></tr></thead><tbody>';
    cats.forEach(function (c) {
      tbl += '<tr class="' + (c.name === state.rf.selectedCat ? "is-selected" : "") + '"><th scope="row">' + esc(c.name) + '</th>' +
        '<td class="num">' + c.count + '</td>' +
        '<td class="num">' + c.pct.toFixed(1) + '%</td>' +
        '<td style="white-space:normal">' + esc(c.mitigation) + '</td></tr>';
    });
    tbl += "</tbody></table>";
    document.getElementById("rf-table").innerHTML = tbl;
  }

  /* ---------- Wire Controls ---------- */
  document.querySelectorAll("[data-pk-mode]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.pk.mode = btn.getAttribute("data-pk-mode");
      document.querySelectorAll("[data-pk-mode]").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderPassAtK();
    });
  });
  document.getElementById("pk-max-k").addEventListener("input", function (e) {
    state.pk.maxK = parseInt(e.target.value, 10);
    renderPassAtK();
  });
  document.getElementById("pk-sim-n").addEventListener("input", function (e) {
    state.pk.simN = parseInt(e.target.value, 10);
    renderPassAtK();
  });
  document.getElementById("pk-sim-p").addEventListener("input", function (e) {
    state.pk.simP = parseInt(e.target.value, 10) / 100;
    renderPassAtK();
  });

  document.getElementById("pa-min-pass").addEventListener("input", function (e) {
    state.pa.minPass = parseInt(e.target.value, 10) / 100;
    renderPareto();
  });
  document.getElementById("pa-max-cost").addEventListener("input", function (e) {
    state.pa.maxCost = parseFloat(e.target.value);
    renderPareto();
  });
  document.getElementById("pa-show-dom").addEventListener("change", function (e) {
    state.pa.showDom = e.target.checked;
    renderPareto();
  });

  document.querySelectorAll("[data-ca-system]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.ca.system = btn.getAttribute("data-ca-system");
      document.querySelectorAll("[data-ca-system]").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderCalibration();
    });
  });
  document.getElementById("ca-tau").addEventListener("input", function (e) {
    state.ca.tau = parseFloat(e.target.value);
    renderCalibration();
  });

  document.querySelectorAll("[data-rf-metric]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.rf.metric = btn.getAttribute("data-rf-metric");
      document.querySelectorAll("[data-rf-metric]").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderRagFailure();
    });
  });
  document.querySelectorAll("[data-rf-chunk]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.rf.chunk = btn.getAttribute("data-rf-chunk");
      document.querySelectorAll("[data-rf-chunk]").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderRagFailure();
    });
  });
  document.getElementById("rf-min-recall").addEventListener("input", function (e) {
    state.rf.minRecall = parseFloat(e.target.value);
    renderRagFailure();
  });

  /* ---------- Export CSV / JSON ---------- */
  const STATUS_MAP = {
    "pass-at-k": "pk-status",
    pareto: "pa-status",
    calibration: "ca-status",
    "rag-failure": "rf-status",
  };

  function getExportPayload(lab) {
    if (lab === "pass-at-k") {
      const rows = buildPassAtKRows();
      return {
        stem: "pass-at-k-sweep-" + state.pk.mode,
        json: { lab: lab, provenance: "synthetic", state: state.pk, rows: rows },
        csv: rowsToCsv(
          ["k", "fixture_pass_at_k", "contributors", "fixture_ci_low", "fixture_ci_high", "sim_pass_at_k", "sim_ci_low", "sim_ci_high"],
          rows.map(function (r) {
            return [r.k, r.fixture == null ? "" : r.fixture.toFixed(6), r.contributors, r.fixtureCiLow == null ? "" : r.fixtureCiLow.toFixed(6), r.fixtureCiHigh == null ? "" : r.fixtureCiHigh.toFixed(6), r.sim.toFixed(6), r.simCiLow.toFixed(6), r.simCiHigh.toFixed(6)];
          })
        ),
      };
    }
    if (lab === "pareto") {
      const cfgs = DATA.pareto.configs.map(function (c) {
        return {
          id: c.id,
          cost: c.cost,
          pass_rate: c.pass_rate,
          tokens: c.tokens,
          on_frontier: c.on_frontier,
          eligible: c.on_frontier && c.pass_rate >= state.pa.minPass - 1e-12 && c.cost <= state.pa.maxCost + 1e-12,
          dominated_by: c.dominated_by,
        };
      });
      return {
        stem: "pareto-frontier-sweep",
        json: { lab: lab, provenance: "synthetic", state: state.pa, configs: cfgs },
        csv: rowsToCsv(
          ["id", "cost", "pass_rate", "tokens", "on_frontier", "eligible", "dominated_by"],
          cfgs.map(function (c) {
            return [c.id, c.cost.toFixed(2), c.pass_rate.toFixed(4), c.tokens, c.on_frontier, c.eligible, c.dominated_by.join(";")];
          })
        ),
      };
    }
    if (lab === "calibration") {
      const model = getCalBins(state.ca.system);
      const sweep = [];
      for (let i = 0; i <= 20; i++) sweep.push(evalAtTau(model, Math.round(i * 5) / 100));
      return {
        stem: "calibration-abstention-" + state.ca.system,
        json: { lab: lab, provenance: "synthetic", n: model.n, state: state.ca, active_bins: model.bins, sweep: sweep },
        csv: rowsToCsv(
          ["tau", "answered", "abstained", "coverage", "abstention_rate", "selective_accuracy", "full_ece", "answered_ece", "answered_brier"],
          sweep.map(function (r) {
            return [r.tau.toFixed(2), r.answered, r.abstained, r.coverage.toFixed(6), r.abstention.toFixed(6), r.selectiveAcc == null ? "" : r.selectiveAcc.toFixed(6), r.fullEce.toFixed(6), r.answeredEce == null ? "" : r.answeredEce.toFixed(6), r.brier == null ? "" : r.brier.toFixed(6)];
          })
        ),
      };
    }
    const cfgs = DATA.rag_failure.rag.configs;
    const cats = DATA.rag_failure.failures.categories;
    return {
      stem: "rag-overlap-and-failure-taxonomy",
      json: { lab: lab, provenance: "synthetic", state: state.rf, rag_configs: cfgs, failure_categories: cats },
      csv: rowsToCsv(
        ["section", "key", "metric_1", "metric_2", "metric_3", "note"],
        cfgs.map(function (c) {
          return ["rag", c.chunk_size + "/" + c.overlap, c.recall_at_k.toFixed(4), c.token_cost, c.recall_per_1k.toFixed(4), c.recall_at_k >= state.rf.minRecall ? "PASS" : "FAIL"];
        }).concat(cats.map(function (f) {
          return ["failure", f.name, f.count, f.pct.toFixed(4), "", f.mitigation];
        }))
      ),
    };
  }

  document.querySelectorAll("[data-export]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const kind = btn.getAttribute("data-export");
      const lab = btn.getAttribute("data-lab");
      const payload = getExportPayload(lab);
      if (kind === "csv") {
        triggerDownload(payload.stem + ".csv", payload.csv, "text/csv;charset=utf-8");
        flashStatus(STATUS_MAP[lab], "Exported " + payload.stem + ".csv");
      } else {
        triggerDownload(payload.stem + ".json", JSON.stringify(payload.json, null, 2) + "\n", "application/json;charset=utf-8");
        flashStatus(STATUS_MAP[lab], "Exported " + payload.stem + ".json");
      }
    });
  });

  /* ---------- Copy CLI snippet ---------- */
  document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const id = btn.getAttribute("data-copy-target");
      const pre = document.getElementById(id);
      if (!pre) return;
      const text = pre.textContent;
      const done = function () {
        const prev = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(function () { btn.textContent = prev; }, 1800);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(done);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); } catch (_) {}
        document.body.removeChild(ta);
        done();
      }
    });
  });

  /* ---------- Initial Render ---------- */
  renderPassAtK();
  renderPareto();
  renderCalibration();
  renderRagFailure();

  const hash = (location.hash || "").replace(/^#/, "");
  if (TAB_ORDER.indexOf(hash) !== -1) {
    activateTab(hash, false);
  }
})();
