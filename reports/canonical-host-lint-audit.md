# Canonical-host & redirect-chain lint (W194)

- schema: `l3-portfolio/canonical-host-lint/v1`
- trace log: `tools/canonical_host_lint_example.jsonl`
- lines read: 22 (1 of them manifest lines carrying `defaults`, never audited as routes), 3 unreadable
- **findings: 17** (canonical_host_mismatch x1, canonical_host_not_unique x1, chain_ends_not_2xx x1, entry_incomplete x3, final_url_not_canonical x3, mixed_scheme_links x1, redirect_chain_too_long x1, redirect_loop x1, redirect_not_permanent x1, trailing_slash_inconsistency x4)
- advisories (rc-neutral): 8 (canonical_url_shared x1, canonical_with_query_or_fragment x1, default_port_in_url x2, hops_at_the_cap x2, link_host_off_canonical x1, uppercase_in_url x1)

One page, one address. Every other way of reaching it — www or not, http or https, with or without a trailing slash — should redirect there in ONE hop, and the canonical should name exactly that address. A canonical tag alone cannot fix a two-host site: it is read only after the fetch, so both hosts answer 200 and every page is crawled twice.

## Caps in force

- redirect-hop cap (built-in): **1** (the recommendation); Googlebot's tolerance is 10 hops, reported so the cap is not mistaken for a crawler limit
- slash policy (built-in): **any**
- log `defaults` override: `{"max_hops": 2, "note": "W194 example trace log \u2014 portfolio route fetches, jonathonhendersonphd.com. Line 1 is a MANIFEST LINE: it carries `defaults` and no `chain`, so it declares the log-level caps and is never audited as a route.", "slash_policy": "none"}`

## Canonical hosts

| host | routes |
|---|---|
| `jonathonhendersonphd.com` | 18 |
| `www.jonathonhendersonphd.com` | 1 |

## Routes

| line | route | url | canonical | hops | cap | terminal | final == canonical | links | mixed-scheme | slash clashes | slash policy | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | `home` | https://jonathonhendersonphd.com/ | https://jonathonhendersonphd.com/ | 0 | 2 | 200 | yes | 3 | 0 | 0 | none | ok |
| 3 | `www-redirect` | http://www.jonathonhendersonphd.com/ | https://jonathonhendersonphd.com/ | 1 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 4 | `www-canonical` | https://www.jonathonhendersonphd.com/ | https://www.jonathonhendersonphd.com/ | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 5 | `long-chain` | http://jonathonhendersonphd.com/home | https://jonathonhendersonphd.com/ | 3 | 2 | 200 | yes | 0 | 0 | 0 | none | **finding** |
| 6 | `mixed-scheme` | https://jonathonhendersonphd.com/case-studies | https://jonathonhendersonphd.com/case-studies | 0 | 2 | 200 | yes | 4 | 1 | 0 | none | **finding** |
| 7 | `slash-clash` | https://jonathonhendersonphd.com/projects | https://jonathonhendersonphd.com/projects | 0 | 2 | 200 | yes | 2 | 0 | 1 | any | **finding** |
| 8 | `slash-policy-violation` | https://jonathonhendersonphd.com/about/ | https://jonathonhendersonphd.com/about/ | 0 | 2 | 200 | yes | 1 | 0 | 0 | none | **finding** |
| 9 | `temporary-redirect` | http://jonathonhendersonphd.com/intro | https://jonathonhendersonphd.com/intro-showcase | 1 | 2 | 200 | yes | 0 | 0 | 0 | none | **finding** |
| 10 | `redirect-loop` | https://jonathonhendersonphd.com/a | https://jonathonhendersonphd.com/b | 2 | 2 | — | **no** | 0 | 0 | 0 | none | **finding** |
| 11 | `dead-end` | https://jonathonhendersonphd.com/gone | https://jonathonhendersonphd.com/gone | 1 | 2 | 404 | **no** | 0 | 0 | 0 | none | **finding** |
| 12 | `host-mismatch` | https://jonathonhendersonphd.com/ | https://jonathonhendersonphd.com/ | 1 | 2 | 200 | **no** | 0 | 0 | 0 | none | **finding** |
| 13 | `not-canonical-path` | https://jonathonhendersonphd.com/case-studies | https://jonathonhendersonphd.com/case-studies/ | 0 | 2 | 200 | **no** | 0 | 0 | 0 | none | **finding** |
| 14 | `tolerant-cap` | http://jonathonhendersonphd.com/deep | https://jonathonhendersonphd.com/deep | 2 | 3 | 200 | yes | 0 | 0 | 0 | none | ok |
| 15 | `at-cap` | https://jonathonhendersonphd.com/legacy | https://jonathonhendersonphd.com/ | 2 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 16 | `default-port-canonical` | https://jonathonhendersonphd.com:443/port | https://jonathonhendersonphd.com:443/port | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 17 | `canonical-with-query` | https://jonathonhendersonphd.com/nav?ref=footer | https://jonathonhendersonphd.com/nav?ref=footer | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 18 | `two-defaults` | https://jonathonhendersonphd.com/two | https://jonathonhendersonphd.com/two | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 18 | `line 18` | — | — | — | — | — | — | 0 | 0 | 0 | — | E0 |
| 19 | `broken-entry` | https://jonathonhendersonphd.com/broken | — | — | — | — | — | 0 | 0 | 0 | — | E0 |
| 20 | `line 20` | — | — | — | — | — | — | 0 | 0 | 0 | — | E0 |
| 21 | `shared-canonical-a` | https://jonathonhendersonphd.com/ | https://jonathonhendersonphd.com/ | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |
| 22 | `shared-canonical-b` | https://jonathonhendersonphd.com/ | https://jonathonhendersonphd.com/ | 0 | 2 | 200 | yes | 0 | 0 | 0 | none | ok |

