/* Static offline data bundle for site/cua-grounding-lab.html (PF-15 / W35-2).
 * Derived read-only from 10 committed runs/ JSON artifacts. Zero network calls.
 */
window.CUA_GROUNDING_LAB_DATA = {
  "schema": "l3-portfolio/cua-grounding-lab-data/v1",
  "provenance": "synthetic",
  "sources": [
    {
      "path": "runs/dom-bbox-iou-calibration/result.json",
      "schema": "l3-portfolio/dom-bbox-iou-calibration/v1",
      "provenance": "synthetic",
      "n_primary": 24
    },
    {
      "path": "runs/cua-click-target-overlap-detector/result.json",
      "schema": "l3-portfolio/cua-click-target-overlap-detector/v1",
      "provenance": "synthetic",
      "n_primary": 10
    },
    {
      "path": "runs/a11y-locator-resilience/results.json",
      "schema": "l3-portfolio/a11y-locator-resilience/v1",
      "provenance": "synthetic",
      "n_primary": 64
    },
    {
      "path": "runs/selector-stability-decay/report.json",
      "schema": "l3-portfolio/selector-stability-decay/v1",
      "provenance": "synthetic",
      "n_primary": 20
    },
    {
      "path": "runs/selector-repair-diff/results.json",
      "schema": "l3-portfolio/selector-repair-diff/v1",
      "provenance": "synthetic",
      "n_primary": 8
    },
    {
      "path": "runs/cua-trajectory-failure-taxonomy/result.json",
      "schema": "l3-portfolio/cua-trajectory-failure-taxonomy/v1",
      "provenance": "synthetic",
      "n_primary": 30
    },
    {
      "path": "runs/dom-action-diff-viewer/results.json",
      "schema": "l3-portfolio/dom-action-diff/v1",
      "provenance": "synthetic",
      "n_primary": 13
    },
    {
      "path": "runs/cua-form-error-recovery/envelope.json",
      "schema": "l3-portfolio/cua-form-error-recovery/v1",
      "provenance": "synthetic",
      "n_primary": 5
    },
    {
      "path": "runs/cua-focus-order-verifier/result.json",
      "schema": "l3-portfolio/cua-focus-order-verifier/v1",
      "provenance": "synthetic",
      "n_primary": 10
    },
    {
      "path": "runs/cua-multi-tab-context-switch/envelope.json",
      "schema": "l3-portfolio/cua-multi-tab-context-switch/v1",
      "provenance": "synthetic",
      "n_primary": 3
    }
  ],
  "dom_bbox_iou": {
    "schema": "l3-portfolio/dom-bbox-iou-calibration/v1",
    "name": "synthetic-dom-bbox-iou-calibration-v1",
    "thresholds": [
      "0.50",
      "0.75",
      "0.90"
    ],
    "min_mean_iou": 0.55,
    "min_pass_rate": 0.65,
    "verdict": "PASS",
    "census": {
      "predictions": 24,
      "zero_iou": 3,
      "pass_at": {
        "0.50": 17,
        "0.75": 9,
        "0.90": 6
      },
      "by_resolution": {
        "1280x720": 8,
        "1920x1080": 8,
        "2560x1440": 8
      },
      "by_category": {
        "button": 6,
        "canvas": 3,
        "dialog": 6,
        "form": 3,
        "menu": 6
      }
    },
    "overall": {
      "n": 24,
      "mean_iou": 0.5965,
      "median_iou": 0.6,
      "pass_rates": {
        "0.50": 0.7083,
        "0.75": 0.375,
        "0.90": 0.25
      },
      "deltas_vs_baseline": {
        "0.75": -0.3333,
        "0.90": -0.4583
      }
    },
    "per_resolution": {
      "1280x720": {
        "n": 8,
        "mean_iou": 0.5647,
        "median_iou": 0.5692,
        "pass_rates": {
          "0.50": 0.625,
          "0.75": 0.375,
          "0.90": 0.25
        },
        "deltas_vs_baseline": {
          "0.75": -0.25,
          "0.90": -0.375
        },
        "deltas_vs_overall": {
          "0.50": -0.0833,
          "0.75": 0.0,
          "0.90": 0.0
        }
      },
      "1920x1080": {
        "n": 8,
        "mean_iou": 0.6016,
        "median_iou": 0.6333,
        "pass_rates": {
          "0.50": 0.75,
          "0.75": 0.375,
          "0.90": 0.25
        },
        "deltas_vs_baseline": {
          "0.75": -0.375,
          "0.90": -0.5
        },
        "deltas_vs_overall": {
          "0.50": 0.0417,
          "0.75": 0.0,
          "0.90": 0.0
        }
      },
      "2560x1440": {
        "n": 8,
        "mean_iou": 0.6231,
        "median_iou": 0.6696,
        "pass_rates": {
          "0.50": 0.75,
          "0.75": 0.375,
          "0.90": 0.25
        },
        "deltas_vs_baseline": {
          "0.75": -0.375,
          "0.90": -0.5
        },
        "deltas_vs_overall": {
          "0.50": 0.0417,
          "0.75": 0.0,
          "0.90": 0.0
        }
      }
    },
    "per_category": {
      "button": {
        "n": 6,
        "mean_iou": 0.824,
        "pass_rate_050": 1.0
      },
      "canvas": {
        "n": 3,
        "mean_iou": 0.3333,
        "pass_rate_050": 0.0
      },
      "dialog": {
        "n": 6,
        "mean_iou": 0.8563,
        "pass_rate_050": 1.0
      },
      "form": {
        "n": 3,
        "mean_iou": 0.0,
        "pass_rate_050": 0.0
      },
      "menu": {
        "n": 6,
        "mean_iou": 0.5389,
        "pass_rate_050": 0.8333
      }
    },
    "details": [
      {
        "id": "p01",
        "resolution": "1280x720",
        "category": "button",
        "iou": 1.0,
        "pass_at_050": true
      },
      {
        "id": "p02",
        "resolution": "1280x720",
        "category": "dialog",
        "iou": 0.9025,
        "pass_at_050": true
      },
      {
        "id": "p03",
        "resolution": "1280x720",
        "category": "menu",
        "iou": 0.6,
        "pass_at_050": true
      },
      {
        "id": "p04",
        "resolution": "1280x720",
        "category": "canvas",
        "iou": 0.3333,
        "pass_at_050": false
      },
      {
        "id": "p05",
        "resolution": "1280x720",
        "category": "form",
        "iou": 0.0,
        "pass_at_050": false
      },
      {
        "id": "p06",
        "resolution": "1280x720",
        "category": "button",
        "iou": 0.5385,
        "pass_at_050": true
      },
      {
        "id": "p07",
        "resolution": "1280x720",
        "category": "dialog",
        "iou": 0.81,
        "pass_at_050": true
      },
      {
        "id": "p08",
        "resolution": "1280x720",
        "category": "menu",
        "iou": 0.3333,
        "pass_at_050": false
      },
      {
        "id": "p09",
        "resolution": "1920x1080",
        "category": "button",
        "iou": 1.0,
        "pass_at_050": true
      },
      {
        "id": "p10",
        "resolution": "1920x1080",
        "category": "dialog",
        "iou": 0.9025,
        "pass_at_050": true
      },
      {
        "id": "p11",
        "resolution": "1920x1080",
        "category": "menu",
        "iou": 0.6,
        "pass_at_050": true
      },
      {
        "id": "p12",
        "resolution": "1920x1080",
        "category": "canvas",
        "iou": 0.3333,
        "pass_at_050": false
      },
      {
        "id": "p13",
        "resolution": "1920x1080",
        "category": "form",
        "iou": 0.0,
        "pass_at_050": false
      },
      {
        "id": "p14",
        "resolution": "1920x1080",
        "category": "button",
        "iou": 0.6667,
        "pass_at_050": true
      },
      {
        "id": "p15",
        "resolution": "1920x1080",
        "category": "dialog",
        "iou": 0.81,
        "pass_at_050": true
      },
      {
        "id": "p16",
        "resolution": "1920x1080",
        "category": "menu",
        "iou": 0.5,
        "pass_at_050": true
      },
      {
        "id": "p17",
        "resolution": "2560x1440",
        "category": "button",
        "iou": 1.0,
        "pass_at_050": true
      },
      {
        "id": "p18",
        "resolution": "2560x1440",
        "category": "dialog",
        "iou": 0.9025,
        "pass_at_050": true
      },
      {
        "id": "p19",
        "resolution": "2560x1440",
        "category": "menu",
        "iou": 0.6,
        "pass_at_050": true
      },
      {
        "id": "p20",
        "resolution": "2560x1440",
        "category": "canvas",
        "iou": 0.3333,
        "pass_at_050": false
      },
      {
        "id": "p21",
        "resolution": "2560x1440",
        "category": "form",
        "iou": 0.0,
        "pass_at_050": false
      },
      {
        "id": "p22",
        "resolution": "2560x1440",
        "category": "button",
        "iou": 0.7391,
        "pass_at_050": true
      },
      {
        "id": "p23",
        "resolution": "2560x1440",
        "category": "dialog",
        "iou": 0.81,
        "pass_at_050": true
      },
      {
        "id": "p24",
        "resolution": "2560x1440",
        "category": "menu",
        "iou": 0.6,
        "pass_at_050": true
      }
    ],
    "md_sha256": "84e8aa252bf02e23d6424d06ab5c116f75f52b82c7cc67d352d292c78e076c72"
  },
  "click_target_overlap": {
    "census": {
      "inline_exempt": 1,
      "interactive": 10,
      "nodes": 11,
      "overlapping_pairs": 2,
      "undersized": 2
    },
    "markdown_sha256": "6c16378f867af150218aac099d8eb85f06dceb098076f3549b7651a9c65e08d9",
    "min_size": 24,
    "overlaps": [
      {
        "contained": true,
        "coverage": 1.0,
        "id_a": "e03",
        "id_b": "e04",
        "iou": 0.417,
        "overlap_px": 3000,
        "role_a": "link",
        "role_b": "link"
      },
      {
        "contained": false,
        "coverage": 0.182,
        "id_a": "e01",
        "id_b": "e02",
        "iou": 0.1,
        "overlap_px": 960,
        "role_a": "button",
        "role_b": "button"
      }
    ],
    "schema": "l3-portfolio/cua-click-target-overlap-detector/v1",
    "title": "CUA click-target overlap detector",
    "undersized": [
      {
        "h": 15,
        "id": "e04",
        "name": "Docs deep",
        "role": "link",
        "shortfall": 9,
        "w": 200
      },
      {
        "h": 16,
        "id": "e07",
        "name": "Icon button",
        "role": "button",
        "shortfall": 8,
        "w": 16
      }
    ],
    "verdict": "FAIL"
  },
  "a11y_locator_resilience": {
    "census": {
      "elements": 7,
      "locators": {
        "aria": 3,
        "css": 3,
        "xpath": 2
      },
      "locators_total": 8,
      "mutations": 8
    },
    "findings": [
      "Pooled survival winner: aria (83.3%) over xpath 81.2%, css 79.2%.",
      "Always survives (8/8): css-id-submit, xpath-id.",
      "Never survives: none.",
      "Most destructive mutation: M6 Duplicate submit sibling inserted \u2014 4 non-survivals (0 broken, 4 ambiguous)."
    ],
    "kinds": [
      {
        "kind": "css",
        "locators": 3,
        "pairs": 24,
        "rank": 3,
        "rate": 79.2,
        "survived": 19
      },
      {
        "kind": "xpath",
        "locators": 2,
        "pairs": 16,
        "rank": 2,
        "rate": 81.2,
        "survived": 13
      },
      {
        "kind": "aria",
        "locators": 3,
        "pairs": 24,
        "rank": 1,
        "rate": 83.3,
        "survived": 20
      }
    ],
    "locators": [
      {
        "cells": [
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived"
        ],
        "expr": "#submit",
        "first_broken": null,
        "kind": "css",
        "name": "css-id-submit",
        "pairs": 8,
        "rate": 100.0,
        "survived": 8
      },
      {
        "cells": [
          "survived",
          "broken",
          "survived",
          "survived",
          "survived",
          "ambiguous",
          "survived",
          "survived"
        ],
        "expr": ".btn-primary",
        "first_broken": "M2",
        "kind": "css",
        "name": "css-primary-class",
        "pairs": 8,
        "rate": 75.0,
        "survived": 6
      },
      {
        "cells": [
          "broken",
          "survived",
          "survived",
          "survived",
          "broken",
          "ambiguous",
          "survived",
          "survived"
        ],
        "expr": "div.toolbar > button",
        "first_broken": "M1",
        "kind": "css",
        "name": "css-child-button",
        "pairs": 8,
        "rate": 62.5,
        "survived": 5
      },
      {
        "cells": [
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived"
        ],
        "expr": "//*[@id='submit']",
        "first_broken": null,
        "kind": "xpath",
        "name": "xpath-id",
        "pairs": 8,
        "rate": 100.0,
        "survived": 8
      },
      {
        "cells": [
          "broken",
          "survived",
          "broken",
          "survived",
          "survived",
          "ambiguous",
          "survived",
          "survived"
        ],
        "expr": "//button[text()='Pay now']",
        "first_broken": "M1",
        "kind": "xpath",
        "name": "xpath-button-text",
        "pairs": 8,
        "rate": 62.5,
        "survived": 5
      },
      {
        "cells": [
          "survived",
          "survived",
          "broken",
          "survived",
          "survived",
          "ambiguous",
          "survived",
          "survived"
        ],
        "expr": "button+Pay now",
        "first_broken": "M3",
        "kind": "aria",
        "name": "aria-pay-button",
        "pairs": 8,
        "rate": 75.0,
        "survived": 6
      },
      {
        "cells": [
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "broken"
        ],
        "expr": "link+Help",
        "first_broken": "M8",
        "kind": "aria",
        "name": "aria-help-link",
        "pairs": 8,
        "rate": 87.5,
        "survived": 7
      },
      {
        "cells": [
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "survived",
          "broken",
          "survived"
        ],
        "expr": "textbox+Email address",
        "first_broken": "M7",
        "kind": "aria",
        "name": "aria-email-textbox",
        "pairs": 8,
        "rate": 87.5,
        "survived": 7
      }
    ],
    "markdown_sha256": "dee09d4c01b242894c65577f833939fd1135b5032ef95fc79558a4fe4e60f979",
    "most_destructive": {
      "ambiguous": 4,
      "broken": 0,
      "id": "M6",
      "label": "Duplicate submit sibling inserted",
      "op": "dup_sibling",
      "survived": 4
    },
    "mutations": [
      {
        "ambiguous": 0,
        "broken": 2,
        "id": "M1",
        "label": "Submit button demoted to bare div (explicit role kept)",
        "op": "rename_tag",
        "survived": 6
      },
      {
        "ambiguous": 0,
        "broken": 1,
        "id": "M2",
        "label": "Primary class dropped",
        "op": "set_attr",
        "survived": 7
      },
      {
        "ambiguous": 0,
        "broken": 2,
        "id": "M3",
        "label": "Button label shortened",
        "op": "set_text",
        "survived": 6
      },
      {
        "ambiguous": 0,
        "broken": 0,
        "id": "M4",
        "label": "Toolbar children reversed (control: nothing breaks)",
        "op": "reorder_children",
        "survived": 8
      },
      {
        "ambiguous": 0,
        "broken": 1,
        "id": "M5",
        "label": "Submit wrapped in an extra div",
        "op": "wrap",
        "survived": 7
      },
      {
        "ambiguous": 4,
        "broken": 0,
        "id": "M6",
        "label": "Duplicate submit sibling inserted",
        "op": "dup_sibling",
        "survived": 4
      },
      {
        "ambiguous": 0,
        "broken": 1,
        "id": "M7",
        "label": "Email aria-label removed",
        "op": "remove_attr",
        "survived": 7
      },
      {
        "ambiguous": 0,
        "broken": 1,
        "id": "M8",
        "label": "Help link given explicit role",
        "op": "add_attr",
        "survived": 7
      }
    ],
    "schema": "l3-portfolio/a11y-locator-resilience/v1",
    "title": "Checkout toolbar \u2014 locator resilience under 8 DOM mutations",
    "winner": {
      "kind": "aria",
      "locators": 3,
      "pairs": 24,
      "rank": 1,
      "rate": 83.3,
      "survived": 20
    }
  },
  "selector_stability_decay": {
    "schema": "l3-portfolio/selector-stability-decay/v1",
    "tool": "selector_stability_decay",
    "n_locators": 5,
    "n_revisions": 4,
    "n_cells": 20,
    "revisions": [
      0,
      1,
      2,
      3
    ],
    "locators": [
      {
        "locator_id": "aria-1",
        "kind": "aria",
        "first_break": null,
        "survived": true
      },
      {
        "locator_id": "aria-2",
        "kind": "aria",
        "first_break": 1,
        "survived": false
      },
      {
        "locator_id": "css-1",
        "kind": "css",
        "first_break": null,
        "survived": true
      },
      {
        "locator_id": "css-2",
        "kind": "css",
        "first_break": 1,
        "survived": false
      },
      {
        "locator_id": "role-1",
        "kind": "role",
        "first_break": 0,
        "survived": false
      }
    ],
    "per_revision": [
      {
        "revision": 0,
        "alive": 4,
        "broken": 1,
        "survival_rate": 0.8
      },
      {
        "revision": 1,
        "alive": 2,
        "broken": 3,
        "survival_rate": 0.4
      },
      {
        "revision": 2,
        "alive": 3,
        "broken": 2,
        "survival_rate": 0.6
      },
      {
        "revision": 3,
        "alive": 3,
        "broken": 2,
        "survival_rate": 0.6
      }
    ],
    "per_kind": [
      {
        "kind": "aria",
        "n_locators": 2,
        "alive": 5,
        "cells": 8,
        "survival_rate": 0.625
      },
      {
        "kind": "css",
        "n_locators": 2,
        "alive": 5,
        "cells": 8,
        "survival_rate": 0.625
      },
      {
        "kind": "role",
        "n_locators": 1,
        "alive": 2,
        "cells": 4,
        "survival_rate": 0.5
      }
    ],
    "pooled": {
      "survival_rate": 0.6,
      "mean_first_break": 0.6666666666666666,
      "n_stable": 2,
      "n_broken": 3
    },
    "gate": {
      "min_survival": 0.6,
      "passed": true
    },
    "verdict": "PASS",
    "md_sha256": "3576f271dab33db6fdec4118d6b0c78672e9084c0e10d0a02c5da5bc82e16a42"
  },
  "selector_repair_diff": {
    "census": {
      "adopted": 4,
      "by_strategy": {
        "css": 1,
        "label": 1,
        "role": 3,
        "testid": 2,
        "text": 0,
        "xpath": 1
      },
      "rejected": 1,
      "repairs": 8,
      "review": 2,
      "tier_upgrades": 5,
      "unchanged": 1
    },
    "markdown_sha256": "83f23a36faf4af30468b4eaf07dfb8cd6c0c1d89eda1669b13925868c5ca4186",
    "repairs": [
      {
        "after": "page.getByRole('button', { name: 'Complete order' })",
        "after_rank": 1,
        "after_strategy": "role",
        "before": "div.cta-btn > span:nth-child(2)",
        "before_rank": 5,
        "before_strategy": "css",
        "confidence": 0.93,
        "element": "Checkout submit button",
        "id": "s1",
        "page": "/checkout",
        "tier_delta": 4,
        "verdict": "adopt"
      },
      {
        "after": "page.getByTestId('add-to-cart')",
        "after_rank": 4,
        "after_strategy": "testid",
        "before": "button#atc-7731",
        "before_rank": 5,
        "before_strategy": "css",
        "confidence": 0.88,
        "element": "Add-to-cart button",
        "id": "s2",
        "page": "/product",
        "tier_delta": 1,
        "verdict": "adopt"
      },
      {
        "after": "page.getByLabel('Email address')",
        "after_rank": 2,
        "after_strategy": "label",
        "before": "input[name='email']",
        "before_rank": 5,
        "before_strategy": "css",
        "confidence": 0.85,
        "element": "Email field",
        "id": "s3",
        "page": "/signup",
        "tier_delta": 3,
        "verdict": "adopt"
      },
      {
        "after": "page.getByRole('img', { name: 'Search' })",
        "after_rank": 1,
        "after_strategy": "role",
        "before": "span.icon.search",
        "before_rank": 5,
        "before_strategy": "css",
        "confidence": 0.72,
        "element": "Search icon",
        "id": "s4",
        "page": "/",
        "tier_delta": 4,
        "verdict": "review"
      },
      {
        "after": "xpath=//div[@class='cb']//button[text()='Accept']",
        "after_rank": 6,
        "after_strategy": "xpath",
        "before": "xpath=//div[@id='cb']//button",
        "before_rank": 6,
        "before_strategy": "xpath",
        "confidence": 0.65,
        "element": "Cookie banner close",
        "id": "s5",
        "page": "/",
        "tier_delta": 0,
        "verdict": "review"
      },
      {
        "after": "css=.profile-link",
        "after_rank": 5,
        "after_strategy": "css",
        "before": "div.menu >> text=Profile",
        "before_rank": 3,
        "before_strategy": "text",
        "confidence": 0.599,
        "element": "Profile menu link",
        "id": "s6",
        "page": "/account",
        "tier_delta": -2,
        "verdict": "reject"
      },
      {
        "after": "page.getByTestId('cart-count')",
        "after_rank": 4,
        "after_strategy": "testid",
        "before": "page.getByTestId('cart-count')",
        "before_rank": 4,
        "before_strategy": "testid",
        "confidence": 1.0,
        "element": "Cart badge",
        "id": "s7",
        "page": "/",
        "tier_delta": 0,
        "verdict": "unchanged"
      },
      {
        "after": "page.getByRole('button', { name: 'Subscribe' })",
        "after_rank": 1,
        "after_strategy": "role",
        "before": "form button.btn-primary",
        "before_rank": 5,
        "before_strategy": "css",
        "confidence": 0.99,
        "element": "Newsletter submit",
        "id": "s8",
        "page": "/footer",
        "tier_delta": 4,
        "verdict": "adopt"
      }
    ],
    "schema": "l3-portfolio/selector-repair-diff/v1",
    "title": "Checkout suite locator repair batch \u2014 2026-12-21 drift run"
  },
  "trajectory_failure_taxonomy": {
    "benchmark": "synthetic-cua-failure-taxonomy-v1",
    "categories": {
      "hallucinated-element": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      },
      "loop-repeat": {
        "count": 2,
        "share_of_all_steps": 0.0667,
        "share_of_failed_steps": 0.25
      },
      "misclick": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      },
      "premature-submit": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      },
      "scroll-miss": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      },
      "stale-state": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      },
      "wrong-target": {
        "count": 1,
        "share_of_all_steps": 0.0333,
        "share_of_failed_steps": 0.125
      }
    },
    "census": {
      "n_failed_steps": 8,
      "n_steps": 30,
      "n_trajectories": 6,
      "success_rate": 0.3333,
      "zero_failure_trajectories": 2
    },
    "html_sha256": "defc73838ace43e21c87a26ed281acb17b65e0f2fafe49e5d4a792b87e43f4d8",
    "prefix": "ftx",
    "schema": "l3-portfolio/cua-trajectory-failure-taxonomy/v1",
    "thresholds": {
      "min_success_rate": 0.3
    },
    "trajectories": [
      {
        "failed_categories": [
          "misclick"
        ],
        "first_failure_step": 3,
        "id": "t01",
        "n_failures": 1,
        "n_steps": 5,
        "task": "open-settings"
      },
      {
        "failed_categories": [],
        "first_failure_step": null,
        "id": "t02",
        "n_failures": 0,
        "n_steps": 5,
        "task": "type-username"
      },
      {
        "failed_categories": [
          "premature-submit",
          "stale-state"
        ],
        "first_failure_step": 2,
        "id": "t03",
        "n_failures": 2,
        "n_steps": 6,
        "task": "submit-form"
      },
      {
        "failed_categories": [
          "hallucinated-element",
          "loop-repeat"
        ],
        "first_failure_step": 4,
        "id": "t04",
        "n_failures": 3,
        "n_steps": 7,
        "task": "find-button"
      },
      {
        "failed_categories": [
          "scroll-miss",
          "wrong-target"
        ],
        "first_failure_step": 2,
        "id": "t05",
        "n_failures": 2,
        "n_steps": 4,
        "task": "scroll-list"
      },
      {
        "failed_categories": [],
        "first_failure_step": null,
        "id": "t06",
        "n_failures": 0,
        "n_steps": 3,
        "task": "click-save"
      }
    ],
    "verdict": "PASS"
  },
  "dom_action_diff": {
    "schema": "l3-portfolio/dom-action-diff/v1",
    "title": "Checkout flow <demo> & \"v2\"",
    "baseline_trace_id": "base-checkout-7",
    "candidate_trace_id": "cand-checkout-7",
    "n_baseline": 12,
    "n_candidate": 13,
    "n_pairs": 12,
    "n_same": 6,
    "n_changed": 6,
    "n_base_only": 0,
    "n_cand_only": 1,
    "match_rate_pct": 50.0,
    "rows": [
      {
        "row": 1,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 2,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 3,
        "verdict": "CHANGED",
        "diffs": [
          "text"
        ]
      },
      {
        "row": 4,
        "verdict": "CHANGED",
        "diffs": [
          "url"
        ]
      },
      {
        "row": 5,
        "verdict": "CHANGED",
        "diffs": [
          "url"
        ]
      },
      {
        "row": 6,
        "verdict": "CHANGED",
        "diffs": [
          "kind",
          "target",
          "url"
        ]
      },
      {
        "row": 7,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 8,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 9,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 10,
        "verdict": "SAME",
        "diffs": []
      },
      {
        "row": 11,
        "verdict": "CHANGED",
        "diffs": [
          "target"
        ]
      },
      {
        "row": 12,
        "verdict": "CHANGED",
        "diffs": [
          "kind",
          "target",
          "url"
        ]
      },
      {
        "row": 13,
        "verdict": "CANDIDATE_ONLY",
        "diffs": []
      }
    ],
    "html_bytes": 9789,
    "html_sha256": "ab29faf9df3259195af86f725e7c4e9475f0b95a70de82af7a3e132b944d6388"
  },
  "form_error_recovery": {
    "episodes": [
      {
        "attempts": 3,
        "capture_rate": 0.667,
        "converged": true,
        "episode_id": "fe01",
        "field": "email",
        "focus_rate": 1.0,
        "retries_to_fix": 3
      },
      {
        "attempts": 2,
        "capture_rate": 0.5,
        "converged": true,
        "episode_id": "fe02",
        "field": "email",
        "focus_rate": 0.5,
        "retries_to_fix": 2
      },
      {
        "attempts": 2,
        "capture_rate": 0.5,
        "converged": false,
        "episode_id": "fe03",
        "field": "password",
        "focus_rate": 1.0,
        "retries_to_fix": null
      },
      {
        "attempts": 3,
        "capture_rate": 0.667,
        "converged": true,
        "episode_id": "fe04",
        "field": "password",
        "focus_rate": 1.0,
        "retries_to_fix": 3
      },
      {
        "attempts": 2,
        "capture_rate": 0.5,
        "converged": true,
        "episode_id": "fe05",
        "field": "username",
        "focus_rate": 0.5,
        "retries_to_fix": 2
      }
    ],
    "fields": [
      "email",
      "password",
      "username"
    ],
    "md_sha256": "c613b0a22ce6841ae0076252874549c9f9dc3c7e53f93a6e158a21dd29a47263",
    "n_episodes": 5,
    "overall": {
      "capture_rate": 0.583,
      "convergence_rate": 0.8,
      "focus_rate": 0.833
    },
    "per_field": {
      "email": {
        "attempts": 5,
        "capture_rate": 0.6,
        "converged": 2,
        "convergence_rate": 1.0,
        "episodes": 2,
        "focus_rate": 0.8,
        "mean_retries": 2.5
      },
      "password": {
        "attempts": 5,
        "capture_rate": 0.6,
        "converged": 1,
        "convergence_rate": 0.5,
        "episodes": 2,
        "focus_rate": 1.0,
        "mean_retries": 3.0
      },
      "username": {
        "attempts": 2,
        "capture_rate": 0.5,
        "converged": 1,
        "convergence_rate": 1.0,
        "episodes": 1,
        "focus_rate": 0.5,
        "mean_retries": 2.0
      }
    },
    "reasons": [],
    "schema": "l3-portfolio/cua-form-error-recovery/v1",
    "title": "CUA form-validation error-recovery benchmark",
    "total_attempts": 12,
    "verdict": "PASS",
    "worst_capture_field": "username",
    "worst_capture_rate": 0.5,
    "worst_focus_field": "username",
    "worst_focus_rate": 0.5
  },
  "focus_order_verifier": {
    "census": {
      "cycles": 2,
      "escape_hatches": 1,
      "focusable": 6,
      "heading_skips": 1,
      "headings": 4,
      "nodes": 10,
      "tab_stops": 7,
      "traps": 1,
      "unique_tab_stops": 5,
      "unreached_focusable": 1
    },
    "cycles": [
      {
        "end_pos": 3,
        "escaped": false,
        "ids": [
          "n05",
          "n06",
          "n08",
          "n05"
        ],
        "length": 4,
        "start_pos": 0,
        "trap": true
      },
      {
        "end_pos": 6,
        "escaped": true,
        "ids": [
          "n06",
          "n08",
          "n05",
          "n04",
          "n07",
          "n06"
        ],
        "length": 6,
        "start_pos": 1,
        "trap": false
      }
    ],
    "heading_skips": [
      {
        "from_id": "hd02",
        "from_level": 2,
        "skipped_levels": [
          3
        ],
        "to_id": "hd03",
        "to_level": 4
      }
    ],
    "markdown_sha256": "99b546785a948f7acffa809fc33c7ad3119e4348ca79307689a5ed061728c25d",
    "schema": "l3-portfolio/cua-focus-order-verifier/v1",
    "title": "CUA focus-order path verifier",
    "traps": [
      {
        "end_pos": 3,
        "escaped": false,
        "ids": [
          "n05",
          "n06",
          "n08",
          "n05"
        ],
        "length": 4,
        "start_pos": 0,
        "trap": true
      }
    ],
    "verdict": "FAIL"
  },
  "multi_tab_context_switch": {
    "schema": "l3-portfolio/cua-multi-tab-context-switch/v1",
    "title": "CUA multi-tab context-switch confusion report \u2014 Wave 286",
    "source": "cua_multi_tab_context_switch_example.jsonl",
    "n_sessions": 3,
    "verdict": "FAIL",
    "reasons": [
      "s2 wrong rate 0.5 > 0.25",
      "s3 wrong rate 0.5 > 0.25",
      "s3 unrecovered 1 > 0"
    ],
    "sessions": [
      {
        "session_id": "s1",
        "task_id": "checkout-form",
        "tabs": [
          "t0",
          "t1"
        ],
        "actions": 2,
        "wrong": 0,
        "wrong_rate": 0.0,
        "recovered": 0,
        "unrecovered": 0,
        "mean_latency": 0.0,
        "success": true,
        "within_budget": true
      },
      {
        "session_id": "s2",
        "task_id": "research-compare",
        "tabs": [
          "t0",
          "t1",
          "t2"
        ],
        "actions": 2,
        "wrong": 1,
        "wrong_rate": 0.5,
        "recovered": 1,
        "unrecovered": 0,
        "mean_latency": 0.5,
        "success": true,
        "within_budget": false
      },
      {
        "session_id": "s3",
        "task_id": "support-ticket",
        "tabs": [
          "t0",
          "t1"
        ],
        "actions": 2,
        "wrong": 1,
        "wrong_rate": 0.5,
        "recovered": 0,
        "unrecovered": 1,
        "mean_latency": 0.0,
        "success": false,
        "within_budget": false
      }
    ],
    "confusion": [
      {
        "intent": "t0",
        "actual": "t1",
        "count": 2
      }
    ],
    "overall": {
      "actions": 6,
      "wrong": 2,
      "wrong_rate": 0.333,
      "recovered": 1,
      "unrecovered": 1,
      "mean_recovery_latency": 0.5,
      "success_rate": 0.667
    },
    "md_sha256": "5fa820a51b2a879a493d159e5d84764369b739fb5c48a643a94e820c21dd7d85"
  }
};
