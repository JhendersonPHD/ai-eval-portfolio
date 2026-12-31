/* ===========================================================================
   site-search.js — Zero-CDN Unified Cmd/Ctrl+K Site Search Command Palette
   PF-11 / W27-1 — Accessible role="dialog" / aria-modal="true" palette with
   instant substring + tag filtering, ArrowUp/ArrowDown/Enter/Escape keyboard
   navigation, Tab focus trap, focus restoration, and unobtrusive event listeners.
   =========================================================================== */
(function () {
  "use strict";

  var MAX_RESULTS = 40;
  var CATEGORIES = ["All", "Case Study", "Labs", "Videos", "Audit & Hiring", "Hub", "Reference"];
  // Facets derived from entry title/summary/tags/category (no index regen).
  // A value matches on a category hit or any keyword substring (lowercased).
  var FACETS = [
    { key: "skill", label: "Skill", values: [
      { value: "LLM evaluation", keywords: ["llm judge", "kappa", "pass@k", "calibration", "grounding", "hallucination", "benchmark", "eval"] },
      { value: "RAG & retrieval", keywords: ["rag", "retrieval", "kv cache", "citation"] },
      { value: "Guardrails & safety", keywords: ["guardrail", "safety", "injection", "verifier", "prompt injection"] },
      { value: "Accessibility", keywords: ["a11y", "accessibility", "focus trap", "contrast", "alt text", "landmark"] },
      { value: "SEO & metadata", keywords: ["seo", "sitemap", "canonical", "robots", "json-ld", "breadcrumb", "og:", "meta"] },
      { value: "Video & media", keywords: ["video", "videoobject", "poster", "srcset", "vtt", "caption"] },
      { value: "Calculators & tools", keywords: ["calculator", "cli", "playground"] },
      { value: "Web performance", keywords: ["latency", "ttft", "cls", "performance", "asset budget", "csp"] } ] },
    { key: "domain", label: "Domain", values: [
      { value: "AI evaluation", categories: ["Case Study"] },
      { value: "Interactive labs", categories: ["Labs"] },
      { value: "Video", categories: ["Videos"] },
      { value: "Hiring & audit", categories: ["Audit & Hiring"] },
      { value: "Reference & hubs", categories: ["Reference", "Hub"] } ] },
    { key: "outcome", label: "Outcome", values: [
      { value: "Measured results", keywords: ["measured", "quantified", "benchmark", "pass@k", "kappa", "%", "repro"] },
      { value: "Interactive demo", keywords: ["interactive", "playground", "calculator", "lab"] },
      { value: "Guidance & docs", keywords: ["guide", "reference", "checklist", "repro", "benchmarks"] } ] }
  ];

  var indexPayload = window.SITE_SEARCH_INDEX || { entries: [] };
  var allEntries = Array.isArray(indexPayload.entries) ? indexPayload.entries : [];

  var isInSubdir = /\/case-studies\//.test(window.location.pathname);
  function resolveHref(href) {
    if (!href) {
      return "#";
    }
    if (isInSubdir && href.indexOf("../") !== 0 && href.charAt(0) !== "/") {
      return "../" + href;
    }
    return href;
  }

  var state = {
    open: false,
    query: "",
    category: "All",
    skill: "All",
    domain: "All",
    outcome: "All",
    activeIndex: 0,
    filtered: [],
    lastFocused: null
  };

  var els = {};

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = text;
    }
    return node;
  }

  function isApplePlatform() {
    var nav = window.navigator || {};
    var p = (nav.platform || "") + " " + (nav.userAgent || "");
    return /Mac|iPhone|iPad|iPod/i.test(p);
  }

  function facetHaystack(entry) {
    var tags = Array.isArray(entry.tags) ? entry.tags.join(" ") : "";
    return [entry.title || "", entry.summary || "", tags, entry.category || ""].join(" ").toLowerCase();
  }
  function facetValuesFor(entry) {
    var hay = facetHaystack(entry);
    var out = {};
    for (var f = 0; f < FACETS.length; f++) {
      var facet = FACETS[f];
      var hits = [];
      for (var v = 0; v < facet.values.length; v++) {
        var def = facet.values[v];
        var catHit = Array.isArray(def.categories) && def.categories.indexOf(entry.category) !== -1;
        var kwHit = Array.isArray(def.keywords) && def.keywords.some(function (k) { return hay.indexOf(k) !== -1; });
        if (catHit || kwHit) { hits.push(def.value); }
      }
      out[facet.key] = hits;
    }
    return out;
  }
  var facetCache = allEntries.map(facetValuesFor);
  window.__ssFacetValues = facetValuesFor;
  window.__ssFacets = FACETS;
  window.__ssApplyFilters = function (query, facets) {
    state.query = query || "";
    if (facets) {
      if (facets.category) { state.category = facets.category; }
      if (facets.skill) { state.skill = facets.skill; }
      if (facets.domain) { state.domain = facets.domain; }
      if (facets.outcome) { state.outcome = facets.outcome; }
    }
    state.activeIndex = 0;
    filterEntries();
    return state.filtered.map(function (e) { return e.id; });
  };

  function scoreEntry(entry, tokens, rawQuery) {
    var id = (entry.id || "").toLowerCase();
    var title = (entry.title || "").toLowerCase();
    var summary = (entry.summary || "").toLowerCase();
    var cat = (entry.category || "").toLowerCase();
    var href = (entry.href || "").toLowerCase();
    var tags = Array.isArray(entry.tags) ? entry.tags.join(" ").toLowerCase() : "";
    var haystack = [id, title, summary, cat, href, tags].join(" ");

    for (var i = 0; i < tokens.length; i++) {
      if (haystack.indexOf(tokens[i]) === -1) {
        return -1;
      }
    }

    if (!rawQuery) {
      return entry.category === "Hub" || entry.category === "Labs" ? 50 : 10;
    }

    var score = 0;
    if (id === rawQuery || href === rawQuery) {
      score += 1000;
    }
    if (title.indexOf(rawQuery) === 0) {
      score += 500;
    } else if (title.indexOf(rawQuery) !== -1) {
      score += 240;
    }
    if (tags.indexOf(rawQuery) !== -1) {
      score += 180;
    }
    for (var j = 0; j < tokens.length; j++) {
      var tok = tokens[j];
      if (title.indexOf(tok) !== -1) {
        score += 60;
      }
      if (tags.indexOf(tok) !== -1) {
        score += 45;
      }
      if (id.indexOf(tok) !== -1) {
        score += 35;
      }
      if (summary.indexOf(tok) !== -1) {
        score += 15;
      }
    }
    return score;
  }

  function filterEntries() {
    var rawQuery = (state.query || "").trim().toLowerCase();
    var tokens = rawQuery ? rawQuery.split(/\s+/).filter(Boolean) : [];
    var scored = [];

    for (var i = 0; i < allEntries.length; i++) {
      var item = allEntries[i];
      if (state.category !== "All" && item.category !== state.category) {
        continue;
      }
      var fv = facetCache[i];
      if (state.skill !== "All" && fv.skill.indexOf(state.skill) === -1) { continue; }
      if (state.domain !== "All" && fv.domain.indexOf(state.domain) === -1) { continue; }
      if (state.outcome !== "All" && fv.outcome.indexOf(state.outcome) === -1) { continue; }
      var sc = scoreEntry(item, tokens, rawQuery);
      if (sc >= 0) {
        scored.push({ item: item, score: sc, idx: i });
      }
    }

    if (rawQuery) {
      scored.sort(function (a, b) {
        return b.score - a.score || a.idx - b.idx;
      });
    }

    state.filtered = scored.slice(0, MAX_RESULTS).map(function (s) {
      return s.item;
    });

    if (state.filtered.length === 0) {
      state.activeIndex = -1;
    } else if (state.activeIndex < 0 || state.activeIndex >= state.filtered.length) {
      state.activeIndex = 0;
    }
  }

  function updateActiveHighlight(shouldScroll) {
    var nodes = els.results.querySelectorAll(".ss-item");
    for (var i = 0; i < nodes.length; i++) {
      var active = i === state.activeIndex;
      nodes[i].classList.toggle("is-active", active);
      nodes[i].setAttribute("aria-selected", active ? "true" : "false");
      if (active) {
        els.input.setAttribute("aria-activedescendant", nodes[i].id);
        if (shouldScroll && typeof nodes[i].scrollIntoView === "function") {
          nodes[i].scrollIntoView({ block: "nearest" });
        }
      }
    }
    if (nodes.length === 0 || state.activeIndex < 0) {
      els.input.removeAttribute("aria-activedescendant");
    }
  }

  function renderResults() {
    while (els.results.firstChild) {
      els.results.removeChild(els.results.firstChild);
    }

    var total = allEntries.length;
    var count = state.filtered.length;
    var catNote = state.category === "All" ? "" : " in " + state.category;
    var facetNote = ["skill", "domain", "outcome"].filter(function (k) { return state[k] !== "All"; })
      .map(function (k) { return " · " + k + ": " + state[k]; }).join("");
    var qNote = state.query.trim() ? ' for "' + state.query.trim() + '"' : "";
    els.status.textContent = "Showing " + count + " of " + total + " pages" + catNote + facetNote + qNote;

    if (count === 0) {
      els.results.appendChild(
        el("div", "ss-empty", "No matching pages or case studies. Try terms like CS 14, kappa, RAG, MCP, safety, or audit.")
      );
      els.input.removeAttribute("aria-activedescendant");
      return;
    }

    for (var i = 0; i < count; i++) {
      var entry = state.filtered[i];
      var link = el("a", "ss-item" + (i === state.activeIndex ? " is-active" : ""));
      link.id = "ss-opt-" + i;
      link.setAttribute("role", "option");
      link.setAttribute("aria-selected", i === state.activeIndex ? "true" : "false");
      link.setAttribute("href", resolveHref(entry.href));
      link.setAttribute("data-ss-idx", String(i));

      var top = el("div", "ss-item-top");
      top.appendChild(el("span", "ss-item-title", entry.title));
      var catClass = "ss-item-cat";
      if (entry.category === "Labs") {
        catClass += " ss-item-cat--labs";
      } else if (entry.category === "Videos") {
        catClass += " ss-item-cat--videos";
      }
      top.appendChild(el("span", catClass, entry.category || "Page"));
      link.appendChild(top);

      if (entry.summary) {
        link.appendChild(el("span", "ss-item-sum", entry.summary));
      }

      if (Array.isArray(entry.tags) && entry.tags.length > 0) {
        var tagRow = el("div", "ss-item-tags");
        var maxTags = Math.min(entry.tags.length, 4);
        for (var t = 0; t < maxTags; t++) {
          tagRow.appendChild(el("span", "ss-tag", entry.tags[t]));
        }
        link.appendChild(tagRow);
      }

      els.results.appendChild(link);
    }

    updateActiveHighlight(false);
  }

  function updateCategoryPills() {
    var pills = els.filters.querySelectorAll(".ss-cat-pill");
    for (var i = 0; i < pills.length; i++) {
      var cat = pills[i].getAttribute("data-ss-cat");
      pills[i].setAttribute("aria-pressed", cat === state.category ? "true" : "false");
    }
  }

  function updateFacetPills() {
    var pills = els.filters.querySelectorAll(".ss-facet-pill");
    for (var i = 0; i < pills.length; i++) {
      var key = pills[i].getAttribute("data-ss-facet");
      var val = pills[i].getAttribute("data-ss-facet-value");
      pills[i].setAttribute("aria-pressed", val === state[key] ? "true" : "false");
    }
  }

  function refresh() {
    filterEntries();
    renderResults();
  }

  function getFocusableInsideDialog() {
    var selector = 'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';
    var raw = els.dialog.querySelectorAll(selector);
    var out = [];
    for (var i = 0; i < raw.length; i++) {
      var node = raw[i];
      if (!node.hidden && node.offsetParent !== null) {
        out.push(node);
      }
    }
    return out;
  }

  function openDialog(triggerEl) {
    if (!els.backdrop) {
      return;
    }
    if (!state.open) {
      state.lastFocused = triggerEl || document.activeElement;
    }
    state.open = true;
    els.backdrop.hidden = false;
    els.input.setAttribute("aria-expanded", "true");
    document.body.classList.add("ss-lock");
    refresh();
    els.input.focus();
    if (typeof els.input.select === "function") {
      els.input.select();
    }
  }

  function closeDialog() {
    if (!state.open || !els.backdrop) {
      return;
    }
    state.open = false;
    els.backdrop.hidden = true;
    els.input.setAttribute("aria-expanded", "false");
    document.body.classList.remove("ss-lock");

    var restoreTarget = state.lastFocused;
    state.lastFocused = null;
    if (restoreTarget && typeof restoreTarget.focus === "function" && document.contains(restoreTarget)) {
      restoreTarget.focus();
    } else {
      var fallback = document.querySelector("[data-site-search-open]");
      if (fallback && typeof fallback.focus === "function") {
        fallback.focus();
      }
    }
  }

  function moveActive(delta) {
    if (state.filtered.length === 0) {
      return;
    }
    var n = state.filtered.length;
    state.activeIndex = (state.activeIndex + delta + n) % n;
    updateActiveHighlight(true);
  }

  function activateCurrent() {
    if (state.activeIndex < 0 || state.activeIndex >= state.filtered.length) {
      return;
    }
    var target = state.filtered[state.activeIndex];
    var href = resolveHref(target.href);
    window.location.href = href;
  }

  function handleDialogKeydown(e) {
    if (!state.open) {
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      closeDialog();
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      moveActive(1);
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      moveActive(-1);
      return;
    }
    if (e.key === "Enter") {
      var activeEl = document.activeElement;
      if (activeEl === els.input) {
        e.preventDefault();
        activateCurrent();
        return;
      }
    }
    if (e.key === "Tab") {
      var focusables = getFocusableInsideDialog();
      if (focusables.length === 0) {
        e.preventDefault();
        return;
      }
      var first = focusables[0];
      var last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  function buildDialog() {
    var existing = document.getElementById("site-search-dialog");
    if (existing) {
      return;
    }

    var backdrop = el("div", "ss-backdrop");
    backdrop.id = "site-search-backdrop";
    backdrop.hidden = true;

    var dialog = el("div", "ss-dialog");
    dialog.id = "site-search-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "ss-dialog-title");

    var head = el("div", "ss-head");
    var title = el("h2", "ss-title-sr", "Search AI-Eval Portfolio");
    title.id = "ss-dialog-title";
    head.appendChild(title);

    var icon = el("span", "ss-ico-lens ss-head-icon");
    icon.setAttribute("aria-hidden", "true");
    head.appendChild(icon);

    var input = el("input", "ss-input");
    input.id = "ss-input";
    input.type = "search";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-controls", "ss-results");
    input.setAttribute("aria-label", "Search case studies, interactive labs, videos, and audit docs");
    input.setAttribute("placeholder", "Search 36 case studies, labs, videos, audit docs...");
    input.setAttribute("autocomplete", "off");
    input.setAttribute("spellcheck", "false");
    head.appendChild(input);

    var closeBtn = el("button", "ss-close", "Esc");
    closeBtn.type = "button";
    closeBtn.id = "ss-close-btn";
    closeBtn.setAttribute("aria-label", "Close search dialog");
    head.appendChild(closeBtn);

    var filters = el("div", "ss-filters");
    filters.setAttribute("role", "group");
    filters.setAttribute("aria-label", "Filter search results by section");
    for (var i = 0; i < CATEGORIES.length; i++) {
      var cat = CATEGORIES[i];
      var pill = el("button", "ss-cat-pill", cat === "All" ? "All (" + allEntries.length + ")" : cat);
      pill.type = "button";
      pill.setAttribute("data-ss-cat", cat);
      pill.setAttribute("aria-pressed", cat === "All" ? "true" : "false");
      filters.appendChild(pill);
    }
    // Skill / domain / outcome facet rows (only values present in the index).
    for (var fi = 0; fi < FACETS.length; fi++) {
      var facet = FACETS[fi];
      var row = el("div", "ss-facet-row");
      row.setAttribute("role", "group");
      row.setAttribute("aria-label", "Filter by " + facet.label.toLowerCase());
      row.appendChild(el("span", "ss-facet-label", facet.label));
      var allPill = el("button", "ss-facet-pill", "All");
      allPill.type = "button";
      allPill.setAttribute("data-ss-facet", facet.key);
      allPill.setAttribute("data-ss-facet-value", "All");
      allPill.setAttribute("aria-pressed", "true");
      row.appendChild(allPill);
      for (var vi = 0; vi < facet.values.length; vi++) {
        var val = facet.values[vi].value;
        var present = facetCache.some(function (fv) { return fv[facet.key].indexOf(val) !== -1; });
        if (!present) { continue; }
        var fp = el("button", "ss-facet-pill", val);
        fp.type = "button";
        fp.setAttribute("data-ss-facet", facet.key);
        fp.setAttribute("data-ss-facet-value", val);
        fp.setAttribute("aria-pressed", "false");
        row.appendChild(fp);
      }
      filters.appendChild(row);
    }

    var metaBar = el("div", "ss-meta-bar");
    var status = el("span", "", "");
    status.id = "ss-status";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    var offline = el("span", "", "offline · zero CDN");
    metaBar.appendChild(status);
    metaBar.appendChild(offline);

    var results = el("div", "ss-results");
    results.id = "ss-results";
    results.setAttribute("role", "listbox");
    results.setAttribute("aria-label", "Search results");

    var foot = el("div", "ss-foot");
    var hints = el("span", "");
    hints.appendChild(el("kbd", "ss-kbd", "↑↓"));
    hints.appendChild(document.createTextNode(" navigate · "));
    hints.appendChild(el("kbd", "ss-kbd", "Enter"));
    hints.appendChild(document.createTextNode(" open · "));
    hints.appendChild(el("kbd", "ss-kbd", "Esc"));
    hints.appendChild(document.createTextNode(" close"));
    var shortcutLabel = el("span", "", (isApplePlatform() ? "⌘K" : "Ctrl+K") + " anywhere");
    foot.appendChild(hints);
    foot.appendChild(shortcutLabel);

    dialog.appendChild(head);
    dialog.appendChild(filters);
    dialog.appendChild(metaBar);
    dialog.appendChild(results);
    dialog.appendChild(foot);
    backdrop.appendChild(dialog);
    document.body.appendChild(backdrop);

    els.backdrop = backdrop;
    els.dialog = dialog;
    els.input = input;
    els.closeBtn = closeBtn;
    els.filters = filters;
    els.status = status;
    els.results = results;

    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) {
        closeDialog();
      }
    });

    closeBtn.addEventListener("click", function () {
      closeDialog();
    });

    input.addEventListener("input", function () {
      state.query = input.value;
      state.activeIndex = 0;
      refresh();
    });

    filters.addEventListener("click", function (e) {
      var target = e.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var pillBtn = target.closest(".ss-cat-pill");
      if (pillBtn) {
        state.category = pillBtn.getAttribute("data-ss-cat") || "All";
        state.activeIndex = 0;
        updateCategoryPills();
        refresh();
        input.focus();
        return;
      }
      var facetBtn = target.closest(".ss-facet-pill");
      if (facetBtn) {
        state[facetBtn.getAttribute("data-ss-facet")] = facetBtn.getAttribute("data-ss-facet-value") || "All";
        state.activeIndex = 0;
        updateFacetPills();
        refresh();
        input.focus();
      }
    });

    results.addEventListener("mousemove", function (e) {
      var target = e.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var item = target.closest(".ss-item");
      if (!item) {
        return;
      }
      var idx = parseInt(item.getAttribute("data-ss-idx"), 10);
      if (!isNaN(idx) && idx !== state.activeIndex) {
        state.activeIndex = idx;
        updateActiveHighlight(false);
      }
    });

    dialog.addEventListener("keydown", handleDialogKeydown);
  }

  function bindTriggers() {
    var kbdText = isApplePlatform() ? "⌘K" : "Ctrl+K";
    var triggers = document.querySelectorAll("[data-site-search-open]");
    for (var i = 0; i < triggers.length; i++) {
      var btn = triggers[i];
      if (!btn.getAttribute("aria-controls")) {
        btn.setAttribute("aria-controls", "site-search-dialog");
      }
      if (!btn.getAttribute("aria-haspopup")) {
        btn.setAttribute("aria-haspopup", "dialog");
      }
      var kbd = btn.querySelector(".ss-trigger-kbd");
      if (kbd) {
        kbd.textContent = kbdText;
      }
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        openDialog(this);
      });
    }
  }

  function init() {
    buildDialog();
    bindTriggers();

    document.addEventListener("keydown", function (e) {
      var key = (e.key || "").toLowerCase();
      if ((e.metaKey || e.ctrlKey) && !e.altKey && key === "k") {
        e.preventDefault();
        if (state.open) {
          closeDialog();
        } else {
          openDialog(document.activeElement);
        }
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
