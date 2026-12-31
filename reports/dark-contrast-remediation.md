# WCAG AA/AAA contrast audit + nearest passing hex — `l3-portfolio/dark-contrast-remediation/v1`

Files: `site/landing.css`

rc: 1 · require AAA: False

Thresholds: text AA 4.5 / AAA 7.0 · large-text AA 3.0 / AAA 4.5 · non-text AA 3.0 (SC 1.4.3, 1.4.6, 1.4.11)

|census|value|
|---|---:|
|advisories|31|
|backdrop_blocked_aaa|0|
|below_aa|32|
|below_aaa|31|
|conditional_token_overrides|0|
|errors|32|
|pairs_audited|100|
|pairs_judged|100|
|ratio_max|19.087|
|ratio_min|1.139|
|remediated|49|
|themes|2|
|translucent_backdrops|0|

## Pairs

|id|theme|role|fg|bg|ratio|AA|AAA|fix|ΔE|
|---|---|---|---|---|---:|---|---|---|---:|
|chip-am|dark|text|#f7b955|#f7b95521|8.325|pass|pass|—|—|
|chip-cy|dark|text|#3ad6f2|#3ad6f221|8.323|pass|pass|—|—|
|chip-em|dark|text|#3ee0a8|#3ee0a824|8.337|pass|pass|—|—|
|d-line-bg|dark|non-text|#96b0d71a|#07090e|1.139|FAIL|—|rgba(150,176,215,0.51) → 3.04:1 (AA, alpha)|0.0000|
|d-line-panel|dark|non-text|#96b0d71a|#0e131c|1.175|FAIL|—|rgba(150,176,215,0.51) → 3.05:1 (AA, alpha)|0.0000|
|d-line-panel2|dark|non-text|#96b0d71a|#131a25|1.193|FAIL|—|rgba(150,176,215,0.51) → 3.02:1 (AA, alpha)|0.0000|
|t-am-bg|dark|text|#f7b955|#07090e|11.405|pass|pass|—|—|
|t-am-bg2|dark|text|#f7b955|#0a0e15|11.068|pass|pass|—|—|
|t-am-panel|dark|text|#f7b955|#0e131c|10.655|pass|pass|—|—|
|t-am-panel2|dark|text|#f7b955|#131a25|10.003|pass|pass|—|—|
|t-am-panel3|dark|text|#f7b955|#18202d|9.371|pass|pass|—|—|
|t-cy-bg|dark|text|#3ad6f2|#07090e|11.457|pass|pass|—|—|
|t-cy-bg2|dark|text|#3ad6f2|#0a0e15|11.118|pass|pass|—|—|
|t-cy-panel|dark|text|#3ad6f2|#0e131c|10.704|pass|pass|—|—|
|t-cy-panel2|dark|text|#3ad6f2|#131a25|10.049|pass|pass|—|—|
|t-cy-panel3|dark|text|#3ad6f2|#18202d|9.414|pass|pass|—|—|
|t-dim-bg|dark|text|#8f9eb7|#07090e|7.343|pass|pass|—|—|
|t-dim-bg2|dark|text|#8f9eb7|#0a0e15|7.126|pass|pass|—|—|
|t-dim-panel|dark|text|#8f9eb7|#0e131c|6.860|pass|fail|#90a0b9 → 7.01:1 (AAA)|0.0049|
|t-dim-panel2|dark|text|#8f9eb7|#131a25|6.440|pass|fail|#96a5be → 7.01:1 (AAA)|0.0214|
|t-dim-panel3|dark|text|#8f9eb7|#18202d|6.033|pass|fail|#9babc4 → 7.03:1 (AAA)|0.0403|
|t-em-bg|dark|text|#3ee0a8|#07090e|11.791|pass|pass|—|—|
|t-em-bg2|dark|text|#3ee0a8|#0a0e15|11.442|pass|pass|—|—|
|t-em-panel|dark|text|#3ee0a8|#0e131c|11.016|pass|pass|—|—|
|t-em-panel2|dark|text|#3ee0a8|#131a25|10.342|pass|pass|—|—|
|t-em-panel3|dark|text|#3ee0a8|#18202d|9.688|pass|pass|—|—|
|t-fg-bg|dark|text|#eef2f8|#07090e|17.727|pass|pass|—|—|
|t-fg-bg2|dark|text|#eef2f8|#0a0e15|17.203|pass|pass|—|—|
|t-fg-panel|dark|text|#eef2f8|#0e131c|16.562|pass|pass|—|—|
|t-fg-panel2|dark|text|#eef2f8|#131a25|15.548|pass|pass|—|—|
|t-fg-panel3|dark|text|#eef2f8|#18202d|14.565|pass|pass|—|—|
|t-fg2-bg|dark|text|#b9c5d8|#07090e|11.419|pass|pass|—|—|
|t-fg2-bg2|dark|text|#b9c5d8|#0a0e15|11.082|pass|pass|—|—|
|t-fg2-panel|dark|text|#b9c5d8|#0e131c|10.669|pass|pass|—|—|
|t-fg2-panel2|dark|text|#b9c5d8|#131a25|10.016|pass|pass|—|—|
|t-fg2-panel3|dark|text|#b9c5d8|#18202d|9.383|pass|pass|—|—|
|t-muted-bg|dark|text|#a0aec4|#07090e|8.864|pass|pass|—|—|
|t-muted-bg2|dark|text|#a0aec4|#0a0e15|8.602|pass|pass|—|—|
|t-muted-panel|dark|text|#a0aec4|#0e131c|8.281|pass|pass|—|—|
|t-muted-panel2|dark|text|#a0aec4|#131a25|7.775|pass|pass|—|—|
|t-muted-panel3|dark|text|#a0aec4|#18202d|7.283|pass|pass|—|—|
|u-line2-bg|dark|non-text|#96b0d72e|#07090e|1.329|FAIL|—|rgba(150,176,215,0.51) → 3.04:1 (AA, alpha)|0.0000|
|u-line2-panel|dark|non-text|#96b0d72e|#0e131c|1.386|FAIL|—|rgba(150,176,215,0.51) → 3.05:1 (AA, alpha)|0.0000|
|u-line2-panel2|dark|non-text|#96b0d72e|#131a25|1.411|FAIL|—|rgba(150,176,215,0.51) → 3.02:1 (AA, alpha)|0.0000|
|u-line3-bg|dark|non-text|#96b0d74c|#07090e|1.766|FAIL|—|rgba(150,176,215,0.51) → 3.04:1 (AA, alpha)|0.0000|
|u-line3-panel|dark|non-text|#96b0d74c|#0e131c|1.835|FAIL|—|rgba(150,176,215,0.51) → 3.05:1 (AA, alpha)|0.0000|
|u-line3-panel2|dark|non-text|#96b0d74c|#131a25|1.857|FAIL|—|rgba(150,176,215,0.51) → 3.02:1 (AA, alpha)|0.0000|
|u-ro-bg|dark|non-text|#ff7a8a|#07090e|7.969|pass|—|—|—|
|u-ro-panel|dark|non-text|#ff7a8a|#0e131c|7.445|pass|—|—|—|
|u-ro-panel2|dark|non-text|#ff7a8a|#131a25|6.990|pass|—|—|—|
|chip-am|light|text|#9a6408|#9a64081a|4.388|FAIL|fail|#986204 → 4.51:1 (AA)|0.0051|
|chip-cy|light|text|#0a7f9c|#0a7f9c1a|4.069|FAIL|fail|#007794 → 4.53:1 (AA)|0.0244|
|chip-em|light|text|#0b8f66|#0b8f661a|3.613|FAIL|fail|#007d58 → 4.55:1 (AA)|0.0537|
|d-line-bg|light|non-text|#101c301f|#eef1f6|1.270|FAIL|—|rgba(16,28,48,0.48) → 3.04:1 (AA, alpha)|0.0000|
|d-line-panel|light|non-text|#101c301f|#ffffff|1.276|FAIL|—|rgba(16,28,48,0.47) → 3.04:1 (AA, alpha)|0.0000|
|d-line-panel2|light|non-text|#101c301f|#f4f7fb|1.273|FAIL|—|rgba(16,28,48,0.48) → 3.08:1 (AA, alpha)|0.0000|
|t-am-bg|light|text|#9a6408|#eef1f6|4.416|FAIL|fail|#986304 → 4.50:1 (AA)|0.0049|
|t-am-bg2|light|text|#9a6408|#f7f9fc|4.740|pass|fail|#784c00 → 7.03:1 (AAA)|0.0928|
|t-am-panel|light|text|#9a6408|#ffffff|5.000|pass|fail|#7d4f00 → 7.02:1 (AAA)|0.0803|
|t-am-panel2|light|text|#9a6408|#f4f7fb|4.653|pass|fail|#774b00 → 7.00:1 (AAA)|0.0968|
|t-am-panel3|light|text|#9a6408|#e9eef6|4.291|FAIL|fail|#966000 → 4.54:1 (AA)|0.0119|
|t-cy-bg|light|text|#0a7f9c|#eef1f6|4.096|FAIL|fail|#007895 → 4.50:1 (AA)|0.0212|
|t-cy-bg2|light|text|#0a7f9c|#f7f9fc|4.397|FAIL|fail|#057d9a → 4.52:1 (AA)|0.0050|
|t-cy-panel|light|text|#0a7f9c|#ffffff|4.637|pass|fail|#006179 → 7.03:1 (AAA)|0.0965|
|t-cy-panel2|light|text|#0a7f9c|#f4f7fb|4.316|FAIL|fail|#007c99 → 4.50:1 (AA)|0.0103|
|t-cy-panel3|light|text|#0a7f9c|#e9eef6|3.980|FAIL|fail|#007691 → 4.51:1 (AA)|0.0298|
|t-dim-bg|light|text|#526074|#eef1f6|5.648|pass|fail|#445266 → 7.01:1 (AAA)|0.0498|
|t-dim-bg2|light|text|#526074|#f7f9fc|6.063|pass|fail|#49566a → 7.05:1 (AAA)|0.0339|
|t-dim-panel|light|text|#526074|#ffffff|6.394|pass|fail|#4c5a6e → 7.01:1 (AAA)|0.0201|
|t-dim-panel2|light|text|#526074|#f4f7fb|5.951|pass|fail|#485569 → 7.03:1 (AAA)|0.0375|
|t-dim-panel3|light|text|#526074|#e9eef6|5.489|pass|fail|#435064 → 7.01:1 (AAA)|0.0557|
|t-em-bg|light|text|#0b8f66|#eef1f6|3.612|FAIL|fail|#007d58 → 4.55:1 (AA)|0.0537|
|t-em-bg2|light|text|#0b8f66|#f7f9fc|3.877|FAIL|fail|#00835d → 4.52:1 (AA)|0.0354|
|t-em-panel|light|text|#0b8f66|#ffffff|4.090|FAIL|fail|#008760 → 4.53:1 (AA)|0.0233|
|t-em-panel2|light|text|#0b8f66|#f4f7fb|3.806|FAIL|fail|#00815b → 4.55:1 (AA)|0.0415|
|t-em-panel3|light|text|#0b8f66|#e9eef6|3.510|FAIL|fail|#007b57 → 4.54:1 (AA)|0.0599|
|t-fg-bg|light|text|#0a1018|#eef1f6|16.859|pass|pass|—|—|
|t-fg-bg2|light|text|#0a1018|#f7f9fc|18.097|pass|pass|—|—|
|t-fg-panel|light|text|#0a1018|#ffffff|19.087|pass|pass|—|—|
|t-fg-panel2|light|text|#0a1018|#f4f7fb|17.764|pass|pass|—|—|
|t-fg-panel3|light|text|#0a1018|#e9eef6|16.383|pass|pass|—|—|
|t-fg2-bg|light|text|#33415a|#eef1f6|9.072|pass|pass|—|—|
|t-fg2-bg2|light|text|#33415a|#f7f9fc|9.739|pass|pass|—|—|
|t-fg2-panel|light|text|#33415a|#ffffff|10.271|pass|pass|—|—|
|t-fg2-panel2|light|text|#33415a|#f4f7fb|9.559|pass|pass|—|—|
|t-fg2-panel3|light|text|#33415a|#e9eef6|8.816|pass|pass|—|—|
|t-muted-bg|light|text|#4d5b73|#eef1f6|6.062|pass|fail|#445169 → 7.06:1 (AAA)|0.0342|
|t-muted-bg2|light|text|#4d5b73|#f7f9fc|6.508|pass|fail|#49566e → 7.01:1 (AAA)|0.0161|
|t-muted-panel|light|text|#4d5b73|#ffffff|6.864|pass|fail|#4c5971 → 7.06:1 (AAA)|0.0054|
|t-muted-panel2|light|text|#4d5b73|#f4f7fb|6.388|pass|fail|#47556d → 7.01:1 (AAA)|0.0203|
|t-muted-panel3|light|text|#4d5b73|#e9eef6|5.891|pass|fail|#425067 → 7.00:1 (AAA)|0.0396|
|u-line2-bg|light|non-text|#101c3033|#eef1f6|1.509|FAIL|—|rgba(16,28,48,0.48) → 3.04:1 (AA, alpha)|0.0000|
|u-line2-panel|light|non-text|#101c3033|#ffffff|1.521|FAIL|—|rgba(16,28,48,0.47) → 3.04:1 (AA, alpha)|0.0000|
|u-line2-panel2|light|non-text|#101c3033|#f4f7fb|1.514|FAIL|—|rgba(16,28,48,0.48) → 3.08:1 (AA, alpha)|0.0000|
|u-line3-bg|light|non-text|#101c3052|#eef1f6|1.997|FAIL|—|rgba(16,28,48,0.48) → 3.04:1 (AA, alpha)|0.0000|
|u-line3-panel|light|non-text|#101c3052|#ffffff|2.027|FAIL|—|rgba(16,28,48,0.47) → 3.04:1 (AA, alpha)|0.0000|
|u-line3-panel2|light|non-text|#101c3052|#f4f7fb|2.010|FAIL|—|rgba(16,28,48,0.48) → 3.08:1 (AA, alpha)|0.0000|
|u-ro-bg|light|non-text|#c8384c|#eef1f6|4.496|pass|—|—|—|
|u-ro-panel|light|non-text|#c8384c|#ffffff|5.090|pass|—|—|—|
|u-ro-panel2|light|non-text|#c8384c|#f4f7fb|4.737|pass|—|—|—|

