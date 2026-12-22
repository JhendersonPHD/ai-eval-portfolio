# CLI flag parity — `demo-cli`

8 help flag(s); 5 readme flag(s); 11 finding(s).

Summary: help_duplicate_flag x1, readme_duplicate_flag x1, readme_flag_no_description x2, stale_flag x2, undocumented_flag x5

| Pri | Flag | Kind | Side | Found | Fix |
|-----|------|------|------|-------|-----|

| P1 | --file | undocumented_flag | help | -f, --file FILE | document --file in the README usage table |
| P1 | --help | undocumented_flag | help | -h, --help     show this help message and exit | document --help in the README usage table |
| P1 | --legacy | stale_flag | readme | \| --legacy \| removed flag \| | remove --legacy from the README usage table (absent from --help) |
| P1 | --no-desc | stale_flag | readme | \| --no-desc \| | remove --no-desc from the README usage table (absent from --help) |
| P1 | --verbose | undocumented_flag | help | usage: demo-cli [-h] [-f FILE] [--root DIR] [--json] [--out FILE] [--verbose] | document --verbose in the README usage table |
| P1 | -f | undocumented_flag | help | usage: demo-cli [-h] [-f FILE] [--root DIR] [--json] [--out FILE] [--verbose] | document -f in the README usage table |
| P1 | -h | undocumented_flag | help | usage: demo-cli [-h] [-f FILE] [--root DIR] [--json] [--out FILE] [--verbose] | document -h in the README usage table |
| P2 | --json | readme_duplicate_flag | readme | 2 occurrences | document --json in exactly one README row |
| P2 | --root | help_duplicate_flag | help | 2 occurrences | list --root once on the help line |
| P3 | --no-desc | readme_flag_no_description | readme | row flags: --no-desc | add a description cell to the row |
| P3 | --out | readme_flag_no_description | readme | row flags: --out | add a description cell to the row |
