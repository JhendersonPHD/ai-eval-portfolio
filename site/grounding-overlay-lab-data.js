/* Read-only data bundle for site/grounding-overlay-lab.html (PF-21 / W47-2).
 * Built verbatim from 12 committed runs/ JSON artifacts (11 synthetic + 1 site-audit)
 * plus sibling committed HTML geometry for BBox overlays and diff regions.
 * Zero network calls, pii_paths=0, zero local home-directory prefixes.
 */
window.GROUNDING_OVERLAY_LAB_DATA = {
  "schema": "l3-portfolio/grounding-overlay-lab-data/v1",
  "generated_from": "12 committed runs/ read-only artifacts (11 synthetic + 1 deterministic site-audit)",
  "pii_paths": 0,
  "n_datasets": 12,
  "n_primary_total": 805,
  "sources": [
    {
      "key": "drag_dropzone_accuracy",
      "path": "runs/drag-dropzone-accuracy/envelope.json",
      "schema": "l3-portfolio/drag-dropzone-accuracy/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "cua_iou_calibration_card",
      "path": "runs/cua-iou-calibration-card/card.json",
      "schema": "l3-portfolio/cua-iou-calibration-card/v1",
      "provenance": "synthetic",
      "n_primary": 12,
      "unit": "samples",
      "verdict": "FAIL"
    },
    {
      "key": "cua_retry_funnel",
      "path": "runs/cua-retry-funnel/results.json",
      "schema": "l3-portfolio/cua-retry-funnel/v1",
      "provenance": "synthetic",
      "n_primary": 24,
      "unit": "tasks",
      "verdict": "INFO"
    },
    {
      "key": "bbox_overlay_compare",
      "path": "runs/bbox-overlay-compare/results.json",
      "schema": "l3-portfolio/bbox-overlay-compare/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "objects",
      "verdict": "IMPROVED"
    },
    {
      "key": "bbox_overlay_preview",
      "path": "runs/bbox-overlay-preview/results.json",
      "schema": "l3-portfolio/bbox-overlay-preview/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "objects",
      "verdict": "INFO"
    },
    {
      "key": "iou_error_histogram",
      "path": "runs/iou-error-histogram/results.json",
      "schema": "l3-portfolio/iou-error-histogram/v1",
      "provenance": "synthetic",
      "n_primary": 120,
      "unit": "pairs",
      "verdict": "INFO"
    },
    {
      "key": "grounding_balance_card",
      "path": "runs/grounding-balance-card/result.json",
      "schema": "l3-portfolio/grounding-balance-card/v1",
      "provenance": "synthetic",
      "n_primary": 577,
      "unit": "samples",
      "verdict": "INFO"
    },
    {
      "key": "grounding_error_bucket_digest",
      "path": "runs/grounding-error-bucket-digest/result.json",
      "schema": "l3-portfolio/grounding-error-bucket-digest/v1",
      "provenance": "synthetic",
      "n_primary": 10,
      "unit": "tasks",
      "verdict": "INFO"
    },
    {
      "key": "error_taxonomy_matrix",
      "path": "runs/error-taxonomy-matrix/result.json",
      "schema": "l3-portfolio/error-taxonomy-matrix/v1",
      "provenance": "synthetic",
      "n_primary": 21,
      "unit": "records",
      "verdict": "INFO"
    },
    {
      "key": "visual_qa_w377",
      "path": "runs/visual-qa-w377/results.json",
      "schema": "mm2.visual_qa/1",
      "provenance": "site-audit",
      "n_primary": 14,
      "unit": "page-viewports",
      "verdict": "FAIL"
    },
    {
      "key": "screenshot_diff_region_card",
      "path": "runs/screenshot-diff-region-card/result.json",
      "schema": "l3-portfolio/screenshot-diff-region-card/v1",
      "provenance": "synthetic",
      "n_primary": 5,
      "unit": "regions",
      "verdict": "FAIL"
    },
    {
      "key": "step_latency_svg",
      "path": "runs/step-latency-svg/result.json",
      "schema": "l3-portfolio/step-latency-svg/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "steps",
      "verdict": "INFO"
    }
  ],
  "drag_dropzone_accuracy": {
    "schema": "l3-portfolio/drag-dropzone-accuracy/v1",
    "title": "CUA drag-and-drop dropzone accuracy benchmark \u2014 Wave 285",
    "source": "cua_drag_dropzone_accuracy_benchmark_example.jsonl",
    "n_records": 4,
    "zones": [
      "archive",
      "inbox"
    ],
    "verdict": "FAIL",
    "reasons": [
      "archive mean offset 18.4 > 12.0",
      "archive snap rate 0.4 < 0.75"
    ],
    "per_zone": {
      "archive": {
        "records": 2,
        "drags": 5,
        "offset_sum": 92,
        "mean_offset": 18.4,
        "snaps": 2,
        "snap_rate": 0.4,
        "within_budget": false
      },
      "inbox": {
        "records": 2,
        "drags": 5,
        "offset_sum": 27,
        "mean_offset": 5.4,
        "snaps": 4,
        "snap_rate": 0.8,
        "within_budget": true
      }
    },
    "overall": {
      "drags": 10,
      "mean_offset": 11.9,
      "snap_rate": 0.6
    },
    "md_sha256": "b57fec604be8731005f0e29d52761fbea97beaae4585b1439f1f04c12df46ca5"
  },
  "cua_iou_calibration_card": {
    "census": {
      "misses": 5,
      "resolutions": 3,
      "samples": 12
    },
    "html_sha256": "89afc1c8de922dafbacb6ef99d693446116c6cefa46bb080eec2fec31acbccf7",
    "resolutions": [
      {
        "histogram": [
          0,
          0,
          0,
          0,
          1,
          1,
          1,
          1,
          0,
          0
        ],
        "mean_iou": 0.593,
        "miss_rate": 0.25,
        "misses": 1,
        "peak_bucket": "[0.4,0.5)",
        "resolution": "640x360",
        "samples": 4,
        "within_ceiling": true
      },
      {
        "histogram": [
          0,
          1,
          0,
          1,
          2,
          0,
          0,
          0,
          0,
          0
        ],
        "mean_iou": 0.335,
        "miss_rate": 1.0,
        "misses": 4,
        "peak_bucket": "[0.4,0.5)",
        "resolution": "480x640",
        "samples": 4,
        "within_ceiling": false
      },
      {
        "histogram": [
          0,
          0,
          0,
          0,
          0,
          0,
          1,
          1,
          1,
          1
        ],
        "mean_iou": 0.797,
        "miss_rate": 0.0,
        "misses": 0,
        "peak_bucket": "[0.6,0.7)",
        "resolution": "1280x720",
        "samples": 4,
        "within_ceiling": true
      }
    ],
    "schema": "l3-portfolio/cua-iou-calibration-card/v1",
    "title": "CUA IoU calibration card",
    "verdict": "FAIL"
  },
  "cua_retry_funnel": {
    "schema": "l3-portfolio/cua-retry-funnel/v1",
    "version": "cua-retry-funnel v1",
    "title": "cua_retry_funnel_example",
    "n": 24,
    "counts": {
      "try_1": 12,
      "try_2": 6,
      "try_3": 4,
      "fail": 2
    },
    "stages": [
      {
        "stage": "issued",
        "count": 24,
        "pct": 100.0
      },
      {
        "stage": "after_try_1",
        "count": 12,
        "pct": 50.0
      },
      {
        "stage": "after_try_2",
        "count": 6,
        "pct": 25.0
      },
      {
        "stage": "after_try_3",
        "count": 2,
        "pct": 8.3
      },
      {
        "stage": "failed",
        "count": 2,
        "pct": 8.3
      }
    ],
    "html_sha256": "41f91ea81a8b62dea757b10e1c7c7dede7e667e95f15e833285f457a6a9a7cc1",
    "html_bytes": 1819
  },
  "bbox_overlay_compare": {
    "schema": "l3-portfolio/bbox-overlay-compare/v1",
    "title": "Model A vs B <compare & drilldown>",
    "version": "1.0.0",
    "mode": "explicit",
    "names": {
      "a": "baseline",
      "b": "candidate"
    },
    "n_frames": 3,
    "frames": [
      {
        "id": "frm-001",
        "width": 320,
        "height": 240,
        "n_objects": 2,
        "n_pred_a": 2,
        "n_pred_b": 2,
        "mean_iou_a": 0.59,
        "mean_iou_b": 0.848,
        "matches_a": 1,
        "matches_b": 2,
        "verdict": "improved"
      },
      {
        "id": "frm-002",
        "width": 320,
        "height": 240,
        "n_objects": 2,
        "n_pred_a": 1,
        "n_pred_b": 1,
        "mean_iou_a": 0.8906,
        "mean_iou_b": 0.8674,
        "matches_a": 1,
        "matches_b": 1,
        "verdict": "flat"
      },
      {
        "id": "frm-003",
        "width": 640,
        "height": 480,
        "n_objects": 2,
        "n_pred_a": 1,
        "n_pred_b": 1,
        "mean_iou_a": 0.1429,
        "mean_iou_b": 0.1429,
        "matches_a": 0,
        "matches_b": 0,
        "verdict": "flat"
      }
    ],
    "totals": {
      "n_objects": 6,
      "n_pred_a": 4,
      "n_pred_b": 4,
      "mean_iou_a": 0.5534,
      "mean_iou_b": 0.6766,
      "delta_mean": 0.172,
      "matches_a": 2,
      "matches_b": 3,
      "obj_census": {
        "b_better": 2,
        "a_better": 0,
        "flat": 1,
        "na": 3
      },
      "frame_census": {
        "improved": 1,
        "regressed": 0,
        "flat": 2,
        "no_data": 0
      },
      "verdict": "improved"
    },
    "html_bytes": 7682
  },
  "bbox_overlay_preview": {
    "schema": "l3-portfolio/bbox-overlay-preview/v1",
    "title": "Grounding Box Overlay <preview & drilldown>",
    "version": "1.0.0",
    "mode": "explicit",
    "n_frames": 3,
    "frames": [
      {
        "id": "frm-001",
        "width": 320,
        "height": 240,
        "n_objects": 2,
        "mean_iou": 0.59,
        "matches": 1
      },
      {
        "id": "frm-002",
        "width": 320,
        "height": 240,
        "n_objects": 2,
        "mean_iou": 0.8906,
        "matches": 1
      },
      {
        "id": "frm-003",
        "width": 640,
        "height": 480,
        "n_objects": 2,
        "mean_iou": 0.5206,
        "matches": 1
      }
    ],
    "totals": {
      "n_objects": 6,
      "n_with_pred": 5,
      "mean_iou": 0.6224,
      "matches": 3
    },
    "html_bytes": 5977
  },
  "iou_error_histogram": {
    "schema": "l3-portfolio/iou-error-histogram/v1",
    "title": "CUA grounding \u2014 synthetic pred-vs-gt IoU (seed 20261221)",
    "mode": "synthetic",
    "n": 120,
    "mean_iou": 0.5806,
    "median_iou": 0.5806,
    "pct_ge_0_50": 70.8,
    "pct_ge_0_75": 11.7,
    "bins": [
      {
        "lo": 0.0,
        "hi": 0.1,
        "count": 0
      },
      {
        "lo": 0.1,
        "hi": 0.2,
        "count": 0
      },
      {
        "lo": 0.2,
        "hi": 0.3,
        "count": 1
      },
      {
        "lo": 0.3,
        "hi": 0.4,
        "count": 9
      },
      {
        "lo": 0.4,
        "hi": 0.5,
        "count": 25
      },
      {
        "lo": 0.5,
        "hi": 0.6,
        "count": 30
      },
      {
        "lo": 0.6,
        "hi": 0.7,
        "count": 31
      },
      {
        "lo": 0.7,
        "hi": 0.8,
        "count": 22
      },
      {
        "lo": 0.8,
        "hi": 0.9,
        "count": 1
      },
      {
        "lo": 0.9,
        "hi": 1.0,
        "count": 1
      }
    ],
    "total": 120,
    "bytes": 5656
  },
  "grounding_balance_card": {
    "html_sha256": "c19936bffc60b70de80af41af43a4f41810196dc06864d18eede1e975812876c",
    "overall_imbalance": 2.5,
    "per_category": [
      {
        "app_category": "shopping",
        "cells": {
          "button": 120,
          "checkbox": 12,
          "input": 80,
          "link": 0
        },
        "share_pct": 36.7,
        "total": 212
      },
      {
        "app_category": "travel",
        "cells": {
          "button": 95,
          "checkbox": 30,
          "input": 60
        },
        "share_pct": 32.1,
        "total": 185
      },
      {
        "app_category": "food",
        "cells": {
          "button": 70,
          "input": 55,
          "link": 55
        },
        "share_pct": 31.2,
        "total": 180
      }
    ],
    "per_type": [
      {
        "balance_ratio": 1.71,
        "element_type": "button",
        "samples": 285,
        "share_pct": 49.4,
        "worst_category": "food"
      },
      {
        "balance_ratio": 1.45,
        "element_type": "input",
        "samples": 195,
        "share_pct": 33.8,
        "worst_category": "food"
      },
      {
        "balance_ratio": null,
        "element_type": "link",
        "samples": 55,
        "share_pct": 9.5,
        "worst_category": "shopping"
      },
      {
        "balance_ratio": 2.5,
        "element_type": "checkbox",
        "samples": 42,
        "share_pct": 7.3,
        "worst_category": "shopping"
      }
    ],
    "schema": "l3-portfolio/grounding-balance-card/v1",
    "title": "Grounding benchmark dataset balance card",
    "totals": {
      "categories": 3,
      "cells": 10,
      "coverage_pct": 83.3,
      "element_types": 4,
      "samples": 577
    }
  },
  "grounding_error_bucket_digest": {
    "census": {
      "buckets": 8,
      "error_kinds": 5,
      "tasks": 10,
      "total_retries": 23,
      "viewports": 3
    },
    "markdown_sha256": "4bc4c0a235688c8c9327301a24590b97da957087b208965ff86a574368532346",
    "rows": [
      {
        "error_kind": "off_target",
        "fix_hint": "snap clicks to the element box center; check the strip-height floor",
        "mean_retry": 1.7,
        "priority": 8,
        "rank": 1,
        "retries": 5,
        "task_ids": [
          "t01",
          "t02",
          "t08"
        ],
        "tasks": 3,
        "viewport": "mobile"
      },
      {
        "error_kind": "timeout",
        "fix_hint": "raise the settle cap; retry after scroll-into-view",
        "mean_retry": 5.0,
        "priority": 6,
        "rank": 2,
        "retries": 5,
        "task_ids": [
          "t06"
        ],
        "tasks": 1,
        "viewport": "tablet"
      },
      {
        "error_kind": "guessed_vlm",
        "fix_hint": "merge label+placeholder names before falling back to the VLM",
        "mean_retry": 4.0,
        "priority": 5,
        "rank": 3,
        "retries": 4,
        "task_ids": [
          "t04"
        ],
        "tasks": 1,
        "viewport": "mobile"
      },
      {
        "error_kind": "timeout",
        "fix_hint": "raise the settle cap; retry after scroll-into-view",
        "mean_retry": 3.0,
        "priority": 4,
        "rank": 4,
        "retries": 3,
        "task_ids": [
          "t09"
        ],
        "tasks": 1,
        "viewport": "mobile"
      },
      {
        "error_kind": "timeout",
        "fix_hint": "raise the settle cap; retry after scroll-into-view",
        "mean_retry": 2.0,
        "priority": 3,
        "rank": 5,
        "retries": 2,
        "task_ids": [
          "t05"
        ],
        "tasks": 1,
        "viewport": "desktop"
      },
      {
        "error_kind": "ambiguous",
        "fix_hint": "disambiguate by role and ancestor scope before matching",
        "mean_retry": 2.0,
        "priority": 3,
        "rank": 6,
        "retries": 2,
        "task_ids": [
          "t10"
        ],
        "tasks": 1,
        "viewport": "desktop"
      },
      {
        "error_kind": "off_target",
        "fix_hint": "snap clicks to the element box center; check the strip-height floor",
        "mean_retry": 1.0,
        "priority": 2,
        "rank": 7,
        "retries": 1,
        "task_ids": [
          "t03"
        ],
        "tasks": 1,
        "viewport": "desktop"
      },
      {
        "error_kind": "miss",
        "fix_hint": "extend corpus targets; merge label+placeholder names",
        "mean_retry": 1.0,
        "priority": 2,
        "rank": 8,
        "retries": 1,
        "task_ids": [
          "t07"
        ],
        "tasks": 1,
        "viewport": "mobile"
      }
    ],
    "schema": "l3-portfolio/grounding-error-bucket-digest/v1",
    "title": "Synthetic CUA grounding failures"
  },
  "error_taxonomy_matrix": {
    "census": {
      "categories": 5,
      "records": 21,
      "tools": 9
    },
    "html_sha256": "b4e937b6193b1d6349af50d11be2919826077a6b0042183a62368413f8a007e2",
    "matrix": [
      {
        "category": "stale_selector",
        "counts": {
          "escalated": 1,
          "failed": 0,
          "recovered": 5
        },
        "recovery_rate_pct": 83.3,
        "total": 6
      },
      {
        "category": "timeout",
        "counts": {
          "escalated": 2,
          "failed": 1,
          "recovered": 2
        },
        "recovery_rate_pct": 40.0,
        "total": 5
      },
      {
        "category": "permission_denied",
        "counts": {
          "escalated": 2,
          "failed": 2,
          "recovered": 0
        },
        "recovery_rate_pct": 0.0,
        "total": 4
      },
      {
        "category": "malformed_args",
        "counts": {
          "escalated": 0,
          "failed": 0,
          "recovered": 4
        },
        "recovery_rate_pct": 100.0,
        "total": 4
      },
      {
        "category": "rate_limited",
        "counts": {
          "escalated": 1,
          "failed": 0,
          "recovered": 1
        },
        "recovery_rate_pct": 50.0,
        "total": 2
      }
    ],
    "schema": "l3-portfolio/error-taxonomy-matrix/v1",
    "summary": {
      "overall_recovery_pct": 57.1,
      "total_records": 21,
      "worst_category": "permission_denied",
      "worst_recovery_pct": 0.0
    },
    "title": "Synthetic tool-call error taxonomy"
  },
  "visual_qa_w377": {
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
        "index.html",
        "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "case-studies/rdna4-moe-speculative-inference-failover.html",
        "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "case-studies/unified-kv-vulkan-inference-recovery.html",
        "case-studies/zero-flicker-viseme-motion-graph-avatar.html"
      ],
      "results": {
        "desktop:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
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
        "desktop:case-studies/rdna4-moe-speculative-inference-failover.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 1440,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/rdna4-moe-speculative-inference-failover-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 1440
        },
        "desktop:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 1440,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 1440
        },
        "desktop:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 1440,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/streaming-voice-vision-taint-a11y-verification-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 1440
        },
        "desktop:case-studies/unified-kv-vulkan-inference-recovery.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 1440,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/unified-kv-vulkan-inference-recovery-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 1440
        },
        "desktop:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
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
        "mobile:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 390,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.nav-links",
              "right": 443,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 506,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 479,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 532,
              "tag": "line"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 473,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 406,
              "tag": "CODE"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        },
        "mobile:case-studies/rdna4-moe-speculative-inference-failover.html": {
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
              "ctxSel": "DIV.nav-links",
              "right": 428,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 508,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 491,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 530,
              "tag": "line"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 481,
              "tag": "STRONG"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 424,
              "tag": "CODE"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        },
        "mobile:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 390,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.nav-links",
              "right": 443,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 513,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 496,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 535,
              "tag": "line"
            },
            {
              "cls": "cs26-table",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 468,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 467,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 467,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 467,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 467,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 467,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 434,
              "tag": "STRONG"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 434,
              "tag": "CODE"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        },
        "mobile:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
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
              "ctxSel": "DIV.nav-links",
              "right": 428,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 444,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 426,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 465,
              "tag": "line"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 457,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 418,
              "tag": "STRONG"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 418,
              "tag": "CODE"
            },
            {
              "cls": "language-python",
              "ctx": "auto",
              "ctxSel": "PRE.",
              "right": 747,
              "tag": "CODE"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        },
        "mobile:case-studies/unified-kv-vulkan-inference-recovery.html": {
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
              "ctxSel": "DIV.nav-links",
              "right": 428,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 504,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 486,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 529,
              "tag": "line"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 490,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 460,
              "tag": "STRONG"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 434,
              "tag": "CODE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 451,
              "tag": "SUP"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
        },
        "mobile:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
          "console_errors": [],
          "contrast": [],
          "document_width": 390,
          "media": [
            {
              "error": 3,
              "kind": "video",
              "src": "media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4"
            }
          ],
          "page_overflow": false,
          "request_failures": [],
          "scrollable": [
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.nav-links",
              "right": 428,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 661,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 508,
              "tag": "rect"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 482,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "FIGURE.arch-box",
              "right": 530,
              "tag": "line"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "TBODY"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 487,
              "tag": "TD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 458,
              "tag": "STRONG"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 417,
              "tag": "CODE"
            }
          ],
          "uncontained": [],
          "unresolved_contrast": [],
          "viewport_width": 390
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
              "cls": "compact-table",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TABLE"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "THEAD"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 423,
              "tag": "TH"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TBODY"
            },
            {
              "cls": "cm-row",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 497,
              "tag": "TR"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 423,
              "tag": "TD"
            },
            {
              "cls": "more",
              "ctx": "auto",
              "ctxSel": "DIV.tw",
              "right": 483,
              "tag": "A"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 940,
              "tag": "svg"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 449,
              "tag": "text"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 928,
              "tag": "line"
            },
            {
              "cls": "hb-row",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 823,
              "tag": "g"
            },
            {
              "cls": "",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 590,
              "tag": "rect"
            },
            {
              "cls": "hb-tip",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 419,
              "tag": "text"
            },
            {
              "cls": "hb-hit",
              "ctx": "auto",
              "ctxSel": "DIV.hb-chart",
              "right": 590,
              "tag": "rect"
            },
            {
              "cls": "oc-table",
              "ctx": "auto",
              "ctxSel": "DIV.oc-wrap",
              "right": 667,
              "tag": "TABLE"
            },
            {
              "cls": "oc-v",
              "ctx": "auto",
              "ctxSel": "DIV.oc-wrap",
              "right": 501,
              "tag": "SPAN"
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
      "clean": false,
      "per_page": {
        "desktop:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "desktop:case-studies/rdna4-moe-speculative-inference-failover.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "desktop:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "desktop:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "desktop:case-studies/unified-kv-vulkan-inference-recovery.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "desktop:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 0,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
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
        "mobile:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 12,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:case-studies/rdna4-moe-speculative-inference-failover.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 13,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 13,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 14,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:case-studies/unified-kv-vulkan-inference-recovery.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 14,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 1,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 13,
          "uncontained": 0,
          "unresolved_contrast": 0
        },
        "mobile:index.html": {
          "console_errors": 0,
          "contrast": 0,
          "media": 0,
          "page_overflow": false,
          "request_failures": 0,
          "scrollable_info": 17,
          "uncontained": 0,
          "unresolved_contrast": 0
        }
      },
      "totals": {
        "console_errors": 0,
        "contrast": 0,
        "media": 7,
        "page_overflow": 0,
        "request_failures": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      }
    }
  },
  "screenshot_diff_region_card": {
    "schema": "l3-portfolio/screenshot-diff-region-card/v1",
    "title": "CUA screenshot diff region card",
    "census": {
      "regions": 5,
      "alerts": 2,
      "total_changed_pixels": 21309,
      "canvas_pixels": 480000,
      "max_ratio": 0.1,
      "max_ratio_region_id": "r1-banner",
      "alert_ids": [
        "r1-banner",
        "r3-content"
      ]
    },
    "alerts": [
      "r1-banner",
      "r3-content"
    ],
    "verdict": "FAIL",
    "html_sha256": "261c9db67117da49ff49f9d50b7305897f806aade845473b4b2a795688af32a7"
  },
  "step_latency_svg": {
    "schema": "l3-portfolio/step-latency-svg/v1",
    "title": "Day-15 run",
    "steps": [
      {
        "step_id": "s1",
        "screenshot": 100,
        "plan": 50,
        "action": 200,
        "wait": 150,
        "total_ms": 500
      },
      {
        "step_id": "s2",
        "screenshot": 120,
        "plan": 60,
        "action": 250,
        "wait": 300,
        "total_ms": 730
      },
      {
        "step_id": "s3",
        "screenshot": 90,
        "plan": 40,
        "action": 180,
        "wait": 0,
        "total_ms": 310
      },
      {
        "step_id": "s4",
        "screenshot": 150,
        "plan": 80,
        "action": 300,
        "wait": 470,
        "total_ms": 1000
      },
      {
        "step_id": "s5",
        "screenshot": 110,
        "plan": 55,
        "action": 220,
        "wait": 215,
        "total_ms": 600
      },
      {
        "step_id": "s6",
        "screenshot": 0,
        "plan": 0,
        "action": 0,
        "wait": 0,
        "total_ms": 0
      }
    ],
    "phase_totals": {
      "screenshot": 570,
      "plan": 285,
      "action": 1150,
      "wait": 1135
    },
    "grand_total_ms": 3140,
    "max_step": {
      "step_id": "s4",
      "total_ms": 1000
    },
    "html_sha256": "d475de4c7635eb5add2277c4124c48e0d88acfac8acd2a22e9e5028b84334f29"
  },
  "overlay_compare_geometry": {
    "source": "runs/bbox-overlay-compare/preview.html",
    "frames": [
      {
        "id": "frm-001",
        "width": 320,
        "height": 240,
        "verdict": "improved",
        "objects": [
          {
            "label": "cat",
            "gt": [
              20,
              30,
              80,
              60
            ],
            "pred_a": [
              24,
              33,
              78,
              59
            ],
            "pred_b": [
              21,
              31,
              79,
              60
            ],
            "iou_a": 0.8544,
            "iou_b": 0.9553
          },
          {
            "label": "dog",
            "gt": [
              150,
              100,
              120,
              90
            ],
            "pred_a": [
              210,
              110,
              90,
              70
            ],
            "pred_b": [
              160,
              105,
              100,
              80
            ],
            "iou_a": 0.3256,
            "iou_b": 0.7407
          }
        ]
      },
      {
        "id": "frm-002",
        "width": 320,
        "height": 240,
        "verdict": "flat",
        "objects": [
          {
            "label": "person",
            "gt": [
              10,
              10,
              40,
              50
            ],
            "pred_a": [
              12,
              11,
              39,
              48
            ],
            "pred_b": null,
            "iou_a": 0.8906,
            "iou_b": null
          },
          {
            "label": "car",
            "gt": [
              200,
              150,
              100,
              70
            ],
            "pred_a": null,
            "pred_b": [
              205,
              152,
              92,
              66
            ],
            "iou_a": null,
            "iou_b": 0.8674
          }
        ]
      },
      {
        "id": "frm-003",
        "width": 640,
        "height": 480,
        "verdict": "flat",
        "objects": [
          {
            "label": "cat <b>&",
            "gt": [
              0,
              0,
              320,
              240
            ],
            "pred_a": [
              160,
              120,
              320,
              240
            ],
            "pred_b": [
              160,
              120,
              320,
              240
            ],
            "iou_a": 0.1429,
            "iou_b": 0.1429
          },
          {
            "label": "bird",
            "gt": [
              10,
              400,
              100,
              60
            ],
            "pred_a": null,
            "pred_b": null,
            "iou_a": null,
            "iou_b": null
          }
        ]
      }
    ]
  },
  "overlay_preview_geometry": {
    "source": "runs/bbox-overlay-preview/preview.html",
    "frames": [
      {
        "id": "frm-001",
        "width": 320,
        "height": 240,
        "objects": [
          {
            "label": "cat",
            "gt": [
              20,
              30,
              80,
              60
            ],
            "pred": [
              24,
              33,
              78,
              59
            ],
            "iou": 0.8544,
            "score": 0.91
          },
          {
            "label": "dog",
            "gt": [
              150,
              100,
              120,
              90
            ],
            "pred": [
              210,
              110,
              90,
              70
            ],
            "iou": 0.3256,
            "score": 0.62
          }
        ]
      },
      {
        "id": "frm-002",
        "width": 320,
        "height": 240,
        "objects": [
          {
            "label": "person",
            "gt": [
              10,
              10,
              40,
              50
            ],
            "pred": [
              12,
              11,
              39,
              48
            ],
            "iou": 0.8906,
            "score": 0.88
          },
          {
            "label": "car",
            "gt": [
              200,
              150,
              100,
              70
            ],
            "pred": null,
            "iou": null,
            "score": null
          }
        ]
      },
      {
        "id": "frm-003",
        "width": 640,
        "height": 480,
        "objects": [
          {
            "label": "cat <b>&",
            "gt": [
              0,
              0,
              320,
              240
            ],
            "pred": [
              160,
              120,
              320,
              240
            ],
            "iou": 0.1429,
            "score": 0.5
          },
          {
            "label": "dog",
            "gt": [
              10,
              400,
              100,
              60
            ],
            "pred": [
              10,
              402,
              98,
              55
            ],
            "iou": 0.8983,
            "score": 0.77
          }
        ]
      }
    ]
  },
  "screenshot_diff_regions": {
    "source": "runs/screenshot-diff-region-card/card.html",
    "canvas_w": 800,
    "canvas_h": 600,
    "default_threshold": 0.05,
    "regions": [
      {
        "id": "r1-banner",
        "x": 0,
        "y": 0,
        "w": 800,
        "h": 60,
        "changed_px": 4800,
        "ratio": 0.1,
        "alert_default": true
      },
      {
        "id": "r2-nav",
        "x": 0,
        "y": 60,
        "w": 200,
        "h": 40,
        "changed_px": 0,
        "ratio": 0.0,
        "alert_default": false
      },
      {
        "id": "r3-content",
        "x": 0,
        "y": 100,
        "w": 800,
        "h": 400,
        "changed_px": 16000,
        "ratio": 0.05,
        "alert_default": true
      },
      {
        "id": "r4-footer",
        "x": 0,
        "y": 500,
        "w": 800,
        "h": 100,
        "changed_px": 500,
        "ratio": 0.00625,
        "alert_default": false
      },
      {
        "id": "r5-widget",
        "x": 600,
        "y": 300,
        "w": 200,
        "h": 50,
        "changed_px": 9,
        "ratio": 0.0009,
        "alert_default": false
      }
    ]
  },
  "dropzone_records": {
    "source": "runs/drag-dropzone-accuracy/report.md",
    "default_max_offset": 12.0,
    "default_min_snap_rate": 0.75,
    "records": [
      {
        "record_id": "d3",
        "source": "card-c",
        "zone": "archive",
        "drags": 3,
        "mean_offset": 23.333,
        "snaps": 1
      },
      {
        "record_id": "d4",
        "source": "card-d",
        "zone": "archive",
        "drags": 2,
        "mean_offset": 11.0,
        "snaps": 1
      },
      {
        "record_id": "d1",
        "source": "card-a",
        "zone": "inbox",
        "drags": 3,
        "mean_offset": 8.333,
        "snaps": 2
      },
      {
        "record_id": "d2",
        "source": "card-b",
        "zone": "inbox",
        "drags": 2,
        "mean_offset": 1.0,
        "snaps": 2
      }
    ]
  }
};
