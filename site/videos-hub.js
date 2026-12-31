(function () {
  "use strict";

  var dataEl = document.getElementById("videos-catalog");
  var gridEl = document.getElementById("vh-grid");
  if (!dataEl || !gridEl) return;

  var catalog = [];
  try {
    catalog = JSON.parse(dataEl.textContent || "[]");
  } catch (_err) {
    return;
  }

  var bySlug = Object.create(null);
  catalog.forEach(function (item) {
    bySlug[item.slug] = item;
  });

  var cards = Array.prototype.slice.call(gridEl.querySelectorAll("li[data-slug]"));
  var chips = Array.prototype.slice.call(document.querySelectorAll(".vh-chip[data-filter]"));
  var searchEl = document.getElementById("vh-search");
  var resetEl = document.getElementById("vh-reset");
  var statusEl = document.getElementById("vh-status");
  var emptyEl = document.getElementById("vh-empty");

  var activeFilter = "all";
  var lastTrigger = null;

  /* ---------- Modal Player Elements ---------- */
  var modalEl = document.getElementById("vh-player-modal");
  var modalVideo = document.getElementById("vh-modal-video");
  var modalTitle = document.getElementById("vh-modal-title");
  var modalEyebrow = document.getElementById("vh-modal-eyebrow");
  var modalDesc = document.getElementById("vh-modal-desc");
  var modalSpec = document.getElementById("vh-modal-spec");
  var modalDeepDive = document.getElementById("vh-modal-deep-dive");
  var modalDrawerBtn = document.getElementById("vh-modal-drawer-btn");
  var modalDownload = document.getElementById("vh-modal-download");
  var modalClose = document.getElementById("vh-modal-close");
  var currentModalSlug = null;

  /* ---------- Deep-Dive Drawer Elements ---------- */
  var drawerEl = document.getElementById("vh-drawer");
  var drawerBackdrop = document.getElementById("vh-drawer-backdrop");
  var drawerTitle = document.getElementById("vh-drawer-title");
  var drawerEyebrow = document.getElementById("vh-drawer-eyebrow");
  var drawerPoster = document.getElementById("vh-drawer-poster");
  var drawerDesc = document.getElementById("vh-drawer-desc");
  var drawerSpecs = document.getElementById("vh-drawer-specs");
  var drawerLinks = document.getElementById("vh-drawer-links");
  var drawerPlayBtn = document.getElementById("vh-drawer-play-btn");
  var drawerClose = document.getElementById("vh-drawer-close");
  var currentDrawerSlug = null;

  function matchesFilter(item, filter) {
    if (filter === "all") return true;
    return Array.isArray(item.categories) && item.categories.indexOf(filter) !== -1;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "—";
    if (bytes >= 1048576) return (bytes / 1048576).toFixed(2) + " MiB";
    return Math.round(bytes / 1024) + " KiB";
  }

  function applyFilters() {
    var q = (searchEl ? searchEl.value : "").trim().toLowerCase();
    var shown = 0;

    cards.forEach(function (li) {
      var slug = li.getAttribute("data-slug");
      var item = bySlug[slug];
      if (!item) return;

      var okCat = matchesFilter(item, activeFilter);
      var okQuery = !q || (li.getAttribute("data-search") || "").indexOf(q) !== -1;
      var visible = okCat && okQuery;
      li.hidden = !visible;
      if (visible) shown += 1;
    });

    chips.forEach(function (btn) {
      var isActive = btn.getAttribute("data-filter") === activeFilter;
      btn.setAttribute("aria-pressed", isActive ? "true" : "false");
    });

    if (statusEl) {
      statusEl.innerHTML =
        "Showing <strong>" + shown + "</strong> of " + catalog.length + " videos" +
        (q ? " matching &ldquo;" + escapeHtml(q) + "&rdquo;" : "");
    }

    if (emptyEl) {
      emptyEl.hidden = shown > 0;
    }

    if (resetEl) {
      resetEl.hidden = activeFilter === "all" && !q;
    }
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setSpecRow(dl, label, value) {
    var dt = document.createElement("dt");
    dt.textContent = label;
    var dd = document.createElement("dd");
    dd.textContent = value;
    dl.appendChild(dt);
    dl.appendChild(dd);
  }

  function openModal(slug, trigger) {
    var item = bySlug[slug];
    if (!item || !modalEl || !modalVideo) return;

    closeDrawer(false);
    lastTrigger = trigger || document.activeElement;
    currentModalSlug = slug;

    modalEyebrow.textContent = item.eyebrow || "Portfolio video";
    modalTitle.textContent = item.title;
    modalDesc.textContent = item.description;
    modalSpec.textContent =
      item.duration_label + " · " + item.width + "×" + item.height + " · " + formatBytes(item.mp4_bytes) + " · " + item.mp4;

    modalVideo.setAttribute("poster", item.poster);
    modalVideo.setAttribute("src", item.mp4);
    modalVideo.load();

    if (modalDeepDive && item.deep_dives && item.deep_dives.length) {
      modalDeepDive.href = item.deep_dives[0].href;
      modalDeepDive.textContent = "Open " + item.deep_dives[0].label + " →";
      modalDeepDive.hidden = false;
    } else if (modalDeepDive) {
      modalDeepDive.hidden = true;
    }

    if (modalDownload) {
      modalDownload.href = item.mp4;
    }

    if (typeof modalEl.showModal === "function") {
      if (!modalEl.open) modalEl.showModal();
    } else {
      modalEl.setAttribute("open", "");
    }

    if (modalClose) modalClose.focus();
  }

  function closeModal(restoreFocus) {
    if (!modalEl) return;
    if (modalVideo) {
      try {
        modalVideo.pause();
      } catch (_err) {
        /* ignore */
      }
      modalVideo.removeAttribute("src");
      modalVideo.load();
    }
    if (typeof modalEl.close === "function" && modalEl.open) {
      modalEl.close();
    } else {
      modalEl.removeAttribute("open");
    }
    currentModalSlug = null;
    if (restoreFocus && lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus();
    }
  }

  function openDrawer(slug, trigger) {
    var item = bySlug[slug];
    if (!item || !drawerEl) return;

    closeModal(false);
    lastTrigger = trigger || document.activeElement;
    currentDrawerSlug = slug;

    drawerEyebrow.textContent = item.eyebrow || "Deep-Dive Details";
    drawerTitle.textContent = item.title;
    drawerPoster.src = item.poster;
    drawerPoster.alt = "Poster frame: " + item.title;
    drawerDesc.textContent = item.description;

    drawerSpecs.textContent = "";
    setSpecRow(drawerSpecs, "File", item.mp4);
    setSpecRow(drawerSpecs, "Poster", item.poster);
    setSpecRow(drawerSpecs, "Duration", item.duration_label + " (" + item.duration_s + "s)");
    setSpecRow(drawerSpecs, "Resolution", item.width + "×" + item.height);
    setSpecRow(drawerSpecs, "Size", formatBytes(item.mp4_bytes) + " (" + item.mp4_bytes.toLocaleString() + " B)");
    setSpecRow(drawerSpecs, "Categories", (item.categories || []).join(", "));

    drawerLinks.textContent = "";
    (item.deep_dives || []).forEach(function (link) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = link.href;
      var span = document.createElement("span");
      span.textContent = link.label;
      var arrow = document.createElement("span");
      arrow.setAttribute("aria-hidden", "true");
      arrow.textContent = "→";
      a.appendChild(span);
      a.appendChild(arrow);
      li.appendChild(a);
      drawerLinks.appendChild(li);
    });

    var mp4Li = document.createElement("li");
    var mp4A = document.createElement("a");
    mp4A.href = item.mp4;
    var mp4Span = document.createElement("span");
    mp4Span.textContent = "Direct MP4 (" + formatBytes(item.mp4_bytes) + ")";
    var mp4Arrow = document.createElement("span");
    mp4Arrow.setAttribute("aria-hidden", "true");
    mp4Arrow.textContent = "↗";
    mp4A.appendChild(mp4Span);
    mp4A.appendChild(mp4Arrow);
    mp4Li.appendChild(mp4A);
    drawerLinks.appendChild(mp4Li);

    if (drawerBackdrop) drawerBackdrop.hidden = false;
    drawerEl.hidden = false;
    document.body.style.overflow = "hidden";
    if (drawerClose) drawerClose.focus();
  }

  function closeDrawer(restoreFocus) {
    if (!drawerEl || drawerEl.hidden) return;
    drawerEl.hidden = true;
    if (drawerBackdrop) drawerBackdrop.hidden = true;
    document.body.style.overflow = "";
    currentDrawerSlug = null;
    if (restoreFocus && lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus();
    }
  }

  /* ---------- Event Wiring ---------- */
  chips.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeFilter = btn.getAttribute("data-filter") || "all";
      applyFilters();
    });
  });

  if (searchEl) {
    searchEl.addEventListener("input", applyFilters);
  }

  if (resetEl) {
    resetEl.addEventListener("click", function () {
      activeFilter = "all";
      if (searchEl) searchEl.value = "";
      applyFilters();
      if (searchEl) searchEl.focus();
    });
  }

  gridEl.addEventListener("click", function (ev) {
    var playBtn = ev.target.closest("[data-action='play']");
    if (playBtn) {
      openModal(playBtn.getAttribute("data-slug"), playBtn);
      return;
    }
    var drawerBtn = ev.target.closest("[data-action='details']");
    if (drawerBtn) {
      openDrawer(drawerBtn.getAttribute("data-slug"), drawerBtn);
    }
  });

  if (modalClose) {
    modalClose.addEventListener("click", function () {
      closeModal(true);
    });
  }

  if (modalEl) {
    modalEl.addEventListener("cancel", function (ev) {
      ev.preventDefault();
      closeModal(true);
    });
    modalEl.addEventListener("click", function (ev) {
      if (ev.target === modalEl) closeModal(true);
    });
  }

  if (modalDrawerBtn) {
    modalDrawerBtn.addEventListener("click", function () {
      if (currentModalSlug) openDrawer(currentModalSlug, lastTrigger);
    });
  }

  if (drawerClose) {
    drawerClose.addEventListener("click", function () {
      closeDrawer(true);
    });
  }

  if (drawerBackdrop) {
    drawerBackdrop.addEventListener("click", function () {
      closeDrawer(true);
    });
  }

  if (drawerPlayBtn) {
    drawerPlayBtn.addEventListener("click", function () {
      if (currentDrawerSlug) openModal(currentDrawerSlug, lastTrigger);
    });
  }

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      if (drawerEl && !drawerEl.hidden) {
        closeDrawer(true);
      } else if (modalEl && modalEl.open) {
        closeModal(true);
      }
    }
  });

  applyFilters();
})();
