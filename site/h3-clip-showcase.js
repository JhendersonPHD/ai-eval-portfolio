/* Wave 77 (mm2) — H3 clip showcase shelf + storyboard player.
 * Zero-CDN, strict L3 SFW. Reads window.H3_SHOWCASE_DATA; all video/poster
 * assets are local. Poster failure or missing MP4 shows an inline fallback.
 */
(function () {
  "use strict";
  var D = window.H3_SHOWCASE_DATA;
  if (!D || !Array.isArray(D.clips)) return;
  var grid = document.getElementById("hs-grid");
  var search = document.getElementById("hs-search");
  var count = document.getElementById("hs-count");
  var chips = Array.prototype.slice.call(document.querySelectorAll(".hs-chip[data-filter]"));
  var durChips = Array.prototype.slice.call(document.querySelectorAll(".hs-chip[data-dur]"));
  var state = { filter: "all", dur: "all", query: "", tool: null, beat: 0, playing: false, timer: null };
  var player = document.getElementById("hs-player");
  var beatsEl = document.getElementById("hs-beats");
  var detailEl = document.getElementById("hs-beat-detail");
  var sourceEl = document.getElementById("hs-source");
  var progressEl = document.getElementById("hs-progress");
  var playBtn = document.getElementById("hs-play");
  var restartBtn = document.getElementById("hs-restart");
  var titleEl = document.getElementById("hs-player-title");
  var metaEl = document.getElementById("hs-player-meta");
  var kindEl = document.getElementById("hs-player-kind");
  var KIND_LABEL = { "h3-12s": "12s H3 hook", "explainer-30s": "30s explainer MP4", "storyboard-only": "Storyboard only", "promo-preview": "12s H3 promo preview" };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function humanBytes(n) {
    if (!n) return "—";
    return n >= 1048576 ? (n / 1048576).toFixed(2) + " MB" : Math.round(n / 1024) + " KB";
  }
  function clipFor(tool) {
    for (var i = 0; i < D.clips.length; i++) if (D.clips[i].tool_id === tool) return D.clips[i];
    return null;
  }
  function durBucket(c) {
    if (c.duration_s == null) return "slot";
    return Math.round(c.duration_s) === 12 ? "12s" : "30s";
  }
  function matches(c) {
    if (state.filter !== "all" && c.kind !== state.filter) return false;
    if (state.dur !== "all" && durBucket(c) !== state.dur) return false;
    var q = state.query.trim().toLowerCase();
    if (!q) return true;
    return (c.tool_id + " " + c.title + " " + c.description + " " + c.storyboard.title + " " + c.kind).toLowerCase().indexOf(q) !== -1;
  }

  function markPosterFailed(card) {
    card.setAttribute("data-poster-failed", "");
    card.setAttribute("data-fallback", "poster");
    var fb = card.querySelector(".hs-fallback");
    var v = card.querySelector("video");
    var b = card.querySelector("[data-play]");
    if (fb) {
      fb.hidden = false;
      var note = fb.querySelector(".hs-fb-note");
      if (note) note.textContent = "Poster failed to load — fallback card shown.";
    }
    if (v) v.hidden = true;
    if (b) b.hidden = true;
  }
  function syncPlayBtn(v, b) {
    var playing = !v.paused && !v.ended;
    var title = b.getAttribute("data-title") || "clip";
    b.setAttribute("aria-pressed", playing ? "true" : "false");
    b.setAttribute("aria-label", (playing ? "Pause " : "Play ") + title + " clip");
    var glyph = b.querySelector("span");
    if (glyph) glyph.textContent = playing ? "⏸" : "▶";
  }
  function wirePlay(card) {
    var v = card.querySelector("video");
    var b = card.querySelector("[data-play]");
    if (!v || !b || b.getAttribute("data-wired")) return;
    b.setAttribute("data-wired", "1");
    b.addEventListener("click", function () {
      if (v.paused || v.ended) {
        var p = v.play();
        if (p && typeof p.catch === "function") p.catch(function () { syncPlayBtn(v, b); });
      } else {
        v.pause();
      }
    });
    ["play", "pause", "ended"].forEach(function (ev) {
      v.addEventListener(ev, function () { syncPlayBtn(v, b); });
    });
  }
  function probeCard(card) {
    var c = clipFor(card.getAttribute("data-tool"));
    if (!c) return;
    if (!c.poster || !c.mp4) {
      card.setAttribute("data-fallback", "slot");
      return;
    }
    var probe = new Image();
    probe.onerror = function () { markPosterFailed(card); };
    probe.src = card.getAttribute("data-poster") || c.poster;
  }

  function cardHtml(c) {
    var kindCls = c.kind === "h3-12s" ? "is-h3" : (c.kind === "storyboard-only" ? "is-slot" : (c.kind === "promo-preview" ? "is-promo" : ""));
    var hasSlot = !!(c.mp4 && c.poster);
    var fallback = '<div class="hs-fallback"' + (hasSlot ? " hidden" : "") + '>' +
      '<span class="hs-fallback-mark" aria-hidden="true">▶</span>' +
      '<b>' + esc(c.title) + '</b>' +
      '<span class="hs-fb-note">' + (hasSlot ? 'Poster fallback ready.' : 'MP4 slot pending — storyboard player ready.') + '</span>' +
      '<small>Strict L3 SFW · local asset only</small></div>';
    var playBtn = hasSlot
      ? '<button type="button" class="hs-play-btn" data-play data-title="' + esc(c.title) + '" aria-pressed="false" aria-label="Play ' + esc(c.title) + ' clip">' +
        '<span aria-hidden="true">▶</span></button>'
      : "";
    var media = hasSlot
      ? '<video controls preload="none" playsinline width="1280" height="720" poster="' + esc(c.poster) + '" aria-label="' + esc(c.title) + ' clip">' +
        '<source src="' + esc(c.mp4) + '" type="video/mp4">' +
        'Your browser cannot play this clip. <a href="' + esc(c.mp4) + '">Download MP4</a></video>' + playBtn + fallback
      : '<video controls preload="none" playsinline width="1280" height="720" hidden aria-label="' + esc(c.title) + ' clip (slot pending)"></video>' + fallback;
    var links = '<button type="button" class="hs-sb-btn" data-sb="' + esc(c.tool_id) + '">Storyboard</button>';
    if (c.mp4) links += '<a class="hs-link" href="' + esc(c.mp4) + '" download>MP4</a>';
    links += '<a class="hs-link" href="' + esc(c.deep_dive) + '">Deep dive</a>';
    return '<article class="hs-card" data-tool="' + esc(c.tool_id) + '" data-kind="' + esc(c.kind) + '" data-poster="' + esc(c.poster || "") + '"' +
      (hasSlot ? "" : ' data-fallback="slot"') + '>' +
      '<div class="hs-card-head"><span class="hs-tool">' + esc(c.tool_id) + '</span>' +
      '<span class="hs-kind ' + kindCls + '">' + esc(KIND_LABEL[c.kind] || c.kind) + '</span></div>' +
      '<div class="hs-media">' + media + '</div>' +
      '<div class="hs-body"><h2>' + esc(c.title) + '</h2><p>' + esc(c.description) + '</p>' +
      '<div class="hs-meta"><span>' + (c.duration_s ? esc(c.duration_s) + 's' : '12s storyboard') + '</span>' +
      '<span>' + (c.mp4 ? humanBytes(c.mp4_bytes) : 'slot pending') + '</span>' +
      '<span>' + esc(c.kind === "h3-12s" ? c.backend : (c.backend || "shelf storyboard")) + '</span></div>' +
      '<div class="hs-actions">' + links + '</div></div></article>';
  }

  function visibleClips() {
    return D.clips.filter(matches);
  }
  function render() {
    var vis = visibleClips();
    grid.innerHTML = vis.map(cardHtml).join("");
    count.textContent = "Showing " + vis.length + " of " + D.clips.length + " tools";
    if (!vis.length) {
      grid.innerHTML = '<p class="hs-count">No tool matches that filter. Clear the search or pick All.</p>';
    }
    Array.prototype.forEach.call(grid.querySelectorAll(".hs-card"), function (card) {
      var btn = card.querySelector("[data-sb]");
      if (btn) btn.addEventListener("click", function () { showStoryboard(btn.getAttribute("data-sb")); });
      wirePlay(card);
      if (!card.hasAttribute("data-fallback")) probeCard(card);
    });
  }

  function stopPlay() {
    if (state.timer) { clearInterval(state.timer); state.timer = null; }
    state.playing = false;
    if (playBtn) { playBtn.textContent = "▶ Play storyboard"; playBtn.setAttribute("aria-pressed", "false"); }
  }
  function paintBeat(idx) {
    var c = clipFor(state.tool);
    if (!c) return;
    var shots = c.storyboard.shots;
    state.beat = Math.max(0, Math.min(shots.length - 1, idx));
    Array.prototype.forEach.call(beatsEl.querySelectorAll(".hs-beat"), function (b) {
      var on = Number(b.getAttribute("data-beat")) === state.beat;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    var s = shots[state.beat];
    detailEl.innerHTML = '<h3>Beat ' + (s.shot || state.beat + 1) + ' / ' + shots.length + ' · ' + esc(s.role || "beat") + ' · ' + esc(s.window_s || "") + '</h3>' +
      '<p>' + esc(s.visual || "") + '</p>' +
      '<p class="hs-onscreen">On screen: ' + esc(s.on_screen || "") + '</p>' +
      (s.motion ? '<p>Motion: ' + esc(s.motion) + '</p>' : "");
    progressEl.style.width = Math.round(((state.beat + 1) / shots.length) * 100) + "%";
  }
  function showStoryboard(tool, scroll) {
    var c = clipFor(tool);
    if (!c) return;
    stopPlay();
    state.tool = tool;
    state.beat = 0;
    player.hidden = false;
    kindEl.textContent = "Storyboard player · " + (KIND_LABEL[c.kind] || c.kind);
    titleEl.textContent = c.title + " — " + c.storyboard.title;
    metaEl.textContent = c.storyboard.slug + " · " + c.storyboard.source + " · " + c.storyboard.shots.length + " beats";
    var shots = c.storyboard.shots;
    beatsEl.innerHTML = shots.map(function (s, i) {
      return '<button type="button" class="hs-beat" role="tab" data-beat="' + i + '" aria-selected="' + (i === 0 ? "true" : "false") + '">' +
        '<b>#' + (s.shot || i + 1) + ' · ' + esc(s.window_s || "") + '</b>' +
        '<span>' + esc(s.role || "") + '</span><span>' + esc((s.on_screen || "").slice(0, 46)) + '</span></button>';
    }).join("");
    Array.prototype.forEach.call(beatsEl.querySelectorAll(".hs-beat"), function (b) {
      b.addEventListener("click", function () { stopPlay(); paintBeat(Number(b.getAttribute("data-beat"))); });
    });
    sourceEl.textContent = "Storyboard source: " + c.storyboard.source + " · clip slot: " + (c.mp4 || "storyboard-only (no rendered MP4 yet)") + " · strict L3 SFW.";
    paintBeat(0);
    if (scroll) player.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function togglePlay() {
    if (!state.tool) return;
    if (state.playing) { stopPlay(); return; }
    state.playing = true;
    playBtn.textContent = "⏸ Pause storyboard";
    playBtn.setAttribute("aria-pressed", "true");
    state.timer = setInterval(function () {
      var c = clipFor(state.tool);
      var n = c.storyboard.shots.length;
      if (state.beat >= n - 1) {
        stopPlay();
        progressEl.style.width = "100%";
        return;
      }
      paintBeat(state.beat + 1);
    }, 1400);
  }

  // Roving tabindex: one tab stop per radio-like chip group; Left/Right (and
  // Up/Down, Home, End) move focus AND activate, so aria-pressed tracks the
  // arrow key exactly as it tracks a click (W3C APG toolbar/radio pattern).
  function wireChipGroup(list, key, apply) {
    if (!list.length) return;
    function sync() {
      var stop = list.filter(function (x) { return x.getAttribute("aria-pressed") === "true"; })[0] || list[0];
      list.forEach(function (x) { x.tabIndex = x === stop ? 0 : -1; });
    }
    list.forEach(function (chip) {
      chip.addEventListener("click", function () {
        apply(chip.getAttribute(key));
        list.forEach(function (x) {
          var on = x === chip;
          x.classList.toggle("is-active", on);
          x.setAttribute("aria-pressed", on ? "true" : "false");
        });
        sync();
        render();
      });
      chip.addEventListener("keydown", function (ev) {
        var i = list.indexOf(chip), n = list.length, t = null;
        if (ev.key === "ArrowRight" || ev.key === "ArrowDown") t = list[(i + 1) % n];
        else if (ev.key === "ArrowLeft" || ev.key === "ArrowUp") t = list[(i - 1 + n) % n];
        else if (ev.key === "Home") t = list[0];
        else if (ev.key === "End") t = list[n - 1];
        if (!t) return;
        ev.preventDefault();
        t.focus();
        t.click();
      });
    });
    sync();
  }
  wireChipGroup(chips, "data-filter", function (v) { state.filter = v; });
  wireChipGroup(durChips, "data-dur", function (v) { state.dur = v; });
  if (search) search.addEventListener("input", function () { state.query = search.value; render(); });
  if (playBtn) playBtn.addEventListener("click", togglePlay);
  if (restartBtn) restartBtn.addEventListener("click", function () { stopPlay(); paintBeat(0); });

  document.getElementById("hs-count-tools").textContent = String(D.counts.tools);
  document.getElementById("hs-count-h3").textContent = String(D.counts.h3_12s);
  document.getElementById("hs-count-mp4").textContent = String(D.clips.filter(function (c) { return !!c.mp4; }).length);
  var promoBadge = document.getElementById("hs-count-promo");
  if (promoBadge) promoBadge.textContent = String(D.counts.promo_preview || 0);
  render();
  if (D.clips.length) showStoryboard(D.clips[0].tool_id, false);

  window.H3_SHOWCASE = {
    state: state,
    render: render,
    showStoryboard: showStoryboard,
    paintBeat: paintBeat,
    probeCard: probeCard,
    markPosterFailed: markPosterFailed,
    safeText: esc
  };
})();
