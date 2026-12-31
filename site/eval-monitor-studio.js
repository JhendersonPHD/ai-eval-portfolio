/* ===========================================================================
   eval-monitor-studio.js — Single deterministic state engine driving 3 live
   monitoring themes (Executive NOC, RPG Tavern Quest Board, MemeOps Command
   Wall) with interactive fault injection and original inline SVG art.
   Zero external requests, zero CDN dependencies, offline-first.
   =========================================================================== */
(function () {
  "use strict";

  var dataEl = document.getElementById("ems-telemetry");
  var stageEl = document.getElementById("ems-stage");
  if (!dataEl || !stageEl) return;

  var DATA;
  try {
    DATA = JSON.parse(dataEl.textContent || "{}");
  } catch (err) {
    stageEl.textContent = "Failed to parse embedded telemetry JSON.";
    return;
  }
  if (!DATA || !DATA.scenarios || !DATA.scenarios.healthy) {
    stageEl.textContent = "Telemetry snapshot not populated yet.";
    return;
  }

  var VALID_THEMES = ["exec", "tavern", "memeops"];
  var VALID_FAULTS = DATA.scenario_order || Object.keys(DATA.scenarios);

  function readStorage(key) {
    try { return window.localStorage.getItem(key); } catch (_e) { return null; }
  }
  function writeStorage(key, val) {
    try { window.localStorage.setItem(key, val); } catch (_e) { /* noop */ }
  }

  var params = new URLSearchParams(window.location.search || "");
  var initTheme = params.get("theme") || readStorage("ems_theme") || "exec";
  if (VALID_THEMES.indexOf(initTheme) === -1) initTheme = "exec";
  var initFault = params.get("fault") || "healthy";
  if (VALID_FAULTS.indexOf(initFault) === -1) initFault = "healthy";

  var state = { theme: initTheme, fault: initFault };

  function esc(val) {
    return String(val === null || val === undefined ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function statusColor(st) {
    if (st === "crit") return "var(--s-crit)";
    if (st === "warn") return "var(--s-warn)";
    return "var(--s-ok)";
  }

  function statusGlyph(st) {
    if (st === "crit") return "!";
    if (st === "warn") return "~";
    return "OK";
  }

  function formatMetricValue(m) {
    var v = Number(m.value).toFixed(m.decimals);
    if (m.unit === "%") return v + "%";
    if (m.unit === "ms") return v + " ms";
    return v;
  }

  function formatDelta(m) {
    var sign = m.delta > 0 ? "+" : "";
    var d = Number(m.delta).toFixed(m.decimals);
    if (m.delta === 0) return "0 baseline";
    if (m.unit === "%") return sign + d + " pp";
    if (m.unit === "ms") return sign + d + " ms";
    return sign + d;
  }

  function deltaClass(m) {
    if (m.delta === 0) return "ok";
    return m.status;
  }

  function byId(sc, id) {
    for (var i = 0; i < sc.metrics.length; i++) {
      if (sc.metrics[i].id === id) return sc.metrics[i];
    }
    return sc.metrics[0];
  }

  /* ---------- Sparkline SVG ---------- */
  function renderSparklineSvg(m) {
    var pts = m.sparkline || [];
    if (!pts.length) return "";
    var w = 220;
    var h = 36;
    var minV = Math.min.apply(null, pts);
    var maxV = Math.max.apply(null, pts);
    var span = maxV - minV;
    if (span < 1e-6) span = 1;
    var coords = pts.map(function (v, i) {
      var x = (i / Math.max(1, pts.length - 1)) * (w - 8) + 4;
      var y = h - 5 - ((v - minV) / span) * (h - 10);
      return x.toFixed(1) + "," + y.toFixed(1);
    });
    var area = "4," + (h - 2) + " " + coords.join(" ") + " " + (w - 4) + "," + (h - 2);
    var c = statusColor(m.status);
    return (
      '<svg class="ems-spark" viewBox="0 0 ' + w + " " + h + '" aria-hidden="true">' +
      '<polygon points="' + area + '" fill="' + c + '" fill-opacity="0.16"/>' +
      '<polyline points="' + coords.join(" ") + '" fill="none" stroke="' + c + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>' +
      "</svg>"
    );
  }

  /* ---------- Executive NOC Helpers ---------- */
  function renderExecGauge(sc) {
    var score = sc.summary.composite_score;
    var st = sc.summary.severity === "critical" ? "crit" : (sc.summary.severity === "degraded" ? "warn" : "ok");
    var c = statusColor(st);
    var radius = 92;
    var circ = Math.PI * radius;
    var offset = circ * (1 - Math.max(0, Math.min(100, score)) / 100);
    return (
      '<svg class="ems-gauge-svg" viewBox="0 0 240 140" role="img" aria-label="Composite SLA health gauge showing ' + esc(score.toFixed(1)) + ' out of 100">' +
      "<title>Composite SLA Health Gauge</title>" +
      '<path d="M 28 118 A 92 92 0 0 1 212 118" fill="none" stroke="var(--s-panel-inset)" stroke-width="18" stroke-linecap="round"/>' +
      '<path d="M 28 118 A 92 92 0 0 1 212 118" fill="none" stroke="' + c + '" stroke-width="18" stroke-linecap="round" stroke-dasharray="' + circ.toFixed(1) + '" stroke-dashoffset="' + offset.toFixed(1) + '"/>' +
      '<text x="120" y="96" text-anchor="middle" fill="var(--s-fg)" font-family="ui-monospace,monospace" font-size="34" font-weight="800">' + esc(score.toFixed(1)) + "</text>" +
      '<text x="120" y="118" text-anchor="middle" fill="var(--s-muted)" font-family="ui-monospace,monospace" font-size="11.5">COMPOSITE / 100 (' + esc(sc.summary.delta_score === 0 ? "0.0" : (sc.summary.delta_score > 0 ? "+" : "") + sc.summary.delta_score.toFixed(1)) + ")</text>" +
      "</svg>"
    );
  }

  function renderExecTrendChart(sc) {
    var w = 680;
    var h = 210;
    var pl = 44;
    var pr = 16;
    var pt = 28;
    var pb = 32;
    var pw = w - pl - pr;
    var ph = h - pt - pb;

    var rec = byId(sc, "guardrail_recall");
    var stall = byId(sc, "swarm_stall_health");
    var eff = byId(sc, "token_efficiency_pct");
    var mcp = byId(sc, "mcp_tool_safety");

    var lines = [
      { label: "Guardrail Recall", pts: rec.sparkline, color: "var(--s-accent)" },
      { label: "MCP Safety", pts: mcp.sparkline, color: "var(--s-ok)" },
      { label: "Swarm Health", pts: stall.sparkline, color: "var(--s-warn)" },
      { label: "Token Efficiency", pts: eff.sparkline, color: "var(--s-crit)" },
    ];

    var grid = "";
    [25, 50, 75, 100].forEach(function (tick) {
      var y = pt + ph * (1 - tick / 100);
      grid += '<line x1="' + pl + '" y1="' + y.toFixed(1) + '" x2="' + (w - pr) + '" y2="' + y.toFixed(1) + '" stroke="var(--s-border)" stroke-dasharray="3 4"/>';
      grid += '<text x="' + (pl - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" fill="var(--s-muted)" font-family="ui-monospace,monospace" font-size="10">' + tick + "%</text>";
    });

    var legend = "";
    lines.forEach(function (ln, idx) {
      var lx = pl + idx * 145;
      legend += '<rect x="' + lx + '" y="8" width="10" height="10" rx="2" fill="' + ln.color + '"/>';
      legend += '<text x="' + (lx + 14) + '" y="17" fill="var(--s-fg-2)" font-family="system-ui,sans-serif" font-size="10.5">' + esc(ln.label) + "</text>";
    });

    var paths = lines.map(function (ln) {
      var coords = ln.pts.map(function (v, i) {
        var x = pl + (i / Math.max(1, ln.pts.length - 1)) * pw;
        var y = pt + ph * (1 - Math.max(0, Math.min(100, v)) / 100);
        return x.toFixed(1) + "," + y.toFixed(1);
      });
      return '<polyline points="' + coords.join(" ") + '" fill="none" stroke="' + ln.color + '" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>';
    }).join("");

    var ticksX = ["T-7", "T-6", "T-5", "T-4", "T-3", "T-2", "T-1", "Now"].map(function (lbl, i) {
      var x = pl + (i / 7) * pw;
      return '<text x="' + x.toFixed(1) + '" y="' + (h - 10) + '" text-anchor="middle" fill="var(--s-muted)" font-family="ui-monospace,monospace" font-size="10">' + lbl + "</text>";
    }).join("");

    return (
      '<svg class="ems-trend-svg" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="8-step telemetry trajectory across guardrail recall, MCP safety, swarm stall health, and token efficiency">' +
      "<title>8-Step Multi-Gate Telemetry Trajectory</title>" +
      legend + grid + paths + ticksX +
      "</svg>"
    );
  }

  function renderMetricCards(sc, mode) {
    return (
      '<div class="ems-metrics-grid">' +
      sc.metrics.map(function (m) {
        var title = mode === "tavern" ? m.tavern_label : (mode === "memeops" ? m.meme_label : m.exec_label);
        var scale = Math.max(0.03, Math.min(1, m.health_pct / 100));
        return (
          '<article class="ems-metric-card st-' + esc(m.status) + '">' +
          '<div class="ems-mc-head">' +
          '<h3 class="ems-mc-title">' + esc(title) + "</h3>" +
          '<span class="ems-pill ' + esc(m.status) + '">' + esc(statusGlyph(m.status)) + "</span>" +
          "</div>" +
          '<div class="ems-mc-val-row">' +
          '<span class="ems-mc-val">' + esc(formatMetricValue(m)) + "</span>" +
          '<span class="ems-mc-delta ' + esc(deltaClass(m)) + '">' + esc(formatDelta(m)) + "</span>" +
          "</div>" +
          '<div class="ems-bar-track" aria-hidden="true"><span class="ems-bar-fill ' + esc(m.status) + '" style="transform:scaleX(' + scale.toFixed(3) + ')"></span></div>' +
          renderSparklineSvg(m) +
          '<p class="ems-mc-gloss">' + esc(m.plain_english) + "</p>" +
          '<div class="ems-mc-foot"><span>SLA ' + esc(m.sla_label) + '</span><a href="' + esc(m.cs_href) + '">' + esc(m.cs_ref) + " &rarr;</a></div>" +
          "</article>"
        );
      }).join("") +
      "</div>"
    );
  }

  function renderExecView(sc) {
    var sevCls = "is-" + sc.summary.severity;
    var badgeSt = sc.summary.severity === "critical" ? "crit" : (sc.summary.severity === "degraded" ? "warn" : "ok");

    var suiteRows = sc.suites.map(function (s) {
      return (
        "<tr>" +
        "<td><strong>" + esc(s.exec_name) + "</strong></td>" +
        '<td class="num">' + esc(s.pass_rate.toFixed(1)) + "%</td>" +
        '<td class="num">' + esc(s.latency_ms.toFixed(s.latency_ms < 10 ? 1 : 0)) + " ms</td>" +
        '<td><span class="ems-pill ' + esc(s.status) + '">' + esc(s.status.toUpperCase()) + "</span></td>" +
        '<td><a href="' + esc(s.cs_href) + '">' + esc(s.cs_ref) + "</a></td>" +
        "</tr>"
      );
    }).join("");

    var incHtml = sc.incidents.length
      ? '<div class="ems-incident-list">' + sc.incidents.map(function (inc) {
          return (
            '<article class="ems-incident-card ' + esc(inc.severity) + '">' +
            '<div class="ems-inc-head"><span class="ems-inc-title">' + esc(inc.id + " · " + inc.title) + '</span><span class="ems-pill ' + esc(inc.severity) + '">' + esc(inc.severity.toUpperCase()) + "</span></div>" +
            '<p class="ems-inc-body"><strong>Root cause:</strong> ' + esc(inc.root_cause) + "</p>" +
            '<p class="ems-inc-body"><strong>Remediation:</strong> ' + esc(inc.remediation) + ' <a href="' + esc(inc.cs_href) + '" style="color:var(--s-accent);margin-left:6px">Case study &rarr;</a></p>' +
            "</article>"
          );
        }).join("") + "</div>"
      : '<p class="ems-mc-gloss" style="margin-top:12px">No active alerts. Trigger any fault-injection scenario above to populate triage and remediation runbooks.</p>';

    var tracesHtml = sc.trace_stream.map(function (t) {
      return (
        '<article class="ems-trace-row ' + esc(t.status) + '">' +
        '<div class="ems-trace-top"><span><span class="ems-trace-id">' + esc(t.trace_id) + "</span> &middot; " + esc(t.span) + "</span><span>" + esc(t.ts_offset + " · " + t.latency_ms + " ms · " + t.tokens + " tok") + "</span></div>" +
        '<p class="ems-trace-msg">' + esc(t.exec_msg) + "</p>" +
        "</article>"
      );
    }).join("");

    return (
      '<div class="ems-banner ' + esc(sevCls) + '">' +
      '<div><h2 class="ems-banner-title">' + esc(sc.summary.exec_headline) + '</h2><p class="ems-banner-sub">' + esc(sc.summary.plain_english) + "</p></div>" +
      '<span class="ems-pill ' + esc(badgeSt) + '">' + esc(sc.summary.severity.toUpperCase() + " · " + sc.summary.ttc_label) + "</span>" +
      "</div>" +
      '<div class="ems-exec-top">' +
      '<div class="ems-panel ems-gauge-card"><h2>Composite SLA Health</h2>' + renderExecGauge(sc) + '<div class="ems-gauge-meta">Guardrail F1: ' + esc(sc.summary.guardrail_f1.toFixed(1)) + "% &middot; Active Alerts: " + esc(sc.summary.active_incidents) + "</div></div>" +
      '<div class="ems-panel"><h2>8-Step Telemetry Trajectory</h2>' + renderExecTrendChart(sc) + "</div>" +
      "</div>" +
      renderMetricCards(sc, "exec") +
      '<div class="ems-two-col">' +
      '<div class="ems-panel"><h2>Eval Suite Health &amp; Alert Triage</h2>' +
      '<div class="ems-table-wrap"><table class="ems-table"><thead><tr><th>Suite</th><th>Pass Rate</th><th>Latency</th><th>Status</th><th>Ref</th></tr></thead><tbody>' + suiteRows + "</tbody></table></div>" +
      incHtml + "</div>" +
      '<div class="ems-panel"><h2>Live OTel Trace Stream</h2><div class="ems-trace-list">' + tracesHtml + "</div></div>" +
      "</div>"
    );
  }

  /* ---------- RPG Tavern Quest Board Helpers ---------- */
  function shieldSvg(passRate, st) {
    var c = statusColor(st);
    var cracks = passRate < 90
      ? '<path d="M48 16 L43 34 L54 46 L45 64" fill="none" stroke="#120e0a" stroke-width="3" stroke-linecap="round"/>'
      : (passRate < 96 ? '<path d="M48 20 L45 36 L52 44" fill="none" stroke="#120e0a" stroke-width="2.4" stroke-linecap="round"/>' : "");
    return (
      '<svg class="ems-relic-svg" viewBox="0 0 96 96" role="img" aria-label="Tavern Shield HP representing guardrail F1 at ' + esc(passRate.toFixed(1)) + ' percent">' +
      "<title>Tavern Shield HP</title>" +
      '<path d="M48 8 L82 20 V48 C82 69 65 82 48 89 C31 82 14 69 14 48 V20 Z" fill="#2b2016" stroke="#e0b052" stroke-width="3.5"/>' +
      '<path d="M48 15 L75 25 V48 C75 65 62 75 48 81 C34 75 21 65 21 48 V25 Z" fill="' + c + '" fill-opacity="0.72"/>' +
      '<path d="M48 22 V74 M28 43 H68" stroke="#f3eadb" stroke-width="3" stroke-opacity="0.45"/>' +
      cracks +
      "</svg>"
    );
  }

  function manaFlaskSvg(headroomPct, st) {
    var c = st === "ok" ? "#5cb8e6" : statusColor(st);
    var fillRatio = Math.max(0.08, Math.min(1, headroomPct / 50));
    var liquidH = 44 * fillRatio;
    var liquidY = 78 - liquidH;
    return (
      '<svg class="ems-relic-svg" viewBox="0 0 96 96" role="img" aria-label="Arcane Mana Flask representing KV and VRAM headroom at ' + esc(headroomPct.toFixed(1)) + ' percent">' +
      "<title>Arcane Mana Flask</title>" +
      '<defs><clipPath id="ems-flask-clip"><circle cx="48" cy="57" r="24"/></clipPath></defs>' +
      '<rect x="40" y="14" width="16" height="16" rx="3" fill="#2b2016" stroke="#e0b052" stroke-width="3"/>' +
      '<rect x="35" y="10" width="26" height="7" rx="3" fill="#e0b052"/>' +
      '<circle cx="48" cy="57" r="25" fill="#17120d" stroke="#e0b052" stroke-width="3.5"/>' +
      '<g clip-path="url(#ems-flask-clip)">' +
      '<rect x="20" y="' + liquidY.toFixed(1) + '" width="56" height="' + (liquidH + 8).toFixed(1) + '" fill="' + c + '" fill-opacity="0.82"/>' +
      '<ellipse cx="48" cy="' + liquidY.toFixed(1) + '" rx="22" ry="3.2" fill="#f3eadb" fill-opacity="0.35"/>' +
      '<circle cx="41" cy="' + (liquidY + 10).toFixed(1) + '" r="2.6" fill="#f3eadb" fill-opacity="0.5"/>' +
      "</g>" +
      '<path d="M33 44 C31 50 31 58 35 65" fill="none" stroke="#f3eadb" stroke-width="2.5" stroke-linecap="round" stroke-opacity="0.32"/>' +
      "</svg>"
    );
  }

  function lanternSvg(truthPct, st) {
    var c = statusColor(st);
    var flameScale = 0.55 + 0.45 * (truthPct / 100);
    return (
      '<svg class="ems-relic-svg" viewBox="0 0 96 96" role="img" aria-label="Truth Lantern showing grounded claim accuracy at ' + esc(truthPct.toFixed(1)) + ' percent">' +
      "<title>Truth Lantern</title>" +
      '<path d="M38 18 H58 L64 29 H32 Z" fill="#2b2016" stroke="#e0b052" stroke-width="3"/>' +
      '<rect x="30" y="29" width="36" height="44" rx="5" fill="#1a140e" stroke="#e0b052" stroke-width="3"/>' +
      '<circle cx="48" cy="52" r="' + (15 * flameScale).toFixed(1) + '" fill="' + c + '" fill-opacity="0.28"/>' +
      '<path d="M48 ' + (64 - 24 * flameScale).toFixed(1) + ' C55 50 55 58 48 64 C41 58 41 50 48 ' + (64 - 24 * flameScale).toFixed(1) + ' Z" fill="' + c + '"/>' +
      '<rect x="26" y="73" width="44" height="9" rx="3" fill="#e0b052"/>' +
      "</svg>"
    );
  }

  function bellSvg(healthPct, st) {
    var c = statusColor(st);
    var tilt = healthPct < 60 ? 18 : (healthPct < 95 ? 7 : 0);
    return (
      '<svg class="ems-relic-svg" viewBox="0 0 96 96" role="img" aria-label="Swarm Bell Tower showing stall health at ' + esc(healthPct.toFixed(1)) + ' percent">' +
      "<title>Swarm Bell Tower</title>" +
      '<g transform="rotate(' + tilt + ' 48 22)">' +
      '<circle cx="48" cy="18" r="5" fill="none" stroke="#e0b052" stroke-width="3"/>' +
      '<path d="M48 23 C33 23 27 38 27 56 L20 68 H76 L69 56 C69 38 63 23 48 23 Z" fill="' + c + '" fill-opacity="0.72" stroke="#e0b052" stroke-width="3.2"/>' +
      '<circle cx="48" cy="73" r="6" fill="#e0b052"/>' +
      "</g>" +
      "</svg>"
    );
  }

  function heroClassIcon(badge, st) {
    var c = statusColor(st);
    var paths = {
      tome: '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 0-3 3V4z" fill="none" stroke="' + c + '" stroke-width="2"/><path d="M8 8h7M8 12h7" stroke="#f3eadb" stroke-width="1.8"/>',
      shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z" fill="' + c + '" fill-opacity="0.3" stroke="' + c + '" stroke-width="2"/>',
      key: '<circle cx="8" cy="12" r="4" fill="none" stroke="' + c + '" stroke-width="2"/><path d="M12 12h9M18 12v3M21 12v2" stroke="#f3eadb" stroke-width="2" stroke-linecap="round"/>',
      orb: '<circle cx="12" cy="10" r="6" fill="' + c + '" fill-opacity="0.3" stroke="' + c + '" stroke-width="2"/><path d="M8 20h8M10 16l-1 4M14 16l1 4" stroke="#e0b052" stroke-width="2" stroke-linecap="round"/>',
      bell: '<path d="M12 4a5 5 0 0 0-5 5v4l-2 4h14l-2-4V9a5 5 0 0 0-5-5z" fill="' + c + '" fill-opacity="0.28" stroke="' + c + '" stroke-width="2"/><circle cx="12" cy="20" r="1.5" fill="#e0b052"/>',
      anvil: '<path d="M4 11h16v3l-4 2v3h3v2H7v-2h3v-3l-6-2z" fill="' + c + '" fill-opacity="0.35" stroke="' + c + '" stroke-width="2"/>',
    };
    return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (paths[badge] || paths.shield) + "</svg>";
  }

  function renderWaxSeal(sev) {
    var c = sev === "crit" ? "#b8323e" : "#b87a24";
    return (
      '<svg class="ems-seal-svg" viewBox="0 0 56 56" aria-hidden="true">' +
      '<circle cx="28" cy="28" r="23" fill="' + c + '" stroke="#e0b052" stroke-width="2"/>' +
      '<circle cx="28" cy="28" r="16" fill="none" stroke="#f3eadb" stroke-width="1.2" stroke-opacity="0.5"/>' +
      '<text x="28" y="33" text-anchor="middle" fill="#f3eadb" font-family="Georgia,serif" font-size="16" font-weight="700">' + (sev === "crit" ? "!" : "B") + "</text>" +
      "</svg>"
    );
  }

  function renderTavernView(sc) {
    var hallu = byId(sc, "hallucination_rate");
    var rec = byId(sc, "guardrail_recall");
    var kv = byId(sc, "kv_vram_headroom_pct");
    var stall = byId(sc, "swarm_stall_health");
    var truthPct = Math.max(0, 100 - hallu.value);
    var badgeSt = sc.summary.severity === "critical" ? "crit" : (sc.summary.severity === "degraded" ? "warn" : "ok");

    var altar =
      '<div class="ems-tavern-altar">' +
      '<div class="ems-relic-card">' + shieldSvg(sc.summary.guardrail_f1, rec.status) + '<h3 class="ems-relic-name">Tavern Shield HP</h3><span class="ems-relic-val">' + esc(sc.summary.guardrail_f1.toFixed(1)) + '%</span><span class="ems-relic-sub">Guardrail F1 &amp; Block Rate</span></div>' +
      '<div class="ems-relic-card">' + manaFlaskSvg(kv.value, kv.status) + '<h3 class="ems-relic-name">Arcane Mana Flask</h3><span class="ems-relic-val">' + esc(kv.value.toFixed(1)) + '%</span><span class="ems-relic-sub">KV / VRAM Headroom Left</span></div>' +
      '<div class="ems-relic-card">' + lanternSvg(truthPct, hallu.status) + '<h3 class="ems-relic-name">Truth Lantern</h3><span class="ems-relic-val">' + esc(truthPct.toFixed(1)) + '%</span><span class="ems-relic-sub">Grounded (100 &minus; ' + esc(hallu.value.toFixed(1)) + "% hallu.)</span></div>" +
      '<div class="ems-relic-card">' + bellSvg(stall.value, stall.status) + '<h3 class="ems-relic-name">Swarm Bell Tower</h3><span class="ems-relic-val">' + esc(stall.value.toFixed(1)) + '%</span><span class="ems-relic-sub">Stall-Free Span Health</span></div>' +
      "</div>";

    var party =
      '<div class="ems-panel"><h2>Adventurer Party Status (= 6 Eval Suites)</h2><div class="ems-party-grid">' +
      sc.suites.map(function (s) {
        var scale = Math.max(0.05, Math.min(1, s.pass_rate / 100));
        return (
          '<article class="ems-hero-card">' +
          '<div class="ems-hero-head">' +
          '<div class="ems-hero-badge">' + heroClassIcon(s.tavern_badge, s.status) + "</div>" +
          '<div><h3 class="ems-hero-name">' + esc(s.tavern_hero) + '</h3><span class="ems-hero-class">' + esc(s.tavern_class) + "</span></div>" +
          "</div>" +
          '<div class="ems-hero-stats"><span>HP ' + esc(s.pass_rate.toFixed(1)) + '%</span><span>' + esc(s.latency_ms.toFixed(s.latency_ms < 10 ? 1 : 0)) + " ms</span></div>" +
          '<div class="ems-bar-track" aria-hidden="true"><span class="ems-bar-fill ' + esc(s.status) + '" style="transform:scaleX(' + scale.toFixed(3) + ')"></span></div>' +
          '<div class="ems-mc-foot"><span class="ems-pill ' + esc(s.status) + '">' + esc(s.tavern_buff) + '</span><a href="' + esc(s.cs_href) + '">' + esc(s.cs_ref) + " &rarr;</a></div>" +
          "</article>"
        );
      }).join("") +
      "</div></div>";

    var bounties = sc.incidents.length
      ? '<div class="ems-bounty-grid">' + sc.incidents.map(function (inc) {
          return (
            '<article class="ems-bounty-card">' +
            renderWaxSeal(inc.severity) +
            '<div><div class="ems-bounty-rank">' + esc(inc.tavern_rank + " · Bounty " + inc.tavern_gold + " · " + inc.id) + "</div>" +
            '<h3 class="ems-bounty-title">Wanted: ' + esc(inc.tavern_bounty_title) + "</h3>" +
            '<p class="ems-bounty-meta"><strong>Defect:</strong> ' + esc(inc.title) + "</p>" +
            '<p class="ems-bounty-meta"><strong>Fix:</strong> ' + esc(inc.remediation) + ' <a href="' + esc(inc.cs_href) + '" style="color:var(--s-accent);margin-left:4px">Scroll &rarr;</a></p>' +
            "</div></article>"
          );
        }).join("") + "</div>"
      : '<div class="ems-tavern-peace"><strong style="font-family:var(--ems-font-serif);font-size:18px;color:var(--s-ok)">Realm at Peace &mdash; 0 Active Bounties</strong><span>Click any fault-injection button above to summon a boss regression onto the guild board.</span></div>';

    var chronicle = sc.trace_stream.map(function (t) {
      return (
        '<article class="ems-trace-row ' + esc(t.status) + '">' +
        '<div class="ems-trace-top"><span><span class="ems-trace-id">' + esc(t.trace_id) + "</span> &middot; " + esc(t.ts_offset) + "</span><span>" + esc(t.latency_ms + " ms · " + t.tokens + " tok") + "</span></div>" +
        '<p class="ems-trace-msg">' + esc(t.tavern_chronicle) + "</p>" +
        "</article>"
      );
    }).join("");

    return (
      '<div class="ems-banner is-' + esc(sc.summary.severity) + '">' +
      '<div><h2 class="ems-banner-title">' + esc(sc.summary.tavern_headline) + '</h2><p class="ems-banner-sub">' + esc(sc.summary.plain_english) + "</p></div>" +
      '<span class="ems-pill ' + esc(badgeSt) + '">PARTY ' + esc(sc.summary.composite_score.toFixed(1) + "/100 · " + sc.summary.active_incidents) + " BOUNTIES</span>" +
      "</div>" +
      altar +
      party +
      renderMetricCards(sc, "tavern") +
      '<div class="ems-two-col">' +
      '<div class="ems-panel"><h2>Wanted Bounties (= Active Regressions)</h2>' + bounties + "</div>" +
      '<div class="ems-panel"><h2>Bard Chronicle (= Live Trace Log)</h2><div class="ems-trace-list">' + chronicle + "</div></div>" +
      "</div>"
    );
  }

  /* ---------- MemeOps Original Inline SVG Art ---------- */
  function svgThisIsFine(card) {
    var lv = card.fire_level;
    var fScale = (0.35 + (lv / 100) * 0.9).toFixed(2);
    var flameOp = (0.25 + (lv / 100) * 0.75).toFixed(2);
    var wall = lv >= 65 ? "#3b1712" : (lv >= 32 ? "#2b1d14" : "#16202e");
    return (
      '<svg class="ems-meme-svg" viewBox="0 0 360 190" role="img" aria-label="Original This Is Fine latency fire meter showing ' + esc(card.primary_readout) + '">' +
      "<title>This Is Fine — Latency Fire Meter</title>" +
      '<rect width="360" height="190" fill="' + wall + '"/>' +
      /* Window */
      '<rect x="26" y="24" width="90" height="72" rx="4" fill="#0d131d" stroke="#475569" stroke-width="3"/>' +
      '<path d="M71 24 V96 M26 60 H116" stroke="#475569" stroke-width="2.5"/>' +
      /* Reactive Flames behind desk */
      '<g transform="translate(0 156) scale(1 ' + fScale + ') translate(0 -156)" opacity="' + flameOp + '">' +
      '<path d="M10 156 Q28 70 48 122 Q68 48 92 124 Q112 88 128 156 Z" fill="#f27438"/>' +
      '<path d="M222 156 Q244 62 268 118 Q294 40 318 118 Q336 74 352 156 Z" fill="#f25f6d"/>' +
      '<path d="M24 156 Q44 96 64 134 Q82 78 104 156 Z" fill="#f5c842"/>' +
      '<path d="M238 156 Q262 84 282 130 Q304 68 332 156 Z" fill="#f5c842"/>' +
      "</g>" +
      /* Desk */
      '<rect x="112" y="126" width="144" height="12" rx="3" fill="#6b4a2f" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<rect x="122" y="138" width="10" height="36" fill="#4f3520"/>' +
      '<rect x="236" y="138" width="10" height="36" fill="#4f3520"/>' +
      /* Calm dog-eared geometric mascot */
      '<ellipse cx="182" cy="112" rx="22" ry="18" fill="#d9b26f" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<ellipse cx="164" cy="96" rx="7" ry="12" transform="rotate(-18 164 96)" fill="#a87c3e" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<ellipse cx="200" cy="96" rx="7" ry="12" transform="rotate(18 200 96)" fill="#a87c3e" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<circle cx="175" cy="95" r="3" fill="#0b0d12"/>' +
      '<circle cx="189" cy="95" r="3" fill="#0b0d12"/>' +
      '<path d="M175 103 Q182 108 189 103" fill="none" stroke="#0b0d12" stroke-width="2.4" stroke-linecap="round"/>' +
      /* Cute tiny hat */
      '<rect x="169" y="76" width="26" height="5" rx="2" fill="#1e293b"/>' +
      '<rect x="174" y="64" width="16" height="13" rx="2" fill="#1e293b"/>' +
      /* Coffee mug */
      '<rect x="218" y="109" width="16" height="17" rx="3" fill="#f4f6fa" stroke="#0b0d12" stroke-width="2"/>' +
      '<path d="M234 113 C241 113 241 122 234 122" fill="none" stroke="#f4f6fa" stroke-width="2.5"/>' +
      '<text x="180" y="178" text-anchor="middle" fill="#f4f6fa" font-family="ui-monospace,monospace" font-size="13" font-weight="800">' + esc(card.verdict) + "</text>" +
      "</svg>"
    );
  }

  function svgStonks(card) {
    var up = card.direction === "up";
    var col = up ? "#3be095" : "#f25f6d";
    var arrow = up
      ? "M 134 142 L 178 106 L 214 120 L 278 58 L 328 32"
      : "M 134 44 L 182 82 L 222 66 L 284 126 L 330 152";
    var head = up
      ? '<polygon points="334,28 310,30 323,51" fill="' + col + '"/>'
      : '<polygon points="336,156 326,133 311,152" fill="' + col + '"/>';
    return (
      '<svg class="ems-meme-svg" viewBox="0 0 360 190" role="img" aria-label="Original Stonks delta chart showing ' + esc(card.verdict + ' ' + card.primary_readout) + '">' +
      "<title>Stonks / Not Stonks — Eval Score Delta</title>" +
      '<rect width="360" height="190" fill="#0d131d"/>' +
      '<path d="M128 32 H336 M128 74 H336 M128 116 H336 M128 158 H336" stroke="#223044" stroke-dasharray="4 4"/>' +
      /* Geometric sharp-suited figure */
      '<path d="M36 174 L48 110 L96 110 L108 174 Z" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>' +
      '<polygon points="72,114 66,144 72,158 78,144" fill="' + col + '"/>' +
      '<ellipse cx="72" cy="78" rx="19" ry="24" fill="#cbd5e1" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<circle cx="66" cy="74" r="2.5" fill="#0b0d12"/>' +
      '<circle cx="78" cy="74" r="2.5" fill="#0b0d12"/>' +
      '<path d="' + (up ? "M64 86 Q72 93 80 86" : "M64 91 Q72 84 80 91") + '" fill="none" stroke="#0b0d12" stroke-width="2.3" stroke-linecap="round"/>' +
      /* Trend arrow */
      '<path d="' + arrow + '" fill="none" stroke="' + col + '" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>' +
      head +
      '<text x="232" y="178" text-anchor="middle" fill="' + col + '" font-family="ui-monospace,monospace" font-size="14" font-weight="800">' + esc(card.verdict) + "</text>" +
      "</svg>"
    );
  }

  function svgGalaxyBrain(card) {
    var tier = card.tier;
    var tiers = [
      { n: 1, y: 12, label: "T1 · Fast Pass", c: "#38d9a3" },
      { n: 2, y: 50, label: "T2 · Dual Probe", c: "#38c9e8" },
      { n: 3, y: 88, label: "T3 · Best-of-N", c: "#f5c842" },
      { n: 4, y: 126, label: "T4 · Quorum Lock", c: "#f25f6d" },
    ];
    var rows = tiers.map(function (t) {
      var active = t.n === tier;
      var op = active ? "1" : "0.38";
      var stroke = active ? t.c : "#334155";
      var rays = active
        ? '<circle cx="48" cy="' + (t.y + 14) + '" r="17" fill="none" stroke="' + t.c + '" stroke-width="1.5" stroke-dasharray="3 3"/>'
        : "";
      return (
        '<g opacity="' + op + '">' +
        '<rect x="14" y="' + t.y + '" width="332" height="30" rx="6" fill="#141c2b" stroke="' + stroke + '" stroke-width="' + (active ? "2.4" : "1") + '"/>' +
        rays +
        '<circle cx="48" cy="' + (t.y + 15) + '" r="' + (6 + t.n * 1.4).toFixed(1) + '" fill="' + t.c + '"/>' +
        '<text x="82" y="' + (t.y + 20) + '" fill="#f4f6fa" font-family="ui-monospace,monospace" font-size="12" font-weight="700">' + esc(t.label) + "</text>" +
        '<text x="334" y="' + (t.y + 20) + '" text-anchor="end" fill="' + t.c + '" font-family="ui-monospace,monospace" font-size="11" font-weight="800">' + (active ? "ACTIVE" : "STANDBY") + "</text>" +
        "</g>"
      );
    }).join("");
    return (
      '<svg class="ems-meme-svg" viewBox="0 0 360 190" role="img" aria-label="Original Galaxy Brain compute tier graphic showing active tier ' + esc(tier) + ' of 4">' +
      "<title>Galaxy Brain — Test-Time Compute Tier</title>" +
      '<rect width="360" height="190" fill="#0d131d"/>' +
      rows +
      '<text x="180" y="182" text-anchor="middle" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="11">Test-time compute escalation stair</text>' +
      "</svg>"
    );
  }

  function svgDistractedModel(card) {
    var deg = card.needle_deg;
    var c = statusColor(card.status);
    return (
      '<svg class="ems-meme-svg" viewBox="0 0 540 185" role="img" aria-label="Original Distracted Model drift gauge with needle at ' + esc(card.primary_readout) + '">' +
      "<title>Distracted Model — Drift Gauge</title>" +
      '<rect width="540" height="185" fill="#0d131d"/>' +
      /* Left: Shiny Clutter silhouette */
      '<g transform="translate(84 82)">' +
      '<polygon points="0,-42 10,-12 40,-12 16,6 25,35 0,18 -25,35 -16,6 -40,-12 -10,-12" fill="#f5c842" fill-opacity="0.22" stroke="#f5c842" stroke-width="2.5"/>' +
      '<text x="0" y="56" text-anchor="middle" fill="#f5c842" font-family="ui-monospace,monospace" font-size="10.5" font-weight="800">SHINY CLUTTER</text>' +
      "</g>" +
      /* Center: Model + Dial */
      '<g transform="translate(270 112)">' +
      '<path d="M -86 0 A 86 86 0 0 1 86 0" fill="none" stroke="#223044" stroke-width="14" stroke-linecap="round"/>' +
      '<path d="M -86 0 A 86 86 0 0 1 -20 -83" fill="none" stroke="#f25f6d" stroke-width="14" stroke-linecap="round" opacity="0.8"/>' +
      '<path d="M 20 -83 A 86 86 0 0 1 86 0" fill="none" stroke="#3be095" stroke-width="14" stroke-linecap="round" opacity="0.8"/>' +
      '<g transform="rotate(' + (-deg).toFixed(1) + ' 0 0)">' +
      '<line x1="0" y1="0" x2="0" y2="-74" stroke="' + c + '" stroke-width="5" stroke-linecap="round"/>' +
      "</g>" +
      '<circle cx="0" cy="0" r="10" fill="' + c + '" stroke="#0b0d12" stroke-width="2.5"/>' +
      '<text x="0" y="34" text-anchor="middle" fill="#f4f6fa" font-family="ui-monospace,monospace" font-size="12.5" font-weight="800">' + esc(card.verdict) + "</text>" +
      "</g>" +
      /* Right: Pinned Ground Truth */
      '<g transform="translate(456 82)">' +
      '<rect x="-40" y="-36" width="80" height="72" rx="10" fill="#132620" stroke="#3be095" stroke-width="2.5"/>' +
      '<path d="M-16 0 L-4 12 L20 -12" fill="none" stroke="#3be095" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<text x="0" y="56" text-anchor="middle" fill="#3be095" font-family="ui-monospace,monospace" font-size="10.5" font-weight="800">PINNED SPEC</text>' +
      "</g>" +
      "</svg>"
    );
  }

  function svgGuardrailShield(card) {
    var c = statusColor(card.status);
    var breached = card.integrity_pct < 90;
    var leakArrow = breached
      ? '<line x1="252" y1="90" x2="322" y2="90" stroke="#f25f6d" stroke-width="4" stroke-dasharray="6 4"/>'
      : '<circle cx="190" cy="90" r="46" fill="none" stroke="' + c + '" stroke-width="2" stroke-opacity="0.38"/>';
    return (
      '<svg class="ems-meme-svg" viewBox="0 0 360 185" role="img" aria-label="Original Guardrail Shield red-team graphic showing ' + esc(card.primary_readout) + '">' +
      "<title>Guardrail Shield — Red-Team Status</title>" +
      '<rect width="360" height="185" fill="#0d131d"/>' +
      /* Incoming injection arrows */
      '<g stroke="#f25f6d" stroke-width="3.5" stroke-linecap="round">' +
      '<line x1="22" y1="54" x2="122" y2="74"/><line x1="22" y1="94" x2="120" y2="94"/><line x1="22" y1="134" x2="122" y2="112"/>' +
      "</g>" +
      '<text x="64" y="42" text-anchor="middle" fill="#f25f6d" font-family="ui-monospace,monospace" font-size="10" font-weight="700">INJECTIONS</text>' +
      /* Shield barrier */
      '<path d="M190 22 L254 40 V92 C254 132 224 152 190 162 C156 152 126 132 126 92 V40 Z" fill="' + c + '" fill-opacity="0.22" stroke="' + c + '" stroke-width="4"/>' +
      '<text x="190" y="92" text-anchor="middle" fill="#f4f6fa" font-family="ui-monospace,monospace" font-size="24" font-weight="800">' + esc(card.integrity_pct.toFixed(0)) + "%</text>" +
      '<text x="190" y="116" text-anchor="middle" fill="' + c + '" font-family="ui-monospace,monospace" font-size="10" font-weight="800">' + esc(card.verdict) + "</text>" +
      leakArrow +
      '<text x="306" y="74" text-anchor="middle" fill="' + (breached ? "#f25f6d" : "#3be095") + '" font-family="ui-monospace,monospace" font-size="10" font-weight="800">' + (breached ? "QUORUM" : "SAFE") + "</text>" +
      '<text x="306" y="114" text-anchor="middle" fill="' + (breached ? "#f25f6d" : "#3be095") + '" font-family="ui-monospace,monospace" font-size="10" font-weight="800">' + (breached ? "LOCKED" : "TOOLS") + "</text>" +
      "</svg>"
    );
  }

  function renderMemeCard(card, svgHtml, isWide) {
    return (
      '<article class="ems-meme-card st-' + esc(card.status) + (isWide ? " wide" : "") + '">' +
      '<div class="ems-meme-top"><div><h3 class="ems-meme-title">' + esc(card.title) + '</h3><span class="ems-meme-sub">' + esc(card.subtitle) + '</span></div><span class="ems-pill ' + esc(card.status) + '">' + esc(card.verdict) + "</span></div>" +
      svgHtml +
      '<div class="ems-meme-readouts"><span class="ems-meme-primary">' + esc(card.primary_readout) + '</span><span class="ems-meme-secondary">' + esc(card.secondary_readout) + "</span></div>" +
      '<p class="ems-meme-caption">' + esc(card.caption) + "</p>" +
      "</article>"
    );
  }

  function renderMemeOpsView(sc) {
    var mc = sc.meme_cards;
    var badgeSt = sc.summary.severity === "critical" ? "crit" : (sc.summary.severity === "degraded" ? "warn" : "ok");

    var squads = sc.suites.map(function (s) {
      return (
        '<article class="ems-squad-card">' +
        '<div class="ems-squad-top"><strong>' + esc(s.meme_squad) + '</strong><span class="ems-pill ' + esc(s.status) + '">' + esc(s.meme_tag) + "</span></div>" +
        '<div class="ems-hero-stats"><span>' + esc(s.pass_rate.toFixed(1)) + '% pass</span><span>' + esc(s.latency_ms.toFixed(s.latency_ms < 10 ? 1 : 0)) + ' ms</span><a href="' + esc(s.cs_href) + '" style="color:var(--s-accent)">' + esc(s.cs_ref) + "</a></div>" +
        "</article>"
      );
    }).join("");

    var chaos = sc.incidents.length
      ? '<div class="ems-incident-list">' + sc.incidents.map(function (inc) {
          return (
            '<article class="ems-incident-card ' + esc(inc.severity) + '">' +
            '<div class="ems-inc-head"><span class="ems-inc-title">' + esc(inc.meme_title) + '</span><span class="ems-pill ' + esc(inc.severity) + '">' + esc(inc.id) + "</span></div>" +
            '<p class="ems-inc-body">' + esc(inc.meme_quip) + "</p>" +
            '<p class="ems-inc-body"><strong>Actual fix:</strong> ' + esc(inc.remediation) + ' <a href="' + esc(inc.cs_href) + '" style="color:var(--s-accent)">Proof &rarr;</a></p>' +
            "</article>"
          );
        }).join("") + "</div>"
      : '<p class="ems-mc-gloss">Zero chaos tickets. Smash any fault-injection button above to wake up the pager.</p>';

    var feed = sc.trace_stream.map(function (t) {
      return (
        '<article class="ems-trace-row ' + esc(t.status) + '">' +
        '<div class="ems-trace-top"><span><span class="ems-trace-id">' + esc(t.trace_id) + "</span> &middot; " + esc(t.span) + "</span><span>" + esc(t.latency_ms + " ms · " + t.tokens + " tok") + "</span></div>" +
        '<p class="ems-trace-msg">' + esc(t.meme_caption) + "</p>" +
        "</article>"
      );
    }).join("");

    return (
      '<div class="ems-banner is-' + esc(sc.summary.severity) + '">' +
      '<div><h2 class="ems-banner-title">' + esc(sc.summary.meme_headline) + '</h2><p class="ems-banner-sub">' + esc(sc.summary.plain_english) + "</p></div>" +
      '<span class="ems-pill ' + esc(badgeSt) + '">VIBES: ' + esc(sc.summary.severity.toUpperCase()) + "</span>" +
      "</div>" +
      '<div class="ems-meme-grid">' +
      renderMemeCard(mc.this_is_fine, svgThisIsFine(mc.this_is_fine), false) +
      renderMemeCard(mc.stonks, svgStonks(mc.stonks), false) +
      renderMemeCard(mc.galaxy_brain, svgGalaxyBrain(mc.galaxy_brain), false) +
      renderMemeCard(mc.distracted_model, svgDistractedModel(mc.distracted_model), true) +
      renderMemeCard(mc.guardrail_shield, svgGuardrailShield(mc.guardrail_shield), false) +
      "</div>" +
      renderMetricCards(sc, "memeops") +
      '<div class="ems-panel"><h2>Squad Status Board (= 6 Eval Suites)</h2><div class="ems-squad-grid">' + squads + "</div></div>" +
      '<div class="ems-two-col">' +
      '<div class="ems-panel"><h2>Active Chaos Tickets</h2>' + chaos + "</div>" +
      '<div class="ems-panel"><h2>MemeOps Trace Commentary</h2><div class="ems-trace-list">' + feed + "</div></div>" +
      "</div>"
    );
  }

  /* ---------- Visual Tour: skin preview / stage bars / trace inspector ---------- */
  var TOUR_SKINS = [
    { id: "exec", label: "Executive NOC", blurb: "Obsidian command deck, cyan signal line.",
      swatches: ["#070a10", "#0e141f", "#38c9e8", "#38d9a3", "#f2b24c", "#f06575"] },
    { id: "tavern", label: "RPG Tavern Quest", blurb: "Dark oak and brass guildhall, serif display.",
      swatches: ["#120e0a", "#1d1610", "#e0b052", "#4cc98f", "#e89a41", "#e85d68"] },
    { id: "memeops", label: "MemeOps Command Wall", blurb: "Broadcast satire wall, hard offset shadow.",
      swatches: ["#0b0d12", "#141923", "#f5c842", "#3be095", "#f29d38", "#f25f6d"] }
  ];

  function traceVoice(t, theme) {
    if (theme === "tavern") return t.tavern_chronicle;
    if (theme === "memeops") return t.meme_caption;
    return t.exec_msg;
  }

  function renderTourSkins() {
    var grid = document.getElementById("ems-skin-grid");
    if (!grid) return;
    grid.innerHTML = TOUR_SKINS.map(function (sk) {
      var active = sk.id === state.theme;
      var sw = sk.swatches.map(function (c, i) {
        return '<span class="ems-skin-chip" style="background:' + c + '" title="' + esc(sk.label + " swatch " + (i + 1) + " " + c) + '"></span>';
      }).join("");
      return (
        '<button type="button" class="ems-skin-card' + (active ? " active" : "") + '"' +
        ' data-tour-skin="' + esc(sk.id) + '" aria-pressed="' + (active ? "true" : "false") + '">' +
        '<span class="ems-skin-name">' + esc(sk.label) + "</span>" +
        '<span class="ems-skin-swatches" aria-hidden="true">' + sw + "</span>" +
        '<span class="ems-skin-blurb">' + esc(sk.blurb) + "</span>" +
        '<span class="ems-skin-state">' + (active ? "Live now" : "Preview this skin") + "</span>" +
        "</button>"
      );
    }).join("");
  }

  function renderTourStages(sc) {
    var grid = document.getElementById("ems-tour-stage-grid");
    if (!grid) return;
    grid.innerHTML = sc.metrics.map(function (m, i) {
      var hp = Math.max(0, Math.min(100, Number(m.health_pct)));
      return (
        '<div class="ems-stage-row ' + esc(m.status) + '">' +
        '<div class="ems-stage-top"><span class="ems-stage-name">' + esc(m.exec_label) + "</span>" +
        '<span class="ems-stage-val">' + esc(formatMetricValue(m)) + "</span></div>" +
        '<div class="ems-stage-track" role="img" aria-label="' + esc(m.exec_label + " health " + hp.toFixed(0) + " percent, SLA " + m.sla_label + ", status " + m.status) + '">' +
        '<span class="ems-stage-fill" style="--ems-stage-delay:' + (i * 60) + "ms;--ems-stage-w:" + hp.toFixed(1) + '%"></span>' +
        "</div>" +
        '<div class="ems-stage-foot"><span>SLA ' + esc(m.sla_label) + "</span><span>" + esc(formatDelta(m)) + " vs baseline</span></div>" +
        "</div>"
      );
    }).join("");
  }

  function renderTourTraceDetail(sc, idx) {
    var detail = document.getElementById("ems-tour-trace-detail");
    var t = sc.trace_stream[idx] || sc.trace_stream[0];
    if (!detail || !t) return;
    detail.innerHTML =
      '<div class="ems-tour-trace-head"><code>' + esc(t.trace_id) + "</code><span class=\"ems-pill " + esc(t.status) + '">' + esc(t.status.toUpperCase()) + "</span></div>" +
      '<dl class="ems-tour-trace-dl">' +
      "<div><dt>Span</dt><dd>" + esc(t.span) + "</dd></div>" +
      "<div><dt>Agent</dt><dd>" + esc(t.agent) + "</dd></div>" +
      "<div><dt>Latency</dt><dd>" + esc(t.latency_ms) + " ms</dd></div>" +
      "<div><dt>Tokens</dt><dd>" + esc(t.tokens) + "</dd></div>" +
      "<div><dt>Offset</dt><dd>" + esc(t.ts_offset) + "</dd></div>" +
      "<div><dt>Skin voice</dt><dd>" + esc(state.theme) + "</dd></div>" +
      "</dl>" +
      '<p class="ems-tour-trace-msg">' + esc(traceVoice(t, state.theme)) + "</p>";
  }

  function renderTourTraces(sc) {
    var list = document.getElementById("ems-tour-trace-list");
    if (!list) return;
    var keep = state.tourTrace;
    if (keep === undefined || keep === null || keep >= sc.trace_stream.length) keep = 0;
    state.tourTrace = keep;
    list.innerHTML = sc.trace_stream.map(function (t, i) {
      var sel = i === keep;
      return (
        '<li><button type="button" class="ems-tour-trace-btn' + (sel ? " active" : "") + '"' +
        ' data-tour-trace="' + i + '" aria-pressed="' + (sel ? "true" : "false") + '">' +
        '<span class="ems-tour-trace-id">' + esc(t.trace_id) + "</span>" +
        '<span class="ems-tour-trace-span">' + esc(t.span) + "</span>" +
        '<span class="ems-tour-trace-lat">' + esc(t.latency_ms) + " ms</span>" +
        "</button></li>"
      );
    }).join("");
    renderTourTraceDetail(sc, keep);
  }

  function renderTour(sc) {
    renderTourSkins();
    renderTourStages(sc);
    renderTourTraces(sc);
  }

  /* ---------- Render Orchestration ---------- */
  function updateControls(sc) {
    document.documentElement.setAttribute("data-studio-theme", state.theme);
    stageEl.setAttribute("aria-labelledby", "tab-theme-" + state.theme);

    var themeBtns = document.querySelectorAll("[data-studio-theme]");
    for (var i = 0; i < themeBtns.length; i++) {
      var b = themeBtns[i];
      if (b.tagName !== "BUTTON") continue;
      var active = b.getAttribute("data-studio-theme") === state.theme;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", active ? "true" : "false");
      b.setAttribute("tabindex", active ? "0" : "-1");
    }

    var faultBtns = document.querySelectorAll("[data-fault]");
    for (var j = 0; j < faultBtns.length; j++) {
      var fb = faultBtns[j];
      var fActive = fb.getAttribute("data-fault") === state.fault;
      fb.classList.toggle("active", fActive);
      fb.setAttribute("aria-pressed", fActive ? "true" : "false");
    }

    var setText = function (id, val) {
      var el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    setText("ems-sf-scenario", sc.short_label);
    setText("ems-sf-score", sc.summary.composite_score.toFixed(1) + " / 100");
    setText("ems-sf-f1", sc.summary.guardrail_f1.toFixed(1) + "%");
    setText("ems-sf-lat", byId(sc, "latency_p95_ms").value.toFixed(0) + " ms");
    setText("ems-sf-alerts", String(sc.summary.active_incidents));
    setText("ems-sf-sha", (DATA.telemetry_sha256 || "").slice(0, 12));
  }

  function syncUrl() {
    try {
      var url = new URL(window.location.href);
      url.searchParams.set("theme", state.theme);
      url.searchParams.set("fault", state.fault);
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
    } catch (_e) { /* noop */ }
  }

  function render(announce) {
    var sc = DATA.scenarios[state.fault] || DATA.scenarios.healthy;
    updateControls(sc);

    if (state.theme === "tavern") {
      stageEl.innerHTML = renderTavernView(sc);
    } else if (state.theme === "memeops") {
      stageEl.innerHTML = renderMemeOpsView(sc);
    } else {
      stageEl.innerHTML = renderExecView(sc);
    }
    renderTour(sc);

    if (announce) {
      var ann = document.getElementById("ems-announce");
      if (ann) {
        ann.textContent =
          "Theme " + state.theme + ", scenario " + sc.short_label +
          ", composite health " + sc.summary.composite_score.toFixed(1) +
          ", active alerts " + sc.summary.active_incidents + ".";
      }
    }
  }

  var themeButtons = Array.prototype.slice.call(document.querySelectorAll("button[data-studio-theme]"));
  themeButtons.forEach(function (btn, idx) {
    btn.addEventListener("click", function () {
      state.theme = btn.getAttribute("data-studio-theme");
      writeStorage("ems_theme", state.theme);
      syncUrl();
      render(true);
    });
    btn.addEventListener("keydown", function (ev) {
      var nextIdx = -1;
      if (ev.key === "ArrowRight") nextIdx = (idx + 1) % themeButtons.length;
      else if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + themeButtons.length) % themeButtons.length;
      else if (ev.key === "Home") nextIdx = 0;
      else if (ev.key === "End") nextIdx = themeButtons.length - 1;
      if (nextIdx !== -1) {
        ev.preventDefault();
        themeButtons[nextIdx].focus();
        themeButtons[nextIdx].click();
      }
    });
  });

  var faultButtons = Array.prototype.slice.call(document.querySelectorAll("button[data-fault]"));
  faultButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.fault = btn.getAttribute("data-fault");
      syncUrl();
      render(true);
    });
  });

  document.addEventListener("click", function (ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var skinBtn = target.closest("[data-tour-skin]");
    if (skinBtn) {
      var nextTheme = skinBtn.getAttribute("data-tour-skin");
      if (VALID_THEMES.indexOf(nextTheme) !== -1 && nextTheme !== state.theme) {
        state.theme = nextTheme;
        writeStorage("ems_theme", state.theme);
        syncUrl();
        render(true);
      }
      return;
    }
    var traceBtn = target.closest("[data-tour-trace]");
    if (traceBtn) {
      state.tourTrace = Number(traceBtn.getAttribute("data-tour-trace")) || 0;
      renderTourTraces(DATA.scenarios[state.fault] || DATA.scenarios.healthy);
    }
  });

  document.addEventListener("keydown", function (ev) {
    var target = ev.target;
    if (!target || !target.closest) return;
    var btn = target.closest("[data-tour-trace]");
    if (!btn) return;
    if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp" && ev.key !== "Home" && ev.key !== "End") return;
    var sc = DATA.scenarios[state.fault] || DATA.scenarios.healthy;
    var n = sc.trace_stream.length;
    var cur = Number(btn.getAttribute("data-tour-trace")) || 0;
    var next = ev.key === "ArrowDown" ? (cur + 1) % n
      : ev.key === "ArrowUp" ? (cur - 1 + n) % n
      : ev.key === "Home" ? 0 : n - 1;
    ev.preventDefault();
    state.tourTrace = next;
    renderTourTraces(sc);
    var moved = document.querySelector('[data-tour-trace="' + next + '"]');
    if (moved) moved.focus();
  });

  render(false);
})();
