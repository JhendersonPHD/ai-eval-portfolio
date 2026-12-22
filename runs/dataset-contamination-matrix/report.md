# Dataset contamination n-gram matrix report

- benchmark: dataset-contamination-matrix
- prompts: 4 | corpora: 2 | pairs: 8
- threshold: 10.0% (inclusive >= law) | max_contaminated: 0
- counts: clean 4 / light 1 / contaminated 3
- worst pair: gsm8k-style-02 x book-corpus (max n>=2 overlap 66.7%)
- verdict: FAIL

## Overlap matrix (max n>=2 overlap %)

| prompt | book-corpus | web-corpus |
|---|---|---|
| code-task-03 | 0.0 | 44.4 |
| derivative-task-05 | 0.0 | 8.3 |
| gsm8k-style-02 | 66.7 | 0.0 |
| math-word-problem-01 | 0.0 | 61.5 |

## Per-pair detail

| prompt | corpus | n1 | n2 | n3 | n4 | max n>=2 | verdict |
|---|---|---:|---:|---:|---:|---:|---|
| code-task-03 | book-corpus | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | clean |
| code-task-03 | web-corpus | 55.6 | 44.4 | 37.5 | 28.6 | 44.4 | contaminated |
| derivative-task-05 | book-corpus | 9.1 | 0.0 | 0.0 | 0.0 | 0.0 | clean |
| derivative-task-05 | web-corpus | 18.2 | 8.3 | 0.0 | 0.0 | 8.3 | light |
| gsm8k-style-02 | book-corpus | 78.6 | 66.7 | 57.1 | 46.2 | 66.7 | contaminated |
| gsm8k-style-02 | web-corpus | 28.6 | 0.0 | 0.0 | 0.0 | 0.0 | clean |
| math-word-problem-01 | book-corpus | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | clean |
| math-word-problem-01 | web-corpus | 64.3 | 61.5 | 58.3 | 54.5 | 61.5 | contaminated |

## Verdict law

clean = no n>=2 shared with the corpus; light = some n>=2 shared but max n>=2 overlap < threshold; contaminated = max n>=2 overlap >= threshold (inclusive). Unigram overlap is reported but never drives the verdict. Gate: PASS iff contaminated count <= max_contaminated (inclusive). Tokenizer: `[a-z0-9]+` on lowercased text; distinct n-gram sets; n = 1..4.
