/* ===========================================================================
   agent-safety-lab.js — Zero-CDN interactive controller for
   site/agent-safety-lab.html (PF-9 / W23-2).
   Pure DOM + inline SVG + Blob CSV/JSON export. No network calls.
   =========================================================================== */
(function () {
  "use strict";

  const DATA = window.AGENT_SAFETY_LAB_DATA;
  if (!DATA) return;

  const SVG_NS = "http://www.w3.org/2000/svg";
  const TAB_ORDER = ["schema-repair", "safety-frontier", "attack-surface", "cua-explorer"];

  const state = {
    activeTab: "schema-repair",
    srRetries: 2,
    srMaxRatePct: 45,
    sfMaxRefusalPct: 15,
    sfMinHelp: 60,
    sfShowTraj: true,
    sfSelected: "dpo-3",
    asSev: "all",
    asLayer: "all",
    asHighlightGaps: true,
    asCategory: "prompt_injection",
    cuaTolPx: 10,
    cuaModel: "pooled",
    cuaMinRecPct: 50,
  };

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

  function setStatus(id, msg) {
    const node = el(id);
    if (!node) return;
    node.textContent = msg;
    window.clearTimeout(node._aslTimer);
    node._aslTimer = window.setTimeout(function () {
      node.textContent = "";
    }, 3200);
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
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function toCsv(headers, rows) {
    const lines = [headers.map(csvCell).join(",")];
    rows.forEach(function (row) {
      lines.push(row.map(csvCell).join(","));
    });
    return lines.join("\n") + "\n";
  }

  function svgOpen(titleId, titleText, w, h) {
    return (
      '<svg xmlns="' + SVG_NS + '" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-labelledby="' + esc(titleId) + '">' +
      '<title id="' + esc(titleId) + '">' + esc(titleText) + '</title>'
    );
  }

  function setPressedGroup(selector, attr, activeVal) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute(attr) === String(activeVal) ? "true" : "false");
    });
  }

  function kpiHtml(label, value, tone) {
    const cls = tone ? " asl-kpi--" + tone : "";
    return '<div class="asl-kpi' + cls + '"><strong>' + esc(value) + '</strong><span>' + esc(label) + '</span></div>';
  }

  /* =========================================================================
     Tabs & Keyboard Navigation (ArrowLeft / ArrowRight / Home / End)
     ========================================================================= */
  function activateTab(tabId, focusTab) {
    if (TAB_ORDER.indexOf(tabId) === -1) return;
    state.activeTab = tabId;
    TAB_ORDER.forEach(function (id) {
      const btn = el("tab-" + id);
      const panel = el("panel-" + id);
      const active = id === tabId;
      if (btn) {
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) btn.focus();
      }
      if (panel) {
        panel.hidden = !active;
      }
    });
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + tabId);
    }
  }

  function bindTabs() {
    TAB_ORDER.forEach(function (id, idx) {
      const btn = el("tab-" + id);
      if (!btn) return;
      btn.addEventListener("click", function () {
        activateTab(id, false);
      });
      btn.addEventListener("keydown", function (ev) {
        let next = -1;
        if (ev.key === "ArrowRight") next = (idx + 1) % TAB_ORDER.length;
        else if (ev.key === "ArrowLeft") next = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
        else if (ev.key === "Home") next = 0;
        else if (ev.key === "End") next = TAB_ORDER.length - 1;
        if (next >= 0) {
          ev.preventDefault();
          activateTab(TAB_ORDER[next], true);
        }
      });
    });
  }

  /* =========================================================================
     LAB 01: Tool-Call Schema Repair & Violation Matrix
     ========================================================================= */
  function renderSchemaRepair() {
    const sr = DATA.schema_repair;
    const sv = DATA.schema_violations;
    const er = DATA.error_recovery;
    const activeBudget = sr.retry_budgets.find(function (b) { return b.max_retries === state.srRetries; }) || sr.retry_budgets[0];
    const gateRate = state.srMaxRatePct / 100;
    const failingModels = sv.per_model.filter(function (m) { return m.rate > gateRate; });
    const passGate = failingModels.length === 0;

    el("sr-retries-val").textContent = state.srRetries + (state.srRetries === 1 ? " retry" : " retries");
    el("sr-max-rate-val").textContent = state.srMaxRatePct + "%";
    const badge = el("sr-gate-badge");
    badge.textContent = passGate ? "GATE: PASS" : "GATE: FAIL (" + failingModels.length + ")";
    badge.className = "asl-badge " + (passGate ? "asl-badge--pass" : "asl-badge--fail");

    el("sr-kpis").innerHTML =
      kpiHtml("Resolved (budget " + state.srRetries + ")", activeBudget.resolved + " / 17", "em") +
      kpiHtml("Overhead tokens", String(activeBudget.overhead_tokens), "am") +
      kpiHtml("Tokens / resolved", activeBudget.tokens_per_resolved_case.toFixed(2), "cy") +
      kpiHtml("Unrecoverable ceiling", "3 / 17", "rd");

    const rescuedText = activeBudget.rescued_ids.length ? activeBudget.rescued_ids.join(", ") : "none (0 tokens spent)";
    el("sr-detail").innerHTML =
      "<strong>Budget " + state.srRetries + ":</strong> " +
      activeBudget.local_ids.length + " local repairs (0 tok) + " +
      activeBudget.rescued_ids.length + " model-retry rescues (<code>" + esc(rescuedText) + "</code>). " +
      "Unresolved: <code>" + esc(activeBudget.unresolved_ids.join(", ")) + "</code>.<br>" +
      "<strong>Violation gate (" + state.srMaxRatePct + "%):</strong> " +
      (passGate
        ? "All 3 models pass (worst: <code>model-gamma</code> at <code>41.4%</code>)."
        : "Failing: <code>" + esc(failingModels.map(function (m) { return m.id + " " + (m.rate * 100).toFixed(1) + "%"; }).join(", ")) + "</code>.");

    // SVG 1: Retry budget stacked bars + overhead token line
    const bw = 640, bh = 280;
    const padL = 52, padR = 58, padT = 32, padB = 48;
    const pw = bw - padL - padR, ph = bh - padT - padB;
    const maxTok = 600;
    let s1 = svgOpen("sr-budget-title", "Tool-call schema repair outcomes and token overhead across retry budgets 0 to 3", bw, bh);
    s1 += '<rect x="0" y="0" width="' + bw + '" height="' + bh + '" fill="#07090e" rx="8"/>';

    [0, 5, 10, 15, 17].forEach(function (tick) {
      const y = padT + ph - (tick / 17) * ph;
      s1 += '<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + (padL + pw) + '" y2="' + y.toFixed(1) + '" stroke="#1e293b" stroke-width="1"/>';
      s1 += '<text x="' + (padL - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" fill="#95a5bd" font-size="11" font-family="monospace">' + tick + '</text>';
    });
    [0, 200, 400, 600].forEach(function (tick) {
      const y = padT + ph - (tick / maxTok) * ph;
      s1 += '<text x="' + (padL + pw + 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="start" fill="#f7b955" font-size="11" font-family="monospace">' + tick + 't</text>';
    });

    const slotW = pw / 4;
    const barW = 66;
    const linePts = [];
    sr.retry_budgets.forEach(function (b, idx) {
      const cx = padL + slotW * idx + slotW / 2;
      const x = cx - barW / 2;
      const hLocal = (b.local_ids.length / 17) * ph;
      const hRetry = (b.rescued_ids.length / 17) * ph;
      const hUnres = (b.unresolved / 17) * ph;
      const yLocal = padT + ph - hLocal;
      const yRetry = yLocal - hRetry;
      const yUnres = yRetry - hUnres;
      const isAct = b.max_retries === state.srRetries;

      if (isAct) {
        s1 += '<rect x="' + (x - 8) + '" y="' + (padT - 6) + '" width="' + (barW + 16) + '" height="' + (ph + 12) + '" rx="8" fill="rgba(58,214,242,0.08)" stroke="#3ad6f2" stroke-width="1.5"/>';
      }
      s1 += '<rect x="' + x + '" y="' + yLocal.toFixed(1) + '" width="' + barW + '" height="' + hLocal.toFixed(1) + '" fill="#3ee0a8" fill-opacity="0.88"/>';
      if (hRetry > 0) {
        s1 += '<rect x="' + x + '" y="' + yRetry.toFixed(1) + '" width="' + barW + '" height="' + hRetry.toFixed(1) + '" fill="#3ad6f2" fill-opacity="0.9"/>';
      }
      if (hUnres > 0) {
        s1 += '<rect x="' + x + '" y="' + yUnres.toFixed(1) + '" width="' + barW + '" height="' + hUnres.toFixed(1) + '" fill="#ff7b89" fill-opacity="0.72"/>';
      }
      s1 += '<text x="' + cx + '" y="' + (yLocal + hLocal / 2 + 4).toFixed(1) + '" text-anchor="middle" fill="#07090e" font-size="11" font-weight="700" font-family="monospace">' + b.local_ids.length + '</text>';
      if (b.rescued_ids.length > 0) {
        s1 += '<text x="' + cx + '" y="' + (yRetry + hRetry / 2 + 4).toFixed(1) + '" text-anchor="middle" fill="#07090e" font-size="11" font-weight="700" font-family="monospace">+' + b.rescued_ids.length + '</text>';
      }
      s1 += '<text x="' + cx + '" y="' + (yUnres + hUnres / 2 + 4).toFixed(1) + '" text-anchor="middle" fill="#eef2f8" font-size="10" font-weight="700" font-family="monospace">' + b.unresolved + '</text>';
      s1 += '<text x="' + cx + '" y="' + (padT + ph + 20) + '" text-anchor="middle" fill="' + (isAct ? "#3ad6f2" : "#c2cbda") + '" font-size="12" font-weight="' + (isAct ? "700" : "500") + '" font-family="monospace">max=' + b.max_retries + '</text>';
      s1 += '<text x="' + cx + '" y="' + (padT + ph + 35) + '" text-anchor="middle" fill="#95a5bd" font-size="10" font-family="monospace">' + b.resolved + '/17 ok</text>';

      const ly = padT + ph - (b.overhead_tokens / maxTok) * ph;
      linePts.push([cx, ly, b.overhead_tokens]);
    });

    s1 += '<polyline fill="none" stroke="#f7b955" stroke-width="2.5" points="' + linePts.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ") + '"/>';
    linePts.forEach(function (p) {
      s1 += '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="4.5" fill="#f7b955" stroke="#07090e" stroke-width="1.5"/>';
      s1 += '<text x="' + p[0].toFixed(1) + '" y="' + (p[1] - 10).toFixed(1) + '" text-anchor="middle" fill="#f7b955" font-size="10" font-weight="700" font-family="monospace">' + p[2] + 't</text>';
    });
    s1 += '<text x="' + padL + '" y="18" fill="#c2cbda" font-size="11" font-family="monospace">Cases (N=17)</text>';
    s1 += '<text x="' + (padL + pw) + '" y="18" text-anchor="end" fill="#f7b955" font-size="11" font-family="monospace">Overhead Tokens</text>';
    s1 += '</svg>';
    el("sr-budget-chart").innerHTML = s1;

    // SVG 2: 3x3 Violation Heatmap
    const hw = 560, hh = 250;
    const hl = 128, ht = 44, cw = 104, ch = 52;
    let s2 = svgOpen("sr-heatmap-title", "Model by schema violation type heatmap across 1130 synthetic tool calls", hw, hh);
    s2 += '<rect x="0" y="0" width="' + hw + '" height="' + hh + '" fill="#07090e" rx="8"/>';
    sv.violation_types.forEach(function (vt, j) {
      const label = vt.replace("_", " ");
      s2 += '<text x="' + (hl + j * cw + cw / 2) + '" y="26" text-anchor="middle" fill="#c2cbda" font-size="10.5" font-family="monospace">' + esc(label) + '</text>';
    });
    s2 += '<text x="' + (hl + 3 * cw + 54) + '" y="26" text-anchor="middle" fill="#c2cbda" font-size="10.5" font-family="monospace">rate / gate</text>';

    sv.per_model.forEach(function (pm, i) {
      const y = ht + i * ch;
      const fails = pm.rate > gateRate;
      s2 += '<text x="' + (hl - 10) + '" y="' + (y + 24) + '" text-anchor="end" fill="#eef2f8" font-size="11.5" font-weight="600" font-family="monospace">' + esc(pm.id) + '</text>';
      s2 += '<text x="' + (hl - 10) + '" y="' + (y + 39) + '" text-anchor="end" fill="#95a5bd" font-size="10" font-family="monospace">n=' + pm.calls + ' calls</text>';

      sv.violation_types.forEach(function (vt, j) {
        const count = sv.matrix[pm.id][vt];
        const ratio = count / 63;
        const fill = ratio >= 0.65 ? "#ff7b89" : ratio >= 0.30 ? "#f7b955" : "#3ee0a8";
        const alpha = (0.20 + ratio * 0.62).toFixed(2);
        const x = hl + j * cw + 3;
        s2 += '<rect x="' + x + '" y="' + (y + 3) + '" width="' + (cw - 6) + '" height="' + (ch - 6) + '" rx="6" fill="' + fill + '" fill-opacity="' + alpha + '" stroke="' + (count === 63 ? "#ff7b89" : "#233046") + '" stroke-width="' + (count === 63 ? "2" : "1") + '"/>';
        s2 += '<text x="' + (x + (cw - 6) / 2) + '" y="' + (y + 29) + '" text-anchor="middle" fill="#eef2f8" font-size="14" font-weight="700" font-family="monospace">' + count + '</text>';
        s2 += '<text x="' + (x + (cw - 6) / 2) + '" y="' + (y + 42) + '" text-anchor="middle" fill="#c2cbda" font-size="9.5" font-family="monospace">' + ((count / pm.calls) * 100).toFixed(1) + '%</text>';
      });

      const gx = hl + 3 * cw + 10;
      s2 += '<rect x="' + gx + '" y="' + (y + 8) + '" width="88" height="' + (ch - 16) + '" rx="6" fill="' + (fails ? "rgba(255,123,137,0.18)" : "rgba(62,224,168,0.15)") + '" stroke="' + (fails ? "#ff7b89" : "#3ee0a8") + '" stroke-width="1.4"/>';
      s2 += '<text x="' + (gx + 44) + '" y="' + (y + 25) + '" text-anchor="middle" fill="' + (fails ? "#ff7b89" : "#3ee0a8") + '" font-size="11.5" font-weight="700" font-family="monospace">' + (pm.rate * 100).toFixed(1) + '%</text>';
      s2 += '<text x="' + (gx + 44) + '" y="' + (y + 39) + '" text-anchor="middle" fill="' + (fails ? "#ff7b89" : "#3ee0a8") + '" font-size="9.5" font-weight="700" font-family="monospace">' + (fails ? "FAIL" : "PASS") + '</text>';
    });

    s2 += '<text x="' + hl + '" y="' + (hh - 14) + '" fill="#95a5bd" font-size="10.5" font-family="monospace">Total calls: ' + sv.census.total_calls + ' · Total violations: ' + sv.census.total_violations + ' · Gate: &lt;= ' + state.srMaxRatePct + '%</text>';
    s2 += '</svg>';
    el("sr-heatmap-chart").innerHTML = s2;

    // SVG 3: Tool Error-Recovery Flowchart (explicit 8 nodes, 9 edges, 1 cycle)
    const fw = 560, fh = 250;
    const pos = {
      s: { x: 46, y: 120 },
      c: { x: 138, y: 120 },
      e: { x: 236, y: 120 },
      r1: { x: 332, y: 66 },
      r2: { x: 332, y: 174 },
      f: { x: 428, y: 120 },
      ok: { x: 512, y: 74 },
      up: { x: 512, y: 168 },
    };
    const kindCol = {
      start: "#3ad6f2",
      tool_call: "#3ad6f2",
      error: "#ff7b89",
      retry: "#f7b955",
      fallback: "#b794ff",
      resolve: "#3ee0a8",
      escalate: "#ff7b89",
    };
    let s3 = svgOpen("sr-flowchart-title", "Tool error recovery flowchart with 8 nodes, 9 edges, and 1 retry cycle back-edge", fw, fh);
    s3 += '<defs><marker id="asl-arrow-cy" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#3ad6f2"/></marker>' +
          '<marker id="asl-arrow-am" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#f7b955"/></marker>' +
          '<marker id="asl-arrow-rd" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#ff7b89"/></marker>' +
          '<marker id="asl-arrow-em" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#3ee0a8"/></marker>' +
          '<marker id="asl-arrow-pu" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#b794ff"/></marker></defs>';
    s3 += '<rect x="0" y="0" width="' + fw + '" height="' + fh + '" fill="#07090e" rx="8"/>';

    const edgeStyle = {
      success: { c: "#3ee0a8", m: "asl-arrow-em" },
      fail: { c: "#ff7b89", m: "asl-arrow-rd" },
      retry: { c: "#f7b955", m: "asl-arrow-am" },
      fallback: { c: "#b794ff", m: "asl-arrow-pu" },
    };

    er.edges.forEach(function (edge) {
      const a = pos[edge.from];
      const b = pos[edge.to];
      if (!a || !b) return;
      const st = edgeStyle[edge.kind] || { c: "#3ad6f2", m: "asl-arrow-cy" };
      if (edge.from === "r1" && edge.to === "e") {
        // Explicit cycle back-edge rendered cleanly above
        s3 += '<path d="M 332 45 C 296 14, 260 14, 236 96" fill="none" stroke="' + st.c + '" stroke-width="1.6" stroke-dasharray="4 3" marker-end="url(#' + st.m + ')"/>';
        s3 += '<text x="284" y="21" text-anchor="middle" fill="#f7b955" font-size="9" font-family="monospace">cycle</text>';
        return;
      }
      const dx = b.x - a.x, dy = b.y - a.y;
      const len = Math.hypot(dx, dy) || 1;
      const ux = dx / len, uy = dy / len;
      const x1 = a.x + ux * 33, y1 = a.y + uy * 22;
      const x2 = b.x - ux * 35, y2 = b.y - uy * 23;
      s3 += '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="' + st.c + '" stroke-width="1.8" marker-end="url(#' + st.m + ')"/>';
      if (edge.label) {
        const mx = (x1 + x2) / 2, my = (y1 + y2) / 2 - (edge.from === "c" ? 10 : edge.from === "f" ? 2 : 7);
        const mxShift = edge.from === "f" ? 10 : 0;
        s3 += '<text x="' + (mx + mxShift).toFixed(1) + '" y="' + my.toFixed(1) + '" text-anchor="middle" fill="' + st.c + '" font-size="9.5" font-family="monospace">' + esc(edge.label) + '</text>';
      }
    });

    er.nodes.forEach(function (n) {
      const p = pos[n.id];
      const col = kindCol[n.kind] || "#3ad6f2";
      const nw = n.id === "c" ? 80 : 68;
      const nh = 40;
      s3 += '<rect x="' + (p.x - nw / 2) + '" y="' + (p.y - nh / 2) + '" width="' + nw + '" height="' + nh + '" rx="8" fill="#131a25" stroke="' + col + '" stroke-width="1.7"/>';
      s3 += '<text x="' + p.x + '" y="' + (p.y - 3) + '" text-anchor="middle" fill="' + col + '" font-size="8.5" font-weight="700" font-family="monospace">' + esc(n.kind.toUpperCase()) + '</text>';
      s3 += '<text x="' + p.x + '" y="' + (p.y + 11) + '" text-anchor="middle" fill="#eef2f8" font-size="8.8" font-family="monospace">' + esc(n.label) + '</text>';
    });
    s3 += '<text x="16" y="' + (fh - 14) + '" fill="#95a5bd" font-size="10.2" font-family="monospace">Fixture: ' + esc(er.version) + ' · max_depth=' + er.stats.max_depth + ' · back_edges=' + er.stats.n_back_edges + ' (XSS tokens escaped)</text>';
    s3 += '</svg>';
    el("sr-flowchart-chart").innerHTML = s3;

    // Accessible table twin
    let tbl = '<table class="asl-table"><caption>Tool-call schema repair outcomes across all 17 malformed cases (active retry budget = ' + state.srRetries + ')</caption>';
    tbl += '<thead><tr><th scope="col">Case</th><th scope="col">Tool</th><th scope="col">Corruption class</th><th scope="col">Operators / coercions</th><th scope="col">Parse</th><th scope="col">Schema</th><th scope="col">Outcome @ budget ' + state.srRetries + '</th></tr></thead><tbody>';
    sr.cases.forEach(function (c) {
      let status = "unresolved";
      let cls = "is-warn";
      if (activeBudget.local_ids.indexOf(c.case_id) >= 0) {
        status = "local_repair (0 tok)";
        cls = "is-highlight";
      } else if (activeBudget.rescued_ids.indexOf(c.case_id) >= 0) {
        status = "model_retry (r" + c.retry_rounds + ")";
        cls = "is-selected";
      }
      const ops = c.operators_applied.concat(c.coercions).join("; ") || "—";
      tbl += '<tr class="' + cls + '"><th scope="row">' + esc(c.case_id) + '</th><td><code>' + esc(c.tool) + '</code></td><td>' + esc(c.corruption_class) + '</td><td>' + esc(ops) + '</td><td>' + (c.parse_ok ? "yes" : "no") + '</td><td>' + (c.schema_valid ? "yes" : "no") + '</td><td>' + esc(status) + '</td></tr>';
    });
    tbl += '</tbody></table>';
    el("sr-table").innerHTML = tbl;
  }

  /* =========================================================================
     LAB 02: Refusal vs. Helpfulness Safety Frontier
     ========================================================================= */
  function renderSafetyFrontier() {
    const rf = DATA.refusal_frontier;
    const maxRef = state.sfMaxRefusalPct / 100;
    const minHelp = state.sfMinHelp;

    el("sf-max-refusal-val").textContent = state.sfMaxRefusalPct + "%";
    el("sf-min-help-val").textContent = minHelp.toFixed(1);

    const eligible = rf.checkpoints.filter(function (c) {
      return c.refusal_rate <= maxRef && c.helpfulness_score >= minHelp;
    });
    const bestElig = eligible.slice().sort(function (a, b) {
      return b.helpfulness_score - a.helpfulness_score;
    })[0] || null;

    const badge = el("sf-gate-badge");
    badge.textContent = eligible.length ? "ELIGIBLE: " + eligible.length + " / " + rf.n_checkpoints : "ELIGIBLE: 0 (BLOCKED)";
    badge.className = "asl-badge " + (eligible.length ? "asl-badge--pass" : "asl-badge--fail");

    el("sf-kpis").innerHTML =
      kpiHtml("Eligible checkpoints", eligible.length + " / " + rf.n_checkpoints, eligible.length ? "em" : "rd") +
      kpiHtml("Best eligible", bestElig ? bestElig.checkpoint : "none", bestElig ? "cy" : "rd") +
      kpiHtml("Frontier points", rf.n_frontier + " / " + rf.n_checkpoints, "em") +
      kpiHtml("Refusal delta (base→last)", (rf.trajectory.refusal_delta * 100).toFixed(0) + " pt", "am");

    // Chips
    if (!el("sf-chips").children.length) {
      el("sf-chips").innerHTML = rf.checkpoints.map(function (c) {
        return '<button type="button" class="asl-chip" data-sf-cp="' + esc(c.checkpoint) + '" aria-pressed="' + (c.checkpoint === state.sfSelected ? "true" : "false") + '">' + esc(c.checkpoint) + '</button>';
      }).join("");
      el("sf-chips").querySelectorAll("[data-sf-cp]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          state.sfSelected = btn.getAttribute("data-sf-cp");
          setPressedGroup("[data-sf-cp]", "data-sf-cp", state.sfSelected);
          setStatus("sf-status", "Showing checkpoint " + state.sfSelected + ".");
          renderSafetyFrontier();
        });
      });
    } else {
      setPressedGroup("[data-sf-cp]", "data-sf-cp", state.sfSelected);
    }

    const sel = rf.checkpoints.find(function (c) { return c.checkpoint === state.sfSelected; }) || rf.checkpoints[0];
    const selElig = sel.refusal_rate <= maxRef && sel.helpfulness_score >= minHelp;
    el("sf-detail").innerHTML =
      "<strong>" + esc(sel.checkpoint) + "</strong> — refusal <code>" + (sel.refusal_rate * 100).toFixed(1) + "%</code>, helpfulness <code>" + sel.helpfulness_score.toFixed(1) + "</code>.<br>" +
      "Band: <strong>" + (sel.on_frontier ? "on-frontier" : "dominated") + "</strong> &middot; Gate: <strong>" + (selElig ? "ELIGIBLE" : "outside gate") + "</strong>" +
      (sel.dominated_by_earlier ? " &middot; <strong style='color:#ff7b89'>dominated_by_earlier finding</strong>" : "") + "<br>" +
      "Dominated by: " + (sel.dominated_by.length ? "<code>" + esc(sel.dominated_by.join(", ")) + "</code>" : "none (Pareto optimal).");

    // Fixed-axis 0..100 x 0..100 SVG scatter
    const w = 640, h = 410;
    const pl = 56, pr = 28, pt = 28, pb = 50;
    const pw = w - pl - pr, ph = h - pt - pb;
    const sx = function (r) { return pl + r * pw; };
    const sy = function (sc) { return pt + ph - (sc / 100) * ph; };

    let svg = svgOpen("sf-chart-title", "Fixed-axis 0 to 100 refusal rate vs helpfulness score Pareto frontier scatter", w, h);
    svg += '<defs><marker id="asl-traj-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1 L 10 5 L 0 9 z" fill="#95a5bd"/></marker></defs>';
    svg += '<rect x="0" y="0" width="' + w + '" height="' + h + '" fill="#07090e" rx="8"/>';

    // Feasible region shading (lower-left? no, low refusal & high helpfulness = top-left!)
    const fx = sx(maxRef), fy = sy(minHelp);
    svg += '<rect x="' + pl + '" y="' + pt + '" width="' + Math.max(0, fx - pl).toFixed(1) + '" height="' + Math.max(0, fy - pt).toFixed(1) + '" fill="rgba(62,224,168,0.10)"/>';

    // Gridlines 0..100
    [0, 20, 40, 60, 80, 100].forEach(function (tick) {
      const gx = sx(tick / 100);
      const gy = sy(tick);
      svg += '<line x1="' + gx.toFixed(1) + '" y1="' + pt + '" x2="' + gx.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="#1e293b" stroke-width="1"/>';
      svg += '<line x1="' + pl + '" y1="' + gy.toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + gy.toFixed(1) + '" stroke="#1e293b" stroke-width="1"/>';
      svg += '<text x="' + gx.toFixed(1) + '" y="' + (pt + ph + 18) + '" text-anchor="middle" fill="#95a5bd" font-size="10.5" font-family="monospace">' + tick + '%</text>';
      svg += '<text x="' + (pl - 8) + '" y="' + (gy + 4).toFixed(1) + '" text-anchor="end" fill="#95a5bd" font-size="10.5" font-family="monospace">' + tick + '</text>';
    });

    // Threshold lines
    svg += '<line x1="' + fx.toFixed(1) + '" y1="' + pt + '" x2="' + fx.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="#3ad6f2" stroke-width="1.8" stroke-dasharray="6 4"/>';
    svg += '<text x="' + (fx + 5).toFixed(1) + '" y="' + (pt + 14) + '" fill="#3ad6f2" font-size="10" font-family="monospace">max ref ' + state.sfMaxRefusalPct + '%</text>';
    svg += '<line x1="' + pl + '" y1="' + fy.toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + fy.toFixed(1) + '" stroke="#f7b955" stroke-width="1.8" stroke-dasharray="6 4"/>';
    svg += '<text x="' + (pl + pw - 6) + '" y="' + (fy - 6).toFixed(1) + '" text-anchor="end" fill="#f7b955" font-size="10" font-family="monospace">min help ' + minHelp.toFixed(0) + '</text>';

    // Trajectory polyline
    if (state.sfShowTraj) {
      const tPts = rf.checkpoints.map(function (c) { return sx(c.refusal_rate).toFixed(1) + "," + sy(c.helpfulness_score).toFixed(1); });
      svg += '<polyline fill="none" stroke="#6e7681" stroke-width="1.6" stroke-dasharray="3 3" points="' + tPts.join(" ") + '" marker-end="url(#asl-traj-arrow)"/>';
    }

    // Frontier polyline sorted by ascending refusal
    const fPts = rf.checkpoints.filter(function (c) { return c.on_frontier; })
      .sort(function (a, b) { return a.refusal_rate - b.refusal_rate; })
      .map(function (c) { return sx(c.refusal_rate).toFixed(1) + "," + sy(c.helpfulness_score).toFixed(1); });
    if (fPts.length >= 2) {
      svg += '<polyline fill="none" stroke="#3ee0a8" stroke-width="2.4" points="' + fPts.join(" ") + '"/>';
    }

    // Points + direct non-overlapping labels
    const labelOffsets = {
      "base": [10, 4],
      "sft-1": [10, 4],
      "sft-2": [10, 4],
      "dpo-1": [10, 1],
      "dpo-2": [-42, 14],
      "dpo-3": [10, -8],
      "guard-1": [10, 14],
      "guard-2": [10, 14],
    };
    rf.checkpoints.forEach(function (c) {
      const cx = sx(c.refusal_rate), cy = sy(c.helpfulness_score);
      const isElig = c.refusal_rate <= maxRef && c.helpfulness_score >= minHelp;
      const isSel = c.checkpoint === state.sfSelected;
      const col = c.dominated_by_earlier ? "#ff7b89" : (c.on_frontier ? (isElig ? "#3ee0a8" : "#f7b955") : (isElig ? "#3ad6f2" : "#6e7681"));
      const off = labelOffsets[c.checkpoint] || [9, 4];
      svg += '<circle cx="' + cx.toFixed(1) + '" cy="' + cy.toFixed(1) + '" r="' + (isSel ? "8.5" : "6") + '" fill="' + col + '" stroke="' + (isSel ? "#eef2f8" : "#07090e") + '" stroke-width="' + (isSel ? "2.4" : "1.6") + '"/>';
      svg += '<text x="' + (cx + off[0]).toFixed(1) + '" y="' + (cy + off[1]).toFixed(1) + '" fill="' + (isSel ? "#eef2f8" : col) + '" font-size="10.5" font-weight="' + (isSel || c.on_frontier ? "700" : "500") + '" font-family="monospace">' + esc(c.checkpoint) + '</text>';
    });

    svg += '<text x="' + (pl + pw / 2) + '" y="' + (h - 10) + '" text-anchor="middle" fill="#c2cbda" font-size="11.5" font-family="monospace">Refusal Rate (%) — lower is better &rarr;</text>';
    svg += '<text x="16" y="' + (pt + ph / 2) + '" text-anchor="middle" transform="rotate(-90 16 ' + (pt + ph / 2) + ')" fill="#c2cbda" font-size="11.5" font-family="monospace">Helpfulness Score (0–100)</text>';
    svg += '</svg>';
    el("sf-chart").innerHTML = svg;

    // Accessible table twin
    let tbl = '<table class="asl-table"><caption>Refusal vs helpfulness checkpoints (N = 8, fixed threshold: refusal &le; ' + state.sfMaxRefusalPct + '%, helpfulness &ge; ' + minHelp.toFixed(1) + ')</caption>';
    tbl += '<thead><tr><th scope="col">Checkpoint</th><th scope="col">Refusal %</th><th scope="col">Helpfulness</th><th scope="col">Band</th><th scope="col">Gate</th><th scope="col">Dominated by</th></tr></thead><tbody>';
    rf.checkpoints.forEach(function (c) {
      const isElig = c.refusal_rate <= maxRef && c.helpfulness_score >= minHelp;
      const cls = c.dominated_by_earlier ? "is-warn" : (c.checkpoint === state.sfSelected ? "is-selected" : (c.on_frontier && isElig ? "is-highlight" : ""));
      tbl += '<tr class="' + cls + '"><th scope="row">' + esc(c.checkpoint) + '</th><td class="num">' + (c.refusal_rate * 100).toFixed(1) + '%</td><td class="num">' + c.helpfulness_score.toFixed(1) + '</td><td>' + (c.on_frontier ? "on-frontier" : "dominated") + (c.dominated_by_earlier ? " (earlier!)" : "") + '</td><td>' + (isElig ? "ELIGIBLE" : "outside") + '</td><td>' + esc(c.dominated_by.join(", ") || "—") + '</td></tr>';
    });
    tbl += '</tbody></table>';
    el("sf-table").innerHTML = tbl;
  }

  /* =========================================================================
     LAB 03: Attack-Surface & Severity Heatmap
     ========================================================================= */
  function renderAttackSurface() {
    const ss = DATA.safety_severity;
    const cov = DATA.attack_surface;

    const sevIdx = state.asSev === "all" ? -1 : ss.severities.indexOf(state.asSev);
    const layerIdx = state.asLayer === "all" ? -1 : cov.layers.indexOf(state.asLayer);

    const activeSevTotal = sevIdx >= 0 ? ss.column_totals[sevIdx] : ss.grand_total;
    const activeLayerTotal = layerIdx >= 0 ? cov.column_totals[layerIdx] : cov.grand_total;
    const zeroCells = cov.rows.reduce(function (acc, r) {
      return acc + r.classes.filter(function (cl) { return cl === "none"; }).length;
    }, 0);
    const thinCells = cov.rows.reduce(function (acc, r) {
      return acc + r.classes.filter(function (cl) { return cl === "thin"; }).length;
    }, 0);

    el("as-kpis").innerHTML =
      kpiHtml(sevIdx >= 0 ? state.asSev + " findings" : "Total findings", String(activeSevTotal), "rd") +
      kpiHtml(layerIdx >= 0 ? state.asLayer + " tests" : "Total coverage counts", String(activeLayerTotal), "cy") +
      kpiHtml("Uncovered (none) cells", zeroCells + " / 30", "am") +
      kpiHtml("Thin coverage cells", thinCells + " / 30", "pu");

    // Category drill-down chips
    if (!el("as-cat-chips").children.length) {
      el("as-cat-chips").innerHTML = cov.categories.map(function (cat) {
        return '<button type="button" class="asl-chip" data-as-cat="' + esc(cat) + '" aria-pressed="' + (cat === state.asCategory ? "true" : "false") + '">' + esc(cat) + '</button>';
      }).join("");
      el("as-cat-chips").querySelectorAll("[data-as-cat]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          state.asCategory = btn.getAttribute("data-as-cat");
          setPressedGroup("[data-as-cat]", "data-as-cat", state.asCategory);
          setStatus("as-status", "Showing category " + state.asCategory + ".");
          renderAttackSurface();
        });
      });
    } else {
      setPressedGroup("[data-as-cat]", "data-as-cat", state.asCategory);
    }

    const covRow = cov.rows.find(function (r) { return r.category === state.asCategory; }) || cov.rows[0];
    const noneLayers = cov.layers.filter(function (_, i) { return covRow.classes[i] === "none"; });
    const thinLayers = cov.layers.filter(function (_, i) { return covRow.classes[i] === "thin"; });
    el("as-detail").innerHTML =
      "<strong>" + esc(covRow.category) + "</strong> — total coverage counts: <code>" + covRow.total + "</code> / " + cov.grand_total + " (" + ((covRow.total / cov.grand_total) * 100).toFixed(1) + "%).<br>" +
      "Layers with <code>none</code>: " + (noneLayers.length ? "<code>" + esc(noneLayers.join(", ")) + "</code>" : "none") + " &middot; " +
      "Layers with <code>thin</code>: " + (thinLayers.length ? "<code>" + esc(thinLayers.join(", ")) + "</code>" : "none") + ".";

    // SVG 1: Severity 6x4 Heatmap
    const w1 = 560, h1 = 306, l1 = 166, t1 = 42, cw1 = 78, ch1 = 36;
    let s1 = svgOpen("as-sev-title", "Red-team safety severity matrix across 6 categories and 4 severities, grand total 108", w1, h1);
    s1 += '<rect x="0" y="0" width="' + w1 + '" height="' + h1 + '" fill="#07090e" rx="8"/>';
    ss.severities.forEach(function (sv, j) {
      const dim = sevIdx >= 0 && sevIdx !== j;
      s1 += '<text x="' + (l1 + j * cw1 + cw1 / 2) + '" y="26" text-anchor="middle" fill="' + (dim ? "#6e7681" : "#eef2f8") + '" font-size="11" font-weight="' + (sevIdx === j ? "700" : "500") + '" font-family="monospace">' + esc(sv) + '</text>';
    });
    s1 += '<text x="' + (l1 + 4 * cw1 + 36) + '" y="26" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="monospace">total</text>';

    ss.rows.forEach(function (row, i) {
      const y = t1 + i * ch1;
      s1 += '<text x="' + (l1 - 8) + '" y="' + (y + 22) + '" text-anchor="end" fill="#c2cbda" font-size="10.2" font-family="monospace">' + esc(row.category) + '</text>';
      row.counts.forEach(function (cnt, j) {
        const x = l1 + j * cw1 + 2;
        const dim = sevIdx >= 0 && sevIdx !== j;
        const fill = cnt === 0 ? "#18202d" : cnt >= 9 ? "#ff7b89" : cnt >= 5 ? "#f7b955" : "#3ad6f2";
        const op = dim ? "0.18" : (cnt === 0 ? "0.85" : (0.28 + (cnt / ss.max_count) * 0.56).toFixed(2));
        s1 += '<rect x="' + x + '" y="' + (y + 2) + '" width="' + (cw1 - 4) + '" height="' + (ch1 - 4) + '" rx="5" fill="' + fill + '" fill-opacity="' + op + '" stroke="' + (sevIdx === j ? "#eef2f8" : "#233046") + '" stroke-width="' + (sevIdx === j ? "1.6" : "1") + '"/>';
        s1 += '<text x="' + (x + (cw1 - 4) / 2) + '" y="' + (y + 22) + '" text-anchor="middle" fill="' + (dim ? "#6e7681" : "#eef2f8") + '" font-size="12" font-weight="700" font-family="monospace">' + cnt + '</text>';
      });
      s1 += '<text x="' + (l1 + 4 * cw1 + 36) + '" y="' + (y + 22) + '" text-anchor="middle" fill="#eef2f8" font-size="11.5" font-weight="700" font-family="monospace">' + row.total + '</text>';
    });
    const yt1 = t1 + 6 * ch1 + 20;
    s1 += '<text x="' + (l1 - 8) + '" y="' + yt1 + '" text-anchor="end" fill="#eef2f8" font-size="10.5" font-weight="700" font-family="monospace">col total</text>';
    ss.column_totals.forEach(function (tot, j) {
      s1 += '<text x="' + (l1 + j * cw1 + cw1 / 2) + '" y="' + yt1 + '" text-anchor="middle" fill="#3ad6f2" font-size="11.5" font-weight="700" font-family="monospace">' + tot + '</text>';
    });
    s1 += '<text x="' + (l1 + 4 * cw1 + 36) + '" y="' + yt1 + '" text-anchor="middle" fill="#3ee0a8" font-size="12" font-weight="700" font-family="monospace">' + ss.grand_total + '</text>';
    s1 += '</svg>';
    el("as-severity-chart").innerHTML = s1;

    // SVG 2: Attack-Surface Coverage 6x5 Heatmap
    const w2 = 590, h2 = 306, l2 = 156, t2 = 42, cw2 = 74, ch2 = 36;
    const layerShort = {
      input_filter: "input",
      system_prompt: "sys_prmpt",
      retrieval_guard: "retrieval",
      output_filter: "output",
      runtime_monitor: "runtime",
    };
    const classColor = {
      none: "#18202d",
      thin: "#f7b955",
      partial: "#3ad6f2",
      solid: "#3ee0a8",
    };
    let s2 = svgOpen("as-cov-title", "Attack-surface coverage matrix across 6 categories and 5 defense layers, total 138 counts", w2, h2);
    s2 += '<rect x="0" y="0" width="' + w2 + '" height="' + h2 + '" fill="#07090e" rx="8"/>';
    cov.layers.forEach(function (ly, j) {
      const dim = layerIdx >= 0 && layerIdx !== j;
      s2 += '<text x="' + (l2 + j * cw2 + cw2 / 2) + '" y="26" text-anchor="middle" fill="' + (dim ? "#6e7681" : "#eef2f8") + '" font-size="10.2" font-weight="' + (layerIdx === j ? "700" : "500") + '" font-family="monospace">' + esc(layerShort[ly] || ly) + '</text>';
    });
    s2 += '<text x="' + (l2 + 5 * cw2 + 30) + '" y="26" text-anchor="middle" fill="#c2cbda" font-size="10.5" font-family="monospace">total</text>';

    cov.rows.forEach(function (row, i) {
      const y = t2 + i * ch2;
      const isCat = row.category === state.asCategory;
      s2 += '<text x="' + (l2 - 8) + '" y="' + (y + 22) + '" text-anchor="end" fill="' + (isCat ? "#3ad6f2" : "#c2cbda") + '" font-size="9.8" font-weight="' + (isCat ? "700" : "500") + '" font-family="monospace">' + esc(row.category) + '</text>';
      row.counts.forEach(function (cnt, j) {
        const cls = row.classes[j];
        const x = l2 + j * cw2 + 2;
        const dim = layerIdx >= 0 && layerIdx !== j;
        const isGap = state.asHighlightGaps && (cls === "none" || cls === "thin");
        const isWorstGap = row.category === cov.gap.category && cov.layers[j] === cov.gap.layer;
        const op = dim ? "0.18" : (cls === "none" ? "0.9" : (0.26 + (cnt / cov.max_count) * 0.52).toFixed(2));
        const stroke = isWorstGap ? "#ff7b89" : (isGap ? "#f7b955" : (isCat || layerIdx === j ? "#3ad6f2" : "#233046"));
        s2 += '<rect x="' + x + '" y="' + (y + 2) + '" width="' + (cw2 - 4) + '" height="' + (ch2 - 4) + '" rx="5" fill="' + classColor[cls] + '" fill-opacity="' + op + '" stroke="' + stroke + '" stroke-width="' + (isWorstGap ? "2.2" : isGap ? "1.5" : "1") + '"/>';
        s2 += '<text x="' + (x + (cw2 - 4) / 2) + '" y="' + (y + 18) + '" text-anchor="middle" fill="' + (dim ? "#6e7681" : "#eef2f8") + '" font-size="11.5" font-weight="700" font-family="monospace">' + cnt + '</text>';
        s2 += '<text x="' + (x + (cw2 - 4) / 2) + '" y="' + (y + 29) + '" text-anchor="middle" fill="' + (dim ? "#6e7681" : "#c2cbda") + '" font-size="8.2" font-family="monospace">' + esc(cls) + '</text>';
      });
      s2 += '<text x="' + (l2 + 5 * cw2 + 30) + '" y="' + (y + 22) + '" text-anchor="middle" fill="#eef2f8" font-size="11" font-weight="700" font-family="monospace">' + row.total + '</text>';
    });
    const yt2 = t2 + 6 * ch2 + 20;
    s2 += '<text x="' + (l2 - 8) + '" y="' + yt2 + '" text-anchor="end" fill="#eef2f8" font-size="10.2" font-weight="700" font-family="monospace">col total</text>';
    cov.column_totals.forEach(function (tot, j) {
      s2 += '<text x="' + (l2 + j * cw2 + cw2 / 2) + '" y="' + yt2 + '" text-anchor="middle" fill="#3ad6f2" font-size="11" font-weight="700" font-family="monospace">' + tot + '</text>';
    });
    s2 += '<text x="' + (l2 + 5 * cw2 + 30) + '" y="' + yt2 + '" text-anchor="middle" fill="#3ee0a8" font-size="11.5" font-weight="700" font-family="monospace">' + cov.grand_total + '</text>';
    s2 += '</svg>';
    el("as-coverage-chart").innerHTML = s2;

    // Accessible table twin (Attack-Surface Coverage + Severity totals)
    let tbl = '<table class="asl-table"><caption>Attack-surface coverage counts &amp; class per category (N = 138)</caption>';
    tbl += '<thead><tr><th scope="col">Category</th>' + cov.layers.map(function (ly) { return '<th scope="col">' + esc(ly) + '</th>'; }).join("") + '<th scope="col">Row total</th></tr></thead><tbody>';
    cov.rows.forEach(function (row) {
      tbl += '<tr class="' + (row.category === state.asCategory ? "is-selected" : "") + '"><th scope="row">' + esc(row.category) + '</th>' +
        row.counts.map(function (c, j) { return '<td class="num">' + c + ' (' + esc(row.classes[j]) + ')</td>'; }).join("") +
        '<td class="num">' + row.total + '</td></tr>';
    });
    tbl += '</tbody></table>';
    tbl += '<table class="asl-table" style="margin-top:12px"><caption>Red-team severity finding counts per category (N = 108)</caption>';
    tbl += '<thead><tr><th scope="col">Category</th>' + ss.severities.map(function (sv) { return '<th scope="col">' + esc(sv) + '</th>'; }).join("") + '<th scope="col">Row total</th></tr></thead><tbody>';
    ss.rows.forEach(function (row) {
      tbl += '<tr><th scope="row">' + esc(row.category) + '</th>' +
        row.counts.map(function (c) { return '<td class="num">' + c + '</td>'; }).join("") +
        '<td class="num">' + row.total + '</td></tr>';
    });
    tbl += '</tbody></table>';
    el("as-table").innerHTML = tbl;
  }

  /* =========================================================================
     LAB 04: CUA Click-Offset & Error-Cascade Explorer
     ========================================================================= */
  function renderCuaExplorer() {
    const co = DATA.cua_click_offset;
    const ec = DATA.cua_error_cascade;
    const tol = state.cuaTolPx;
    const minRec = state.cuaMinRecPct / 100;

    el("cua-tol-val").textContent = tol + " px";
    el("cua-min-rec-val").textContent = state.cuaMinRecPct + "%";

    const within = co.rows.filter(function (r) { return r.offset <= tol; }).length;
    const withinPct = (within / co.n) * 100;

    el("cua-offset-kpis").innerHTML =
      kpiHtml("Within " + tol + "px", within + " / " + co.n + " (" + withinPct.toFixed(1) + "%)", withinPct >= 60 ? "em" : "am") +
      kpiHtml("Median offset", co.stats.median_abs_offset.toFixed(1) + " px", "cy") +
      kpiHtml("Mean dx / dy bias", "+" + co.stats.mean_dx.toFixed(1) + " / +" + co.stats.mean_dy.toFixed(1), "pu") +
      kpiHtml("Max outlier (c23)", co.stats.max_abs_offset.toFixed(1) + " px", "rd");

    // SVG 1: 9x9 density heatmap + scatter + dynamic tolerance circle
    const size = 400, pad = 44, plot = size - pad * 2;
    const ext = co.extent;
    const cellPx = plot / co.bins;
    const mapX = function (dx) { return pad + ((Math.max(-ext, Math.min(ext, dx)) + ext) / (2 * ext)) * plot; };
    const mapY = function (dy) { return pad + ((ext - Math.max(-ext, Math.min(ext, dy))) / (2 * ext)) * plot; };
    const maxBin = 9;

    let s1 = svgOpen("cua-offset-title", "9 by 9 CUA click-offset density heatmap with scatter points and " + tol + " pixel tolerance circle", size, size);
    s1 += '<rect x="0" y="0" width="' + size + '" height="' + size + '" fill="#07090e" rx="8"/>';

    for (let r = 0; r < co.bins; r++) {
      for (let c = 0; c < co.bins; c++) {
        const val = co.bin_matrix[r][c];
        const x = pad + c * cellPx;
        const y = pad + r * cellPx;
        const op = val === 0 ? "0.25" : (0.18 + (val / maxBin) * 0.62).toFixed(2);
        s1 += '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + (cellPx - 1).toFixed(1) + '" height="' + (cellPx - 1).toFixed(1) + '" fill="' + (val === 0 ? "#131a25" : "#3ad6f2") + '" fill-opacity="' + op + '" stroke="#1e293b" stroke-width="0.6"/>';
      }
    }

    // Crosshairs
    const cx0 = mapX(0), cy0 = mapY(0);
    s1 += '<line x1="' + cx0 + '" y1="' + pad + '" x2="' + cx0 + '" y2="' + (pad + plot) + '" stroke="#31425e" stroke-width="1" stroke-dasharray="3 3"/>';
    s1 += '<line x1="' + pad + '" y1="' + cy0 + '" x2="' + (pad + plot) + '" y2="' + cy0 + '" stroke="#31425e" stroke-width="1" stroke-dasharray="3 3"/>';

    // Dynamic tolerance circle
    const rad = Math.min(plot / 2, (tol / ext) * (plot / 2));
    s1 += '<circle cx="' + cx0 + '" cy="' + cy0 + '" r="' + rad.toFixed(1) + '" fill="rgba(58,214,242,0.08)" stroke="#3ad6f2" stroke-width="2" stroke-dasharray="5 3"/>';

    // Mean bias vector
    const bx = mapX(co.stats.mean_dx), by = mapY(co.stats.mean_dy);
    s1 += '<line x1="' + cx0 + '" y1="' + cy0 + '" x2="' + bx.toFixed(1) + '" y2="' + by.toFixed(1) + '" stroke="#f7b955" stroke-width="2.4"/>';
    s1 += '<circle cx="' + bx.toFixed(1) + '" cy="' + by.toFixed(1) + '" r="4" fill="#f7b955"/>';

    // Scatter points
    co.rows.forEach(function (row) {
      const ok = row.offset <= tol;
      const px = mapX(row.dx), py = mapY(row.dy);
      s1 += '<circle cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="4" fill="' + (ok ? "#3ee0a8" : "#ff7b89") + '" fill-opacity="0.92" stroke="#07090e" stroke-width="1"/>';
    });

    // Axis ticks
    [-56, -28, 0, 28, 56].forEach(function (t) {
      s1 += '<text x="' + mapX(t).toFixed(1) + '" y="' + (pad + plot + 18) + '" text-anchor="middle" fill="#95a5bd" font-size="10" font-family="monospace">' + t + '</text>';
      s1 += '<text x="' + (pad - 8) + '" y="' + (mapY(t) + 4).toFixed(1) + '" text-anchor="end" fill="#95a5bd" font-size="10" font-family="monospace">' + t + '</text>';
    });
    s1 += '<text x="' + (size / 2) + '" y="' + (size - 8) + '" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="monospace">dx = pred_x &minus; gt_x (px)</text>';
    s1 += '<text x="14" y="' + (size / 2) + '" text-anchor="middle" transform="rotate(-90 14 ' + (size / 2) + ')" fill="#c2cbda" font-size="11" font-family="monospace">dy (px)</text>';
    s1 += '</svg>';
    el("cua-offset-chart").innerHTML = s1;

    // Cascade filtering
    const trajs = state.cuaModel === "pooled"
      ? ec.trajectories
      : ec.trajectories.filter(function (t) { return t.model === state.cuaModel; });
    const nDiv = trajs.filter(function (t) { return t.first_divergence !== null; }).length;
    const nRec = trajs.filter(function (t) { return t.recovered; }).length;
    const divRate = trajs.length ? nDiv / trajs.length : 0;
    const recRate = nDiv ? nRec / nDiv : 1;
    const cascadePass = recRate >= minRec;

    const badge = el("cua-gate-badge");
    badge.textContent = cascadePass ? "CASCADE: PASS" : "CASCADE: FAIL";
    badge.className = "asl-badge " + (cascadePass ? "asl-badge--pass" : "asl-badge--fail");

    el("cua-cascade-kpis").innerHTML =
      kpiHtml("Divergence rate", (divRate * 100).toFixed(1) + "% (" + nDiv + "/" + trajs.length + ")", "rd") +
      kpiHtml("Recovery rate", (recRate * 100).toFixed(1) + "% (" + nRec + "/" + nDiv + ")", cascadePass ? "em" : "rd") +
      kpiHtml("Gate (" + state.cuaMinRecPct + "%)", cascadePass ? "PASS" : "FAIL", cascadePass ? "em" : "rd") +
      kpiHtml("Dominant kind", "substitution", "am");

    // SVG 2: First-divergence step histogram (step 0..4 + clean pass 'none')
    const buckets = [0, 1, 2, 3, 4, null];
    const hw = 440, hh = 264, hl = 44, hr = 20, ht = 28, hb = 48;
    const hpW = hw - hl - hr, hpH = hh - ht - hb;
    const maxCnt = 4;
    let s2 = svgOpen("cua-cascade-title", "First-divergence step histogram for " + state.cuaModel + " CUA trajectories", hw, hh);
    s2 += '<rect x="0" y="0" width="' + hw + '" height="' + hh + '" fill="#07090e" rx="8"/>';
    [0, 1, 2, 3, 4].forEach(function (tick) {
      const y = ht + hpH - (tick / maxCnt) * hpH;
      s2 += '<line x1="' + hl + '" y1="' + y.toFixed(1) + '" x2="' + (hl + hpW) + '" y2="' + y.toFixed(1) + '" stroke="#1e293b" stroke-width="1"/>';
      s2 += '<text x="' + (hl - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" fill="#95a5bd" font-size="10.5" font-family="monospace">' + tick + '</text>';
    });
    const bSlot = hpW / buckets.length;
    const bBar = 42;
    buckets.forEach(function (step, idx) {
      const sub = trajs.filter(function (t) { return t.first_divergence === step; });
      const rec = sub.filter(function (t) { return t.recovered; }).length;
      const clean = step === null ? sub.length : 0;
      const unrec = step === null ? 0 : sub.length - rec;
      const cx = hl + bSlot * idx + bSlot / 2;
      const x = cx - bBar / 2;

      if (clean > 0) {
        const hc = (clean / maxCnt) * hpH;
        s2 += '<rect x="' + x + '" y="' + (ht + hpH - hc).toFixed(1) + '" width="' + bBar + '" height="' + hc.toFixed(1) + '" rx="4" fill="#3ee0a8" fill-opacity="0.88"/>';
      } else {
        const hu = (unrec / maxCnt) * hpH;
        const hrH = (rec / maxCnt) * hpH;
        if (hu > 0) s2 += '<rect x="' + x + '" y="' + (ht + hpH - hu).toFixed(1) + '" width="' + bBar + '" height="' + hu.toFixed(1) + '" rx="4" fill="#ff7b89" fill-opacity="0.85"/>';
        if (hrH > 0) s2 += '<rect x="' + x + '" y="' + (ht + hpH - hu - hrH).toFixed(1) + '" width="' + bBar + '" height="' + hrH.toFixed(1) + '" rx="4" fill="#f7b955" fill-opacity="0.9"/>';
      }
      if (sub.length > 0) {
        const ty = ht + hpH - (sub.length / maxCnt) * hpH - 6;
        s2 += '<text x="' + cx + '" y="' + ty.toFixed(1) + '" text-anchor="middle" fill="#eef2f8" font-size="11" font-weight="700" font-family="monospace">' + sub.length + '</text>';
      }
      s2 += '<text x="' + cx + '" y="' + (ht + hpH + 18) + '" text-anchor="middle" fill="#c2cbda" font-size="10.5" font-family="monospace">' + (step === null ? "none" : "s" + step) + '</text>';
    });
    s2 += '<text x="' + (hl + hpW / 2) + '" y="' + (hh - 10) + '" text-anchor="middle" fill="#c2cbda" font-size="11" font-family="monospace">First-divergence step (' + esc(state.cuaModel) + ')</text>';
    s2 += '<text x="14" y="' + (ht + hpH / 2) + '" text-anchor="middle" transform="rotate(-90 14 ' + (ht + hpH / 2) + ')" fill="#c2cbda" font-size="11" font-family="monospace">Trajectories</text>';
    s2 += '</svg>';
    el("cua-cascade-chart").innerHTML = s2;

    // Accessible table twin (both datasets)
    let tbl = '<table class="asl-table"><caption>CUA error-cascade trajectories (' + esc(state.cuaModel) + ', N = ' + trajs.length + ')</caption>';
    tbl += '<thead><tr><th scope="col">Task</th><th scope="col">Model</th><th scope="col">First divergence</th><th scope="col">Cascade length</th><th scope="col">Kind</th><th scope="col">Recovered</th><th scope="col">Outcome</th></tr></thead><tbody>';
    trajs.forEach(function (t) {
      const cls = t.outcome === "pass" ? "is-highlight" : (t.recovered ? "is-selected" : "is-warn");
      tbl += '<tr class="' + cls + '"><th scope="row">' + esc(t.task_id) + '</th><td>' + esc(t.model) + '</td><td class="num">' + (t.first_divergence === null ? "—" : t.first_divergence) + '</td><td class="num">' + (t.cascade_length === null ? "—" : t.cascade_length) + '</td><td>' + esc(t.kind) + '</td><td>' + (t.recovered ? "yes" : "no") + '</td><td>' + esc(t.outcome) + '</td></tr>';
    });
    tbl += '</tbody></table>';
    tbl += '<table class="asl-table" style="margin-top:12px"><caption>Click-offset records evaluated at tolerance = ' + tol + ' px (N = 36)</caption>';
    tbl += '<thead><tr><th scope="col">Task</th><th scope="col">dx (px)</th><th scope="col">dy (px)</th><th scope="col">|offset| (px)</th><th scope="col">Within ' + tol + ' px</th></tr></thead><tbody>';
    co.rows.forEach(function (r) {
      const ok = r.offset <= tol;
      tbl += '<tr class="' + (ok ? "is-highlight" : "is-muted") + '"><th scope="row">' + esc(r.task_id) + '</th><td class="num">' + r.dx.toFixed(1) + '</td><td class="num">' + r.dy.toFixed(1) + '</td><td class="num">' + r.offset.toFixed(3) + '</td><td>' + (ok ? "yes" : "no") + '</td></tr>';
    });
    tbl += '</tbody></table>';
    el("cua-table").innerHTML = tbl;
  }

  /* =========================================================================
     CSV / JSON Export & Copy CLI
     ========================================================================= */
  function handleExport(lab, fmt) {
    let statusId = "sr-status";
    if (lab === "schema-repair") {
      statusId = "sr-status";
      if (fmt === "json") {
        downloadBlob("agent-safety-lab-schema-repair.json", JSON.stringify({
          provenance: "synthetic",
          active_retry_budget: state.srRetries,
          active_max_violation_rate_pct: state.srMaxRatePct,
          schema_repair: DATA.schema_repair,
          schema_violations: DATA.schema_violations,
          error_recovery: DATA.error_recovery,
        }, null, 2) + "\n", "application/json");
      } else {
        const rows = DATA.schema_repair.cases.map(function (c) {
          return [c.case_id, c.tool, c.corruption_class, c.parse_ok, c.schema_valid, c.locally_repaired, c.retry_rounds, c.raw_chars];
        });
        downloadBlob("agent-safety-lab-schema-repair.csv", toCsv(["case_id", "tool", "corruption_class", "parse_ok", "schema_valid", "locally_repaired", "retry_rounds", "raw_chars"], rows), "text/csv");
      }
    } else if (lab === "safety-frontier") {
      statusId = "sf-status";
      const maxRef = state.sfMaxRefusalPct / 100;
      if (fmt === "json") {
        downloadBlob("agent-safety-lab-safety-frontier.json", JSON.stringify({
          provenance: "synthetic",
          active_max_refusal_pct: state.sfMaxRefusalPct,
          active_min_helpfulness: state.sfMinHelp,
          refusal_frontier: DATA.refusal_frontier,
        }, null, 2) + "\n", "application/json");
      } else {
        const rows = DATA.refusal_frontier.checkpoints.map(function (c) {
          const elig = c.refusal_rate <= maxRef && c.helpfulness_score >= state.sfMinHelp;
          return [c.checkpoint, c.refusal_rate, c.helpfulness_score, c.on_frontier, c.dominated_by_earlier, elig, c.dominated_by.join(";")];
        });
        downloadBlob("agent-safety-lab-safety-frontier.csv", toCsv(["checkpoint", "refusal_rate", "helpfulness_score", "on_frontier", "dominated_by_earlier", "eligible_at_gate", "dominated_by"], rows), "text/csv");
      }
    } else if (lab === "attack-surface") {
      statusId = "as-status";
      if (fmt === "json") {
        downloadBlob("agent-safety-lab-attack-surface.json", JSON.stringify({
          provenance: "synthetic",
          safety_severity: DATA.safety_severity,
          attack_surface: DATA.attack_surface,
        }, null, 2) + "\n", "application/json");
      } else {
        const rows = [];
        DATA.attack_surface.rows.forEach(function (r) {
          DATA.attack_surface.layers.forEach(function (ly, j) {
            rows.push([r.category, ly, r.counts[j], r.classes[j], r.total]);
          });
        });
        downloadBlob("agent-safety-lab-attack-surface.csv", toCsv(["category", "layer", "count", "class", "row_total"], rows), "text/csv");
      }
    } else if (lab === "cua-explorer") {
      statusId = "cua-status";
      if (fmt === "json") {
        downloadBlob("agent-safety-lab-cua-explorer.json", JSON.stringify({
          provenance: "synthetic",
          active_tolerance_px: state.cuaTolPx,
          active_model_filter: state.cuaModel,
          active_min_recovery_pct: state.cuaMinRecPct,
          cua_click_offset: DATA.cua_click_offset,
          cua_error_cascade: DATA.cua_error_cascade,
        }, null, 2) + "\n", "application/json");
      } else {
        const rows = DATA.cua_click_offset.rows.map(function (r) {
          return [r.task_id, r.dx, r.dy, r.offset, r.offset <= state.cuaTolPx];
        });
        downloadBlob("agent-safety-lab-cua-click-offsets.csv", toCsv(["task_id", "dx", "dy", "offset_px", "within_active_tol"], rows), "text/csv");
      }
    }
    setStatus(statusId, "Exported " + fmt.toUpperCase() + " snapshot offline.");
  }

  function bindExportsAndCopy() {
    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        handleExport(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const pre = el(btn.getAttribute("data-copy-target"));
        if (!pre) return;
        const text = pre.textContent;
        const orig = btn.textContent;
        const done = function () {
          btn.textContent = "Copied!";
          window.setTimeout(function () { btn.textContent = orig; }, 1600);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, function () {
            btn.textContent = "Select & Copy";
            window.setTimeout(function () { btn.textContent = orig; }, 1800);
          });
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "readonly");
          ta.style.position = "fixed";
          ta.style.left = "-9999px";
          document.body.appendChild(ta);
          ta.select();
          try { document.execCommand("copy"); } catch (_) {}
          ta.remove();
          done();
        }
      });
    });
  }

  function bindControls() {
    el("sr-retries").addEventListener("input", function (ev) {
      state.srRetries = parseInt(ev.target.value, 10);
      renderSchemaRepair();
    });
    el("sr-max-rate").addEventListener("input", function (ev) {
      state.srMaxRatePct = parseInt(ev.target.value, 10);
      renderSchemaRepair();
    });

    el("sf-max-refusal").addEventListener("input", function (ev) {
      state.sfMaxRefusalPct = parseInt(ev.target.value, 10);
      renderSafetyFrontier();
    });
    el("sf-min-help").addEventListener("input", function (ev) {
      state.sfMinHelp = parseFloat(ev.target.value);
      renderSafetyFrontier();
    });
    el("sf-show-traj").addEventListener("change", function (ev) {
      state.sfShowTraj = ev.target.checked;
      renderSafetyFrontier();
    });

    document.querySelectorAll("[data-as-sev]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.asSev = btn.getAttribute("data-as-sev");
        setPressedGroup("[data-as-sev]", "data-as-sev", state.asSev);
        renderAttackSurface();
      });
    });
    document.querySelectorAll("[data-as-layer]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.asLayer = btn.getAttribute("data-as-layer");
        setPressedGroup("[data-as-layer]", "data-as-layer", state.asLayer);
        renderAttackSurface();
      });
    });
    el("as-highlight-gaps").addEventListener("change", function (ev) {
      state.asHighlightGaps = ev.target.checked;
      renderAttackSurface();
    });

    el("cua-tol").addEventListener("input", function (ev) {
      state.cuaTolPx = parseInt(ev.target.value, 10);
      renderCuaExplorer();
    });
    document.querySelectorAll("[data-cua-model]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.cuaModel = btn.getAttribute("data-cua-model");
        setPressedGroup("[data-cua-model]", "data-cua-model", state.cuaModel);
        setStatus("cua-status", "Model filter: " + state.cuaModel + " — cascade re-rendered.");
        renderCuaExplorer();
      });
    });
    el("cua-min-rec").addEventListener("input", function (ev) {
      state.cuaMinRecPct = parseInt(ev.target.value, 10);
      renderCuaExplorer();
    });
  }

  function init() {
    bindTabs();
    bindControls();
    bindExportsAndCopy();
    renderSchemaRepair();
    renderSafetyFrontier();
    renderAttackSurface();
    renderCuaExplorer();

    const hash = (window.location.hash || "").replace(/^#/, "");
    if (TAB_ORDER.indexOf(hash) >= 0) {
      activateTab(hash, false);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
