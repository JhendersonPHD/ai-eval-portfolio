# CSS custom-property contrast audit — WCAG 2.1

Schema `l3-portfolio/color-token-contrast/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site` · generated offline, read-only, stdlib only.

**Sheets 24 · pages 89 · blocks 2746 · declarations 10539 · tokens 107 · pairs measured 292**

**Errors 85 · advisories 34 · rc 1**

## Finding codes

| code | law | n |
|---|---|---|
| `E1` | pair_below_aa | 15 |
| `E2` | ui_pair_below_31 | 45 |
| `E3` | undefined_no_fallback (IACVT) | 25 |
| `E4` | cyclic_var_reference | 0 |
| `E5` | token_not_a_color | 0 |
| `A1` | aa_not_aaa | 34 |
| `A2` | translucent_fg composited | 0 |
| `A3` | cross_theme_drift | 0 |

## Unresolved (never guessed — see soundness rule)

| reason | n |
|---|---|
| `no_background_in_block` | 16149 |
| `unsupported-function:color-mix` | 2634 |
| `gradient` | 547 |
| `keyword:none` | 378 |
| `transparent` | 230 |
| `keyword:currentColor` | 19 |
| `keyword:inherit` | 13 |

## Errors

| code | where | detail |
|---|---|---|
| `E2` | style.css:96 | .btn.p [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:97 | .btn.p:hover [base] border-color=#1e40af on #1e40af -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:438 | .intro-ch[aria-selected="true"],.hb-tab[aria-selected="true"],.intro-tbtn[aria-pressed="true"] [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:457 | .intro-jump-btn[aria-pressed="true"] [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:500 | .xref-pill.active,.xref-pill[aria-pressed="true"] [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:25 | body.landing-page .eyebrow [base] border-color=#93c5fd on #eff6ff -> 1.66:1 (floor 3.0:1) |
| `E2` | style.css:28 | body.landing-page .exec-tldr [base] border-color=#94a3b8 on #f8fafc -> 2.45:1 (floor 3.0:1) |
| `E2` | style.css:32 | body.landing-page .tldr-card [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:35 | body.landing-page .tldr-eval-bar [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:7 | .hm-skim [base] border-color=#94a3b8 on #ffffff -> 2.56:1 (floor 3.0:1) |
| `E2` | style.css:11 | .hm-skim-card,.xref-card [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:15 | .audit90,.audit90-card [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:20 | .audit90-cmd,.audit90-cmd code [base] border-color=#cbd5e1 on #f8fafc -> 1.42:1 (floor 3.0:1) |
| `E2` | style.css:23 | body.rp-page .rp-pane,body.rp-page .rp-denom-bar,body.rp-page .rp-qa,body.pm-page .pm-denom-strip,body.pm-page .pm-cs21-card,body.pm-page .pg-pointer,body.im-body .im-script,body.im-body .im-num,body.im-body .im-qa-col [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:24 | body.rp-page .rp-qa-spoken,body.pm-page .pm-prov-cmd [base] border-color=#cbd5e1 on #f8fafc -> 1.42:1 (floor 3.0:1) |
| `E2` | style.css:33 | body.rp-page a.btn.p,body.pm-page a.btn.p,body.im-body a.btn.p [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:36 | html.js body.im-body .im-card:not(.im-focus),body.im-body .im-card [base] border-color=#cbd5e1 on #ffffff -> 1.48:1 (floor 3.0:1) |
| `E2` | style.css:840 | .ar-tab[aria-selected="true"] [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:869 | .ar-trace-btn[aria-pressed="true"] [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E1` | style.css:872 | .ar-badge-ok [base] color=#4ade80 on #22c55e/0.12 -> 1.31:1 (floor 4.5:1) |
| `E2` | style.css:872 | .ar-badge-ok [base] border-color=#22c55e on #22c55e/0.12 -> 1.00:1 (floor 3.0:1) |
| `E1` | style.css:873 | .ar-badge-bad [base] color=#fca5a5 on #ef4444/0.14 -> 1.98:1 (floor 4.5:1) |
| `E2` | style.css:873 | .ar-badge-bad [base] border-color=#ef4444 on #ef4444/0.14 -> 1.00:1 (floor 3.0:1) |
| `E2` | style.css:921 | .ht-pill.active [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1) |
| `E3` | style.css:8 | .video-explainer .ve-kicker {color: var(--print-ink-soft)!important } -> undefined:--print-ink-soft |
| `E3` | style.css:9 | .video-explainer .ve-cta {color: var(--print-accent)!important } -> undefined:--print-accent |
| `E3` | style.css:14 | .cs24-verdict,.kv-verdict,.av-verdict,
  .cs24-toggle,.cs24-tab,.cs24-chip,.av-tab,.kv-meter-bar {border-color: var(--print-line)!important } -> undefined:--print-line |
| `E3` | style.css:14 | .cs24-verdict,.kv-verdict,.av-verdict,
  .cs24-toggle,.cs24-tab,.cs24-chip,.av-tab,.kv-meter-bar {color: var(--print-ink)!important } -> undefined:--print-ink |
| `E3` | style.css:17 | .cs24-verdict *,.kv-verdict *,.av-verdict *,
  .cs24-toggle *,.cs24-tab *,.cs24-chip *,.av-tab *,.kv-meter-bar * {color: var(--print-ink)!important } -> undefined:--print-ink |
| `E2` | landing.css:169 | body.landing-page .tbtn:hover [base] border-color=#3e4b60 on #18202d -> 1.86:1 (floor 3.0:1) |
| `E2` | landing.css:188 | body.landing-page .btn.nav-ask:hover [base] border-color=#3ee0a8 on #3ee0a8 -> 1.00:1 (floor 3.0:1) |
| `E2` | landing.css:417 | body.landing-page .intro-ch:hover,body.landing-page .intro-ch.active [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:418 | body.landing-page .intro-ch:hover,body.landing-page .intro-ch.active [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:483 | body.landing-page .me-pill.active [base] border-color=#f7b955 on #f7b955/0.13 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:483 | body.landing-page .me-pill.active [base] color=#f7b955 on #f7b955/0.13 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:633 | body.landing-page .lbtn.active,body.landing-page .fbtn.active,body.landing-page .cat-btn.active [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:633 | body.landing-page .lbtn.active,body.landing-page .fbtn.active,body.landing-page .cat-btn.active [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:823 | body.landing-page .ht-pill.active [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:823 | body.landing-page .ht-pill.active [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E1` | landing.css:1147 | body.landing-page .vp-badge [base] color=#f7b955 on #f7b955/0.13 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:1198 | body.landing-page .vp-fbtn.active [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:1198 | body.landing-page .vp-fbtn.active [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E1` | landing.css:1397 | body.landing-page .avatar-mode-pill [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E1` | landing.css:1452 | body.landing-page .rc-tag [base] color=#f7b955 on #f7b955/0.13 -> 1.00:1 (floor 4.5:1) |
| `E1` | landing.css:1511 | body.landing-page .explainer-meta .ex-chip [base] color=#eef2f8 on #3ad6f2/0.13 -> 1.55:1 (floor 4.5:1) |
| `E2` | landing.css:1549 | body.landing-page .vlab-btn.active [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:1550 | body.landing-page .vlab-btn.active [base] color=#eef2f8 on #3ee0a8/0.14 -> 1.50:1 (floor 4.5:1) |
| `E1` | landing.css:1597 | body.landing-page .vlab-verdict.is-block [base] color=#ff7a8a on #ff7a8a/0.12 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:1597 | body.landing-page .vlab-verdict.is-block [base] border-color=#ff7a8a on #ff7a8a/0.12 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:1598 | body.landing-page .vlab-verdict.is-allow [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1) |
| `E2` | landing.css:1598 | body.landing-page .vlab-verdict.is-allow [base] border-color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 3.0:1) |
| `E2` | landing.css:1606 | body.landing-page .vlab-stage.is-hit [base] border-color=#ff7a8a on #ff7a8a/0.12 -> 1.00:1 (floor 3.0:1) |
| `E1` | landing.css:1615 | body.landing-page .vlab-payload mark [base] color=#ffd5dc on #ff7a8a/0.28 -> 1.88:1 (floor 4.5:1) |
| `E3` | edb.css:62 | .edb-dn {color: var(--bad) } -> undefined:--bad |
| `E2` | eval-monitor-studio.css:322 | .ems-theme-btn.active [base] border-color=#f5c842 on #f5c842 -> 1.00:1 (floor 3.0:1) |
| `E2` | eval-monitor-studio.css:336 | .ems-fault-btn[data-fault="healthy"].active [base] border-color=#3be095 on #3be095 -> 1.00:1 (floor 3.0:1) |
| `E2` | eval-monitor-studio.css:344 | .ems-fault-btn[data-fault="hallucination_spike"].active,
.ems-fault-btn[data-fault="prompt_injection_wave"].active,
.ems-fault-btn[data-fault="swarm_loop"].active [base] border-color=#f25f6d on #f25f6d -> 1.00:1 (floor 3.0:1) |
| `E2` | eval-monitor-studio.css:350 | .ems-fault-btn[data-fault="jepa_drift"].active [base] border-color=#f29d38 on #f29d38 -> 1.00:1 (floor 3.0:1) |
| `E2` | jdc-card.css:6 | .jdc-badge-block [base] border-color=#7a2233 on #3b1420 -> 1.61:1 (floor 3.0:1) |
| `E3` | kv-slo-cliff.css:30 | .ksl-v-ok {color: var(--ksl-ok) } -> undefined:--ksl-ok |
| `E3` | kv-slo-cliff.css:31 | .ksl-v-degraded {color: var(--ksl-warn) } -> undefined:--ksl-warn |
| `E3` | kv-slo-cliff.css:32 | .ksl-v-violated {color: var(--ksl-bad) } -> undefined:--ksl-bad |
| `E3` | kv-slo-cliff.css:43 | .ksl-sw-ok {background: var(--ksl-ok) } -> undefined:--ksl-ok |
| `E3` | kv-slo-cliff.css:44 | .ksl-sw-warn {background: var(--ksl-warn) } -> undefined:--ksl-warn |
| `E3` | kv-slo-cliff.css:45 | .ksl-sw-bad {background: var(--ksl-bad) } -> undefined:--ksl-bad |
| `E3` | kv-slo-cliff.css:65 | .ksl-flag-ok {border-color: var(--ksl-ok) } -> undefined:--ksl-ok |
| `E3` | kv-slo-cliff.css:66 | .ksl-flag-warn {border-color: var(--ksl-warn) } -> undefined:--ksl-warn |
| `E3` | kv-slo-cliff.css:67 | .ksl-flag-bad {border-color: var(--ksl-bad) } -> undefined:--ksl-bad |
| `E3` | kvsb-card.css:21 | .kvsb-badge-violated {color: var(--kvsb-bad) } -> undefined:--kvsb-bad |
| `E3` | kvsb-card.css:33 | .kvsb-mini i.kvsb-o {background: var(--kvsb-ok) } -> undefined:--kvsb-ok |
| `E3` | kvsb-card.css:34 | .kvsb-mini i.kvsb-w {background: var(--kvsb-warn) } -> undefined:--kvsb-warn |
| `E3` | kvsb-card.css:35 | .kvsb-mini i.kvsb-v {background: var(--kvsb-bad) } -> undefined:--kvsb-bad |
| `E3` | kvsb-card.css:42 | .kvsb-mini-legend i.kvsb-o {background: var(--kvsb-ok) } -> undefined:--kvsb-ok |
| `E3` | kvsb-card.css:43 | .kvsb-mini-legend i.kvsb-w {background: var(--kvsb-warn) } -> undefined:--kvsb-warn |
| `E3` | kvsb-card.css:44 | .kvsb-mini-legend i.kvsb-v {background: var(--kvsb-bad) } -> undefined:--kvsb-bad |
| `E2` | meta-mcp-firewall-sim.css:20 | .gw-stage[data-on="0"] [base] border-color=#242c38 on #141922 -> 1.25:1 (floor 3.0:1) |
| `E2` | h3t.css:26 | .h3t-f-flicker [base] border-color=#ffb454 on #ffb454 -> 1.00:1 (floor 3.0:1) |
| `E2` | h3t.css:28 | .h3t-f-seam [base] border-color=#5b9dff on #5b9dff -> 1.00:1 (floor 3.0:1) |
| `E2` | joc.css:23 | .joc-sess button [base] border-color=#242c38 on #1a2029 -> 1.16:1 (floor 3.0:1) |
| `E2` | joc.css:26 | .joc-sess button[aria-pressed="true"] [base] border-color=#5b9dff on #5b9dff -> 1.00:1 (floor 3.0:1) |

_List truncated at 80 rows; the counts above are complete._

## Advisories

| code | where | detail |
|---|---|---|
| `A1` | style.css:96 | .btn.p [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:121 | .card .num [base] color=#8c9ab0 on #1a2029 -> 5.74:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:211 | .pm-table th [base] color=#98a6bc on #1a2029 -> 6.64:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:356 | th [base] color=#98a6bc on #1a2029 -> 6.64:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:438 | .intro-ch[aria-selected="true"],.hb-tab[aria-selected="true"],.intro-tbtn[aria-pressed="true"] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:457 | .intro-jump-btn[aria-pressed="true"] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:500 | .xref-pill.active,.xref-pill[aria-pressed="true"] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:25 | body.landing-page .eyebrow [base] color=#1d4ed8 on #eff6ff -> 6.16:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:664 | .im-timer-btn [base] color=#5b9dff on #141922 -> 6.47:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:24 | body.rp-page .rp-qa-spoken,body.pm-page .pm-prov-cmd [base] color=#047857 on #f8fafc -> 5.24:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:33 | body.rp-page a.btn.p,body.pm-page a.btn.p,body.im-body a.btn.p [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:807 | .ar-sys-n [base] color=#8c9ab0 on #0f1319 -> 6.53:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:840 | .ar-tab[aria-selected="true"] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:869 | .ar-trace-btn[aria-pressed="true"] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:874 | [data-theme=light] .ar-badge-ok [data-theme:light] color=#15803d on #f0fdf4 -> 4.79:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:875 | [data-theme=light] .ar-badge-bad [data-theme:light] color=#b91c1c on #fef2f2 -> 5.91:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:5 | .ar-badge-ok [base] color=#15803d on #f0fdf4 -> 4.79:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:6 | .ar-badge-bad [base] color=#b91c1c on #fef2f2 -> 5.91:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | style.css:921 | .ht-pill.active [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:395 | body.landing-page .intro-badge [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:478 | body.landing-page .me-pill [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:628 | body.landing-page .lbtn,body.landing-page .fbtn,body.landing-page .cat-btn [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:701 | body.landing-page .compact-summary [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:717 | body.landing-page .compact-table th [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:751 | body.landing-page .sys-metrics li [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:814 | body.landing-page .ht-motion-btn [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:821 | body.landing-page .ht-pill [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:866 | body.landing-page .tldr-card [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | landing.css:1039 | body.landing-page .ask-sug [base] color=#94a1b6 on #131a25 -> 6.68:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | eval-monitor-studio.css:345 | .ems-fault-btn[data-fault="hallucination_spike"].active,
.ems-fault-btn[data-fault="prompt_injection_wave"].active,
.ems-fault-btn[data-fault="swarm_loop"].active [base] color=#1c0508 on #f25f6d -> 6.17:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | meta-mcp-firewall-sim.css:7 | .gw-sim-lede code,.gw-note code [base] color=#5b9dff on #141922 -> 6.47:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | joc.css:17 | .joc-badge-warn [base] color=#7c4a03 on #fdeccc -> 6.36:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | playground.css:51 | [data-theme=light] .pg-seg button[aria-pressed=true] [data-theme:light] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
| `A1` | playground.css:5 | .pg-seg button[aria-pressed=true] [base] color=#ffffff on #1d4ed8 -> 6.70:1 (floor 4.5:1) AAA 7.0:1 not met |
