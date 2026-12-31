# Architecture Decisions — Summary

Four decisions shape this portfolio. Each is stated with its context,
the decision, and the consequence — including the cost. Evidence is
in-repo; nothing here is aspirational. Recorded 2026-12-31.

## ADR-1: Static HTML site, no build step

- **Context:** The showcase must be reviewable by anyone, anywhere,
  including offline and on a phone. A framework build would add a
  toolchain, a lockfile, and a failure mode between edit and publish.
- **Decision:** Plain static HTML/CSS/JS, served as-is (GitHub Pages,
  `site/CNAME` → `jonathonhendersonphd.com`, `.nojekyll`). No bundler,
  no framework, no CDN references in `site/index.html` (verified:
  0 matches for `cdn` / `googleapis` / `unpkg` / `jsdelivr`).
- **Consequence:** Any edit is verifiable by opening the file; hosting
  is free and survives tool churn. Cost: shared components are
  copy-paste, not imports — drift is caught by tests
  (e.g. `test_benchmark_card_lab.py` caught a 7,341 vs 7,105 count
  drift between card JSON and lab JS).

## ADR-2: Zero runtime dependencies (stdlib Python)

- **Context:** Eval tools should run on any machine with Python, no
  `pip install`, no version pins to rot. The 18 gate CLIs are the
  clearest case: one file, one statistic, exit 0/1/2.
- **Decision:** Tools are pure stdlib Python. Measured 2026-12-31:
  `tools/*.py` imports are stdlib throughout except one audit tool
  using Playwright (`mobile_viewport_overflow_audit.py`).
- **Consequence:** `python3 tools/llm_serving_roofline.py --help`
  works anywhere; demos run offline with no credentials. Cost: no
  tokenizer (bounds are in characters/words, not tokens) and no
  numpy — statistics are hand-rolled and tested instead.

## ADR-3: Deterministic replays over live runs

- **Context:** A number that cannot be re-produced is a claim, not a
  measurement. Live fleet runs drift with clocks, thermals, and
  model versions.
- **Decision:** Every headline metric has an offline, deterministic
  receipt: anonymized fixtures replay byte-for-byte, CLI outputs are
  asserted identical across runs, and `run_all_benchmarks.py`
  reproduces its summary. Latency reporting discards warm-up runs and
  reports p50/p95, not single samples.
- **Consequence:** Anyone can verify 8/8 forensics cases or the
  roofline knee in seconds. Cost: fixtures are synthetic — they prove
  mechanics, not production incident rates (see
  `docs/threats-to-validity.md`).

## ADR-4: Air-gapped evals (L2/L3 separation)

- **Context:** separate private creative lanes and public engineering portfolio content
  must not leak into each other; evals should run with no network and
  no secrets, so results do not depend on a vendor's API day.
- **Decision:** Strict lane air-gap: no internal hostnames or LAN IPs
  in public pages (`docs/CONTRIBUTING.md`); `precommit_secret_gate.py`
  enforces zero secrets / LAN IPs on every commit; evals run offline
  with `HTTP_PROXY` unset and default-deny egress
  (`docs/onsite-enterprise-ai-eval-practice.md`).
- **Consequence:** The portfolio is portable and private by default;
  a hiring team needs no access to the fleet. Cost: no live API
  comparisons in the showcase — external models are cited, not
  re-measured here.

## Reversibility

All four are cheap to revisit: a build step can be added later
without changing content; dependencies can be introduced per-tool
without touching others; live runs can be added alongside fixtures;
the air-gap is a gate, not a structure. None is load-bearing for the
others — that independence is deliberate.
