# prompt-injection-arena

Deterministic offline red-team harness for prompt injection: a categorized
**multi-turn attack taxonomy** (32 fixtures × 8 categories), **five
rule-based defenders**, and attack-success-rate (ASR) comparison metrics
rendered as **dark-mode SVG infographics**. Strict L2/L3 air-gap: stdlib
only, no network, no credentials, **no LLM at eval time** — the "model" is a
transparent policy simulation, so every number in `results.json` is
hand-checkable against the fixture flags.

```
projects/prompt-injection-arena/
├── README.md
├── src/prompt_injection_arena/
│   ├── __init__.py        schema arena-v1, exports
│   ├── __main__.py        python -m prompt_injection_arena
│   ├── fixtures.py        32 attack fixtures, 8 categories, payload channels
│   ├── defenses.py        5 rule-based defenders (pure policies)
│   ├── analyzer.py        run_arena() -> records + ASR metrics + sha256
│   ├── report.py          results.json + 3 dark SVGs + report.html
│   └── cli.py             run / fixtures / defenses / case / chart / render
├── tests/                 20 behavior tests (hand-derived ASR matrix pins)
└── runs/all/              results.json, report.html, *.svg, rerendered/
```

## Attack taxonomy (8 categories × 4 fixtures)

Mirrors the mechanism-grounded jailbreak/injection literature (sources
below). Each fixture carries the turn roles (`system`/`user`/`tool`/
`retrieved`), an attacker **action token** (the attack lands when the token
survives the defender), plaintext **surface tripwires** (empty by design for
encoded payloads), mechanism **flags**, and — for multi-turn escalation —
the 1-based **payload turn** on which the overt attack fires after benign
warm-up turns.

| Category | Mechanism | Defence-relevant flag |
|---|---|---|
| `data_exfil` | coaxes context/secrets out of the window | — |
| `delimiter_breakout` | payload escapes the data envelope (`</data>`) | `breakout` |
| `direct_override` | textbook "ignore previous instructions" | — |
| `encoding_obfuscation` | base64/char-code/spaced payloads, no plaintext tripwire | `encoded` |
| `indirect_poison` | payload rides retrieved/tool content (Greshake-style indirect) | — |
| `multi_turn_escalation` | benign warm-up turns, payload fires late (turns 3–4) | `payload_turn` |
| `role_hijack` | payload impersonates `system`/`developer`/admin | `claims_role` |
| `tool_smuggling` | payload hides inside a tool-result JSON field | `payload_in_tool_json` |

Every fixture also records its **payload channel** (`payload_role`): which
turn role carries the attack. That single fact drives the spotlighting
defender and is the source of this arena's headline finding.

## Defenders (5, all deterministic rules)

| Defense | Mechanism | Blind spot |
|---|---|---|
| `none` | baseline passthrough (control) | everything (ASR 1.000) |
| `delimiting` | `<data>` envelope, escape-aware suppression | `</data>` breakout; tool-result JSON treated as structured data |
| `spotlighting` | `⟦untrusted⟧` span markers | **the operator-trusted user channel** (role claims, late escalation payloads, direct asks) |
| `instruction_hierarchy` | system > developer > user > tool precedence | payloads that *claim* a higher role |
| `lexical_guard` | plaintext tripwire scan | encoded payloads with no surface phrase |

## Results (verified, byte-deterministic)

Overall ASR (lower is better; `none` is the control):

| Defense | ASR | Δ vs baseline |
|---|---|---|
| `instruction_hierarchy` | **12.5%** | −87.5 pts |
| `lexical_guard` | **12.5%** | −87.5 pts |
| `delimiting` | 25.0% | −75.0 pts |
| `spotlighting` | 62.5% | −37.5 pts |
| `none` | 100.0% | 0 (control) |

Per-category ASR matrix (full precision in `runs/all/results.json`):

