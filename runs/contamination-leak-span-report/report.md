# Contamination leak-span report — contamination-leak-span-report

Exact distinct n-gram overlap (n=1..4, tokenizer ``[a-z0-9]+``) PLUS the contiguous leak-span law (longest shared token run, prompt position bucket). Verdict: clean = no n>=2 shared; light = shared but max(n>=2) < 10.0%; contaminated = max(n>=2) >= 10.0%. Gate: PASS iff contaminated pairs <= 2.

| prompt | corpus | n=1 | n=2 | n=3 | n=4 | max(n>=2) | verdict | leak span |
|---|---|---|---|---|---|---|---|---|
| math-word-problem-01 | book-corpus | 15.8% | 5.3% | 0.0% | 0.0% | 5.3% | light | 2 tok @ 0.85 (tail) |
| math-word-problem-01 | web-corpus | 52.6% | 42.1% | 38.9% | 35.3% | 42.1% | contaminated | 9 tok @ 0.00 (head) |
| recipe-with-pipes | cookbook | 71.4% | 30.8% | 16.7% | 9.1% | 30.8% | contaminated | 4 tok @ 0.36 (mid) |
| recipe-with-pipes | zester | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | clean | - |
| clean-paraphrase | handbook | 38.5% | 0.0% | 0.0% | 0.0% | 0.0% | clean | 1 tok @ 0.23 (head) |
| clean-paraphrase | zester | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | clean | - |

**Worst pair:** math-word-problem-01 x web-corpus — max(n>=2) 42.1% (contaminated).

Summary: 3 records, 6 pairs — clean 3, light 1, contaminated 2. VERDICT: PASS (contaminated <= 2).
