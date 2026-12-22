#!/usr/bin/env python3
"""case_study_template.py — the mandatory evidence block every case-study page
must carry, plus the renderer that injects it.

WHY A TEMPLATE
--------------
The six published studies each grew their own heading vocabulary ("Pillar 3",
"Measured Results", "Failure Modes Caught", "What This Study Does NOT Claim").
That is fine for prose and useless for a reader who wants the four things a
reviewer always asks for in the same place: **how it was measured**, **what
the numbers were**, **what the numbers do not show**, and **the command that
re-runs it**. A template makes those four sections mandatory and uniform; the
validator (`scripts/check_case_study_sections.py`) fails any page missing one.

THE FOUR MANDATORY SECTIONS
---------------------------
    data-cs-section="method"       ordered steps, >= MIN_METHOD_CHARS of text
    data-cs-section="results"      a labelled chart whose values are traceable
                                   to numbers that already appear on the page
    data-cs-section="limitations"  >= 1 list item, each >= MIN_ITEM_CHARS
    data-cs-section="reproduce"    a copy-paste <pre><code> command whose repo
                                   paths all exist, plus a declared scope

SCOPE HONESTY
-------------
None of the six studies' measurement harnesses are vendored in this repo (the
pages cite paths such as `build/build_cs22.py`, which no longer exist here).
A reproduce section that implied otherwise would be a lie a reader could act
on. So every block declares `data-cs-repro-scope="artifact-only"` and states
in prose what is *not* reproducible from this repository, while the command it
ships is one that actually resolves: the page's own structural gate plus the
explainer re-render. `data-cs-repro-scope="full"` is reserved for a study
whose harness is in-tree; the validator enforces the disclosure sentence for
`artifact-only`.

IDEMPOTENCE
-----------
`inject()` replaces anything between the `cs-evidence:start` / `cs-evidence:end`
markers and otherwise leaves the page byte-identical, so re-running the
renderer over an already-injected page is a no-op.

The block adds NO `id` attributes and NO links, so it cannot move the site's
anchor census, fragment links, or asset-reference surface.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASE_STUDY_DIR = REPO / "site" / "case-studies"

START = "<!-- cs-evidence:start -->"
END = "<!-- cs-evidence:end -->"

# A results chart must stay under the inline-SVG byte budget that
# scripts/check_html_media.py enforces (--max-inline-svg-bytes 4096).
MAX_INLINE_SVG_BYTES = 4096

MIN_METHOD_CHARS = 120
MIN_ITEM_CHARS = 20

# --------------------------------------------------------------------------
# Per-study content. Numbers here MUST already appear on the page: the
# validator re-derives that and fails `results_value_untraceable` otherwise,
# so the chart can never quietly disagree with the page's own prose.
# --------------------------------------------------------------------------

STUDIES: dict[str, dict] = {
    "pass-at-k-confidence-bands": {
        "title": "CS 37 — Pass@k Confidence Bands & Elbow Detection",
        "method": [
            "Ran the unbiased pass@k estimator 1 - C(n-c,k)/C(n,k) over a seeded six-problem fixture (70 total trials) with per-problem n and c fixed by the fixture, so every curve point is reproducible bit-for-bit from the input JSON.",
            "Attached a normal-approximation confidence band (z = 1.96) to each k from the standard error of the per-problem estimates, and published lo/hi alongside the mean instead of a bare point estimate.",
            "Declared the elbow k* as the largest k >= 2 whose marginal gain over the previous k is at least the 1.0-point threshold (the last qualifying k wins, so non-monotonic gains are honoured), which is a rule a reader can re-apply rather than an eyeballed kink.",
        ],
        "metric": "Mean pass@k on the seeded fixture",
        "axis": ("k = 1", "k = 4 (elbow)"),
        "before": {"label": "58.3%", "value": 58.3,
                   "note": "single sample per problem"},
        "after": {"label": "99.0%", "value": 99.0,
                  "note": "elbow k*, CI [97.8, 100.0]"},
        "caption": ("Pass@k on the same six-problem fixture, k = 1 versus the "
                    "elbow k* = 4. Both values are quoted in the study text above."),
        "limitations": [
            "This is a seeded fixture, not a model benchmark: the six problems carry fixed success counts chosen by the input file, so the curve validates the estimator and the band, and says nothing about any model's pass@k.",
            "The band is a normal approximation at z = 1.96 over six problems, which understates tail risk at small n; the per-problem spread (50% to 75% at k = 1) is wider than the band suggests.",
            "The elbow rule is threshold-dependent: k* = 4 is the largest k whose marginal gain clears the 1.0-point default, so a different --elbow value (or a fixture whose gains flatten earlier) moves k*.",
        ],
        "repro_scope": "full",
        "repro_command": (
            "python3 tools/pass_at_k_confidence_svg.py "
            "tools/pass_at_k_confidence_example.json "
            "--out runs/pass-at-k-confidence/pass_at_k_confidence.svg "
            "--check runs/pass-at-k-confidence"
        ),
        "repro_note": (
            "Full reproduction: the estimator, the fixture, and the artifacts are "
            "all in this repository, so the command below re-derives the numbers "
            "above from the input file and fails if the committed SVG or results "
            "drift from them."
        ),
        "video_slug": "pass-at-k-confidence-bands-30s",
        "source": {
            "path": "runs/pass-at-k-confidence/results.json",
            "pointers": {
                "before": "/curve/0/mean@%",
                "after": "/curve/3/mean@%",
            },
            "round": {"before": 1, "after": 1},
        },
    },
    "qwen4-3toad-mtp-cache-agent914": {
        "title": "CS 25 — Qwen4 3-Toad MTP Cache + Agent914",
        "method": [
            "Served Qwen4-35B-A3B on a three-node local pool with MTP speculative decoding, then measured decode and prefill separately instead of quoting one blended throughput number.",
            "Counted prefix-cache benefit as a token ratio (cache_hit_tokens over new_prompt_tokens), because a request ratio overstates the saving on long prompts.",
            "Scored the computer-use regression with an oracle that is forbidden from seeing the ground-truth box, and published the raw model score alongside the snapped score.",
        ],
        "metric": "Turn-2 prefill latency",
        "before": {"label": "1,327 ms", "value": 1327.0, "note": "cold cache"},
        "after": {"label": "123.8 ms", "value": 123.8, "note": "prefix cache"},
        "limitations": [
            "Benchmark acceptance is not production acceptance: the 80.8% DFlash2 figure came from a 200-token fixed generation while the live gauge reads 42-45%.",
            "Three-node agreement is not three independent confirmations: the same case set is replayed against every node, so node-to-node agreement measures stability, not accuracy.",
            "Zero-error telemetry is a window property: the 24-sample window had no scrape errors, which does not bound the failure rate outside it.",
        ],
        "missing_harness": "the live three-node pool and the Agent914 runtime",
        "video_slug": "qwen4-3toad-mtp-cache-agent914-30s",
        "source": {
            "path": "runs/moe-kv-slo-eval/results.json",
            "pointers": {
                "before": "/long_context/turn2_cache_ms_before@ms",
                "after": "/long_context/turn2_cache_ms_after@ms",
            },
        },
    },
    "rdna4-moe-speculative-inference-failover": {
        "title": "CS 22 — RDNA4 MoE Speculative Inference Failover",
        "method": [
            "Moved expert weights to an NVMe disk tier and measured pinned host RAM before and after, rather than inferring memory pressure from OOM events.",
            "Fixed the KV geometry at 160K x 6 with a 28-slot linear-state prefix cache so every measurement in the study ran on one configuration.",
            "Collected live three-node telemetry on a single date and recorded it per node, so a reader can see which node produced which number.",
        ],
        "metric": "Pinned host RAM",
        "before": {"label": "19.8 GiB", "value": 19.8, "note": "naive ROCm"},
        "after": {"label": "970 MiB", "value": 0.95, "note": "NVMe PLE tier"},
        "limitations": [
            "Not a dense-model substitution: measured on a sparse 35B-total / 3B-active MoE on 32 GB RDNA4 GPUs, with no dense 70B+ control.",
            "Cold NVMe cache misses exist: first-token latency after a cold restart includes page-fault warm-up before the hot n-gram blocks settle.",
        ],
        "missing_harness": "the RDNA4 GPU nodes and the PLE disk-tier container",
        "video_slug": "rdna4-moe-speculative-inference-failover-30s",
        "source": {
            "unverified_reason": (
                "Measured on the RDNA4 nodes; the PLE disk-tier container that "
                "produced 19.8 GiB and 970 MiB is not vendored in this repository "
                "and no results.json here records them."
            ),
        },
    },
    "realtime-multimodal-agent-chat-and-fleet-orchestration": {
        "title": "CS 26 — Realtime Multimodal Agent Chat & Fleet Orchestration",
        "method": [
            "Stabilised Whisper by keeping layer norm in FP32 while the rest of the model ran FP16, then measured single-utterance latency on the same 5.01 s clips before and after.",
            "Ran the avatar stream on a dedicated 32 GB GPU with a 4-step DiT pipeline and measured sustained chunk frame rate, not peak burst rate.",
            "Held the display GPU at zero load and recorded background token burn so the streaming claim is not paid for by idle compute.",
        ],
        "metric": "Speech-to-text latency",
        "before": {"label": "2,667 ms", "value": 2667.0, "note": "CPU path"},
        "after": {"label": "144 ms", "value": 144.0, "note": "CUDA path"},
        "limitations": [
            "Single-utterance STT latency is not multi-speaker diarization WER: the clips are clean 5.01 s English utterances, not overlapping enterprise calls.",
            "Worker chunk FPS excludes upstream LLM TTFT and network RTT: end-to-end turnaround sums ASR, token streaming, TTS TTFA and transport.",
            "Queue automation is strictly scoped: external communications, financial actions and legal workflows stay behind explicit human confirmation gates.",
        ],
        "missing_harness": "the 32 GB GPU video pipeline and the streaming worker fleet",
        "video_slug": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s",
        "source": {
            "unverified_reason": (
                "Measured on the live STT node; the Whisper FP32-LayerNorm harness "
                "that produced 2,667 ms and 144 ms is not vendored in this "
                "repository and no results.json here records them."
            ),
        },
    },
    "streaming-voice-vision-taint-a11y-verification": {
        "title": "CS 24 — Streaming Voice, Vision Taint & A11y Verification",
        "method": [
            "Switched audio delivery to chunked HTTP streaming and measured time to first audio chunk across direct, proxied and directed-tag routes instead of quoting a mean.",
            "Ran nine adversarial visual/OCR payloads and four clean controls through the provenance taint guard, counting blocks and false positives separately.",
            "Audited accessibility and CSS with automated rule sets and recorded the violation counts before and after the fixes.",
        ],
        "metric": "Worst-case wait for first audio",
        "before": {"label": "16.4 s", "value": 16.4, "note": "blob wait"},
        "after": {"label": "275 ms", "value": 0.275, "note": "first chunk"},
        "limitations": [
            "Audio TTFA spread is real: direct chunked TTFA spans 275-872 ms (691-1,382 ms through a proxy), so a single-sample latency claim would be misleading.",
            "Conservative over-blocking on 4 of 9 vision attacks: the guard blocked every targeted hijack channel, but four clean controls were also refused.",
            "Automated accessibility is bounded: zero axe-core violations means zero automated rule triggers, which is not the same as full WCAG conformance.",
        ],
        "missing_harness": "the streaming audio service, the vision guard and the audited UI build",
        "video_slug": "streaming-voice-vision-taint-a11y-verification-30s",
        "source": {
            "unverified_reason": (
                "Measured against the production voice endpoint; the streaming "
                "harness that produced the 16.4 s and 275 ms worst cases is not "
                "vendored in this repository and no results.json here records them."
            ),
        },
    },
    "unified-kv-vulkan-inference-recovery": {
        "title": "CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery",
        "method": [
            "Replaced eight static per-slot KV slices with one shared 196,608-token pool (`--kv-unified`) and measured usable context and throughput on the same 32 GiB card.",
            "Added a watchdog that detects the swap-wedge hang with a synthetic completion probe rather than trusting `/health`, then drains, restarts and re-tests before traffic resumes.",
            "Fenced the server with `MemoryMax` so host swap cannot silently absorb an over-commit, and recorded every recovery instead of counting only the clean runs.",
        ],
        "metric": "Usable context per slot",
        "before": {"label": "3,072 tok", "value": 3072.0, "note": "split-KV"},
        "after": {"label": "196,608 tok", "value": 196608.0, "note": "shared pool"},
        "limitations": [
            "Liveness is not throughput: a swap-wedged server still answers `/health` with 200 OK, so the headline context number says nothing about hang behaviour on its own.",
            "Static slot partitioning is a hidden tax: the before/after comparison is a configuration change on one card, not a controlled multi-hardware study.",
            "Hardware-aligned MoE quantization: the 40.78 tok/s figure depends on pairing a 35B-total / 3B-active IQ3_XS checkpoint with the unified pool.",
        ],
        "missing_harness": "the 32 GiB Vulkan GPU host and the swap-wedge watchdog service",
        "video_slug": "unified-kv-vulkan-inference-recovery-30s",
        "source": {
            "unverified_reason": (
                "Measured on the 32 GiB Vulkan host; the --kv-unified server build "
                "that produced 3,072 tok and 196,608 tok is not vendored in this "
                "repository and no results.json here records them."
            ),
        },
    },
    "zero-flicker-viseme-motion-graph-avatar": {
        "title": "CS 23 — Zero-Flicker Viseme Motion-Graph Avatar",
        "method": [
            "Replaced DOM remount cuts with a dual-buffer neutral-anchor motion graph and measured black frames and remounts directly, rather than inferring flicker from frame-diff heuristics.",
            "Selected clips with dynamic-programming beam search over the phrase bank and measured sync skew against the TTS audio clock.",
            "Re-audited the production sync clock and text-affinity beam search on a later date and published the changed numbers with the original ones.",
        ],
        "metric": "Audio/visual sync skew",
        "before": {"label": "2,443.3 ms", "value": 2443.3, "note": "naive remount"},
        "after": {"label": "45.2 ms", "value": 45.2, "note": "dual-buffer sequencer"},
        "limitations": [
            "Not arbitrary phoneme-level 3D rigging: the avatar works from a curated bank of neutral-anchored 1-3 s 2D clips, so rare co-articulated phonemes fall back.",
            "Browser hardware-decode prerequisite: zero-flicker handoff assumes intra-friendly H.264 yuv420p clips (keyint=24) so frame 0 decodes inside the budget.",
            "Phrase-bank vocabulary ceiling: across the ~150-phrase speaking bank, casual turns with no matching phrase fall back to the neutral anchor.",
        ],
        "missing_harness": "the avatar clip bank, the TTS audio clock and the browser playback harness",
        "video_slug": "zero-flicker-viseme-motion-graph-avatar-30s",
        "source": {
            "unverified_reason": (
                "Measured in the avatar browser harness; the motion-graph sequencer "
                "and TTS clock that produced 2,443.3 ms and 45.2 ms are not vendored "
                "in this repository and no results.json here records them."
            ),
        },
    },
}


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def render_chart(metric: str, before: dict, after: dict, source: dict | None = None,
                 axis: tuple[str, str] = ("Before", "After")) -> str:
    """A two-bar before/after chart under the inline-SVG byte budget.

    Each bar carries `data-cs-value` with the display string the page's own
    prose uses, so the validator can prove the chart never disagrees with the
    page.

    `source` carries the chart's provenance for
    scripts/check_chart_data_consistency.py. Either

        {"path": "runs/.../results.json",
         "pointers": {"before": "/a@ms", "after": "/b"}}

    which makes the checker compare the plotted numbers against that file, or

        {"unverified_reason": "..."}

    which declares that no result JSON in this repository holds the number.
    There is no third option: an unbacked chart that says nothing is a
    violation.
    """
    top = max(before["value"], after["value"])
    span = 300.0
    wb = max(4.0, round(span * before["value"] / top, 1))
    wa = max(4.0, round(span * after["value"] / top, 1))
    axis_before, axis_after = axis
    if axis == ("Before", "After"):
        # The default pair keeps the published wording, so re-rendering the
        # six existing pages stays byte-identical.
        label = _esc(f"{metric}: {before['label']} before versus {after['label']} after")
    else:
        label = _esc(f"{metric}: {before['label']} versus {after['label']}")
    prov = ""
    if source and source.get("path"):
        pointers = ";".join(
            f"{name}={ptr}" for name, ptr in source["pointers"].items())
        prov = (f' data-cs-source="{_esc(source["path"])}"'
                f' data-cs-source-pointers="{_esc(pointers)}"')
        round_spec = source.get("round")
        if round_spec:
            rounds = ";".join(f"{name}={int(n)}" for name, n in round_spec.items())
            prov += f' data-cs-source-round="{_esc(rounds)}"'
    elif source and source.get("unverified_reason"):
        prov = (f' data-cs-source-state="unverified"'
                f' data-cs-unverified-reason="{_esc(source["unverified_reason"])}"')
    return (
        f'<svg role="img" aria-label="{label}" viewBox="0 0 480 132" '
        f'width="480" height="132" style="max-width:100%;height:auto" '
        f'data-cs-chart="before-after"{prov}>'
        f'<text x="0" y="14" fill="currentColor" font-size="12">{_esc(metric)}</text>'
        f'<text x="0" y="40" fill="currentColor" font-size="11">{_esc(axis_before)}</text>'
        f'<rect x="64" y="30" width="{span}" height="14" rx="7" fill="currentColor" opacity="0.18"/>'
        f'<rect x="64" y="30" width="{wb}" height="14" rx="7" fill="currentColor" opacity="0.55" '
        f'data-cs-bar="before" data-cs-value="{_esc(before["label"])}"/>'
        f'<text x="64" y="58" fill="currentColor" font-size="11">'
        f'{_esc(before["label"])} &mdash; {_esc(before["note"])}</text>'
        f'<text x="0" y="84" fill="currentColor" font-size="11">{_esc(axis_after)}</text>'
        f'<rect x="64" y="74" width="{span}" height="14" rx="7" fill="currentColor" opacity="0.18"/>'
        f'<rect x="64" y="74" width="{wa}" height="14" rx="7" fill="currentColor" opacity="0.85" '
        f'data-cs-bar="after" data-cs-value="{_esc(after["label"])}"/>'
        f'<text x="64" y="102" fill="currentColor" font-size="11">'
        f'{_esc(after["label"])} &mdash; {_esc(after["note"])}</text>'
        f'<text x="0" y="126" fill="currentColor" font-size="10" opacity="0.7">'
        f'Bar length is proportional to the measured value; both figures appear in the study text.</text>'
        f'</svg>'
    )


def render_block(slug: str, spec: dict | None = None) -> str:
    """The full evidence block for one study."""
    spec = spec or STUDIES[slug]
    steps = "".join(f"<li>{_esc(s)}</li>" for s in spec["method"])
    limits = "".join(f"<li>{_esc(s)}</li>" for s in spec["limitations"])
    chart = render_chart(spec["metric"], spec["before"], spec["after"],
                         spec.get("source"), spec.get("axis", ("Before", "After")))
    caption = spec.get("caption", "Before and after on the same configuration. "
                                   "Both values are quoted in the study text above.")
    page = f"site/case-studies/{slug}.html"
    repro_scope = spec.get("repro_scope", "artifact-only")
    command = spec.get("repro_command") or (
        f"python3 scripts/check_case_study_sections.py --files {page}\n"
        f"python3 scripts/generate_project_overview_videos.py --only {spec['video_slug']}"
    )
    if repro_scope == "full":
        scope = spec["repro_note"]
    else:
        scope = (
            f"Artifact-only reproduction. This repository does not contain "
            f"{spec['missing_harness']}, so the measured numbers above cannot be "
            f"re-derived here and this command does not claim to re-run them. What it "
            f"does re-run is the page's own structural gate and the 30-second explainer "
            f"render; the measurement harness is named in the study's Artifacts section."
        )
    return f"""{START}
