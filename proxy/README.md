# LemonSlice Interactive Avatar Proxy

Server-side, rate-limited stdlib Python proxy for **Ask Jonathon's AI Avatar** on `jonathonhendersonphd.com`.

## Verified Official LemonSlice API Flow
- **Hosted Pipeline REST API:** `POST https://lemonslice.com/api/liveai/rooms`
- **Auth header:** `X-API-Key: <LEMONSLICE_API_KEY>` (sent strictly server-side — never in client HTML/JS)
- **Request JSON:** `{"agent_id": "<LEMONSLICE_AGENT_ID>"}`
- **Response (`201`):** `{"room_url", "token", "image_url", "session_id"}` (Daily.co WebRTC room)
- **Reference:** `https://lemonslice.com/docs/api-reference/create-hosted-session`

## Security Properties
- Reads `LEMONSLICE_API_KEY` and `LEMONSLICE_AGENT_ID` from environment variables or `~/.config/work2027/lemonslice.env` on the server only.
- Never prints, logs, or returns key values; sanitizes upstream error bodies before returning them.
- Rejects client-supplied `api_key` / `agent_id` fields (`400 client_credentials_forbidden`).
- Strict CORS allowlist (`jonathonhendersonphd.com`, `jhendersonphd.github.io`, plus optional `AVATAR_ALLOWED_ORIGINS` HTTPS origins).
- Sliding-window per-IP rate limiter (`6/min`, `30/hr`) and global daily session cap (`200/day`).
- Static GitHub Pages fallback: leaving `<meta name="avatar-proxy-url" content="">` empty keeps the portfolio 100% key-free with grounded interactive Q&A covering Jonathon's PhD and all 36 case studies.

## Running Behind TLS Reverse Proxy
```bash
export PROXY_PORT=8787
export LEMONSLICE_AGENT_ID="your_agent_id"
python3 proxy/lemonslice_proxy.py
```

Endpoints:
- `GET /health` — status & configuration booleans (never exposes secrets)
- `POST /api/avatar/ask` — grounded text Q&A (`{"question": "..."}`)
- `POST /api/avatar/session` — creates a hosted LemonSlice Daily room (returns `503` if key or `agent_id` is unset)
