/* W329 (Wave 149): keyboard transport + persisted mute for .video-shell videos.
 *
 * Native <video controls> key handling differs per browser (and is absent in
 * some engines), so the transport keys are implemented here in ONE capture
 * listener: K / Space play-pause, J / L seek 10s, ArrowLeft / ArrowRight
 * seek 5s, M mute. Capture + stopPropagation keeps the native shadow-DOM
 * controls from acting on the same key (no double toggle). Keys only fire
 * while focus is inside a .video-shell — nothing global is hijacked.
 * Mute is persisted per origin ("vs-muted") and replayed onto every shell
 * video, so the preference survives navigation and reloads.
 * Each shell gets a hint chip (hidden while playing / on touch pointers)
 * that is also the video's aria-describedby text, plus aria-keyshortcuts.
 * Loaded with defer by site/index.html and the six case-study pages.
 */
(function () {
  "use strict";
  var KEY = "vs-muted";
  var HINT = "Keyboard: K or Space play/pause · J / L seek 10s · ← / → seek 5s · M mute";
  var SHORTCUTS = "k Space j l ArrowLeft ArrowRight m";
  var get = function () { try { return localStorage.getItem(KEY); } catch (e) { return null; } };
  var set = function (v) { try { localStorage.setItem(KEY, v); } catch (e) { /* private mode */ } };
  var pref = get() === "1";
  Array.prototype.forEach.call(document.querySelectorAll(".video-shell"), function (shell, i) {
    var v = shell.querySelector("video");
    if (!v) { return; }
    v.muted = pref;
    v.addEventListener("volumechange", function () { set(v.muted ? "1" : "0"); });
    /* :playing is not implemented in every engine, so the playing state is
       mirrored onto the shell as data-playing and the chip keys off that. */
    var mark = function (on) {
      if (on) { shell.setAttribute("data-playing", "true"); }
      else { shell.removeAttribute("data-playing"); }
    };
    v.addEventListener("play", function () { mark(true); });
    v.addEventListener("pause", function () { mark(false); });
    v.addEventListener("ended", function () { mark(false); });
    mark(!v.paused && !v.ended);
    var togglePlay = function () {
      if (v.paused || v.ended) {
        var p = v.play();
        if (p && p.catch) { p.catch(function () {}); }
      } else {
        v.pause();
      }
    };
    var disc = shell.querySelector(".po-disc");
    if (disc) {
      disc.addEventListener("click", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        togglePlay();
      });
    }
    v.addEventListener("click", function (ev) {
      var rect = v.getBoundingClientRect();
      if (rect.height > 80 && ev.clientY > rect.bottom - 56) { return; }
      ev.preventDefault();
      togglePlay();
    });
    var hint = document.createElement("span");
    hint.className = "vs-kbd-hint";
    hint.id = "vs-kbd-hint-" + i;
    hint.textContent = HINT;
    shell.appendChild(hint);
    v.setAttribute("aria-describedby", hint.id);
    v.setAttribute("aria-keyshortcuts", SHORTCUTS);
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) { return; }
    var host = ev.target && ev.target.closest ? ev.target.closest(".video-shell") : null;
    var v = host && host.querySelector("video");
    if (!v) { return; }
    var k = ev.key && ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
    var step = 0;
    if (k === "k" || k === " ") {
      if (v.paused) { var p = v.play(); if (p && p.catch) { p.catch(function () {}); } }
      else { v.pause(); }
    } else if (k === "m") {
      v.muted = !v.muted;
    } else if (k === "j") { step = -10; }
    else if (k === "l") { step = 10; }
    else if (k === "ArrowLeft") { step = -5; }
    else if (k === "ArrowRight") { step = 5; }
    else { return; }
    if (step) {
      var end = isFinite(v.duration) ? v.duration : 0;
      v.currentTime = Math.max(0, Math.min(end, (v.currentTime || 0) + step));
    }
    ev.preventDefault();
    ev.stopPropagation();
  }, true);
})();