## Errors (32)

|id|law|detail|
|---|---|---|
|d-line-bg|C1|ratio 1.139:1 misses the AA non-text threshold 3.0:1 by 1.861|
|d-line-panel|C1|ratio 1.175:1 misses the AA non-text threshold 3.0:1 by 1.825|
|d-line-panel2|C1|ratio 1.193:1 misses the AA non-text threshold 3.0:1 by 1.807|
|u-line2-bg|C1|ratio 1.329:1 misses the AA non-text threshold 3.0:1 by 1.671|
|u-line2-panel|C1|ratio 1.386:1 misses the AA non-text threshold 3.0:1 by 1.614|
|u-line2-panel2|C1|ratio 1.411:1 misses the AA non-text threshold 3.0:1 by 1.589|
|u-line3-bg|C1|ratio 1.766:1 misses the AA non-text threshold 3.0:1 by 1.234|
|u-line3-panel|C1|ratio 1.835:1 misses the AA non-text threshold 3.0:1 by 1.165|
|u-line3-panel2|C1|ratio 1.857:1 misses the AA non-text threshold 3.0:1 by 1.143|
|chip-am|C1|ratio 4.388:1 misses the AA text threshold 4.5:1 by 0.112|
|chip-cy|C1|ratio 4.069:1 misses the AA text threshold 4.5:1 by 0.431|
|chip-em|C1|ratio 3.613:1 misses the AA text threshold 4.5:1 by 0.887|
|d-line-bg|C1|ratio 1.270:1 misses the AA non-text threshold 3.0:1 by 1.730|
|d-line-panel|C1|ratio 1.276:1 misses the AA non-text threshold 3.0:1 by 1.724|
|d-line-panel2|C1|ratio 1.273:1 misses the AA non-text threshold 3.0:1 by 1.727|
|t-am-bg|C1|ratio 4.416:1 misses the AA text threshold 4.5:1 by 0.084|
|t-am-panel3|C1|ratio 4.291:1 misses the AA text threshold 4.5:1 by 0.209|
|t-cy-bg|C1|ratio 4.096:1 misses the AA text threshold 4.5:1 by 0.404|
|t-cy-bg2|C1|ratio 4.397:1 misses the AA text threshold 4.5:1 by 0.103|
|t-cy-panel2|C1|ratio 4.316:1 misses the AA text threshold 4.5:1 by 0.184|
|t-cy-panel3|C1|ratio 3.980:1 misses the AA text threshold 4.5:1 by 0.520|
|t-em-bg|C1|ratio 3.612:1 misses the AA text threshold 4.5:1 by 0.888|
|t-em-bg2|C1|ratio 3.877:1 misses the AA text threshold 4.5:1 by 0.623|
|t-em-panel|C1|ratio 4.090:1 misses the AA text threshold 4.5:1 by 0.410|
|t-em-panel2|C1|ratio 3.806:1 misses the AA text threshold 4.5:1 by 0.694|
|t-em-panel3|C1|ratio 3.510:1 misses the AA text threshold 4.5:1 by 0.990|
|u-line2-bg|C1|ratio 1.509:1 misses the AA non-text threshold 3.0:1 by 1.491|
|u-line2-panel|C1|ratio 1.521:1 misses the AA non-text threshold 3.0:1 by 1.479|
|u-line2-panel2|C1|ratio 1.514:1 misses the AA non-text threshold 3.0:1 by 1.486|
|u-line3-bg|C1|ratio 1.997:1 misses the AA non-text threshold 3.0:1 by 1.003|
|u-line3-panel|C1|ratio 2.027:1 misses the AA non-text threshold 3.0:1 by 0.973|
|u-line3-panel2|C1|ratio 2.010:1 misses the AA non-text threshold 3.0:1 by 0.990|

