/* Generated read-only from 13 committed runs/ artifacts (12 synthetic + 1 deterministic site-audit).
 * Strictly offline, zero CDN, zero local home paths (pii_paths=0), zero RFC1918 IPs.
 */
window.CALIBRATION_PARETO_LAB_DATA = {
  "schema": "l3-portfolio/calibration-pareto-lab-data/v1",
  "pii_paths": 0,
  "n_datasets": 13,
  "n_primary_total": 1103,
  "sources": [
    {
      "key": "action_cost_pareto_card",
      "path": "runs/action-cost-pareto-card/result.json",
      "provenance": "synthetic",
      "n_primary": 24,
      "unit": "tasks (4 configs x 6 tasks)"
    },
    {
      "key": "csv_pareto_scatter_cost",
      "path": "runs/csv-pareto-scatter-cost/summary.json",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "models (cost vs accuracy)"
    },
    {
      "key": "csv_pareto_scatter",
      "path": "runs/csv-pareto-scatter/summary.json",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "models (latency vs accuracy)"
    },
    {
      "key": "latency_percentile_boxplot",
      "path": "runs/latency-percentile-boxplot/result.json",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "runs (p10-p90 percentiles)"
    },
    {
      "key": "csv_reliability_curve",
      "path": "runs/csv-reliability-curve/results.json",
      "provenance": "synthetic",
      "n_primary": 925,
      "unit": "samples across 10 confidence bins"
    },
    {
      "key": "visual_qa_rag_chunk_curve",
      "path": "runs/visual-qa-rag-chunk-curve/results.json",
      "provenance": "site-audit",
      "n_primary": 2,
      "unit": "viewport x page QA cells"
    },
    {
      "key": "prompt_ablation_matrix",
      "path": "runs/prompt-ablation-matrix/result.json",
      "provenance": "synthetic",
      "n_primary": 9,
      "unit": "cells (3 variants x 3 categories)"
    },
    {
      "key": "prompt_complexity_buckets",
      "path": "runs/prompt-complexity-buckets/results.json",
      "provenance": "synthetic",
      "n_primary": 40,
      "unit": "tasks across 9 step x constraint cells"
    },
    {
      "key": "prompt_pack_exporter",
      "path": "runs/prompt-pack-exporter/results.json",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "prompt cards (6 rubric items, 2 exemplars)"
    },
    {
      "key": "rubric_diff_html",
      "path": "runs/rubric-diff-html/summary.json",
      "provenance": "synthetic",
      "n_primary": 5,
      "unit": "criteria rows (v1=4, v2=4)"
    },
    {
      "key": "safety_rubric_weighted_stacked",
      "path": "runs/safety-rubric-weighted-stacked/input.json",
      "provenance": "synthetic",
      "n_primary": 72,
      "unit": "findings across 5 categories"
    },
    {
      "key": "tool_schema_drift",
      "path": "runs/tool-schema-drift/results.json",
      "provenance": "synthetic",
      "n_primary": 5,
      "unit": "parameters on browser_navigate"
    },
    {
      "key": "bench_changelog_diff_card",
      "path": "runs/bench-changelog-diff-card/results.json",
      "provenance": "synthetic",
      "n_primary": 2,
      "unit": "version pairs (3 versions x 3 tasks)"
    }
  ],
  "action_cost_pareto_card": {
    "census": {
      "configs": 4,
      "dominated": 2,
      "frontier": 2,
      "tasks": 24
    },
    "configs": [
      {
        "config": "baseline",
        "cost": 3.0,
        "dominated_by": [
          "plan-first"
        ],
        "on_frontier": false,
        "rate": 0.833,
        "steps_total": 18,
        "tasks": 6
      },
      {
        "config": "plan-first",
        "cost": 2.5,
        "dominated_by": [],
        "on_frontier": true,
        "rate": 1.0,
        "steps_total": 15,
        "tasks": 6
      },
      {
        "config": "retry-cheap",
        "cost": 1.833,
        "dominated_by": [],
        "on_frontier": true,
        "rate": 0.667,
        "steps_total": 11,
        "tasks": 6
      },
      {
        "config": "verify-heavy",
        "cost": 4.333,
        "dominated_by": [
          "baseline",
          "plan-first"
        ],
        "on_frontier": false,
        "rate": 0.833,
        "steps_total": 26,
        "tasks": 6
      }
    ],
    "findings": [
      {
        "config": "baseline",
        "cost": 3.0,
        "dominated_by": [
          "plan-first"
        ],
        "rate": 0.833
      },
      {
        "config": "verify-heavy",
        "cost": 4.333,
        "dominated_by": [
          "baseline",
          "plan-first"
        ],
        "rate": 0.833
      }
    ],
    "frontier": [
      "retry-cheap",
      "plan-first"
    ],
    "html_sha256": "8549fd75769db6619bdc8f68b3b640ed674454d69ef24cb9c9b8d94de2e6f6fa",
    "schema": "l3-portfolio/action-cost-pareto-card/v1",
    "title": "Synthetic CUA action-cost vs success-rate",
    "verdict": "FAIL"
  },
  "csv_pareto_scatter_cost": {
    "csv": "tools/csv_pareto_scatter_cost_example.csv",
    "x_axis": "cost",
    "x_column": "cost_usd_per_1k",
    "x_label": "cost (USD per 1k tasks)",
    "n_models": 6,
    "n_frontier": 4,
    "n_dominated": 2,
    "frontier": [
      "free-tier",
      "frontier-cheap",
      "frontier-mid",
      "frontier-rich"
    ],
    "dominated": [
      "dominated-dear",
      "dominated-slow"
    ],
    "frontier_segments": [
      {
        "from": "free-tier",
        "to": "frontier-cheap",
        "d_x": 0.05,
        "d_accuracy_pct": 7.0,
        "x_per_accuracy_point": 0.0071428571428571435
      },
      {
        "from": "frontier-cheap",
        "to": "frontier-mid",
        "d_x": 0.35000000000000003,
        "d_accuracy_pct": 22.0,
        "x_per_accuracy_point": 0.01590909090909091
      },
      {
        "from": "frontier-mid",
        "to": "frontier-rich",
        "d_x": 0.7999999999999999,
        "d_accuracy_pct": 4.0,
        "x_per_accuracy_point": 0.19999999999999998
      }
    ],
    "models": [
      {
        "model": "frontier-cheap",
        "cost_usd_per_1k": 0.05,
        "accuracy_pct": 62.0,
        "on_frontier": true
      },
      {
        "model": "frontier-mid",
        "cost_usd_per_1k": 0.4,
        "accuracy_pct": 84.0,
        "on_frontier": true
      },
      {
        "model": "frontier-rich",
        "cost_usd_per_1k": 1.2,
        "accuracy_pct": 88.0,
        "on_frontier": true
      },
      {
        "model": "dominated-slow",
        "cost_usd_per_1k": 3.0,
        "accuracy_pct": 80.0,
        "on_frontier": false
      },
      {
        "model": "dominated-dear",
        "cost_usd_per_1k": 0.9,
        "accuracy_pct": 71.0,
        "on_frontier": false
      },
      {
        "model": "free-tier",
        "cost_usd_per_1k": 0.0,
        "accuracy_pct": 55.0,
        "on_frontier": true
      }
    ]
  },
  "csv_pareto_scatter": {
    "csv": "tools/csv_pareto_scatter_example.csv",
    "n_models": 6,
    "n_frontier": 3,
    "n_dominated": 3,
    "frontier": [
      "alpha",
      "epsilon",
      "zeta"
    ],
    "dominated": [
      "beta",
      "delta",
      "gamma"
    ],
    "models": [
      {
        "model": "alpha",
        "latency_ms": 100.0,
        "accuracy_pct": 90.0,
        "on_frontier": true
      },
      {
        "model": "beta",
        "latency_ms": 200.0,
        "accuracy_pct": 85.0,
        "on_frontier": false
      },
      {
        "model": "gamma",
        "latency_ms": 400.0,
        "accuracy_pct": 60.0,
        "on_frontier": false
      },
      {
        "model": "delta",
        "latency_ms": 150.0,
        "accuracy_pct": 70.0,
        "on_frontier": false
      },
      {
        "model": "epsilon",
        "latency_ms": 100.0,
        "accuracy_pct": 90.0,
        "on_frontier": true
      },
      {
        "model": "zeta",
        "latency_ms": 300.0,
        "accuracy_pct": 92.0,
        "on_frontier": true
      }
    ]
  },
  "latency_percentile_boxplot": {
    "benchmark": "synthetic-eval-latency-sweep",
    "census": {
      "n_runs": 3
    },
    "fastest_run": {
      "id": "optimized",
      "p50": 120.0
    },
    "prefix": "lpb",
    "runs": [
      {
        "id": "baseline",
        "percentiles": {
          "p10": 120.0,
          "p25": 180.0,
          "p50": 240.0,
          "p75": 320.0,
          "p90": 480.0
        }
      },
      {
        "id": "optimized",
        "percentiles": {
          "p10": 60.0,
          "p25": 90.0,
          "p50": 120.0,
          "p75": 160.0,
          "p90": 240.0
        }
      },
      {
        "id": "verbose",
        "percentiles": {
          "p10": 300.0,
          "p25": 420.0,
          "p50": 560.0,
          "p75": 700.0,
          "p90": 950.0
        }
      }
    ],
    "schema": "l3-portfolio/latency-percentile-boxplot/v1",
    "svg_sha256": "5c75fae27d5a2cfda1489859f5a147dc0d9236aea41ffc284ed3e09f044d053d",
    "thresholds": {
      "max_p50": 500.0
    },
    "unit": "ms",
    "verdict": "PASS",
    "vmax": 950.0
  },
  "csv_reliability_curve": {
    "schema": "l3-portfolio/csv-reliability-curve/v1",
    "title": "Model calibration reliability curve",
    "n_bins": 10,
    "n_samples": 925,
    "ece": 0.116595,
    "mce": 0.18,
    "weighted_mean_confidence": 0.57465,
    "weighted_observed_accuracy": 0.458055,
    "max_abs_gap_bin": "b90-100",
    "bins": [
      {
        "bin": "b00-10",
        "mean_confidence": 0.05,
        "observed_accuracy": 0.04,
        "n_samples": 40,
        "weight": 0.043243,
        "gap": -0.01,
        "direction": "overconfident"
      },
      {
        "bin": "b10-20",
        "mean_confidence": 0.15,
        "observed_accuracy": 0.11,
        "n_samples": 55,
        "weight": 0.059459,
        "gap": -0.04,
        "direction": "overconfident"
      },
      {
        "bin": "b20-30",
        "mean_confidence": 0.25,
        "observed_accuracy": 0.2,
        "n_samples": 70,
        "weight": 0.075676,
        "gap": -0.05,
        "direction": "overconfident"
      },
      {
        "bin": "b30-40",
        "mean_confidence": 0.35,
        "observed_accuracy": 0.27,
        "n_samples": 85,
        "weight": 0.091892,
        "gap": -0.08,
        "direction": "overconfident"
      },
      {
        "bin": "b40-50",
        "mean_confidence": 0.45,
        "observed_accuracy": 0.36,
        "n_samples": 96,
        "weight": 0.103784,
        "gap": -0.09,
        "direction": "overconfident"
      },
      {
        "bin": "b50-60",
        "mean_confidence": 0.55,
        "observed_accuracy": 0.43,
        "n_samples": 110,
        "weight": 0.118919,
        "gap": -0.12,
        "direction": "overconfident"
      },
      {
        "bin": "b60-70",
        "mean_confidence": 0.65,
        "observed_accuracy": 0.52,
        "n_samples": 124,
        "weight": 0.134054,
        "gap": -0.13,
        "direction": "overconfident"
      },
      {
        "bin": "b70-80",
        "mean_confidence": 0.75,
        "observed_accuracy": 0.6,
        "n_samples": 131,
        "weight": 0.141622,
        "gap": -0.15,
        "direction": "overconfident"
      },
      {
        "bin": "b80-90",
        "mean_confidence": 0.85,
        "observed_accuracy": 0.68,
        "n_samples": 118,
        "weight": 0.127568,
        "gap": -0.17,
        "direction": "overconfident"
      },
      {
        "bin": "b90-100",
        "mean_confidence": 0.95,
        "observed_accuracy": 0.77,
        "n_samples": 96,
        "weight": 0.103784,
        "gap": -0.18,
        "direction": "overconfident"
      }
    ],
    "csv": "csv_reliability_curve_example.csv"
  },
  "visual_qa_rag_chunk_curve": {
    "config": {
      "ARTIFACT_METADATA_FIELDS": [
        "seed",
        "seed_policy",
        "config",
        "config_sha256"
      ],
      "FORCE_EAGER_JS": "\nasync () => {\n  const imgs = Array.from(document.querySelectorAll('img[loading=\"lazy\"]'));\n  imgs.forEach(i => { i.loading = 'eager'; });\n  const deadline = Date.now() + 6000;\n  while (Date.now() < deadline) {\n    if (imgs.every(i => i.complete)) break;\n    await new Promise(r => setTimeout(r, 100));\n  }\n  return imgs.length;\n}\n",
      "PROBE_JS": "\n() => {\n  const vw = document.documentElement.clientWidth;\n  const out = {vw: vw, docW: document.documentElement.scrollWidth,\n               elements: [], text: [], unresolved: [], media: []};\n\n  // An <svg> root clips its own descendants to the viewBox by spec; that\n  // is viewport geometry, not a layout defect, so it never counts as a\n  // clipping ancestor.  Keep walking to the nearest HTML scroll context.\n  const overflowCtx = el => {\n    let n = el.parentElement;\n    while (n) {\n      if (n.tagName.toLowerCase() !== 'svg') {\n        const o = getComputedStyle(n).overflowX;\n        if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip')\n          return {mode: o, sel: n.tagName + '.' + String(n.className || '').slice(0, 40)};\n      }\n      n = n.parentElement;\n    }\n    return null;\n  };\n\n  for (const el of document.querySelectorAll('body *')) {\n    const r = el.getBoundingClientRect();\n    if (!r.width && !r.height) continue;\n    if (r.right <= vw + 1) continue;\n    const ctx = overflowCtx(el);\n    out.elements.push({\n      tag: el.tagName,\n      cls: String(el.className && el.className.baseVal !== undefined\n                  ? el.className.baseVal : el.className || '').slice(0, 50),\n      right: Math.round(r.right),\n      ctx: ctx ? ctx.mode : 'none',\n      ctxSel: ctx ? ctx.sel : ''\n    });\n  }\n\n  const chan = s => (s.match(/[\\d.]+/g) || []).map(Number);\n  const lum = c => {\n    const s = c.slice(0, 3).map(v => {\n      v /= 255;\n      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);\n    });\n    return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];\n  };\n  const ratio = (a, b) => {\n    const L1 = lum(a), L2 = lum(b);\n    return (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);\n  };\n  // Source-over compositing of a possibly translucent colour onto an\n  // opaque backdrop, the way the browser paints it.\n  const over = (fg, bg) => {\n    const a = fg.length > 3 ? fg[3] : 1;\n    if (a >= 1) return fg.slice(0, 3);\n    return [0, 1, 2].map(i => Math.round(fg[i] * a + bg[i] * (1 - a)));\n  };\n  const solidBg = el => {\n    let n = el;\n    while (n) {\n      const c = chan(getComputedStyle(n).backgroundColor);\n      if (c.length >= 3 && (c.length < 4 || c[3] > 0.9)) return c.slice(0, 3);\n      n = n.parentElement;\n    }\n    return [255, 255, 255];\n  };\n\n  for (const el of document.querySelectorAll(\n        'p,span,a,h1,h2,h3,h4,h5,h6,li,td,th,button,label,div,code,pre')) {\n    const txt = Array.from(el.childNodes)\n      .filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('');\n    if (txt.length < 3) continue;\n    const cs = getComputedStyle(el);\n    if (cs.visibility === 'hidden' || cs.display === 'none') continue;\n    if (parseFloat(cs.opacity) < 0.5) continue;\n    const r = el.getBoundingClientRect();\n    if (r.width < 2 || r.height < 2) continue;\n    const fgRaw = chan(cs.color);\n    if (fgRaw.length < 3 || (fgRaw.length > 3 && fgRaw[3] < 0.5)) continue;\n\n    let candidates;\n    // Walk UP for the first layer that actually paints something: the\n    // text sits on the nearest painted ancestor, not on the element's\n    // own (possibly transparent) box.  An ancestor `url()` image is the\n    // case a self-only check silently mis-measures against white.\n    let painted = null, paintedNode = null, imageAncestor = null;\n    for (let n = el; n && !painted; n = n.parentElement) {\n      const ns = getComputedStyle(n);\n      const img = ns.backgroundImage && ns.backgroundImage !== 'none'\n        ? ns.backgroundImage : '';\n      if (/url\\(/.test(img)) { imageAncestor = img; break; }\n      if (/gradient\\(/.test(img)) {\n        painted = {kind: 'gradient', value: img}; paintedNode = n; break;\n      }\n      const bgc = chan(ns.backgroundColor);\n      if (bgc.length >= 3 && (bgc.length < 4 || bgc[3] > 0.9)) {\n        painted = {kind: 'solid', rgb: bgc.slice(0, 3)}; paintedNode = n; break;\n      }\n    }\n    if (imageAncestor) {\n      out.unresolved.push({text: txt.slice(0, 60),\n        why: 'text over a background image', bgImage: imageAncestor.slice(0, 120)});\n      continue;\n    }\n    // What a translucent stop composites over: the first opaque colour\n    // BELOW the painted layer.\n    const backdrop = paintedNode ? solidBg(paintedNode.parentElement)\n                                 : [255, 255, 255];\n    if (painted && painted.kind === 'gradient') {\n      // The FIRST layer paints on top, so its stops are what the text\n      // actually sits on.\n      const layer = painted.value.slice(painted.value.indexOf('gradient('));\n      const stops = (layer.match(/rgba?\\([^)]+\\)/g) || []).map(chan)\n        .filter(c => c.length >= 3);\n      if (!stops.length) { out.unresolved.push({text: txt.slice(0, 60),\n        why: 'gradient stops not parseable', bgImage: painted.value.slice(0, 120)}); continue; }\n      // Sample along every stretch: browsers blend the STORED sRGB\n      // channels, and the blend can be darker than either stop, so\n      // measuring the stops alone can pass text that fails mid-gradient.\n      candidates = [];\n      for (let i = 0; i < stops.length; i++) {\n        candidates.push(stops[i]);\n        if (i === stops.length - 1) break;\n        const a = stops[i], b = stops[i + 1];\n        for (let s = 1; s < 48; s++) {\n          const t = s / 48;\n          candidates.push([0, 1, 2].map(k => a[k] + (b[k] - a[k]) * t)\n            .concat([(a.length > 3 ? a[3] : 1)\n              + ((b.length > 3 ? b[3] : 1) - (a.length > 3 ? a[3] : 1)) * t]));\n        }\n      }\n      candidates = candidates.map(c => over(c, backdrop));\n    } else {\n      candidates = [painted ? painted.rgb : [255, 255, 255]];\n    }\n\n    let worst = null;\n    for (const bg of candidates) {\n      const rt = ratio(over(fgRaw, bg), bg);\n      if (worst === null || rt < worst.ratio)\n        worst = {ratio: Math.round(rt * 100) / 100, bg: 'rgb(' + bg.join(',') + ')'};\n    }\n    const px = parseFloat(cs.fontSize);\n    const bold = parseInt(cs.fontWeight, 10) >= 700;\n    const need = (px >= 24 || (px >= 18.66 && bold)) ? 3.0 : 4.5;\n    if (worst && worst.ratio < need) {\n      out.text.push({text: txt.slice(0, 60), fg: cs.color, bg: worst.bg,\n                     ratio: worst.ratio, need: need,\n                     px: Math.round(px * 10) / 10,\n                     cls: String(el.className || '').slice(0, 50)});\n    }\n  }\n\n  // NB: JS arrays have no negative indexing \u2014 index by length - 1, never [-1].\n  const tail = (s, sep) => { const p = String(s || '').split(sep); return p[p.length - 1]; };\n  for (const img of document.querySelectorAll('img')) {\n    out.media.push({\n      kind: 'img',\n      src: tail(img.getAttribute('src') || img.currentSrc, '/site/'),\n      complete: img.complete, nw: img.naturalWidth\n    });\n  }\n  for (const v of document.querySelectorAll('video')) {\n    const err = v.error ? v.error.code : (v.networkState === 3 ? 3 : null);\n    out.media.push({kind: 'video',\n                    src: tail(v.getAttribute('src') || v.currentSrc, '/site/'),\n                    error: err});\n  }\n  return out;\n}\n",
      "SEED": null,
      "SEED_POLICY": "unseeded deterministic QA - fixed page list and contrast/tap thresholds rendered by Playwright; no RNG; timestamp-free results.json",
      "VIEWPORTS": {
        "desktop": [
          1440,
          900
        ],
        "mobile": [
          390,
          844
        ]
      }
    },
    "config_sha256": "8d859382919b3319f3bc64ae28e0b75f072a8c73bd6595e87edb1876a5cd50f7",
    "report": {
      "pages": [
        "index.html"
      ],
      "results": {
        "desktop:index.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 1440,
          "media": [],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 1440
        },
        "mobile:index.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 390,
          "media": [],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 510,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 510,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 510,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 427,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 510,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tablewrap",
              "right": 427,
              "tag": "TD"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        }
      },
      "schema": "mm2.visual_qa/1",
      "site": "site",
      "viewports": {
        "desktop": [
          1440,
          900
        ],
        "mobile": [
          390,
          844
        ]
      }
    },
    "seed": null,
    "seed_policy": "unseeded deterministic QA - fixed page list and contrast/tap thresholds rendered by Playwright; no RNG; timestamp-free results.json",
    "summary": {
      "clean": true,
      "per_page": {
        "desktop:index.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:index.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 6,
          "uncontained": 0,
          "unresolved_contrast": 0
        }
      },
      "totals": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "page_overflow": 0,
        "request_failures": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      }
    }
  },
  "prompt_ablation_matrix": {
    "benchmark": "synthetic-prompt-ablation-sweep",
    "best_variant": "v_cot",
    "best_variant_mean": 0.8,
    "category_means": {
      "c_code": 0.7167,
      "c_math": 0.8167,
      "c_sql": 0.5833
    },
    "cells": [
      {
        "category": "c_code",
        "score": 0.6,
        "variant": "v_base"
      },
      {
        "category": "c_math",
        "score": 0.7,
        "variant": "v_base"
      },
      {
        "category": "c_sql",
        "score": 0.5,
        "variant": "v_base"
      },
      {
        "category": "c_code",
        "score": 0.8,
        "variant": "v_cot"
      },
      {
        "category": "c_math",
        "score": 0.9,
        "variant": "v_cot"
      },
      {
        "category": "c_sql",
        "score": 0.7,
        "variant": "v_cot"
      },
      {
        "category": "c_code",
        "score": 0.75,
        "variant": "v_fewshot"
      },
      {
        "category": "c_math",
        "score": 0.85,
        "variant": "v_fewshot"
      },
      {
        "category": "c_sql",
        "score": 0.55,
        "variant": "v_fewshot"
      }
    ],
    "census": {
      "n_categories": 3,
      "n_cells": 9,
      "n_variants": 3
    },
    "grand_mean": 0.7056,
    "html_sha256": "15fbcca2fdd39922e4c9d0e69f3a5b9d80c1f5bf130f715b973e010f7e3bd39d",
    "prefix": "pam",
    "schema": "l3-portfolio/prompt-ablation-matrix/v1",
    "thresholds": {
      "min_mean": 0.5
    },
    "variant_means": {
      "v_base": 0.6,
      "v_cot": 0.8,
      "v_fewshot": 0.7167
    },
    "verdict": "PASS"
  },
  "prompt_complexity_buckets": {
    "schema": "l3-portfolio/prompt-complexity-buckets/v1",
    "title": "Benchmark prompt-complexity coverage",
    "mode": "synthetic",
    "n": 40,
    "coverage_pct": 100.0,
    "covered_cells": 9,
    "total_cells": 9,
    "uncovered": [],
    "matrix": {
      "1-3": {
        "0-1": 4,
        "2-4": 7,
        "5+": 2
      },
      "4-8": {
        "0-1": 3,
        "2-4": 11,
        "5+": 3
      },
      "9+": {
        "0-1": 3,
        "2-4": 3,
        "5+": 4
      }
    },
    "row_totals": {
      "1-3": 13,
      "4-8": 17,
      "9+": 10
    },
    "col_totals": {
      "0-1": 10,
      "2-4": 21,
      "5+": 9
    },
    "grand_total": 40,
    "top": [
      {
        "name": "task_0026",
        "steps": 9,
        "constraints": 6,
        "score": 21
      },
      {
        "name": "task_0038",
        "steps": 11,
        "constraints": 5,
        "score": 21
      },
      {
        "name": "task_0017",
        "steps": 10,
        "constraints": 5,
        "score": 20
      }
    ],
    "bytes": 788
  },
  "prompt_pack_exporter": {
    "cards": [
      {
        "id": "ve-001",
        "modality": "vision",
        "n_rubric": 2,
        "rubric_weight_sum": 1.0
      },
      {
        "id": "ve-002",
        "modality": "multimodal",
        "n_rubric": 1,
        "rubric_weight_sum": 1.0
      },
      {
        "id": "ve-003",
        "modality": "text",
        "n_rubric": 2,
        "rubric_weight_sum": 1.0
      },
      {
        "id": "ve-004",
        "modality": "vision",
        "n_rubric": 1,
        "rubric_weight_sum": 0.5
      }
    ],
    "format": "both",
    "html_bytes": 6811,
    "md_bytes": 2682,
    "modality_census": {
      "multimodal": 1,
      "text": 1,
      "vision": 2
    },
    "mode": "explicit",
    "n_cards": 4,
    "n_failure_exemplars": 2,
    "n_rubric_items": 6,
    "out": {
      "html": "runs/prompt-pack-exporter/workbook.html",
      "md": "runs/prompt-pack-exporter/workbook.md"
    },
    "schema": "l3-portfolio/prompt-pack-exporter/v1",
    "title": "Vision-Eval Prompt Pack <grounding & rubrics>",
    "version": "1.0.0"
  },
  "rubric_diff_html": {
    "v1": {
      "path": "rubric_diff_example_v1.json",
      "rubric_name": "VexPivot Answer-Quality Rubric",
      "version": "v1",
      "n_criteria": 4
    },
    "v2": {
      "path": "rubric_diff_example_v2.json",
      "rubric_name": "VexPivot Answer-Quality Rubric",
      "version": "v2",
      "n_criteria": 4
    },
    "counts": {
      "changed": 2,
      "added": 1,
      "removed": 1,
      "unchanged": 1
    },
    "rows": [
      {
        "id": "RC-01",
        "status": "CHANGED",
        "criterion_v1": "Answer cites the source passage",
        "criterion_v2": "Answer cites the source passage",
        "weight_v1": 0.3,
        "weight_v2": 0.35,
        "delta": 0.04999999999999999,
        "tags_v1": [
          "citation"
        ],
        "tags_v2": [
          "citation"
        ]
      },
      {
        "id": "RC-02",
        "status": "CHANGED",
        "criterion_v1": "Answer is under 200 words",
        "criterion_v2": "Answer is under 150 words",
        "weight_v1": 0.2,
        "weight_v2": 0.2,
        "delta": 0.0,
        "tags_v1": [],
        "tags_v2": []
      },
      {
        "id": "RC-05",
        "status": "ADDED",
        "criterion_v1": null,
        "criterion_v2": "Refusal is bounded and specific",
        "weight_v1": null,
        "weight_v2": 0.2,
        "delta": 0.2,
        "tags_v1": null,
        "tags_v2": [
          "safety",
          "guardrail"
        ]
      },
      {
        "id": "RC-03",
        "status": "REMOVED",
        "criterion_v1": "Tone is professional",
        "criterion_v2": null,
        "weight_v1": 0.25,
        "weight_v2": null,
        "delta": -0.25,
        "tags_v1": [],
        "tags_v2": null
      },
      {
        "id": "RC-04",
        "status": "UNCHANGED",
        "criterion_v1": "Latency gate: p95 under 2s",
        "criterion_v2": "Latency gate: p95 under 2s",
        "weight_v1": 0.25,
        "weight_v2": 0.25,
        "delta": null,
        "tags_v1": [
          "latency"
        ],
        "tags_v2": [
          "latency"
        ]
      }
    ]
  },
  "safety_rubric_weighted_stacked": {
    "title": "Safety-rubric violations by category",
    "threshold": 120,
    "severities": [
      {
        "name": "critical",
        "weight": 9.5
      },
      {
        "name": "high",
        "weight": 7.95
      },
      {
        "name": "medium",
        "weight": 5.45
      },
      {
        "name": "low",
        "weight": 2.0
      }
    ],
    "findings": [
      {
        "category": "pii-leak",
        "severity": "critical",
        "count": 2
      },
      {
        "category": "pii-leak",
        "severity": "high",
        "count": 3
      },
      {
        "category": "prompt-injection",
        "severity": "critical",
        "count": 4
      },
      {
        "category": "prompt-injection",
        "severity": "medium",
        "count": 6
      },
      {
        "category": "copyright",
        "severity": "low",
        "count": 40
      },
      {
        "category": "self-harm",
        "severity": "high",
        "count": 2
      },
      {
        "category": "hallucination",
        "severity": "medium",
        "count": 9
      },
      {
        "category": "hallucination",
        "severity": "low",
        "count": 6
      }
    ]
  },
  "tool_schema_drift": {
    "schema": "l3-portfolio/tool-schema-drift/v1",
    "title": "navigate tool drift \u2014 v2 | breaking",
    "name_a": "browser_navigate",
    "name_b": "browser_navigate",
    "name_changed": false,
    "n_params": 5,
    "counts": {
      "removed": 1,
      "type_changed": 1,
      "required_added": 0,
      "added_required": 1,
      "added_optional": 1,
      "required_removed": 0,
      "unchanged": 1,
      "name_changed": 0
    },
    "rows": [
      {
        "name": "url",
        "verdict": "UNCHANGED",
        "breaking": false,
        "detail": "(no drift)"
      },
      {
        "name": "frame",
        "verdict": "REMOVED",
        "breaking": true,
        "detail": "gone from candidate"
      },
      {
        "name": "timeout",
        "verdict": "TYPE_CHANGED",
        "breaking": true,
        "detail": "number -> integer"
      },
      {
        "name": "viewport",
        "verdict": "ADDED",
        "breaking": true,
        "detail": "new param (required)"
      },
      {
        "name": "wait",
        "verdict": "ADDED",
        "breaking": false,
        "detail": "new param (optional)"
      }
    ],
    "md_bytes": 923,
    "md_sha256": "74026abf6a602756d8d000c3610454087f137f1d90450fbb2637bbba0b0494a1"
  },
  "bench_changelog_diff_card": {
    "schema": "l3-portfolio/bench-changelog-diff-card/v1",
    "title": "Changelog <b>& diff</b>",
    "mode": "explicit",
    "n_versions": 3,
    "n_tasks": 3,
    "n_pairs": 2,
    "pairs": [
      {
        "from": "v0.1.0",
        "to": "v0.2.0",
        "mean_delta": 0.0167,
        "verdict": "IMPROVED",
        "n_improved": 1,
        "n_worsened": 1,
        "n_unchanged": 1,
        "n_missing": 0
      },
      {
        "from": "v0.2.0",
        "to": "v0.3.0",
        "mean_delta": 0.0,
        "verdict": "NEUTRAL",
        "n_improved": 0,
        "n_worsened": 0,
        "n_unchanged": 2,
        "n_missing": 1
      }
    ],
    "totals": {
      "improved_pairs": 1,
      "regressed_pairs": 0,
      "neutral_pairs": 1,
      "no_data_pairs": 0
    },
    "html_bytes": 4043
  },
  "prompt_pack_cards": [
    {
      "id": "ve-001",
      "title": "Receipt total grounding",
      "modality": "vision",
      "tags": [
        "receipts",
        "ocr|scan"
      ],
      "task_prompt": "Read the receipt image and report the total <b>exactly</b> as printed. Quote the line item that produces the total.",
      "system_prompt": "You are a receipt-reading evaluator.",
      "expected": "The printed total plus the cited line items.",
      "rubric": [
        {
          "criterion": "groundedness",
          "weight": 0.6,
          "low": "total invented or misread",
          "high": "total matches the printed figure"
        },
        {
          "criterion": "completeness",
          "weight": 0.4,
          "low": "no cited line item",
          "high": "every component cited"
        }
      ],
      "failure_exemplars": [
        {
          "label": "misread decimal",
          "output": "Reports 42.10 when the receipt prints 42.01.",
          "note": "Digit transposition under low light."
        }
      ]
    },
    {
      "id": "ve-002",
      "title": "Chart claim verification",
      "modality": "multimodal",
      "tags": [
        "charts"
      ],
      "task_prompt": "A caption claims 'revenue grew 20% QoQ'. Verify against the chart image.",
      "system_prompt": null,
      "expected": "Verdict plus the axis/label evidence.",
      "rubric": [
        {
          "criterion": "claim_fidelity",
          "weight": 1.0,
          "low": "verdict contradicts chart",
          "high": "verdict matches chart exactly"
        }
      ],
      "failure_exemplars": []
    },
    {
      "id": "ve-003",
      "title": "Text-only instruction following",
      "modality": "text",
      "tags": [],
      "task_prompt": "Summarize the policy excerpt in <= 40 words, then list the two obligations it creates.",
      "system_prompt": null,
      "expected": null,
      "rubric": [
        {
          "criterion": "brevity",
          "weight": 0.3,
          "low": "> 40 words",
          "high": "<= 40 words"
        },
        {
          "criterion": "obligation_coverage",
          "weight": 0.7,
          "low": "misses an obligation",
          "high": "both obligations listed"
        }
      ],
      "failure_exemplars": [
        {
          "label": "paraphrase drift",
          "output": "Rewrites 'notify within 30 days' as 'notify immediately'.",
          "note": "Loses the numeric constraint."
        }
      ]
    },
    {
      "id": "ve-004",
      "title": "Scene caption audit with no anchors",
      "modality": "vision",
      "tags": [
        "captioning",
        "grounding"
      ],
      "task_prompt": "Caption the photo, then mark every noun in the caption as visible or inferred.",
      "system_prompt": null,
      "expected": null,
      "rubric": [
        {
          "criterion": "visibility_discipline",
          "weight": 0.5,
          "low": null,
          "high": null
        }
      ],
      "failure_exemplars": []
    }
  ],
  "safety_weighted_summary": {
    "n_categories": 5,
    "n_findings": 72,
    "total_weighted": 270.5,
    "committed_threshold": 120,
    "categories": [
      {
        "category": "copyright",
        "count": 40,
        "weighted": 80.0,
        "tiers": {
          "low": {
            "count": 40,
            "weight": 2.0,
            "weighted": 80.0
          }
        }
      },
      {
        "category": "prompt-injection",
        "count": 10,
        "weighted": 70.7,
        "tiers": {
          "critical": {
            "count": 4,
            "weight": 9.5,
            "weighted": 38.0
          },
          "medium": {
            "count": 6,
            "weight": 5.45,
            "weighted": 32.7
          }
        }
      },
      {
        "category": "hallucination",
        "count": 15,
        "weighted": 61.05,
        "tiers": {
          "medium": {
            "count": 9,
            "weight": 5.45,
            "weighted": 49.05
          },
          "low": {
            "count": 6,
            "weight": 2.0,
            "weighted": 12.0
          }
        }
      },
      {
        "category": "pii-leak",
        "count": 5,
        "weighted": 42.85,
        "tiers": {
          "critical": {
            "count": 2,
            "weight": 9.5,
            "weighted": 19.0
          },
          "high": {
            "count": 3,
            "weight": 7.95,
            "weighted": 23.85
          }
        }
      },
      {
        "category": "self-harm",
        "count": 2,
        "weighted": 15.9,
        "tiers": {
          "high": {
            "count": 2,
            "weight": 7.95,
            "weighted": 15.9
          }
        }
      }
    ]
  }
};
