# cls-dimension-lint audit

schema: l3-portfolio/cls-dimension-lint/v1

files_scanned: 1
elements_total: 10
L1 img_missing_dimensions: 2
L2 video_missing_dimensions: 1
L3 iframe_missing_dimensions: 1
L4 nonpositive_dimension: 4
A1 style_dimension_override (advisory): 1

## tools/cls_dimension_lint_example.html

elements: 10 | findings: 8

### Elements

- line 6: <img> width=1280 height=720 style_dims=false
- line 7: <img> width=- height=- style_dims=false
- line 8: <img> width=640 height=- style_dims=false
- line 9: <video> width=1280 height=720 style_dims=false
- line 10: <video> width=- height=- style_dims=false
- line 11: <iframe> width=560 height=315 style_dims=false
- line 12: <iframe> width=- height=- style_dims=false
- line 13: <img> width=0 height=0 style_dims=false
- line 14: <img> width=100% height=auto style_dims=false
- line 15: <img> width=1280 height=720 style_dims=true

### Findings

- line 7: L1 img_missing_dimensions — <img> without width: no reserved layout space (CLS shift on load)
- line 8: L1 img_missing_dimensions — <img> without height: no reserved layout space (CLS shift on load)
- line 10: L2 video_missing_dimensions — <video> without width: no reserved layout space (CLS shift on load)
- line 12: L3 iframe_missing_dimensions — <iframe> without width: no reserved layout space (CLS shift on load)
- line 13: L4 nonpositive_dimension — <img width="0"> is not a positive integer
- line 13: L4 nonpositive_dimension — <img height="0"> is not a positive integer
- line 14: L4 nonpositive_dimension — <img width="100%"> is not a positive integer
- line 14: L4 nonpositive_dimension — <img height="auto"> is not a positive integer

### Advisories

- line 15: A1 style_dimension_override — dimension attributes + inline style width/height override: verify aspect-ratio parity

