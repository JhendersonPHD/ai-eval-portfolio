# Local Verify — ai-eval-portfolio

Concise, offline verification for the portfolio site. No server, no
network, no installs beyond Python 3.12 + pytest. Run from the repo
root (`l3-portfolio/ai-eval-portfolio/`) unless a command says
otherwise.

## 1. Test suite (the gate)

```bash
python3 -m pytest tests/ -q
```

Targeted waves (fast, <2 s):

```bash
python3 -m pytest tests/test_jsonld_schema_keys_w452.py tests/test_audit_html_css_tokens_w453.py -q
```

## 2. Site-wide checkers (verified 2026-12-31)

Exit codes are checker-specific — read the summary line, not just
`$?`. `0` = clean, `1`/`2` = findings (or a usage error; `--help`
first for a new checker).

```bash
# JSON-LD required keys: every ld+json block parses, has @context,
# and typed nodes carry per-type required keys. Site-wide: 147 pages.
python3 tools/check_jsonld_schema_keys.py --root site

# Internal #fragment hrefs resolve to a real id/<a name> target.
python3 tools/check_anchor_fragments.py --root site

# Heading-hierarchy skip-level audit (per file).
python3 tools/check_heading_hierarchy.py site/index.html

# Defined vs referenced CSS custom properties (inline <style> +
# style= plus linked local stylesheets). Exit 1 = real dead tokens.
python3 tools/audit_html_css_tokens.py --root site
```

## 3. Before committing (from `<workspace-root>`)

```bash
python3 ops/auth/precommit_secret_gate.py --files <changed files>
git commit --only <owned files> -m "Wave NNN: ..."
```

Never `git add -A`, never `git push` from a wave session.

## 4. Rules

- A command that was not run has not happened. Paste the summary
  line in the wave report.
- If a checker flags a page you did not touch, it is pre-existing
  debt — note it, do not fix it in the same wave.
- New checkers go in `tools/`, tests in `tests/` named
  `test_<feature>_w<wave>.py`, and the command lands here.
