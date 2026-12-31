# Draft GitHub Release Notes — `mcp-firewall-scan` `v0.1.0`

> **Release status:** Draft staged locally (`0` git pushes, `0` public PyPI uploads). Ready for owner publish to `github.com/JhendersonPHD/mcp-firewall-scan`.

## Highlights

- **Zero-dependency MCP `tools/list` security scanner** (Python `>=3.9`, stdlib only, MIT licensed).
- **Three deterministic static detector families:**
  - **Hidden prompt injection** (`INJ-001` imperative instruction detection, `INJ-002` invisible/bidi Unicode control smuggling).
  - **Tool shadowing** (`SHD-001..004` canonical-name collisions, normalized collisions, prose deferral, near-duplicate names).
  - **Capability hygiene & rug-pull drift** (`CAP-001..004` schema/description budget hygiene; `RUG-001..009` two-snapshot `--before`/`--after` approval diff).
- **Offline zero-CDN interactive HTML report (`--out`) + JSON summary (`--json-out`):** severity cards, filter chips, full-text search, and per-tool pass/block trace with zero remote assets.
- **CI exit code contract:** `0` = pass, `1` = warn (medium findings), `2` = block (critical/high findings), `64` = usage error.

## Install

```bash
# Local checkout (available now)
pip install .                          # or: pip install -e .

# PyPI (after owner publishes v0.1.0)
pip install mcp-firewall-scan          # or: uv tool install mcp-firewall-scan
```

## Verified Command Receipts

```text
$ mcp-firewall-scan --fixture --out report.html
BLOCK: 8 tools scanned, 1 critical, 4 high, 5 medium | risk score 155 | report report.html
# exit code: 2

$ mcp-firewall-scan tools_after.json --before tools.json --after tools_after.json --out drift.html
BLOCK: 8 tools scanned, 2 critical, 6 high, 7 medium, 1 low, 2 info | risk score 251 | report drift.html
# exit code: 2

$ python3 -m pytest -q tests/
23 passed in 0.03s
```

## Owner Pre-Publish Checklist

- [ ] Create public GitHub repository `JhendersonPHD/mcp-firewall-scan` and push `v0.1.0` tag.
- [ ] Configure PyPI Trusted Publishing (OIDC) and verify `pip install mcp-firewall-scan` in a clean venv.
- [ ] Review `docs/H3_CLIP_STORYBOARD.md` (simplify internal SFW policy shorthand to public-facing copy if publishing `docs/`).
