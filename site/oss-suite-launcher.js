/* Wave 76 (mm2) — 8-Tool OSS Evaluation Suite Architecture & Demo Launcher.
   Zero-CDN island over window.__OSS_SUITE__ (site/oss-suite-data.js, built by
   scripts/build_oss_suite_data.py from oss-tools/SUITE-VERIFICATION-MATRIX.md).
   Renders the totals chips and the 8 launcher cards; the static pill buttons
   filter cards by category x launch status (AND-combined). */
(function () {
  "use strict";
  var data = window.__OSS_SUITE__;
  if (!data || !data.tools) return;

  var tools = data.tools;
  var totals = data.totals;

  var totalsEl = document.getElementById("sl-totals");
  if (totalsEl) {
    function chip(text, warn) {
      var li = document.createElement("li");
      if (warn) li.className = "sl-tot-warn";
      li.textContent = text;
      totalsEl.appendChild(li);
    }
    chip(totals.passed + " passed / " + totals.failed + " failed");
    chip(totals.packages + " of " + totals.packages + " packages green");
    chip(totals.launch_ready + " launch_ready \u00b7 " + totals.blocked_hygiene + " blocked_hygiene", true);
    chip("measured " + data.measured);
  }

  var grid = document.getElementById("sl-grid");
  if (!grid) return;

  tools.forEach(function (tool) {
    var card = document.createElement("article");
    card.className = "sl-card";
    card.setAttribute("data-tool", tool.id);
    card.setAttribute("data-cat", tool.cat);
    card.setAttribute("data-status", tool.verdict);

    var head = document.createElement("div");
    head.className = "sl-cardhead";
    var h3 = document.createElement("h3");
    h3.className = "sl-name";
    h3.textContent = tool.id;
    head.appendChild(h3);
    var badge = document.createElement("span");
    badge.className = "sl-status";
    badge.setAttribute("data-status", tool.verdict);
    badge.textContent = tool.verdict;
    head.appendChild(badge);
    card.appendChild(head);

    var meta = document.createElement("p");
    meta.className = "sl-meta";
    var ver = document.createElement("span");
    ver.className = "sl-ver";
    ver.textContent = "v" + tool.version;
    meta.appendChild(ver);
    var tests = document.createElement("span");
    tests.className = "sl-tests";
    tests.textContent = tool.passed + " passed \u00b7 " + tool.failed + " failed";
    meta.appendChild(tests);
    var cat = document.createElement("span");
    cat.className = "sl-cat";
    cat.textContent = tool.cat_label;
    meta.appendChild(cat);
    card.appendChild(meta);

    var desc = document.createElement("p");
    desc.className = "sl-desc";
    desc.textContent = tool.desc;
    card.appendChild(desc);

    var links = document.createElement("p");
    links.className = "sl-links";
    (tool.explorers || []).forEach(function (ex) {
      var a = document.createElement("a");
      a.className = "sl-link";
      a.href = ex.href;
      a.textContent = ex.label + " \u2192";
      links.appendChild(a);
    });
    card.appendChild(links);

    grid.appendChild(card);
  });

  var cards = Array.prototype.slice.call(grid.querySelectorAll(".sl-card"));
  var pills = Array.prototype.slice.call(document.querySelectorAll("#suite-launcher .sl-pill"));
  var countEl = document.getElementById("sl-count");

  function apply() {
    var cat = "all";
    var status = "all";
    pills.forEach(function (p) {
      if (p.getAttribute("aria-pressed") !== "true") return;
      if (p.getAttribute("data-group") === "cat") cat = p.getAttribute("data-value");
      else if (p.getAttribute("data-group") === "status") status = p.getAttribute("data-value");
    });
    var shown = 0;
    cards.forEach(function (card) {
      var ok = (cat === "all" || card.getAttribute("data-cat") === cat)
        && (status === "all" || card.getAttribute("data-status") === status);
      card.hidden = !ok;
      if (ok) shown++;
    });
    if (countEl) countEl.textContent = "Showing " + shown + " of " + cards.length + " tools";
  }

  pills.forEach(function (p) {
    p.addEventListener("click", function () {
      var group = p.getAttribute("data-group");
      pills.forEach(function (q) {
        if (q.getAttribute("data-group") === group) {
          q.setAttribute("aria-pressed", q === p ? "true" : "false");
        }
      });
      apply();
    });
  });

  apply();
})();
