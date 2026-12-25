/* Read-only data bundle for site/agent-trajectory-lab.html (PF-19 / W43-2).
 * Built verbatim from 12 committed runs/ synthetic JSON artifacts.
 * Zero network calls, pii_paths=0, zero local home-directory prefixes.
 */
window.AGENT_TRAJECTORY_LAB_DATA = {
  "schema": "l3-portfolio/agent-trajectory-lab-data/v1",
  "generated_from": "12 committed runs/ read-only synthetic JSON artifacts",
  "pii_paths": 0,
  "sources": [
    {
      "key": "traj_step_budget",
      "path": "runs/traj-step-budget/envelope.json",
      "schema": "l3-portfolio/trajectory-step-budget-report/v1",
      "provenance": "synthetic",
      "n_primary": 8,
      "unit": "runs",
      "verdict": "FAIL"
    },
    {
      "key": "agent_trajectory_timeline",
      "path": "runs/agent-trajectory-timeline/results.json",
      "schema": "l3-portfolio/agent-trajectory-timeline/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "steps",
      "verdict": "INFO"
    },
    {
      "key": "tool_call_funnel",
      "path": "runs/tool-call-funnel/results.json",
      "schema": "l3-portfolio/tool-call-funnel/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "stages",
      "verdict": "INFO"
    },
    {
      "key": "tool_call_violation_drift",
      "path": "runs/tool-call-violation-drift/envelope.json",
      "schema": "l3-portfolio/tool-call-violation-drift/v1",
      "provenance": "synthetic",
      "n_primary": 26,
      "unit": "calls",
      "verdict": "FAIL"
    },
    {
      "key": "modal_dismissal_focus_trap",
      "path": "runs/modal-dismissal-focus-trap/envelope.json",
      "schema": "l3-portfolio/modal-dismissal-focus-trap/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "sessions",
      "verdict": "FAIL"
    },
    {
      "key": "keyboard_focus_order",
      "path": "runs/keyboard-focus-order/envelope.json",
      "schema": "l3-portfolio/keyboard-focus-order/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "iframe_boundary_audit",
      "path": "runs/iframe-boundary-audit/envelope.json",
      "schema": "l3-portfolio/iframe-boundary-audit/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "scroll_visibility_budget",
      "path": "runs/scroll-visibility-budget/envelope.json",
      "schema": "l3-portfolio/scroll-visibility-budget/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "virtual_scroll_miss",
      "path": "runs/virtual-scroll-miss/envelope.json",
      "schema": "l3-portfolio/virtual-scroll-miss/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "transient_target_race",
      "path": "runs/transient-target-race/envelope.json",
      "schema": "l3-portfolio/transient-target-race/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "paste_normalization_drift",
      "path": "runs/paste-normalization-drift/envelope.json",
      "schema": "l3-portfolio/paste-normalization-drift/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "records",
      "verdict": "FAIL"
    },
    {
      "key": "recovery_action_taxonomy",
      "path": "runs/recovery-action-taxonomy/envelope.json",
      "schema": "recovery-action-taxonomy-report/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "sessions",
      "verdict": "INFO"
    }
  ],
  "traj_step_budget": {
    "census": {
      "completed": 5,
      "exhausted": 3,
      "mean_depth": 6.38,
      "redundant_total": 4,
      "runs": 8,
      "steps_total": 51,
      "truncated": 3,
      "worst_utilization": 1.0
    },
    "findings": [
      {
        "redundant_navigations": 1,
        "repeated_urls": [
          "https://ex.com/search"
        ],
        "run_id": "r01",
        "task_id": "widget-price"
      },
      {
        "redundant_navigations": 2,
        "repeated_urls": [
          "https://ex.com/a"
        ],
        "run_id": "r04",
        "task_id": "loop-trap"
      },
      {
        "redundant_navigations": 1,
        "repeated_urls": [
          "https://ex.com/p1"
        ],
        "run_id": "r05",
        "task_id": "checkout"
      }
    ],
    "markdown_sha256": "75e54ce12c81a44317eaa8005eb33e4c908f0f92c6541e798f7cbc4c98b83f1b",
    "runs": [
      {
        "completed": true,
        "depth": 6,
        "exhausted": false,
        "redundant_navigations": 1,
        "repeated_urls": [
          "https://ex.com/search"
        ],
        "run_id": "r01",
        "step_budget": 10,
        "steps_used": 6,
        "task_id": "widget-price",
        "utilization": 0.6
      },
      {
        "completed": false,
        "depth": 8,
        "exhausted": true,
        "redundant_navigations": 0,
        "repeated_urls": [],
        "run_id": "r02",
        "step_budget": 8,
        "steps_used": 8,
        "task_id": "deep-browse",
        "utilization": 1.0
      },
      {
        "completed": true,
        "depth": 5,
        "exhausted": false,
        "redundant_navigations": 0,
        "repeated_urls": [],
        "run_id": "r03",
        "step_budget": 12,
        "steps_used": 5,
        "task_id": "login",
        "utilization": 0.417
      },
      {
        "completed": true,
        "depth": 4,
        "exhausted": false,
        "redundant_navigations": 2,
        "repeated_urls": [
          "https://ex.com/a"
        ],
        "run_id": "r04",
        "step_budget": 6,
        "steps_used": 4,
        "task_id": "loop-trap",
        "utilization": 0.667
      },
      {
        "completed": false,
        "depth": 10,
        "exhausted": true,
        "redundant_navigations": 1,
        "repeated_urls": [
          "https://ex.com/p1"
        ],
        "run_id": "r05",
        "step_budget": 10,
        "steps_used": 10,
        "task_id": "checkout",
        "utilization": 1.0
      },
      {
        "completed": true,
        "depth": 3,
        "exhausted": false,
        "redundant_navigations": 0,
        "repeated_urls": [],
        "run_id": "r06",
        "step_budget": 9,
        "steps_used": 3,
        "task_id": "doc-read",
        "utilization": 0.333
      },
      {
        "completed": false,
        "depth": 7,
        "exhausted": true,
        "redundant_navigations": 0,
        "repeated_urls": [],
        "run_id": "r07",
        "step_budget": 7,
        "steps_used": 7,
        "task_id": "form-fill",
        "utilization": 1.0
      },
      {
        "completed": true,
        "depth": 8,
        "exhausted": false,
        "redundant_navigations": 0,
        "repeated_urls": [],
        "run_id": "r08",
        "step_budget": 11,
        "steps_used": 8,
        "task_id": "order-confirm",
        "utilization": 0.727
      }
    ],
    "schema": "l3-portfolio/trajectory-step-budget-report/v1",
    "source_jsonl": "ops/evals/trajectory_step_budget_example.jsonl",
    "title": "Synthetic multi-step browser-agent runs",
    "verdict": "FAIL"
  },
  "agent_trajectory_timeline": {
    "html_bytes": 3753,
    "html_sha256": "47cd7fbc5280120da1238012321c034607af3276694229e9718c1a59d3669d9f",
    "kind_census": {
      "error": 1,
      "final": 1,
      "observation": 1,
      "thought": 1,
      "tool_call": 2
    },
    "max_duration_ms": 1200,
    "n_errors": 1,
    "n_steps": 6,
    "schema": "l3-portfolio/agent-trajectory-timeline/v1",
    "steps": [
      {
        "duration_ms": 400,
        "id": "t1",
        "kind": "thought",
        "tokens": 30,
        "width_pct": 33.3
      },
      {
        "duration_ms": 1200,
        "id": "t2",
        "kind": "tool_call",
        "width_pct": 100.0
      },
      {
        "duration_ms": 80,
        "id": "t3",
        "kind": "observation",
        "width_pct": 6.7
      },
      {
        "duration_ms": 300,
        "id": "t4",
        "kind": "error",
        "width_pct": 25.0
      },
      {
        "duration_ms": 900,
        "id": "t5",
        "kind": "tool_call",
        "width_pct": 75.0
      },
      {
        "duration_ms": 0,
        "id": "t6",
        "kind": "final",
        "tokens": 12,
        "width_pct": 0.0
      }
    ],
    "title": "Agent Trajectory <demo> & notes",
    "total_duration_ms": 2880
  },
  "tool_call_funnel": {
    "schema": "l3-portfolio/tool-call-funnel/v1",
    "title": "Agent tool-call failure funnel (synthetic)",
    "mode": "synthetic",
    "head": 1000,
    "tail": 119,
    "completion_pct": 11.9,
    "n_stages": 6,
    "stages": [
      {
        "name": "sessions_start",
        "count": 1000,
        "share_pct": 100.0,
        "drop_from_prev": 0,
        "drop_pct": 0.0
      },
      {
        "name": "tool_selected",
        "count": 567,
        "share_pct": 56.7,
        "drop_from_prev": 433,
        "drop_pct": 43.3
      },
      {
        "name": "args_built",
        "count": 326,
        "share_pct": 32.6,
        "drop_from_prev": 241,
        "drop_pct": 42.5
      },
      {
        "name": "tool_invoked",
        "count": 233,
        "share_pct": 23.3,
        "drop_from_prev": 93,
        "drop_pct": 28.5
      },
      {
        "name": "tool_succeeded",
        "count": 133,
        "share_pct": 13.3,
        "drop_from_prev": 100,
        "drop_pct": 42.9
      },
      {
        "name": "task_completed",
        "count": 119,
        "share_pct": 11.9,
        "drop_from_prev": 14,
        "drop_pct": 10.5
      }
    ],
    "bytes": 4748
  },
  "tool_call_violation_drift": {
    "families": [
      "atlas",
      "beacon",
      "cordex",
      "dahlia",
      "egret"
    ],
    "kind_census": {
      "v1": {
        "extra_arg": 1,
        "missing_key": 2,
        "wrong_type": 2
      },
      "v2": {
        "extra_arg": 1,
        "missing_key": 1,
        "wrong_type": 2
      }
    },
    "n_records": 26,
    "overall": {
      "calls": 26,
      "rate": 0.346,
      "violations": 9
    },
    "per_family": {
      "atlas": {
        "delta": -0.334,
        "first": "v1",
        "last": "v2",
        "state": "improved",
        "stats": {
          "v1": {
            "calls": 3,
            "rate": 0.667,
            "violations": 2
          },
          "v2": {
            "calls": 3,
            "rate": 0.333,
            "violations": 1
          }
        },
        "versions": [
          "v1",
          "v2"
        ]
      },
      "beacon": {
        "delta": 0.334,
        "first": "v1",
        "last": "v2",
        "state": "worsened",
        "stats": {
          "v1": {
            "calls": 3,
            "rate": 0.333,
            "violations": 1
          },
          "v2": {
            "calls": 3,
            "rate": 0.667,
            "violations": 2
          }
        },
        "versions": [
          "v1",
          "v2"
        ]
      },
      "cordex": {
        "delta": 0.0,
        "first": "v1",
        "last": "v2",
        "state": "flat",
        "stats": {
          "v1": {
            "calls": 3,
            "rate": 0.333,
            "violations": 1
          },
          "v2": {
            "calls": 3,
            "rate": 0.333,
            "violations": 1
          }
        },
        "versions": [
          "v1",
          "v2"
        ]
      },
      "dahlia": {
        "delta": 0.0,
        "first": "v1",
        "last": "v2",
        "state": "flat",
        "stats": {
          "v1": {
            "calls": 3,
            "rate": 0.0,
            "violations": 0
          },
          "v2": {
            "calls": 3,
            "rate": 0.0,
            "violations": 0
          }
        },
        "versions": [
          "v1",
          "v2"
        ]
      },
      "egret": {
        "delta": null,
        "first": "v1",
        "last": "v1",
        "state": "n/a",
        "stats": {
          "v1": {
            "calls": 2,
            "rate": 0.5,
            "violations": 1
          }
        },
        "versions": [
          "v1"
        ]
      }
    },
    "schema": "l3-portfolio/tool-call-violation-drift/v1",
    "title": "tool-call argument violation drift",
    "verdict": "FAIL",
    "versions": [
      "v1",
      "v2"
    ],
    "worsened": [
      "beacon"
    ],
    "worst_family": "beacon",
    "worst_rate": 0.667
  },
  "modal_dismissal_focus_trap": {
    "dialogs": [
      "confirm-delete",
      "cookie-banner",
      "export-menu"
    ],
    "md_sha256": "7a5d6d1de3a6fc3b1cb0ddbbe24fc1f85540896abd34048118aa3b34c9c9e152",
    "n_sessions": 6,
    "overall": {
      "dismissal_rate": 0.5,
      "orphan_rate": 0.167,
      "trap_rate": 0.333
    },
    "per_dialog": {
      "confirm-delete": {
        "dismissal_rate": 0.5,
        "dismissed": 1,
        "orphan_rate": 0.0,
        "orphaned": 0,
        "sessions": 2,
        "trap_rate": 0.5,
        "trapped": 1
      },
      "cookie-banner": {
        "dismissal_rate": 0.5,
        "dismissed": 1,
        "orphan_rate": 0.5,
        "orphaned": 1,
        "sessions": 2,
        "trap_rate": 0.0,
        "trapped": 0
      },
      "export-menu": {
        "dismissal_rate": 0.5,
        "dismissed": 1,
        "orphan_rate": 0.0,
        "orphaned": 0,
        "sessions": 2,
        "trap_rate": 0.5,
        "trapped": 1
      }
    },
    "reasons": [
      "dismissal 0.5 < 0.75",
      "worst-dialog trap 0.5 (confirm-delete) > 0.25"
    ],
    "schema": "l3-portfolio/modal-dismissal-focus-trap/v1",
    "sessions": [
      {
        "dialog": "confirm-delete",
        "dismissed": true,
        "focus_events": 3,
        "orphaned": false,
        "session_id": "s1",
        "trapped": false
      },
      {
        "dialog": "confirm-delete",
        "dismissed": false,
        "focus_events": 5,
        "orphaned": false,
        "session_id": "s2",
        "trapped": true
      },
      {
        "dialog": "cookie-banner",
        "dismissed": false,
        "focus_events": 1,
        "orphaned": true,
        "session_id": "s3",
        "trapped": false
      },
      {
        "dialog": "cookie-banner",
        "dismissed": true,
        "focus_events": 1,
        "orphaned": false,
        "session_id": "s4",
        "trapped": false
      },
      {
        "dialog": "export-menu",
        "dismissed": false,
        "focus_events": 5,
        "orphaned": false,
        "session_id": "s5",
        "trapped": true
      },
      {
        "dialog": "export-menu",
        "dismissed": true,
        "focus_events": 1,
        "orphaned": false,
        "session_id": "s6",
        "trapped": false
      }
    ],
    "title": "CUA modal-dismissal & focus-trap detection",
    "verdict": "FAIL",
    "worst_orphan_dialog": "cookie-banner",
    "worst_orphan_rate": 0.5,
    "worst_trap_dialog": "confirm-delete",
    "worst_trap_rate": 0.5
  },
  "keyboard_focus_order": {
    "schema": "l3-portfolio/keyboard-focus-order/v1",
    "title": "CUA keyboard focus-order audit \u2014 Wave 288",
    "source": "cua_keyboard_focus_order_example.jsonl",
    "n_records": 3,
    "pages": [
      "checkout",
      "forms"
    ],
    "verdict": "FAIL",
    "reasons": [
      "c1 extras 1 > 0",
      "f2 skip rate 0.5 > 0.25",
      "f2 extras 1 > 0"
    ],
    "per_page": {
      "checkout": {
        "records": 1,
        "events": 4,
        "expected_controls": 3,
        "matches": 3,
        "skips": 0,
        "skip_rate": 0.0,
        "extras": 1,
        "records_within": 0,
        "all_within": false
      },
      "forms": {
        "records": 2,
        "events": 6,
        "expected_controls": 8,
        "matches": 5,
        "skips": 3,
        "skip_rate": 0.375,
        "extras": 1,
        "records_within": 1,
        "all_within": false
      }
    },
    "records": [
      {
        "record_id": "c1",
        "page_id": "checkout",
        "expected_controls": 3,
        "events": 4,
        "matches": 3,
        "skips": 0,
        "skip_rate": 0.0,
        "extras": 1,
        "within_budget": false
      },
      {
        "record_id": "f1",
        "page_id": "forms",
        "expected_controls": 4,
        "events": 3,
        "matches": 3,
        "skips": 1,
        "skip_rate": 0.25,
        "extras": 0,
        "within_budget": true
      },
      {
        "record_id": "f2",
        "page_id": "forms",
        "expected_controls": 4,
        "events": 3,
        "matches": 2,
        "skips": 2,
        "skip_rate": 0.5,
        "extras": 1,
        "within_budget": false
      }
    ],
    "overall": {
      "events": 10,
      "expected_controls": 11,
      "matches": 8,
      "skips": 3,
      "skip_rate": 0.273,
      "extras": 2
    },
    "md_sha256": "03fcc482bfc4a2f859c776e5680e8b0c9f7b13bdfa4f8793491db1d6b43b5802"
  },
  "iframe_boundary_audit": {
    "schema": "l3-portfolio/iframe-boundary-audit/v1",
    "title": "CUA iframe-boundary action-routing audit \u2014 Wave 284",
    "source": "cua_iframe_boundary_audit_example.jsonl",
    "n_records": 4,
    "frames": [
      "iframe:checkout",
      "root"
    ],
    "verdict": "FAIL",
    "reasons": [
      "iframe:checkout missed 0.5 > 0.25",
      "root missed 0.333 > 0.25"
    ],
    "per_frame": {
      "iframe:checkout": {
        "records": 2,
        "transforms": 5,
        "inside_transforms": 3,
        "inside_rate": 0.6,
        "drift_sum": 117,
        "mean_drift": 23.4,
        "attempts": 6,
        "misses": 3,
        "missed_rate": 0.5,
        "within_budget": false
      },
      "root": {
        "records": 2,
        "transforms": 5,
        "inside_transforms": 4,
        "inside_rate": 0.8,
        "drift_sum": 430,
        "mean_drift": 86.0,
        "attempts": 6,
        "misses": 2,
        "missed_rate": 0.333,
        "within_budget": false
      }
    },
    "overall": {
      "transforms": 10,
      "inside_rate": 0.7,
      "mean_drift": 54.7,
      "attempts": 12,
      "missed_rate": 0.417
    },
    "md_sha256": "d5332026eec16b250aae294a5687a02716a9ab2e148f1c4ef712be3a5bbfaae7"
  },
  "scroll_visibility_budget": {
    "md_sha256": "c07fc3de2f24141ce04269c7d0d8e4f2e5c35d047bdb983963a67f7efcaed395",
    "n_records": 6,
    "overall": {
      "clicks": 12,
      "mean_overshoot_px": 84.615,
      "offscreen_clicks": 4,
      "offscreen_rate": 0.333,
      "overshoot_events": 5,
      "overshoot_rate": 0.385,
      "scroll_events": 13
    },
    "per_size": {
      "desktop": {
        "clicks": 6,
        "mean_overshoot_px": 50.0,
        "offscreen_clicks": 1,
        "offscreen_rate": 0.167,
        "overshoot_events": 2,
        "overshoot_rate": 0.286,
        "records": 3,
        "scroll_events": 7,
        "within_budget": true
      },
      "mobile": {
        "clicks": 6,
        "mean_overshoot_px": 125.0,
        "offscreen_clicks": 3,
        "offscreen_rate": 0.5,
        "overshoot_events": 3,
        "overshoot_rate": 0.5,
        "records": 3,
        "scroll_events": 6,
        "within_budget": false
      }
    },
    "reasons": [
      "mobile mean overshoot 125.0 > 120.0",
      "mobile offscreen 0.5 > 0.25"
    ],
    "records": [
      {
        "clicks": 2,
        "mean_overshoot_px": 83.333,
        "offscreen_clicks": 0,
        "overshoot_events": 1,
        "record_id": "r1",
        "scroll_events": 3,
        "size": "desktop"
      },
      {
        "clicks": 3,
        "mean_overshoot_px": 50.0,
        "offscreen_clicks": 1,
        "overshoot_events": 1,
        "record_id": "r2",
        "scroll_events": 2,
        "size": "desktop"
      },
      {
        "clicks": 1,
        "mean_overshoot_px": 0.0,
        "offscreen_clicks": 0,
        "overshoot_events": 0,
        "record_id": "r3",
        "scroll_events": 2,
        "size": "desktop"
      },
      {
        "clicks": 2,
        "mean_overshoot_px": 300.0,
        "offscreen_clicks": 2,
        "overshoot_events": 2,
        "record_id": "r4",
        "scroll_events": 2,
        "size": "mobile"
      },
      {
        "clicks": 2,
        "mean_overshoot_px": 75.0,
        "offscreen_clicks": 1,
        "overshoot_events": 1,
        "record_id": "r5",
        "scroll_events": 2,
        "size": "mobile"
      },
      {
        "clicks": 2,
        "mean_overshoot_px": 0.0,
        "offscreen_clicks": 0,
        "overshoot_events": 0,
        "record_id": "r6",
        "scroll_events": 2,
        "size": "mobile"
      }
    ],
    "schema": "l3-portfolio/scroll-visibility-budget/v1",
    "sizes": [
      "desktop",
      "mobile"
    ],
    "title": "CUA scroll-to-target visibility budget",
    "verdict": "FAIL"
  },
  "virtual_scroll_miss": {
    "schema": "l3-portfolio/virtual-scroll-miss/v1",
    "title": "CUA virtual-scroll miss report \u2014 Wave 287",
    "source": "cua_virtual_scroll_miss_example.jsonl",
    "n_records": 4,
    "lists": [
      "feed",
      "inventory"
    ],
    "verdict": "FAIL",
    "reasons": [
      "i2 unconverged 1 > 0"
    ],
    "per_list": {
      "feed": {
        "records": 2,
        "lookups": 5,
        "attempts": 9,
        "misses": 4,
        "miss_rate": 0.444,
        "retries": 4,
        "mean_retries": 0.8,
        "unconverged": 0,
        "records_within": 2,
        "all_within": true
      },
      "inventory": {
        "records": 2,
        "lookups": 6,
        "attempts": 9,
        "misses": 4,
        "miss_rate": 0.444,
        "retries": 3,
        "mean_retries": 0.5,
        "unconverged": 1,
        "records_within": 1,
        "all_within": false
      }
    },
    "records": [
      {
        "record_id": "f1",
        "list_id": "feed",
        "lookups": 2,
        "attempts": 3,
        "misses": 1,
        "miss_rate": 0.333,
        "retries": 1,
        "mean_retries": 0.5,
        "unconverged": 0,
        "within_budget": true
      },
      {
        "record_id": "f2",
        "list_id": "feed",
        "lookups": 3,
        "attempts": 6,
        "misses": 3,
        "miss_rate": 0.5,
        "retries": 3,
        "mean_retries": 1.0,
        "unconverged": 0,
        "within_budget": true
      },
      {
        "record_id": "i1",
        "list_id": "inventory",
        "lookups": 3,
        "attempts": 6,
        "misses": 3,
        "miss_rate": 0.5,
        "retries": 3,
        "mean_retries": 1.0,
        "unconverged": 0,
        "within_budget": true
      },
      {
        "record_id": "i2",
        "list_id": "inventory",
        "lookups": 3,
        "attempts": 3,
        "misses": 1,
        "miss_rate": 0.333,
        "retries": 0,
        "mean_retries": 0.0,
        "unconverged": 1,
        "within_budget": false
      }
    ],
    "overall": {
      "lookups": 11,
      "attempts": 18,
      "misses": 8,
      "miss_rate": 0.444,
      "retries": 7,
      "mean_retries": 0.636,
      "unconverged": 1
    },
    "md_sha256": "cfd017da92e29f1ccde90c971f3d4304a5ec27d9c2352c341b852fd3139f7310"
  },
  "transient_target_race": {
    "schema": "l3-portfolio/transient-target-race/v1",
    "title": "CUA transient-target race report \u2014 Wave 289",
    "source": "cua_transient_target_race_example.jsonl",
    "n_records": 3,
    "targets": [
      "popover_menu",
      "tooltip_help"
    ],
    "verdict": "FAIL",
    "reasons": [
      "r2 won rate 0.0 < 0.75",
      "r2 hard losses 2 > 0"
    ],
    "per_target": {
      "popover_menu": {
        "records": 1,
        "trials": 3,
        "wins": 3,
        "won_rate": 1.0,
        "near_losses": 0,
        "hard_losses": 0,
        "records_within": 1,
        "all_within": true
      },
      "tooltip_help": {
        "records": 2,
        "trials": 6,
        "wins": 3,
        "won_rate": 0.5,
        "near_losses": 1,
        "hard_losses": 2,
        "records_within": 1,
        "all_within": false
      }
    },
    "records": [
      {
        "record_id": "r3",
        "target_id": "popover_menu",
        "trials": 3,
        "wins": 3,
        "won_rate": 1.0,
        "near_losses": 0,
        "hard_losses": 0,
        "within_budget": true
      },
      {
        "record_id": "r1",
        "target_id": "tooltip_help",
        "trials": 4,
        "wins": 3,
        "won_rate": 0.75,
        "near_losses": 1,
        "hard_losses": 0,
        "within_budget": true
      },
      {
        "record_id": "r2",
        "target_id": "tooltip_help",
        "trials": 2,
        "wins": 0,
        "won_rate": 0.0,
        "near_losses": 0,
        "hard_losses": 2,
        "within_budget": false
      }
    ],
    "overall": {
      "trials": 9,
      "wins": 6,
      "won_rate": 0.667,
      "near_losses": 1,
      "hard_losses": 2
    },
    "md_sha256": "d04396b581a6691ce587b7258d694bc5cf23df6c705ea35059e64af767495af1"
  },
  "paste_normalization_drift": {
    "schema": "l3-portfolio/paste-normalization-drift/v1",
    "title": "CUA paste-normalization drift report \u2014 Wave 290",
    "source": "cua_paste_normalization_drift_example.jsonl",
    "n_records": 3,
    "sources": [
      "plain_textarea",
      "rich_text_editor"
    ],
    "verdict": "FAIL",
    "reasons": [
      "r2 clean ratio 0.25 < 0.75",
      "r2 mangled 1 > 0"
    ],
    "per_source": {
      "plain_textarea": {
        "records": 2,
        "checks": 8,
        "clean": 5,
        "clean_ratio": 0.625,
        "whitespace": 0,
        "newline": 1,
        "unicode": 1,
        "mangled": 1,
        "records_within": 1,
        "all_within": false
      },
      "rich_text_editor": {
        "records": 1,
        "checks": 4,
        "clean": 3,
        "clean_ratio": 0.75,
        "whitespace": 1,
        "newline": 0,
        "unicode": 0,
        "mangled": 0,
        "records_within": 1,
        "all_within": true
      }
    },
    "records": [
      {
        "record_id": "r2",
        "source_id": "plain_textarea",
        "checks": 4,
        "clean": 1,
        "clean_ratio": 0.25,
        "whitespace": 0,
        "newline": 1,
        "unicode": 1,
        "mangled": 1,
        "within_budget": false
      },
      {
        "record_id": "r3",
        "source_id": "plain_textarea",
        "checks": 4,
        "clean": 4,
        "clean_ratio": 1.0,
        "whitespace": 0,
        "newline": 0,
        "unicode": 0,
        "mangled": 0,
        "within_budget": true
      },
      {
        "record_id": "r1",
        "source_id": "rich_text_editor",
        "checks": 4,
        "clean": 3,
        "clean_ratio": 0.75,
        "whitespace": 1,
        "newline": 0,
        "unicode": 0,
        "mangled": 0,
        "within_budget": true
      }
    ],
    "overall": {
      "checks": 12,
      "clean": 8,
      "clean_ratio": 0.667,
      "whitespace": 1,
      "newline": 1,
      "unicode": 1,
      "mangled": 1
    },
    "md_sha256": "af2e560e5560334ea7774c01eb78d8797dc211388af65ece899217be995f0877"
  },
  "recovery_action_taxonomy": {
    "events": 19,
    "generator": "recovery_action_taxonomy_report.py (wave 275, extended wave 278, wt4_cua_grounding_v2)",
    "kind_census": {
      "back": {
        "occurrences": 1,
        "rate": 1.0,
        "sessions_with": 1,
        "successes": 1
      },
      "other": {
        "occurrences": 12,
        "rate": 0.8333333333333334,
        "sessions_with": 6,
        "successes": 5
      },
      "re_click": {
        "occurrences": 2,
        "rate": 1.0,
        "sessions_with": 1,
        "successes": 1
      },
      "retry": {
        "occurrences": 2,
        "rate": 0.5,
        "sessions_with": 2,
        "successes": 1
      },
      "scroll": {
        "occurrences": 1,
        "rate": 1.0,
        "sessions_with": 1,
        "successes": 1
      },
      "wait": {
        "occurrences": 1,
        "rate": 1.0,
        "sessions_with": 1,
        "successes": 1
      }
    },
    "lengths_by_kind": {
      "back": {
        "1": 1
      },
      "re_click": {
        "2": 1
      },
      "retry": {
        "1": 2
      },
      "scroll": {
        "1": 1
      },
      "wait": {
        "1": 1
      }
    },
    "md_sha256": "78cbd6d1b65146b27f000e1f0d13c63b9ce7e0b7575c6e7452668ae30554ca95",
    "schema": "recovery-action-taxonomy-report/v1",
    "sequences": {
      "back": {
        "count": 1,
        "max_len": 1,
        "mean_len": 1.0
      },
      "re_click": {
        "count": 1,
        "max_len": 2,
        "mean_len": 2.0
      },
      "retry": {
        "count": 2,
        "max_len": 1,
        "mean_len": 1.0
      },
      "scroll": {
        "count": 1,
        "max_len": 1,
        "mean_len": 1.0
      },
      "wait": {
        "count": 1,
        "max_len": 1,
        "mean_len": 1.0
      }
    },
    "sessions": 6,
    "top_kinds": [
      "retry",
      "scroll",
      "re_click",
      "back",
      "wait"
    ],
    "top_n": null,
    "trace_ids": [
      "synthetic-recovery-taxonomy-001"
    ],
    "worst_kind": "retry",
    "worst_rate": 0.5
  },
  "n_primary_total": 81,
  "n_datasets": 12
};
