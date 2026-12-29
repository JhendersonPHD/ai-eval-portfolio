/* W528 (mm4): chapter jump buttons beneath the 30s explainer shells.
 *
 * Case-study pages ship static .ve-chip buttons inside a .ve-chapters group
 * (see site/case-studies/qwen4-3toad-mtp-cache-agent914.html). Each chip
 * carries data-seek (seconds) and data-video (the target <video> id). The
 * chip times MUST mirror the chapter beats in window.__VIDEO_CHAPTERS__
 * (site/video-chapters.js) — tests/test_wave528_mm4_cs25_explainer_chapters.py
 * enforces that parity against the registry itself.
 *
 * Why real <button>s that set video.currentTime (and not #t= media fragments
 * or bare anchors): separate focusable controls driving the media element are
 * the recommended accessible pattern (MDN HTML media playback / WCAG 2.2 2.1.1
 * Keyboard); native controls stay intact, so the chapter row is an addition,
 * never a replacement. Zero network calls, zero deps, file:// safe.
 */
(function () {
  "use strict";

  function seek(chip) {
    var id = chip.getAttribute("data-video");
    var video = id ? document.getElementById(id) : null;
    if (!video) return;
    var t = parseFloat(chip.getAttribute("data-seek"));
    if (isNaN(t) || t < 0) return;
    try {
      video.currentTime = t;
      if (video.paused) {
        var p = video.play();
        // Autoplay policy can reject play(); seeking already happened.
        if (p && p.catch) p.catch(function () {});
      }
      var group = chip.closest ? chip.closest(".ve-chapters") : null;
      if (group) {
        Array.prototype.forEach.call(
          group.querySelectorAll(".ve-chip"),
          function (c) { c.removeAttribute("data-active"); }
        );
        chip.setAttribute("data-active", "1");
      }
    } catch (e) {
      /* detached or unsupported element: leave native controls to the user */
    }
  }

  function run() {
    var chips = document.querySelectorAll(".ve-chip[data-seek]");
    Array.prototype.forEach.call(chips, function (chip) {
      if (chip.hasAttribute("data-jump")) return;
      chip.setAttribute("data-jump", "1");
      chip.addEventListener("click", function () { seek(chip); });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", run);
  } else {
    run();
  }
})();
