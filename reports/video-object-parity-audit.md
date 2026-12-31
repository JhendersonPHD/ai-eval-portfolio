# video-object-parity audit

schema: l3-portfolio/video-object-parity/v1

files_scanned: 1
blocks_total: 4
videoobjects_total: 4
J0 ldjson_parse_error: 1
V1 video_missing_duration: 1
V2 video_missing_uploadDate: 1
V3 video_missing_thumbnailUrl: 1
V4 video_missing_contentUrl: 0
V5 video_duration_format: 1
V6 video_uploadDate_format: 1
P1 thumbnail_parity_mismatch: 1
A1 thumbnail_parity_orphan (advisory): 2
A2 thumbnail_non_webp (advisory): 1

## tools/check_video_object_parity_example.html

blocks: 4 (parse errors 1) | videoobjects: 4 | findings: 7 | advisories: 3

### VideoObjects
- line 7: VideoObject 'Clip A' duration=PT30S uploadDate=2026-12-20 thumbnailUrl=media/clip-a.webp contentUrl=media/clip-a.mp4
- line 10: VideoObject 'Clip B' duration=PT1M uploadDate=2026-12-21 thumbnailUrl=media/clip-b.jpg contentUrl=media/clip-b.mp4
- line 10: VideoObject 'Clip C' duration=- uploadDate=- thumbnailUrl=- contentUrl=media/clip-c.mp4
- line 13: VideoObject 'Broken' duration=30s uploadDate=December 2026 thumbnailUrl=media/broken.webp contentUrl=media/clip-d.mp4

### Findings
- line 10: [P1] thumbnail_parity_mismatch — poster - != thumbnailUrl media/clip-b.jpg
- line 10: [V1] video_missing_duration — VideoObject 'Clip C' has no duration
- line 10: [V2] video_missing_uploadDate — VideoObject 'Clip C' has no uploadDate
- line 10: [V3] video_missing_thumbnailUrl — VideoObject 'Clip C' has no thumbnailUrl
- line 13: [V5] video_duration_format — duration '30s' is not an ISO-8601 duration (e.g. PT2M30S)
- line 13: [V6] video_uploadDate_format — uploadDate 'December 2026' is not ISO-8601 (YYYY-MM-DD...)
- line 16: [J0] ldjson_parse_error — ld+json block at line 16 failed to parse: Expecting value: line 3 column 1 (char 61)

### Advisories
- line 10: [A1] thumbnail_parity_orphan — contentUrl 'media/clip-c.mp4' has no embedded <video> on the page — poster parity unverifiable
- line 10: [A2] thumbnail_non_webp — thumbnailUrl 'media/clip-b.jpg' is not WebP
- line 13: [A1] thumbnail_parity_orphan — contentUrl 'media/clip-d.mp4' has no embedded <video> on the page — poster parity unverifiable
