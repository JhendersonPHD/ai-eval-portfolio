/* PF-4: Zero-dependency copy handler for "Verify this number in 60 seconds" trust blocks. */
(function () {
  "use strict";

  function copyText(text, onDone) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(text).then(
        function () { onDone(true); },
        function () { fallbackCopy(text, onDone); }
      );
      return;
    }
    fallbackCopy(text, onDone);
  }

  function fallbackCopy(text, onDone) {
    var ok = false;
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      ok = Boolean(document.execCommand && document.execCommand("copy"));
      document.body.removeChild(ta);
    } catch (_e) {
      ok = false;
    }
    onDone(ok);
  }

  function init() {
    var buttons = document.querySelectorAll(".pf4-copy-btn");
    Array.prototype.forEach.call(buttons, function (btn) {
      var defaultLabel = btn.textContent;
      var block = btn.closest(".pf4-verify");
      var status = block ? block.querySelector(".pf4-status") : null;
      var timer = null;

      btn.addEventListener("click", function () {
        var cmd = btn.getAttribute("data-copy-cmd") || "";
        if (!cmd) return;
        copyText(cmd, function (copied) {
          btn.setAttribute("data-copied", "true");
          btn.textContent = copied ? "Copied" : "Copy ready";
          if (status) {
            status.textContent = copied
              ? "Copied verification command to clipboard."
              : "Command ready — select the code line and press Ctrl+C.";
          }
          if (timer) window.clearTimeout(timer);
          timer = window.setTimeout(function () {
            btn.removeAttribute("data-copied");
            btn.textContent = defaultLabel;
          }, 2200);
        });
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
