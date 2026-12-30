# W469 — Caption Line-Wrap + 2-Line Formatter (16:9 / 9:16)

**Tool:** `scripts/port_caption_wrap_cli.py` (524 lines, stdlib only, sha16 `a89d05e282a559d0`)
**Tests:** `scripts/test_port_caption_wrap_cli.py` (sha16 `cb94a83bae9910f2`) — **5 passed**, ruff clean on both.

## What it does

Audits every `.srt` under a root against legibility budgets for two export
profiles and, with `--emit-wrapped DIR`, writes deterministically re-wrapped
copies (sources never touched). Exit codes 0/1/2; `--json` byte-deterministic,
`--md` human table.

| Profile | budget | lines | basis |
|---|---|---|---|
| 16:9 | 42 char | 2 | Netflix TTSG (English) |
| 9:16 | 25 char | 2 | conservative chosen default — live guidance: Nimdzi <=37 char/line (font-dependent), cross-platform "2-4 words per line". Sensitivity on h3-clips: W1 = 30@25 / 20@32 / 12@37; tune with `--max-line-chars` |

## Laws

Errors: `X1` malformed timestamp · `X2` index not sequential · `W1` overlong
single line (wrap candidate) · `W2` one/two-word orphan top · `W4` dangling
punctuation at line-2 head · `W7` line over budget / cue over max lines.
Advisories: `W3` top-heavy pyramid · `W6` two lines that fit one · `A1` CPS
over cap (adult 20 / children 17; authority W237 C1, `--strict` promotes).

## Gap vs incumbents

W237 `h3_subtitle_cps_band_cli.py` grades CPS/duration/overlap on SRT but never
wraps, has no 9:16, and no break-quality laws. The VTT CLIs (W296 overlap,
W427 annotation channel, sync, track lint) never touch SRT line treatment.
Nobody answers **where** a 2-line break falls (pyramid/orphan/dangling) or
fixes it deterministically. This tool complements W237 — same CPS authority,
cited per finding.

## Live census — `h3-clips` (6 shipped SRT sidecars, 84 cues, both profiles)

`X1=0 X2=0 W1=34 W2=0 W4=0 W7=34 W3=0 W6=0 A1=12` → rc 1.

Every finding is an over-42 single line (W1+W7 pair, 34 cues) plus 12
>20-cps readings. No structural damage in shipped clips.

## Formatter efficacy (re-wrap → re-audit)

- **16:9:** 4/4 over-budget cues fixed → post-emit `W1=0 W7=0`, rc 0.
- **9:16:** 30/30 over-budget cues fixed → `W1=0 W7=0`. **Residual: 3 `W2`
  orphan tops + 2 `W3` advisories** — with a 25-char budget some lines cannot
  place ≥3 words on top while keeping both halves legal; that needs editorial
  reword, not a mechanical wrap. Honest unfixed list = 0 cues.
- Drift fixture (2 cues) fires `W1 W2 W4 W7 X2 A1` together; scratch-only.

## Self-found bugs fixed during the wave

1. `emit_wrapped` silently lost CRLF/BOM (`read_text` universal-newlines before
   detection) → byte-level detection.
2. Test helper joined cues with `\n` (no blank line) → cues merged in parse.
3. `score_break` rejected right-side overflow → killed the 3-line recursive
   path → `last_line` threading.
4. Duplicate `wrap_text` shadow from stale-tag edit → removed (F811 clean).

## Sources

Netflix TTSG English line-length/line-treatment; BBC subtitling width
guidance; renderhour 9:16 caption practice; spreadkit platform table;
cutmysub dangling-punctuation rule. (URLs in JSON bundle.)

## Constraints

0 push · h3-clips untouched (emit to /tmp) · no protected-archive writes · $0.00 · offline tests.

## Next

- **A:** wire into `check_ai_eval_portfolio` gate + seam test (baseline
  suppress until sidecars fixed).
- **B:** `--ass` profile (ASS `\N`-aware) + CJK/emoji width advisory.

## Owner-gated

- Rewriting the shipped `h3-clips/*.srt` sidecars next to the videos = media
  writes → needs sign-off.
- 9:16 editorial policy (25-char 2-line vs 3-line relief) → owner/editorial call.
