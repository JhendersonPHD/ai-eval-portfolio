# caption-sync-v1 — fixtures for `scripts/portfolio_caption_sync_cli.py` (W239, 2026-12-26)

Synthetic caption tracks that pin each law of the gate. No real episode
audio, no real names, no runtime needed: the point is a deterministic
corpus so the tool's verdict can be re-checked offline.

|file|what it proves|expected verdict|
|---|---|---|
|`clean.vtt`|well-formed reference track; a bare VTT carries no runtime|PASS, `dur=unknown tail=n/a`|
|`head-gap.json`|first cue at 4.5 s, last cue ends at 12 s of a 30 s runtime|HD1 + TL1|
|`tail-deadair.json`|captioned only for the first 6.1 s of a 30 s clip; every cue-vs-cue law satisfied|TL1 (23.9 s dead tail)|
|`word-timeline.json`|cue-level timing spotless; the WORD timeline breaks four ways|WD4, WD2, WD1, WD3|
|`words.vtt` + `words.json`|the sidecar demo: `.vtt` has no runtime, `.json` carries only `duration_s`|`--pair-sidecars` fills 10.0 s; `words.json` counted as a skipped sidecar|
|`head-gap.vtt`|same story as head-gap.json in VTT, deliberately WITHOUT a sidecar|PASS with `dur=unknown` — no invented tail verdict|
|`bad-arrow.vtt`|`->` instead of `-->` (the SRT-conversion typo)|TS1 — zero parsed cues must NOT pass clean|

Run it:

```
python3 l3-portfolio/scripts/portfolio_caption_sync_cli.py            # this folder is the default root
python3 l3-portfolio/scripts/portfolio_caption_sync_cli.py --json
python3 l3-portfolio/scripts/portfolio_caption_sync_cli.py --quiet     # one line for CI
```

Exit codes: 0 no errors, 1 >=1 ERROR (or advisory under --strict-advisories),
2 bad knob / bad input, 3 SFW screen tripped.
