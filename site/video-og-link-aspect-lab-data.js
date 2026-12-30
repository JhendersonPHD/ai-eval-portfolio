// Generated read-only data bundle for site/video-og-link-aspect-lab.html (PF-39 / W83-2).
// Sources: 5 l3-portfolio Python CLIs (W162, W309, W310, W163, W278) + 10 repo auditors.
// Total: 15 scripts, 7,798 lines, 330,538 bytes. All home paths and mailto strings redacted.
// Line comments ONLY: zero block comments in this file.
// W401 resync: check_video_meta_parity.py grew 793->1105 lines / 33832->49085 bytes
// (L8 manifest mp4/poster key laws + L9 index.html VideoObject JSON-LD parity +
// read-only explainer-backlog census). Totals recomputed over the same 15 scripts.
window.VIDEO_OG_LINK_ASPECT_DATA = {
  "schema": "l3-portfolio/video-og-link-aspect-lab-data/v1",
  "feature_id": "PF-39",
  "wave": "W83-2",
  "provenance": "15 read-only stdlib CLI live-scan snapshots over site/ and reports/ (pre-edit census; $0.00 offline)",
  "pii_paths": 0,
  "l3_scripts_total": 105,
  "n_parity_scripts": 15,
  "parity_scripts_lines_total": 7798,
  "parity_scripts_bytes_total": 330538,
  "census_note": {
    "html_files_scanned": 122,
    "includes_untracked_fragment": "site/page.html",
    "note": "Pre-edit live scans covered 122 site/**/*.html files including the pre-existing untracked 2-line CSS fragment site/page.html (which causes 1 missing canonical/og:title/og:image in check_og_canonical_parity.py and is skipped by check_social_card_* and check_third_party_origins.py)."
  },
  "parity_scripts": [
    {
      "name": "video_track_caption_lang_cli.py",
      "dir": "../scripts",
      "wave_tag": "W163",
      "lines": 858,
      "bytes": 37704,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 ../scripts/video_track_caption_lang_cli.py --root site --json-out /tmp/w163.json --quiet",
      "purpose": "Audits <video>/<audio> <track> caption srclang/label parity and coverage."
    },
    {
      "name": "html_open_graph_url_lint_cli.py",
      "dir": "../scripts",
      "wave_tag": "W310",
      "lines": 863,
      "bytes": 37962,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 ../scripts/html_open_graph_url_lint_cli.py --root site --json-out /tmp/w310.json --quiet",
      "purpose": "Verifies og:url canonical identity, HTTPS scheme, and self-derived host."
    },
    {
      "name": "html_external_rel_audit_cli.py",
      "dir": "../scripts",
      "wave_tag": "W309",
      "lines": 761,
      "bytes": 34523,
      "rc": 1,
      "status": "FINDINGS",
      "cmd": "python3 ../scripts/html_external_rel_audit_cli.py --root site --json-out /tmp/w309.json --quiet",
      "purpose": "Checks external target=_blank noopener+noreferrer pairs and referrer policy."
    },
    {
      "name": "portfolio_external_link_cli.py",
      "dir": "../scripts",
      "wave_tag": "W278",
      "lines": 566,
      "bytes": 23927,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 ../scripts/portfolio_external_link_cli.py --root site --json-out /tmp/w278.json",
      "purpose": "Audits external anchors, rel/scheme histograms, and dynamic JS links."
    },
    {
      "name": "img_aspect_ratio_drift_cli.py",
      "dir": "../scripts",
      "wave_tag": "W162",
      "lines": 761,
      "bytes": 32604,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 ../scripts/img_aspect_ratio_drift_cli.py --root site --json /tmp/w162.json --quiet",
      "purpose": "Detects intrinsic-vs-declared aspect-ratio drift in picture/srcset images."
    },
    {
      "name": "check_video_meta_parity.py",
      "dir": "scripts",
      "wave_tag": "W141+W401",
      "lines": 1105,
      "bytes": 49085,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 scripts/check_video_meta_parity.py --json",
      "purpose": "Checks og:video, twitter, poster, sitemap video metadata, manifest mp4/poster keys, and index.html VideoObject JSON-LD parity; reports the explainer backlog census."
    },
    {
      "name": "check_video_poster_caption_parity.py",
      "dir": "scripts",
      "wave_tag": "repo",
      "lines": 348,
      "bytes": 13846,
      "rc": 2,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_video_poster_caption_parity.py --json",
      "purpose": "Audits 16:9 poster/video aspect parity, dims, and captions declarations."
    },
    {
      "name": "audit_video_manifest_faststart.py",
      "dir": "scripts",
      "wave_tag": "repo",
      "lines": 305,
      "bytes": 11978,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 scripts/audit_video_manifest_faststart.py --json",
      "purpose": "Verifies manifest freshness, VideoObject count, and MP4 faststart moov atom."
    },
    {
      "name": "check_video_sitemap.py",
      "dir": "scripts",
      "wave_tag": "W325",
      "lines": 284,
      "bytes": 10852,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 scripts/check_video_sitemap.py --json",
      "purpose": "Validates Google video-sitemap XML schema and manifest URL coverage."
    },
    {
      "name": "check_poster_budgets.py",
      "dir": "scripts",
      "wave_tag": "repo",
      "lines": 333,
      "bytes": 12789,
      "rc": 2,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_poster_budgets.py --json",
      "purpose": "Audits WebP poster 64 KiB byte budgets and 16:9 aspect compliance."
    },
    {
      "name": "check_social_card_image_assets.py",
      "dir": "scripts",
      "wave_tag": "repo",
      "lines": 525,
      "bytes": 21036,
      "rc": 2,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_social_card_image_assets.py --json",
      "purpose": "Decodes og:image/twitter:image dimensions and summary_large_image ratios."
    },
    {
      "name": "check_social_card_parity.py",
      "dir": "scripts",
      "wave_tag": "W170",
      "lines": 250,
      "bytes": 9478,
      "rc": 2,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_social_card_parity.py --json /tmp/scp.json --quiet",
      "purpose": "Compares OpenGraph and Twitter title, description, and image tags."
    },
    {
      "name": "check_og_canonical_parity.py",
      "dir": "scripts",
      "wave_tag": "W327",
      "lines": 424,
      "bytes": 17562,
      "rc": 2,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_og_canonical_parity.py --json /tmp/ogc.json",
      "purpose": "Audits <title>/og:title, descriptions, canonicals, and sitemap alignment."
    },
    {
      "name": "check_third_party_origins.py",
      "dir": "scripts",
      "wave_tag": "W172",
      "lines": 300,
      "bytes": 12883,
      "rc": 0,
      "status": "CLEAN",
      "cmd": "python3 scripts/check_third_party_origins.py --json /tmp/tpo.json --quiet",
      "purpose": "Detects external script/font/stylesheet origins and missing CSP meta."
    },
    {
      "name": "check_leak_hygiene.py",
      "dir": "scripts",
      "wave_tag": "W384",
      "lines": 115,
      "bytes": 4309,
      "rc": 1,
      "status": "FINDINGS",
      "cmd": "python3 scripts/check_leak_hygiene.py --json",
      "purpose": "Scans reports/ artifacts for local home paths and leak patterns (L1)."
    }
  ],
  "video_caption": {
    "w163_verdict": "WARN",
    "w163_census": {
      "audios": 0,
      "label_language_detections": 0,
      "media_elements": 56,
      "media_with_language_track": 0,
      "media_without_language_track": 56,
      "pages": 122,
      "tracks": 0,
      "tracks_by_state": {
        "captions": 0,
        "chapters": 0,
        "descriptions": 0,
        "metadata": 0,
        "subtitles": 0
      },
      "tracks_orphan": 0,
      "tracks_with_default": 0,
      "videos": 56
    },
    "w163_findings_by_code": {
      "A1": 0,
      "A2": 56,
      "A3": 0,
      "E1": 0,
      "E2": 0,
      "E3": 0,
      "E4": 0
    },
    "w163_pages_count": 36,
    "w163_pages": [
      {
        "page": "index.html",
        "videos": 15,
        "code": "A2",
        "detail": "15 <video> element(s) without <track> captions"
      },
      {
        "page": "architecture-map.html",
        "videos": 4,
        "code": "A2",
        "detail": "4 <video> element(s) without <track> captions"
      },
      {
        "page": "mcp-firewall-scan-walkthrough.html",
        "videos": 2,
        "code": "A2",
        "detail": "2 <video> element(s) without <track> captions"
      },
      {
        "page": "meta-mcp-tool-discovery-firewall.html",
        "videos": 2,
        "code": "A2",
        "detail": "2 <video> element(s) without <track> captions"
      },
      {
        "page": "otel-genai-trace-silent-zombie.html",
        "videos": 2,
        "code": "A2",
        "detail": "2 <video> element(s) without <track> captions"
      },
      {
        "page": "adversarial-guardrail-rag-eval.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "agent-zombie-trace-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "coding-rl-verifiable-rewards-eval.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "cua-ruler-bench-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "eval-benchmark-reproducibility.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "eval-monitor-studio.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "eval-pipeline-production.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "h3-video-eval-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "jepa-occlusion-probe-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "jepa-world-model-latent-prediction-eval.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "judge-drift-check-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "judge-drift-kappa-demo.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "kv-slo-simulator.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "lora-eval-on-domain-corpus.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "multi-agent-falsification-gates.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "oss-tools-hub.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "rag-attack-matrix.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "rag-injection-fuzz-walkthrough.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "safety-eval-pipeline.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "test-time-compute-verifier-eval.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      },
      {
        "page": "videos.html",
        "videos": 1,
        "code": "A2",
        "detail": "1 <video> element(s) without <track> captions"
      }
    ],
    "meta_parity": {
      "rc": 2,
      "files": 122,
      "manifest_entries": 24,
      "pages_with_og_video": 25,
      "sitemap_video_blocks": 24,
      "by_kind": {
        "og_image_mismatch": 2,
        "twitter_image_mismatch": 2
      },
      "violations_total": 4,
      "violations": [
        {
          "file": "index.html",
          "line": 13,
          "kind": "og_image_mismatch",
          "detail": "og:image 'https://jonathonhendersonphd.com/media/social/og/index.png' != video poster https://jonathonhendersonphd.com/media/videos/hero-project-overview-30s.webp"
        },
        {
          "file": "index.html",
          "line": 26,
          "kind": "twitter_image_mismatch",
          "detail": "twitter:image 'https://jonathonhendersonphd.com/media/social/og/index.png' != video poster https://jonathonhendersonphd.com/media/videos/hero-project-overview-30s.webp"
        },
        {
          "file": "mcp-firewall-scan-walkthrough.html",
          "line": 13,
          "kind": "og_image_mismatch",
          "detail": "og:image 'https://jonathonhendersonphd.com/media/social/og/mcp-firewall-scan-walkthrough.png' != video poster https://jonathonhendersonphd.com/media/videos/mcp-firewall-scan-h3-hook-12s.webp"
        },
        {
          "file": "mcp-firewall-scan-walkthrough.html",
          "line": 26,
          "kind": "twitter_image_mismatch",
          "detail": "twitter:image 'https://jonathonhendersonphd.com/media/social/og/mcp-firewall-scan-walkthrough.png' != video poster https://jonathonhendersonphd.com/media/videos/mcp-firewall-scan-h3-hook-12s.webp"
        }
      ]
    },
    "poster_caption_parity": {
      "rc": 2,
      "entries": 24,
      "counts": {
        "video_aspect_off_16x9": 0,
        "poster_aspect_off_16x9": 0,
        "poster_video_aspect_mismatch": 0,
        "dims_missing": 48,
        "captions_field_missing": 24,
        "captions_file_missing": 0,
        "captions_unusable": 0,
        "captions_kind_not_captions": 0
      },
      "findings_total": 72,
      "advisories_total": 0
    },
    "faststart": {
      "rc": 0,
      "clean": true,
      "entries": 24,
      "videoobjects": 25,
      "findings_total": 0
    },
    "video_sitemap": {
      "rc": 0,
      "coverage": "24/24",
      "fatal": false,
      "url_entries": 114,
      "video_entries": 24,
      "manifest_entries": 24,
      "findings_total": 0
    },
    "poster_budgets": {
      "rc": 2,
      "max_poster_bytes": 65536,
      "aspect_rel_tol": 0.01,
      "findings_total": 1,
      "total_bytes": 910728,
      "max_bytes": 51672,
      "min_bytes": 25130,
      "entries": [
        {
          "slug": "hero-project-overview-30s",
          "poster": "hero-project-overview-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 31400,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "cs16-cua-grounding-30s",
          "poster": "cs16-cua-grounding-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 35202,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "eval-benchmark-reproducibility-30s",
          "poster": "eval-benchmark-reproducibility-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 33570,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "eval-pipeline-production-30s",
          "poster": "eval-pipeline-production-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 34954,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "lora-eval-on-domain-corpus-30s",
          "poster": "lora-eval-on-domain-corpus-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 33306,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "test-time-compute-memory-eval-30s",
          "poster": "test-time-compute-memory-eval-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 32592,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "test-time-compute-verifier-eval-30s",
          "poster": "test-time-compute-verifier-eval-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 32902,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s",
          "poster": "adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 37066,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "unified-kv-vulkan-inference-recovery-30s",
          "poster": "unified-kv-vulkan-inference-recovery-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 32920,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "rdna4-moe-speculative-inference-failover-30s",
          "poster": "rdna4-moe-speculative-inference-failover-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 35140,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "zero-flicker-viseme-motion-graph-avatar-30s",
          "poster": "zero-flicker-viseme-motion-graph-avatar-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 25130,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "streaming-voice-vision-taint-a11y-verification-30s",
          "poster": "streaming-voice-vision-taint-a11y-verification-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 31226,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "qwen4-3toad-mtp-cache-agent914-30s",
          "poster": "qwen4-3toad-mtp-cache-agent914-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 38156,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s",
          "poster": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 37298,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "jepa-world-model-latent-prediction-eval-30s",
          "poster": "jepa-world-model-latent-prediction-eval-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 36748,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "adversarial-guardrail-rag-eval-30s",
          "poster": "adversarial-guardrail-rag-eval-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 43446,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "coding-rl-verifiable-rewards-eval-30s",
          "poster": "coding-rl-verifiable-rewards-eval-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 43970,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "eval-monitor-studio-30s",
          "poster": "eval-monitor-studio-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 41812,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "safety-eval-pipeline-30s",
          "poster": "safety-eval-pipeline-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 43180,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "meta-mcp-tool-discovery-firewall-30s",
          "poster": "meta-mcp-tool-discovery-firewall-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 51420,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "multi-agent-falsification-gates-30s",
          "poster": "multi-agent-falsification-gates-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 51672,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "otel-genai-trace-silent-zombie-30s",
          "poster": "otel-genai-trace-silent-zombie-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 46886,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        },
        {
          "slug": "mcp-firewall-scan-h3-hook-12s",
          "poster": "mcp-firewall-scan-h3-hook-12s.webp",
          "width": 832,
          "height": 480,
          "ratio": 1.7333,
          "aspect_drift_pct": 2.5,
          "bytes": 37040,
          "budget_ok": true,
          "aspect_ok": false,
          "parity_ok": true,
          "findings": [
            "aspect_off_16x9"
          ]
        },
        {
          "slug": "jepa-vs-llm-eval-translation-matrix-30s",
          "poster": "jepa-vs-llm-eval-translation-matrix-30s.webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "aspect_drift_pct": 0.0,
          "bytes": 43692,
          "budget_ok": true,
          "aspect_ok": true,
          "parity_ok": true,
          "findings": []
        }
      ]
    }
  },
  "og_social": {
    "w310_rc": 0,
    "w310_census": {
      "abs_https_pages": 121,
      "canonical_dup_pages": 0,
      "canonical_pages": 121,
      "fragment_pages": 0,
      "og_both_pages": 0,
      "og_dup_pages": 0,
      "og_name_only_pages": 0,
      "og_prop_pages": 121,
      "og_url_pages": 121,
      "pages": 122,
      "session_pages": 0,
      "tracking_pages": 0,
      "twitter_pages": 0,
      "unparseable_pages": 0
    },
    "w310_totals": {
      "advisories": 0,
      "errors": 0,
      "findings": 0,
      "pages_with_findings": 0
    },
    "w310_law_counts": {
      "name_only_property_drift": 0,
      "og_url_canonical_mismatch": 0,
      "og_url_degenerate_origin": 0,
      "og_url_has_fragment": 0,
      "og_url_insecure_scheme": 0,
      "og_url_missing": 0,
      "og_url_not_absolute": 0,
      "og_url_not_self_derived": 0,
      "og_url_tracking_param": 0,
      "twitter_url_shadows_conflict": 0
    },
    "w310_value_classes": {
      "https_ok": 121
    },
    "w310_og_url_hosts": {
      "jonathonhendersonphd.com": 121
    },
    "og_canonical_parity": {
      "rc": 2,
      "pages_audited": 122,
      "sitemap_locs": 114,
      "total_findings": 140,
      "counts_by_kind": {
        "og_title_parity_mismatch": 77,
        "og_description_parity_mismatch": 52,
        "canonical_not_in_sitemap": 7,
        "og_title_missing": 1,
        "og_description_missing": 1,
        "canonical_missing": 1,
        "og_image_missing": 1
      },
      "clean": false,
      "notable": [
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "judge-drift-rubric-tiebreak-explorer.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/judge-drift-rubric-tiebreak-explorer.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "kv-slo-cliff-explorer.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/kv-slo-cliff-explorer.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/oss-tools/rag-injection-fuzz/rag-attack-matrix.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "oss-tools/status.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/oss-tools/status.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P1",
          "kind": "og_title_missing",
          "page": "page.html",
          "detail": "no og:title meta tag"
        },
        {
          "source": "og-canonical",
          "law": "P2",
          "kind": "og_description_missing",
          "page": "page.html",
          "detail": "no og:description meta tag"
        },
        {
          "source": "og-canonical",
          "law": "P3",
          "kind": "canonical_missing",
          "page": "page.html",
          "detail": "no link rel=canonical tag"
        },
        {
          "source": "og-canonical",
          "law": "P5",
          "kind": "og_image_missing",
          "page": "page.html",
          "detail": "no og:image meta tag"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "print-checklist.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/print-checklist.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "rag-fuzz-multiturn-demo.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/rag-fuzz-multiturn-demo.html' absent from the sitemap loc set"
        },
        {
          "source": "og-canonical",
          "law": "P4",
          "kind": "canonical_not_in_sitemap",
          "page": "ztb-flame.html",
          "detail": "canonical 'https://jonathonhendersonphd.com/ztb-flame.html' absent from the sitemap loc set"
        }
      ]
    },
    "social_card_parity": {
      "rc": 2,
      "scanned": 113,
      "skipped": [
        "page.html"
      ],
      "total_findings": 83,
      "by_law": {
        "T1 twitter_title_missing": 11,
        "T2 twitter_title_mismatch": 27,
        "T3 twitter_description_mismatch": 34,
        "T4 twitter_image_missing": 11
      },
      "samples": [
        {
          "source": "social-parity",
          "law": "T2 twitter_title_mismatch",
          "kind": "twitter_title_mismatch",
          "page": "a11y-landmark-motion-lab.html",
          "detail": "T2 twitter_title_mismatch: og='A11y Landmark, Focus-Order, Motion, SVG & Print-Parity Lab' twitter='A11y Landmark, Focus-Order, Motion, SVG & Print-Parity Lab \u2014 AI Eval Portfolio'"
        },
        {
          "source": "social-parity",
          "law": "T3 twitter_description_mismatch",
          "kind": "twitter_description_mismatch",
          "page": "a11y-landmark-motion-lab.html",
          "detail": "T3 twitter_description_mismatch: og='Offline zero-CDN inline-SVG WCAG 2.2 AA & @media print workbench uniting 11 reports/*.json audits (6 site-audit + 5 synthetic, N = 1,076) and 8"
        },
        {
          "source": "social-parity",
          "law": "T2 twitter_title_mismatch",
          "kind": "twitter_title_mismatch",
          "page": "agent-safety-lab.html",
          "detail": "T2 twitter_title_mismatch: og='Agent Tool-Use & Safety Guardrail Eval Lab' twitter='Agent Tool-Use & Safety Guardrail Eval Lab \u2014 AI Eval Portfolio'"
        },
        {
          "source": "social-parity",
          "law": "T3 twitter_description_mismatch",
          "kind": "twitter_description_mismatch",
          "page": "agent-safety-lab.html",
          "detail": "T3 twitter_description_mismatch: og='Four zero-CDN inline-SVG labs derived from 8 committed runs/ fixtures: schema repair & violation matrix, refusal-helpfulness frontier, attack-s"
        },
        {
          "source": "social-parity",
          "law": "T2 twitter_title_mismatch",
          "kind": "twitter_title_mismatch",
          "page": "agent-trajectory-lab.html",
          "detail": "T2 twitter_title_mismatch: og='Agent Trajectory, Tool-Call Funnel & Focus-Trap Lab' twitter='Agent Trajectory & Focus-Trap Lab \u2014 AI Eval Portfolio'"
        },
        {
          "source": "social-parity",
          "law": "T3 twitter_description_mismatch",
          "kind": "twitter_description_mismatch",
          "page": "agent-trajectory-lab.html",
          "detail": "T3 twitter_description_mismatch: og='Four zero-CDN inline-SVG workbenches from 12 committed runs/ synthetic artifacts: step-budget waterfall with max-step cap slider, tool-call fun"
        },
        {
          "source": "social-parity",
          "law": "T1 twitter_title_missing",
          "kind": "twitter_title_missing",
          "page": "agent-zombie-trace-walkthrough.html",
          "detail": "T1 twitter_title_missing"
        },
        {
          "source": "social-parity",
          "law": "T1 twitter_title_missing",
          "kind": "twitter_title_missing",
          "page": "agent-zombie-trace-waterfall-demo.html",
          "detail": "T1 twitter_title_missing"
        },
        {
          "source": "social-parity",
          "law": "T4 twitter_image_missing",
          "kind": "twitter_image_missing",
          "page": "agent-zombie-trace-waterfall-demo.html",
          "detail": "T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp'"
        },
        {
          "source": "social-parity",
          "law": "T2 twitter_title_mismatch",
          "kind": "twitter_title_mismatch",
          "page": "asset-budget-citation-lab.html",
          "detail": "T2 twitter_title_mismatch: og='Asset Byte-Budget, Srcset, Manifest & Benchmark Citation Lab' twitter='Asset Budget, Srcset, Manifest & Citation Lab \u2014 AI Eval Portfolio'"
        },
        {
          "source": "social-parity",
          "law": "T3 twitter_description_mismatch",
          "kind": "twitter_description_mismatch",
          "page": "asset-budget-citation-lab.html",
          "detail": "T3 twitter_description_mismatch: og='Offline zero-CDN inline-SVG lab uniting 11 reports/*.json audits (10 site-audit + 1 unpaired snapshot, N = 1,010) and 8 copy-only l3-portfolio/"
        },
        {
          "source": "social-parity",
          "law": "T4 twitter_image_missing",
          "kind": "twitter_image_missing",
          "page": "audit-scope-estimator.html",
          "detail": "T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/reel-poster.webp'"
        },
        {
          "source": "social-parity",
          "law": "T1 twitter_title_missing",
          "kind": "twitter_title_missing",
          "page": "cua-ruler-bench-walkthrough.html",
          "detail": "T1 twitter_title_missing"
        },
        {
          "source": "social-parity",
          "law": "T4 twitter_image_missing",
          "kind": "twitter_image_missing",
          "page": "eval-cost-estimator.html",
          "detail": "T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/reel-poster.webp'"
        },
        {
          "source": "social-parity",
          "law": "T1 twitter_title_missing",
          "kind": "twitter_title_missing",
          "page": "h3-clip-showcase.html",
          "detail": "T1 twitter_title_missing"
        },
        {
          "source": "social-parity",
          "law": "T4 twitter_image_missing",
          "kind": "twitter_image_missing",
          "page": "h3-clip-showcase.html",
          "detail": "T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp'"
        }
      ]
    },
    "social_card_assets": {
      "rc": 2,
      "clean": false,
      "pages_scanned": 113,
      "assets_judged": 215,
      "distinct_assets": 70,
      "findings_total": 121,
      "by_law": {
        "A8 ratio_off": 121
      },
      "by_advisory": {
        "B1 declared_dims_missing": 66
      },
      "dim_buckets": {
        "1280x720": 120,
        "1200x630": 94,
        "1280x704": 1
      },
      "samples": [
        {
          "asset": "media/videos/multi-agent-falsification-gates-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 51672,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/meta-mcp-tool-discovery-firewall-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 51420,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/otel-genai-trace-silent-zombie-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 46886,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/hooks/h3-video-eval-hook-12s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 46720,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/coding-rl-verifiable-rewards-eval-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 43970,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 43692,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/adversarial-guardrail-rag-eval-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 43446,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/safety-eval-pipeline-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 43180,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/eval-monitor-studio-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 41812,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 37066,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/jepa-world-model-latent-prediction-eval-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 36748,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/hooks/cua-ruler-bench-hook-12s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 36568,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/cs16-cua-grounding-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 35202,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/rdna4-moe-speculative-inference-failover-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 35140,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/eval-pipeline-production-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 34954,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/eval-benchmark-reproducibility-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 33570,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/lora-eval-on-domain-corpus-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 33306,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/test-time-compute-verifier-eval-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 32902,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/reel-poster.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 32734,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/test-time-compute-memory-eval-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 32592,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/hero-project-overview-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 31400,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp",
          "format": "webp",
          "width": 1280,
          "height": 720,
          "ratio": 1.7778,
          "bytes": 25130,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/agent_zombie_trace_looping_corridor_hook.webp",
          "format": "webp",
          "width": 1280,
          "height": 704,
          "ratio": 1.8182,
          "bytes": 10624,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/og/oss-tools-hub.png",
          "format": "png",
          "width": 1200,
          "height": 630,
          "ratio": 1.9048,
          "bytes": 332455,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/og/mcp-firewall-scan-walkthrough.png",
          "format": "png",
          "width": 1200,
          "height": 630,
          "ratio": 1.9048,
          "bytes": 330266,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/og/rag-grounding-lab.png",
          "format": "png",
          "width": 1200,
          "height": 630,
          "ratio": 1.9048,
          "bytes": 176231,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/og/agent-safety-lab.png",
          "format": "png",
          "width": 1200,
          "height": 630,
          "ratio": 1.9048,
          "bytes": 125609,
          "reason": "ok",
          "surface": "og:image"
        },
        {
          "asset": "media/social/og/case-study-taxonomy-lab.png",
          "format": "png",
          "width": 1200,
          "height": 630,
          "ratio": 1.9048,
          "bytes": 120027,
          "reason": "ok",
          "surface": "og:image"
        }
      ]
    }
  },
  "external_links": {
    "w309_rc": 1,
    "w309_counts": {
      "A1": 0,
      "A2": 0,
      "A3": 0,
      "A4": 0,
      "A5": 0,
      "E1": 0,
      "E2": 213
    },
    "w309_totals": {
      "pages": 122,
      "anchors": 2333,
      "blank_total": 213,
      "blank_external": 213,
      "blank_same_site": 0,
      "full_pair": 0,
      "noreferrer_only": 0,
      "inert_href": 16,
      "pages_with_live_meta": 0,
      "placeholders": 166
    },
    "w309_top_pages": [
      {
        "page": "site/proof-matrix.html",
        "e2_count": 33
      },
      {
        "page": "site/index.html",
        "e2_count": 21
      },
      {
        "page": "site/audit.html",
        "e2_count": 12
      },
      {
        "page": "site/audit-sample-deliverable.html",
        "e2_count": 10
      },
      {
        "page": "site/audit-sow.html",
        "e2_count": 9
      },
      {
        "page": "site/agent-index.html",
        "e2_count": 8
      },
      {
        "page": "site/interview-mode.html",
        "e2_count": 8
      },
      {
        "page": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "e2_count": 5
      },
      {
        "page": "site/meta-mcp-tool-discovery-firewall.html",
        "e2_count": 5
      },
      {
        "page": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "e2_count": 4
      },
      {
        "page": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "e2_count": 4
      },
      {
        "page": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "e2_count": 4
      },
      {
        "page": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "e2_count": 4
      },
      {
        "page": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "e2_count": 4
      }
    ],
    "w309_hosts": [
      {
        "host": "github.com",
        "count": 212
      },
      {
        "host": "syntheticlabs.xyz",
        "count": 1
      }
    ],
    "w278_rc": 0,
    "w278_verdict": "WARN",
    "w278_pages": 122,
    "w278_external_anchors": 291,
    "w278_blank_links": 213,
    "w278_blank_guarded": 213,
    "w278_findings_by_code": {
      "J3": 4
    },
    "w278_rel_histogram": {
      "next": 6,
      "noopener": 213,
      "prev": 6
    },
    "w278_scheme_histogram": {
      "https": 295,
      "mailto": 16,
      "relative": 2126
    },
    "w278_j3_advisories": [
      {
        "page": "architecture-map.html",
        "line": 346,
        "code": "J3",
        "law": "inline_dynamic_anchor_site",
        "detail": "anchor constructed in script; static tag audits cannot see its rel"
      },
      {
        "page": "architecture-map.html",
        "line": 355,
        "code": "J3",
        "law": "inline_dynamic_anchor_site",
        "detail": "anchor constructed in script; static tag audits cannot see its rel"
      },
      {
        "page": "architecture-map.html",
        "line": 391,
        "code": "J3",
        "law": "inline_dynamic_anchor_site",
        "detail": "anchor constructed in script; static tag audits cannot see its rel"
      },
      {
        "page": "audit-sow.html",
        "line": 1061,
        "code": "J3",
        "law": "inline_dynamic_anchor_site",
        "detail": "anchor constructed in script; static tag audits cannot see its rel"
      }
    ],
    "third_party_origins": {
      "rc": 0,
      "scanned": 113,
      "skipped": [
        "page.html"
      ],
      "findings_total": 0,
      "advisories_total": 113,
      "csp_meta_true": 0,
      "third_party_origins_count": 0,
      "allowed": [
        "jonathonhendersonphd.com",
        "www.jonathonhendersonphd.com"
      ]
    },
    "leak_hygiene": {
      "rc": 1,
      "clean": false,
      "findings_total": 81,
      "distinct_files": 33,
      "by_law": {
        "L1": 81
      },
      "redacted_pattern": "~/ (home-path prefix redacted in this bundle)",
      "top_files": [
        {
          "file": "word-budget-reading-time-2026-12-24.json",
          "count": 14,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "word-budget-reading-time-audit.json",
          "count": 14,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "chapter-cue-audit.json",
          "count": 9,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "chapter-cue-audit.md",
          "count": 9,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "asset-budget-linter-2026-12-24.json",
          "count": 3,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "asset-budget-linter-audit.json",
          "count": 3,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "og-canonical-parity-audit.json",
          "count": 2,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "og-canonical-parity-audit.md",
          "count": 2,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "asset-budget-baseline.json",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "color-token-contrast-audit-2026-12-24.json",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "color-token-contrast-audit-2026-12-24.md",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "docs-link-heading-audit-2026-12-24.json",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "favicon-link-parity-2026-12-24.json",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "favicon-link-parity-2026-12-24.md",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        },
        {
          "file": "feed-site-parity-2026-12-24.json",
          "count": 1,
          "law": "L1",
          "detail": "Redacted home-path pattern in committed reports/ artifact"
        }
      ]
    }
  },
  "aspect_drift": {
    "w162_rc": 0,
    "w162_tolerance_pct": 1.0,
    "w162_census": {
      "html_files_scanned": 122,
      "imgs_total": 109,
      "imgs_plain_not_claimed": 109,
      "imgs_fit_exempt": 0,
      "imgs_audited": 0,
      "picture_imgs": 0,
      "srcset_declarations": 0,
      "source_tags": 0,
      "candidates_decoded": 0,
      "refs_external_S1": 0,
      "refs_undecodable_S2": 0,
      "refs_local_missing": 0
    },
    "w162_errors_total": 0,
    "w162_advisories_total": 0,
    "honest_limit": "All 109 <img> tags in site/ are plain static images without srcset or <picture> declarations, so W162 reports imgs_audited = 0. The interactive simulator below evaluates real committed poster (24) and social/OG card (6 representative) dimensions against 16:9 and OG 1200x630 targets.",
    "sim_assets": [
      {
        "name": "hero-project-overview-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 31400,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "cs16-cua-grounding-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 35202,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "eval-benchmark-reproducibility-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 33570,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "eval-pipeline-production-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 34954,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "lora-eval-on-domain-corpus-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 33306,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "test-time-compute-memory-eval-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 32592,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "test-time-compute-verifier-eval-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 32902,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 37066,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "unified-kv-vulkan-inference-recovery-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 32920,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "rdna4-moe-speculative-inference-failover-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 35140,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "zero-flicker-viseme-motion-graph-avatar-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 25130,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "streaming-voice-vision-taint-a11y-verification-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 31226,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "qwen4-3toad-mtp-cache-agent914-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 38156,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 37298,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "jepa-world-model-latent-prediction-eval-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 36748,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "adversarial-guardrail-rag-eval-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 43446,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "coding-rl-verifiable-rewards-eval-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 43970,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "eval-monitor-studio-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 41812,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "safety-eval-pipeline-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 43180,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "meta-mcp-tool-discovery-firewall-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 51420,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "multi-agent-falsification-gates-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 51672,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "otel-genai-trace-silent-zombie-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 46886,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "mcp-firewall-scan-h3-hook-12s.webp",
        "group": "video-poster",
        "width": 832,
        "height": 480,
        "bytes": 37040,
        "ratio": 1.7333,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 2.5,
        "drift_og_pct": 9.0,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "jepa-vs-llm-eval-translation-matrix-30s.webp",
        "group": "video-poster",
        "width": 1280,
        "height": 720,
        "bytes": 43692,
        "ratio": 1.7778,
        "target_label": "16:9 (1.7778)",
        "drift_16x9_pct": 0.0,
        "drift_og_pct": 6.67,
        "source": "check_poster_budgets.py"
      },
      {
        "name": "agent_zombie_trace_looping_corridor_hook.webp",
        "group": "social-card",
        "width": 1280,
        "height": 704,
        "bytes": 10624,
        "ratio": 1.8182,
        "target_label": "summary_large_image",
        "drift_16x9_pct": 2.27,
        "drift_og_pct": 4.55,
        "source": "check_social_card_image_assets.py"
      },
      {
        "name": "svg-css-print-a11y-lab.png",
        "group": "og-card",
        "width": 1200,
        "height": 630,
        "bytes": 71587,
        "ratio": 1.9048,
        "target_label": "OG 1200x630 (1.9048)",
        "drift_16x9_pct": 7.14,
        "drift_og_pct": 0.0,
        "source": "check_social_card_image_assets.py"
      },
      {
        "name": "og-cue-sheet-js-budget-lab.png",
        "group": "og-card",
        "width": 1200,
        "height": 630,
        "bytes": 71943,
        "ratio": 1.9048,
        "target_label": "OG 1200x630 (1.9048)",
        "drift_16x9_pct": 7.14,
        "drift_og_pct": 0.0,
        "source": "check_social_card_image_assets.py"
      },
      {
        "name": "crawl-canonical-jsonld-lab.png",
        "group": "og-card",
        "width": 1200,
        "height": 630,
        "bytes": 68000,
        "ratio": 1.9048,
        "target_label": "OG 1200x630 (1.9048)",
        "drift_16x9_pct": 7.14,
        "drift_og_pct": 0.0,
        "source": "check_social_card_image_assets.py"
      },
      {
        "name": "videos.png",
        "group": "og-card",
        "width": 1200,
        "height": 630,
        "bytes": 97463,
        "ratio": 1.9048,
        "target_label": "OG 1200x630 (1.9048)",
        "drift_16x9_pct": 7.14,
        "drift_og_pct": 0.0,
        "source": "check_social_card_image_assets.py"
      },
      {
        "name": "media-video-qa-lab.png",
        "group": "og-card",
        "width": 1200,
        "height": 630,
        "bytes": 64000,
        "ratio": 1.9048,
        "target_label": "OG 1200x630 (1.9048)",
        "drift_16x9_pct": 7.14,
        "drift_og_pct": 0.0,
        "source": "check_social_card_image_assets.py"
      }
    ]
  }
};
