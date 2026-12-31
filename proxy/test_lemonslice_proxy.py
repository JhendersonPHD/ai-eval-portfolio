"""Offline unit tests for the server-side LemonSlice avatar proxy."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lemonslice_proxy as lp  # noqa: E402


def _cfg(key: str = "", agent: str = "") -> dict:
    return {
        "api_key": key,
        "agent_id": agent,
        "allowed_origins": lp.DEFAULT_ALLOWED_ORIGINS,
        "rooms_url": lp.LEMONSLICE_ROOMS_URL,
    }


def test_load_env_file_parses_without_exporting_extra_whitespace(tmp_path: Path) -> None:
    env_file = tmp_path / "sample.env"
    env_file.write_text('# comment\nexport LEMONSLICE_API_KEY="demo-placeholder-value"\nLEMONSLICE_AGENT_ID=agent_demo_123\n', encoding="utf-8")
    parsed = lp.load_env_file(env_file)
    assert parsed["LEMONSLICE_API_KEY"] == "demo-placeholder-value"
    assert parsed["LEMONSLICE_AGENT_ID"] == "agent_demo_123"


def test_health_never_exposes_key_value() -> None:
    secret_val = "demo-secret-not-for-output-99"
    limiter = lp.RateLimiter()
    status, headers, body = lp.handle_request_logic(
        "GET", "/health", "https://jonathonhendersonphd.com", "client-a", b"", _cfg(secret_val, "agent_1"), limiter
    )
    assert status == 200
    assert body["ok"] is True
    assert body["mode"] == "live"
    assert secret_val not in json.dumps(body)
    assert headers["Access-Control-Allow-Origin"] == "https://jonathonhendersonphd.com"
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_disallowed_origin_rejected_with_403() -> None:
    status, _, body = lp.handle_request_logic(
        "GET", "/health", "https://evil.example", "client-b", b"", _cfg(), lp.RateLimiter()
    )
    assert status == 403
    assert body["error"] == "origin_not_allowed"


def test_session_returns_503_when_unconfigured() -> None:
    status, _, body = lp.handle_request_logic(
        "POST", "/api/avatar/session", "https://jhendersonphd.github.io", "client-c", b"{}", _cfg(), lp.RateLimiter()
    )
    assert status == 503
    assert body["error"] == "avatar_proxy_unconfigured"


def test_session_rejects_client_supplied_credentials() -> None:
    payload = json.dumps({"api_key": "injected"}).encode("utf-8")
    status, _, body = lp.handle_request_logic(
        "POST", "/api/avatar/session", "", "client-d", payload, _cfg("srv-key", "agent_1"), lp.RateLimiter()
    )
    assert status == 400
    assert body["error"] == "client_credentials_forbidden"


def test_session_creates_room_via_mocked_upstream() -> None:
    calls = []

    def fake_create(api_key: str, agent_id: str, url: str):
        calls.append((api_key, agent_id, url))
        return 201, {
            "room_url": "https://lemonslice.daily.co/demo-room",
            "token": "demo-room-token",
            "image_url": "https://cdn.lemonslice.com/agents/demo.png",
            "session_id": "sess-demo-001",
        }

    status, _, body = lp.handle_request_logic(
        "POST",
        "/api/avatar/session",
        "https://jonathonhendersonphd.com",
        "client-e",
        b"{}",
        _cfg("srv-only-placeholder", "agent_demo"),
        lp.RateLimiter(),
        session_creator=fake_create,
    )
    assert status == 201
    assert calls == [("srv-only-placeholder", "agent_demo", lp.LEMONSLICE_ROOMS_URL)]
    assert body["room_url"].startswith("https://lemonslice.daily.co/")
    assert "srv-only-placeholder" not in json.dumps(body)


def test_redact_secrets_strips_key_and_auth_headers() -> None:
    secret = "demo-private-token-xyz"
    raw = f"X-API-Key: {secret} failed with {secret}"
    redacted = lp.redact_secrets(raw, secret)
    assert secret not in redacted
    assert "[REDACTED]" in redacted


def test_rate_limiter_enforces_per_minute_and_daily_cap() -> None:
    now = [1_700_000_000.0]
    lim = lp.RateLimiter(per_minute=2, per_hour=10, max_daily=3, clock=lambda: now[0])
    assert lim.allow("ip-1", consume_session=True) == (True, "ok")
    assert lim.allow("ip-1", consume_session=True) == (True, "ok")
    assert lim.allow("ip-1", consume_session=True) == (False, "rate_limit_minute")
    now[0] += 61
    assert lim.allow("ip-1", consume_session=True) == (True, "ok")
    assert lim.allow("ip-2", consume_session=True) == (False, "daily_session_cap")


def test_ask_endpoint_returns_grounded_phd_and_cua_answers() -> None:
    lim = lp.RateLimiter()
    s1, _, b1 = lp.handle_request_logic(
        "POST", "/api/avatar/ask", "", "ip-ask",
        json.dumps({"question": "Tell me about Jonathon's PhD"}).encode("utf-8"),
        _cfg(), lim,
    )
    assert s1 == 200
    assert "PhD" in b1["a"]
    s2, _, b2 = lp.handle_request_logic(
        "POST", "/api/avatar/ask", "", "ip-ask",
        json.dumps({"question": "How did CUA grounding reach 98.3%?"}).encode("utf-8"),
        _cfg(), lim,
    )
    assert s2 == 200
    assert "98.3%" in b2["a"]
    assert "coordinate-ruler-perceptual-gate.html" in b2["src"]