`hops` counts the 3xx responses actually walked; `cap` is the resolved maximum and `—` marks a route E0 could not read. `final == canonical` is true only when scheme, host, path and trailing slash all agree.

## Findings

| route | law | kind | detail |
|---|---|---|---|
| `long-chain` | C1 | `redirect_chain_too_long` | 3 redirect hops exceed the cap of 2 (defaults.max_hops); Googlebot tolerates up to 10, but the recommendation is one hop to the final 200 |
| `mixed-scheme` | C5 | `mixed_scheme_links` | links[0] is http:// while the canonical is https://: every click pays a redirect and the link signal splits |
| `slash-clash` | C6 | `trailing_slash_inconsistency` | two observed links resolve to 'jonathonhendersonphd.com/projects' and disagree on the trailing slash: /projects, /projects/ |
| `slash-policy-violation` | C6 | `trailing_slash_inconsistency` | the canonical path ends in a slash but the declared slash_policy is 'none' (defaults.slash_policy) |
| `slash-policy-violation` | C6 | `trailing_slash_inconsistency` | links[0] '/about/' contradicts the declared slash_policy 'none' (defaults.slash_policy) |
| `temporary-redirect` | C8 | `redirect_not_permanent` | chain[0] is 302 (temporary): MDN splits permanent (301, 308) from temporary (302, 303, 307), and Google reads a redirect type as a signal that the target should be canonical — a temporary one sends no such signal |
| `redirect-loop` | C2 | `redirect_loop` | the chain revisits a URL it already visited: https://jonathonhendersonphd.com/a -> https://jonathonhendersonphd.com/b |
| `redirect-loop` | C7 | `final_url_not_canonical` | the final URL is not the canonical address: path /a != /b |
| `dead-end` | C3 | `chain_ends_not_2xx` | the chain ends on 404, not 2xx: a redirect into a 404 is a detour, not an address |
| `dead-end` | C7 | `final_url_not_canonical` | the final URL is not the canonical address: path /removed != /gone |
| `host-mismatch` | C4 | `canonical_host_mismatch` | final host 'www.jonathonhendersonphd.com' is not the canonical host 'jonathonhendersonphd.com' |
| `not-canonical-path` | C7 | `final_url_not_canonical` | the final URL is not the canonical address: path /case-studies != /case-studies/; trailing slash differs |
| `not-canonical-path` | C6 | `trailing_slash_inconsistency` | the canonical path ends in a slash but the declared slash_policy is 'none' (defaults.slash_policy) |
| `line 18` | E0 | `entry_incomplete` | a second `defaults` block: the log declares two and neither wins |
| `broken-entry` | E0 | `entry_incomplete` | missing required key(s): canonical; chain is not a list; links is not a list; canonical is missing or not a string |
| `line 20` | E0 | `entry_incomplete` | line 20 is not valid JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1) |
| `log` | C9 | `canonical_host_not_unique` | 2 distinct canonical hosts are declared across the log (jonathonhendersonphd.com, www.jonathonhendersonphd.com): the site is served at two addresses and every page is crawled twice, which a canonical tag cannot fix because it is only read after the fetch |

## Advisories (rc-neutral)

- `mixed-scheme` [A3] uppercase_in_url: links[1] 'https://JONATHONHENDERSONPHD.com/case-studies' carries uppercase; the host is case-insensitive but the path is not
- `mixed-scheme` [A2] link_host_off_canonical: links[2] host 'www.jonathonhendersonphd.com' is not the canonical host 'jonathonhendersonphd.com'
- `mixed-scheme` [A4] default_port_in_url: links[3] carries an explicit default port :443
- `redirect-loop` [A1] hops_at_the_cap: 2 redirect hop(s) is exactly the cap of 2 (defaults.max_hops) — on the limit, not over it
- `at-cap` [A1] hops_at_the_cap: 2 redirect hop(s) is exactly the cap of 2 (defaults.max_hops) — on the limit, not over it
- `default-port-canonical` [A4] default_port_in_url: the canonical carries an explicit default port :443
- `canonical-with-query` [A5] canonical_with_query_or_fragment: the canonical carries a query: it is not one address
- `https://jonathonhendersonphd.com/` [A6] canonical_url_shared: declared as the canonical by 7 routes: home, www-redirect, long-chain, host-mismatch, at-cap, shared-canonical-a, shared-canonical-b
