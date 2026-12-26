# W203 — @font-face <-> font-file parity audit

schema: `l3-portfolio/font-face-parity/v1`  rc: **0**  errors: 0  advisories: 0

| census | value |
|---|---|
| css_files_scanned | 78 |
| html_files_scanned | 141 |
| font_faces_total | 0 |
| styles_with_faces | 0 |
| families | 0 |
| faces_local_src | 0 |
| faces_local_src_missing | 0 |
| faces_local_only_src | 0 |
| faces_no_src | 0 |
| faces_external_src | 0 |
| faces_data_src | 0 |
| out_of_root_abs_urls | 0 |
| faces_with_unicode_range | 0 |
| faces_with_format_hint | 0 |
| preload_tags_total | 0 |
| preload_font_tags | 0 |
| preload_orphans_w266_f1 | 0 |
| external_src_faces_w_third_party | 0 |

## law counts

| law | count |
|---|---|
| E1 | 0 |
| E2 | 0 |
| F1 | 0 |
| F2 | 0 |
| A1 | 0 |
| A2 | 0 |

No findings.


Laws: E1 url_missing(error) E2 family_format_mismatch(error) F1 external_source(shadow third-party) F2 preload_without_face(shadow W266) A1 unicode_range_overlap A2 family_descriptor_mismatch.

