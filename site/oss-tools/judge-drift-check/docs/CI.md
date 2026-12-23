# judge-drift-check in CI — usage guide

Grounded in the package as it runs on this fleet (2026-12-23, wave 578):
every command below was executed, every output quoted verbatim. Zero
dependencies, deterministic, zero-CDN reports — the test suite itself asserts
the no-`<link>`/no-remote-`src` rule, so the artifact is safe offline.

## 1. The exit-code contract

From the README (line 48), confirmed by run:

| rc | meaning | CI action |
|---|---|---|
| 0 | pass | green |
| 1 | warn | visible, non-failing |
| 2 | block | fail the step |
| 64 | usage/schema error | fix the judgments JSON |

## 2. Verify locally first

```bash
cd l3-portfolio/oss-tools/judge-drift-check
pip install .                       # zero runtime deps; installs `judge-drift-check`
judge-drift-check --version         # → judge_drift_check 0.1.0
python3 -m pytest tests/ -q         # → 36 passed in 0.08s
judge-drift-check --fixture --out report.html --json-out summary.json
```

The fixture run, verbatim (rc = 2):

```text
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha -0.159 unreliable, verbosity signals 1 | score 94 | report report.html
```

**Read `score` correctly:** it is a severity tally, not a 0–100 quality —
`score = 40·blocks + 10·warns + flip_count` (metrics.py). The demo fixture
shows score 94 *next to* BLOCK because it stacks two block signals plus one
warn plus 4 flips. A high score with BLOCK is normal, not a bug.

The bundled fixture (`fixtures/judgments.json`): 6 items, 3 raters, 4
position-swap flips, negative Krippendorff alpha — deliberately a failing
panel so CI demos show the red path.

Usage-error shape (verbatim, rc = 64):

```text
judge-drift-check: error: [Errno 2] No such file or directory: '/nonexistent.json'
```

CLI surface (from `--help`): positional `source` (judgments JSON path, or
`-` for stdin), `--fixture`, `--out`, `--json-out`, `--version`. No threshold
flags — the decision comes from the metric laws (flip-rate block threshold,
alpha bands, verbosity signals), so CI gates it without tuning knobs.

## 3. Paste-ready GitHub Actions workflow

```yaml
name: judge-drift-check
on:
  pull_request:
  push: { branches: [main] }
jobs:
  drift:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }        # package requires >=3.9
      - run: pip install .
      - name: Suite
        run: python -m pytest tests/ -q         # exit 5 = no tests collected → path wrong
      - name: Judge drift gate
        run: judge-drift-check judgments.json --out report.html --json-out summary.json
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: jdc-report, path: "report.html" }
```

House notes (same conventions as mcp-firewall-scan / cua-ruler-bench CI
guides): pin actions by SHA when public (SPARK-56260); `if: always()` keeps
the report on red runs. Input schema is `judge-drift-check/judgments-1` —
every judgment names its **canonical** responses, so swap comparison is a
plain equality check.

## 4. Drift watch

Commit `summary.json` and diff it per PR:

```bash
git diff HEAD~1 -- summary.json | grep -E "flip_rate|alpha|verbosity|score"
```

Rising flip rate or alpha sliding toward/below zero means your judge panel is
opinionating about presentation order, not content — the exact failure this
package exists to catch.

## 5. Related docs

- `docs/H3_CLIP_STORYBOARD.md` — the SFW courtroom scale-swap clip concept.
- Sister guides: `../cua-ruler-bench/docs/CI.md`,
  `../mcp-firewall-scan/docs/CI_INTEGRATION.md` (house Actions conventions).

Wave 578 deliverable. 0 external PRs/posts; $0.00; no push.
