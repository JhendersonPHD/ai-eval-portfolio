/* W326 (Wave 146): poster-skeleton handoff for .video-shell.
 *
 * The CSS skeleton (.video-shell::before, style.css) reserves the exact
 * 16:9 poster footprint while the WebP poster loads. Once the poster
 * decodes, data-poster-ready fades the skeleton out (opacity transition,
 * killed under prefers-reduced-motion); on error data-poster-failed keeps
 * a flat placeholder. No-JS fallback: the skeleton persists over an
 * unpainted poster, and the CSS :has(> video:playing) rule still clears it
 * during playback. Tiny by design — loaded by site/index.html and all six
 * case-study embed pages. Zero external deps, zero network calls.
 */
(function () {
  "use strict";
  var shells = document.querySelectorAll(".video-shell");
  Array.prototype.forEach.call(shells, function (shell) {
    if (shell.hasAttribute("data-poster-ready") ||
        shell.hasAttribute("data-poster-failed")) return;
    var video = shell.querySelector("video[poster]");
    if (!video) return;
    var img = new Image();
    img.addEventListener("load", function () {
      shell.setAttribute("data-poster-ready", "");
    });
    img.addEventListener("error", function () {
      shell.setAttribute("data-poster-failed", "");
    });
    img.src = video.getAttribute("poster");
  });
})();
