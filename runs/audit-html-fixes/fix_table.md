# HTML fix table — ops/qa/example_site

Scanned **2** page(s). Findings: **4** (P1 missing_dir_index ×1, P1 missing_href ×1, P2 duplicate_id ×1, P3 img_alt_missing ×1)

| Pri | Page | Line | Kind | Target | Detail | Fix |
|---|---|---|---|---|---|---|
| P1 | index.html | 8 | missing_href | missing.html | href "missing.html" resolves to missing file missing.html | create the target file or repoint the href |
| P1 | index.html | 9 | missing_dir_index | sub/index.html | href "sub/" resolves to a directory with no index.html | add the directory's index.html or repoint the href |
| P2 | index.html | 11 | duplicate_id | #top | id "top" already defined at line 5 | rename or remove the duplicate id (first definition wins) |
| P3 | index.html | 12 | img_alt_missing | line 12 | <img> has no alt attribute | add alt="" if decorative, else descriptive alt text |
