"""Bounded-concurrency Toad LLM client with deterministic offline CI replay.

Key invariants:
- Strictly hostname-only endpoints (`node-a`, `node-b`, `node-c`); NEVER
  stores or emits RFC1918 IPv4 addresses.
- Concurrency strictly capped at `<= 2` via `threading.Semaphore` so live runs
  never starve active cluster slots.
- Every live completion is recorded under a stable canonical `request_key`, enabling
  bit-for-bit deterministic offline replay (`mode="replay"`) in CI with zero
  network access.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from ttc_memory_eval.config import LabConfig


@dataclass
class CompletionResult:
    """Normalized telemetry record for a single chat completion."""

    request_key: str
    model: str
    host: str
    content: str
    finish_reason: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cached_tokens: int
    reasoning_tokens: int
    wall_ms: float
    ttft_ms: float
    decode_tok_s: float
    from_replay: bool = False
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CompletionResult":
        return cls(
            request_key=str(data["request_key"]),
            model=str(data.get("model", "Qwen4-35B-A3B")),
            host=str(data.get("host", "replay")),
            content=str(data.get("content", "")),
            finish_reason=str(data.get("finish_reason", "stop")),
            prompt_tokens=int(data.get("prompt_tokens", 0)),
            completion_tokens=int(data.get("completion_tokens", 0)),
            total_tokens=int(data.get("total_tokens", 0)),
            cached_tokens=int(data.get("cached_tokens", 0)),
            reasoning_tokens=int(data.get("reasoning_tokens", 0)),
            wall_ms=float(data.get("wall_ms", 0.0)),
            ttft_ms=float(data.get("ttft_ms", 0.0)),
            decode_tok_s=float(data.get("decode_tok_s", 0.0)),
            from_replay=bool(data.get("from_replay", True)),
            error=data.get("error"),
        )


def make_request_key(
    namespace: str,
    messages: Sequence[Dict[str, str]],
    temperature: float,
    max_tokens: int,
    sample_idx: int = 0,
    reasoning_effort: str = "none",
) -> str:
    """Create a stable deterministic key for replay lookup."""
    payload = {
        "ns": namespace,
        "messages": list(messages),
        "temp": round(float(temperature), 4),
        "max_tokens": int(max_tokens),
        "sample_idx": int(sample_idx),
        "effort": str(reasoning_effort),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:20]
    return f"{namespace}:{sample_idx}:{digest}"


class BaseEvalClient:
    """Interface shared by LiveToadClient and OfflineReplayClient."""

    def complete(
        self,
        *,
        namespace: str,
        messages: Sequence[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 768,
        sample_idx: int = 0,
        reasoning_effort: str = "none",
        top_p: float = 0.95,
    ) -> CompletionResult:
        raise NotImplementedError

    def export_replay_records(self) -> Dict[str, Dict[str, Any]]:
        return {}


class OfflineReplayClient(BaseEvalClient):
    """Zero-network deterministic replay client backed by `ci_replay_fixture.json`."""

    def __init__(self, fixture_path: Path) -> None:
        self.fixture_path = Path(fixture_path)
        if not self.fixture_path.is_file():
            raise FileNotFoundError(
                f"Offline replay fixture missing: {self.fixture_path}. "
                "Run live collection or provide a valid fixture."
            )
        raw = json.loads(self.fixture_path.read_text(encoding="utf-8"))
        self._records: Dict[str, Dict[str, Any]] = dict(raw.get("records", {}))
        self.meta: Dict[str, Any] = dict(raw.get("meta", {}))

    def complete(
        self,
        *,
        namespace: str,
        messages: Sequence[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 768,
        sample_idx: int = 0,
        reasoning_effort: str = "none",
        top_p: float = 0.95,
    ) -> CompletionResult:
        key = make_request_key(
            namespace=namespace,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            sample_idx=sample_idx,
            reasoning_effort=reasoning_effort,
        )
        rec = self._records.get(key)
        if rec is None:
            # Secondary fallback by namespace+sample_idx prefix if prompt whitespace drifted slightly
            prefix = f"{namespace}:{sample_idx}:"
            matches = [v for k, v in self._records.items() if k.startswith(prefix)]
            if len(matches) == 1:
                rec = matches[0]
            else:
                raise KeyError(f"Replay fixture missing key={key} (namespace={namespace}, sample={sample_idx})")
        res = CompletionResult.from_dict(rec)
        res.from_replay = True
        return res

    def export_replay_records(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._records)


class LiveToadClient(BaseEvalClient):
    """Thread-safe bounded-concurrency client for local Qwen4-35B-A3B Toad cluster."""

    def __init__(self, config: LabConfig, existing_cache: Optional[Dict[str, Dict[str, Any]]] = None) -> None:
        self.config = config
        self._sem = threading.Semaphore(config.max_concurrency)
        self._lock = threading.Lock()
        self._rr_idx = 0
        self._cache: Dict[str, Dict[str, Any]] = dict(existing_cache or {})
        self._recorded: Dict[str, Dict[str, Any]] = {}

    def _pick_hosts_ordered(self) -> List[str]:
        with self._lock:
            hosts = list(self.config.hosts)
            start = self._rr_idx % len(hosts)
            self._rr_idx += 1
        return hosts[start:] + hosts[:start]

    def complete(
        self,
        *,
        namespace: str,
        messages: Sequence[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 768,
        sample_idx: int = 0,
        reasoning_effort: str = "none",
        top_p: float = 0.95,
    ) -> CompletionResult:
        key = make_request_key(
            namespace=namespace,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            sample_idx=sample_idx,
            reasoning_effort=reasoning_effort,
        )
        with self._lock:
            cached = self._recorded.get(key) or self._cache.get(key)
        if cached is not None and not cached.get("error"):
            with self._lock:
                self._recorded[key] = cached
            res = CompletionResult.from_dict(cached)
            res.from_replay = False
            return res

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": list(messages),
            "temperature": float(temperature),
            "top_p": float(top_p),
            "max_tokens": int(max_tokens),
            "reasoning_effort": str(reasoning_effort),
        }
        # Deterministic seed offset per sample for reproducible stochastic draws
        if temperature > 0.0:
            payload["seed"] = int(self.config.seed + sample_idx * 9973)
        else:
            payload["seed"] = int(self.config.seed)

        body = json.dumps(payload).encode("utf-8")
        last_err: Optional[str] = None
        hosts_order = self._pick_hosts_ordered()

        with self._sem:
            for attempt in range(3):
                host = hosts_order[attempt % len(hosts_order)]
                url = self.config.endpoint_url(host)
                req = urllib.request.Request(
                    url,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                t0 = time.perf_counter()
                try:
                    with urllib.request.urlopen(req, timeout=self.config.timeout_s) as resp:
                        raw = resp.read().decode("utf-8", errors="replace")
                    wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    data = json.loads(raw)
                    choice = (data.get("choices") or [{}])[0]
                    msg = choice.get("message") or {}
                    content = str(msg.get("content") or "")
                    finish = str(choice.get("finish_reason") or "stop")
                    usage = data.get("usage") or {}
                    pt = int(usage.get("prompt_tokens") or 0)
                    ct = int(usage.get("completion_tokens") or 0)
                    tt = int(usage.get("total_tokens") or (pt + ct))
                    p_det = usage.get("prompt_tokens_details") or {}
                    c_det = usage.get("completion_tokens_details") or {}
                    timings = data.get("timings") or {}
                    ttft_ms = round(float(timings.get("ttft_ms") or wall_ms), 2)
                    dec_tps = round(
                        float(
                            timings.get("predicted_per_second")
                            or (ct / max(0.001, wall_ms / 1000.0))
                        ),
                        2,
                    )
                    res = CompletionResult(
                        request_key=key,
                        model=str(data.get("model") or self.config.model),
                        host=host,
                        content=content,
                        finish_reason=finish,
                        prompt_tokens=pt,
                        completion_tokens=ct,
                        total_tokens=tt,
                        cached_tokens=int(p_det.get("cached_tokens") or 0),
                        reasoning_tokens=int(c_det.get("reasoning_tokens") or 0),
                        wall_ms=wall_ms,
                        ttft_ms=ttft_ms,
                        decode_tok_s=dec_tps,
                        from_replay=False,
                        error=None,
                    )
                    with self._lock:
                        self._recorded[key] = res.to_dict()
                    return res
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
                    last_err = f"{host}: {type(exc).__name__}: {exc}"
                    time.sleep(0.5 * (attempt + 1))

        res = CompletionResult(
            request_key=key,
            model=self.config.model,
            host=hosts_order[0],
            content="",
            finish_reason="error",
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            cached_tokens=0,
            reasoning_tokens=0,
            wall_ms=0.0,
            ttft_ms=0.0,
            decode_tok_s=0.0,
            from_replay=False,
            error=last_err or "unknown error",
        )
        with self._lock:
            self._recorded[key] = res.to_dict()
        return res

    def export_replay_records(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return dict(self._recorded)


def build_client(config: LabConfig, existing_cache: Optional[Dict[str, Dict[str, Any]]] = None) -> BaseEvalClient:
    if config.mode == "replay":
        return OfflineReplayClient(config.replay_fixture_path)
    return LiveToadClient(config, existing_cache=existing_cache)


def save_replay_fixture(
    path: Path,
    records: Dict[str, Dict[str, Any]],
    meta: Dict[str, Any],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Sort keys for deterministic git diffs
    ordered = {k: records[k] for k in sorted(records.keys())}
    payload = {
        "schema_version": "ttc_memory_eval.replay_fixture.v1",
        "meta": meta,
        "record_count": len(ordered),
        "records": ordered,
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
