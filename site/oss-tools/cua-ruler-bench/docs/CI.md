# cua-ruler-bench in CI — usage guide

Grounded in the package as it runs on this fleet (2026-12-23, wave 578):
every command block below was executed, and every output quoted verbatim.
Zero external dependencies, zero network at run time, deterministic reports —
which is exactly what makes this package easy to gate.

## 1. The exit-code contract

From the README (lines 49–50), confirmed by run:

| rc | meaning | CI action |
|---|---|---|
| 0 | pass | green |
| 1 | warn | visible, non-failing |
| 2 | block | fail the step |
| 64 | usage/data error | fix the session JSON, not the thresholds |

## 2. Verify locally first

```bash
cd l3-portfolio/oss-tools/cua-ruler-bench
pip install .                                  # stdlib only; installs `cua-ruler-bench`
cua-ruler-bench --version                      # → 0.1.0
python3 -m pytest tests/ -q                    # → 51 passed in 0.06s
cua-ruler-bench --fixture --out report.html --json-out summary.json
```

The fixture run, verbatim (rc = 2):

```text
BLOCK: checkout-page-demo | 8/12 hits (66.67%) | som 66.67% (4/6) ruler 66.67% (4/6) | tolerance 10px
```

Artifacts: `report.html` 9,920 bytes (zero-CDN, Set-of-Marks overlay +
click-miss heatmap), `summary.json` 3,613 bytes. Both deterministic — no
clock, no randomness — so byte-diffing across commits is safe.

CLI surface (from `--help`): positional `session` (path, or `-` for stdin),
`--fixture`, `--out`, `--json-out`, `--tolerance` (hit tolerance px, default
10), `--pass-threshold` (default 90.0), `--warn-threshold` (default 70.0),
`--version`.

## 3. Paste-ready GitHub Actions workflow

```yaml
name: cua-ruler-bench
on:
  pull_request:
  push: { branches: [main] }
jobs:
  bench:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }        # package requires >=3.9
      - run: pip install .
      - name: Suite
        run: python -m pytest tests/ -q         # exit 5 = no tests collected → path wrong
      - name: Grounding gate
        run: cua-ruler-bench session.json --out report.html --json-out summary.json
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: crb-report, path: "report.html" }
```

House notes (same conventions as the fleet's mcp-firewall-scan CI guide):
pin actions by SHA when the workflow goes public (upstream note SPARK-56260);
`pytest` exit 5 means "no tests collected" — treat it as a broken path, not a
pass; `if: always()` keeps the report on red runs, which is when you need it.

## 4. Drift watch (no extra tooling)

Commit `summary.json` and diff it per PR:

```bash
git diff HEAD~1 -- summary.json | grep -E "hit_rate|som|ruler|miss"
```

A falling hit rate or a shrinking mean miss margin means the agent's grounding
is degrading before the eval suites notice. Thresholds are flags
(`--pass-threshold` / `--warn-threshold`), so recalibration is a one-line
workflow change — no code edit.

## 5. Related docs

- `TUTORIAL.md` (repo root) — full walkthrough: session format, the margin
  law, tuning, the report, the Python API, exit-64 catalog.
- `docs/H3-PROMO-STORYBOARD.md` — the SFW promo clip concept.
- Sister guide: `../mcp-firewall-scan/docs/CI_INTEGRATION.md` (same house
  Actions conventions, different package).

Wave 578 deliverable. 0 external PRs/posts; $0.00; no push.
