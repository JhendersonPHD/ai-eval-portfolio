# inline svg viewBox-vs-box aspect (W213)

schema `l3-portfolio/svg-viewbox-aspect/v1` v1.0.0 · read-only stdlib · letterbox (F1), distortion (F2), collapse (F3), slice-cover advisory (A1), style-override advisory (A2)

|census|value|
|---|---|
|both_abs_box|70|
|inline_svgs|212|
|one_axis_box|128|
|par_none|0|
|par_slice|0|
|relative_box|8|
|style_box|8|
|viewbox_ok|206|
|viewbox_unparseable|6|

**Findings:** 0  |  **Advisories:** 8  |  **rc:** 0

- (A2) site/case-studies/qwen4-3toad-mtp-cache-agent914.html:624 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/case-studies/rdna4-moe-speculative-inference-failover.html:440 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:224 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/case-studies/streaming-voice-vision-taint-a11y-verification.html:441 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/case-studies/unified-kv-vulkan-inference-recovery.html:389 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/case-studies/zero-flicker-viseme-motion-graph-avatar.html:451 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
- (A2) site/eval-reproduction-guide.html:86 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto, width:100%) vs attr(100% x auto)
- (A2) site/pass-at-k-confidence-bands.html:103 inline style width/height overrides the attribute box (CSS precedence); aspect laws judged on the style box: style(height:auto) vs attr(480 x auto)
