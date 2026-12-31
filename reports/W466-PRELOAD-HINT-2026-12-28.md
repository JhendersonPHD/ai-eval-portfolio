# W466 — preload-hint audit (port_preload_hint_audit_cli) — 2026-12-28

Live site census: 147 pages / 606 link tags / **0 errors, 0 advisories** / rc 0 (--scan-js --allow-keyword .css .woff2). --strict rc 0. tools/ 41 pages rc 0. site/ ships zero preload/connect hints today (W456 census), so the clean run is a baseline, not a pass — the video-overhaul hints (font preloads + CDN preconnects) will be the first real traffic through this gate.

Negative drift proof (scratch fixture): 6 hint tags -> rc 1, 7 errors + 2 advisories: D2 fires on query-order-shuffled duplicates (variant: /font.woff2?t=2&v=1), A2 on as='herobanner', U1 on three unconsumed preloads, U2 on preconnect never-used.example.net, H1 on an after-</head> preload. Exact (rel,href) repeats that also differ by media demote to A3 (pinned in test 2).

# Preload-hint audit (port_preload_hint_audit_cli)

- schema: `l3-portfolio/preload-hint-audit/v1`
- pages: 147  link tags: 606
- errors: 0  advisories: 0

|law|page|line|severity|message|
|---|----|----|--------|-------|
|—|—|—|—|no findings|

