# VTT registry <-> video-manifest parity audit

- schema: `l3-portfolio/vtt-registry-parity/v1`
- generator: `scripts/check_vtt_registry_parity.py` (stdlib only, offline, deterministic)
- findings: **0** (CLEAN)

## Counts

- pages scanned: 55 (with chapters js: 14)
- video cards: 29 (chaptered: 28, out-of-scope montages: 1)
- manifest entries: 22
- registry tracks (__VIDEO_CHAPTERS__): 22
- indexed VTT tracks: 3

## Laws

| law | count | law |
|---|---|---|
| V1 `card_registry_missing` | 0 | chaptered card mp4 has a __VIDEO_CHAPTERS__ registry key |
| V2 `card_manifest_missing` | 0 | chaptered card mp4 basename is in media/videos/manifest.json |
| V3 `card_poster_asset_missing|card_mp4_asset_missing` | 0 | chaptered card poster + source mp4 exist on disk |
| V4 `card_poster_mismatch` | 0 | card poster attr == media/videos/<manifest poster> |
| V5 `registry_orphan` | 0 | every registry key has a manifest entry |
| V6 `manifest_unembedded` | 0 | every manifest mp4 is embedded by >=1 card |
| V7 `vtt_track_unparseable` | 0 | indexed VTT track exists, has WEBVTT header, >=1 cue |

## Findings

clean — every chaptered card maps to an indexed registry track, a manifest entry, and on-disk poster + mp4 assets; no orphan registry beats; every indexed VTT track parses.