## Advisories (31)

|id|law|detail|
|---|---|---|
|t-dim-panel|C2|ratio 6.860:1 misses the AAA text threshold 7.0:1 by 0.140|
|t-dim-panel2|C2|ratio 6.440:1 misses the AAA text threshold 7.0:1 by 0.560|
|t-dim-panel3|C2|ratio 6.033:1 misses the AAA text threshold 7.0:1 by 0.967|
|chip-am|C2|ratio 4.388:1 misses the AAA text threshold 7.0:1 by 2.612|
|chip-cy|C2|ratio 4.069:1 misses the AAA text threshold 7.0:1 by 2.931|
|chip-em|C2|ratio 3.613:1 misses the AAA text threshold 7.0:1 by 3.387|
|t-am-bg|C2|ratio 4.416:1 misses the AAA text threshold 7.0:1 by 2.584|
|t-am-bg2|C2|ratio 4.740:1 misses the AAA text threshold 7.0:1 by 2.260|
|t-am-panel|C2|ratio 5.000:1 misses the AAA text threshold 7.0:1 by 2.000|
|t-am-panel2|C2|ratio 4.653:1 misses the AAA text threshold 7.0:1 by 2.347|
|t-am-panel3|C2|ratio 4.291:1 misses the AAA text threshold 7.0:1 by 2.709|
|t-cy-bg|C2|ratio 4.096:1 misses the AAA text threshold 7.0:1 by 2.904|
|t-cy-bg2|C2|ratio 4.397:1 misses the AAA text threshold 7.0:1 by 2.603|
|t-cy-panel|C2|ratio 4.637:1 misses the AAA text threshold 7.0:1 by 2.363|
|t-cy-panel2|C2|ratio 4.316:1 misses the AAA text threshold 7.0:1 by 2.684|
|t-cy-panel3|C2|ratio 3.980:1 misses the AAA text threshold 7.0:1 by 3.020|
|t-dim-bg|C2|ratio 5.648:1 misses the AAA text threshold 7.0:1 by 1.352|
|t-dim-bg2|C2|ratio 6.063:1 misses the AAA text threshold 7.0:1 by 0.937|
|t-dim-panel|C2|ratio 6.394:1 misses the AAA text threshold 7.0:1 by 0.606|
|t-dim-panel2|C2|ratio 5.951:1 misses the AAA text threshold 7.0:1 by 1.049|
|t-dim-panel3|C2|ratio 5.489:1 misses the AAA text threshold 7.0:1 by 1.511|
|t-em-bg|C2|ratio 3.612:1 misses the AAA text threshold 7.0:1 by 3.388|
|t-em-bg2|C2|ratio 3.877:1 misses the AAA text threshold 7.0:1 by 3.123|
|t-em-panel|C2|ratio 4.090:1 misses the AAA text threshold 7.0:1 by 2.910|
|t-em-panel2|C2|ratio 3.806:1 misses the AAA text threshold 7.0:1 by 3.194|
|t-em-panel3|C2|ratio 3.510:1 misses the AAA text threshold 7.0:1 by 3.490|
|t-muted-bg|C2|ratio 6.062:1 misses the AAA text threshold 7.0:1 by 0.938|
|t-muted-bg2|C2|ratio 6.508:1 misses the AAA text threshold 7.0:1 by 0.492|
|t-muted-panel|C2|ratio 6.864:1 misses the AAA text threshold 7.0:1 by 0.136|
|t-muted-panel2|C2|ratio 6.388:1 misses the AAA text threshold 7.0:1 by 0.612|
|t-muted-panel3|C2|ratio 5.891:1 misses the AAA text threshold 7.0:1 by 1.109|
