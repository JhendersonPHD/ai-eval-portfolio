/* ===========================================================================
   case-study-taxonomy-lab.js — Client-side interactive SVG workbenches for
   site/case-study-taxonomy-lab.html (PF-25 / W55-2).
   Strict textContent-only DOM creation (zero HTML-string injection sinks
   and zero inline style mutations).
   Zero external network calls.
   =========================================================================== */
(function () {
  "use strict";

  var DATA = window.CASE_STUDY_TAXONOMY_LAB_DATA;
  if (!DATA) {
    return;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var TAB_ORDER = ["taxonomy", "breadcrumbs", "grant-rollup", "readability-print"];

  var state = {
    tab: "taxonomy",
    taxMode: "catalog",
    taxTag: "all",
    taxQuery: "",
    taxSort: "number",
    taxReadMax: 20,
    taxSelectedId: null,
    bcRoute: "all",
    bcFixDataset: "live",
    bcSelectedNode: null,
    grStatus: "all",
    grRc: "all",
    grSelectedDetail: null,
    rpCeiling: 2500,
    rpBand: "avg",
    rpPages: 2,
    rpSelectedSlug: null,
  };

  /* ---------- Safe DOM & SVG helpers ---------- */
  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function shortText(s, maxLen) {
    var str = String(s || "");
    if (str.length <= maxLen) {
      return str;
    }
    return str.slice(0, maxLen - 1) + "\u2026";
  }

  function fmtNum(n) {
    return Number(n).toLocaleString("en-US");
  }

  function csvCell(v) {
    var s = v === null || v === undefined ? "" : String(v);
    if (s.indexOf(",") !== -1 || s.indexOf('"') !== -1 || s.indexOf("\n") !== -1) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function downloadBlob(filename, content, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = el("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 500);
  }

  function makeTable(captionText, headers, rows, rightAlignCols) {
    var table = el("table", { class: "cst-table" });
    table.appendChild(el("caption", null, captionText));
    var thead = el("thead");
    var hr = el("tr");
    for (var i = 0; i < headers.length; i++) {
      hr.appendChild(
        el("th", { scope: "col", class: rightAlignCols && rightAlignCols[i] ? "cst-num" : null }, headers[i])
      );
    }
    thead.appendChild(hr);
    table.appendChild(thead);
    var tbody = el("tbody");
    for (var r = 0; r < rows.length; r++) {
      var tr = el("tr");
      var cells = rows[r];
      for (var c = 0; c < cells.length; c++) {
        var val = cells[c];
        var td = el("td", { class: rightAlignCols && rightAlignCols[c] ? "cst-num" : null });
        if (val && typeof val === "object" && val.badge) {
          td.appendChild(el("span", { class: val.cls }, val.badge));
        } else {
          td.textContent = val === null || val === undefined ? "\u2014" : String(val);
        }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    return table;
  }

  function setStatus(id, msg) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = msg;
    }
  }

  function setPressedGroup(containerId, attr, activeValue) {
    var box = document.getElementById(containerId);
    if (!box) {
      return;
    }
    var btns = box.querySelectorAll("button[" + attr + "]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", btns[i].getAttribute(attr) === String(activeValue) ? "true" : "false");
    }
  }

  /* ---------- Tabs ---------- */
  function activateTab(tabId, focusTab) {
    state.tab = tabId;
    for (var i = 0; i < TAB_ORDER.length; i++) {
      var id = TAB_ORDER[i];
      var tab = document.getElementById("tab-" + id);
      var panel = document.getElementById("panel-" + id);
      var active = id === tabId;
      if (tab) {
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.setAttribute("tabindex", active ? "0" : "-1");
        if (active && focusTab) {
          tab.focus();
        }
      }
      if (panel) {
        panel.hidden = !active;
      }
    }
  }

  function initTabs() {
    for (var i = 0; i < TAB_ORDER.length; i++) {
      (function (id, idx) {
        var btn = document.getElementById("tab-" + id);
        if (!btn) {
          return;
        }
        btn.addEventListener("click", function () {
          activateTab(id, false);
        });
        btn.addEventListener("keydown", function (ev) {
          var nextIdx = idx;
          if (ev.key === "ArrowRight") {
            nextIdx = (idx + 1) % TAB_ORDER.length;
          } else if (ev.key === "ArrowLeft") {
            nextIdx = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
          } else if (ev.key === "Home") {
            nextIdx = 0;
          } else if (ev.key === "End") {
            nextIdx = TAB_ORDER.length - 1;
          } else {
            return;
          }
          ev.preventDefault();
          activateTab(TAB_ORDER[nextIdx], true);
        });
      })(TAB_ORDER[i], i);
    }
  }

  /* ---------- LAB 01: CS 01-36 Taxonomy & Tag-Filter Matrix ---------- */
  function getTaxonomyPool() {
    if (state.taxMode === "fixture") {
      return DATA.case_study_filter_index.studies.map(function (s, i) {
        return {
          id: s.slug,
          cs_num: i + 1,
          label: "EX " + String(i + 1).padStart(2, "0"),
          title: s.title,
          summary: s.summary,
          href: s.url,
          tags: s.tags.slice(),
          in_index: false,
          has_digest_card: false,
          has_md_html: false,
          word_count: null,
          reading_time_minutes: null,
          section_count: null,
          digest_links: 0,
          provenance: "synthetic",
          year: s.year,
        };
      });
    }
    var base = DATA.catalog_cs36.map(function (item, idx) {
      return {
        id: item.id,
        cs_num: item.cs_num !== null ? item.cs_num : idx + 1,
        label: item.cs_num !== null ? "CS " + String(item.cs_num).padStart(2, "0") : "CS --",
        title: item.title,
        summary: item.summary,
        href: item.href,
        tags: item.tags.slice(),
        in_index: item.in_index,
        has_digest_card: item.has_digest_card,
        has_md_html: item.has_md_html,
        word_count: item.word_count,
        reading_time_minutes: item.reading_time_minutes,
        section_count: item.section_count,
        digest_links: item.digest_links,
        provenance: "site-audit",
      };
    });
    if (state.taxMode === "indexed") {
      return base.filter(function (x) { return x.in_index; });
    }
    if (state.taxMode === "digest") {
      return base.filter(function (x) { return x.has_digest_card; });
    }
    return base;
  }

  function matchesTaxonomyFilter(item) {
    if (state.taxTag !== "all" && item.tags.indexOf(state.taxTag) === -1) {
      return false;
    }
    if (item.reading_time_minutes !== null && item.reading_time_minutes > state.taxReadMax) {
      return false;
    }
    if (state.taxQuery) {
      var q = state.taxQuery.toLowerCase();
      var hay = [item.id, item.label, item.title, item.summary, item.tags.join(" ")].join(" ").toLowerCase();
      if (hay.indexOf(q) === -1) {
        return false;
      }
    }
    return true;
  }

  function sortTaxonomy(list) {
    var copy = list.slice();
    if (state.taxSort === "words") {
      copy.sort(function (a, b) {
        return (b.word_count || -1) - (a.word_count || -1) || a.cs_num - b.cs_num;
      });
    } else if (state.taxSort === "tags") {
      copy.sort(function (a, b) {
        return b.tags.length - a.tags.length || a.cs_num - b.cs_num;
      });
    } else if (state.taxSort === "title") {
      copy.sort(function (a, b) {
        return a.title.localeCompare(b.title);
      });
    } else {
      copy.sort(function (a, b) {
        return a.cs_num - b.cs_num || a.id.localeCompare(b.id);
      });
    }
    return copy;
  }

  function renderTaxTagTray(pool) {
    var tray = document.getElementById("tax-tag-chips");
    clear(tray);
    var counts = {};
    for (var i = 0; i < pool.length; i++) {
      for (var t = 0; t < pool[i].tags.length; t++) {
        var tag = pool[i].tags[t];
        counts[tag] = (counts[tag] || 0) + 1;
      }
    }
    var tags = Object.keys(counts).sort(function (a, b) {
      return counts[b] - counts[a] || a.localeCompare(b);
    });
    if (state.taxTag !== "all" && !counts[state.taxTag]) {
      state.taxTag = "all";
    }
    var topTags = tags.slice(0, 14);
    var allBtn = el("button", {
      type: "button",
      class: "cst-chip",
      "aria-pressed": state.taxTag === "all" ? "true" : "false",
    }, "all (" + pool.length + ")");
    allBtn.addEventListener("click", function () {
      state.taxTag = "all";
      renderTaxonomy();
    });
    tray.appendChild(allBtn);

    for (var k = 0; k < topTags.length; k++) {
      (function (tagName) {
        var b = el("button", {
          type: "button",
          class: "cst-chip",
          "aria-pressed": state.taxTag === tagName ? "true" : "false",
        }, tagName + " (" + counts[tagName] + ")");
        b.addEventListener("click", function () {
          state.taxTag = tagName;
          renderTaxonomy();
        });
        tray.appendChild(b);
      })(topTags[k]);
    }
    return { counts: counts, sorted: tags };
  }

  function renderTaxDetail(item) {
    var box = document.getElementById("tax-detail");
    clear(box);
    if (!item) {
      box.appendChild(el("p", { class: "cst-detail-body" }, "No study matches the active filter."));
      return;
    }
    box.appendChild(el("p", { class: "cst-detail-title" }, item.title));
    var metaParts = [item.label, item.id, "provenance: " + item.provenance];
    if (item.word_count !== null) {
      metaParts.push(fmtNum(item.word_count) + " words");
      metaParts.push(item.reading_time_minutes + " min @ 200 wpm");
      metaParts.push(item.section_count + " sections");
    }
    if (item.has_digest_card) {
      metaParts.push("digest card (" + item.digest_links + " links)");
    }
    if (item.has_md_html) {
      metaParts.push("md-html converted");
    }
    box.appendChild(el("p", { class: "cst-detail-meta" }, metaParts.join(" \u00b7 ")));
    box.appendChild(el("p", { class: "cst-detail-body" }, item.summary));
    var tagRow = el("div", { class: "cst-detail-tags" });
    for (var i = 0; i < item.tags.length; i++) {
      tagRow.appendChild(el("span", { class: "cst-tag-pill" }, item.tags[i]));
    }
    box.appendChild(tagRow);
  }

  function renderTaxonomy() {
    var pool = sortTaxonomy(getTaxonomyPool());
    var tagInfo = renderTaxTagTray(pool);
    var matched = pool.filter(matchesTaxonomyFilter);

    var modeTitles = {
      catalog: "Live CS 01\u201336 Catalog",
      indexed: "Long-Form Index (6)",
      digest: "Digest Cards (3)",
      fixture: "Filter Fixture (4 synthetic)",
    };
    document.getElementById("tax-mode-label").textContent = modeTitles[state.taxMode];
    document.getElementById("tax-match-badge").textContent = matched.length + " / " + pool.length + " MATCH";
    document.getElementById("tax-readmax-val").textContent =
      state.taxReadMax >= 20 ? "20 min (all)" : "\u2264 " + state.taxReadMax + " min";

    var selected = null;
    for (var s = 0; s < matched.length; s++) {
      if (matched[s].id === state.taxSelectedId) {
        selected = matched[s];
        break;
      }
    }
    if (!selected && matched.length > 0) {
      selected = matched[0];
      state.taxSelectedId = selected.id;
    }

    // SVG 1: Coverage Matrix
    var wrap = document.getElementById("tax-matrix-chart");
    clear(wrap);
    var cols = pool.length <= 6 ? pool.length : 9;
    var rows = Math.ceil(pool.length / cols);
    var cw = 114;
    var ch = 64;
    var gx = 10;
    var gy = 10;
    var vw = Math.max(460, cols * cw + (cols - 1) * gx + 20);
    var vh = rows * ch + (rows - 1) * gy + 24;
    var svg = svgEl("svg", {
      viewBox: "0 0 " + vw + " " + vh,
      role: "img",
      "aria-label": "Case-study taxonomy tile matrix showing " + matched.length + " of " + pool.length + " matching studies",
    });
    svg.appendChild(svgEl("title", null, "Case-Study Taxonomy Coverage Matrix"));

    var matchSet = {};
    for (var m = 0; m < matched.length; m++) {
      matchSet[matched[m].id] = true;
    }

    for (var idx = 0; idx < pool.length; idx++) {
      var item = pool[idx];
      var col = idx % cols;
      var row = Math.floor(idx / cols);
      var x = 10 + col * (cw + gx);
      var y = 12 + row * (ch + gy);
      var isMatch = !!matchSet[item.id];
      var isSel = selected && item.id === selected.id;
      var stroke = "#31425e";
      var fill = "#131a25";
      var accent = "#3ad6f2";
      if (item.provenance === "synthetic") {
        accent = "#b794ff";
        stroke = isMatch ? "#b794ff" : "#2a2740";
        fill = isMatch ? "#1a152e" : "#0e1118";
      } else if (item.in_index) {
        accent = "#3ee0a8";
        stroke = isMatch ? "#3ee0a8" : "#213832";
        fill = isMatch ? "#0d221c" : "#0e1118";
      } else if (item.has_digest_card) {
        accent = "#b794ff";
        stroke = isMatch ? "#b794ff" : "#2a2740";
        fill = isMatch ? "#1a152e" : "#0e1118";
      } else if (item.has_md_html) {
        accent = "#3ad6f2";
        stroke = isMatch ? "#2b6c80" : "#1d2635";
        fill = isMatch ? "#0d1f2d" : "#0e1118";
      }
      if (isSel) {
        stroke = "#eef2f8";
      }

      var g = svgEl("g", {
        class: "cst-svg-node",
        tabindex: "0",
        role: "button",
        "aria-label": item.label + ": " + shortText(item.title, 60) + (isMatch ? "" : " (filtered out)"),
        opacity: isMatch ? "1" : "0.3",
      });
      g.appendChild(svgEl("rect", {
        x: x, y: y, width: cw, height: ch, rx: 8,
        fill: fill, stroke: stroke, "stroke-width": isSel ? 2.5 : 1.4,
      }));
      g.appendChild(svgEl("rect", {
        x: x + 8, y: y + 8, width: 28, height: 4, rx: 2, fill: accent,
      }));
      g.appendChild(svgEl("text", {
        x: x + 8, y: y + 29, fill: "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 12, "font-weight": 700,
      }, item.label));
      var badgeTxt = item.reading_time_minutes !== null
        ? item.reading_time_minutes + "m"
        : item.has_digest_card
          ? "digest"
          : item.provenance === "synthetic"
            ? "synth"
            : item.tags.length + "t";
      g.appendChild(svgEl("text", {
        x: x + cw - 8, y: y + 29, fill: accent, "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5, "font-weight": 700,
      }, badgeTxt));
      g.appendChild(svgEl("text", {
        x: x + 8, y: y + 48, fill: "#c2cbda",
        "font-family": "system-ui, sans-serif", "font-size": 10,
      }, shortText(item.id.replace(/-/g, " "), 17)));

      (function (chosen) {
        g.addEventListener("click", function () {
          state.taxSelectedId = chosen.id;
          renderTaxonomy();
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            state.taxSelectedId = chosen.id;
            renderTaxonomy();
          }
        });
      })(item);
      svg.appendChild(g);
    }
    wrap.appendChild(svg);
    renderTaxDetail(selected);

    // SVG 2: Indexed Reading Time & Sections (always shows the 6 live case_study_index entries)
    var idxWrap = document.getElementById("tax-index-chart");
    clear(idxWrap);
    var entries = DATA.case_study_index.entries.slice().sort(function (a, b) {
      return b.reading_time_minutes - a.reading_time_minutes;
    });
    var isvg = svgEl("svg", {
      viewBox: "0 0 540 245",
      role: "img",
      "aria-label": "Bar chart of reading time in minutes for 6 indexed case studies at 200 words per minute",
    });
    isvg.appendChild(svgEl("title", null, "Indexed Case-Study Reading Time and Sections"));
    var maxMin = 20;
    var capX = 186 + (state.taxReadMax / maxMin) * 300;
    isvg.appendChild(svgEl("line", {
      x1: capX, y1: 18, x2: capX, y2: 210,
      stroke: "#f7b955", "stroke-width": 1.6, "stroke-dasharray": "5 4",
    }));
    isvg.appendChild(svgEl("text", {
      x: Math.min(capX, 495), y: 12, fill: "#f7b955", "text-anchor": "middle",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "cap " + state.taxReadMax + "m"));

    for (var ei = 0; ei < entries.length; ei++) {
      var ent = entries[ei];
      var by = 28 + ei * 30;
      var bw = (ent.reading_time_minutes / maxMin) * 300;
      var over = ent.reading_time_minutes > state.taxReadMax;
      isvg.appendChild(svgEl("text", {
        x: 178, y: by + 15, fill: "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, shortText(ent.id, 24)));
      isvg.appendChild(svgEl("rect", {
        x: 186, y: by + 2, width: 300, height: 18, rx: 4, fill: "#131a25",
      }));
      isvg.appendChild(svgEl("rect", {
        x: 186, y: by + 2, width: Math.max(8, bw), height: 18, rx: 4,
        fill: over ? "#ff7b89" : "#3ee0a8",
      }));
      isvg.appendChild(svgEl("text", {
        x: 494, y: by + 15, fill: over ? "#ff7b89" : "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, ent.reading_time_minutes + "m/" + ent.section_count + "s"));
    }
    isvg.appendChild(svgEl("text", {
      x: 186, y: 232, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "0m"));
    isvg.appendChild(svgEl("text", {
      x: 486, y: 232, fill: "#95a5bd", "text-anchor": "end",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "20m (@ 200 wpm)"));
    idxWrap.appendChild(isvg);

    // SVG 3: Top tag frequency
    var tagWrap = document.getElementById("tax-tags-chart");
    clear(tagWrap);
    var tsvg = svgEl("svg", {
      viewBox: "0 0 540 245",
      role: "img",
      "aria-label": "Top tag frequency across active case-study mode",
    });
    tsvg.appendChild(svgEl("title", null, "Top Tag Frequency"));
    var showTags = tagInfo.sorted.slice(0, 8);
    var maxCnt = showTags.length ? tagInfo.counts[showTags[0]] : 1;
    for (var ti = 0; ti < showTags.length; ti++) {
      var tn = showTags[ti];
      var cnt = tagInfo.counts[tn];
      var ty = 20 + ti * 26;
      var tw = (cnt / maxCnt) * 280;
      var activeT = state.taxTag === tn;
      tsvg.appendChild(svgEl("text", {
        x: 196, y: ty + 14, fill: activeT ? "#3ad6f2" : "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, shortText(tn, 26)));
      tsvg.appendChild(svgEl("rect", {
        x: 204, y: ty + 2, width: 280, height: 15, rx: 4, fill: "#131a25",
      }));
      tsvg.appendChild(svgEl("rect", {
        x: 204, y: ty + 2, width: Math.max(10, tw), height: 15, rx: 4,
        fill: activeT ? "#3ad6f2" : "#b794ff",
      }));
      tsvg.appendChild(svgEl("text", {
        x: 492, y: ty + 14, fill: "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, String(cnt)));
    }
    tagWrap.appendChild(tsvg);

    // KPIs
    var kpis = document.getElementById("tax-kpis");
    clear(kpis);
    var totalIndexedWords = DATA.case_study_index.entries.reduce(function (s, e) { return s + e.word_count; }, 0);
    var kpiItems = [
      [matched.length + " / " + pool.length, "matching studies"],
      [fmtNum(totalIndexedWords), "indexed words (6 studies)"],
      [String(DATA.case_study_digest.n_cards), "digest cards (root HTML)"],
      [String(DATA.case_study_filter_index.counts.tags), "synthetic filter tags"],
      [String(DATA.md_html_outputs_count), "md-html HTML files"],
    ];
    for (var ki = 0; ki < kpiItems.length; ki++) {
      var card = el("div", { class: "cst-kpi" });
      card.appendChild(el("strong", null, kpiItems[ki][0]));
      card.appendChild(el("span", null, kpiItems[ki][1]));
      kpis.appendChild(card);
    }

    // Accessible tables
    var tables = document.getElementById("tax-tables");
    clear(tables);
    tables.appendChild(makeTable(
      "Active case-study catalog (" + matched.length + " matching rows)",
      ["Study", "Slug", "Title", "Tags", "Words", "Min", "Sec", "Digest"],
      matched.map(function (m) {
        return [
          m.label,
          m.id,
          shortText(m.title, 72),
          m.tags.join(", "),
          m.word_count !== null ? fmtNum(m.word_count) : "\u2014",
          m.reading_time_minutes !== null ? m.reading_time_minutes : "\u2014",
          m.section_count !== null ? m.section_count : "\u2014",
          m.has_digest_card ? "Yes (" + m.digest_links + "L)" : "No",
        ];
      }),
      [false, false, false, false, true, true, true, false]
    ));
    tables.appendChild(makeTable(
      "runs/case-study-digest/results.json — 3 digest cards (site-audit)",
      ["Source HTML", "Title", "Links", "Abstract"],
      DATA.case_study_digest.cards.map(function (c) {
        return [c.source, shortText(c.title, 58), c.links.length, shortText(c.abstract, 110)];
      }),
      [false, false, true, false]
    ));
    tables.appendChild(makeTable(
      "runs/case-study-filter-index/report.json — 4 synthetic example studies",
      ["Slug", "Title", "Year", "Tags", "Summary"],
      DATA.case_study_filter_index.studies.map(function (s) {
        return [s.slug, s.title, s.year, s.tags.join(", "), s.summary];
      }),
      [false, false, true, false, false]
    ));
  }

  /* ---------- LAB 02: Breadcrumb Graph & HTML-Fix Audit ---------- */
  function renderBreadcrumbs() {
    var routes = DATA.breadcrumb_nav.routes;
    document.getElementById("bc-route-label").textContent =
      state.bcRoute === "all" ? "All routes (" + routes.length + ")" : state.bcRoute;
    document.getElementById("bc-fix-label").textContent =
      state.bcFixDataset === "live"
        ? "Live site (" + DATA.audit_html_fixes.live_site.pages + " pages)"
        : "Example fixture (" + DATA.audit_html_fixes.example_site.pages + " pages)";

    var fixRows = state.bcFixDataset === "live" ? DATA.live_fix_rows : DATA.example_fix_rows;
    var fixObj = state.bcFixDataset === "live" ? DATA.audit_html_fixes.live_site : DATA.audit_html_fixes.example_site;
    document.getElementById("bc-verdict-badge").textContent =
      state.bcFixDataset === "live"
        ? "10 P2 DUPLICATE IDs"
        : "4 FIXTURE FINDINGS (2 P1)";

    // SVG 1: Breadcrumb hierarchy graph
    var wrap = document.getElementById("bc-graph-chart");
    clear(wrap);
    var svg = svgEl("svg", {
      viewBox: "0 0 920 265",
      role: "img",
      "aria-label": "Breadcrumb navigation hierarchy from Home root across 3 routes and 9 crumbs",
    });
    svg.appendChild(svgEl("title", null, "Site Breadcrumb Hierarchy Graph"));

    var nodes = [
      { id: "home", name: DATA.breadcrumb_nav.home.name, url: DATA.breadcrumb_nav.home.url, route: "all", depth: 0, ok: true },
    ];
    // Root node
    var rx = 24;
    var ry = 104;
    var rw = 128;
    var rh = 52;

    var rowYs = [22, 104, 186];
    for (var ri = 0; ri < routes.length; ri++) {
      var rt = routes[ri];
      var y = rowYs[ri];
      var activeRt = state.bcRoute === "all" || state.bcRoute === rt.label;
      var col = ri === 0 ? "#3ad6f2" : ri === 1 ? "#3ee0a8" : "#b794ff";
      var prevX = rx + rw;
      var prevY = ry + rh / 2;

      for (var ci = 0; ci < rt.items.length; ci++) {
        var it = rt.items[ci];
        var nx = 216 + ci * 234;
        var nw = 190;
        var nh = 52;
        svg.appendChild(svgEl("line", {
          x1: prevX, y1: prevY, x2: nx, y2: y + nh / 2,
          stroke: activeRt ? col : "#233046", "stroke-width": activeRt ? 2 : 1,
          opacity: activeRt ? "0.85" : "0.25",
        }));
        var nid = rt.label + ":" + ci;
        var nObj = {
          id: nid,
          name: it.name,
          url: it.url,
          route: rt.label,
          depth: ci + 1,
          ok: rt.label_ok,
          pos: ci + 2,
        };
        nodes.push(nObj);
        var isSel = state.bcSelectedNode === nid;
        var g = svgEl("g", {
          class: "cst-svg-node",
          tabindex: "0",
          role: "button",
          "aria-label": rt.label + " crumb " + it.name + " (" + it.url + ")",
          opacity: activeRt ? "1" : "0.3",
        });
        g.appendChild(svgEl("rect", {
          x: nx, y: y, width: nw, height: nh, rx: 10,
          fill: "#131a25", stroke: isSel ? "#eef2f8" : col, "stroke-width": isSel ? 2.5 : 1.5,
        }));
        g.appendChild(svgEl("text", {
          x: nx + 12, y: y + 22, fill: "#eef2f8",
          "font-family": "system-ui, sans-serif", "font-size": 13, "font-weight": 700,
        }, it.name));
        g.appendChild(svgEl("text", {
          x: nx + 12, y: y + 40, fill: col,
          "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
        }, it.url + " (pos " + (ci + 2) + ")"));
        (function (chosenId) {
          g.addEventListener("click", function () {
            state.bcSelectedNode = chosenId;
            renderBreadcrumbs();
          });
          g.addEventListener("keydown", function (ev) {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              state.bcSelectedNode = chosenId;
              renderBreadcrumbs();
            }
          });
        })(nid);
        svg.appendChild(g);
        prevX = nx + nw;
        prevY = y + nh / 2;
      }
      svg.appendChild(svgEl("text", {
        x: 216, y: y - 6, fill: "#95a5bd",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
      }, rt.label + " \u00b7 label_ok: " + String(rt.label_ok)));
    }

    // Draw Home root on top
    var homeSel = !state.bcSelectedNode || state.bcSelectedNode === "home";
    var hg = svgEl("g", { class: "cst-svg-node", tabindex: "0", role: "button", "aria-label": "Home root /" });
    hg.appendChild(svgEl("rect", {
      x: rx, y: ry, width: rw, height: rh, rx: 10,
      fill: "#0d1f2d", stroke: homeSel ? "#eef2f8" : "#3ad6f2", "stroke-width": homeSel ? 2.5 : 1.8,
    }));
    hg.appendChild(svgEl("text", {
      x: rx + rw / 2, y: ry + 23, fill: "#eef2f8", "text-anchor": "middle",
      "font-family": "system-ui, sans-serif", "font-size": 14, "font-weight": 700,
    }, "Home"));
    hg.appendChild(svgEl("text", {
      x: rx + rw / 2, y: ry + 41, fill: "#3ad6f2", "text-anchor": "middle",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 11,
    }, "/ (pos 1)"));
    hg.addEventListener("click", function () {
      state.bcSelectedNode = "home";
      renderBreadcrumbs();
    });
    svg.appendChild(hg);
    wrap.appendChild(svg);

    // Detail box
    var selectedNode = nodes[0];
    for (var ni = 0; ni < nodes.length; ni++) {
      if (nodes[ni].id === state.bcSelectedNode) {
        selectedNode = nodes[ni];
        break;
      }
    }
    var dbox = document.getElementById("bc-detail");
    clear(dbox);
    dbox.appendChild(el("p", { class: "cst-detail-title" }, "Breadcrumb Node: " + selectedNode.name));
    dbox.appendChild(el("p", { class: "cst-detail-meta" },
      "route: " + selectedNode.route + " \u00b7 url: " + selectedNode.url + " \u00b7 depth: " + selectedNode.depth + " \u00b7 label_ok: " + selectedNode.ok));
    dbox.appendChild(el("p", { class: "cst-detail-body" },
      "Source: runs/breadcrumb-nav/report.json (synthetic fixture: " + DATA.breadcrumb_nav.source + "). Live HTML-fix note: " + DATA.audit_html_fixes.live_site.finding_note));

    // SVG 2: HTML fixes by kind
    var fwrap = document.getElementById("bc-fixes-chart");
    clear(fwrap);
    var kinds = Object.keys(fixObj.counts_by_kind);
    var fsvg = svgEl("svg", {
      viewBox: "0 0 540 220",
      role: "img",
      "aria-label": "HTML fix findings by kind for " + state.bcFixDataset + " site",
    });
    fsvg.appendChild(svgEl("title", null, "HTML Fix Findings by Kind"));
    var maxK = 1;
    for (var ki = 0; ki < kinds.length; ki++) {
      maxK = Math.max(maxK, fixObj.counts_by_kind[kinds[ki]]);
    }
    for (var kj = 0; kj < kinds.length; kj++) {
      var kn = kinds[kj];
      var kc = fixObj.counts_by_kind[kn];
      var ky = 30 + kj * 38;
      var kw = (kc / maxK) * 260;
      fsvg.appendChild(svgEl("text", {
        x: 184, y: ky + 16, fill: "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 11,
      }, kn));
      fsvg.appendChild(svgEl("rect", { x: 194, y: ky + 2, width: 260, height: 22, rx: 4, fill: "#131a25" }));
      fsvg.appendChild(svgEl("rect", {
        x: 194, y: ky + 2, width: Math.max(12, kw), height: 22, rx: 4,
        fill: kn === "duplicate_id" ? "#f7b955" : kn.indexOf("missing") !== -1 ? "#ff7b89" : "#b794ff",
      }));
      fsvg.appendChild(svgEl("text", {
        x: 464, y: ky + 17, fill: "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 11, "font-weight": 700,
      }, String(kc)));
    }
    fsvg.appendChild(svgEl("text", {
      x: 18, y: 204, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "pages: " + fixObj.pages + " \u00b7 rc: " + fixObj.rc + " \u00b7 priorities: " + JSON.stringify(fixObj.counts_by_priority)));
    fwrap.appendChild(fsvg);

    // SVG 3: case-study-md-html element telemetry
    var mwrap = document.getElementById("bc-mdhtml-chart");
    clear(mwrap);
    var mcounts = DATA.case_study_md_html.counts;
    var mkeys = Object.keys(mcounts);
    var msvg = svgEl("svg", {
      viewBox: "0 0 540 220",
      role: "img",
      "aria-label": "Element counts from runs/case-study-md-html/report.json",
    });
    msvg.appendChild(svgEl("title", null, "Markdown-to-HTML Element Telemetry"));
    var maxM = 4;
    for (var mi = 0; mi < mkeys.length; mi++) {
      var mk = mkeys[mi];
      var mv = mcounts[mk];
      var my = 16 + mi * 26;
      var mw = (mv / maxM) * 260;
      msvg.appendChild(svgEl("text", {
        x: 150, y: my + 14, fill: "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 11,
      }, mk));
      msvg.appendChild(svgEl("rect", { x: 160, y: my + 2, width: 260, height: 17, rx: 4, fill: "#131a25" }));
      msvg.appendChild(svgEl("rect", { x: 160, y: my + 2, width: Math.max(12, mw), height: 17, rx: 4, fill: "#3ad6f2" }));
      msvg.appendChild(svgEl("text", {
        x: 430, y: my + 14, fill: "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 11,
      }, String(mv)));
    }
    msvg.appendChild(svgEl("text", {
      x: 16, y: 208, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "folder output: " + DATA.md_html_outputs_count + " .html files (33 studies + 1 example)"));
    mwrap.appendChild(msvg);

    // KPIs
    var kpis = document.getElementById("bc-kpis");
    clear(kpis);
    var kItems = [
      [DATA.breadcrumb_nav.counts.routes + " / " + DATA.breadcrumb_nav.counts.crumbs, "routes / crumbs"],
      [String(DATA.audit_html_fixes.live_site.pages), "live pages audited"],
      [String(DATA.audit_html_fixes.live_site.counts_by_kind.duplicate_id), "live P2 duplicate IDs"],
      ["0 / 0", "missing href / img alt"],
      [String(DATA.md_html_outputs_count), "md-html HTML artifacts"],
    ];
    for (var bi = 0; bi < kItems.length; bi++) {
      var kcBox = el("div", { class: "cst-kpi" });
      kcBox.appendChild(el("strong", null, kItems[bi][0]));
      kcBox.appendChild(el("span", null, kItems[bi][1]));
      kpis.appendChild(kcBox);
    }

    // Accessible tables
    var tables = document.getElementById("bc-tables");
    clear(tables);
    tables.appendChild(makeTable(
      "runs/breadcrumb-nav/report.json — 3 routes / 9 crumbs (synthetic)",
      ["Route", "Label OK", "Depth", "Crumb Name", "URL"],
      routes.reduce(function (acc, r) {
        for (var j = 0; j < r.items.length; j++) {
          acc.push([r.label, r.label_ok ? "Yes" : "No", j + 1, r.items[j].name, r.items[j].url]);
        }
        return acc;
      }, []),
      [false, false, true, false, false]
    ));
    tables.appendChild(makeTable(
      state.bcFixDataset === "live"
        ? "runs/audit-html-fixes/live_fix_table.md — 10 P2 findings (site-audit)"
        : "runs/audit-html-fixes/fix_table.md — 4 findings (synthetic example_site)",
      ["Priority", "Page", "Line", "Kind", "Target", "Recommended Fix"],
      fixRows.map(function (r) {
        return [
          { badge: r.priority, cls: r.priority === "P1" ? "cst-pill-bad" : r.priority === "P2" ? "cst-pill-warn" : "cst-pill-ok" },
          r.page, r.line, r.kind, r.target, r.fix,
        ];
      }),
      [false, false, true, false, false, false]
    ));
    tables.appendChild(makeTable(
      "runs/case-study-md-html/report.json — Element counts",
      ["Element Type", "Count"],
      mkeys.map(function (k) { return [k, mcounts[k]]; }),
      [false, true]
    ));
  }

  /* ---------- LAB 03: Grant-Evidence & Site-Audit Rollup Scorecard ---------- */
  function arcPath(cx, cy, rOuter, rInner, startAngle, endAngle) {
    var large = endAngle - startAngle > Math.PI ? 1 : 0;
    var x1 = cx + rOuter * Math.cos(startAngle);
    var y1 = cy + rOuter * Math.sin(startAngle);
    var x2 = cx + rOuter * Math.cos(endAngle);
    var y2 = cy + rOuter * Math.sin(endAngle);
    var x3 = cx + rInner * Math.cos(endAngle);
    var y3 = cy + rInner * Math.sin(endAngle);
    var x4 = cx + rInner * Math.cos(startAngle);
    var y4 = cy + rInner * Math.sin(startAngle);
    return [
      "M", x1.toFixed(2), y1.toFixed(2),
      "A", rOuter, rOuter, 0, large, 1, x2.toFixed(2), y2.toFixed(2),
      "L", x3.toFixed(2), y3.toFixed(2),
      "A", rInner, rInner, 0, large, 0, x4.toFixed(2), y4.toFixed(2),
      "Z",
    ].join(" ");
  }

  function renderGrantRollup() {
    var grantFiltered = DATA.grant_rows.filter(function (r) {
      return state.grStatus === "all" || r.status === state.grStatus;
    });
    var membersFiltered = DATA.site_audit_rollup.members.filter(function (m) {
      return state.grRc === "all" || String(m.rc) === state.grRc;
    });

    document.getElementById("gr-grant-label").textContent =
      state.grStatus === "all" ? "All (" + DATA.grant_rows.length + ")" : state.grStatus + " (" + grantFiltered.length + ")";
    document.getElementById("gr-rollup-label").textContent =
      state.grRc === "all" ? "All scripts (6)" : "rc=" + state.grRc + " (" + membersFiltered.length + ")";

    // SVG 1: Donut chart
    var dwrap = document.getElementById("gr-donut-chart");
    clear(dwrap);
    var gs = DATA.grant_evidence_table.summary;
    var slices = [
      { key: "Satisfied", count: gs.n_satisfied, color: "#3ee0a8" },
      { key: "At risk", count: gs.n_at_risk, color: "#f7b955" },
      { key: "Not started", count: gs.n_not_started, color: "#ff7b89" },
    ];
    var dsvg = svgEl("svg", {
      viewBox: "0 0 540 230",
      role: "img",
      "aria-label": "Grant compliance donut chart: 3 satisfied, 2 at risk, 1 not started (50 percent)",
    });
    dsvg.appendChild(svgEl("title", null, "Grant Compliance Donut"));
    var angle = -Math.PI / 2;
    for (var si = 0; si < slices.length; si++) {
      var sl = slices[si];
      var span = (sl.count / gs.n_total) * Math.PI * 2;
      var activeSl = state.grStatus === "all" || state.grStatus === sl.key;
      var g = svgEl("g", {
        class: "cst-svg-node",
        tabindex: "0",
        role: "button",
        "aria-label": sl.key + ": " + sl.count + " of " + gs.n_total,
        opacity: activeSl ? "1" : "0.3",
      });
      g.appendChild(svgEl("path", {
        d: arcPath(136, 114, 86, 52, angle + 0.02, angle + span - 0.02),
        fill: sl.color,
        stroke: state.grStatus === sl.key ? "#eef2f8" : "#07090e",
        "stroke-width": state.grStatus === sl.key ? 2.5 : 1.5,
      }));
      (function (kName) {
        g.addEventListener("click", function () {
          state.grStatus = state.grStatus === kName ? "all" : kName;
          setPressedGroup("gr-grant-chips", "data-gr-status", state.grStatus);
          renderGrantRollup();
        });
      })(sl.key);
      dsvg.appendChild(g);
      angle += span;
    }
    dsvg.appendChild(svgEl("text", {
      x: 136, y: 112, fill: "#eef2f8", "text-anchor": "middle",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 24, "font-weight": 700,
    }, gs.compliance_pct + "%"));
    dsvg.appendChild(svgEl("text", {
      x: 136, y: 131, fill: "#95a5bd", "text-anchor": "middle",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
    }, gs.n_satisfied + "/" + gs.n_total + " satisfied"));

    // Side timeline summary of the 6 grant items
    for (var gi = 0; gi < DATA.grant_rows.length; gi++) {
      var grow = DATA.grant_rows[gi];
      var gy = 28 + gi * 32;
      var inF = state.grStatus === "all" || state.grStatus === grow.status;
      var dotC = grow.status === "Satisfied" ? "#3ee0a8" : grow.status === "At risk" ? "#f7b955" : "#ff7b89";
      dsvg.appendChild(svgEl("circle", { cx: 258, cy: gy + 8, r: 5, fill: dotC, opacity: inF ? "1" : "0.25" }));
      dsvg.appendChild(svgEl("text", {
        x: 272, y: gy + 12, fill: inF ? "#eef2f8" : "#64748b",
        "font-family": "system-ui, sans-serif", "font-size": 11.2,
      }, shortText(grow.requirement, 26)));
      dsvg.appendChild(svgEl("text", {
        x: 524, y: gy + 12, fill: dotC, "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
      }, grow.due === "\u2014" ? grow.agency : grow.due));
    }
    dwrap.appendChild(dsvg);

    // SVG 2: Rollup member bars
    var rwrap = document.getElementById("gr-rollup-chart");
    clear(rwrap);
    var rsvg = svgEl("svg", {
      viewBox: "0 0 540 230",
      role: "img",
      "aria-label": "Site audit rollup scorecard across 6 member scripts showing 41 failed and 11 advisories",
    });
    rsvg.appendChild(svgEl("title", null, "Site-Audit Rollup Member Checks"));
    var allM = DATA.site_audit_rollup.members;
    var maxBar = 42;
    for (var mi = 0; mi < allM.length; mi++) {
      var mem = allM[mi];
      var my = 20 + mi * 33;
      var activeM = state.grRc === "all" || String(mem.rc) === state.grRc;
      var fw = (mem.failed / maxBar) * 260;
      var aw = (mem.advisories / maxBar) * 260;
      var mg = svgEl("g", {
        class: "cst-svg-node",
        tabindex: "0",
        role: "button",
        "aria-label": mem.member + ": rc=" + mem.rc + ", " + mem.failed + " failed, " + mem.advisories + " advisories",
        opacity: activeM ? "1" : "0.28",
      });
      mg.appendChild(svgEl("text", {
        x: 138, y: my + 16, fill: "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 11,
      }, mem.member));
      mg.appendChild(svgEl("rect", { x: 146, y: my + 2, width: 260, height: 19, rx: 4, fill: "#131a25" }));
      if (mem.failed === 0 && mem.advisories === 0) {
        mg.appendChild(svgEl("rect", { x: 146, y: my + 2, width: 20, height: 19, rx: 4, fill: "#3ee0a8" }));
      } else {
        if (mem.failed > 0) {
          mg.appendChild(svgEl("rect", { x: 146, y: my + 2, width: Math.max(8, fw), height: 19, rx: 4, fill: "#ff7b89" }));
        }
        if (mem.advisories > 0) {
          mg.appendChild(svgEl("rect", {
            x: 146 + fw, y: my + 2, width: Math.max(8, aw), height: 19, rx: 4, fill: "#f7b955",
          }));
        }
      }
      mg.appendChild(svgEl("text", {
        x: 416, y: my + 16, fill: mem.rc === 0 ? "#3ee0a8" : "#ff7b89",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5, "font-weight": 700,
      }, "rc=" + mem.rc + " (" + mem.failed + "F/" + mem.advisories + "A)"));
      (function (chosenMem) {
        mg.addEventListener("click", function () {
          state.grSelectedDetail = chosenMem;
          renderGrantRollup();
        });
      })(mem);
      rsvg.appendChild(mg);
    }
    rwrap.appendChild(rsvg);

    // Detail box
    var dbox = document.getElementById("gr-detail");
    clear(dbox);
    var det = state.grSelectedDetail || allM[0];
    dbox.appendChild(el("p", { class: "cst-detail-title" }, "Rollup Script: " + det.member + " (" + det.script + ")"));
    dbox.appendChild(el("p", { class: "cst-detail-meta" },
      "rc=" + det.rc + " \u00b7 failed=" + det.failed + " \u00b7 advisories=" + det.advisories + " \u00b7 sha256: " + det.output_sha256.slice(0, 16) + "\u2026"));
    dbox.appendChild(el("p", { class: "cst-detail-body" },
      det.label + " \u2014 counts: " + JSON.stringify(det.counts) + " \u00b7 Grant fixture html_sha256: " + DATA.grant_evidence_table.html_sha256.slice(0, 16) + "\u2026"));

    // KPIs
    var kpis = document.getElementById("gr-kpis");
    clear(kpis);
    var kItems = [
      [gs.compliance_pct + "%", "grant compliance (3/6)"],
      ["0", "grant schema violations"],
      ["0 / 1,837", "broken internal links"],
      [String(DATA.site_audit_rollup.combined.failed), "rollup failed (40 H-skip + 1 WB)"],
      [String(DATA.site_audit_rollup.combined.advisories), "rollup advisories"],
    ];
    for (var ki = 0; ki < kItems.length; ki++) {
      var kc = el("div", { class: "cst-kpi" });
      kc.appendChild(el("strong", null, kItems[ki][0]));
      kc.appendChild(el("span", null, kItems[ki][1]));
      kpis.appendChild(kc);
    }

    // Tables
    var tables = document.getElementById("gr-tables");
    clear(tables);
    tables.appendChild(makeTable(
      "runs/grant-evidence-table/grant_evidence_table.html — " + grantFiltered.length + " matching requirements (synthetic)",
      ["Requirement", "Level", "Agency", "Evidence", "Status", "Due"],
      grantFiltered.map(function (r) {
        return [
          r.requirement, r.level, r.agency, r.evidence,
          {
            badge: r.status,
            cls: r.status === "Satisfied" ? "cst-pill-ok" : r.status === "At risk" ? "cst-pill-warn" : "cst-pill-bad",
          },
          r.due,
        ];
      })
    ));
    tables.appendChild(makeTable(
      "reports/site-audit-rollup-2026-12-24.json — " + membersFiltered.length + " matching scripts",
      ["Member", "Script", "RC", "Failed", "Advisories", "SHA-256 (prefix)"],
      membersFiltered.map(function (m) {
        return [
          m.member, m.script,
          { badge: String(m.rc), cls: m.rc === 0 ? "cst-pill-ok" : "cst-pill-bad" },
          m.failed, m.advisories, m.output_sha256.slice(0, 12),
        ];
      }),
      [false, false, false, true, true, false]
    ));
    var censusKeys = Object.keys(DATA.site_audit_rollup.combined_census);
    tables.appendChild(makeTable(
      "Combined census keys (8 keys)",
      ["Audit Key", "Count"],
      censusKeys.map(function (k) { return [k, DATA.site_audit_rollup.combined_census[k]]; }),
      [false, true]
    ));
  }

  /* ---------- LAB 04: Reading-Level, Word-Budget & Resume Print-Budget ---------- */
  function renderReadabilityPrint() {
    var wb = DATA.word_budget_reading_time;
    var rls = DATA.reading_level_score;
    var rpb = DATA.resume_print_budget;
    var pages = wb.per_page;
    var wpm = wb.rates_wpm[state.rpBand];

    var overCount = 0;
    for (var oc = 0; oc < pages.length; oc++) {
      if (pages[oc].prose_words > state.rpCeiling) {
        overCount++;
      }
    }

    document.getElementById("rp-ceiling-val").textContent = fmtNum(state.rpCeiling) + " words";
    document.getElementById("rp-band-label").textContent = state.rpBand + " (" + wpm + " wpm)";
    var targetLines = state.rpPages * rpb.budget.page_lines;
    document.getElementById("rp-pages-label").textContent =
      state.rpPages + (state.rpPages === 1 ? " page (" : " pages (") + targetLines + " lines)";
    document.getElementById("rp-budget-badge").textContent =
      overCount === 0
        ? "0 OVER " + fmtNum(state.rpCeiling) + " BUDGET"
        : overCount + " OVER " + fmtNum(state.rpCeiling) + " BUDGET";

    // SVG 1: Stacked zone-word bars vs active ceiling
    var wwrap = document.getElementById("rp-words-chart");
    clear(wwrap);
    var wsvg = svgEl("svg", {
      viewBox: "0 0 920 250",
      role: "img",
      "aria-label": "Stacked word budget breakdown across 6 case studies against " + state.rpCeiling + " prose word ceiling",
    });
    wsvg.appendChild(svgEl("title", null, "Case-Study Zone-Word Breakdown"));
    var maxTotal = 3800;
    var plotX = 246;
    var plotW = 540;
    var ceilX = plotX + (Math.min(state.rpCeiling, maxTotal) / maxTotal) * plotW;

    wsvg.appendChild(svgEl("line", {
      x1: ceilX, y1: 16, x2: ceilX, y2: 212,
      stroke: "#f7b955", "stroke-width": 2, "stroke-dasharray": "6 4",
    }));
    wsvg.appendChild(svgEl("text", {
      x: ceilX, y: 12, fill: "#f7b955", "text-anchor": "middle",
      "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5, "font-weight": 700,
    }, "prose ceiling " + fmtNum(state.rpCeiling)));

    var selectedPage = pages[0];
    for (var pi = 0; pi < pages.length; pi++) {
      var pg = pages[pi];
      var slug = pg.path.split("/").pop().replace(".html", "");
      if (state.rpSelectedSlug === slug) {
        selectedPage = pg;
      }
      var py = 26 + pi * 30;
      var pw = (pg.prose_words / maxTotal) * plotW;
      var cw = (pg.zone_words.code / maxTotal) * plotW;
      var chw = (pg.zone_words.chrome / maxTotal) * plotW;
      var isOver = pg.prose_words > state.rpCeiling;
      var pgMin = pg.minutes[state.rpBand];

      var rowG = svgEl("g", {
        class: "cst-svg-node",
        tabindex: "0",
        role: "button",
        "aria-label": slug + ": " + pg.prose_words + " prose words, " + pgMin + " min",
      });
      rowG.appendChild(svgEl("text", {
        x: plotX - 10, y: py + 15, fill: state.rpSelectedSlug === slug ? "#eef2f8" : "#c2cbda", "text-anchor": "end",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, shortText(slug, 32)));
      rowG.appendChild(svgEl("rect", { x: plotX, y: py + 2, width: plotW, height: 19, rx: 4, fill: "#131a25" }));
      rowG.appendChild(svgEl("rect", { x: plotX, y: py + 2, width: Math.max(4, pw), height: 19, rx: 3, fill: isOver ? "#ff7b89" : "#3ad6f2" }));
      rowG.appendChild(svgEl("rect", { x: plotX + pw, y: py + 2, width: Math.max(2, cw), height: 19, fill: "#b794ff" }));
      rowG.appendChild(svgEl("rect", { x: plotX + pw + cw, y: py + 2, width: Math.max(2, chw), height: 19, fill: "#95a5bd" }));
      rowG.appendChild(svgEl("text", {
        x: plotX + plotW + 10, y: py + 15, fill: isOver ? "#ff7b89" : "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10.5,
      }, fmtNum(pg.prose_words) + "p \u00b7 " + pgMin + "m"));

      (function (chosenSlug) {
        rowG.addEventListener("click", function () {
          state.rpSelectedSlug = chosenSlug;
          renderReadabilityPrint();
        });
      })(slug);
      wsvg.appendChild(rowG);
    }
    wsvg.appendChild(svgEl("text", { x: plotX, y: 236, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, "0"));
    wsvg.appendChild(svgEl("text", { x: plotX + plotW / 2, y: 236, fill: "#95a5bd", "text-anchor": "middle", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, "1,900 words"));
    wsvg.appendChild(svgEl("text", { x: plotX + plotW, y: 236, fill: "#95a5bd", "text-anchor": "end", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, "3,800 words"));
    wwrap.appendChild(wsvg);

    var selSlug = selectedPage.path.split("/").pop().replace(".html", "");
    var dbox = document.getElementById("rp-detail");
    clear(dbox);
    dbox.appendChild(el("p", { class: "cst-detail-title" }, selSlug));
    dbox.appendChild(el("p", { class: "cst-detail-meta" },
      "prose: " + fmtNum(selectedPage.prose_words) + " \u00b7 code: " + fmtNum(selectedPage.zone_words.code) +
      " \u00b7 chrome: " + fmtNum(selectedPage.zone_words.chrome) + " \u00b7 avg sentence: " + selectedPage.avg_sentence_words +
      " words (" + selectedPage.sentence_count + " sentences)"));
    dbox.appendChild(el("p", { class: "cst-detail-body" },
      "Reading-time estimates: avg (238 wpm) = " + selectedPage.minutes.avg + " min \u00b7 scan (200 wpm) = " +
      selectedPage.minutes.scan + " min \u00b7 technical (175 wpm) = " + selectedPage.minutes.technical + " min. " +
      "Advisory A2: no published 'N min read' claim."));

    // SVG 2: Reading-level score comparison
    var rlwrap = document.getElementById("rp-readlevel-chart");
    clear(rlwrap);
    var rlsvg = svgEl("svg", {
      viewBox: "0 0 540 225",
      role: "img",
      "aria-label": "Reading-level passive ratio and jargon density across clean.md, defective.md, and no_prose.md",
    });
    rlsvg.appendChild(svgEl("title", null, "Reading-Level Score Metrics"));
    var docs = rls.documents;
    for (var di = 0; di < docs.length; di++) {
      var doc = docs[di];
      var dy = 28 + di * 62;
      rlsvg.appendChild(svgEl("text", {
        x: 16, y: dy + 14, fill: "#eef2f8",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 12, "font-weight": 700,
      }, doc.name + " (" + doc.words + "w, " + doc.sentences + "s, avg " + doc.avg_words + "w)"));
      // Passive bar (0..40% scale)
      var passPct = doc.passive_ratio * 100;
      var passW = (Math.min(passPct, 40) / 40) * 180;
      rlsvg.appendChild(svgEl("text", { x: 16, y: dy + 35, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, "passive"));
      rlsvg.appendChild(svgEl("rect", { x: 76, y: dy + 24, width: 180, height: 14, rx: 3, fill: "#131a25" }));
      rlsvg.appendChild(svgEl("rect", { x: 76, y: dy + 24, width: Math.max(2, passW), height: 14, rx: 3, fill: passPct > 10 ? "#ff7b89" : "#3ee0a8" }));
      // 10% cap tick
      rlsvg.appendChild(svgEl("line", { x1: 76 + (10 / 40) * 180, y1: dy + 22, x2: 76 + (10 / 40) * 180, y2: dy + 40, stroke: "#f7b955", "stroke-width": 1.5 }));
      rlsvg.appendChild(svgEl("text", { x: 262, y: dy + 35, fill: passPct > 10 ? "#ff7b89" : "#c2cbda", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, passPct.toFixed(1) + "%"));
      // Jargon bar (0..10% scale)
      var jargPct = doc.jargon_density * 100;
      var jargW = (Math.min(jargPct, 10) / 10) * 140;
      rlsvg.appendChild(svgEl("text", { x: 312, y: dy + 35, fill: "#95a5bd", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, "jargon"));
      rlsvg.appendChild(svgEl("rect", { x: 358, y: dy + 24, width: 140, height: 14, rx: 3, fill: "#131a25" }));
      rlsvg.appendChild(svgEl("rect", { x: 358, y: dy + 24, width: Math.max(2, jargW), height: 14, rx: 3, fill: jargPct > 5 ? "#ff7b89" : "#3ad6f2" }));
      rlsvg.appendChild(svgEl("line", { x1: 358 + 70, y1: dy + 22, x2: 358 + 70, y2: dy + 40, stroke: "#f7b955", "stroke-width": 1.5 }));
      rlsvg.appendChild(svgEl("text", { x: 504, y: dy + 35, fill: jargPct > 5 ? "#ff7b89" : "#c2cbda", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10 }, jargPct.toFixed(1) + "%"));
    }
    rlsvg.appendChild(svgEl("text", {
      x: 16, y: 212, fill: "#f7b955", "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
    }, "Amber ticks = caps (passive \u2264 10%, jargon \u2264 5%). Findings: " + rls.findings.length + " (J1/J2/P1/S1/X1)."));
    rlwrap.appendChild(rlsvg);

    // SVG 3: Resume print budget meter
    var rmwrap = document.getElementById("rp-resume-chart");
    clear(rmwrap);
    var secObj = rpb.section_estimates["runs/resume-print/cv.html"];
    var secKeys = Object.keys(secObj);
    var secTotal = secKeys.reduce(function (s, k) { return s + secObj[k]; }, 0);
    var rmsub = svgEl("svg", {
      viewBox: "0 0 540 225",
      role: "img",
      "aria-label": "Resume print-budget line meter: " + secTotal + " used of " + targetLines + " lines",
    });
    rmsub.appendChild(svgEl("title", null, "Resume Print-Budget Line Meter"));
    var secColors = ["#3ad6f2", "#3ee0a8", "#b794ff", "#f7b955"];
    var curX = 24;
    var barW = 492;
    rmsub.appendChild(svgEl("rect", { x: 24, y: 40, width: barW, height: 34, rx: 6, fill: "#131a25", stroke: "#233046" }));
    for (var si = 0; si < secKeys.length; si++) {
      var sn = secKeys[si];
      var sl = secObj[sn];
      var sw = (sl / targetLines) * barW;
      rmsub.appendChild(svgEl("rect", { x: curX, y: 42, width: Math.max(4, sw), height: 30, fill: secColors[si % secColors.length] }));
      curX += sw;
    }
    if (state.rpPages === 2) {
      rmsub.appendChild(svgEl("line", {
        x1: 24 + barW / 2, y1: 30, x2: 24 + barW / 2, y2: 84,
        stroke: "#eef2f8", "stroke-width": 1.6, "stroke-dasharray": "4 3",
      }));
      rmsub.appendChild(svgEl("text", {
        x: 24 + barW / 2, y: 24, fill: "#eef2f8", "text-anchor": "middle",
        "font-family": "ui-monospace, Menlo, monospace", "font-size": 10,
      }, "Page 1/2 split (62L)"));
    }
    rmsub.appendChild(svgEl("text", {
      x: 24, y: 98, fill: "#3ee0a8", "font-family": "ui-monospace, Menlo, monospace", "font-size": 12, "font-weight": 700,
    }, secTotal + " / " + targetLines + " lines used (" + ((secTotal / targetLines) * 100).toFixed(1) + "%) \u00b7 " + (targetLines - secTotal) + " lines headroom"));
    for (var sj = 0; sj < secKeys.length; sj++) {
      var key = secKeys[sj];
      var sy = 122 + sj * 22;
      rmsub.appendChild(svgEl("rect", { x: 24, y: sy - 9, width: 11, height: 11, rx: 3, fill: secColors[sj % secColors.length] }));
      rmsub.appendChild(svgEl("text", { x: 44, y: sy, fill: "#c2cbda", "font-family": "ui-monospace, Menlo, monospace", "font-size": 11 }, key));
      rmsub.appendChild(svgEl("text", { x: 516, y: sy, fill: "#eef2f8", "text-anchor": "end", "font-family": "ui-monospace, Menlo, monospace", "font-size": 11 }, secObj[key] + " lines (" + (secObj[key] * rpb.budget.line_mm).toFixed(1) + " mm)"));
    }
    rmwrap.appendChild(rmsub);

    // KPIs
    var kpis = document.getElementById("rp-kpis");
    clear(kpis);
    var totalMinBand = pages.reduce(function (s, p) { return s + p.minutes[state.rpBand]; }, 0);
    var kItems = [
      [fmtNum(wb.totals.prose_words), "total prose words"],
      [fmtNum(wb.totals.code_words), "total code words"],
      [totalMinBand + " min", "total read (" + state.rpBand + ")"],
      [String(rls.findings.length), "reading-level findings"],
      [secTotal + "/" + targetLines + "L", "cv.html budget used"],
    ];
    for (var ki = 0; ki < kItems.length; ki++) {
      var kc = el("div", { class: "cst-kpi" });
      kc.appendChild(el("strong", null, kItems[ki][0]));
      kc.appendChild(el("span", null, kItems[ki][1]));
      kpis.appendChild(kc);
    }

    // Accessible tables
    var tables = document.getElementById("rp-tables");
    clear(tables);
    tables.appendChild(makeTable(
      "reports/word-budget-reading-time-2026-12-24.json — 6 pages (ceiling: " + fmtNum(state.rpCeiling) + " words)",
      ["Page", "Prose", "Code", "Chrome", "Avg Sent", "Avg Min", "Scan Min", "Tech Min", "Status"],
      pages.map(function (p) {
        var nm = p.path.split("/").pop();
        var over = p.prose_words > state.rpCeiling;
        return [
          nm, fmtNum(p.prose_words), fmtNum(p.zone_words.code), fmtNum(p.zone_words.chrome),
          p.avg_sentence_words, p.minutes.avg, p.minutes.scan, p.minutes.technical,
          { badge: over ? "OVER" : "OK", cls: over ? "cst-pill-bad" : "cst-pill-ok" },
        ];
      }),
      [false, true, true, true, true, true, true, true, false]
    ));
    tables.appendChild(makeTable(
      "reports/reading-level-score.json — 3 fixture documents",
      ["Document", "Words", "Sentences", "Avg Words", "Passive %", "Jargon %", "Undefined Acronyms"],
      docs.map(function (d) {
        return [
          d.name, d.words, d.sentences, d.avg_words.toFixed(2),
          (d.passive_ratio * 100).toFixed(1) + "%",
          (d.jargon_density * 100).toFixed(1) + "%",
          d.undefined_acronyms.length ? d.undefined_acronyms.join(", ") : "\u2014",
        ];
      }),
      [false, true, true, true, true, true, false]
    ));
    tables.appendChild(makeTable(
      "reports/reading-level-score.json — 6 law findings",
      ["File", "Law", "Kind", "Line", "Detail"],
      rls.findings.map(function (f) {
        return [f.file, f.law, f.kind, f.line, f.detail];
      }),
      [false, false, false, true, false]
    ));
    tables.appendChild(makeTable(
      "reports/resume-print-budget-audit.json — Section estimates (cv.html)",
      ["Section", "Lines", "Height (mm)", "% of 1-Page (62L)"],
      secKeys.map(function (k) {
        return [k, secObj[k], (secObj[k] * rpb.budget.line_mm).toFixed(1), ((secObj[k] / rpb.budget.page_lines) * 100).toFixed(1) + "%"];
      }),
      [false, true, true, true]
    ));
  }

  /* ---------- Print-Only <= 2-Page Evidence Brief ---------- */
  function buildPrintBrief() {
    var root = document.getElementById("cst-print-brief");
    clear(root);

    // Page 1: Taxonomy, Breadcrumbs & HTML Fixes
    root.appendChild(el("h2", { class: "cst-pb-heading" }, "Page 1 — Taxonomy Coverage (CS 01-36), Breadcrumbs & Live HTML Fixes"));
    var g1 = el("div", { class: "cst-pb-grid" });

    var b1 = el("div", { class: "cst-pb-box" });
    b1.appendChild(el("h3", null, "1. Dataset Provenance (11 JSONs: 231/231 runs/ wired)"));
    b1.appendChild(el("p", null, "7 runs/ JSONs + 4 reports/ JSONs = 5 site-audit + 6 synthetic, N = 95 primary items, pii_paths = 0."));
    b1.appendChild(makePrintTable(
      ["Source", "Type", "N"],
      DATA.sources.map(function (s) {
        return [s.key, s.provenance, s.n_primary];
      })
    ));
    g1.appendChild(b1);

    var b2 = el("div", { class: "cst-pb-box" });
    b2.appendChild(el("h3", null, "2. Indexed Long-Form Case Studies (case_study_index.json)"));
    b2.appendChild(el("p", null, "6 live site/case-studies/*.html pages scored at 200 wpm + 3 root digest cards."));
    b2.appendChild(makePrintTable(
      ["Study ID", "Words", "Min", "Sec"],
      DATA.case_study_index.entries.map(function (e) {
        return [shortText(e.id, 30), fmtNum(e.word_count), e.reading_time_minutes, e.section_count];
      })
    ));
    g1.appendChild(b2);

    var b3 = el("div", { class: "cst-pb-box" });
    b3.appendChild(el("h3", null, "3. Breadcrumb Graph (breadcrumb-nav/report.json)"));
    b3.appendChild(el("p", null, "Synthetic fixture: Home -> 3 routes -> 9 crumbs (all label_ok: true)."));
    b3.appendChild(makePrintTable(
      ["Route", "Crumbs", "Final URL"],
      DATA.breadcrumb_nav.routes.map(function (r) {
        return [r.label, r.items.length, r.items[r.items.length - 1].url];
      })
    ));
    g1.appendChild(b3);

    var b4 = el("div", { class: "cst-pb-box" });
    b4.appendChild(el("h3", null, "4. Live HTML Fix Audit (audit-html-fixes/report.json)"));
    b4.appendChild(el("p", null, "56 live pages: 0 missing_href, 0 img_alt_missing, 10 P2 duplicate_id on proof-matrix.html (#cs-27..#cs-36)."));
    b4.appendChild(makePrintTable(
      ["Dataset", "Pages", "Findings", "P1/P2/P3"],
      [
        ["live_site", DATA.audit_html_fixes.live_site.pages, 10, "0 / 10 / 0"],
        ["example_site (synth)", DATA.audit_html_fixes.example_site.pages, 4, "2 / 1 / 1"],
      ]
    ));
    g1.appendChild(b4);
    root.appendChild(g1);

    // Page 2: Grant Evidence, Site-Audit Rollup, Readability & Print Budget
    root.appendChild(el("h2", { class: "cst-pb-heading cst-pb-break" }, "Page 2 — Grant Evidence, Site-Audit Rollup, Readability & Resume Print Budget"));
    var g2 = el("div", { class: "cst-pb-grid" });

    var b5 = el("div", { class: "cst-pb-box" });
    b5.appendChild(el("h3", null, "5. Grant Compliance Checklist (synthetic, 3/6 = 50%)"));
    b5.appendChild(el("p", null, "Schema violations: 0. html_sha256: " + DATA.grant_evidence_table.html_sha256.slice(0, 14) + "..."));
    b5.appendChild(makePrintTable(
      ["Requirement", "Agency", "Status", "Due"],
      DATA.grant_rows.map(function (r) {
        return [shortText(r.requirement, 26), r.agency, r.status, r.due];
      })
    ));
    g2.appendChild(b5);

    var b6 = el("div", { class: "cst-pb-box" });
    b6.appendChild(el("h3", null, "6. Site-Audit Rollup (2026-12-24, 6 scripts)"));
    b6.appendChild(el("p", null, "0 broken internal links / 1,837 refs; 41 failed (40 H-skip, 1 WB); 11 advisories."));
    b6.appendChild(makePrintTable(
      ["Member", "RC", "Failed", "Adv"],
      DATA.site_audit_rollup.members.map(function (m) {
        return [m.member, m.rc, m.failed, m.advisories];
      })
    ));
    g2.appendChild(b6);

    var b7 = el("div", { class: "cst-pb-box" });
    b7.appendChild(el("h3", null, "7. Word Budget (2,500 ceiling, 9,919 prose words)"));
    b7.appendChild(el("p", null, "1 page over ceiling: qwen4-3toad-mtp-cache-agent914 (2,952 words)."));
    b7.appendChild(makePrintTable(
      ["Page", "Prose", "Code", "Avg m"],
      DATA.word_budget_reading_time.per_page.map(function (p) {
        return [shortText(p.path.split("/").pop().replace(".html", ""), 26), fmtNum(p.prose_words), fmtNum(p.zone_words.code), p.minutes.avg];
      })
    ));
    g2.appendChild(b7);

    var b8 = el("div", { class: "cst-pb-box" });
    b8.appendChild(el("h3", null, "8. Reading Level & Resume Print Budget"));
    b8.appendChild(el("p", null, "cv.html: 32/62 lines used (51.6%, 261 mm usable). 1 advisory: widows_orphans_missing."));
    var sec = DATA.resume_print_budget.section_estimates["runs/resume-print/cv.html"];
    b8.appendChild(makePrintTable(
      ["Resume / Doc", "Metric", "Status"],
      [
        ["Summary / Exp / Edu / Skills", "4 / 17 / 7 / 4 lines", "32/62L OK"],
        ["clean.md (70w)", "0% pass / 0% jarg", "Clean"],
        ["defective.md (76w)", "33.3% pass / 5.3% jarg", "5 findings"],
        ["no_prose.md (0w)", "undefined", "X1 finding"],
      ]
    ));
    g2.appendChild(b8);
    root.appendChild(g2);
  }

  function makePrintTable(headers, rows) {
    var t = el("table", { class: "cst-pb-table" });
    var th = el("thead");
    var hr = el("tr");
    for (var i = 0; i < headers.length; i++) {
      hr.appendChild(el("th", { scope: "col" }, headers[i]));
    }
    th.appendChild(hr);
    t.appendChild(th);
    var tb = el("tbody");
    for (var r = 0; r < rows.length; r++) {
      var tr = el("tr");
      for (var c = 0; c < rows[r].length; c++) {
        tr.appendChild(el("td", null, String(rows[r][c])));
      }
      tb.appendChild(tr);
    }
    t.appendChild(tb);
    return t;
  }

  /* ---------- Exports & Copy CLI ---------- */
  function handleExport(lab, fmt) {
    var filename = "pf25-" + lab + "." + fmt;
    var statusId = lab === "taxonomy" ? "tax-status" : lab === "breadcrumbs" ? "bc-status" : lab === "grant-rollup" ? "gr-status" : "rp-status";
    var payload = null;
    var rows = null;

    if (lab === "taxonomy") {
      var matched = sortTaxonomy(getTaxonomyPool()).filter(matchesTaxonomyFilter);
      payload = { mode: state.taxMode, tag: state.taxTag, read_max: state.taxReadMax, count: matched.length, items: matched };
      rows = [["label", "id", "title", "tags", "word_count", "reading_time_minutes", "section_count", "provenance"]];
      for (var i = 0; i < matched.length; i++) {
        var m = matched[i];
        rows.push([m.label, m.id, m.title, m.tags.join("|"), m.word_count, m.reading_time_minutes, m.section_count, m.provenance]);
      }
    } else if (lab === "breadcrumbs") {
      var fixes = state.bcFixDataset === "live" ? DATA.live_fix_rows : DATA.example_fix_rows;
      payload = { breadcrumb_nav: DATA.breadcrumb_nav, audit_html_fixes: DATA.audit_html_fixes, case_study_md_html: DATA.case_study_md_html, rows: fixes };
      rows = [["priority", "page", "line", "kind", "target", "detail", "fix"]];
      for (var j = 0; j < fixes.length; j++) {
        var f = fixes[j];
        rows.push([f.priority, f.page, f.line, f.kind, f.target, f.detail, f.fix]);
      }
    } else if (lab === "grant-rollup") {
      payload = { grant_evidence_table: DATA.grant_evidence_table, grant_rows: DATA.grant_rows, site_audit_rollup: DATA.site_audit_rollup };
      rows = [["type", "name", "status_or_rc", "detail"]];
      for (var g = 0; g < DATA.grant_rows.length; g++) {
        var gr = DATA.grant_rows[g];
        rows.push(["grant", gr.requirement, gr.status, gr.agency + " | " + gr.due]);
      }
      for (var rm = 0; rm < DATA.site_audit_rollup.members.length; rm++) {
        var mm = DATA.site_audit_rollup.members[rm];
        rows.push(["rollup", mm.member, "rc=" + mm.rc, mm.failed + " failed / " + mm.advisories + " advisories"]);
      }
    } else {
      payload = {
        ceiling: state.rpCeiling,
        band: state.rpBand,
        resume_pages: state.rpPages,
        word_budget_reading_time: DATA.word_budget_reading_time,
        reading_level_score: DATA.reading_level_score,
        resume_print_budget: DATA.resume_print_budget,
      };
      rows = [["page", "prose_words", "code_words", "chrome_words", "minutes_avg", "minutes_scan", "minutes_technical"]];
      for (var p = 0; p < DATA.word_budget_reading_time.per_page.length; p++) {
        var pg = DATA.word_budget_reading_time.per_page[p];
        rows.push([pg.path, pg.prose_words, pg.zone_words.code, pg.zone_words.chrome, pg.minutes.avg, pg.minutes.scan, pg.minutes.technical]);
      }
    }

    if (fmt === "json") {
      downloadBlob(filename, JSON.stringify(payload, null, 2), "application/json;charset=utf-8");
    } else {
      var csv = rows.map(function (r) { return r.map(csvCell).join(","); }).join("\n") + "\n";
      downloadBlob(filename, csv, "text/csv;charset=utf-8");
    }
    setStatus(statusId, "Exported " + filename);
  }

  function wireControls() {
    // Export buttons
    var exBtns = document.querySelectorAll("button[data-export][data-lab]");
    for (var i = 0; i < exBtns.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          handleExport(btn.getAttribute("data-lab"), btn.getAttribute("data-export"));
        });
      })(exBtns[i]);
    }

    // Copy CLI buttons
    var cpBtns = document.querySelectorAll("button[data-copy-target]");
    for (var c = 0; c < cpBtns.length; c++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var targetId = btn.getAttribute("data-copy-target");
          var pre = document.getElementById(targetId);
          if (!pre) {
            return;
          }
          var orig = btn.textContent;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(pre.textContent).then(function () {
              btn.textContent = "Copied!";
              setTimeout(function () { btn.textContent = orig; }, 1400);
            }, function () {
              btn.textContent = "Copy unavailable";
              setTimeout(function () { btn.textContent = orig; }, 1400);
            });
          } else {
            btn.textContent = "Select & copy";
            setTimeout(function () { btn.textContent = orig; }, 1400);
          }
        });
      })(cpBtns[c]);
    }

    // Lab 01 controls
    var modeBtns = document.querySelectorAll("#tax-mode-chips button[data-tax-mode]");
    for (var m = 0; m < modeBtns.length; m++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.taxMode = btn.getAttribute("data-tax-mode");
          state.taxTag = "all";
          state.taxSelectedId = null;
          setPressedGroup("tax-mode-chips", "data-tax-mode", state.taxMode);
          renderTaxonomy();
        });
      })(modeBtns[m]);
    }
    document.getElementById("tax-readmax").addEventListener("input", function (ev) {
      state.taxReadMax = Number(ev.target.value);
      renderTaxonomy();
    });
    document.getElementById("tax-search").addEventListener("input", function (ev) {
      state.taxQuery = ev.target.value.trim();
      renderTaxonomy();
    });
    document.getElementById("tax-sort").addEventListener("change", function (ev) {
      state.taxSort = ev.target.value;
      renderTaxonomy();
    });
    document.getElementById("tax-reset-btn").addEventListener("click", function () {
      state.taxMode = "catalog";
      state.taxTag = "all";
      state.taxQuery = "";
      state.taxSort = "number";
      state.taxReadMax = 20;
      document.getElementById("tax-search").value = "";
      document.getElementById("tax-sort").value = "number";
      document.getElementById("tax-readmax").value = "20";
      setPressedGroup("tax-mode-chips", "data-tax-mode", "catalog");
      renderTaxonomy();
    });

    // Lab 02 controls
    var bcRouteBtns = document.querySelectorAll("#bc-route-chips button[data-bc-route]");
    for (var br = 0; br < bcRouteBtns.length; br++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.bcRoute = btn.getAttribute("data-bc-route");
          setPressedGroup("bc-route-chips", "data-bc-route", state.bcRoute);
          renderBreadcrumbs();
        });
      })(bcRouteBtns[br]);
    }
    var bcFixBtns = document.querySelectorAll("#bc-fix-chips button[data-bc-fix]");
    for (var bf = 0; bf < bcFixBtns.length; bf++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.bcFixDataset = btn.getAttribute("data-bc-fix");
          setPressedGroup("bc-fix-chips", "data-bc-fix", state.bcFixDataset);
          renderBreadcrumbs();
        });
      })(bcFixBtns[bf]);
    }

    // Lab 03 controls
    var grStatusBtns = document.querySelectorAll("#gr-grant-chips button[data-gr-status]");
    for (var gs = 0; gs < grStatusBtns.length; gs++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.grStatus = btn.getAttribute("data-gr-status");
          setPressedGroup("gr-grant-chips", "data-gr-status", state.grStatus);
          renderGrantRollup();
        });
      })(grStatusBtns[gs]);
    }
    var grRcBtns = document.querySelectorAll("#gr-rollup-chips button[data-gr-rc]");
    for (var gr = 0; gr < grRcBtns.length; gr++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.grRc = btn.getAttribute("data-gr-rc");
          setPressedGroup("gr-rollup-chips", "data-gr-rc", state.grRc);
          renderGrantRollup();
        });
      })(grRcBtns[gr]);
    }

    // Lab 04 controls
    document.getElementById("rp-ceiling").addEventListener("input", function (ev) {
      state.rpCeiling = Number(ev.target.value);
      renderReadabilityPrint();
    });
    var rpBandBtns = document.querySelectorAll("#rp-band-chips button[data-rp-band]");
    for (var rb = 0; rb < rpBandBtns.length; rb++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.rpBand = btn.getAttribute("data-rp-band");
          setPressedGroup("rp-band-chips", "data-rp-band", state.rpBand);
          renderReadabilityPrint();
        });
      })(rpBandBtns[rb]);
    }
    var rpPageBtns = document.querySelectorAll("#rp-pages-chips button[data-rp-pages]");
    for (var rp = 0; rp < rpPageBtns.length; rp++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.rpPages = Number(btn.getAttribute("data-rp-pages"));
          setPressedGroup("rp-pages-chips", "data-rp-pages", String(state.rpPages));
          renderReadabilityPrint();
        });
      })(rpPageBtns[rp]);
    }
  }

  initTabs();
  wireControls();
  renderTaxonomy();
  renderBreadcrumbs();
  renderGrantRollup();
  renderReadabilityPrint();
  buildPrintBrief();
})();
