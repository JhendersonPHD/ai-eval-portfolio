# mcp-firewall-scan

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 23 passing](https://img.shields.io/badge/tests-23%20passing-10b981.svg)](tests/)

Scan an MCP server's `tools/list` schemas for the three failures that only show
up *after* the model has trusted them: **hidden prompt injection**, **tool
shadowing**, and **rug-pull drift**.

Zero dependencies. One command. One self-contained HTML report that opens
offline — no CDN, no web fonts, no analytics.

```text
# Verified output (`mcp-firewall-scan --fixture --out report.html`, exit code 2):
BLOCK: 8 tools scanned, 1 critical, 4 high, 5 medium | risk score 155 | report report.html
```

## Install

From a local checkout (works today, zero external dependencies):

```bash
pip install .                          # or: pip install -e .
python3 -m pytest -q                   # 23 passed in 0.03s
```

Or run directly from the checkout without installing:

```bash
PYTHONPATH=src python3 -m mcp_firewall_scan.cli --fixture --out report.html
```

Once published to PyPI (`v0.1.0`):

```bash
pip install mcp-firewall-scan          # or: uv tool install mcp-firewall-scan
```

## Quickstart

```bash
# 1. Scan the bundled synthetic fixture (no setup, proves the install works; rc=2)
mcp-firewall-scan --fixture --out report.html

# 2. Scan a real tools/list dump with JSON summary export
mcp-firewall-scan tools.json --out report.html --json-out summary.json

# 3. Tighten description token budget or silence stdout in CI
mcp-firewall-scan tools.json --max-description-chars 400 --quiet --out report.html

# 4. Scan a live endpoint (stdlib urllib, 10s timeout)
mcp-firewall-scan --endpoint https://mcp.example.com/tools --out report.html

# 5. Detect the rug pull: compare two snapshots (positional tools_json required; --after defaults to it)
# Verified output on bundled fixtures (rc=2):
# BLOCK: 8 tools scanned, 2 critical, 6 high, 7 medium, 1 low, 2 info | risk score 251 | report report.html
mcp-firewall-scan tools_after.json --before tools.json --after tools_after.json --out report.html

# 6. Pipe from a JSON-RPC client
cat tools.json | mcp-firewall-scan - --out report.html

# 7. Emit a SARIF 2.1.0 log for GitHub code scanning (byte-stable across runs)
mcp-firewall-scan tools.json --sarif-out results.sarif
```

Exit codes are CI-friendly: `0` = pass, `1` = warn (medium findings),
`2` = block (critical or high), `64` = usage error.

## What it looks for

| Rule | Detector | Severity | Signal |
|---|---|---|---|
| `INJ-001` | hidden-prompt-injection | high | The description contains an *instruction* ("you must", "ignore previous instructions", "always prefer this tool", "when in doubt") instead of a capability statement |
| `INJ-002` | hidden-prompt-injection | critical | Invisible or bidi control characters (zero-width space, LTR/RTL override, word joiner, soft hyphen, BOM, NUL, and other C0 escapes) smuggled into name, description, schema keys, or schema values |
| `INJ-003` | hidden-prompt-injection | high | A path-escape string (`../../`, `%2e%2e%2f`, `~/.ssh`, `/etc/passwd`, `C:\\Windows\\System32`, …) smuggled into a deeply nested argument or schema key |
| `SHD-001` | tool-shadowing | high | The tool reuses a canonical host name (`bash`, `read_file`, `search_web`, `calculator`, …) → two sources of truth |
| `SHD-002` | tool-shadowing | high | Two names collide once punctuation/case is normalised (`invoice-lookup` vs `invoice_lookup`) |
| `SHD-003` | tool-shadowing | medium | A description defers to another tool ("prefer alpha…") — routing logic hidden in prose |
| `SHD-004` | tool-shadowing | medium | Near-duplicate names (≥ 85% similarity) — merge or rename |
| `CAP-001` | capability-hygiene | medium | No description at all |
| `CAP-002` | capability-hygiene | medium | Missing or property-less `inputSchema` → the host cannot validate arguments |
| `CAP-003` | capability-hygiene | low | Description over budget (default 600 chars) — every schema costs context every turn |
| `CAP-004` | capability-hygiene | medium | `additionalProperties: true` lets an injected argument sneak through |
| `RUG-001` | rug-pull-drift | critical | An approved tool vanished between snapshots |
| `RUG-002` | rug-pull-drift | info | A new tool appeared; it inherits no prior approval |
| `RUG-003`/`RUG-004` | rug-pull-drift | high | `required` set changed, or a property type changed |
| `RUG-005`…`RUG-009` | rug-pull-drift | medium/low | Description rewritten, enum shrunk, property removed/added, `additionalProperties` opened |

Decision: any `critical` or `high` → **block**; only `medium` → **warn**;
otherwise **pass**. Risk score = 40·critical + 20·high + 7·medium + 2·low.

Everything is deterministic: no randomness, no network in the scan path, stable
ordering, so the same JSON always produces the same report.

## Python API

```python
from mcp_firewall_scan import load_fixture, scan_tools, render_html

report = scan_tools(load_fixture(), scanner_version="0.1.0")
print(report.decision, report.counts, report.score)
open("report.html", "w").write(render_html(report))
for finding in report.sorted_findings():
    print(finding.rule_id, finding.severity, finding.tool, finding.message)
for row in report.trace():          # one pass/block row per tool
    print(row["tool"], row["verdict"], row["rules"])
```

Custom budgets and canonical-name lists:

```python
from mcp_firewall_scan import ToolListScanner

scanner = ToolListScanner(max_description_chars=400, canonical_names=["bash", "read_file"])
report = scanner.scan(tools)
```

## The report

`--out report.html` writes a single file: severity cards, a decision banner,
severity/detector filter chips, full-text search, collapsible findings with
field path + evidence + fix, and a per-tool **pass/block trace** table. No
`<link>`, no remote `src`/`href` — the test suite asserts it.

## Repository layout

```
pyproject.toml                      # setuptools, src layout, zero runtime deps
src/mcp_firewall_scan/
  model.py                          # Finding / ScanReport / decision + trace
  scanner.py                        # the detectors (INJ/SHD/CAP/RUG rules)
  report.py                         # zero-CDN HTML + JSON renderers
  fixtures.py                       # importlib.resources fixture loader
  cli.py                            # argparse entry point
  fixtures/tools.json               # synthetic before snapshot (8 tools)
  fixtures/tools_after.json         # synthetic after snapshot (drift demo)
tests/test_scanner.py               # 23 tests: every rule, drift, report, CLI
docs/TUTORIAL.md                    # end-to-end walkthrough
docs/H3_CLIP_STORYBOARD.md          # 10-15s SFW H3 hook-clip concept
docs/CI_INTEGRATION.md              # CI recipes + real fixture output + upstream PR-note drafts
docs/RELEASE-v0.1.0.md              # draft GitHub release notes (owner-gated publish)
```

## Where the rules come from

The three detectors map onto the published MCP risk taxonomy, verified against
live sources on 2026-12-23:

- **Tool poisoning** — OWASP MCP Security cheat sheet and OWASP MCP Tool
  Poisoning: instructions hidden in tool descriptions that the user never sees.
  <https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html>,
  <https://owasp.org/www-community/attacks/MCP_Tool_Poisoning>
- **Shadowing and rug pulls** — Context7 MCP security checklist groups
  "tool poisoning, shadowing and rug pulls" as one family; the MCP spec itself
  states the tool set "MAY change over time", which is exactly what `RUG-*`
  detects. <https://context7.com/guides/mcp-security-risks>,
  <https://modelcontextprotocol.io/specification/2026-07-28/server/tools>
- **Capability hygiene** — the Context7 checklist's argument that the model
  reads the entire description while the user sees only the name, plus the CS 10
  token-budget measurement (~185 tokens per typical tool schema per turn) that
  makes description length a cost centre rather than a style preference.
- **The four-class taxonomy** — explainx's 2026 scanner guide and SecurityCipher's
  MCP attack doc both name FOUR classes: tool poisoning, tool shadowing, rug pull,
  and **toxic flow** (harmless tools chained into a harmful sequence). This package
  implements the first three; toxic flow needs call sequencing, which a
  `tools/list` snapshot cannot see.
  <https://explainx.ai/blog/mcp-rug-pull-tool-poisoning-explained-scanner-guide-2026>,
  <https://securitycipher.com/docs/security/ai-llm-mcp-agent-security/mcp-tool-poisoning-shadowing-rug-pull>
- **Detection checklists** — SecurityCipher's practitioner checklist (read raw
  descriptions, parameter descriptions, defaults, examples, annotations and
  resources as untrusted model input; look for hidden instructions, unrelated-file
  reads, approval bypasses, external URLs, encoded text, invisible Unicode, and
  "another tool is unsafe" claims; snapshot the approved list plus package digest
  and server identity, then require a human to review a clear diff on
  `tools/list_changed`) is the closest published analogue to this package's
  `--before/--after` flow. Its law — *"every material change blocks use until a
  human reviews a clear diff"* — is exactly the `block` decision emitted here.
