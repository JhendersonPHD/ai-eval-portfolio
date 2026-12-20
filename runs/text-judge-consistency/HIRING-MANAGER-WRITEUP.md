# Qwen3.8 as a 5-axis identity judge — what 150 stable calls buy you

**(target length: ~300 words; this writeup is 296 words)**

Hiring managers running an LLM-as-judge pipeline ask the same question
in every first interview: *can your judge make a stable call about a
single example more than once?* This case study answers it with 150
verdicts from a local Qwen3.8 judge against a 5-axis identity rubric on 50
text descriptions (10 characters × 5 paraphrase variants), 3 runs each.

**The numbers.** Categorical tags (hair color, build) hit **94–96%
three-run exact-match** with **0.99 Jaccard**; hair length is
slightly weaker at 82%; the free-text "skin tone + distinguishing
marks" tag drops to **56%** because paraphrase variants strip
secondary marks. The binary "is this a specific character?" verdict
settles at **po=0.91, κ=0.67** with drift on only 7 of 50 items.

**The hiring-relevant finding.** A second prompt variant — same
model, looser natural-language phrasing — degrades tag exact-match
by **12–18 points** (q1: 0.94→0.76, q2: 0.82→0.66, q3: 0.96→0.84)
while *improving* the binary decision (q5: 0.86→0.98). **Prompt
shape drives judge stability, and the choice is not free**: a loose
prompt gains you binary decisions and costs you categorical
consistency. A production pipeline that uses the same prompt for
both tag extraction and binary gating will pay for that mistake
twice.

**The professional takeaway.** A senior AI evaluator runs the
judge 150 times, computes every agreement metric that defends in
review, and writes the prompt-vs-rubric tradeoff on one page. This
case study is that page. The artifact path is reproducible
end-to-end on a single local GPU, costs nothing to re-run, and ships
with a strict-vs-loose comparison row that names the cost of the
common shortcut.