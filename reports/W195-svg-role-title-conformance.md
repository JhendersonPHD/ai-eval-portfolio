# W195 SVG role/title conformance matrix

- corpus: `site` / `**/*.html`
- svgs: **200** — named 61, decorative 134, undeclared 4
- findings: **0 error**, 0 advisory (default mode, 0 failing)

No conformance-matrix findings: every decorative svg is clean, every informative svg names itself in the DOM.

## Law census

- **A1** `shadow_title_with_own_name` (advisory): 0 — shadow title present although the svg has its own name
- **A2** `focusable_true_on_informative` (advisory): 0 — focusable="true" on an informative svg: legacy IE exposure
- **A3** `role_not_canonically_written` (advisory): 0 — valid role token spelled with odd case/padding: UAs match, literal CSS selectors and downstream greps do not
- **R1** `decorative_but_named` (error): 0 — aria-hidden/role=presentation|none svg carries a <title> or aria-label no technology will announce
- **R2** `role_img_and_aria_hidden` (advisory): 0 — role="img" asserted together with aria-hidden="true": contradictory contracts, aria-hidden always wins
- **R3** `use_only_shadow_title` (error): 0 — informative svg whose sole name lives in a <symbol>/<g> reached via <use href> — AT exposure of shadow titles is unreliable
- **R4** `undeclared_title_only` (error): 0 — <title> present but the svg declares neither role nor aria-hidden: informative intent left undeclared
- **R5** `role_token_not_registered` (error): 0 — no role token is a non-abstract registered ARIA role (role="image"/"graphics"/"svg"): the token is ignored and the implicit graphics-document applies instead
- **R6** `dangling_use_reference` (error): 0 — <use href="#id"> points at an id that exists nowhere on the page: nothing renders and no shadow name can resolve