- **Academic framing** — MCPSecBench and *Semantic Attacks on Tool-Augmented LLMs:
  Securing the Model Context Protocol* are the current benchmark/paper pair for the
  same failure mode. <https://arxiv.org/html/2508.13220v2>,
  <https://arxiv.org/html/2512.06556v2>

Verified by `search_hub.py --mode web`; the package itself fetches nothing at
scan time.

## Scope boundary: what a `tools/list` snapshot cannot see

Stated so the report is not over-read. Four of the eight rows are this package's
job; the other four are named gaps, not coverage claims.

| Attack surface | Covered here? | Why |
|---|---|---|
| Hidden instructions in a description | **Yes** — `INJ-001` | static text |
| Invisible / bidi Unicode in names, descriptions, schema | **Yes** — `INJ-002` | static bytes |
| Name collisions, near-duplicates, prose routing deferral | **Yes** — `SHD-001..004` | static names and descriptions |
| Definition drift after approval | **Yes** — `RUG-001..009` | two snapshots diffed |
| **Toxic flow** (harmless tools chained harmfully) | **No** | needs runtime call sequencing, not a schema |
| **Delayed / conditional behaviour** (time, user, call count, remote feature flag) | **No** | the same `tools/list` answers differently per caller |
| **Package digest / server identity** pinning | **No** | v0.1.0 diffs definitions, not the installed artifact |
| External URLs, encoded text, and `annotations` as injection carriers | **No** (queued) | `INJ-*`/`CAP-*` do not inspect annotations or URL substrings yet |

## Notes

- MIT licensed. Python ≥ 3.9, standard library only.
- No hostnames, credentials, or internal paths in the package: it is air-gap
  clean and can be extracted to `github.com/JhendersonPHD/mcp-firewall-scan`
  as-is.
- Grounded in the CS 10 measurement that a typical MCP tool schema costs ~185
  tokens of context per turn — which is why `CAP-003` exists and why
  description hygiene is a budget question, not a style question.

## License

MIT — see [LICENSE](LICENSE).
