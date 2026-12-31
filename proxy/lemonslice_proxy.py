#!/usr/bin/env python3
"""Server-side LemonSlice interactive avatar proxy (stdlib only).

Security properties:
- Reads LEMONSLICE_API_KEY and optional LEMONSLICE_AGENT_ID strictly from the
  environment or `~/.config/work2027/lemonslice.env` on the server.
- Never logs, echoes, or returns the API key in responses or error payloads.
- Strict CORS allowlist, per-IP sliding-window rate limiter, daily session cap,
  and JSON request validation.
- Supports the documented LemonSlice Hosted Pipeline endpoint:
  POST https://lemonslice.com/api/liveai/rooms  (header: X-API-Key)
- Also exposes POST /api/avatar/ask for grounded text Q&A over Jonathon's PhD
  background and all 36 AI-evaluation case studies.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

LEMONSLICE_ROOMS_URL = "https://lemonslice.com/api/liveai/rooms"
DEFAULT_ENV_FILE = Path.home() / ".config" / "work2027" / "lemonslice.env"
DEFAULT_ALLOWED_ORIGINS = (
    "https://jonathonhendersonphd.com",
    "https://www.jonathonhendersonphd.com",
    "https://jhendersonphd.github.io",
)
MAX_BODY_BYTES = 8192
MAX_QUESTION_CHARS = 600
SESSION_RATE_PER_MIN = int(os.environ.get("AVATAR_RATE_PER_MIN", "6"))
SESSION_RATE_PER_HOUR = int(os.environ.get("AVATAR_RATE_PER_HOUR", "30"))
MAX_DAILY_SESSIONS = int(os.environ.get("AVATAR_MAX_DAILY_SESSIONS", "200"))

PORTFOLIO_KB: List[Dict[str, Any]] = [
    {
        "k": ["plain", "simple", "overview", "summary", "explain", "matter", "what"],
        "q": "What does this portfolio show in plain English?",
        "a": (
            "Jonathon builds automated safety nets and speed upgrades for AI systems so teams can "
            "prove their AI works before trusting it with real users. Across 36 documented projects, "
            "he made voice AI reply up to 19.5× faster, raised screen-clicking accuracy from 44.2% to "
            "98.3%, blocked 100% of tested prompt-injection attacks, and cut wasted API quota burn from "
            "18 to 0 — with 14 byte-exact reproducible test harnesses."
        ),
        "src": "index.html#work",
    },
    {
        "k": ["phd", "doctorate", "research", "background", "jonathon", "bio", "education"],
        "q": "What is Jonathon's PhD and engineering background?",
        "a": (
            "Jonathon Henderson, PhD applies empirical scientific rigor — held-out splits, negative "
            "controls, cluster-bootstrap confidence bands, and falsifiable hypotheses — to production "
            "AI evaluation and agentic systems. Every metric on the portfolio traces to a committed "
            "artifact and automated test suite rather than unverified claims."
        ),
        "src": "recruiter-pack.html",
    },
    {
        "k": ["router", "routing", "quota", "pool", "burn", "rung", "timeout", "canary"],
        "q": "How does quota routing avoid wasting API spend?",
        "a": (
            "A live chat-completion probe separates a busy queue from a dead server before failing over "
            "(CS 14: 63/63 correct, 18 → 0 burned rungs, 3,345.5 ms median rung). CS 19 adds a 1-tool "
            "synthetic canary that catches silent HTTP-200 quota rot (25% → 100% fault recall)."
        ),
        "src": "multi-provider-quota-routing.html",
    },
    {
        "k": ["cua", "grounding", "click", "coordinate", "ruler", "vlm", "button", "screen"],
        "q": "How did CUA click accuracy reach 98.3%?",
        "a": (
            "CS 16 overlays a 0–1000 coordinate ruler and Set-of-Marks markers, plus a padded [120, 90] px "
            "ROI perceptual-diff gate after clicking. Accuracy jumped 44.2% → 98.3% (compact ≤28 px icons "
            "16.7% → 96.7%), median error dropped 10.3× (23.6 → 2.3 px), and ambient false alarms fell 100% → 0%."
        ),
        "src": "coordinate-ruler-perceptual-gate.html",
    },
    {
        "k": ["voice", "audio", "tts", "stt", "whisper", "taint", "a11y", "axe", "cs24", "cs26"],
        "q": "How fast are the voice, vision, and accessibility systems?",
        "a": (
            "CS 24 cuts streaming voice TTFA from 2.1–17 s to 275–872 ms (22 chunks), blocks 9/9 live "
            "vision taint attacks at 0.0% FP, and closes 184 → 0 axe violations across 353 routes. "
            "CS 26 accelerates Whisper STT 18.5× (2,667.1 → 144.0 ms) with FP32 LayerNorm stabilization."
        ),
        "src": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
    },
    {
        "k": ["gpu", "fleet", "node", "vulkan", "rdna", "spec", "cache", "kv", "mtp", "cs21", "cs22", "cs25"],
        "q": "What runs on the local 3-node GPU fleet?",
        "a": (
            "Three 32 GB RDNA4 nodes run Qwen4-35B-A3B at 370.6 tok/s peak decode and 1,234.9 tok/s "
            "4-stream E2E with 93.04% prefix-cache hit rate (10.7× Turn-2 prefill) and 43.61% live MTP "
            "acceptance. Unified-KV expands Vulkan context 8× (24k → 196k tokens) at +0.00 GiB extra VRAM."
        ),
        "src": "case-studies/rdna4-moe-speculative-inference-failover.html",
    },
    {
        "k": ["frontier", "jepa", "rlvr", "coding", "otel", "rag", "citation", "guardrail", "ttc", "cs27", "cs28", "cs29", "cs30", "cs31", "cs32", "cs33", "cs34", "cs35", "cs36"],
        "q": "What is covered in the CS 27–36 frontier suite?",
        "a": (
            "CS 27–29 evaluate JEPA world models and where LLM eval playbooks break. CS 30 measures "
            "coding-RL reward hacking across verifier tiers V0–V3. CS 31 tracks live MoE KV SLOs (17/18). "
            "CS 32 builds OTel silent-zombie stall detection (99.5% queue wait). CS 33–35 test prompt/RAG "
            "guardrails and citation entailment Pareto frontiers. CS 36 evaluates test-time compute scaling "
            "and 2k → 32k context-rot memory decay."
        ),
        "src": "proof-matrix.html",
    },
    {
        "k": ["judge", "kappa", "consistency", "rubric", "prompt", "golden", "cs05", "cs06", "cs07", "cs08", "cs09"],
        "q": "How do you calibrate an LLM-as-a-judge?",
        "a": (
            "Measure inter-run consistency first (κ = 0.0 at p_o = 1.0 exposes degenerate always-yes "
            "judges), run a 2×2 prompt × model matrix with cluster-bootstrap bands, and build a "
            "negative-enriched golden set validated independently of the judge."
        ),
        "src": "judge-inter-run-consistency.html",
    },
    {
        "k": ["firewall", "mcp", "memory", "ledger", "pollution", "cs10", "cs11", "cs17", "cs20"],
        "q": "How are tool calls, agent memory, and test suites protected?",
        "a": (
            "CS 10 blocks 20/20 adversarial MCP attacks with 0% benign FP in 3.76 ms p95 while cutting "
            "schema tokens 92.47%. CS 11 uses hash-chained ledgers and disk verifiers. CS 17 lifts "
            "memory recall@5 from 41.7% → 100%. CS 20 isolates test runs (36 → 0 live pollutions)."
        ),
        "src": "meta-mcp-tool-discovery-firewall.html",
    },
    {
        "k": ["oss", "tools", "github", "mit", "open-source", "cli", "repro", "benchmarks"],
        "q": "What MIT-licensed open-source AI eval tools and benchmarks are included?",
        "a": (
            "All 36 case studies and 14/14 byte-exact offline repro harnesses ship with MIT-licensed "
            "Python CLIs (mcp-firewall-scan, agent-zombie-trace, rag-injection-fuzz, kv-slo-bench, "
            "cua-ruler-bench) and zero-credential pytest gates — with negative results documented honestly."
        ),
        "src": "oss-tools-hub.html",
    },
]


def load_env_file(env_path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE pairs without printing or logging values."""
    values: Dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        raw = env_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return values
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].strip()
        key, val = stripped.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def load_config(env_path: Path = DEFAULT_ENV_FILE) -> Dict[str, Any]:
    file_vals = load_env_file(env_path)
    api_key = os.environ.get("LEMONSLICE_API_KEY") or file_vals.get("LEMONSLICE_API_KEY", "")
    agent_id = os.environ.get("LEMONSLICE_AGENT_ID") or file_vals.get("LEMONSLICE_AGENT_ID", "")
    extra_origins = os.environ.get("AVATAR_ALLOWED_ORIGINS", "")
    origins = list(DEFAULT_ALLOWED_ORIGINS)
    for item in extra_origins.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned.startswith("https://"):
            origins.append(cleaned)
    return {
        "api_key": api_key.strip(),
        "agent_id": agent_id.strip(),
        "allowed_origins": tuple(dict.fromkeys(origins)),
        "rooms_url": os.environ.get("LEMONSLICE_ROOMS_URL", LEMONSLICE_ROOMS_URL),
    }


