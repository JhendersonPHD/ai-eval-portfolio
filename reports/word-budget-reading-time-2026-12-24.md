# Case-study visible-word & reading-time budget audit (W252)

```
pages=6 prose_words=9919 code=2187 chrome=686 avg-min=42 | findings=1 advisories=6 (median prose 1506)
```

|page|prose|code|chrome|scan 200|avg 238|tech 175|claim|
|---|---|---|---|---|---|---|---|
|qwen4-3toad-mtp-cache-agent914|2952|468|58|15|12|18|—|
|rdna4-moe-speculative-inference-failover|1437|453|161|7|6|10|—|
|realtime-multimodal-agent-chat-and-fleet-orchestration|988|58|56|5|4|6|—|
|streaming-voice-vision-taint-a11y-verification|1575|491|141|8|7|10|—|
|unified-kv-vulkan-inference-recovery|1156|232|132|6|5|7|—|
|zero-flicker-viseme-motion-graph-avatar|1811|485|138|9|8|12|—|

## Findings (rc 2)
- **B2_over_word_budget** `qwen4-3toad-mtp-cache-agent914.html` — prose words 2952 > budget 2500 (12 min at avg band)

## Advisories
- A2_no_reading_time_claim `qwen4-3toad-mtp-cache-agent914.html` — no published 'N min read' claim (avg 12 min)
- A2_no_reading_time_claim `rdna4-moe-speculative-inference-failover.html` — no published 'N min read' claim (avg 6 min)
- A2_no_reading_time_claim `realtime-multimodal-agent-chat-and-fleet-orchestration.html` — no published 'N min read' claim (avg 4 min)
- A2_no_reading_time_claim `streaming-voice-vision-taint-a11y-verification.html` — no published 'N min read' claim (avg 7 min)
- A2_no_reading_time_claim `unified-kv-vulkan-inference-recovery.html` — no published 'N min read' claim (avg 5 min)
- A2_no_reading_time_claim `zero-flicker-viseme-motion-graph-avatar.html` — no published 'N min read' claim (avg 8 min)

Rates: scan 200 / avg 238 wpm (Brysbaert & Duñabeitia 2019, 190 studies, 18,573 participants, non-fiction) / technical 175 wpm prose+0.5×code. Rayner et al. 2016: no comprehension-preserving rate >~500 wpm. Bands integerized half-up.
