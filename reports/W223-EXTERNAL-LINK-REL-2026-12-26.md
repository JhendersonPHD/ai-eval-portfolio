# JS-injected / inline external-link `rel` guard audit (W223) — live site corpus

- schema: `l3-portfolio/external-link-rel/v1`
- tool: `tools/check_external_link_rel.py` · suite: `tests/test_w223_external_link_rel.py`
- root: `site/` · files scanned: 302
- injected `<a>` in JS literals: 66 scanned (64 literals, 327 script spans) · **findings: 0** (L1 0 · L2 0 · L3 0) · advisories: 0 (A1 0 · A2 0 · A3 0)

## What this checker sees that the four incumbents cannot

|incumbent|parser|misses|
|---|---|---|
|`scripts/check_ext_link_rel.py` (W337)|html.parser|every `<a target=_blank>` inside a JS string literal — parser only sees raw markup text|
|`scripts/check_anchor_rel_noopener.py` (W107)|html.parser + a **.js** regex half|inline `<script>` bodies of HTML files: its `check_script` is called only from the standalone-`.js` walk, never fed `<script>` tag contents|
|`tools/external_link_lint.py`|html.parser|same literal + same inline-script gap|
|`scripts/link_target_rel_audit_cli.py`|html.parser|same|

W223 closes both holes: (1) `mask_js` string/template literals are scanned for `<a …>` tag shapes, (2) inline `<script>` bodies get the W107 J1/J2 creation-site laws. The lexer is **imported from W222** (`check_button_type_js.mask_js/_get_attr/_tag_end/…`) — one masking implementation across three waves. The SFW token list is imported from `scripts/check_srcset_width_audit.py`, matching W222.

## Laws

- **L1** injected `<a target=_blank>` (or a named window token) in a JS literal with no `noopener`/`noreferrer` in `rel` — reverse-tabnabbing surface (OWASP).
- **L2** `rel` carries `opener`: MDN — `opener` re-attaches `window.opener` and **wins over** a co-declared `noopener` (it undoes Chrome 88's implicit protection).
- **L3** inline-script `window.open(...)` whose **same-line** feature string lacks `'…noopener…'` (W107 J2 verbatim parity — MDN: for `window.open` the guard is the bare `noopener` **feature token**, not `rel=`), or `.target = '_blank'` with no `.rel`/`rel:` assignment within ±3 lines (W107 J1 parity).
- **A1** `noopener` without `noreferrer` — opener severed, Referer header still names this origin.
- **A2** interpolated `${...}` target/rel token — unverifiable statically; reported, not hidden.
- **A3** safe token present but non-lowercase (`rel="NoOpener"`).
- **Scope split (deliberate):** standalone `.js` creation shapes belong to W107 J1/J2; W223 stays silent there (pin 5 proves both halves run side by side on one fixture without overlap).

## Live scan: honest zeros

0 findings is corpus truth, each counter cross-checked:

- `grep -cE '<a [^>]{0,120}target' site/*.js` → **0**: the 66 literal `<a` hits (e.g. share buttons, nav) carry href/class only.
- Inline `<script>` files with `createElement('a')` (architecture-map.html, audit-sow.html) never assign `.target` → L3 inert.
- Both `window.open` grep hits in HTML are `<code>` prose inside lab writeups, masked/exempt.
- `landing.js:601` and `:1236` assign `.target='_blank'` **with** `rel='noopener'`/`'noopener noreferrer'` one line below — correctly guarded, and they live in a standalone `.js`, which is W107's axis by design.
- W107 on the same corpus agrees: 0 errors, 213 M2 `noopener-without-noreferrer` advisories — same population my A1 models, reported at advisory weight.

## Verification

- 6/6 pins pass (2.08 s): L1 named/inert/safe matrix · L2 opener + rel-attr duplicate counting + A3 case · A1/A2 + `--strict-advisories` promotion · inline-script L3 pair (window.open unguarded + comment-faked guard rejected, `text/template` + `application/json` exempt) · axis split coexistence (runs W107 on the same fixture: J1+J2 fire, W223 silent) · CLI laws rc 2/2, byte-identical rerun, `page.html` walk-exclusion, rc 3 path-only refusal.
- Coexistence: W223+W222+W329+W337 → 40 passed. W107's own root suite shows 2 **pre-existing** corpus-drift failures (expects 89 pages, corpus is 147) — untouched by this wave.
- Determinism: `site/ --json` ×2 byte-identical.
- Mutation (5/5 killed): SFW gate off · `JSWIN` 3→0 · inline-gate off (L3 leaks onto `.js`, pin 5 catches) · `opener` branch off · A3 case-insensitive flip. First harness attempt used symlinked fixtures — `importlib` `.resolve()` follows symlinks so every mutant silently ran pristine (all "survived"); rebuilt with real copies before trusting results.
- rc contract 0/1/2/3 W222-parity; `--help`, `--top`, `--summary-only`, md render all smoke-run live.

Grounding fetched 2026-12-26: MDN `rel/noopener`, MDN `rel/noreferrer`, MDN `Window.open`, Stack Overflow 46147949 (`noopener` feature string ≠ `rel=`), OWASP Reverse Tabnabbing.