<section class="cs-evidence" aria-label="Study evidence: method, results, limitations, reproduce" style="margin:32px 0;padding:20px;border:1px solid var(--line);border-radius:14px;background:var(--panel)">
  <section data-cs-section="method" style="margin:0 0 24px">
    <h2>Method &mdash; How {_esc(spec['title'])} Was Measured</h2>
    <ol>{steps}</ol>
  </section>
  <section data-cs-section="results" style="margin:0 0 24px">
    <h2>Results Chart &mdash; {_esc(spec['metric'])}</h2>
    <figure style="margin:0">{chart}
      <figcaption style="font-size:13px;opacity:0.8">{_esc(caption)}</figcaption>
    </figure>
  </section>
  <section data-cs-section="limitations" style="margin:0 0 24px">
    <h2>Limitations &mdash; What These Numbers Do Not Show</h2>
    <ul>{limits}</ul>
  </section>
  <section data-cs-section="reproduce" data-cs-repro-scope="{_esc(repro_scope)}" style="margin:0">
    <h2>Reproduce &mdash; Copy-Paste Command</h2>
    <p class="cs-repro-scope" style="font-size:13.5px;opacity:0.85">{_esc(scope)}</p>
    <pre style="overflow-x:auto;padding:12px;border-radius:10px;background:var(--panel2)"><code>{_esc(command)}</code></pre>
  </section>