def redact_secrets(text: str, secret: str) -> str:
    if not text:
        return ""
    out = text
    if secret and len(secret) >= 4:
        out = out.replace(secret, "[REDACTED]")
    out = re.sub(r"(?i)(x-api-key|authorization|bearer)\s*[:=]\s*\S+", r"\1: [REDACTED]", out)
    return out[:240]


def answer_grounded(question: str) -> Dict[str, str]:
    q = (question or "").strip()
    ql = q.lower()
    if not ql:
        return PORTFOLIO_KB[0]
    best: Optional[Dict[str, Any]] = None
    best_score = 0
    for entry in PORTFOLIO_KB:
        score = sum(len(kw) for kw in entry["k"] if kw in ql)
        if score > best_score:
            best_score = score
            best = entry
    if best is not None:
        return {"q": q, "a": best["a"], "src": best["src"]}
    return {
        "q": q,
        "a": (
            "That question is outside the quick index. Ask about Jonathon's PhD, plain-English "
            "impact, quota routing (CS 14/19), CUA click accuracy (CS 16), voice/vision defense "
            "(CS 24/26), the local GPU fleet (CS 21–25), frontier CS 27–36 (JEPA, RLVR, OTel, RAG), "
            "LLM judges (CS 07–09), or MIT open-source eval tools."
        ),
        "src": "index.html#studies",
    }


