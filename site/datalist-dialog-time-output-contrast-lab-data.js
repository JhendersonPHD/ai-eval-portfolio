// Static zero-CDN data bundle for site/datalist-dialog-time-output-contrast-lab.html (PF-54 / W113-2).
// Live disk counts, 10 scripts/ CLI line/byte totals, and live site-audit censuses measured 2026-12-25.
// Failure-law probe rows (W181 D1-D9, W182 N1-N9, W183 T1-T8, W184 O1-O8, W329 D1/D2/A1/A2) with 0 live hits
// are explicitly tagged as deterministic synthetic contract probes distinct from the live portfolio baseline.
window.DATALIST_DIALOG_TIME_OUTPUT_CONTRAST_DATA = {
  "schema": "l3-portfolio/datalist-dialog-time-output-contrast-lab-data/v1",
  "feature_id": "PF-54",
  "wave": "W113-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 10,
  "scripts_lines_total": 4389,
  "scripts_bytes_total": 184454,
  "coverage_baseline": {
    "inner_scripts_min_floor": 201,
    "inner_scripts_live_count": 205,
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "outer_scripts_min_floor": 100,
    "outer_scripts_live_count": 131,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 139,
    "site_html_baseline_pre_pf54": 137,
    "site_css_baseline_pre_pf54": 73
  },
  "provenance": {
    "live_site": "Live disk and site scans measured 2026-12-25 over the pre-PF-54 137-page / 73-CSS site baseline (>= 201 inner scripts/ CLIs [live 205], >= 256 tools/ CLIs [live 372], >= 100 outer l3-portfolio/scripts/ CLIs [live 131]): W181 datalist (0 errors, 0 advisories; PF-54 dogfoods 1 clean datalist + 6 options), W182 dialog (5 surfaces across index.html & videos.html, 0 errors, 1 live N8 advisory on videos.html:97), W183 time (0 errors, 0 advisories; PF-54 dogfoods 1 canonical date <time datetime=\"2026-12-25\">), W184 output (30 pre-existing outputs across 7 pages, 17 with_for, 0 errors, 30 O5 advisories; PF-54 dogfoods 4 form-associated <output for> sliders with 0 advisories), W329 anchor hygiene (4,083 IDs, 3,184 hrefs, 311 #frag refs, 0 D1/D2/A1/A2), W177 headings (109/137 clean, 56 violations across 28 pages), W176 CSS custom props (1,192 declared, 1,184 referenced [99.3%], 8 U1, 18 A1), W162 style.css contrast (443 pairs: 178/178 text PASS, 196 SC 1.4.11 UI hairline failures), check_og_image_dims (136 tags / 91 assets: 64 PNG 1200x630 + 27 WEBP; 1 G1 on owner-gated page.html), and check_og_twitter_meta (0 errors, 33 fallback advisories).",
    "synthetic_probes": "Every law-taxonomy row whose live portfolio count is 0 (W181 D1-D9, W182 N1-N7 & N9, W183 T1-T8, W184 O1-O4 & O6-O8, and W329 D1/D2/A1/A2) is explicitly marked as a deterministic synthetic contract probe illustrating the exact specification failure each CLI catches."
  },
  "clis": [
    {
      "name": "html_datalist_option_lint_cli.py",
      "dir": "scripts",
      "wave": "W181",
      "view": "datalist-dialog-aria-lab",
      "lines": 488,
      "bytes": 21050,
      "provenance": "Live site scan (137 pre-PF-54 / 138 post-PF-54, 0 errors)",
      "role": "Native <datalist>/<option>/list= autocomplete grammar linter covering 6 error laws (D1, D2, D4, D7, D8, D9) and 3 advisory laws (D3, D5, D6).",
      "cmd": "python3 scripts/html_datalist_option_lint_cli.py --root site --strict-advisories --json"
    },
    {
      "name": "html_dialog_aria_label_audit_cli.py",
      "dir": "scripts",
      "wave": "W182",
      "view": "datalist-dialog-aria-lab",
      "lines": 494,
      "bytes": 21603,
      "provenance": "Live site scan (5 surfaces / 2 pages, 0 errors, 1 N8 advisory)",
      "role": "Dialog accessible-name and description computability auditor (AccName 1.2 precedence, N1-N9 across native <dialog>, role=dialog, alertdialog, and aria-modal).",
      "cmd": "python3 scripts/html_dialog_aria_label_audit_cli.py --root site"
    },
    {
      "name": "html_time_datetime_iso_cli.py",
      "dir": "scripts",
      "wave": "W183",
      "view": "time-output-binding-lab",
      "lines": 610,
      "bytes": 26432,
      "provenance": "Live site scan (0 errors; PF-54 dogfoods 1 canonical <time>)",
      "role": "HTML <time>/<del>/<ins> datetime ISO-8601 / RFC 3339 ABNF & calendar-instant validator (T1-T4 errors, T5-T8 advisories).",
      "cmd": "python3 scripts/html_time_datetime_iso_cli.py --root site --strict-advisories"
    },
    {
      "name": "html_output_for_binding_lint_cli.py",
      "dir": "scripts",
      "wave": "W184",
      "view": "time-output-binding-lab",
      "lines": 512,
      "bytes": 23079,
      "provenance": "Live site scan (30 pre-PF-54 outputs / 7 pages, 0 errors, 30 O5)",
      "role": "HTML <output> for-binding, interactive content-model, form-association, and role=status announcement linter (O1-O3 errors, O4-O8 advisories).",
      "cmd": "python3 scripts/html_output_for_binding_lint_cli.py --root site"
    },
    {
      "name": "anchor_target_hygiene_cli.py",
      "dir": "scripts",
      "wave": "W329",
      "view": "anchor-target-hygiene-lab",
      "lines": 443,
      "bytes": 19229,
      "provenance": "Live site scan (4,083 IDs, 311 #frag refs, 0 D1/D2/A1/A2)",
      "role": "Anchor target-space hygiene and inbound blast-radius auditor catching duplicate IDs (D1), shadowed <a name> (D2), invalid whitespace IDs (A1), and duplicate <a name> (A2).",
      "cmd": "python3 scripts/anchor_target_hygiene_cli.py --root site --strict --json"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W101/W178",
      "view": "anchor-target-hygiene-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live site scan (136 tags, 91 unique assets, 64 PNG 1200x630)",
      "role": "Strict SFW binary-header og:image dimension and aspect-ratio verifier (G1-G9: 1200x630 PNG hi-res spec vs 16:9 WEBP posters).",
      "cmd": "python3 scripts/check_og_image_dims.py --page datalist-dialog-time-output-contrast-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "anchor-target-hygiene-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live site scan (137 pages, 0 findings, 33 fallback advisories)",
      "role": "Open Graph, Twitter card, and absolute canonical meta completeness auditor (M1-M4) with fallback advisory telemetry.",
      "cmd": "python3 scripts/check_og_twitter_meta.py"
    },
    {
      "name": "check_a11y_headings.py",
      "dir": "scripts",
      "wave": "W177",
      "view": "headings-css-contrast-lab",
      "lines": 191,
      "bytes": 7791,
      "provenance": "Live site scan (109/137 clean, 56 violations across 28 pages)",
      "role": "Static HTML accessibility heading-order and landmark auditor enforcing single <h1> (H1), non-skipping hierarchy (H2), and <main>/<nav> landmarks (H3).",
      "cmd": "python3 scripts/check_a11y_headings.py --site site --json"
    },
    {
      "name": "check_css_custom_props.py",
      "dir": "scripts",
      "wave": "W176",
      "view": "headings-css-contrast-lab",
      "lines": 205,
      "bytes": 8077,
      "provenance": "Live site scan (73 CSS / 137 HTML, 1,184/1,192 used, 8 U1, 18 A1)",
      "role": "Case-sensitive CSS custom-property usage and cross-file duplicate auditor scanning site CSS stylesheets and HTML <style> blocks (U1 unused, A1 duplicate).",
      "cmd": "python3 scripts/check_css_custom_props.py --root site --quiet"
    },
    {
      "name": "check_style_dark_contrast.py",
      "dir": "scripts",
      "wave": "W162",
      "view": "headings-css-contrast-lab",
      "lines": 679,
      "bytes": 26668,
      "provenance": "Live style.css scan (443 pairs: 178/178 text PASS, 196 UI hairline)",
      "role": "WCAG 2.2 AA contrast engine for site/style.css resolving var() chains and premultiplied color-mix() across dark, light, and print themes (SC 1.4.3 & SC 1.4.11).",
      "cmd": "python3 scripts/check_style_dark_contrast.py --css site/style.css --advisory-ui"
    }
  ],
  "datalist_dialog": {
    "w181_census": {
      "pages_pre_pf54": 137,
      "datalists_pre_pf54": 0,
      "dogfood_datalists_pf54": 1,
      "dogfood_options_pf54": 6,
      "dogfood_list_refs_pf54": 1,
      "errors": 0,
      "advisories": 0,
      "supported_input_types": [
        "text",
        "search",
        "url",
        "tel",
        "email",
        "number",
        "date",
        "month",
        "week",
        "time",
        "datetime-local",
        "range",
        "color"
      ],
      "ignored_input_types": [
        "password",
        "checkbox",
        "radio",
        "file",
        "submit",
        "image",
        "hidden",
        "button",
        "reset"
      ]
    },
    "w182_census": {
      "pages_scanned": 137,
      "pages_with_surfaces": 2,
      "surfaces": 5,
      "native_dialog": 2,
      "role_dialog": 3,
      "alertdialog": 0,
      "aria_modal": 4,
      "labelledby": 5,
      "aria_label": 0,
      "describedby": 0,
      "details": 0,
      "errors": 0,
      "advisories": 1,
      "by_code": {
        "N8": 1
      }
    },
    "live_surfaces": [
      {
        "page": "index.html",
        "surfaces": 3,
        "native_dialog": 1,
        "role_dialog": 2,
        "aria_modal": 2,
        "labelledby": 3,
        "advisories": 0,
        "status": "CLEAN",
        "detail": "1 native <dialog> + 2 role=dialog surfaces; all 3 carry resolving aria-labelledby IDs with 0 N1-N9 findings."
      },
      {
        "page": "videos.html",
        "surfaces": 2,
        "native_dialog": 1,
        "role_dialog": 1,
        "aria_modal": 2,
        "labelledby": 2,
        "advisories": 1,
        "status": "1 N8 ADVISORY",
        "detail": "Line 97 native <dialog> sets aria-modal=\"true\"; showModal() already supplies modality, so N8 flags the redundant attribute."
      }
    ],
    "w181_laws": [
      {
        "code": "D1",
        "slug": "datalist_missing_id",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "<datalist> has no usable id, so no input[list] IDREF can ever reach its suggestions."
      },
      {
        "code": "D2",
        "slug": "list_target_missing",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "list=\"X\" points at an id with no <datalist id=\"X\"> in the same document; attribute is inert."
      },
      {
        "code": "D3",
        "slug": "datalist_unreferenced",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "<datalist id=\"...\"> is never referenced by any list attribute; dead markup shipped to client."
      },
      {
        "code": "D4",
        "slug": "option_empty_value",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "<option> yields an empty effective suggestion (value=\"\" or no value and no text); WHATWG filters it out."
      },
      {
        "code": "D5",
        "slug": "option_disabled",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "disabled <option> is filtered from the autocomplete popup by WHATWG suggestion rules."
      },
      {
        "code": "D6",
        "slug": "duplicate_option_value",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Two <option> elements in one datalist emit the same suggestion value twice."
      },
      {
        "code": "D7",
        "slug": "datalist_role_forbidden",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "role= attribute on <datalist> overrides the non-overridable implicit listbox role."
      },
      {
        "code": "D8",
        "slug": "list_inert_on_target",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "list= placed on a non-input element or an ignoring input type (password, checkbox, radio, file, hidden, submit, button, reset, image)."
      },
      {
        "code": "D9",
        "slug": "datalist_no_options",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Referenced <datalist> has zero <option> descendants, so the dropdown affordance opens empty."
      }
    ],
    "w182_laws": [
      {
        "code": "N1",
        "slug": "name_not_annunciable",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Effective dialog name resolves to whitespace, &nbsp;, zero-width chars, or punctuation only (or unnamed native <dialog>)."
      },
      {
        "code": "N2",
        "slug": "labelledby_all_blank",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Every id in aria-labelledby exists in DOM (passing static existence checks) yet resolves to zero annunciable text."
      },
      {
        "code": "N3",
        "slug": "name_repeats_role",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "aria-label only repeats a role word (dialog, modal, popup, window, overlay, panel, drawer)."
      },
      {
        "code": "N4",
        "slug": "describedby_dangling",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "aria-describedby references an id no element in the document declares; description is dropped silently."
      },
      {
        "code": "N5",
        "slug": "alertdialog_no_describedby",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "role=\"alertdialog\" omits aria-describedby; ARIA 1.2 recommends referencing the alert message element."
      },
      {
        "code": "N6",
        "slug": "both_name_sources",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Both aria-labelledby and aria-label present; AccName 1.2 gives precedence to aria-labelledby so aria-label is dead weight."
      },
      {
        "code": "N7",
        "slug": "name_equals_description",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "aria-labelledby and aria-describedby share an id, causing assistive tech to announce the same text twice."
      },
      {
        "code": "N8",
        "slug": "native_dialog_aria_modal",
        "severity": "advisory",
        "live_hits": 1,
        "provenance": "Live site finding (videos.html:97)",
        "detail": "aria-modal=\"true\" on native <dialog> is redundant with showModal() and false if opened via show()."
      },
      {
        "code": "N9",
        "slug": "details_dangling",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "aria-details references an id no element in the document declares."
      }
    ]
  },
  "time_output": {
    "w183_census": {
      "pages_pre_pf54": 137,
      "time_elements_pre_pf54": 0,
      "datetime_attrs_pre_pf54": 0,
      "dogfood_time_pf54": 1,
      "dogfood_value_pf54": "2026-12-25",
      "errors": 0,
      "advisories": 0
    },
    "w184_census": {
      "pages_pre_pf54": 137,
      "pages_with_output_pre_pf54": 7,
      "outputs_pre_pf54": 30,
      "with_for_pre_pf54": 17,
      "for_tokens_pre_pf54": 17,
      "form_associated_pre_pf54": 0,
      "named_pre_pf54": 0,
      "aria_muted_pre_pf54": 0,
      "errors_pre_pf54": 0,
      "advisories_pre_pf54": 30,
      "dogfood_outputs_pf54": 4,
      "dogfood_with_for_pf54": 4,
      "dogfood_form_associated_pf54": 4
    },
    "w183_laws": [
      {
        "code": "T1",
        "slug": "invalid_datetime_syntax",
        "severity": "error",
        "live_hits": 0,
        "sample": "2026-12-25T16:00+0530",
        "provenance": "Synthetic contract probe",
        "detail": "Value fails HTML datetime ABNF (colon-less offset +0530, leading/trailing spaces, PT1.5H fractional hour)."
      },
      {
        "code": "T2",
        "slug": "impossible_instant",
        "severity": "error",
        "live_hits": 0,
        "sample": "2023-02-29",
        "provenance": "Synthetic contract probe",
        "detail": "Shape matches ABNF but calendar/clock instant does not exist (non-leap Feb 29, month 13, 24:00, week 54, leap sec != 23:59:60)."
      },
      {
        "code": "T3",
        "slug": "time_text_not_datetime",
        "severity": "error",
        "live_hits": 0,
        "sample": "<time>Dec 25</time>",
        "provenance": "Synthetic contract probe",
        "detail": "<time> has no datetime attribute and prose text is not itself a valid HTML datetime string."
      },
      {
        "code": "T4",
        "slug": "empty_datetime",
        "severity": "error",
        "live_hits": 0,
        "sample": "datetime=\"   \"",
        "provenance": "Synthetic contract probe",
        "detail": "datetime attribute is empty or whitespace-only, silently falling back to text content."
      },
      {
        "code": "T5",
        "slug": "inert_foreign_datetime",
        "severity": "advisory",
        "live_hits": 0,
        "sample": "<span datetime=\"2026-12-25\">",
        "provenance": "Synthetic contract probe",
        "detail": "datetime placed on an element other than <time>, <del>, or <ins>; attribute is inert."
      },
      {
        "code": "T6",
        "slug": "noncanonical_datetime",
        "severity": "advisory",
        "live_hits": 0,
        "sample": "2026-12-25 16:00z",
        "provenance": "Synthetic contract probe",
        "detail": "Valid HTML but non-canonical RFC 3339 punctuation (space separator instead of T, lower-case z or w)."
      },
      {
        "code": "T7",
        "slug": "naive_local_datetime",
        "severity": "advisory",
        "live_hits": 0,
        "sample": "2026-12-25T16:00",
        "provenance": "Synthetic contract probe",
        "detail": "Time-bearing value lacks a UTC offset (Z or +-HH:MM); syndicators and browsers diverge by timezone."
      },
      {
        "code": "T8",
        "slug": "ins_del_missing_datetime",
        "severity": "advisory",
        "live_hits": 0,
        "sample": "<ins>Updated Dec 25, 2026</ins>",
        "provenance": "Synthetic contract probe",
        "detail": "<ins>/<del> mentions an edit date in prose without a machine-readable datetime attribute."
      }
    ],
    "w184_laws": [
      {
        "code": "O1",
        "slug": "dangling_for_token",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "for token matches no element id in document (common bug: referencing input name= instead of id=)."
      },
      {
        "code": "O2",
        "slug": "for_present_but_empty",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "for=\"\" is present but empty: binds zero controls (distinct from omitting for, which binds form owner labelables)."
      },
      {
        "code": "O3",
        "slug": "interactive_or_tabindex",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "<output> contains an interactive descendant (a[href], button, input, select) or any tabindex descendant."
      },
      {
        "code": "O4",
        "slug": "nonlabelable_for_target",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "for token points to an existing non-labelable element (not button/input/meter/output/progress/select/textarea)."
      },
      {
        "code": "O5",
        "slug": "no_form_owner",
        "severity": "advisory",
        "live_hits": 30,
        "provenance": "Live site finding (30 outputs / 7 pages)",
        "detail": "<output> lacks a <form> ancestor or valid form= id, so default for is empty and form.reset() skips it."
      },
      {
        "code": "O6",
        "slug": "aria_muted",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "role override, aria-live=\"off\", or aria-hidden=\"true\" silences <output>'s implicit role=status live region."
      },
      {
        "code": "O7",
        "slug": "named_but_not_submittable",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "name= set on <output>; <output> is labelable/resetable but never enters form submission payload."
      },
      {
        "code": "O8",
        "slug": "duplicate_for_token",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe",
        "detail": "Same element id appears twice in one output[for] space-separated token set."
      }
    ],
    "live_output_pages": [
      {
        "page": "release-gate-sim.html",
        "outputs": 8,
        "with_for": 8,
        "form_associated": 0,
        "o5_advisories": 8,
        "provenance": "Live W184 scan"
      },
      {
        "page": "kv-slo-simulator.html",
        "outputs": 7,
        "with_for": 7,
        "form_associated": 0,
        "o5_advisories": 7,
        "provenance": "Live W184 scan"
      },
      {
        "page": "oss-tools-hub.html",
        "outputs": 6,
        "with_for": 0,
        "form_associated": 0,
        "o5_advisories": 6,
        "provenance": "Live W184 scan"
      },
      {
        "page": "datalist-dialog-time-output-contrast-lab.html",
        "outputs": 4,
        "with_for": 4,
        "form_associated": 4,
        "o5_advisories": 0,
        "provenance": "PF-54 dogfooded clean"
      },
      {
        "page": "live-3toad-moe-kv-slo.html",
        "outputs": 2,
        "with_for": 2,
        "form_associated": 0,
        "o5_advisories": 2,
        "provenance": "Live W184 scan"
      },
      {
        "page": "jepa-collapse-curve-demo.html",
        "outputs": 2,
        "with_for": 0,
        "form_associated": 0,
        "o5_advisories": 2,
        "provenance": "Live W184 scan"
      },
      {
        "page": "judge-drift-rubric-tiebreak-explorer.html",
        "outputs": 2,
        "with_for": 0,
        "form_associated": 0,
        "o5_advisories": 2,
        "provenance": "Live W184 scan"
      }
    ]
  },
  "anchor_hygiene": {
    "w329_census": {
      "pages": 137,
      "ids": 4083,
      "a_names": 0,
      "href_refs": 3184,
      "frag_refs": 311,
      "bare_hash": 0,
      "external_skipped": 447,
      "d1_duplicate_id": 0,
      "d2_name_shadowed_by_id": 0,
      "a1_invalid_id": 0,
      "a2_duplicate_a_name": 0
    },
    "og_twitter_census": {
      "og_pages_scanned": 137,
      "og_tags": 136,
      "unique_assets": 91,
      "png_1200x630": 64,
      "webp_16x9": 27,
      "og_errors": 1,
      "og_error_detail": "G1 og_meta_missing on owner-gated site/page.html",
      "twitter_pages_scanned": 137,
      "twitter_skipped_fragments": 1,
      "twitter_findings": 0,
      "twitter_fallback_advisories": 33
    },
    "w329_laws": [
      {
        "code": "D1",
        "slug": "duplicate_id",
        "severity": "error",
        "live_hits": 0,
        "blast_radius": "High (N inbound #frag mis-landings)",
        "provenance": "Synthetic contract probe",
        "detail": "Two or more elements share one id on a page; getElementById tree order sends every #frag link only to the first element."
      },
      {
        "code": "D2",
        "slug": "name_shadowed_by_id",
        "severity": "error",
        "live_hits": 0,
        "blast_radius": "Medium (legacy <a name> unreachable)",
        "provenance": "Synthetic contract probe",
        "detail": "Legacy <a name=\"x\"> coexists with id=\"x\"; HTML fragment lookup resolves id first, making <a name> permanently unreachable."
      },
      {
        "code": "A1",
        "slug": "invalid_id",
        "severity": "advisory",
        "live_hits": 0,
        "blast_radius": "Low (CSS #id & querySelector break)",
        "provenance": "Synthetic contract probe",
        "detail": "id attribute is empty or contains whitespace; spec-invalid and breaks unescaped CSS selectors and deep-link tooling."
      },
      {
        "code": "A2",
        "slug": "duplicate_a_name",
        "severity": "advisory",
        "live_hits": 0,
        "blast_radius": "Low (legacy-only ambiguity)",
        "provenance": "Synthetic contract probe",
        "detail": "Two legacy <a name> anchors share the same value on a page with no overriding id attribute."
      }
    ],
    "top_id_pages": [
      {
        "page": "index.html",
        "ids": 121,
        "hrefs": 322,
        "frags": 31
      },
      {
        "page": "playground.html",
        "ids": 119,
        "hrefs": 62,
        "frags": 2
      },
      {
        "page": "interview-mode.html",
        "ids": 80,
        "hrefs": 66,
        "frags": 16
      },
      {
        "page": "calibration-pareto-lab.html",
        "ids": 77,
        "hrefs": 17,
        "frags": 1
      },
      {
        "page": "videos.html",
        "ids": 74,
        "hrefs": 113,
        "frags": 1
      },
      {
        "page": "web-governance-eval-lab.html",
        "ids": 74,
        "hrefs": 19,
        "frags": 1
      },
      {
        "page": "proof-matrix.html",
        "ids": 71,
        "hrefs": 154,
        "frags": 32
      },
      {
        "page": "hallucination-frontier-lab.html",
        "ids": 70,
        "hrefs": 18,
        "frags": 1
      },
      {
        "page": "release-gate-sim.html",
        "ids": 69,
        "hrefs": 22,
        "frags": 8
      },
      {
        "page": "case-study-taxonomy-lab.html",
        "ids": 67,
        "hrefs": 16,
        "frags": 1
      }
    ]
  },
  "headings_css_contrast": {
    "w177_census": {
      "files_scanned": 137,
      "clean_pages": 109,
      "pages_with_violations": 28,
      "violation_count": 56,
      "by_kind": [
        {
          "kind": "nav_missing",
          "law": "H3",
          "count": 26,
          "detail": "Standalone demo/walkthrough HTML fragments without a <nav> or role=navigation landmark."
        },
        {
          "kind": "main_missing",
          "law": "H3",
          "count": 22,
          "detail": "Embedded showcase/walkthrough pages lacking a <main> or role=main landmark."
        },
        {
          "kind": "h1_missing",
          "law": "H1",
          "count": 4,
          "detail": "h3-seam-lipsync-explorer.html, kv-slo-cliff-explorer.html, page.html, rag-fuzz-payload-matrix-explorer.html."
        },
        {
          "kind": "h1_multiple",
          "law": "H1",
          "count": 2,
          "detail": "oss-tools-hub.html (3 <h1>) and viewport-hitbox-margin-card.html (2 <h1>)."
        },
        {
          "kind": "heading_skip",
          "law": "H2",
          "count": 2,
          "detail": "multi-agent-falsification-gates.html:94 (h1->h3) and rag-fuzz-multiturn-demo.html:97 (h1->h3)."
        }
      ]
    },
    "w176_census": {
      "css_files": 73,
      "html_files": 137,
      "distinct_declared": 1192,
      "declaration_sites": 1691,
      "var_refs_total": 13355,
      "referenced_distinct": 1184,
      "unused_u1": 8,
      "cross_file_a1": 18,
      "pf54_tokens_declared": 21,
      "pf54_tokens_referenced": 21,
      "unused_tokens": [
        {
          "token": "--acc2",
          "files": 1,
          "source": "cua-dpr-sticky-explorer.html (<style>)",
          "detail": "Inline <style> palette token declared but unreferenced."
        },
        {
          "token": "--dpr1",
          "files": 1,
          "source": "cua-dpr-sticky-explorer.html (<style>)",
          "detail": "DPR 1x chart color variable declared in <style> without var()."
        },
        {
          "token": "--dpr15",
          "files": 1,
          "source": "cua-dpr-sticky-explorer.html (<style>)",
          "detail": "DPR 1.5x chart color variable declared in <style> without var()."
        },
        {
          "token": "--dpr2",
          "files": 1,
          "source": "cua-dpr-sticky-explorer.html (<style>)",
          "detail": "DPR 2x chart color variable declared in <style> without var()."
        },
        {
          "token": "--dpr3",
          "files": 1,
          "source": "cua-dpr-sticky-explorer.html (<style>)",
          "detail": "DPR 3x chart color variable declared in <style> without var()."
        },
        {
          "token": "--ksl-bg",
          "files": 1,
          "source": "kv-slo-cliff.css",
          "detail": "Declared background token never read via var(--ksl-bg)."
        },
        {
          "token": "--l-glow-em",
          "files": 1,
          "source": "landing.css",
          "detail": "Legacy landing glow variable superseded by direct radial-gradient."
        },
        {
          "token": "--primary",
          "files": 38,
          "source": "38 lab CSS sheets (BEM --primary:hover)",
          "detail": "Regex edge-case: BEM modifier .*-btn--primary:hover matches DECL_RE; PF-54 avoids --modifier:pseudo."
        }
      ]
    },
    "w162_census": {
      "pairs_total": 443,
      "text_pairs": 178,
      "text_failures": 0,
      "ui_pairs": 265,
      "ui_failures": 196,
      "advisories_subsumed": 17,
      "unresolved_translucent": 84,
      "themes": [
        {
          "theme": "dark",
          "tokens": 17,
          "text_total": 78,
          "text_pass": 78,
          "text_min": 4.96,
          "text_max": 16.55,
          "ui_total": 120,
          "ui_pass": 28,
          "ui_fail": 92
        },
        {
          "theme": "light",
          "tokens": 14,
          "text_total": 82,
          "text_pass": 82,
          "text_min": 4.79,
          "text_max": 17.87,
          "ui_total": 124,
          "ui_pass": 33,
          "ui_fail": 91
        },
        {
          "theme": "print",
          "tokens": 18,
          "text_total": 18,
          "text_pass": 18,
          "text_min": 4.79,
          "text_max": 18.88,
          "ui_total": 21,
          "ui_pass": 8,
          "ui_fail": 13
        }
      ],
      "sampled_dark_pairs": [
        {
          "selector": "body",
          "criterion": "text",
          "fg": "var(--fg)",
          "bg": "var(--bg)",
          "fg_hex": "#e9edf4",
          "bg_hex": "#0b0d12",
          "ratio": 16.55,
          "passes_aa": true,
          "detail": "Primary obsidian dark page body copy (AAA 7:1+)."
        },
        {
          "selector": ".btn",
          "criterion": "text",
          "fg": "var(--fg)",
          "bg": "var(--panel)",
          "fg_hex": "#e9edf4",
          "bg_hex": "#141922",
          "ratio": 15.01,
          "passes_aa": true,
          "detail": "Interactive button label over elevated panel surface."
        },
        {
          "selector": ".pf4-verify-meta code",
          "criterion": "text",
          "fg": "var(--fg)",
          "bg": "var(--panel2)",
          "fg_hex": "#e9edf4",
          "bg_hex": "#1a2029",
          "ratio": 13.94,
          "passes_aa": true,
          "detail": "Monospace verification chip text over panel2."
        },
        {
          "selector": ".recruiter-path",
          "criterion": "text",
          "fg": "var(--fg2)",
          "bg": "var(--panel)",
          "fg_hex": "#c2cbda",
          "bg_hex": "#141922",
          "ratio": 10.78,
          "passes_aa": true,
          "detail": "Secondary editorial copy over panel."
        },
        {
          "selector": ".audit90",
          "criterion": "ui",
          "fg": "4px solid var(--ok)",
          "bg": "var(--bg2)",
          "fg_hex": "#3ddc97",
          "bg_hex": "#0f1319",
          "ratio": 10.54,
          "passes_aa": true,
          "detail": "SC 1.4.11 passing emerald accent callout border."
        },
        {
          "selector": ".sm-pill",
          "criterion": "text",
          "fg": "var(--fg2)",
          "bg": "var(--panel2)",
          "fg_hex": "#c2cbda",
          "bg_hex": "#1a2029",
          "ratio": 10.02,
          "passes_aa": true,
          "detail": "Pill metadata label on panel2 surface."
        },
        {
          "selector": ".hm-skill-pill.active",
          "criterion": "text",
          "fg": "var(--fg)",
          "bg": "color-mix(16% --ok, --panel2)",
          "fg_hex": "#e9edf4",
          "bg_hex": "#203e3b",
          "ratio": 9.86,
          "passes_aa": true,
          "detail": "Opaque premultiplied color-mix() tint resolved cleanly."
        },
        {
          "selector": ".ht-pill.active",
          "criterion": "text",
          "fg": "#fff",
          "bg": "#1d4ed8",
          "fg_hex": "#ffffff",
          "bg_hex": "#1d4ed8",
          "ratio": 6.7,
          "passes_aa": true,
          "detail": "Active pill white text over royal blue backdrop."
        },
        {
          "selector": ".card .num",
          "criterion": "text",
          "fg": "var(--dim)",
          "bg": "var(--panel2)",
          "fg_hex": "#8c9ab0",
          "bg_hex": "#1a2029",
          "ratio": 5.74,
          "passes_aa": true,
          "detail": "Muted secondary counter over panel2 (passes AA 4.5:1)."
        },
        {
          "selector": ".sys-scale",
          "criterion": "text",
          "fg": "var(--accent)",
          "bg": "color-mix(10% --accent, --panel2)",
          "fg_hex": "#5b9dff",
          "bg_hex": "#202c3e",
          "ratio": 5.14,
          "passes_aa": true,
          "detail": "Accent scale text over 10% mixed panel2 surface."
        },
        {
          "selector": ".fc-num",
          "criterion": "text",
          "fg": "var(--accent)",
          "bg": "color-mix(12% --accent, --panel2)",
          "fg_hex": "#5b9dff",
          "bg_hex": "#222f43",
          "ratio": 4.96,
          "passes_aa": true,
          "detail": "Lowest dark text pair in style.css — still >= 4.5:1 AA floor."
        },
        {
          "selector": ".xref-card",
          "criterion": "ui",
          "fg": "1px solid var(--line2)",
          "bg": "var(--panel)",
          "fg_hex": "#2f3947",
          "bg_hex": "#141922",
          "ratio": 1.51,
          "passes_aa": false,
          "detail": "Decorative 1px hairline border below SC 1.4.11 3.0:1 (--advisory-ui exempt)."
        },
        {
          "selector": ".ht-canvas-wrap",
          "criterion": "ui",
          "fg": "1px solid var(--line)",
          "bg": "var(--bg2)",
          "fg_hex": "#242c38",
          "bg_hex": "#0f1319",
          "ratio": 1.32,
          "passes_aa": false,
          "detail": "Subtle canvas frame hairline below SC 1.4.11 3.0:1."
        },
        {
          "selector": ".pm-prov-drawer",
          "criterion": "ui",
          "fg": "1px solid var(--line)",
          "bg": "var(--panel2)",
          "fg_hex": "#242c38",
          "bg_hex": "#1a2029",
          "ratio": 1.16,
          "passes_aa": false,
          "detail": "Drawer hairline border below SC 1.4.11 3.0:1."
        }
      ]
    }
  }
};
