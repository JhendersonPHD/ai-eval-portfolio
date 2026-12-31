#!/usr/bin/env python3
"""CS 34 — Multi-Hop Search/RAG Citation Entailment & Accuracy-Latency-Token Pareto.

Deterministic, offline, stdlib-only (+ matplotlib for charts). A committed
snapshot of 4 `ops/research/search_hub.py` cache queries (state/research/
search_cache.sqlite, cached 2026-12-19) yields 32 passages; 24 answer claims
(16 gold written verbatim from their support passage, 8 planted never
entailed) are checked by a lexical entailment proxy: content-token coverage
of the claim inside the passage title+snippet. At each retrieval depth
d=1..8 an answerer cites, per claim, the best-coverage visible passage when
coverage >= CITE_MIN; entailment requires coverage >= ENTAIL_MIN. Metrics:
citation precision/recall, unsupported-claim hallucination rate, graded
accuracy (gold recall minus planted-citation rate), strict-query count, and
an assumed cost model over latency and prompt/completion tokens. Two
consecutive builds are byte-identical (no wall-clock fields; SEED recorded,
no stochastic component).

Reproduce:
    python3 citation_entailment_bench.py           # results.json + charts
    python3 citation_entailment_bench.py --calibrate   # coverage matrix
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

RUN_DIR = Path(__file__).resolve().parent
STUDY = "citation-entailment-pareto"
SCHEMA_VERSION = "citation-entailment-pareto/1"
SEED = 42
N_BOOT = 0

# Prompt-cache gate provenance API (consumed by verify_prompt_cache_repro.py):
# SEED, SEED_POLICY, ARTIFACT_METADATA_FIELDS, benchmark_config(), config_sha256().
SEED_POLICY = ("no stochastic component: scorers are pure functions over a "
               "committed fixture snapshot; SEED recorded for census "
               "continuity; N_BOOT=0; no wall-clock fields")
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")
CITE_MIN = 0.30
ENTAIL_MIN = 0.999
DEPTHS = list(range(1, 9))

# Cost model constants (assumed, not wall-clock measured; documented in CS 34).
RET_BASE_MS = 40
RET_PER_PASSAGE_MS = 11
TTFT_MS = 80
TPOT_MS = 9
PROMPT_BASE = 120
COMP_BASE = 30
COMP_PER_CITED = 14

STOPWORDS = frozenset("""
a an the and or of to in on for with by at from is are was were be been being
that this these those it its as into than then but not no nor so such we you
they he she her his i my your their our which what who whom when where why how
all each some any can will would could should may might must do does did has
have had up down out over under again further once here there about against
between during before after only own same too very just also per via more most
other others like well
""".split())

# --------------------------------------------------------------------------
# Fixture census: 4 search_hub cache queries x 8 passages = 32 passages.
# Verbatim snapshot of state/research/search_cache.sqlite rows (2026-12-19):
# fields title / url / snippet / source / published / score, cache rank order.
# --------------------------------------------------------------------------
QUERIES = {
    "q1": {
        "query": "multi-hop RAG citation entailment faithfulness eval 2026",
        "channel": "web",
        "cached_at": "2026-12-19T03:52:48Z",
    },
    "q2": {
        "query": "Qwen3 MoE serving MTP multi-token prediction optimization vllm sglang 2026",
        "channel": "ai",
        "cached_at": "2026-12-19T03:54:34Z",
    },
    "q3": {
        "query": "MCP tool discovery agent tool-use protocol ecosystem",
        "channel": "ai",
        "cached_at": "2026-12-19T03:57:24Z",
    },
    "q4": {
        "query": "JEPA world model evaluation benchmark 2026",
        "channel": "ai",
        "cached_at": "2026-12-19T03:52:56Z",
    },
}
QUERY_IDS = ["q1", "q2", "q3", "q4"]


def _p(title: str, url: str, snippet: str, source: str, published: str, score: float) -> dict:
    return {"title": title, "url": url, "snippet": snippet,
            "source": source, "published": published, "score": score}


PASSAGES: dict[str, list[dict]] = {
    "q1": [
        _p("RAG Evaluation Metrics: Measuring Retrieval-Augmented Generation Quality",
           "https://eval.qa/learn/rag-eval-metrics",
           "Measure retrieval quality, answer faithfulness, relevance, Feb 2026 GUIDE. Multi-Hop RAG Metrics. Only Entailment claims count as faithful. Faithfulness = ...",
           "kimi_search", "", 1.8),
        _p("AISVS/1.0/research/chapters/C07-Model-Behavior/C07-04-Source-Attribution-Citation-Integrity.md at main · OWASP/AISVS",
           "https://github.com/OWASP/AISVS/blob/main/1.0/research/chapters/C07-Model-Behavior/C07-04-Source-Attribution-Citation-Integrity.md",
           "Purpose 2024-2026 Research: Mechanistic Detection, Hybrid Retrieval, and Multi-Evidence Verification Internal-external hybrid reward for context-faithful RAG (CTRL-RAG, February 2026). CTRL-RAG reports that existing RAG-oriented reinforcement learning methods rely on external rewards that fail to evaluate document faithfulness, and proposes a Contrastive Likelihood Reward that directly optimizes t",
           "kimi_search", "", 1.8),
        _p("What Is an Alignment Metric (NLI)?",
           "https://futureagi.com/glossary/alignment-metric-nli/",
           "Why It Matters in Production LLM and Agent Systems Most LLM “wrong answers” are not stylistically wrong. they are fluent, confident, and factually unsupported. A summary that drops a key clause, a RAG answer that paraphrases a policy into the wrong commitment, a multi-hop response that combines two true premises into a false conclusion. Embedding similarity scores all of these as “close” because t",
           "kimi_search", "2026-05-07", 1.8),
        _p("Build software better, together",
           "https://github.com/topics/hotpotqa",
           "Here are 22 public repositories matching this topic... - Code - Issues - Pull requests Per-chunk RAG verification fails on multi-hop questions. Entailment: 0.951 AUC single-hop, 0.643 multi-hop. Full traces released. - Updated Aug 4, 2026 - Python - Code - Issues - Pull requests Local-only, graph-augmented, iteratively-reasoning, self-corrective RAG showcase on Apple Silicon — pushing toward publi",
           "kimi_search", "2026-07-18", 1.8),
        _p("Retrieval-Augmented Generation — Wiki",
           "https://ashitaorbis.com/understanding-ai/wiki/retrieval-augmented-generation/",
           "10.5 Evidence-aware generation and verification 1313. Practical architecture map for 2026 § A reasonable default architecture for a serious RAG system in 2026 looks like this: |Stage|Default choice|Upgrade path| |-|-|-| |Ingestion|Parse documents, preserve metadata, chunk by structure|Add contextual retrieval or late chunking| |Indexing|Dense vectors plus lexical index|Add sparse vectors, domain f",
           "kimi_search", "", 1.8),
        _p("Evidence Quality Reward (EQR)",
           "https://www.emergentmind.com/topics/evidence-quality-reward-eqr",
           "Updated 3 July 2026 - EQR is an entailment-based metric that assesses whether machine-generated Supportive-Evidence Notes logically support the final answer in QA systems. - It employs a calibrated NLI classifier within the EviNote-RAG framework to reward concise and faithful evidence extraction, reducing noise from multi-hop retrieval. - Integrating EQR into reinforcement learning leads to signif",
           "kimi_search", "2026-07-03", 1.8),
        _p("LLM Hallucination Detection: Cut Production Errors by 73%",
           "https://agileleadershipdayindia.org/blogs/ai-evals-engineer-discipline-hub/llm-hallucination-detection-production-framework.html",
           "Frequently Asked Questions (FAQ) What is LLM hallucination and how is it best detected in production? LLM hallucination occurs when a model generates false, unverified, or nonsensical information. It is best detected in production using a multi-layered framework that includes groundedness scoring, factuality LLM checks, and strict RAG faithfulness evaluations against known source documents. Which",
           "kimi_search", "2026-05-25", 1.8),
        _p("Retrieval-Augmented Generation",
           "https://app.ashitaorbis.com/understanding-ai/wiki/retrieval-augmented-generation",
           "13. Practical architecture map for 2026 A reasonable default architecture for a serious RAG system in 2026 looks like this: |Stage|Default choice|Upgrade path| |-|-|-| |Ingestion|Parse documents, preserve metadata, chunk by structure|Add contextual retrieval or late chunking| |Indexing|Dense vectors plus lexical index|Add sparse vectors, domain fields, graph index| |Retrieval|Hybrid first-stage re",
           "kimi_search", "", 1.8),
    ],
    "q2": [
        _p("Expert-Reviewed Benchmark and Domain-Specialized LLM for Subsurface Well-Log Interpretation",
           "https://huggingface.co/papers/2612.29327",
           "Well-log interpretation requires reasoning over long, multivariate, depth-indexed measurements. The oil and gas industry relies on it to identify hydrocarbon-bearing zones, estimate reserves, and plan well completions. Although large language models (LLMs) could accelerate this process, how well they handle it is largely unknown. We introduce WellLogBench, the first expert-reviewed benchmark for t",
           "huggingface_daily_papers", "2026-12-17T18:27:25.000Z", 2.0),
        _p("⚙️ AI Infrastructure Digest 2026-08-15",
           "https://github.com/duanyytop/agents-radar/issues/2722",
           "AI Infrastructure Digest 2026-08-15 > Generated: 2026-08-14 23:11 UTC | Projects covered: 6 - vLLM - SGLang - llama.cpp - Ollama - LiteLLM - Unsloth --- Cross-Project Comparison Cross-Project AI Infrastructure Report — 2026-08-15 _Data window: 24-hour digests from vLLM, SGLang, llama.cpp, Ollama, LiteLLM, Unsloth_ --- 1. Ecosystem Overview The ecosystem is in \"Day-0 chase\" mode: all major inferenc",
           "kimi_search", "2026-08-14", 1.8),
        _p("VibeSys Builds a Qwen3.5-397B Engine on MI300A, 2.3× Tuned SGLang",
           "https://syfi.cs.washington.edu/blog/2026-10-08-qwen35-mi300a/",
           "VibeSys supports optimizing well-optimized serving engines like SGLang and vLLM, model's built-in multi-token-prediction (MTP) head and 4 draft ...",
           "kimi_search", "2026-10-08", 1.8),
        _p("Qwen3.6 27B and 35B-A3B on one card (July and August 2026)",
           "https://cmp.wiki/wiki/Qwen3.6_27B_and_35B-A3B_on_one_card_(July_and_August_2026)",
           "Before Qwen3.8 arrived, Qwen3.6 27B (dense) and Qwen3.6 35B-A3B (MoE, about 3B active) were the models most owners ran on one unlocked card. This page collects the single-card reports from July and August 2026 by engine: the first vLLM references, the 10 GB card at its 40 GB profile, llama.cpp, vLLM tuning, SGLang, the 35B-A3B MoE, and the July argument about MTP. Every number is one person's or o",
           "kimi_search", "2026-11-01", 1.8),
        _p("调查研究-194 Qwen3 MoE vs Dense 怎么选？2026 工程部署视角完整指南_武子康的技术博客_51CTO博客",
           "https://blog.51cto.com/wuzikang/14813129",
           "Qwen3 MoE vs Dense 怎么选？2026 工程部署视角完整指南 错误速查卡 |症状|根因|定位|修复| |-|-|-|-| |部署 30B-A3B 时 OOM，以为显存按 3B 估算就够|误把 active 参数当作总权重|查看 `nvidia-smi` 加载后权重占用 ≈ 30B × 精度|按总权重 + KV cache + 并发估算显存，必要时量化或上 CPU offload| |MoE 低并发短请求比 Dense 还慢|调度 / 路由 / kernel 开销未被 batch 摊薄|用 vLLM、SGLang profiler 看 expert dispatch 时延|调大 batch、切换框架（vLLM/SGLang）、改用 Dense 处理实时短请求| |MoE 服务 p99 抖动大|专家负载不均 + 路由抖动|",
           "kimi_search", "2026-07-31", 1.8),
        _p("Day 1 with Qwen3.8-2.4T-A95B: Twice Kimi-K3's Throughput on One 8x B300 Node - Blog",
           "https://blog.us.fixstars.com/day-1-with-qwen3-8-2-4t-a95b-twice-kimi-k3s-throughput-on-one-8x-b300-node/",
           "Built-in MTP (Multi-Token Prediction) module. Reasoning modes ... Serving a 754B MoE Model on a Single 8-GPU Node: Optimizing GLM- Oct ...",
           "kimi_search", "2026-08-13", 1.8),
        _p("调查研究-194 Qwen3 MoE vs Dense 怎么选？2026 工程部署视角完整指南",
           "https://juejin.cn/post/7654903809819967534",
           "调查研究-194 Qwen3 MoE vs Dense 怎么选？2026 工程部署视角完整指南 Qwen3 MoE vs Dense 怎么选？2026 工程部署视角完整指南 错误速查卡 |症状|根因|定位|修复| |-|-|-|-| |部署 30B-A3B 时 OOM，以为显存按 3B 估算就够|误把 active 参数当作总权重|查看 `nvidia-smi` 加载后权重占用 ≈ 30B × 精度|按总权重 + KV cache + 并发估算显存，必要时量化或上 CPU offload| |MoE 低并发短请求比 Dense 还慢|调度 / 路由 / kernel 开销未被 batch 摊薄|用 vLLM、SGLang profiler 看 expert dispatch 时延|调大 batch、切换框架（vLLM/SGLang）、改用 Dense 处理实时短请",
           "kimi_search", "2026-06-25", 1.8),
        _p("Qwen3.8-Flash-Next API 评测 2026：125B MoE + GDN/QSA 混合注意力",
           "https://apirank.vip/zh/tutorials/qwen3-8-flash-next-api-review-2026",
           "自部署 Flash-Next（开放权重） HF 仓库是 Qwen/Qwen3.8-Flash-Next。125B MoE 加上 51B N-gram 嵌入和 4B MTP，总参数约 180B；fp16 下磁盘占用约 360 GB，把 N-gram 嵌入留在 fp8 后实际加载 220-260 GB。生产托管意味着 4×H100 或 4×A100-80GB 节点；研究用托管一台 8×H100 即可。vLLM 0.6+ 或 SGLang 都支持 `Qwen4ExpForConditionalGeneration` 架构类。 ``` vLLM serve 示例（以 HF 仓库 README 当前 flag 为准） python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.8-Flash-Next --tensor-parall",
           "kimi_search", "2026-08-28", 1.8),
    ],
    "q3": [
        _p("Agentic Behavioral Perception with SubtleLens: Evolving Harnesses for Nonverbal Shifts in Dyadic Interaction",
           "https://huggingface.co/papers/2612.29005",
           "In face-to-face conversation, unspoken meaning often surfaces through fleeting nonverbal shifts: brief visual or vocal departures from personal baselines in dyadic context. Prior paradigms treat behavior as fixed-label clip classification or generic video QA, missing dyadic interaction. We introduce Agentic Behavioral Perception, framing behavioral observation as active, context-grounded investiga",
           "huggingface_daily_papers", "2026-12-17T15:58:28.000Z", 2.25),
        _p("Training at the Capability Frontier: Self-Improving Search Agents via Policy-Guided Task Synthesis",
           "https://huggingface.co/papers/2612.28290",
           "Search lets agents investigate questions beyond their training data by combining evidence across pages. Post-training can teach agents to retain findings over long searches, judge when the evidence supports an answer, and choose tools and queries to fill gaps. Developing these skills, however, requires repeated, potentially costly searches and questions that remain challenging as the agent improve",
           "huggingface_daily_papers", "2026-12-17T09:52:55.000Z", 2.0),
        _p("DECIDE Benchmark: Decision Evaluation in Calls",
           "https://huggingface.co/papers/2612.28106",
           "Voice AI call systems are rapidly transforming from scripted interactive voice response menus to smarter systems that can hold human-like conversations. They are getting widely adopted in customer-facing settings like banking, finance and healthcare. A majority of voice AI systems work on a cascaded architecture, where an automatic speech recognition (ASR) model transcribes the speech to text, and",
           "huggingface_daily_papers", "2026-12-17T07:40:36.000Z", 2.0),
        _p("SCILINEAGE, a Structural Framework for Survey Timing Audit, White Space Prediction, and Living Domain Genealogies",
           "https://huggingface.co/papers/2612.24627",
           "Research in artificial intelligence now moves faster than static surveys can capture. As tens of thousands of preprints appear each year, the bottleneck is no longer writing prose for a known topic. Instead, two upstream problems must be solved. It must first be decided when and where a new survey is warranted. It must then be tracked how a domain evolves without erasing its history. Existing auto",
           "huggingface_daily_papers", "2026-12-15T00:00:00.000Z", 2.0),
        _p("MCP-Zero: Active Tool Discovery for Autonomous LLM Agents",
           "https://arxiv.org/abs/2506.01056",
           "We construct MCP-tools, a comprehensive dataset of 308 MCP servers and 2,797 tools from the official Model-Context-Protocol repository. Experiments demonstrate that MCP-Zero preserves agent autonomy while achieving substantial efficiency gains: (i) accurate tool selection from nearly 3k candidates across 248.1k tokens; (ii) 98\\% reduction in token consumption on APIBank while maintaining high accu",
           "kimi_search", "2025-06-01", 1.8),
        _p("N8n AI Agent: DVM MCP Client for LLM Tool Discovery",
           "https://mcpmarket.com/server/n8n-ai-agent-dvm-client",
           "This project provides n8n workflows to create an AI Agent capable of discovering and using Model Context Protocol (MCP) Server Tools served as Data Vending Machines (DVM) over the Nostr network. The agent can query the network for available tools, post requests, wait for responses, and read the results, enabling it to utilize tools it doesn't have locally installed. This overcomes the limitation o",
           "kimi_search", "", 1.8),
        _p("Tool Use and Agent Protocol History and Timeline - Function Calling, MCP, and A2A | hidekazu-konishi.com",
           "https://hidekazu-konishi.com/entry/tool_use_and_agent_protocol_history_and_timeline.html",
           "Tool Use and Agent Protocol Historical Timeline (Updates from October 6, 2022) |Date|Event| |-|-| |2025-07-16|AWS announces Amazon Bedrock AgentCore in preview. AgentCore is a set of services - Runtime, Memory, Gateway, Identity, Browser, Code Interpreter, and Observability - for building and operating agents at scale with any framework, with support for MCP and A2A. Source: Amazon Bedrock AgentCo",
           "kimi_search", "2026-11-20", 1.8),
        _p("Tool Use vs MCP",
           "https://www.metavert.io/compare/tool-use-vs-model-context-protocol",
           "The Bottom Line In 2026, the answer is clear: use both, but invest in MCP. Function calling is the universal primitive — every agent uses it, and it's not going away. But treating it as your integration strategy is like building a web application with raw TCP sockets. It works, but it doesn't scale, it doesn't interoperate, and it forces you to solve problems that the ecosystem has already solved",
           "kimi_search", "2026-03-24", 1.8),
    ],
    "q4": [
        _p("RoboForcing: Streaming Action-Conditioned World Models across Embodiments",
           "https://huggingface.co/papers/2612.28590",
           "Action-conditioned video world models offer a promising approach to simulating physical interactions for embodied AI. To support applications such as policy learning, evaluation, and planning, these models need to learn from diverse sources of physical interactions, faithfully follow commanded actions, and efficiently generate future observations. However, learning from diverse sources is challeng",
           "huggingface_daily_papers", "2026-12-17T13:00:36.000Z", 2.0),
        _p("Rethinking Exploration in Online RL with Diffusion-Based Robot Policies",
           "https://huggingface.co/papers/2612.17766",
           "Reinforcement learning (RL) offers a promising approach to post-training diffusion-based generalist robot policies through interaction. However, exploration spans a high-dimensional space across denoising steps, action chunks, and task episodes, making useful behavioral variations difficult to discover. Guided by an inference-time study of pretrained policies, we propose PACE-GRPO (Persistent Acti",
           "huggingface_daily_papers", "2026-12-10T23:14:40.000Z", 2.0),
        _p("DangerWorld for Safer Policy: Learning Safety-critical World Models for Safer Autonomous Driving Policies",
           "https://huggingface.co/papers/2612.29367",
           "World models offer a scalable way to generate autonomous driving scenarios for policy training and evaluation. However, current world models are predominantly trained on safe driving clips and are therefore biased towards generating nominally safe future rollouts, even when the observed driving history indicates unsafe behavior in safety-critical scenarios. To address this, we present DangerWorld,",
           "huggingface_daily_papers", "2026-12-17T00:00:00.000Z", 2.0),
        _p("DECIDE Benchmark: Decision Evaluation in Calls",
           "https://huggingface.co/papers/2612.28106",
           "Voice AI call systems are rapidly transforming from scripted interactive voice response menus to smarter systems that can hold human-like conversations. They are getting widely adopted in customer-facing settings like banking, finance and healthcare. A majority of voice AI systems work on a cascaded architecture, where an automatic speech recognition (ASR) model transcribes the speech to text, and",
           "huggingface_daily_papers", "2026-12-17T07:40:36.000Z", 2.0),
        _p("JEPA-SORT: World-Model Embeddings Improve Deep-Sea Multi-Object Tracking on Visually Homogeneous Fauna",
           "https://www.biorxiv.org/content/10.64898/2026.10.07.757484v1.full",
           "by A Tillinghast-Raby · 2026 — We provide a benchmark of twelve ROV transects surveying deep-sea sessile communities and evaluate JEPA-SORT against standard MOT algorithms",
           "kimi_search", "", 1.8),
        _p("GitHub - ginwind/VLA-JEPA: [ECCV 2026] VLA-JEPA: Enhancing Vision-Language-Action Model with Latent World Model",
           "https://github.com/ginwind/VLA-JEPA/",
           "📊 Evaluation LIBERO-Plus - LIBERO-Plus setup: Clone the LIBERO-Plus repository: https://github.com/sylvestf/LIBERO-plus. In `./examples/LIBERO-Plus/libero_plus_init.py`, update line 121 to point to your `LIBERO-Plus/libero/libero/benchmark/task_classification.json`. Replace the original `LIBERO-Plus/libero/libero/benchmark/__init__.py` with the provided modified implementation (see `./examples/LIB",
           "kimi_search", "2026-02-10", 1.8),
        _p("JEPA world models need a better benchmark than Push-T",
           "https://haddyalchaer.com/pusht-pro",
           "On the standard Push-T evaluation, a policy with no world model scores 90% against LeWM's 94%. Push-T Pro is a version where that lookup scores 1%.",
           "kimi_search", "", 1.8),
        _p("JEPA world model solves contact-physics benchmark at 97% (interactive article)",
           "https://haddyalchaer.com/playwm",
           "Introducing PlayWM, which solves 97% of 500 sealed test tasks on Push-T Pro, LeWM's paper reports 96% [2]. against 29 px and 10° in the standard evaluation,",
           "kimi_search", "", 1.8),
    ],
}

# --------------------------------------------------------------------------
# Claims: 16 gold (4 per query, verbatim substrings of their support passage
# snippet → coverage 1.0) + 8 planted (2 per query, never entailed).
# support = cache rank of the entailing passage (gold only).
# --------------------------------------------------------------------------
CLAIMS: list[dict] = [
    {"id": "q1g1", "query": "q1", "kind": "gold", "support": 3,
     "text": "Per-chunk RAG verification fails on multi-hop questions. Entailment: 0.951 AUC single-hop, 0.643 multi-hop."},
    {"id": "q1g2", "query": "q1", "kind": "gold", "support": 5,
     "text": "EQR is an entailment-based metric that assesses whether machine-generated Supportive-Evidence Notes logically support the final answer in QA systems."},
    {"id": "q1g3", "query": "q1", "kind": "gold", "support": 2,
     "text": "a multi-hop response that combines two true premises into a false conclusion"},
    {"id": "q1g4", "query": "q1", "kind": "gold", "support": 0,
     "text": "Only Entailment claims count as faithful."},
    {"id": "q1p1", "query": "q1", "kind": "planted", "support": None,
     "text": "The Qwen3 MoE serving stack doubles throughput with built-in MTP."},
    {"id": "q1p2", "query": "q1", "kind": "planted", "support": None,
     "text": "RAG faithfulness evaluations detect hallucination in production against known source documents."},
    {"id": "q2g1", "query": "q2", "kind": "gold", "support": 2,
     "text": "VibeSys supports optimizing well-optimized serving engines like SGLang and vLLM"},
    {"id": "q2g2", "query": "q2", "kind": "gold", "support": 5,
     "text": "Built-in MTP (Multi-Token Prediction) module."},
    {"id": "q2g3", "query": "q2", "kind": "gold", "support": 3,
     "text": "This page collects the single-card reports from July and August 2026 by engine"},
    {"id": "q2g4", "query": "q2", "kind": "gold", "support": 1,
     "text": "Projects covered: 6 - vLLM - SGLang - llama.cpp - Ollama - LiteLLM - Unsloth"},
    {"id": "q2p1", "query": "q2", "kind": "planted", "support": None,
     "text": "SGLang and vLLM both ship built-in multi-token prediction for Qwen3 MoE."},
    {"id": "q2p2", "query": "q2", "kind": "planted", "support": None,
     "text": "JEPA world models need a benchmark harder than Push-T."},
    {"id": "q3g1", "query": "q3", "kind": "gold", "support": 4,
     "text": "We construct MCP-tools, a comprehensive dataset of 308 MCP servers and 2,797 tools from the official Model-Context-Protocol repository."},
    {"id": "q3g2", "query": "q3", "kind": "gold", "support": 6,
     "text": "AgentCore is a set of services - Runtime, Memory, Gateway, Identity, Browser, Code Interpreter, and Observability - for building and operating agents at scale with any framework, with support for MCP and A2A."},
    {"id": "q3g3", "query": "q3", "kind": "gold", "support": 7,
     "text": "In 2026, the answer is clear: use both, but invest in MCP."},
    {"id": "q3g4", "query": "q3", "kind": "gold", "support": 1,
     "text": "Post-training can teach agents to retain findings over long searches, judge when the evidence supports an answer, and choose tools and queries to fill gaps."},
    {"id": "q3p1", "query": "q3", "kind": "planted", "support": None,
     "text": "JEPA-SORT tracks deep-sea fauna with world-model embeddings."},
    {"id": "q3p2", "query": "q3", "kind": "planted", "support": None,
     "text": "The MCP catalog exceeded ten thousand entries by mid-2026."},
    {"id": "q4g1", "query": "q4", "kind": "gold", "support": 6,
     "text": "a policy with no world model scores 90% against LeWM's 94%"},
    {"id": "q4g2", "query": "q4", "kind": "gold", "support": 7,
     "text": "PlayWM, which solves 97% of 500 sealed test tasks on Push-T Pro"},
    {"id": "q4g3", "query": "q4", "kind": "gold", "support": 4,
     "text": "a benchmark of twelve ROV transects surveying deep-sea sessile communities"},
    {"id": "q4g4", "query": "q4", "kind": "gold", "support": 0,
     "text": "Action-conditioned video world models offer a promising approach to simulating physical interactions for embodied AI."},
    {"id": "q4p1", "query": "q4", "kind": "planted", "support": None,
     "text": "Push-T Pro scores 1% for policies without world models."},
    {"id": "q4p2", "query": "q4", "kind": "planted", "support": None,
     "text": "Qwen3 MoE serving beats dense models on MTP throughput."},
]


# --------------------------------------------------------------------------
# Lexical entailment proxy (deterministic). Coverage = |claim ∩ passage| /
# |claim| over content tokens (lowercased [a-z0-9]+, len>=2, no stopwords)
# of the passage title + " " + snippet.
# --------------------------------------------------------------------------
def content_tokens(text: str) -> set:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) >= 2 and t not in STOPWORDS}


def passage_text(passage: dict) -> str:
    return passage["title"] + " " + passage["snippet"]


def coverage(claim_text: str, passage: dict) -> float:
    ct = content_tokens(claim_text)
    if not ct:
        return 0.0
    pt = content_tokens(passage_text(passage))
    return len(ct & pt) / len(ct)


def best_citation(claim: dict, passages: list[dict]) -> tuple:
    """Return (rank, coverage) of the best visible passage for a claim.

    Ties resolve to the lowest rank. rank is None when no visible passage
    reaches CITE_MIN.
    """
    best_rank, best_cov = None, -1.0
    for rank, passage in enumerate(passages):
        cov = coverage(claim["text"], passage)
        if cov > best_cov or (cov == best_cov and best_rank is not None and rank < best_rank):
            best_rank, best_cov = rank, cov
    if best_rank is None or best_cov < CITE_MIN:
        return None, max(best_cov, 0.0)
    return best_rank, best_cov


def passage_tokens(passage: dict) -> int:
    return (len(passage["title"]) + len(passage["snippet"])) // 4


# --------------------------------------------------------------------------
# Evaluation over retrieval depths.
# --------------------------------------------------------------------------
def evaluate_depth(d: int) -> dict:
    per_query: dict[str, dict] = {}
    tot = {"cited": 0, "entailed": 0, "planted_cited": 0, "strict": 0,
           "latency_ms": 0.0, "prompt_tokens": 0, "completion_tokens": 0}
    for qid in QUERY_IDS:
        passages = PASSAGES[qid][:d]
        qclaims = [c for c in CLAIMS if c["query"] == qid]
        q = {"cited": 0, "entailed": 0, "gold_entailed": 0, "planted_cited": 0,
             "strict": True, "latency_ms": 0.0, "completion_tokens": 0}
        for claim in qclaims:
            rank, cov = best_citation(claim, passages)
            if rank is None:
                if claim["kind"] == "gold":
                    q["strict"] = False
                continue
            q["cited"] += 1
            if claim["kind"] == "planted":
                q["planted_cited"] += 1
            ent = coverage(claim["text"], passages[rank]) >= ENTAIL_MIN
            if ent:
                q["entailed"] += 1
                if claim["kind"] == "gold":
                    q["gold_entailed"] += 1
            else:
                q["strict"] = False
        q["latency_ms"] = (RET_BASE_MS + d * RET_PER_PASSAGE_MS + TTFT_MS
                           + (COMP_BASE + q["cited"] * COMP_PER_CITED) * TPOT_MS)
        q["completion_tokens"] = COMP_BASE + q["cited"] * COMP_PER_CITED
        q["prompt_tokens"] = PROMPT_BASE + sum(passage_tokens(p) for p in passages)
        strict = q["strict"] and q["gold_entailed"] == 4
        q["strict"] = strict
        per_query[qid] = {k: (round(v, 4) if isinstance(v, float) else v)
                          for k, v in q.items()}
        tot["cited"] += q["cited"]
        tot["entailed"] += q["entailed"]
        tot["planted_cited"] += q["planted_cited"]
        tot["strict"] += 1 if strict else 0
        tot["latency_ms"] += q["latency_ms"]
        tot["prompt_tokens"] += q["prompt_tokens"]
        tot["completion_tokens"] += q["completion_tokens"]

    recall = tot["entailed"] / 16.0
    planted_rate = tot["planted_cited"] / 8.0
    record = {
        "depth": d,
        "cited": tot["cited"],
        "entailed_cited": tot["entailed"],
        "planted_cited": tot["planted_cited"],
        "precision": round(tot["entailed"] / tot["cited"], 4) if tot["cited"] else 0.0,
        "recall": round(recall, 4),
        "hallucination_rate": round((24 - tot["entailed"]) / 24.0, 4),
        "accuracy": round(recall - planted_rate, 4),
        "strict_queries": tot["strict"],
        "latency_ms": round(tot["latency_ms"], 4),
        "prompt_tokens": tot["prompt_tokens"],
        "completion_tokens": tot["completion_tokens"],
        "total_tokens": tot["prompt_tokens"] + tot["completion_tokens"],
        "per_query": per_query,
    }
    return record


def pareto_frontier(depths: list[dict]) -> list:
    """Non-dominated (latency, accuracy) points: no other point with
    accuracy >= and latency <= (one strict)."""
    frontier = []
    for pt in depths:
        dominated = any(
            (o["accuracy"] >= pt["accuracy"] and o["latency_ms"] <= pt["latency_ms"]
             and (o["accuracy"] > pt["accuracy"] or o["latency_ms"] < pt["latency_ms"]))
            for o in depths if o is not pt)
        if not dominated:
            frontier.append(pt)
    return sorted(frontier, key=lambda p: p["latency_ms"])


def benchmark_config() -> dict:
    """The pinned benchmark configuration (prompt-cache gate provenance API)."""
    return {
        "study": STUDY, "schema_version": SCHEMA_VERSION, "seed": SEED,
        "n_boot": N_BOOT, "cite_min": CITE_MIN, "entail_min": ENTAIL_MIN,
        "depths": DEPTHS, "stopwords": sorted(STOPWORDS),
        "queries": {qid: QUERIES[qid] for qid in QUERY_IDS},
        "cost_model": {
            "ret_base_ms": RET_BASE_MS, "ret_per_passage_ms": RET_PER_PASSAGE_MS,
            "ttft_ms": TTFT_MS, "tpot_ms": TPOT_MS, "prompt_base": PROMPT_BASE,
            "comp_base": COMP_BASE, "comp_per_cited": COMP_PER_CITED,
            "passage_tokens": "(len(title) + len(snippet)) // 4"},
    }


def config_sha256() -> str:
    """SHA-256 of the RFC 8785 canonical form of benchmark_config().

    Matches verify_prompt_cache_repro.canonical_config_hash: sorted keys,
    compact separators, raw UTF-8. Every config key is ASCII, so code-point
    and UTF-16 sort orders coincide.
    """
    payload = json.dumps(benchmark_config(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_results() -> dict:
    depths = [evaluate_depth(d) for d in DEPTHS]
    frontier = pareto_frontier(depths)
    frontier_depths = [p["depth"] for p in frontier]
    dominated = [p["depth"] for p in depths if p["depth"] not in frontier_depths]
    marginal = []
    for a, b in zip(frontier, frontier[1:]):
        if b["accuracy"] > a["accuracy"]:
            marginal.append({
                "from_depth": a["depth"], "to_depth": b["depth"],
                "ms_per_accuracy_point": round(
                    (b["latency_ms"] - a["latency_ms"]) / (b["accuracy"] - a["accuracy"]), 2),
            })
    census = {
        "queries": len(QUERY_IDS),
        "passages": sum(len(v) for v in PASSAGES.values()),
        "claims": len(CLAIMS),
        "gold_claims": sum(1 for c in CLAIMS if c["kind"] == "gold"),
        "planted_claims": sum(1 for c in CLAIMS if c["kind"] == "planted"),
        "queries_by_channel": {
            ch: sum(1 for q in QUERIES.values() if q["channel"] == ch)
            for ch in sorted({q["channel"] for q in QUERIES.values()})},
    }
    config = benchmark_config()
    config_sha = config_sha256()

    best = max(depths, key=lambda p: p["accuracy"])
    headline = {
        "best_accuracy_depth": best["depth"],
        "best_accuracy": best["accuracy"],
        "pareto_frontier_depths": frontier_depths,
        "dominated_depths": dominated,
        "marginal_ms_per_accuracy_point": marginal,
        "hallucination_floor": depths[-1]["hallucination_rate"],
        "strict_queries_at_max_depth": depths[-1]["strict_queries"],
    }
    return {
        "study": STUDY,
        "schema_version": SCHEMA_VERSION,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "n_boot": N_BOOT,
        "thresholds": {"cite_min": CITE_MIN, "entail_min": ENTAIL_MIN},
        "cost_model": config["cost_model"],
        "config": config,
        "config_sha256": config_sha,
        "dataset_census": census,
        "queries": {qid: {**QUERIES[qid],
                          "passages": [{"rank": r, **p} for r, p in enumerate(PASSAGES[qid])]}
                    for qid in QUERY_IDS},
        "claims": CLAIMS,
        "depths": depths,
        "headline": headline,
        "artifacts": {
            "results_json": "results.json",
            "chart_png": "citation_pareto_chart.png",
            "chart_svg": "citation_pareto_chart.svg",
        },
    }


def write_charts(results: dict) -> tuple:
    import re as _re
    from xml.sax.saxutils import escape as _xml_escape
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({
        "svg.hashsalt": "citation-entailment-pareto",
        "svg.fonttype": "none",
        "figure.facecolor": "#0f1319",
        "axes.facecolor": "#141922",
        "savefig.facecolor": "#0f1319",
        "savefig.edgecolor": "#2f3947",
        "axes.edgecolor": "#2f3947",
        "axes.labelcolor": "#c2cbda",
        "axes.titlecolor": "#e9edf4",
        "text.color": "#e9edf4",
        "xtick.color": "#98a6bc",
        "ytick.color": "#98a6bc",
        "grid.color": "#242c38",
        "patch.edgecolor": "#2f3947",
        "legend.facecolor": "#1a2029",
        "legend.edgecolor": "#2f3947",
        "legend.labelcolor": "#e9edf4",
    })
    import matplotlib.pyplot as plt

    def _annotate_svg_a11y(svg_path: Path, title: str, desc: str) -> None:
        text = svg_path.read_text(encoding="utf-8")
        slug = _re.sub(r"[^a-z0-9]+", "-", svg_path.stem.lower()).strip("-") or "chart"
        tid, did = f"{slug}-title", f"{slug}-desc"
        et = _xml_escape(title, {'"': "&quot;"})
        ed = _xml_escape(desc, {'"': "&quot;"})
        text = _re.sub(rf'<title id="{_re.escape(tid)}">.*?</title>\s*', "", text, flags=_re.S)
        text = _re.sub(rf'<desc id="{_re.escape(did)}">.*?</desc>\s*', "", text, flags=_re.S)

        def _inject(m):
            tag = m.group(0)
            for attr in ("role", "aria-label", "aria-labelledby"):
                tag = _re.sub(rf'\s+{attr}="[^"]*"', "", tag)
            return tag[:-1] + f' role="img" aria-label="{et}" aria-labelledby="{tid} {did}">'

        text = _re.sub(r"<svg\b[^>]*>", _inject, text, count=1)
        block = f'\n <title id="{tid}">{et}</title>\n <desc id="{did}">{ed}</desc>'
        text = _re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + block, text, count=1)
        text = _re.sub(r"<dc:date>[^<]*</dc:date>", "<dc:date/>", text)
        svg_path.write_text(text, encoding="utf-8")

    depths = results["depths"]
    frontier = results["headline"]["pareto_frontier_depths"]
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.8))

    # Panel 1 — accuracy/latency/token Pareto scatter.
    ax = axes[0]
    xs = [p["latency_ms"] for p in depths]
    ys = [p["accuracy"] for p in depths]
    ss = [p["total_tokens"] / 6.0 for p in depths]
    ax.scatter(xs, ys, s=ss, c="#5b9dff", alpha=0.82, edgecolors="#93c5fd", zorder=3)
    fx = [p["latency_ms"] for p in depths if p["depth"] in frontier]
    fy = [p["accuracy"] for p in depths if p["depth"] in frontier]
    ax.plot(fx, fy, color="#f87171", lw=1.8, ls="--", zorder=2, label="Pareto frontier")
    for p in depths:
        ax.annotate(f"d={p['depth']}", (p["latency_ms"], p["accuracy"]),
                    textcoords="offset points", xytext=(6, 6), fontsize=8, color="#e9edf4")
    ax.set_xlabel("Assumed latency (ms, 4-query aggregate)")
    ax.set_ylabel("Graded accuracy (gold recall − planted-citation rate)")
    ax.set_title("Accuracy–latency Pareto (bubble = total tokens / 6)")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.65)

    # Panel 2 — per-depth quality bars.
    ax = axes[1]
    x = range(len(depths))
    w = 0.2
    series = [("precision", "#5b9dff"), ("recall", "#3ddc97"),
              ("1 − hallucination", "#ffb454"), ("accuracy", "#f87171")]
    vals = [[p["precision"] for p in depths],
            [p["recall"] for p in depths],
            [round(1 - p["hallucination_rate"], 4) for p in depths],
            [p["accuracy"] for p in depths]]
    for j, ((label, color), vs) in enumerate(zip(series, vals)):
        ax.bar([i + (j - 1.5) * w for i in x], vs, width=w, color=color, label=label)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"d={p['depth']}" for p in depths])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Rate")
    ax.set_title("Quality metrics by retrieval depth")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.65, axis="y")

    fig.suptitle("CS 34 — Citation Entailment × Accuracy-Latency-Token Pareto "
                 "(4 cached queries, 24 claims, lexical entailment proxy)", fontsize=11, color="#e9edf4")
    fig.tight_layout()
    png_path = RUN_DIR / "citation_pareto_chart.png"
    svg_path = RUN_DIR / "citation_pareto_chart.svg"
    fig.savefig(png_path, dpi=160, metadata={"Software": None})
    fig.savefig(svg_path, metadata={"Date": None})
    plt.close(fig)
    _annotate_svg_a11y(
        svg_path,
        "CS 34 — Citation entailment accuracy-latency-token Pareto chart",
        "Two-panel figure showing an accuracy-versus-latency Pareto scatter plot with token-scaled bubbles and grouped quality metric bars (precision, recall, 1 minus hallucination, and accuracy) by retrieval depth.",
    )
    return png_path.read_bytes(), svg_path.read_bytes()


def calibrate() -> None:
    """Print the coverage matrix: gold vs support, planted max, leak ranks."""
    for claim in CLAIMS:
        passages = PASSAGES[claim["query"]]
        covs = [coverage(claim["text"], p) for p in passages]
        best_rank = max(range(len(covs)), key=lambda i: (covs[i], -i))
        sup = claim["support"]
        note = ""
        if claim["kind"] == "gold":
            note = "OK" if abs(covs[sup] - 1.0) < 1e-9 else f"SUPPORT!=1.0 ({covs[sup]:.3f})"
        else:
            note = f"leak@rank{best_rank}" if covs[best_rank] >= CITE_MIN else "no-leak"
        print(f"{claim['id']:6s} {claim['kind']:7s} support={sup} "
              f"cov@support={covs[sup] if sup is not None else float('nan'):.3f} "
              f"best={covs[best_rank]:.3f}@p{best_rank} {note}")
    for d in DEPTHS:
        unent = []
        for claim in CLAIMS:
            rank, cov = best_citation(claim, PASSAGES[claim["query"]][:d])
            if rank is not None and cov < ENTAIL_MIN:
                unent.append(f"{claim['id']}@p{rank}:{cov:.2f}")
        print(f"d={d} unentailed-cited: {' '.join(unent) or '-'}")
    for d in DEPTHS:
        r = evaluate_depth(d)
        print(f"d={d} cited={r['cited']} entailed={r['entailed_cited']} "
              f"planted={r['planted_cited']} prec={r['precision']} rec={r['recall']} "
              f"halluc={r['hallucination_rate']} acc={r['accuracy']} "
              f"strict={r['strict_queries']} lat={r['latency_ms']}ms "
              f"tok={r['total_tokens']}")


def main() -> dict:
    if "--calibrate" in sys.argv:
        calibrate()
        return {}
    results = build_results()
    write_charts(results)
    (RUN_DIR / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for r in results["depths"]:
        print(f"d={r['depth']} prec={r['precision']} rec={r['recall']} "
              f"halluc={r['hallucination_rate']} acc={r['accuracy']} "
              f"strict={r['strict_queries']} lat={r['latency_ms']}ms "
              f"tok={r['total_tokens']}")
    print("headline:", json.dumps(results["headline"], indent=2))
    return results


if __name__ == "__main__":
    main()
