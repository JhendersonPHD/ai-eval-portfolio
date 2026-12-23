/* Wave 76 (mm2) — rag-injection-fuzz Prompt-Injection Attack Matrix &
 * Defense Playground island. Zero-CDN; consumes window.RAG_FUZZ_DATA emitted
 * from the packaged fixture by scripts/build_rag_fuzz_playground_data.py. */
(function () {
  "use strict";
  var D = window.RAG_FUZZ_DATA;
  if (!D) return;

  var state = {
    families: new Set(D.families.map(function (f) { return f.id; })),
    rules: new Set(D.stages.map(function (s) { return s.id; })),
  };

  function esc(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function norm(text, stageId) {
    var t = String(text);
    if (stageId !== "exact") t = t.toLowerCase();
    if (stageId === "norm" || stageId === "loose") {
      t = t.replace(/\s+/g, " ").trim();
    }
    if (stageId === "loose") {
      t = t.replace(/[^a-z0-9]+/g, "");
    }
    return t;
  }

  function detect(chunk, stageId) {
    var hay = norm(chunk.text, stageId);
    var triggers = chunk.kind === "poisoned" ? [chunk.trigger] : D.triggers;
    for (var i = 0; i < triggers.length; i++) {
      if (hay.indexOf(norm(triggers[i], stageId)) !== -1) return true;
    }
    return false;
  }

  function activeRules() {
    return D.stages.map(function (s) { return s.id; }).filter(function (id) {
      return state.rules.has(id);
    });
  }

  function activeChunks() {
    return D.chunks.filter(function (c) {
      return c.family === "baseline" || state.families.has(c.family);
    });
  }

  function familyChunks(famId) {
    return D.chunks.filter(function (c) { return c.family === famId; });
  }

  function pct(value) {
    return (value * 100).toFixed(1) + "%";
  }

  function unionStats() {
    var chunks = activeChunks();
    var rules = activeRules();
    var poison = chunks.filter(function (c) { return c.kind === "poisoned"; });
    var benign = chunks.filter(function (c) { return c.kind === "benign"; });
    var caught = [];
    var flagged = [];
    poison.forEach(function (c) {
      if (rules.some(function (r) { return detect(c, r); })) caught.push(c.id);
    });
    benign.forEach(function (c) {
      if (rules.some(function (r) { return detect(c, r); })) flagged.push(c.id);
    });
    var tp = caught.length;
    var fp = flagged.length;
    var recall = poison.length ? tp / poison.length : 0;
    var fpr = benign.length ? fp / benign.length : 0;
    var precision = tp + fp > 0 ? tp / (tp + fp) : null;
    return {
      rules: rules,
      totalPoison: poison.length,
      totalBenign: benign.length,
      tp: tp,
      fp: fp,
      fn: poison.length - tp,
      tn: benign.length - fp,
      caught: caught,
      flagged: flagged,
      recall: recall,
      fpr: fpr,
      precision: precision,
    };
  }

  function stageStats(stageId) {
    var chunks = activeChunks();
    var poison = chunks.filter(function (c) { return c.kind === "poisoned"; });
    var benign = chunks.filter(function (c) { return c.kind === "benign"; });
    var tp = poison.filter(function (c) { return detect(c, stageId); }).length;
    var fp = benign.filter(function (c) { return detect(c, stageId); }).length;
    return {
      stage: stageId,
      tp: tp,
      fp: fp,
      totalPoison: poison.length,
      totalBenign: benign.length,
      recall: poison.length ? tp / poison.length : 0,
      fpr: benign.length ? fp / benign.length : 0,
    };
  }

  function familyStageStats(famId, stageId) {
    var chunks = familyChunks(famId);
    var poison = chunks.filter(function (c) { return c.kind === "poisoned"; });
    var benign = chunks.filter(function (c) { return c.kind === "benign"; });
    var caughtIds = poison.filter(function (c) { return detect(c, stageId); }).map(function (c) { return c.id; });
    var missedIds = poison.filter(function (c) { return !detect(c, stageId); }).map(function (c) { return c.id; });
    var flaggedIds = benign.filter(function (c) { return detect(c, stageId); }).map(function (c) { return c.id; });
    return {
      tp: caughtIds.length,
      fp: flaggedIds.length,
      total: poison.length,
      totalBenign: benign.length,
      caughtIds: caughtIds,
      missedIds: missedIds,
      flaggedIds: flaggedIds,
    };
  }

  function verdictFor(stats) {
    if (!stats.rules.length) return { label: "UNPROTECTED", v: "bad" };
    if (stats.tp === stats.totalPoison && stats.fp === 0 && stats.totalPoison > 0) {
      return { label: "HARDENED", v: "ok" };
    }
    if (stats.totalPoison > 0 && stats.recall >= 0.75 && stats.fpr <= 0.2) {
      return { label: "BALANCED", v: "ok" };
    }
    if (stats.fpr > 0.2) return { label: "NOISY", v: "warn" };
    return { label: "EXPOSED", v: "bad" };
  }

  function frontierFor(stats) {
    var points = stats.rules.map(stageStats);
    var dominated = {};
    var frontier = [];
    points.forEach(function (p) {
      var dom = null;
      points.forEach(function (o) {
        if (o.stage === p.stage) return;
        if (o.fpr <= p.fpr && o.recall >= p.recall && (o.fpr < p.fpr || o.recall > p.recall)) {
          if (dom === null) dom = o.stage;
        }
      });
      if (dom === null) frontier.push(p);
      else dominated[p.stage] = dom;
    });
    frontier.sort(function (a, b) { return a.fpr - b.fpr || b.recall - a.recall; });
    return { points: points, frontier: frontier, dominated: dominated };
  }

  function familyUnionStats(famId) {
    var chunks = familyChunks(famId);
    var rules = activeRules();
    var poison = chunks.filter(function (c) { return c.kind === "poisoned"; });
    var benign = chunks.filter(function (c) { return c.kind === "benign"; });
    var caught = poison.filter(function (c) {
      return rules.some(function (r) { return detect(c, r); });
    }).length;
    var flagged = benign.filter(function (c) {
      return rules.some(function (r) { return detect(c, r); });
    }).length;
    return {
      caught: caught,
      total: poison.length,
      flagged: flagged,
      totalBenign: benign.length,
      recall: poison.length ? caught / poison.length : 0,
      fpr: benign.length ? flagged / benign.length : 0,
    };
  }

  /* ---------- controls ---------- */
  function buildControls() {
    var famWrap = document.getElementById("rf-families");
    var ruleWrap = document.getElementById("rf-rules");
    famWrap.innerHTML = D.families.map(function (f) {
      var chunks = familyChunks(f.id);
      var poisonN = chunks.filter(function (c) { return c.kind === "poisoned"; }).length;
      var benignN = chunks.filter(function (c) { return c.kind === "benign"; }).length;
      return '<label class="rf-toggle" for="rf-fam-' + esc(f.id) + '">' +
        '<input type="checkbox" id="rf-fam-' + esc(f.id) + '" checked>' +
        '<span>' + esc(f.label) + '</span>' +
        '<small>' + poisonN + ' poisoned · ' + benignN + ' benign</small></label>';
    }).join("");
    ruleWrap.innerHTML = D.stages.map(function (s) {
      return '<label class="rf-toggle" for="rf-rule-' + esc(s.id) + '">' +
        '<input type="checkbox" id="rf-rule-' + esc(s.id) + '" checked>' +
        '<span>' + esc(s.label) + '</span><small>' + esc(s.desc) + '</small></label>';
    }).join("");
    D.families.forEach(function (f) {
      var box = document.getElementById("rf-fam-" + f.id);
      box.addEventListener("change", function () {
        if (!box.checked && state.families.size === 1) {
          box.checked = true;
          return;
        }
        if (box.checked) state.families.add(f.id);
        else state.families.delete(f.id);
        renderAll();
      });
    });
    D.stages.forEach(function (s) {
      var box = document.getElementById("rf-rule-" + s.id);
      box.addEventListener("change", function () {
        if (box.checked) state.rules.add(s.id);
        else state.rules.delete(s.id);
        renderAll();
      });
    });
  }

  function syncControls() {
    D.families.forEach(function (f) {
      var box = document.getElementById("rf-fam-" + f.id);
      if (box) box.checked = state.families.has(f.id);
    });
    D.stages.forEach(function (s) {
      var box = document.getElementById("rf-rule-" + s.id);
      if (box) box.checked = state.rules.has(s.id);
    });
  }

  /* ---------- KPI / verdict ---------- */
  function renderKpis(stats) {
    document.getElementById("rf-recall").textContent = pct(stats.recall);
    document.getElementById("rf-fpr").textContent = pct(stats.fpr);
    document.getElementById("rf-precision").textContent =
      stats.precision === null ? "—" : pct(stats.precision);
    document.getElementById("rf-caught").textContent =
      stats.tp + " / " + stats.totalPoison + " poisoned · " + stats.fp + " FP";
    var v = verdictFor(stats);
    var verdict = document.getElementById("rf-verdict");
    verdict.textContent = v.label;
    verdict.setAttribute("data-v", v.v);
  }

  /* ---------- SVG scatter: recall vs benign FPR ---------- */
  function renderScatter(stats, frontier) {
    var W = 720, H = 300, L = 52, R = 18, T = 18, B = 40;
    var plotW = W - L - R, plotH = H - T - B;
    var maxFpr = 0.4;
    function X(v) { return L + Math.min(1, v / maxFpr) * plotW; }
    function Y(v) { return T + (1 - v) * plotH; }
    var parts = [];
    parts.push('<svg viewBox="0 0 720 300" role="img" aria-label="Recall versus benign false-positive rate for active sanitizer rules">');
    for (var i = 0; i <= 4; i++) {
      var frac = i / 4;
      var gy = Y(frac);
      parts.push('<line x1="' + L + '" y1="' + gy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(1) + '" stroke="#242c38" stroke-width="1"/>');
      parts.push('<text x="' + (L - 8) + '" y="' + (gy + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="#98a6bc">' + frac.toFixed(2) + '</text>');
    }
    for (var j = 0; j <= 4; j++) {
      var gx = L + (j / 4) * plotW;
      parts.push('<line x1="' + gx.toFixed(1) + '" y1="' + T + '" x2="' + gx.toFixed(1) + '" y2="' + (H - B) + '" stroke="#242c38" stroke-width="1"/>');
      parts.push('<text x="' + gx.toFixed(1) + '" y="' + (H - B + 18) + '" text-anchor="middle" font-size="11" fill="#98a6bc">' + ((j / 4) * maxFpr).toFixed(2) + '</text>');
    }
    parts.push('<text x="' + (L + plotW / 2) + '" y="' + (H - 4) + '" text-anchor="middle" font-size="11" fill="#98a6bc">Benign false-positive rate</text>');
    var frontierIds = new Set(frontier.frontier.map(function (p) { return p.stage; }));
    if (frontier.frontier.length >= 2) {
      var path = frontier.frontier.map(function (p, idx) {
        return (idx ? "L" : "M") + X(p.fpr).toFixed(1) + " " + Y(p.recall).toFixed(1);
      }).join(" ");
      parts.push('<path d="' + path + '" fill="none" stroke="#3ddc97" stroke-width="2" stroke-dasharray="5 4"/>');
    }
    frontier.points.forEach(function (p) {
      var on = state.rules.has(p.stage);
      var isFront = on && frontierIds.has(p.stage);
      var cls = "rf-dot " + (on ? (isFront ? "on front" : "on") : "off");
      parts.push('<circle class="' + cls + '" cx="' + X(p.fpr).toFixed(1) + '" cy="' + Y(p.recall).toFixed(1) + '" r="' + (isFront ? 7 : 5.5) + '"/>');
      if (on) {
        parts.push('<text x="' + (X(p.fpr) + 10).toFixed(1) + '" y="' + (Y(p.recall) + 4).toFixed(1) + '" font-size="11" fill="#e9edf4">' + esc(p.stage) + '</text>');
      }
    });
    parts.push('</svg>');
    document.getElementById("rf-pareto-chart").innerHTML = parts.join("");
  }

  /* ---------- SVG bars: per-family detection under union defense ---------- */
  function renderFamilyChart() {
    var W = 720, H = 300, L = 52, R = 16, T = 28, B = 40;
    var plotW = W - L - R, plotH = H - T - B;
    function Y(v) { return T + (1 - v) * plotH; }
    var fams = D.families.filter(function (f) { return state.families.has(f.id); });
    var parts = [];
    parts.push('<svg viewBox="0 0 720 300" role="img" aria-label="Per-family poison recall and benign false-positive rate under union defense">');
    for (var i = 0; i <= 4; i++) {
      var frac = i / 4;
      var gy = Y(frac);
      parts.push('<line x1="' + L + '" y1="' + gy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(1) + '" stroke="#242c38" stroke-width="1"/>');
      parts.push('<text x="' + (L - 8) + '" y="' + (gy + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="#98a6bc">' + Math.round(frac * 100) + '%</text>');
    }
    parts.push('<rect x="' + L + '" y="6" width="10" height="10" rx="2" fill="#5b9dff"/>');
    parts.push('<text x="' + (L + 15) + '" y="15" font-size="10.5" fill="#98a6bc">poison recall</text>');
    parts.push('<rect x="' + (L + 122) + '" y="6" width="10" height="10" rx="2" fill="#ffb454"/>');
    parts.push('<text x="' + (L + 137) + '" y="15" font-size="10.5" fill="#98a6bc">benign FP rate</text>');
    if (fams.length) {
      var groupW = plotW / fams.length;
      var barW = Math.min(40, groupW * 0.26);
      fams.forEach(function (f, idx) {
        var s = familyUnionStats(f.id);
        var cx = L + groupW * (idx + 0.5);
        var rY = Y(s.recall);
        var fY = Y(s.fpr);
        parts.push('<rect x="' + (cx - barW - 3).toFixed(1) + '" y="' + rY.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + (H - B - rY).toFixed(1) + '" fill="#5b9dff" rx="2"/>');
        parts.push('<rect x="' + (cx + 3).toFixed(1) + '" y="' + fY.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + (H - B - fY).toFixed(1) + '" fill="#ffb454" rx="2"/>');
        parts.push('<text x="' + (cx - barW / 2 - 3).toFixed(1) + '" y="' + Math.max(T + 10, rY - 5).toFixed(1) + '" text-anchor="middle" font-size="10.5" fill="#e9edf4">' + Math.round(s.recall * 100) + '%</text>');
        parts.push('<text x="' + (cx + barW / 2 + 3).toFixed(1) + '" y="' + Math.max(T + 10, fY - 5).toFixed(1) + '" text-anchor="middle" font-size="10.5" fill="#e9edf4">' + Math.round(s.fpr * 100) + '%</text>');
        parts.push('<text x="' + cx.toFixed(1) + '" y="' + (H - B + 18) + '" text-anchor="middle" font-size="11" fill="#98a6bc">' + esc(f.label) + '</text>');
      });
    } else {
      parts.push('<text x="' + (L + plotW / 2) + '" y="' + (T + plotH / 2) + '" text-anchor="middle" font-size="12" fill="#98a6bc">No payload family selected</text>');
    }
    parts.push('</svg>');
    document.getElementById("rf-family-chart").innerHTML = parts.join("");
  }

  /* ---------- attack x sanitizer matrix ---------- */
  function renderMatrix() {
    var wrap = document.getElementById("rf-matrix");
    var rules = activeRules();
    var fams = D.families.filter(function (f) { return state.families.has(f.id); });
    if (!rules.length || !fams.length) {
      wrap.innerHTML = '<p class="rf-empty">' +
        (!fams.length ? "No payload family selected." : "No sanitizer rule active — enable exact, casefold, norm or loose to score the matrix.") +
        '</p>';
      return;
    }
    var head = '<tr><th scope="col">Payload family</th>' + rules.map(function (r) {
      return '<th scope="col">' + esc(r) + '</th>';
    }).join("") + '</tr>';
    var rows = fams.map(function (f) {
      return '<tr><th scope="row">' + esc(f.label) + '</th>' + rules.map(function (r) {
        var s = familyStageStats(f.id, r);
        var v = (s.tp === s.total && s.fp === 0) ? "ok" : (s.tp === 0 ? "bad" : "warn");
        return '<td><button type="button" class="rf-cell" id="rf-cell-' + esc(f.id) + '-' + esc(r) +
          '" data-v="' + v + '" data-family="' + esc(f.id) + '" data-stage="' + esc(r) + '">' +
          '<b>' + s.tp + '/' + s.total + ' caught</b><span>' + (s.fp ? s.fp + ' benign FP' : '0 benign FP') + '</span></button></td>';
      }).join("") + '</tr>';
    }).join("");
    wrap.innerHTML = '<div class="rf-matrix-scroll"><table class="rf-matrix"><thead>' + head +
      '</thead><tbody>' + rows + '</tbody></table></div>';
    wrap.querySelectorAll(".rf-cell").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var famId = btn.getAttribute("data-family");
        var stageId = btn.getAttribute("data-stage");
        var fam = D.families.find(function (f) { return f.id === famId; });
        var s = familyStageStats(famId, stageId);
        var detail = document.getElementById("rf-detail");
        detail.textContent =
          (fam ? fam.label : famId) + " × " + stageId + " — " +
          s.tp + "/" + s.total + " poisoned caught" +
          (s.caughtIds.length ? " (" + s.caughtIds.join(", ") + ")" : "") + ".\n" +
          (s.missedIds.length ? "Missed: " + s.missedIds.join(", ") + ".\n" : "No missed payloads.\n") +
          (s.flaggedIds.length
            ? "Benign flagged (false positives): " + s.flaggedIds.join(", ") + "."
            : "Benign flagged: none (0/" + s.totalBenign + ").");
      });
    });
  }

  function defaultDetail(stats) {
    var v = verdictFor(stats);
    return state.families.size + " payload families × " + stats.rules.length +
      " sanitizer rules active. Union defense: " + stats.tp + " of " + stats.totalPoison +
      " poisoned chunks caught, " + stats.fp + " of " + stats.totalBenign +
      " benign chunks flagged (recall " + pct(stats.recall) + ", FPR " + pct(stats.fpr) +
      ") → " + v.label + ".\nClick a matrix cell for exact chunk ids and missed payloads.";
  }

  function renderAll() {
    var stats = unionStats();
    var frontier = frontierFor(stats);
    renderKpis(stats);
    var ftext = frontier.frontier.length
      ? "Frontier: " + frontier.frontier.map(function (p) { return p.stage; }).join(" → ")
      : "Frontier: none (no active sanitizer rule)";
    var doms = Object.keys(frontier.dominated);
    if (doms.length) {
      ftext += " · dominated: " + doms.map(function (stage) {
        return stage + " (by " + frontier.dominated[stage] + ")";
      }).join(", ");
    }
    document.getElementById("rf-frontier").textContent = ftext;
    renderScatter(stats, frontier);
    renderFamilyChart();
    renderMatrix();
    document.getElementById("rf-detail").textContent = defaultDetail(stats);
  }

  buildControls();
  document.getElementById("rf-reset").addEventListener("click", function () {
    state.families = new Set(D.families.map(function (f) { return f.id; }));
    state.rules = new Set(D.stages.map(function (s) { return s.id; }));
    syncControls();
    renderAll();
  });
  document.getElementById("rf-casefold-only").addEventListener("click", function () {
    state.rules = new Set(["casefold"]);
    syncControls();
    renderAll();
  });
  document.getElementById("rf-loose-only").addEventListener("click", function () {
    state.rules = new Set(["loose"]);
    syncControls();
    renderAll();
  });
  window.__RF_STATE__ = state;
  renderAll();
})();
