/* Wave 74 — Occlusion-Curve & Latent-Collapse Explorer island.
 * Zero CDN, zero fetch: reads window.__JOC_SIM__ (site/joc-sim-data.js,
 * built by scripts/build_joc_sim_data.py from the real
 * oss-tools/jepa-occlusion-probe package). Namespace: .joc-* / #joc-*.
 *
 * The verdict mirror below re-derives the package's pass/warn/block
 * decision from the occlusion-end cosine and the RankMe ratio at the
 * USER's cosine thresholds; pin P4 cross-checks it against the committed
 * package verdicts for every session.
 */
(function () {
  "use strict";

  var SIM = window.__JOC_SIM__;
  if (!SIM) { return; }

  var SESS = SIM.sessions;
  var cur = 0;
  var selProbe = null;

  function $(id) { return document.getElementById(id); }
  function q2(v) { return Math.round(v * 100) / 100; }
  function fmt(v) { return v == null ? "--" : String(q2(v)); }

  function badge(dec) {
    return '<span class="joc-badge joc-badge-' + dec + '">' + dec + "</span>";
  }

  /* Mirror of jepa_occlusion_probe.model._model_decision: ratios fixed at
   * the session thresholds, cosine thresholds moved by the sliders. */
  function judge(s) {
    var pc = parseFloat($("joc-pc").value);
    var wc = parseFloat($("joc-wc").value);
    return s.models.map(function (m) {
      var pr = (m.ee != null && m.eb != null && m.eb !== 0) ? q2(m.ee / m.eb) : null;
      var dec;
      if (m.ce >= pc && (pr === null || pr >= s.t.pr)) { dec = "pass"; }
      else if (m.ce >= wc && (pr === null || pr >= s.t.wr)) { dec = "warn"; }
      else { dec = "block"; }
      return { label: m.label, dec: dec, pr: pr };
    });
  }

  function chart(id, xs, ys, yMax, yFmt) {
    var svg = $(id);
    var W = 560, H = 240, L = 46, R = 10, T = 12, B = 30;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var px = function (x) { return L + (x - 0) / (xs[1] - xs[0]) * (W - L - R); };
    var py = function (y) { return T + (1 - y / yMax) * (H - T - B); };
    var out = [];
    var i, g;
    for (i = 0; i <= 4; i++) {
      var gv = yMax * i / 4;
      out.push('<line x1="' + L + '" y1="' + py(gv) + '" x2="' + (W - R) +
        '" y2="' + py(gv) + '" class="joc-grid" stroke="#eee" stroke-width="1"/>');
      out.push('<text x="' + (L - 4) + '" y="' + (py(gv) + 3) +
        '" text-anchor="end">' + yFmt(gv) + "</text>");
    }
    for (g = 0; g < 2; g++) {
      out.push('<text x="' + px(g * 40) + '" y="' + (H - 10) +
        '" text-anchor="middle">' + (g * 40) + "</text>");
    }
    out.push('<text x="' + ((L + W - R) / 2) + '" y="' + (H - 1) +
      '" text-anchor="middle">occlusion %</text>');
    return { svg: svg, out: out, px: px, py: py, W: W, H: H, L: L, R: R, T: T, B: B };
  }

  function draw() {
    var s = SESS[cur];
    var labels = s.models.map(function (m) { return m.label; });
    var COLORS = ["#60a5fa", "#f87171", "#34d399", "#c084fc"];

    $("joc-stats").innerHTML =
      "<li>suite <b>" + s.suite + "</b></li>" +
      "<li>models <b>" + labels.length + "</b></li>" +
      "<li>probes <b>" + s.probes.length + "</b></li>" +
      "<li>package verdict " + badge(s.decision) + "</li>";

    var seg = $("joc-sess");
    seg.innerHTML = "";
    SESS.forEach(function (sess, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = sess.suite;
      b.setAttribute("aria-pressed", i === cur ? "true" : "false");
      b.addEventListener("click", function () {
        cur = i; selProbe = null; draw();
      });
      seg.appendChild(b);
    });

    var mod = $("joc-models");
    mod.innerHTML = "";
    labels.forEach(function (lab, i) {
      var l = document.createElement("label");
      var cb = document.createElement("input");
      cb.type = "checkbox"; cb.checked = true;
      cb.id = "joc-m-" + i;
      cb.addEventListener("change", function () {
        var g = $("joc-cos-g-" + i); var r = $("joc-rank-g-" + i);
        if (g) { g.style.display = cb.checked ? "" : "none"; }
        if (r) { r.style.display = cb.checked ? "" : "none"; }
      });
      l.appendChild(cb);
      l.appendChild(document.createTextNode(lab));
      mod.appendChild(l);
    });

    /* cosine curve */
    var c = chart("joc-cos", [0, 80], [0, 1], 1, function (v) { return v.toFixed(2); });
    c.out.push('<line x1="' + c.L + '" y1="' + c.py(s.t.pc) + '" x2="' + (c.W - c.R) +
      '" y2="' + c.py(s.t.pc) + '" stroke="#34d399" stroke-dasharray="5 4" stroke-width="1.5"/>');
    c.out.push('<text x="' + (c.W - c.R - 2) + '" y="' + (c.py(s.t.pc) - 3) +
      '" text-anchor="end" fill="#34d399">pass ' + s.t.pc.toFixed(2) + "</text>");
    c.out.push('<line x1="' + c.L + '" y1="' + c.py(s.t.wc) + '" x2="' + (c.W - c.R) +
      '" y2="' + c.py(s.t.wc) + '" stroke="#fbbf24" stroke-dasharray="5 4" stroke-width="1.5"/>');
    c.out.push('<text x="' + (c.W - c.R - 2) + '" y="' + (c.py(s.t.wc) - 3) +
      '" text-anchor="end" fill="#fbbf24">warn ' + s.t.wc.toFixed(2) + "</text>");
    labels.forEach(function (lab, i) {
      var pts = s.probes.filter(function (p) { return p.m === lab; });
      c.out.push('<g id="joc-cos-g-' + i + '">');
      c.out.push('<polyline fill="none" stroke="' + COLORS[i % 4] +
        '" stroke-width="2" points="' + pts.map(function (p) {
          return c.px(p.o) + "," + c.py(p.c);
        }).join(" ") + '"/>');
      pts.forEach(function (p) {
        var gi = s.probes.indexOf(p);
        c.out.push('<circle class="joc-pt" data-i="' + gi + '" cx="' + c.px(p.o) +
          '" cy="' + c.py(p.c) + '" r="4" fill="' + COLORS[i % 4] + '"/>');
      });
      c.out.push("</g>");
    });
    c.svg.innerHTML = c.out.join("");

    /* effective-rank curve */
    var rMax = 1;
    s.probes.forEach(function (p) { if (p.e != null && p.e > rMax) { rMax = p.e; } });
    rMax = Math.ceil(rMax * 1.15);
    var r = chart("joc-rank", [0, 80], [0, rMax], rMax, function (v) { return v.toFixed(1); });
    labels.forEach(function (lab, i) {
      var pts = s.probes.filter(function (p) { return p.m === lab && p.e != null; });
      if (!pts.length) { return; }
      r.out.push('<g id="joc-rank-g-' + i + '">');
      r.out.push('<polyline fill="none" stroke="' + COLORS[i % 4] +
        '" stroke-width="2" points="' + pts.map(function (p) {
          return r.px(p.o) + "," + r.py(p.e);
        }).join(" ") + '"/>');
      pts.forEach(function (p) {
        var gi = s.probes.indexOf(p);
        r.out.push('<circle class="joc-pt" data-i="' + gi + '" cx="' + r.px(p.o) +
          '" cy="' + r.py(p.e) + '" r="4" fill="' + COLORS[i % 4] + '"/>');
      });
      r.out.push("</g>");
    });
    r.svg.innerHTML = r.out.join("");

    Array.prototype.forEach.call(document.querySelectorAll(".joc-pt"), function (el) {
      el.addEventListener("click", function () {
        selProbe = parseInt(el.getAttribute("data-i"), 10);
        drawSpec();
      });
    });

    $("joc-pc").value = s.t.pc;
    $("joc-wc").value = s.t.wc;
    $("joc-pc-out").textContent = s.t.pc.toFixed(2);
    $("joc-wc-out").textContent = s.t.wc.toFixed(2);
    drawVerdict();
    drawSpec();
  }

  function drawVerdict() {
    var s = SESS[cur];
    var js = judge(s);
    $("joc-verdict").innerHTML = s.models.map(function (m, i) {
      var j = js[i];
      return "<li><b>" + m.label + "</b> " + badge(m.dec) +
        '<span class="joc-arrow">-> at your thresholds</span> ' + badge(j.dec) +
        "<span>rank_ratio " + fmt(j.pr) + " (gate " + s.t.pr.toFixed(2) +
        "/" + s.t.wr.toFixed(2) + ")</span></li>";
    }).join("");
  }

  function drawSpec() {
    var s = SESS[cur];
    var wrap = $("joc-spec");
    var info = $("joc-specinfo");
    if (selProbe == null) {
      wrap.innerHTML = "<i>click a curve point to inspect its spectrum</i>";
      info.innerHTML = "";
      return;
    }
    var p = s.probes[selProbe];
    if (!p.s) {
      wrap.innerHTML = "<i>" + p.id + ": no spectrum recorded</i>";
      info.innerHTML = "";
      return;
    }
    var mx = Math.max.apply(null, p.s);
    wrap.innerHTML = p.s.map(function (v) {
      return '<div class="joc-bar" style="height:' +
        Math.max(2, Math.round(v / mx * 100)) + '%" title="' + v + '"></div>';
    }).join("");
    info.innerHTML =
      "<li>probe <b>" + p.id + "</b></li>" +
      "<li>model <b>" + p.m + "</b></li>" +
      "<li>occlusion <b>" + p.o + "%</b></li>" +
      "<li>cosine <b>" + p.c.toFixed(2) + "</b></li>" +
      "<li>drift <b>" + p.d.toFixed(2) + "</b></li>" +
      "<li>RankMe eff_rank <b>" + (p.e == null ? "--" : p.e.toFixed(2)) + "</b></li>";
  }

  function boot() {
    if (!$("joc-sess")) { return; }
    $("joc-pc").addEventListener("input", function () {
      $("joc-pc-out").textContent = parseFloat($("joc-pc").value).toFixed(2);
      drawVerdict();
    });
    $("joc-wc").addEventListener("input", function () {
      $("joc-wc-out").textContent = parseFloat($("joc-wc").value).toFixed(2);
      drawVerdict();
    });
    draw();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else { boot(); }
})();