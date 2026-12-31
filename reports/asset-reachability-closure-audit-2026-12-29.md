# Wave 481 — static-asset reachability closure audit (Ci Asset Orphan)

Tool: `scripts/asset_reachability_closure_cli.py` · schema `l3-portfolio/asset-reachability-closure/v1`
Run: `--repo . --json-out …json` (defaults: roots `site,media`, code-roots `site`, derelict `archive`) · rc 1
Machine-readable twin: `reports/asset-reachability-closure-audit-2026-12-29.json`

## What this axis adds (vs prior waves)

W260 `portfolio_asset_orphan_cli` matches asset **basename tokens** anywhere in
text; W131 checks media **path strings** against page refs; W265 cache-busts.
None walk the **transitive closure**: entry HTML → child CSS/JS → their `@import`,
`url()`, string-literal refs. This CLI does, and separates four laws:

|law|meaning|severity|
|---|---|---|
|A1|asset in a census root, zero inbound edges from any reached page/CSS/JS|finding (rc 1)|
|A2|asset reachable only from an unreached island (dies when island dies)|advisory|
|A3|asset under a `--derelict` dir (default `archive`)|finding|
|C1|CSS/JS under `--code-root` with no inbound edge from any reached page|finding|
|C2|island already under a derelict dir|advisory|

## Census (live repo, read-only)

147 entry pages · 226 assets · **210 reached (92.9%)** · 239 CSS/JS scanned · **0 islands**
· A1=15, A3=1, reclaim **30.6 MiB** · A2=C1=C2=0.

Zero C1 is itself a result: every stylesheet/script under `site/` is linked
from at least one reached page — the site has no orphaned code, only orphaned
data/media. The two bugs this wave fixed before shipping:

1. **`content=` extraction** — og:image tags use `content="https://host/media/…"`;
   without parsing it, 51 live `site/media/social/og/*.webp` files were
   manufactured as A1 orphans (66 → 15 after the fix).
2. **prose-token guard** — `<meta name="description" content="…298 words…">`
   was stat()-ed as a path → `ENAMETOOLONG` crash on the live corpus. Refs
   with whitespace or >2048 chars are now dropped (HTML refs never legally
   contain a raw space).

## Findings (15 A1 + 1 A3)

**`media/` staging copies, 22.3 MiB — nothing in `site/` is missing.**
`site/index.html` serves `media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4` and
`media/dewey-highlight-reel-20261129.mp4` (deployed from `site/media/`, which
has both). The top-level `media/` copies plus `poster.jpg`/`preview.mp4`
(11.0 MiB preview never referenced anywhere) are working-staging leftovers:
`media/archive/…orig.mp4` (9.3 MiB) is the A3. Owner delete decision — not
agent-actionable (deletes are owner-gated).

**`site/*.json` data orphans (real, keep-with-note):** `cua-dpr-sticky-explorer-data.json`
(54 KiB) and `ztb-flame-data.json` (9 KiB) exist next to live `-data.js`
siblings the pages actually `<script src>`; the `.json` twins are only named
in prose `<code>` blocks. Either the `.js` files embed a copy (then the
`.json` can be dropped at the owner's call) or they fetch it at runtime under
a name the static scan can't see — flagged, not auto-deleted.

**`site/oss-tools/**/fixtures/*.json` + `runs/build-wheels-smoke/report.json`
(9 files, 34 KiB):** wheel-build payloads inside the published oss-tools
tree. They ship to GitHub Pages so the demo pages can show "here is the
fixture this tool consumes" — unreachable by design (the demos read inline
data). Cheap to leave; a follow-up could prune them from the publish step.

## Verification

- `tests/test_wave481_asset_reachability_closure_cli.py` — 6/6 passed
  (A1/A2/A3+C1/C2 separation; four reference forms incl. og:image host path
  and `/abs` root mode; JS island chain; InputLaw family + `--strict-advisories`;
  byte-determinism of double runs; live-corpus census `reached+unreached==assets`).
- `ruff check --select F821,F401,F841,E9` clean on CLI + test.
- Runtime 2.4 s; read-only; zero network.

## Next

Feeds the wave JSON: prune-decision list for the 30.6 MiB staging media
(owner-gated), oss-tools fixture publish-skip, and CI hook-up of this CLI as
a `--strict-advisories` gate once C1 stays 0.
