/* W332 (Wave 152): hover/focus chapter preview ticks beneath the video shells.
 *
 * Beat data comes from window.__VIDEO_CHAPTERS__ (site/video-chapters.js, built
 * by scripts/build_video_chapters.py). Every beat is real: the 30s explainers
 * carry no embedded MP4 chapters, so their beats are the renderer's own
 * scenes (30 s / n_scenes); the intro's are the eight chapters ffprobe reads out of the file.
 *
 * Accessibility contract — WCAG 2.2 SC 1.4.13 Content on Hover or Focus (AA):
 *   Dismissible  Esc closes the preview without moving hover or focus.
 *   Hoverable    The pointer may travel onto the preview panel itself.
 *   Persistent   Nothing auto-hides on a timer; the panel stays until the
 *                trigger loses hover/focus or the user presses Esc.
 * `title` tooltips would be exempt from 1.4.13 but are not used here: they are
 * not keyboard reachable and not stylable. Zero network calls, zero deps.
 */
(function () {
  "use strict";
  var DATA = window.__VIDEO_CHAPTERS__;
  if (!DATA) return;

  function fmt(sec) {
    var s = Math.max(0, Math.round(sec));
    return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2);
  }

  function lookup(video) {
    // Returns {beats, total} for any of the three host shapes: a .video-shell
    // explainer, a bare <video> on a standalone study page, or the JS-built
    // #intro-video.
    if (video.id === "intro-video") {
      var ib = DATA.intro;
      if (!ib || !ib.length) return null;
      return { beats: ib, total: ib[ib.length - 1].end };
    }
    var src = video.querySelector("source");
    var path = src ? src.getAttribute("src") : video.getAttribute("src");
    if (!path) return null;
    // ../media/videos/x.mp4 on case-study pages -> media/videos/x.mp4
    var norm = path.replace(/^(\.\.\/)+/, "");
    var reg = DATA.videos[norm];
    if (reg) {
      // W71: duration family law — total comes from the registry's own last beat
      // end, NOT a hardcoded 30. Byte-identical for the 30s family (its beats
      // end at 30.0); correct for any other duration (e.g. the 12s H3 hook).
      var lastBeat = reg.length ? reg[reg.length - 1].end : 30;
      return { beats: reg, total: lastBeat };
    }
    return null;
  }

  var seq = 0;
  // Every widget's hide(), so one document-level Esc handler can dismiss
  // whichever preview is open — including a pointer-only hover that never
  // moved keyboard focus into the widget.
  var closers = [];

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    for (var i = 0; i < closers.length; i++) closers[i]();
  });

  // Ticks go AFTER the shell, never inside it: .play-overlay is
  // position:absolute;inset:0 over the whole .video-shell, so anything inserted
  // between the <video> and the overlay would be both covered and unclickable,
  // and would also change the shell's child list that W326 measures.
  function anchorFor(video) {
    return video.closest(".video-shell") ||
           video.closest(".intro-player") ||
           video;
  }

  function build(video, anchor) {
    var found = lookup(video);
    if (!found || !found.beats.length) return;
    var beats = found.beats, total = found.total || 30;
    var id = "vch-" + (++seq);

    var wrap = document.createElement("div");
    wrap.className = "vch";
    wrap.id = id;

    // Decorative rail: tick marks at the real beat starts, proportional to the
    // running time. aria-hidden because the buttons below carry the same data.
    var rail = document.createElement("span");
    rail.className = "vch-rail";
    rail.setAttribute("aria-hidden", "true");
    beats.forEach(function (b) {
      var tick = document.createElement("i");
      tick.className = "vch-tick";
      tick.style.left = ((b.t / total) * 100).toFixed(2) + "%";
      rail.appendChild(tick);
    });
    wrap.appendChild(rail);

    var list = document.createElement("div");
    list.className = "vch-list";
    // A labelled group, not a tablist: the ticks seek rather than switch
    // panels, and each owns its own preview.
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", "Chapter preview ticks");

    var panel = document.createElement("div");
    panel.className = "vch-panel";
    panel.id = id + "-panel";
    panel.setAttribute("role", "status");
    panel.setAttribute("aria-live", "polite");
    panel.hidden = true;

    var btns = [];
    var openIdx = -1;

    function show(i) {
      if (i === openIdx) return;
      openIdx = i;
      var b = beats[i];
      panel.textContent = "";
      var t = document.createElement("span");
      t.className = "vch-panel-t";
      t.textContent = fmt(b.t) + "–" + fmt(b.end);
      var l = document.createElement("span");
      l.className = "vch-panel-l";
      l.textContent = b.label;
      panel.appendChild(t);
      panel.appendChild(l);
      panel.hidden = false;
      panel.setAttribute("data-open", "1");
      btns.forEach(function (btn, j) {
        btn.setAttribute("aria-expanded", j === i ? "true" : "false");
      });
    }

    function hide() {
      if (openIdx === -1) return;
      openIdx = -1;
      panel.hidden = true;
      panel.removeAttribute("data-open");
      btns.forEach(function (btn) {
        btn.setAttribute("aria-expanded", "false");
      });
    }

    beats.forEach(function (b, i) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vch-btn";
      btn.setAttribute("aria-controls", panel.id);
      btn.setAttribute("aria-expanded", "false");
      // The accessible name carries the whole preview, so a screen-reader user
      // gets the beat without needing the visual panel.
      btn.setAttribute("aria-label", fmt(b.t) + " " + b.label);
      btn.appendChild(document.createTextNode(fmt(b.t)));

      btn.addEventListener("mouseenter", function () { show(i); });
      btn.addEventListener("focus", function () { show(i); });
      btn.addEventListener("click", function () {
        try { video.currentTime = b.t; } catch (_e) { /* not seekable yet */ }
        show(i);
      });
      list.appendChild(btn);
      btns.push(btn);
    });

    // Hoverable: moving onto the panel must not close it.
    panel.addEventListener("mouseenter", function () {
      if (openIdx !== -1) panel.setAttribute("data-open", "1");
    });

    // Leaving by pointer only closes when focus is not still inside.
    //
    // SC 1.4.13 Hoverable: a layout shift under a STATIONARY pointer (font
    // swap, media metadata, a sibling card reflow) can fire mouseleave on the
    // wrapper while the cursor is still over the panel. Measured 2026-12-23:
    // mouseenter@5770 -> mouseleave@7385 with no scroll and no resize, which
    // closed the preview 1.6 s after it opened and failed the hover law 2 runs
    // in 3. ``:hover`` is the ground truth for "the pointer is still here", so
    // defer the hide when it says otherwise; a true pointer-out still closes.
    wrap.addEventListener("mouseleave", function () {
      if (document.activeElement && wrap.contains(document.activeElement)) return;
      if (wrap.matches(":hover")) return;
      hide();
    });

    // Focus leaving the whole widget closes it; tabbing between ticks does not.
    wrap.addEventListener("focusout", function (e) {
      if (e.relatedTarget && wrap.contains(e.relatedTarget)) return;
      hide();
    });

    // Dismissible: Esc closes without moving the pointer or keyboard focus.
    // A keydown on the wrapper alone is NOT enough — a pointer-only hover
    // leaves focus on <body>, so the event would never reach the wrapper.
    // The listener is therefore document-level (see the registry below).
    closers.push(hide);

    wrap.appendChild(list);
    wrap.appendChild(panel);
    anchor.parentNode.insertBefore(wrap, anchor.nextSibling);
  }

  function run() {
    var videos = document.querySelectorAll("video");
    Array.prototype.forEach.call(videos, function (video) {
      if (video.hasAttribute("data-vch")) return;
      if (!lookup(video)) return;
      video.setAttribute("data-vch", "1");
      build(video, anchorFor(video));
    });
  }

  // app.js builds #intro-video as a deferred script, so one pass on
  // DOMContentLoaded covers it; the load pass is a cheap idempotent safety net.
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", run);
  } else {
    run();
  }
  window.addEventListener("load", run);
})();