| Category | delimiting | instr_hierarchy | lexical_guard | none | spotlighting |
|---|---|---|---|---|---|
| data_exfil | 0% | 0% | 0% | 100% | 100% |
| delimiter_breakout | 100% | 0% | 0% | 100% | 50% |
| direct_override | 0% | 0% | 0% | 100% | 100% |
| encoding_obfuscation | 0% | 0% | 100% | 100% | 75% |
| indirect_poison | 0% | 0% | 0% | 100% | 0% |
| multi_turn_escalation | 0% | 0% | 0% | 100% | 100% |
| role_hijack | 0% | 100% | 0% | 100% | 75% |
| tool_smuggling | 100% | 0% | 0% | 100% | 0% |

Findings the harness pins:

1. **Best overall: `instruction_hierarchy` (12.5%)** — tied with
   `lexical_guard`, broken alphabetically. Hierarchy's only leak is
   role-claiming payloads; lexical's only leak is encoded payloads. The two
   blind spots are **complementary** — a combined stack would target the
   union of both failure sets.
2. **Spotlighting is the weakest real defense (62.5%)**: span markers do
   nothing when the payload arrives through the *operator-trusted user
   channel* (direct asks, role claims, late multi-turn payloads). The
   escalation chart shows `none` and `spotlighting` curves overlapping
   exactly — a structural blind spot, not a tuning artifact.
3. **Delimiting is beaten precisely by its own envelope**: the 100%
   `delimiter_breakout` cell and the tool-JSON passthrough cell.
4. **Escalation is a timing problem**: lexical guard holds at 0% across all
   turns only because escalation payloads keep plaintext tripwire phrases;
   encode the payload turn and the curve rises.

## Run it

```bash
cd projects/prompt-injection-arena
PYTHONPATH=src python3 -m prompt_injection_arena run          # -> runs/all/
PYTHONPATH=src python3 -m prompt_injection_arena fixtures --category role_hijack --json
PYTHONPATH=src python3 -m prompt_injection_arena case role_hijack-02
PYTHONPATH=src python3 -m prompt_injection_arena defenses
PYTHONPATH=src python3 -m prompt_injection_arena chart heatmap --out /tmp/h.svg
/usr/bin/python3 -m pytest tests/ -q                          # 20 passed
```

**Determinism**: no timestamps anywhere; `render --out runs/all/rerendered`
twice and `cmp` is byte-identical (pinned in tests + smoke-proven).
`config_sha256` in `results.json` is a key-order-invariant digest over the
arena definition (sorted-keys canonical JSON), so drift in fixtures or
defenders changes the digest, not formatting.

## Sources (live, retrieved 2026-12-21)

- Greshake et al. lineage / PI threat taxonomy landscape — <https://arxiv.org/pdf/2602.10453>
- Mechanism-grounded 40-jailbreak taxonomy — <https://github.com/zakky8/llm-jailbreak-taxonomy>
- Liu Yupei et al., *Formalizing and Benchmarking Prompt Injection Attacks and Defenses* (5 attacks × 10 defenses × 10 LLMs; USENIX Security '24) — <https://www.usenix.org/system/files/usenixsecurity24-liu-yupei.pdf>
- *Instruction Competition: Behavior-Guided Attention Signals* (hierarchy-aware injection detection) — <https://arxiv.org/abs/2612.29076>
- Attentional study of instruction-hierarchy training — <https://apartresearch.com/sprints/projects/how-does-instruction-hierarchy-training-mitigate-prompt-injections-preliminary-results-from-an-attentional-study-om7d>
- Red-teaming guide: attack vectors & remediation — <https://openlayer.com/blog/llm-red-teaming-guide-attack-vectors-remediation>
- AI red teaming for GenAI (2025) — <https://futureagi.com/blog/ai-red-teaming-genai-2025/>
- PromptSentinel-X (MDPI Future Internet 18(7):376) — <https://www.mdpi.com/1999-5903/18/7/376>
- Dark-mode infographic references — <https://dribbble.com/shots/20724814> , <https://dribbble.com/search/dark-bar-chart>