class RateLimiter:
    """Thread-safe per-IP sliding-window limiter + daily global session cap."""

    def __init__(
        self,
        per_minute: int = SESSION_RATE_PER_MIN,
        per_hour: int = SESSION_RATE_PER_HOUR,
        max_daily: int = MAX_DAILY_SESSIONS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.per_minute = per_minute
        self.per_hour = per_hour
        self.max_daily = max_daily
        self.clock = clock
        self._lock = threading.Lock()
        self._hits: Dict[str, deque] = {}
        self._day_key = ""
        self._day_count = 0

    def allow(self, client_ip: str, consume_session: bool = False) -> Tuple[bool, str]:
        now = self.clock()
        day_key = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        with self._lock:
            if day_key != self._day_key:
                self._day_key = day_key
                self._day_count = 0
            dq = self._hits.setdefault(client_ip, deque())
            while dq and now - dq[0] > 3600:
                dq.popleft()
            minute_hits = sum(1 for ts in dq if now - ts <= 60)
            if minute_hits >= self.per_minute:
                return False, "rate_limit_minute"
            if len(dq) >= self.per_hour:
                return False, "rate_limit_hour"
            if consume_session and self._day_count >= self.max_daily:
                return False, "daily_session_cap"
            dq.append(now)
            if consume_session:
                self._day_count += 1
            return True, "ok"


def create_lemonslice_room(
    api_key: str,
    agent_id: str,
    rooms_url: str = LEMONSLICE_ROOMS_URL,
    timeout_s: float = 12.0,
) -> Tuple[int, Dict[str, Any]]:
    """Create a hosted Daily room via LemonSlice REST API using X-API-Key."""
    payload = json.dumps({"agent_id": agent_id}).encode("utf-8")
    req = urllib.request.Request(
        rooms_url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key,
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            return 201, {
                "room_url": data.get("room_url", ""),
                "token": data.get("token", ""),
                "image_url": data.get("image_url", ""),
                "session_id": data.get("session_id", ""),
            }
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        detail = redact_secrets(body, api_key) or f"upstream_http_{exc.code}"
        status = 502 if exc.code >= 500 else (429 if exc.code == 429 else 502)
        return status, {"error": "lemonslice_upstream_error", "upstream_status": exc.code, "detail": detail}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return 502, {"error": "lemonslice_connection_error", "detail": redact_secrets(str(exc), api_key)}


def handle_request_logic(
    method: str,
    path: str,
    origin: str,
    client_ip: str,
    body_bytes: bytes,
    config: Dict[str, Any],
    limiter: RateLimiter,
    session_creator: Callable[[str, str, str], Tuple[int, Dict[str, Any]]] = create_lemonslice_room,
) -> Tuple[int, Dict[str, str], Dict[str, Any]]:
    """Pure request router for easy offline unit testing."""
    headers: Dict[str, str] = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    allowed_origins = config.get("allowed_origins", DEFAULT_ALLOWED_ORIGINS)
    norm_origin = (origin or "").rstrip("/")
    if norm_origin:
        if norm_origin in allowed_origins:
            headers["Access-Control-Allow-Origin"] = norm_origin
            headers["Vary"] = "Origin"
            headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            headers["Access-Control-Allow-Headers"] = "Content-Type"
        else:
            return 403, headers, {"error": "origin_not_allowed"}

    if method == "OPTIONS":
        return 204, headers, {}

    if method == "GET" and path == "/health":
        configured = bool(config.get("api_key")) and bool(config.get("agent_id"))
        key_present = bool(config.get("api_key"))
        return 200, headers, {
            "ok": True,
            "mode": "live" if configured else "unconfigured",
            "key_configured": key_present,
            "agent_configured": bool(config.get("agent_id")),
            "api_endpoint": LEMONSLICE_ROOMS_URL,
        }

    if method == "POST" and path == "/api/avatar/ask":
        ok, reason = limiter.allow(client_ip, consume_session=False)
        if not ok:
            return 429, headers, {"error": reason}
        if len(body_bytes) > MAX_BODY_BYTES:
            return 413, headers, {"error": "payload_too_large"}
        try:
            payload = json.loads(body_bytes.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 400, headers, {"error": "invalid_json"}
        question = str(payload.get("question", "")).strip()
        if not question or len(question) > MAX_QUESTION_CHARS:
            return 400, headers, {"error": "invalid_question"}
        return 200, headers, answer_grounded(question)

    if method == "POST" and path == "/api/avatar/session":
        api_key = str(config.get("api_key", "")).strip()
        agent_id = str(config.get("agent_id", "")).strip()
        if not api_key or not agent_id:
            return 503, headers, {
                "error": "avatar_proxy_unconfigured",
                "detail": "Server requires LEMONSLICE_API_KEY and LEMONSLICE_AGENT_ID.",
            }
        ok, reason = limiter.allow(client_ip, consume_session=True)
        if not ok:
            return 429, headers, {"error": reason}
        if len(body_bytes) > MAX_BODY_BYTES:
            return 413, headers, {"error": "payload_too_large"}
        if body_bytes:
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return 400, headers, {"error": "invalid_json"}
            if not isinstance(payload, dict):
                return 400, headers, {"error": "invalid_payload"}
            if "api_key" in payload or "agent_id" in payload:
                return 400, headers, {"error": "client_credentials_forbidden"}
        status, data = session_creator(api_key, agent_id, str(config.get("rooms_url", LEMONSLICE_ROOMS_URL)))
        return status, headers, data

    return 404, headers, {"error": "not_found"}


def make_handler(config: Dict[str, Any], limiter: RateLimiter):
    class ProxyHandler(BaseHTTPRequestHandler):
        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(min(max(length, 0), MAX_BODY_BYTES + 1)) if method == "POST" else b""
            client_ip = (self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
                         or (self.client_address[0] if self.client_address else "unknown"))
            status, resp_headers, payload = handle_request_logic(
                method=method,
                path=self.path.split("?", 1)[0],
                origin=self.headers.get("Origin", ""),
                client_ip=client_ip,
                body_bytes=body,
                config=config,
                limiter=limiter,
            )
            encoded = b"" if status == 204 else json.dumps(payload).encode("utf-8")
            self.send_response(status)
            for k, v in resp_headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            if encoded:
                self.wfile.write(encoded)

        def do_OPTIONS(self) -> None:
            self._dispatch("OPTIONS")

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    return ProxyHandler


def main() -> None:
    cfg = load_config()
    limiter = RateLimiter()
    host = os.environ.get("PROXY_HOST", "")
    port = int(os.environ.get("PROXY_PORT", "8787"))
    server = ThreadingHTTPServer((host, port), make_handler(cfg, limiter))
    print(f"LemonSlice avatar proxy listening on port {port} (live={bool(cfg['api_key'] and cfg['agent_id'])})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
