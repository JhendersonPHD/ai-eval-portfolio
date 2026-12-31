# Contributing

**Author:** Jonathon Henderson, PhD — AI Evaluation & Agentic Reliability Engineering
**Status:** Concise contributor notes. Everything here runs offline with
stdlib Python — no API keys, no network, no build step.

## Scope

Contributions land in three places:

- **Gate CLIs** — `site/oss-tools/*_gate.py`: stdlib-only Python tools with
  `--demo` (pinned example) and `--json` (strict JSON, `allow_nan=False`,
  exit `0` pass / `1` fail / `2` usage error).
- **Interactive labs** — `site/*.html` + `site/*.js` + `site/*.css`:
  static pages with fixtures embedded inline in JS. No runtime fetch, no
  external CDN, no framework.
- **Docs** — `docs/*.md`: one page per topic, single `h1`, `h1` → `h2`
  outline only, every number traceable to a file or a test.

## Licenses

- Repository and `site/oss-tools/`: **MIT** (`LICENSE`,
  `site/oss-tools/LICENSE`).
- Upstream staging in `oss-contrib-staging/mlflow-20827/`: **Apache-2.0**,
  matching mlflow/mlflow #20827.
- New files inherit the license of the directory they live in. State the
  license in the file header when it differs from the directory default.

## Rules

1. **Deterministic.** Same input → same output, same exit code, every run.
   No timestamps, no randomness without a fixed seed.
2. **Zero-leak.** Gate output contains counts and numbers only — never raw
   samples, names, or secrets.
3. **Tests pin every claim.** A public number without a test is not
   published. Add a feature-named test in `tests/` that fails before the
   change and passes after it.
4. **Offline only.** No `fetch`, no `import()`, no remote `script`/`link`/
   `img`. `file://` must work.
5. **Register new pages** in `site/sitemap.xml` with a valid ISO-8601
   `lastmod` (`YYYY-MM-DD`); `tests/test_sitemap_lastmod_w446.py` checks
6. **Clean copy.** No engagement, contract, or internal-ops terms in public
   pages and docs. Strict lane air-gap: no internal hostnames or LAN IPs.

## Develop

```bash
git clone <repo> && cd <repo>
python3 -m pytest -q
python3 site/oss-tools/wilson_ci_gate.py --demo --json
```

Run the focused test file for your change first, then the full suite.
Keep changes small and single-purpose; one concern per commit.

## Pull requests

- Title: `Wave NNN: <what changed>` or `<area>: <what changed>`.
- Body: what changed, how it was verified (paste the test command and
  result), and any metric that moved.
- Checklist: tests pass, no new network refs, sitemap updated if a page
  was added, docs updated if a claim changed.