</section>
{END}"""


def inject(page_html: str, slug: str, spec: dict | None = None) -> str:
    """Insert or replace the evidence block immediately before `</main>`.

    Idempotent: an existing block (between the markers) is replaced, and a page
    that already carries the identical block comes back unchanged.
    """
    block = render_block(slug, spec)
    if START in page_html and END in page_html:
        head, rest = page_html.split(START, 1)
        _old, tail = rest.split(END, 1)
        return head + block + tail
    marker = "</main>"
    if marker not in page_html:
        raise ValueError("page has no </main> to anchor the evidence block")
    head, tail = page_html.rsplit(marker, 1)
    return head + block + "\n" + marker + tail


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render (and optionally inject) the mandatory case-study evidence block.")
    ap.add_argument("--slug", help="study slug from the template registry")
    ap.add_argument("--inject", metavar="PAGE", help="write the block into PAGE (idempotent)")
    ap.add_argument("--list", action="store_true", help="list registered studies")
    args = ap.parse_args(argv)

    if args.list:
        for slug, spec in STUDIES.items():
            print(f"  {slug}  ({spec['title']})")
        return 0
    if not args.slug:
        ap.error("--slug is required unless --list is given")
    if args.slug not in STUDIES:
        print(f"unknown slug {args.slug!r}", file=sys.stderr)
        return 2
    block = render_block(args.slug)
    if not args.inject:
        print(block)
        return 0
    path = Path(args.inject)
    original = path.read_text(encoding="utf-8")
    updated = inject(original, args.slug)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
        print(f"injected {args.slug} -> {path}")
    else:
        print(f"unchanged {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
