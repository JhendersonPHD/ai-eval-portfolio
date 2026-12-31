# Eval Monitor Studio — 30s Explainer Storyboard (W864)

Machine-readable twin: [eval-monitor-studio-30s-storyboard.json](eval-monitor-studio-30s-storyboard.json).
Rendered artifact: `site/media/videos/eval-monitor-studio-30s.mp4` (1280×720, H.264, 30.0s, manifest 697,564 bytes) with WebP poster and captions. Deep dive: `site/eval-monitor-studio.html`.

| Time | Visual | Narration |
|---|---|---|
| 0–5s | Problem card: one eval run, nine gates, no single trustworthy view. | One eval run. Nine gates. No single view a reviewer can trust. |
| 5–12s | Same deterministic snapshot in Executive NOC, RPG tavern quest board, MemeOps command wall. | One deterministic snapshot, rendered three ways — same data, three skins. |
| 12–20s | Live fault injection flips a gate red; pipeline tour + trace inspector isolate the span. | Inject a fault live: the gate flips, the tour shows where, the inspector shows why. |
| 20–27s | Zero-backend proof: identical verdict offline, no server round-trip. | Zero backend. Deterministic — re-run it, same verdict. |
| 27–30s | CTA card: Open Deep Dive → `eval-monitor-studio.html`. | Open the deep dive and run the gates yourself. |

Parity: page `VideoObject` JSON-LD (name, description, `contentUrl`, `thumbnailUrl`, `duration: PT30S`) must equal the manifest entry and this storyboard's `videoobject` block — pinned by `test_eval_monitor_studio_videoobject_w864.py`. Air-gap: L3 only, no private-brand/internal-archive/private-LAN tokens.
