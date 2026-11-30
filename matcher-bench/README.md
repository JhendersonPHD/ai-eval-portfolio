# matcher-bench v1

A small, self-contained eval bench for measuring **same-person consistency**
in multimodal vision-language judges. Given a directory of paired images
(`face_001.png` / `body_001.png`, ...), the bench probes a judge model
served at an OpenAI-compatible `/v1/chat/completions` endpoint with three
independent signals:

- **(a) direct same-person Q&A** — show `(face_i, body_i)` and ask "is this
  the same person?", measuring accuracy against shuffled cross pairs
  `(face_i, body_j)`.
- **(b) attribute description match** — generate hair/build/height tags for
  each panel independently, then compare tag overlap (Jaccard on token sets)
  between same pairs and cross pairs.
- **(c) pairwise preference** — a 2-way forced choice: "which body photo
  (2 or 3) matches this face?", over 20 randomized trials.

The bench is deterministic (fixed seed, `temperature=0`) and writes a
`results.json` next to the script, so runs are reproducible and diffable.

## Why three signals?

Each signal stresses a different failure mode. A judge can be confident and
wrong on the direct Q&A (signal a) while still separating same/cross pairs
on attribute overlap (signal b), or pick the correct body in a forced choice
(c) without ever being able to say "yes" outright. Reporting all three
keeps you from mistaking a single lucky axis for real consistency.

## Setup

```bash
pip install -r requirements.txt
```

Place your image pairs in `src/pairs/` as `face_001.png`, `body_001.png`,
and so on. Point the bench at your judge by editing `JUDGE_URL` and
`JUDGE_MODEL` at the top of `src/matcher_bench.py` (defaults target a
local `qwen3-vl-8b` server on port 8003).

## Run

```bash
python3 src/matcher_bench.py
```

Output looks like:

```
--- signal a ---
    done in 41.2s
--- signal b ---
    done in 38.7s
--- signal c ---
    done in 22.9s

Saved .../src/results.json
  a: overall_accuracy=0.850 (same_yes=1.000, cross_no=0.700)
  b: same_overlap=0.600 vs cross=0.350, separation=0.250
  c: accuracy=0.800
```

In a representative run on a 12-pair corpus, the direct-Q&A signal scored
**0.850 overall accuracy** (1.000 same-pair yes rate, 0.700 cross-pair no
rate), while the pairwise-preference signal scored 0.800 — a 5-point gap
that flags the judge's "no" answers as the weak axis.

## Tests

```bash
python3 -m pytest tests/ -v
```

The tests are deterministic and network-free: they mock the judge call and
exercise the scoring, parsing, and base64 helpers.

## License

MIT — see [LICENSE](LICENSE).
