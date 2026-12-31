/* ===========================================================================
   agent-trajectory-lab.js — Interactive zero-CDN inline-SVG workbenches for
   site/agent-trajectory-lab.html (PF-19 / W43-2).
   Strict textContent-only DOM/SVG construction: zero HTML injection sinks,
   zero inline event handlers, zero external network calls.
   =========================================================================== */
(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DATA = window.AGENT_TRAJECTORY_LAB_DATA;
  if (!DATA) {
    return;
  }

  var C = {
    bg: "#0e131c",
    grid: "#233046",
    line: "#31425e",
    fg: "#eef2f8",
    fg2: "#c2cbda",
    fg3: "#95a5bd",
    em: "#3ee0a8",
    cy: "#3ad6f2",
    am: "#f7b955",
    pu: "#b794ff",
    rd: "#ff7b89"
  };

  var state = {
    activeTab: "traj-timeline",
    tsbCap: 8,
    tsbFilter: "all",
    tsbSelectedId: "r05",
    tlFilter: "all",
    tlSelectedId: "t2",
    fnSelectedStage: "tool_selected",
    vdFilter: "all",
    vdSelectedKey: "beacon:v2",
    mdFilter: "all",
    mdSelectedDialog: "confirm-delete",
    kfFilter: "all",
    kfSelectedId: "f2",
    ifrSelectedFrame: "iframe:checkout",
    svMode: "scroll",
    svSelectedId: "r4",
    trSelectedId: "r2",
    pnFilter: "all",
    pnSelectedId: "r2",
    raMode: "named",
    raSelectedKind: "retry"
  };

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") {
          node.textContent = String(attrs[k]);
        } else if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children) {
      children.forEach(function (child) {
        if (child === null || child === undefined) {
          return;
        }
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      });
    }
    return node;
  }

  function s(tag, attrs, children) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") {
          node.textContent = String(attrs[k]);
        } else if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children) {
      children.forEach(function (child) {
        if (child === null || child === undefined) {
          return;
        }
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      });
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function makeSvg(id, w, h, titleText) {
    var titleId = id + "-title";
    return s("svg", {
      id: id,
      viewBox: "0 0 " + w + " " + h,
      role: "img",
      "aria-labelledby": titleId
    }, [s("title", { id: titleId, text: titleText })]);
  }

  function bindActivate(node, handler) {
    node.addEventListener("click", handler);
    node.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        handler();
      }
    });
  }

  function renderKpis(container, items) {
    clear(container);
    items.forEach(function (it) {
      var cls = "atl-kpi-val" + (it.tone ? " atl-kpi-val--" + it.tone : "");
      container.appendChild(el("div", { class: "atl-kpi" }, [
        el("span", { class: "atl-kpi-label", text: it.label }),
        el("span", { class: cls, text: it.value })
      ]));
    });
  }

  function setDetail(container, heading, parts) {
    clear(container);
    container.appendChild(el("strong", { text: heading + " " }));
    parts.forEach(function (part) {
      container.appendChild(typeof part === "string" ? document.createTextNode(part) : part);
    });
  }

  function makeTable(headers, rows, numCols) {
    var numSet = {};
    (numCols || []).forEach(function (idx) { numSet[idx] = true; });
    var thead = el("thead", null, [
      el("tr", null, headers.map(function (h) { return el("th", { text: h }); }))
    ]);
    var tbody = el("tbody", null, rows.map(function (row) {
      return el("tr", null, row.map(function (cell, ci) {
        if (cell && typeof cell === "object" && "text" in cell) {
          var tdAttrs = {};
          if (cell.cls) tdAttrs.class = cell.cls;
          else if (numSet[ci]) tdAttrs.class = "num";
          tdAttrs.text = cell.text;
          return el("td", tdAttrs);
        }
        return el("td", numSet[ci] ? { class: "num", text: cell } : { text: cell });
      }));
    }));
    return el("table", { class: "atl-table" }, [thead, tbody]);
  }

  function pct(num) {
    return (num * 100).toFixed(1) + "%";
  }

  /* W938: cap a visible SVG row label to max chars (ellipsis when cut) so a
     long id/kind cannot overflow the leftPad gutter; the full value stays
     in the aria-label. */
  function truncateLabel(text, max) {
    var str = String(text);
    return str.length <= max ? str : str.slice(0, max - 1) + "…";
  }

  function csvEscape(val) {
    var str = String(val === null || val === undefined ? "" : val);
    if (/[",\n\r]/.test(str)) {
      return '"' + str.replace(/"/g, '""') + '"';
    }
    return str;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function syncPressed(selector, attr, activeVal) {
    var nodes = document.querySelectorAll(selector);
    nodes.forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute(attr) === activeVal ? "true" : "false");
    });
  }

  /* ==================== TAB MANAGEMENT ==================== */
  var TAB_ORDER = ["traj-timeline", "funnel-drift", "focus-iframe", "edge-recovery"];

  function activateTab(tabId, focusTab) {
    if (TAB_ORDER.indexOf(tabId) === -1) {
      return;
    }
    state.activeTab = tabId;
    TAB_ORDER.forEach(function (id) {
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var selected = id === tabId;
      tab.setAttribute("aria-selected", selected ? "true" : "false");
      tab.setAttribute("tabindex", selected ? "0" : "-1");
      if (selected) {
        panel.removeAttribute("hidden");
        if (focusTab) {
          tab.focus();
        }
      } else {
        panel.setAttribute("hidden", "");
      }
    });
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + tabId);
    }
  }

  function initTabs() {
    TAB_ORDER.forEach(function (id, idx) {
      var tab = document.getElementById("tab-" + id);
      tab.addEventListener("click", function () { activateTab(id, false); });
      tab.addEventListener("keydown", function (ev) {
        var nextIdx = null;
        if (ev.key === "ArrowRight") nextIdx = (idx + 1) % TAB_ORDER.length;
        else if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
        else if (ev.key === "Home") nextIdx = 0;
        else if (ev.key === "End") nextIdx = TAB_ORDER.length - 1;
        if (nextIdx !== null) {
          ev.preventDefault();
          activateTab(TAB_ORDER[nextIdx], true);
        }
      });
    });
    var hash = (window.location.hash || "").replace(/^#/, "");
    if (TAB_ORDER.indexOf(hash) !== -1) {
      activateTab(hash, false);
    }
  }

  /* ==================== LAB 01: STEP-BUDGET & TIMELINE ==================== */
  function renderStepBudget() {
    var tsb = DATA.traj_step_budget;
    var cap = state.tsbCap;
    var runs = tsb.runs;

    var capLabel = document.getElementById("tsb-cap-val");
    capLabel.textContent = cap + " steps (" + (cap === 8 ? "default cap" : "simulated") + ")";

    var filtered = runs.filter(function (r) {
      if (state.tsbFilter === "exhausted") return r.exhausted;
      if (state.tsbFilter === "redundant") return r.redundant_navigations > 0;
      if (state.tsbFilter === "clean") return r.completed && r.redundant_navigations === 0;
      return true;
    });

    var passCap = runs.filter(function (r) { return r.completed && r.steps_used <= cap; }).length;
    var truncCap = runs.filter(function (r) { return r.steps_used > cap || (!r.completed && r.steps_used <= cap); }).length;
    var stepsCapped = runs.reduce(function (acc, r) { return acc + Math.min(r.steps_used, cap); }, 0);
    var savedSteps = tsb.census.steps_total - stepsCapped;

    renderKpis(document.getElementById("tsb-kpis"), [
      { label: "Pass <= Cap", value: passCap + " / " + runs.length, tone: passCap >= 5 ? "em" : "am" },
      { label: "Trunc / Fail", value: String(truncCap), tone: truncCap > 0 ? "rd" : "em" },
      { label: "Steps Kept", value: stepsCapped + " / " + tsb.census.steps_total, tone: "cy" },
      { label: "Steps Saved", value: String(savedSteps), tone: savedSteps > 0 ? "am" : "em" }
    ]);

    var wrap = document.getElementById("tsb-chart");
    clear(wrap);
    var W = 540;
    var rowH = 30;
    var topPad = 24;
    var leftPad = 128;
    var rightPad = 58;
    var plotW = W - leftPad - rightPad;
    var maxSteps = 12;
    var H = topPad + Math.max(filtered.length, 1) * rowH + 28;
    var svg = makeSvg("svg-tsb-bars", W, H, "Horizontal bar chart of agent trajectory steps used versus simulated max-step cap");

    [0, 3, 6, 9, 12].forEach(function (tick) {
      var tx = leftPad + (tick / maxSteps) * plotW;
      svg.appendChild(s("line", { x1: tx, y1: topPad - 6, x2: tx, y2: H - 22, stroke: C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: tx, y: H - 6, "text-anchor": "middle", fill: C.fg3, "font-size": 10, "font-family": "monospace", text: String(tick) }));
    });

    filtered.forEach(function (r, i) {
      var y = topPad + i * rowH;
      var barW = (r.steps_used / maxSteps) * plotW;
      var budgetW = (r.step_budget / maxSteps) * plotW;
      var cutByCap = r.steps_used > cap;
      var color = (r.exhausted || cutByCap) ? C.rd : (r.redundant_navigations > 0 ? C.am : C.em);
      var selected = r.run_id === state.tsbSelectedId;

      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-label": r.run_id + " " + r.task_id + ": " + r.steps_used + " steps used of " + r.step_budget + " budget"
      });
      g.appendChild(s("text", {
        x: leftPad - 8,
        y: y + 15,
        "text-anchor": "end",
        fill: selected ? C.fg : C.fg2,
        "font-size": 10.5,
        "font-family": "monospace",
        text: r.run_id + " " + r.task_id
      }));
      // Budget outline track
      g.appendChild(s("rect", {
        x: leftPad,
        y: y + 4,
        width: budgetW,
        height: 16,
        rx: 3,
        fill: "rgba(49, 66, 94, 0.25)",
        stroke: C.line,
        "stroke-width": 1
      }));
      // Used bar
      g.appendChild(s("rect", {
        x: leftPad,
        y: y + 4,
        width: barW,
        height: 16,
        rx: 3,
        fill: color,
        "fill-opacity": selected ? 0.96 : 0.78,
        stroke: selected ? C.fg : "none",
        "stroke-width": selected ? 1.5 : 0
      }));
      g.appendChild(s("text", {
        x: leftPad + Math.max(barW, budgetW) + 6,
        y: y + 15,
        fill: C.fg2,
        "font-size": 10,
        "font-family": "monospace",
        text: r.steps_used + "/" + r.step_budget + (cutByCap ? " !" : "")
      }));
      bindActivate(g, function () {
        state.tsbSelectedId = r.run_id;
        renderStepBudget();
      });
      svg.appendChild(g);
    });

    // Active cap reference line
    var capX = leftPad + (cap / maxSteps) * plotW;
    svg.appendChild(s("line", {
      x1: capX,
      y1: topPad - 10,
      x2: capX,
      y2: H - 22,
      stroke: C.cy,
      "stroke-width": 2,
      "stroke-dasharray": "4,3"
    }));
    svg.appendChild(s("text", {
      x: capX,
      y: 11,
      "text-anchor": "middle",
      fill: C.cy,
      "font-size": 10,
      "font-weight": "700",
      "font-family": "monospace",
      text: "cap=" + cap
    }));

    wrap.appendChild(svg);

    var sel = runs.find(function (r) { return r.run_id === state.tsbSelectedId; }) || filtered[0] || runs[0];
    var capStatus = sel.steps_used > cap ? "TRUNCATED by cap=" + cap : (sel.exhausted ? "EXHAUSTED baseline budget" : "COMPLETED");
    setDetail(
      document.getElementById("tsb-detail"),
      sel.run_id + " (" + sel.task_id + "):",
      [
        sel.steps_used + " steps used / " + sel.step_budget + " budget (util " + pct(sel.utilization) + ") · ",
        "status: " + capStatus + " · ",
        "redundant loops: " + sel.redundant_navigations +
          (sel.repeated_urls.length ? " (" + sel.repeated_urls.join(", ") + ")" : " (none)")
      ]
    );
  }

  function renderTimeline() {
    var tl = DATA.agent_trajectory_timeline;
    var steps = tl.steps;
    var filtered = steps.filter(function (st) {
      if (state.tlFilter === "tool_call") return st.kind === "tool_call";
      if (state.tlFilter === "error") return st.kind === "error";
      if (state.tlFilter === "meta") return st.kind !== "tool_call" && st.kind !== "error";
      return true;
    });

    renderKpis(document.getElementById("tl-kpis"), [
      { label: "Total Duration", value: tl.total_duration_ms + " ms", tone: "cy" },
      { label: "Max Step", value: tl.max_duration_ms + " ms", tone: "am" },
      { label: "Errors", value: String(tl.n_errors), tone: "rd" }
    ]);

    var wrap = document.getElementById("tl-chart");
    clear(wrap);
    var W = 540;
    var rowH = 34;
    var topPad = 24;
    var leftPad = 112;
    var rightPad = 70;
    var plotW = W - leftPad - rightPad;
    var H = topPad + Math.max(filtered.length, 1) * rowH + 28;
    var svg = makeSvg("svg-tl-waterfall", W, H, "Waterfall timeline chart of " + filtered.length + " sequential agent trajectory step" + (filtered.length === 1 ? "" : "s"));

    var starts = {};
    var cursor = 0;
    steps.forEach(function (st) {
      starts[st.id] = cursor;
      cursor += st.duration_ms;
    });
    var total = tl.total_duration_ms || 1;

    [0, 720, 1440, 2160, 2880].forEach(function (tick) {
      var tx = leftPad + (tick / total) * plotW;
      svg.appendChild(s("line", { x1: tx, y1: topPad - 6, x2: tx, y2: H - 22, stroke: C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: tx, y: H - 6, "text-anchor": "middle", fill: C.fg3, "font-size": 9.5, "font-family": "monospace", text: tick + "ms" }));
    });

    var kindColor = {
      thought: C.pu,
      tool_call: C.cy,
      observation: C.em,
      error: C.rd,
      final: C.em
    };

    filtered.forEach(function (st, i) {
      var y = topPad + i * rowH;
      var x = leftPad + (starts[st.id] / total) * plotW;
      var bw = Math.max(st.duration_ms === 0 ? 4 : 6, (st.duration_ms / total) * plotW);
      var col = kindColor[st.kind] || C.fg3;
      var selected = st.id === state.tlSelectedId;

      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-pressed": selected,
        "aria-label": "Step " + (i + 1) + " of " + filtered.length + ": " + st.id + " " + st.kind
          + ", starts " + starts[st.id] + " ms, ends " + (starts[st.id] + st.duration_ms) + " ms"
          + ", duration " + st.duration_ms + " milliseconds (" + st.width_pct + "% of timeline)"
          + (st.tokens !== undefined ? ", " + st.tokens + " tokens" : "")
          + (selected ? ", selected" : "")
      });
      g.appendChild(s("text", {
        x: leftPad - 8,
        y: y + 17,
        "text-anchor": "end",
        fill: selected ? C.fg : C.fg2,
        "font-size": 10.5,
        "font-family": "monospace",
        text: truncateLabel(st.id + " " + st.kind, 16)
      }));
      g.appendChild(s("rect", {
        x: x,
        y: y + 5,
        width: bw,
        height: 18,
        rx: 3,
        fill: col,
        "fill-opacity": selected ? 0.96 : 0.78,
        stroke: selected ? C.fg : "none",
        "stroke-width": selected ? 1.5 : 0
      }));
      g.appendChild(s("text", {
        x: bw >= 48 ? x + bw - 6 : Math.min(x + bw + 6, W - rightPad + 4),
        y: y + 17,
        "text-anchor": bw >= 48 ? "end" : "start",
        fill: bw >= 48 ? C.bg : C.fg2,
        "font-size": 10,
        "font-family": "monospace",
        text: st.duration_ms + "ms"
      }));
      bindActivate(g, function () {
        state.tlSelectedId = st.id;
        renderTimeline();
      });
      svg.appendChild(g);
    });

    svg.appendChild(s("text", {
      x: leftPad,
      y: 12,
      fill: C.fg3,
      "font-size": 10,
      "font-family": "monospace",
      text: "Title: " + tl.title
    }));
    wrap.appendChild(svg);

    var sel = steps.find(function (st) { return st.id === state.tlSelectedId; }) || filtered[0] || steps[0];
    setDetail(
      document.getElementById("tl-detail"),
      sel.id + " (" + sel.kind + "):",
      [
        "start " + starts[sel.id] + " ms -> end " + (starts[sel.id] + sel.duration_ms) + " ms · ",
        "width_pct " + sel.width_pct + "% · ",
        "tokens: " + (sel.tokens !== undefined ? sel.tokens : "n/a") + " · ",
        "raw title: " + tl.title
      ]
    );
  }

  function renderLab1Table() {
    var box = document.getElementById("tsb-table");
    clear(box);
    box.appendChild(makeTable(
      ["Run ID", "Task", "Steps Used", "Budget", "Util %", "Redundant", "Baseline Status", "Under Cap=" + state.tsbCap],
      DATA.traj_step_budget.runs.map(function (r) {
        var underCap = r.completed && r.steps_used <= state.tsbCap;
        return [
          r.run_id,
          r.task_id,
          String(r.steps_used),
          String(r.step_budget),
          pct(r.utilization),
          String(r.redundant_navigations),
          { text: r.exhausted ? "EXHAUSTED" : "COMPLETED", cls: r.exhausted ? "atl-pill-fail" : "atl-pill-pass" },
          { text: underCap ? "PASS" : "TRUNC/FAIL", cls: underCap ? "atl-pill-pass" : "atl-pill-fail" }
        ];
      }),
      [2, 3, 4, 5]
    ));
    box.appendChild(makeTable(
      ["Step ID", "Kind", "Duration (ms)", "Width %", "Tokens"],
      DATA.agent_trajectory_timeline.steps.map(function (st) {
        return [
          st.id,
          st.kind,
          String(st.duration_ms),
          st.width_pct.toFixed(1) + "%",
          st.tokens !== undefined ? String(st.tokens) : "n/a"
        ];
      }),
      [2, 3, 4]
    ));
  }

  /* ==================== LAB 02: FUNNEL & VIOLATION DRIFT ==================== */
  function renderFunnel() {
    var fn = DATA.tool_call_funnel;
    renderKpis(document.getElementById("fn-kpis"), [
      { label: "Head Sessions", value: String(fn.head), tone: "cy" },
      { label: "Completed", value: String(fn.tail), tone: "am" },
      { label: "Completion %", value: fn.completion_pct.toFixed(1) + "%", tone: "rd" }
    ]);

    var wrap = document.getElementById("fn-chart");
    clear(wrap);
    var W = 540;
    var rowH = 38;
    var topPad = 14;
    var leftPad = 122;
    var rightPad = 94;
    var plotW = W - leftPad - rightPad;
    var H = topPad + fn.stages.length * rowH + 16;
    var svg = makeSvg("svg-fn-bars", W, H, "Horizontal funnel chart of agent tool-call stage survival from 1000 sessions to 119 completions");

    fn.stages.forEach(function (st, i) {
      var y = topPad + i * rowH;
      var bw = Math.max(4, (st.count / fn.head) * plotW);
      var cx = leftPad + (plotW - bw) / 2;
      var isSteep = st.drop_pct >= 40;
      var selected = st.name === state.fnSelectedStage;

      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-label": st.name + ": " + st.count + " sessions (" + st.share_pct + "%), drop " + st.drop_pct + "%"
      });
      g.appendChild(s("text", {
        x: leftPad - 8,
        y: y + 19,
        "text-anchor": "end",
        fill: selected ? C.fg : C.fg2,
        "font-size": 10.5,
        "font-family": "monospace",
        text: st.name
      }));
      g.appendChild(s("rect", {
        x: cx,
        y: y + 4,
        width: bw,
        height: 24,
        rx: 4,
        fill: isSteep ? C.rd : C.cy,
        "fill-opacity": selected ? 0.96 : 0.78,
        stroke: selected ? C.fg : "none",
        "stroke-width": selected ? 1.5 : 0
      }));
      if (bw > 44) {
        g.appendChild(s("text", {
          x: leftPad + plotW / 2,
          y: y + 20,
          "text-anchor": "middle",
          fill: "#07090e",
          "font-size": 10.5,
          "font-weight": "700",
          "font-family": "monospace",
          text: String(st.count)
        }));
      }
      g.appendChild(s("text", {
        x: leftPad + plotW + 8,
        y: y + 19,
        fill: isSteep ? C.rd : C.fg2,
        "font-size": 10,
        "font-family": "monospace",
        text: st.share_pct.toFixed(1) + "%" + (st.drop_pct > 0 ? " (-" + st.drop_pct.toFixed(1) + "%)" : "")
      }));
      bindActivate(g, function () {
        state.fnSelectedStage = st.name;
        renderFunnel();
      });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);

    var sel = fn.stages.find(function (st) { return st.name === state.fnSelectedStage; }) || fn.stages[0];
    setDetail(
      document.getElementById("fn-detail"),
      sel.name + ":",
      [
        sel.count + " / " + fn.head + " sessions (" + sel.share_pct.toFixed(1) + "% cumulative retention) · ",
        "dropped from previous stage: " + sel.drop_from_prev + " (" + sel.drop_pct.toFixed(1) + "% step loss)."
      ]
    );
  }

  function renderViolationDrift() {
    var vd = DATA.tool_call_violation_drift;
    var fams = vd.families.filter(function (f) {
      if (state.vdFilter === "all") return true;
      return vd.per_family[f].state === state.vdFilter;
    });

    renderKpis(document.getElementById("vd-kpis"), [
      { label: "Violation Rate", value: pct(vd.overall.rate), tone: "rd" },
      { label: "Violations", value: vd.overall.violations + " / " + vd.overall.calls, tone: "am" },
      { label: "Worst Family", value: vd.worst_family + " " + pct(vd.worst_rate), tone: "rd" }
    ]);

    var wrap = document.getElementById("vd-matrix-chart");
    clear(wrap);
    var W = 540;
    var rowH = 38;
    var topPad = 26;
    var leftPad = 94;
    var colW = 140;
    var H = topPad + Math.max(fams.length, 1) * rowH + 14;
    var svg = makeSvg("svg-vd-matrix", W, H, "Heatmap matrix of tool-call argument violation rates across five families and versions v1 and v2");

    ["v1", "v2", "delta"].forEach(function (lbl, ci) {
      svg.appendChild(s("text", {
        x: leftPad + ci * colW + colW / 2 - 4,
        y: 16,
        "text-anchor": "middle",
        fill: C.fg2,
        "font-size": 11,
        "font-weight": "700",
        "font-family": "monospace",
        text: lbl === "delta" ? "Δ (v2 - v1)" : lbl
      }));
    });

    fams.forEach(function (fam, ri) {
      var info = vd.per_family[fam];
      var y = topPad + ri * rowH;
      svg.appendChild(s("text", {
        x: leftPad - 10,
        y: y + 22,
        "text-anchor": "end",
        fill: C.fg,
        "font-size": 11,
        "font-family": "monospace",
        text: fam
      }));
      ["v1", "v2"].forEach(function (ver, ci) {
        var st = info.stats[ver];
        var x = leftPad + ci * colW;
        var key = fam + ":" + ver;
        var selected = key === state.vdSelectedKey;
        var fill = !st ? "#1a2230" : (st.rate === 0 ? "rgba(62,224,168,0.28)" : (st.rate >= 0.5 ? "rgba(255,123,137,0.38)" : "rgba(247,185,85,0.28)"));
        var txtCol = !st ? C.fg3 : (st.rate === 0 ? C.em : (st.rate >= 0.5 ? C.rd : C.am));

        var g = s("g", {
          class: "atl-svg-btn",
          role: "button",
          tabindex: "0",
          "aria-label": fam + " " + ver + (st ? ": " + pct(st.rate) + " violation rate" : ": n/a")
        });
        g.appendChild(s("rect", {
          x: x,
          y: y + 3,
          width: colW - 8,
          height: 30,
          rx: 5,
          fill: fill,
          stroke: selected ? C.fg : C.line,
          "stroke-width": selected ? 1.8 : 1
        }));
        g.appendChild(s("text", {
          x: x + (colW - 8) / 2,
          y: y + 22,
          "text-anchor": "middle",
          fill: txtCol,
          "font-size": 10.5,
          "font-weight": "700",
          "font-family": "monospace",
          text: st ? (pct(st.rate) + " (" + st.violations + "/" + st.calls + ")") : "n/a"
        }));
        bindActivate(g, function () {
          state.vdSelectedKey = key;
          renderViolationDrift();
        });
        svg.appendChild(g);
      });

      var dCol = info.state === "worsened" ? C.rd : (info.state === "improved" ? C.em : (info.state === "n/a" ? C.fg3 : C.fg2));
      var dTxt = info.delta === null ? "n/a" : ((info.delta > 0 ? "+" : "") + (info.delta * 100).toFixed(1) + " pp (" + info.state + ")");
      svg.appendChild(s("text", {
        x: leftPad + 2 * colW + colW / 2 - 4,
        y: y + 22,
        "text-anchor": "middle",
        fill: dCol,
        "font-size": 10,
        "font-weight": "700",
        "font-family": "monospace",
        text: dTxt
      }));
    });
    wrap.appendChild(svg);

    var parts = state.vdSelectedKey.split(":");
    var sFam = parts[0];
    var sVer = parts[1];
    var sInfo = vd.per_family[sFam] || vd.per_family.beacon;
    var sStat = sInfo.stats[sVer];
    setDetail(
      document.getElementById("vd-detail"),
      sFam + " / " + sVer + ":",
      [
        sStat ? (sStat.violations + " violations / " + sStat.calls + " calls (" + pct(sStat.rate) + ")") : "no observations recorded",
        " · family trend: " + sInfo.state +
          (sInfo.delta !== null ? " (" + (sInfo.delta > 0 ? "+" : "") + (sInfo.delta * 100).toFixed(1) + " pp)" : "") + "."
      ]
    );

    // Violation-kind grouped bars
    var kw = document.getElementById("vd-kinds-chart");
    clear(kw);
    var kSvg = makeSvg("svg-vd-kinds", 660, 152, "Grouped bar chart of violation kinds in v1 versus v2");
    var kinds = Object.keys(vd.kind_census.v1);
    var maxV = 3;
    var baseY = 120;
    var plotH = 88;
    var kLeft = 72;
    var groupW = 180;
    [0, 1, 2, 3].forEach(function (t) {
      var ty = baseY - (t / maxV) * plotH;
      kSvg.appendChild(s("line", { x1: kLeft, y1: ty, x2: 632, y2: ty, stroke: C.grid, "stroke-width": 1 }));
      kSvg.appendChild(s("text", { x: kLeft - 10, y: ty + 4, "text-anchor": "end", fill: C.fg3, "font-size": 10, "font-family": "monospace", text: String(t) }));
    });
    kinds.forEach(function (k, idx) {
      var gx = kLeft + 36 + idx * groupW;
      var v1 = vd.kind_census.v1[k] || 0;
      var v2 = vd.kind_census.v2[k] || 0;
      [{ val: v1, col: C.am, dx: 0, ver: "v1" }, { val: v2, col: C.cy, dx: 44, ver: "v2" }].forEach(function (b) {
        var bh = (b.val / maxV) * plotH;
        kSvg.appendChild(s("rect", { x: gx + b.dx, y: baseY - bh, width: 34, height: bh, rx: 3, fill: b.col, "fill-opacity": 0.85 }));
        kSvg.appendChild(s("text", { x: gx + b.dx + 17, y: baseY - bh - 5, "text-anchor": "middle", fill: C.fg, "font-size": 10.5, "font-family": "monospace", text: b.ver + ": " + b.val }));
      });
      kSvg.appendChild(s("text", { x: gx + 39, y: baseY + 18, "text-anchor": "middle", fill: C.fg2, "font-size": 11, "font-family": "monospace", text: k }));
    });
    kw.appendChild(kSvg);
  }

  function renderLab2Table() {
    var box = document.getElementById("fd-table");
    clear(box);
    box.appendChild(makeTable(
      ["Funnel Stage", "Count", "Share %", "Dropped", "Step Drop %"],
      DATA.tool_call_funnel.stages.map(function (st) {
        return [st.name, String(st.count), st.share_pct.toFixed(1) + "%", String(st.drop_from_prev), st.drop_pct.toFixed(1) + "%"];
      }),
      [1, 2, 3, 4]
    ));
    var vd = DATA.tool_call_violation_drift;
    box.appendChild(makeTable(
      ["Family", "v1 Rate", "v2 Rate", "Delta", "Trend"],
      vd.families.map(function (f) {
        var inf = vd.per_family[f];
        var v1 = inf.stats.v1 ? pct(inf.stats.v1.rate) + " (" + inf.stats.v1.violations + "/" + inf.stats.v1.calls + ")" : "n/a";
        var v2 = inf.stats.v2 ? pct(inf.stats.v2.rate) + " (" + inf.stats.v2.violations + "/" + inf.stats.v2.calls + ")" : "n/a";
        var cls = inf.state === "worsened" ? "atl-pill-fail" : (inf.state === "improved" ? "atl-pill-pass" : "atl-pill-info");
        return [f, v1, v2, inf.delta === null ? "n/a" : ((inf.delta > 0 ? "+" : "") + (inf.delta * 100).toFixed(1) + " pp"), { text: inf.state.toUpperCase(), cls: cls }];
      }),
      [1, 2, 3]
    ));
  }

  /* ==================== LAB 03: FOCUS-TRAP, KEYS & IFRAME ==================== */
  function renderModals() {
    var md = DATA.modal_dismissal_focus_trap;
    var dialogs = md.dialogs.filter(function (d) {
      return state.mdFilter === "all" || d === state.mdFilter;
    });

    var wrap = document.getElementById("md-chart");
    clear(wrap);
    var W = 360;
    var H = 200;
    var baseY = 160;
    var plotH = 122;
    var leftPad = 36;
    var groupW = (W - leftPad - 12) / Math.max(dialogs.length, 1);
    var svg = makeSvg("svg-md-bars", W, H, "Grouped bar chart of modal dismissal, focus-trap, and orphan rates by dialog");

    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (t) {
      var ty = baseY - t * plotH;
      svg.appendChild(s("line", { x1: leftPad, y1: ty, x2: W - 10, y2: ty, stroke: C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: leftPad - 6, y: ty + 3, "text-anchor": "end", fill: C.fg3, "font-size": 9, "font-family": "monospace", text: Math.round(t * 100) + "%" }));
    });
    // 75% dismissal target line
    var y75 = baseY - 0.75 * plotH;
    svg.appendChild(s("line", { x1: leftPad, y1: y75, x2: W - 10, y2: y75, stroke: C.em, "stroke-dasharray": "4,3", "stroke-width": 1.2 }));

    dialogs.forEach(function (dlg, idx) {
      var st = md.per_dialog[dlg];
      var gx = leftPad + idx * groupW + groupW / 2;
      var bw = Math.min(20, groupW * 0.24);
      var selected = dlg === state.mdSelectedDialog;
      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-label": dlg + ": dismissal " + pct(st.dismissal_rate) + ", trap " + pct(st.trap_rate) + ", orphan " + pct(st.orphan_rate)
      });
      [
        { v: st.dismissal_rate, c: C.em, dx: -bw * 1.55 },
        { v: st.trap_rate, c: C.rd, dx: -bw * 0.5 },
        { v: st.orphan_rate, c: C.am, dx: bw * 0.55 }
      ].forEach(function (b) {
        var bh = Math.max(2, b.v * plotH);
        g.appendChild(s("rect", {
          x: gx + b.dx,
          y: baseY - bh,
          width: bw,
          height: bh,
          rx: 2,
          fill: b.c,
          stroke: selected ? C.fg : "none",
          "stroke-width": selected ? 1.2 : 0
        }));
      });
      g.appendChild(s("text", { x: gx, y: baseY + 15, "text-anchor": "middle", fill: selected ? C.fg : C.fg2, "font-size": 9.5, "font-family": "monospace", text: dlg.replace("-", "-\n").split("\n")[0].slice(0, 11) }));
      bindActivate(g, function () {
        state.mdSelectedDialog = dlg;
        renderModals();
      });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);

    var selDlg = md.per_dialog[state.mdSelectedDialog] ? state.mdSelectedDialog : dialogs[0];
    var sd = md.per_dialog[selDlg];
    setDetail(
      document.getElementById("md-detail"),
      selDlg + " (" + sd.sessions + " sessions):",
      ["dismissal " + pct(sd.dismissal_rate) + " · trap " + pct(sd.trap_rate) + " · orphan " + pct(sd.orphan_rate) + "."]
    );
  }

  function renderKeyboardFocus() {
    var kf = DATA.keyboard_focus_order;
    var recs = kf.records.filter(function (r) {
      return state.kfFilter === "all" || r.page_id === state.kfFilter;
    });

    var wrap = document.getElementById("kf-chart");
    clear(wrap);
    var W = 360;
    var H = 200;
    var baseY = 160;
    var plotH = 122;
    var leftPad = 36;
    var groupW = (W - leftPad - 12) / Math.max(recs.length, 1);
    var maxC = 5;
    var svg = makeSvg("svg-kf-bars", W, H, "Grouped bar chart of keyboard focus matches, skips, and extras per record");

    [0, 1, 2, 3, 4, 5].forEach(function (t) {
      var ty = baseY - (t / maxC) * plotH;
      svg.appendChild(s("line", { x1: leftPad, y1: ty, x2: W - 10, y2: ty, stroke: C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: leftPad - 6, y: ty + 3, "text-anchor": "end", fill: C.fg3, "font-size": 9, "font-family": "monospace", text: String(t) }));
    });

    recs.forEach(function (r, idx) {
      var gx = leftPad + idx * groupW + groupW / 2;
      var bw = Math.min(20, groupW * 0.24);
      var selected = r.record_id === state.kfSelectedId;
      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-label": r.record_id + " " + r.page_id + ": " + r.matches + " matches, " + r.skips + " skips, " + r.extras + " extras"
      });
      [
        { v: r.matches, c: C.em, dx: -bw * 1.55 },
        { v: r.skips, c: C.rd, dx: -bw * 0.5 },
        { v: r.extras, c: C.am, dx: bw * 0.55 }
      ].forEach(function (b) {
        var bh = b.v === 0 ? 2 : (b.v / maxC) * plotH;
        g.appendChild(s("rect", {
          x: gx + b.dx,
          y: baseY - bh,
          width: bw,
          height: bh,
          rx: 2,
          fill: b.c,
          "fill-opacity": b.v === 0 ? 0.25 : 0.9,
          stroke: selected ? C.fg : "none",
          "stroke-width": selected ? 1.2 : 0
        }));
      });
      g.appendChild(s("text", { x: gx, y: baseY + 15, "text-anchor": "middle", fill: selected ? C.fg : C.fg2, "font-size": 10, "font-family": "monospace", text: r.record_id + " (" + r.page_id.slice(0, 5) + ")" }));
      bindActivate(g, function () {
        state.kfSelectedId = r.record_id;
        renderKeyboardFocus();
      });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);

    var sr = kf.records.find(function (r) { return r.record_id === state.kfSelectedId; }) || recs[0];
    setDetail(
      document.getElementById("kf-detail"),
      sr.record_id + " (" + sr.page_id + "):",
      [sr.matches + "/" + sr.expected_controls + " matched · skips: " + sr.skips + " (" + pct(sr.skip_rate) + ") · extras: " + sr.extras + " · " + (sr.within_budget ? "WITHIN BUDGET" : "FAIL") + "."]
    );
  }

  function renderIframeAudit() {
    var ifr = DATA.iframe_boundary_audit;
    renderKpis(document.getElementById("ifr-kpis"), [
      { label: "Inside %", value: pct(ifr.overall.inside_rate), tone: "em" },
      { label: "Mean Drift", value: ifr.overall.mean_drift.toFixed(1) + " px", tone: "am" },
      { label: "Missed %", value: pct(ifr.overall.missed_rate), tone: "rd" }
    ]);

    var wrap = document.getElementById("ifr-chart");
    clear(wrap);
    var W = 360;
    var H = 190;
    var baseY = 152;
    var plotH = 114;
    var leftPad = 36;
    var groupW = (W - leftPad - 12) / ifr.frames.length;
    var svg = makeSvg("svg-ifr-bars", W, H, "Grouped bar chart of iframe inside-transform rate and missed-action rate versus 25 percent budget");

    [0, 0.25, 0.5, 0.75, 1.0].forEach(function (t) {
      var ty = baseY - t * plotH;
      svg.appendChild(s("line", { x1: leftPad, y1: ty, x2: W - 10, y2: ty, stroke: C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: leftPad - 6, y: ty + 3, "text-anchor": "end", fill: C.fg3, "font-size": 9, "font-family": "monospace", text: Math.round(t * 100) + "%" }));
    });
    // 25% miss budget line
    var y25 = baseY - 0.25 * plotH;
    svg.appendChild(s("line", { x1: leftPad, y1: y25, x2: W - 10, y2: y25, stroke: C.rd, "stroke-dasharray": "4,3", "stroke-width": 1.3 }));

    ifr.frames.forEach(function (fr, idx) {
      var pf = ifr.per_frame[fr];
      var gx = leftPad + idx * groupW + groupW / 2;
      var bw = 30;
      var selected = fr === state.ifrSelectedFrame;
      var g = s("g", {
        class: "atl-svg-btn",
        role: "button",
        tabindex: "0",
        "aria-label": fr + ": inside " + pct(pf.inside_rate) + ", missed " + pct(pf.missed_rate) + ", drift " + pf.mean_drift + " px"
      });
      [
        { v: pf.inside_rate, c: C.em, dx: -bw - 4 },
        { v: pf.missed_rate, c: C.rd, dx: 4 }
      ].forEach(function (b) {
        var bh = b.v * plotH;
        g.appendChild(s("rect", {
          x: gx + b.dx,
          y: baseY - bh,
          width: bw,
          height: bh,
          rx: 3,
          fill: b.c,
          stroke: selected ? C.fg : "none",
          "stroke-width": selected ? 1.5 : 0
        }));
        g.appendChild(s("text", { x: gx + b.dx + bw / 2, y: baseY - bh - 4, "text-anchor": "middle", fill: C.fg, "font-size": 9.5, "font-family": "monospace", text: Math.round(b.v * 100) + "%" }));
      });
      g.appendChild(s("text", { x: gx, y: baseY + 16, "text-anchor": "middle", fill: selected ? C.fg : C.fg2, "font-size": 10, "font-family": "monospace", text: fr }));
      bindActivate(g, function () {
        state.ifrSelectedFrame = fr;
        renderIframeAudit();
      });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);

    var sf = ifr.per_frame[state.ifrSelectedFrame];
    setDetail(
      document.getElementById("ifr-detail"),
      state.ifrSelectedFrame + ":",
      [
        pfText(sf)
      ]
    );
  }

  function pfText(pf) {
    return pf.inside_transforms + "/" + pf.transforms + " inside (" + pct(pf.inside_rate) + ") · mean drift " +
      pf.mean_drift.toFixed(1) + " px · misses " + pf.misses + "/" + pf.attempts + " (" + pct(pf.missed_rate) + " > 25% FAIL).";
  }

  function renderLab3Table() {
    var box = document.getElementById("fi-table");
    clear(box);
    box.appendChild(makeTable(
      ["Session", "Dialog", "Focus Events", "Dismissed", "Trapped", "Orphaned"],
      DATA.modal_dismissal_focus_trap.sessions.map(function (se) {
        return [
          se.session_id,
          se.dialog,
          String(se.focus_events),
          { text: se.dismissed ? "YES" : "NO", cls: se.dismissed ? "atl-pill-pass" : "atl-pill-fail" },
          { text: se.trapped ? "TRAP" : "OK", cls: se.trapped ? "atl-pill-fail" : "atl-pill-pass" },
          { text: se.orphaned ? "ORPHAN" : "OK", cls: se.orphaned ? "atl-pill-warn" : "atl-pill-pass" }
        ];
      }),
      [2]
    ));
    box.appendChild(makeTable(
      ["Record", "Page", "Expected", "Matches", "Skips", "Skip %", "Extras", "Budget"],
      DATA.keyboard_focus_order.records.map(function (r) {
        return [
          r.record_id, r.page_id, String(r.expected_controls), String(r.matches), String(r.skips),
          pct(r.skip_rate), String(r.extras), { text: r.within_budget ? "PASS" : "FAIL", cls: r.within_budget ? "atl-pill-pass" : "atl-pill-fail" }
        ];
      }),
      [2, 3, 4, 5, 6]
    ));
    box.appendChild(makeTable(
      ["Frame", "Transforms", "Inside %", "Mean Drift (px)", "Attempts", "Misses", "Missed %"],
      DATA.iframe_boundary_audit.frames.map(function (fr) {
        var pf = DATA.iframe_boundary_audit.per_frame[fr];
        return [fr, String(pf.transforms), pct(pf.inside_rate), pf.mean_drift.toFixed(1), String(pf.attempts), String(pf.misses), pct(pf.missed_rate)];
      }),
      [1, 2, 3, 4, 5, 6]
    ));
  }

  /* ==================== LAB 04: SCROLL, RACE, PASTE & RECOVERY ==================== */
  function renderScrollOrVirtual() {
    var wrap = document.getElementById("sv-chart");
    clear(wrap);
    if (state.svMode === "scroll") {
      var sv = DATA.scroll_visibility_budget;
      renderKpis(document.getElementById("sv-kpis"), [
        { label: "Mean Overshoot", value: sv.overall.mean_overshoot_px.toFixed(1) + " px", tone: "am" },
        { label: "Offscreen %", value: pct(sv.overall.offscreen_rate), tone: "rd" },
        { label: "Mobile Overshoot", value: sv.per_size.mobile.mean_overshoot_px.toFixed(1) + " px", tone: "rd" }
      ]);
      var W = 520, H = 200, baseY = 160, plotH = 122, leftPad = 48;
      var maxPx = 320;
      var gw = (W - leftPad - 18) / sv.records.length;
      var svg = makeSvg("svg-sv-bars", W, H, "Bar chart of scroll overshoot pixels across six desktop and mobile records");
      [0, 120, 240, 320].forEach(function (t) {
        var ty = baseY - (t / maxPx) * plotH;
        svg.appendChild(s("line", { x1: leftPad, y1: ty, x2: W - 12, y2: ty, stroke: t === 120 ? C.rd : C.grid, "stroke-dasharray": t === 120 ? "4,3" : null, "stroke-width": t === 120 ? 1.4 : 1 }));
        svg.appendChild(s("text", { x: leftPad - 6, y: ty + 3, "text-anchor": "end", fill: t === 120 ? C.rd : C.fg3, "font-size": 9.5, "font-family": "monospace", text: t + "px" }));
      });
      sv.records.forEach(function (r, idx) {
        var gx = leftPad + idx * gw + gw / 2;
        var bw = 32;
        var bh = Math.max(3, (r.mean_overshoot_px / maxPx) * plotH);
        var col = r.mean_overshoot_px > 120 ? C.rd : (r.offscreen_clicks > 0 ? C.am : C.em);
        var selected = r.record_id === state.svSelectedId;
        var g = s("g", { class: "atl-svg-btn", role: "button", tabindex: "0", "aria-label": r.record_id + " " + r.size + ": " + r.mean_overshoot_px + " px overshoot" });
        g.appendChild(s("rect", { x: gx - bw / 2, y: baseY - bh, width: bw, height: bh, rx: 3, fill: col, stroke: selected ? C.fg : "none", "stroke-width": selected ? 1.5 : 0 }));
        g.appendChild(s("text", { x: gx, y: baseY + 14, "text-anchor": "middle", fill: C.fg2, "font-size": 9.5, "font-family": "monospace", text: r.record_id + " " + r.size.slice(0, 1).toUpperCase() }));
        bindActivate(g, function () { state.svSelectedId = r.record_id; renderScrollOrVirtual(); });
        svg.appendChild(g);
      });
      wrap.appendChild(svg);
      var sel = sv.records.find(function (r) { return r.record_id === state.svSelectedId; }) || sv.records[0];
      setDetail(document.getElementById("sv-detail"), sel.record_id + " (" + sel.size + "):", [
        "overshoot " + sel.mean_overshoot_px.toFixed(1) + " px (" + sel.overshoot_events + "/" + sel.scroll_events + " scrolls) · offscreen clicks: " + sel.offscreen_clicks + "/" + sel.clicks + "."
      ]);
    } else {
      var vs = DATA.virtual_scroll_miss;
      renderKpis(document.getElementById("sv-kpis"), [
        { label: "Miss Rate", value: pct(vs.overall.miss_rate), tone: "rd" },
        { label: "Mean Retries", value: vs.overall.mean_retries.toFixed(2), tone: "am" },
        { label: "Unconverged", value: String(vs.overall.unconverged), tone: "rd" }
      ]);
      var Wv = 520, Hv = 200, baseYv = 160, plotHv = 122, leftPadv = 44;
      var gwv = (Wv - leftPadv - 18) / vs.records.length;
      var svgv = makeSvg("svg-vs-bars", Wv, Hv, "Bar chart of virtual-scroll miss rates across four feed and inventory records");
      [0, 0.25, 0.5, 0.75].forEach(function (t) {
        var ty = baseYv - (t / 0.75) * plotHv;
        svgv.appendChild(s("line", { x1: leftPadv, y1: ty, x2: Wv - 12, y2: ty, stroke: C.grid, "stroke-width": 1 }));
        svgv.appendChild(s("text", { x: leftPadv - 6, y: ty + 3, "text-anchor": "end", fill: C.fg3, "font-size": 9.5, "font-family": "monospace", text: Math.round(t * 100) + "%" }));
      });
      vs.records.forEach(function (r, idx) {
        var gx = leftPadv + idx * gwv + gwv / 2;
        var bw = 44;
        var bh = (r.miss_rate / 0.75) * plotHv;
        var col = r.unconverged > 0 ? C.rd : (r.miss_rate >= 0.5 ? C.am : C.pu);
        var selected = r.record_id === state.svSelectedId;
        var g = s("g", { class: "atl-svg-btn", role: "button", tabindex: "0", "aria-label": r.record_id + " " + r.list_id + ": " + pct(r.miss_rate) + " miss rate" });
        g.appendChild(s("rect", { x: gx - bw / 2, y: baseYv - bh, width: bw, height: bh, rx: 3, fill: col, stroke: selected ? C.fg : "none", "stroke-width": selected ? 1.5 : 0 }));
        g.appendChild(s("text", { x: gx, y: baseYv - bh - 5, "text-anchor": "middle", fill: C.fg, "font-size": 10, "font-family": "monospace", text: pct(r.miss_rate) }));
        g.appendChild(s("text", { x: gx, y: baseYv + 14, "text-anchor": "middle", fill: C.fg2, "font-size": 10, "font-family": "monospace", text: r.record_id + " (" + r.list_id + ")" }));
        bindActivate(g, function () { state.svSelectedId = r.record_id; renderScrollOrVirtual(); });
        svgv.appendChild(g);
      });
      wrap.appendChild(svgv);
      var selv = vs.records.find(function (r) { return r.record_id === state.svSelectedId; }) || vs.records[0];
      setDetail(document.getElementById("sv-detail"), selv.record_id + " (" + selv.list_id + "):", [
        selv.misses + " misses / " + selv.attempts + " attempts (" + pct(selv.miss_rate) + ") · retries: " + selv.retries + " · unconverged: " + selv.unconverged + " · " + (selv.within_budget ? "WITHIN BUDGET" : "FAIL") + "."
      ]);
    }
  }

  function renderTransientRace() {
    var tr = DATA.transient_target_race;
    renderKpis(document.getElementById("tr-kpis"), [
      { label: "Won Rate", value: pct(tr.overall.won_rate), tone: "am" },
      { label: "Near Losses", value: String(tr.overall.near_losses), tone: "am" },
      { label: "Hard Losses", value: String(tr.overall.hard_losses), tone: "rd" }
    ]);
    var wrap = document.getElementById("tr-chart");
    clear(wrap);
    var W = 520, H = 190, leftPad = 148, plotW = W - leftPad - 46, rowH = 42, topPad = 18;
    var maxT = 4;
    var svg = makeSvg("svg-tr-bars", W, H, "Stacked horizontal bar chart of transient-target race wins, near losses, and hard losses");
    tr.records.forEach(function (r, idx) {
      var y = topPad + idx * rowH;
      var selected = r.record_id === state.trSelectedId;
      var g = s("g", { class: "atl-svg-btn", role: "button", tabindex: "0", "aria-label": r.record_id + " " + r.target_id + ": " + r.wins + " wins, " + r.near_losses + " near, " + r.hard_losses + " hard losses" });
      g.appendChild(s("text", { x: leftPad - 10, y: y + 18, "text-anchor": "end", fill: selected ? C.fg : C.fg2, "font-size": 10.5, "font-family": "monospace", text: r.record_id + " " + r.target_id }));
      var cx = leftPad;
      [
        { n: r.wins, c: C.em },
        { n: r.near_losses, c: C.am },
        { n: r.hard_losses, c: C.rd }
      ].forEach(function (seg) {
        if (seg.n <= 0) return;
        var sw = (seg.n / maxT) * plotW;
        g.appendChild(s("rect", { x: cx, y: y + 4, width: sw - 1, height: 22, rx: 3, fill: seg.c, stroke: selected ? C.fg : "none", "stroke-width": selected ? 1.3 : 0 }));
        g.appendChild(s("text", { x: cx + sw / 2, y: y + 19, "text-anchor": "middle", fill: "#07090e", "font-size": 10.5, "font-weight": "700", "font-family": "monospace", text: String(seg.n) }));
        cx += sw;
      });
      g.appendChild(s("text", { x: leftPad + (r.trials / maxT) * plotW + 8, y: y + 19, fill: C.fg2, "font-size": 10, "font-family": "monospace", text: pct(r.won_rate) }));
      bindActivate(g, function () { state.trSelectedId = r.record_id; renderTransientRace(); });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);
    var sel = tr.records.find(function (r) { return r.record_id === state.trSelectedId; }) || tr.records[0];
    setDetail(document.getElementById("tr-detail"), sel.record_id + " (" + sel.target_id + "):", [
      sel.wins + "/" + sel.trials + " wins (" + pct(sel.won_rate) + ") · near losses: " + sel.near_losses + " · hard losses: " + sel.hard_losses + " · " + (sel.within_budget ? "PASS" : "FAIL") + "."
    ]);
  }

  function renderPasteDrift() {
    var pn = DATA.paste_normalization_drift;
    var recs = pn.records.filter(function (r) {
      return state.pnFilter === "all" || r.source_id === state.pnFilter;
    });
    var wrap = document.getElementById("pn-chart");
    clear(wrap);
    var W = 520, H = 40 + Math.max(recs.length, 1) * 44, leftPad = 158, plotW = W - leftPad - 52, rowH = 44, topPad = 16;
    var svg = makeSvg("svg-pn-bars", W, H, "Stacked horizontal bar chart of paste normalization drift checks across input surfaces");
    recs.forEach(function (r, idx) {
      var y = topPad + idx * rowH;
      var selected = r.record_id === state.pnSelectedId;
      var g = s("g", { class: "atl-svg-btn", role: "button", tabindex: "0", "aria-label": r.record_id + " " + r.source_id + ": " + r.clean + " clean of " + r.checks });
      g.appendChild(s("text", { x: leftPad - 10, y: y + 19, "text-anchor": "end", fill: selected ? C.fg : C.fg2, "font-size": 10, "font-family": "monospace", text: r.record_id + " " + r.source_id }));
      var cx = leftPad;
      [
        { n: r.clean, c: C.em },
        { n: r.whitespace, c: C.cy },
        { n: r.newline, c: C.am },
        { n: r.unicode, c: C.pu },
        { n: r.mangled, c: C.rd }
      ].forEach(function (seg) {
        if (seg.n <= 0) return;
        var sw = (seg.n / r.checks) * plotW;
        g.appendChild(s("rect", { x: cx, y: y + 5, width: sw - 1, height: 22, rx: 3, fill: seg.c, stroke: selected ? C.fg : "none", "stroke-width": selected ? 1.2 : 0 }));
        cx += sw;
      });
      g.appendChild(s("text", { x: leftPad + plotW + 8, y: y + 19, fill: r.within_budget ? C.em : C.rd, "font-size": 10, "font-family": "monospace", text: pct(r.clean_ratio) }));
      bindActivate(g, function () { state.pnSelectedId = r.record_id; renderPasteDrift(); });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);
    var sel = pn.records.find(function (r) { return r.record_id === state.pnSelectedId; }) || recs[0];
    setDetail(document.getElementById("pn-detail"), sel.record_id + " (" + sel.source_id + "):", [
      sel.clean + "/" + sel.checks + " clean (" + pct(sel.clean_ratio) + ") · whitespace " + sel.whitespace + ", newline " + sel.newline + ", unicode " + sel.unicode + ", mangled " + sel.mangled + "."
    ]);
  }

  function renderRecoveryTaxonomy() {
    var ra = DATA.recovery_action_taxonomy;
    var kinds = Object.keys(ra.kind_census).filter(function (k) {
      return state.raMode === "all" || k !== "other";
    });
    var maxOcc = Math.max.apply(null, kinds.map(function (k) { return ra.kind_census[k].occurrences; }));
    var wrap = document.getElementById("ra-chart");
    clear(wrap);
    var W = 520, rowH = 30, topPad = 14, leftPad = 94, rightPad = 98, plotW = W - leftPad - rightPad;
    var H = topPad + kinds.length * rowH + 16;
    var svg = makeSvg("svg-ra-bars", W, H, "Horizontal bar chart of recovery action occurrences and success rates");
    kinds.forEach(function (k, idx) {
      var st = ra.kind_census[k];
      var y = topPad + idx * rowH;
      var bw = Math.max(8, (st.occurrences / maxOcc) * plotW);
      var col = st.rate >= 0.99 ? C.em : (st.rate > 0.55 ? C.am : C.rd);
      var selected = k === state.raSelectedKind;
      var g = s("g", { class: "atl-svg-btn", role: "button", tabindex: "0", "aria-label": k + ": " + st.occurrences + " occurrences, " + pct(st.rate) + " success rate" });
      g.appendChild(s("text", { x: leftPad - 8, y: y + 16, "text-anchor": "end", fill: selected ? C.fg : C.fg2, "font-size": 10.5, "font-family": "monospace", text: k }));
      g.appendChild(s("rect", { x: leftPad, y: y + 4, width: bw, height: 18, rx: 3, fill: col, stroke: selected ? C.fg : "none", "stroke-width": selected ? 1.4 : 0 }));
      g.appendChild(s("text", { x: leftPad + bw + 7, y: y + 16, fill: C.fg2, "font-size": 10, "font-family": "monospace", text: st.occurrences + " ev · " + pct(st.rate) }));
      bindActivate(g, function () { state.raSelectedKind = k; renderRecoveryTaxonomy(); });
      svg.appendChild(g);
    });
    wrap.appendChild(svg);
    var sk = ra.kind_census[state.raSelectedKind] ? state.raSelectedKind : kinds[0];
    var sInfo = ra.kind_census[sk];
    var seq = ra.sequences[sk];
    setDetail(document.getElementById("ra-detail"), sk + ":", [
      sInfo.occurrences + " events across " + sInfo.sessions_with + " sessions · success " + sInfo.successes + "/" + sInfo.sessions_with + " (" + pct(sInfo.rate) + ")" +
      (seq ? " · sequence mean len " + seq.mean_len.toFixed(1) + ", max " + seq.max_len + "." : " · uncategorized fallback bucket.")
    ]);
  }

  function renderLab4Table() {
    var box = document.getElementById("er-table");
    clear(box);
    box.appendChild(makeTable(
      ["Scroll Record", "Size", "Scrolls", "Overshoots", "Mean px", "Offscreen / Clicks"],
      DATA.scroll_visibility_budget.records.map(function (r) {
        return [r.record_id, r.size, String(r.scroll_events), String(r.overshoot_events), r.mean_overshoot_px.toFixed(1), r.offscreen_clicks + " / " + r.clicks];
      }),
      [2, 3, 4]
    ));
    box.appendChild(makeTable(
      ["Virtual Record", "List", "Lookups", "Attempts", "Miss %", "Retries", "Unconverged"],
      DATA.virtual_scroll_miss.records.map(function (r) {
        return [r.record_id, r.list_id, String(r.lookups), String(r.attempts), pct(r.miss_rate), String(r.retries), String(r.unconverged)];
      }),
      [2, 3, 4, 5, 6]
    ));
    box.appendChild(makeTable(
      ["Recovery Kind", "Occurrences", "Sessions With", "Successes", "Rate %"],
      Object.keys(DATA.recovery_action_taxonomy.kind_census).map(function (k) {
        var st = DATA.recovery_action_taxonomy.kind_census[k];
        return [k, String(st.occurrences), String(st.sessions_with), String(st.successes), pct(st.rate)];
      }),
      [1, 2, 3, 4]
    ));
  }

  /* ==================== EXPORTS & COPY CLI ==================== */
  function exportLab(lab, format) {
    var statusMap = {
      "traj-timeline": "tsb-status",
      "funnel-drift": "fd-status",
      "focus-iframe": "fi-status",
      "edge-recovery": "er-status"
    };
    var payload = null;
    var rows = null;
    if (lab === "traj-timeline") {
      payload = { traj_step_budget: DATA.traj_step_budget, agent_trajectory_timeline: DATA.agent_trajectory_timeline, simulated_cap: state.tsbCap };
      rows = [["run_id", "task_id", "steps_used", "step_budget", "utilization", "redundant_navigations", "exhausted"]]
        .concat(DATA.traj_step_budget.runs.map(function (r) {
          return [r.run_id, r.task_id, r.steps_used, r.step_budget, r.utilization, r.redundant_navigations, r.exhausted];
        }));
    } else if (lab === "funnel-drift") {
      payload = { tool_call_funnel: DATA.tool_call_funnel, tool_call_violation_drift: DATA.tool_call_violation_drift };
      rows = [["stage", "count", "share_pct", "drop_from_prev", "drop_pct"]]
        .concat(DATA.tool_call_funnel.stages.map(function (st) {
          return [st.name, st.count, st.share_pct, st.drop_from_prev, st.drop_pct];
        }));
    } else if (lab === "focus-iframe") {
      payload = { modal_dismissal_focus_trap: DATA.modal_dismissal_focus_trap, keyboard_focus_order: DATA.keyboard_focus_order, iframe_boundary_audit: DATA.iframe_boundary_audit };
      rows = [["session_id", "dialog", "focus_events", "dismissed", "trapped", "orphaned"]]
        .concat(DATA.modal_dismissal_focus_trap.sessions.map(function (se) {
          return [se.session_id, se.dialog, se.focus_events, se.dismissed, se.trapped, se.orphaned];
        }));
    } else {
      payload = {
        scroll_visibility_budget: DATA.scroll_visibility_budget,
        virtual_scroll_miss: DATA.virtual_scroll_miss,
        transient_target_race: DATA.transient_target_race,
        paste_normalization_drift: DATA.paste_normalization_drift,
        recovery_action_taxonomy: DATA.recovery_action_taxonomy
      };
      rows = [["kind", "occurrences", "sessions_with", "successes", "rate"]]
        .concat(Object.keys(DATA.recovery_action_taxonomy.kind_census).map(function (k) {
          var st = DATA.recovery_action_taxonomy.kind_census[k];
          return [k, st.occurrences, st.sessions_with, st.successes, st.rate];
        }));
    }

    if (format === "json") {
      downloadBlob("agent-trajectory-" + lab + ".json", JSON.stringify(payload, null, 2), "application/json");
    } else {
      var csv = rows.map(function (r) { return r.map(csvEscape).join(","); }).join("\n") + "\n";
      downloadBlob("agent-trajectory-" + lab + ".csv", csv, "text/csv");
    }
    setStatus(statusMap[lab], "Exported " + format.toUpperCase() + " (" + lab + ")");
  }

  function bindControls() {
    var capInput = document.getElementById("tsb-cap");
    capInput.addEventListener("input", function () {
      state.tsbCap = parseInt(capInput.value, 10) || 8;
      document.getElementById("tsb-reset").setAttribute("aria-pressed", state.tsbCap === 8 ? "true" : "false");
      renderStepBudget();
      renderLab1Table();
    });
    document.getElementById("tsb-reset").addEventListener("click", function () {
      state.tsbCap = 8;
      capInput.value = "8";
      document.getElementById("tsb-reset").setAttribute("aria-pressed", "true");
      renderStepBudget();
      renderLab1Table();
    });

    document.querySelectorAll("[data-tsb-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.tsbFilter = btn.getAttribute("data-tsb-filter");
        syncPressed("[data-tsb-filter]", "data-tsb-filter", state.tsbFilter);
        renderStepBudget();
      });
    });
    document.querySelectorAll("[data-tl-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.tlFilter = btn.getAttribute("data-tl-filter");
        syncPressed("[data-tl-filter]", "data-tl-filter", state.tlFilter);
        renderTimeline();
      });
    });
    document.querySelectorAll("[data-vd-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.vdFilter = btn.getAttribute("data-vd-filter");
        syncPressed("[data-vd-filter]", "data-vd-filter", state.vdFilter);
        renderViolationDrift();
      });
    });
    document.querySelectorAll("[data-md-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.mdFilter = btn.getAttribute("data-md-filter");
        syncPressed("[data-md-filter]", "data-md-filter", state.mdFilter);
        renderModals();
      });
    });
    document.querySelectorAll("[data-kf-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.kfFilter = btn.getAttribute("data-kf-filter");
        syncPressed("[data-kf-filter]", "data-kf-filter", state.kfFilter);
        renderKeyboardFocus();
      });
    });
    document.querySelectorAll("[data-sv-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.svMode = btn.getAttribute("data-sv-mode");
        state.svSelectedId = state.svMode === "scroll" ? "r4" : "i2";
        syncPressed("[data-sv-mode]", "data-sv-mode", state.svMode);
        renderScrollOrVirtual();
      });
    });
    document.querySelectorAll("[data-pn-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.pnFilter = btn.getAttribute("data-pn-filter");
        syncPressed("[data-pn-filter]", "data-pn-filter", state.pnFilter);
        renderPasteDrift();
      });
    });
    document.querySelectorAll("[data-ra-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.raMode = btn.getAttribute("data-ra-mode");
        syncPressed("[data-ra-mode]", "data-ra-mode", state.raMode);
        renderRecoveryTaxonomy();
      });
    });

    document.querySelectorAll("[data-export]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        exportLab(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
      });
    });

    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-copy-target"));
        if (!target) return;
        var text = target.textContent || "";
        var orig = btn.textContent;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            btn.textContent = "Copied";
            window.setTimeout(function () { btn.textContent = orig; }, 1400);
          }).catch(function () {
            btn.textContent = "Select & Copy";
            window.setTimeout(function () { btn.textContent = orig; }, 1400);
          });
        } else {
          btn.textContent = "Select & Copy";
          window.setTimeout(function () { btn.textContent = orig; }, 1400);
        }
      });
    });
  }

  initTabs();
  bindControls();
  renderStepBudget();
  renderTimeline();
  renderLab1Table();
  renderFunnel();
  renderViolationDrift();
  renderLab2Table();
  renderModals();
  renderKeyboardFocus();
  renderIframeAudit();
  renderLab3Table();
  renderScrollOrVirtual();
  renderTransientRace();
  renderPasteDrift();
  renderRecoveryTaxonomy();
  renderLab4Table();
}());
