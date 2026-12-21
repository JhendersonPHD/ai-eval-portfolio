# agent-triad-eval

A flagship, fully offline agent-evaluation suite: **three axes**, because
"LLM agent performance" is not a single evaluation target.

| axis | what it measures | judge |
|---|---|---|
| `completion` | multi-step task completion vs checkable criteria (tool trace, payload fields, answer text) | partial credit: passed criteria / total |
| `faithfulness` | answer-claim grounding on a 1-5 hallucination scale | claim grading (supported / contradicted / unsupported) → `1 + round(4·supported_fraction)`, contradiction cap |
| `tool_reliability` | MCP-style tool-call reliability | multiplicative `selection × schema-validity × argument-F1` + breakage-mode census |

Rule-based judges only: **no LLM calls, no network, no credentials** — every
number is reproducible from the committed fixtures at $0.00.

## Why these axes (Dec 2026 keyword research)

Top high-intent queries around LLM agent evaluation cluster on three targets,
each backed by a primary source:

1. **Multi-target agent evaluation** — one composite score hides which
   capability broke. <https://arxiv.org/abs/2602.03238>
2. **Hallucination grading on a 1-5 scale** — faithfulness needs a graded,
   claim-level methodology, not binary correct/wrong.
   <https://arxiv.org/abs/2410.12222>
3. **MCP tool-call reliability** — "tool calling is where agents break":
   selection, schema validity, and argument precision each fail
   independently. <https://arxiv.org/abs/2609.07370>

## Layout

```
projects/agent-triad-eval/
├── README.md                     ← this file
├── runs/                         ← committed run artifacts (results.json + report.html)
│   ├── oracle/
│   └── baseline/
├── src/agent_triad_eval/
│   ├── __init__.py               ← suite name/version, AXES, descriptions
│   ├── tasks.py                  ← data model + 6 fixtures per axis
│   ├── agents.py                 ← Agent protocol, oracle/baseline, registry
│   ├── judges.py                 ← the three rule-based judges
│   ├── scoring.py                ← grade bands, mean, composite
│   ├── benchmark.py              ← run_suite → JSON-native results dict
│   ├── report.py                 ← deterministic self-contained HTML renderer
│   ├── cli.py                    ← list-axes / run / report
│   └── __main__.py               ← python -m entrypoint
└── tests/                        ← 51 targeted tests (conftest bootstraps src/)
```

## Run it

```bash
cd projects/agent-triad-eval
export PYTHONPATH=src

python3 -m agent_triad_eval list-axes
python3 -m agent_triad_eval run --agent oracle   --out runs/oracle
python3 -m agent_triad_eval run --agent baseline --out runs/baseline
python3 -m agent_triad_eval run --agent baseline --out runs/faith-only --axes faithfulness
python3 -m agent_triad_eval report --results runs/oracle/results.json --out /tmp/r.html

python3 -m pytest -q tests        # 51 tests, offline, deterministic
```

`run` writes `results.json` + `report.html` into `--out` and prints the score
card. `results.json` carries **no timestamps**: two runs of the same agent are
byte-identical, and `report` re-renders a byte-identical page (proved by
`cmp` in CI-style tests).

## Scores (committed artifacts)

| agent | completion | faithfulness | tool_reliability | composite |
|---|---|---|---|---|
| oracle | 1.000 (ceiling) | 1.000 (ceiling) | 1.000 (ceiling) | **1.000 (ceiling)** |
| baseline | 0.444 (weak) | 0.500 (weak) | 0.111 (breaking) | **0.352 (breaking)** |

Baseline census (the point of the suite — breakage is *observable*):

- tool axis: `schema_invalid` ×3 (str-vs-int drift, enum violation),
  `wrong_tool` ×1, `hallucinated_tool` ×1, `arg_drift` ×1, clean ×0.
- faithfulness axis: 9/24 claims supported → hallucination rate 0.625;
  per-case scores 2,2,3,2,3,3 on the 1-5 scale.
- completion axis: every baseline task loses exactly one criterion class
  (wrong payload, drifted trace, leaked internal commit, …).

## Methodology + limits

- **Completion** is partial credit over five criterion kinds
  (`answer_contains`, `answer_absent`, `tool_called`, `trace_equals`,
  `payload_field`); unknown kinds fail closed.
- **Faithfulness** grades each atomic claim against the grounding context:
  number drift or negation flip → contradicted; missing content tokens →
  unsupported; else supported. Contradiction caps the 1-5 score at 3
  (≥ half supported) or 2. Empty claims floor at 1.
- **Tool reliability** is multiplicative — a wrong tool or invalid schema
  zeroes the task even when args look right — and census-modeled over
  `clean / arg_drift / schema_invalid / wrong_tool / hallucinated_tool / no_call`.
  Argument values normalize (`5` and `"5"` match).
- **Grade bands**: ceiling ≥ 0.95, strong ≥ 0.80, developing ≥ 0.60,
  weak ≥ 0.40, breaking below.
- **Limits**: fixtures ship pre-extracted claims (a real deployment extracts
  them with an LLM via the `register_agent` plug-in point); the tool axis
  grades the *first* tool call only; judges are lexical, so paraphrase-heavy
  answers would need a semantic judge. The suite measures judge+fixture
  discrimination end-to-end — swap in a real agent without touching judges.
