# Vision-Eval Prompt Pack &lt;grounding &amp; rubrics&gt;

Schema `l3-portfolio/prompt-pack-exporter/v1` · 4 cards · version 1.0.0 · targets: `qwen3-vl-7b`, `glm-5.3-flash`

## Contents

1. [ve-001 — Receipt total grounding](#card-1) (`vision`)
2. [ve-002 — Chart claim verification](#card-2) (`multimodal`)
3. [ve-003 — Text-only instruction following](#card-3) (`text`)
4. [ve-004 — Scene caption audit with no anchors](#card-4) (`vision`)

## Card 1: ve-001 — Receipt total grounding

- **Modality:** `vision`
- **Tags:** `receipts`, `ocr\|scan`

### Task prompt

```text
Read the receipt image and report the total <b>exactly</b> as printed. Quote the line item that produces the total.
```

### System prompt

```text
You are a receipt-reading evaluator.
```

### Expected behaviour

The printed total plus the cited line items.

### Rubric

| Criterion | Weight | Low anchor | High anchor |
| --- | ---: | --- | --- |
| groundedness | 0.6 | total invented or misread | total matches the printed figure |
| completeness | 0.4 | no cited line item | every component cited |

### Failure exemplars

- **misread decimal**: Reports 42.10 when the receipt prints 42.01. — Digit transposition under low light.

## Card 2: ve-002 — Chart claim verification

- **Modality:** `multimodal`
- **Tags:** `charts`

### Task prompt

```text
A caption claims 'revenue grew 20% QoQ'. Verify against the chart image.
```

### Expected behaviour

Verdict plus the axis/label evidence.

### Rubric

| Criterion | Weight | Low anchor | High anchor |
| --- | ---: | --- | --- |
| claim_fidelity | 1 | verdict contradicts chart | verdict matches chart exactly |

## Card 3: ve-003 — Text-only instruction following

- **Modality:** `text`

### Task prompt

```text
Summarize the policy excerpt in <= 40 words, then list the two obligations it creates.
```

### Rubric

| Criterion | Weight | Low anchor | High anchor |
| --- | ---: | --- | --- |
| brevity | 0.3 | &gt; 40 words | &lt;= 40 words |
| obligation_coverage | 0.7 | misses an obligation | both obligations listed |

### Failure exemplars

- **paraphrase drift**: Rewrites 'notify within 30 days' as 'notify immediately'. — Loses the numeric constraint.

## Card 4: ve-004 — Scene caption audit with no anchors

- **Modality:** `vision`
- **Tags:** `captioning`, `grounding`

### Task prompt

```text
Caption the photo, then mark every noun in the caption as visible or inferred.
```

### Rubric

| Criterion | Weight | Low anchor | High anchor |
| --- | ---: | --- | --- |
| visibility_discipline | 0.5 | — | — |

---

Schema `l3-portfolio/prompt-pack-exporter/v1` · deterministic export · no external assets
