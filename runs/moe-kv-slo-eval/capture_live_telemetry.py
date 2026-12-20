#!/usr/bin/env python3
"""CS 31 live telemetry capture — read-only /metrics scrape of the 3-Toad fleet.

Scrapes ``http://<toad>:8082/metrics`` (Prometheus text format) from each of
the three live Qwen4-35B-A3B sparse-MoE inference nodes via ssh+curl, parses
gauges/counters/histograms, and writes a dated JSON snapshot:

    telemetry/live-capture-<YYYY-MM-DD>.json

Read-only contract: no writes to the hosts, no restarts, no config changes.
Deterministic given the same scrape: label sets are sorted, bucket lists are
sorted by ``le`` boundary, floats are rounded to 6 decimals.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOADS = ["node-a", "node-b", "node-c"]
PORT = 8082
HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Provenance — verify_prompt_cache_repro.py re-derives all four from THIS
# module and compares them against the committed telemetry artifact.
# ---------------------------------------------------------------------------
SEED = None
SEED_POLICY = "deterministic-input-replay"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config() -> dict:
    """The configuration that determines the scrape artifact: pool, port,
    transport. The scrape itself is a read-only network step; this block
    pins what a re-run must reproduce identically."""
    return {
        "seed": SEED,
        "toads": list(TOADS),
        "metrics_port": PORT,
        "transport": "ssh+curl",
        "read_only": True,
    }


def config_sha256() -> str:
    """Canonical SHA-256 of benchmark_config() (RFC 8785 JCS)."""
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _canonical_json(value) -> str:
    """RFC 8785 canonical JSON (JCS): no whitespace, raw UTF-8 strings,
    keys ordered by UTF-16 code unit. Duplicated per-harness so the run
    directory stays self-contained."""
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(ordered(value), sort_keys=False,
                      separators=(",", ":"), ensure_ascii=False)


LABEL_RE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+(\S+)\s*$")


def _parse_label_string(raw: str) -> tuple[tuple[str, str], ...]:
    """Parse ``k="v",k2="v2"`` into a sorted tuple (labels sorted = stable)."""
    if not raw:
        return ()
    out = []
    for m in re.finditer(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:[^"\\]|\\.)*)"', raw):
        out.append((m.group(1), m.group(2).replace('\\"', '"')))
    return tuple(sorted(out))


def parse_metrics(text: str) -> dict:
    """Prometheus text -> {"metrics": {key: float}, "histograms": {name: {...}}}.

    Key format: ``name`` or ``name{label="value",...}`` with sorted labels.
    Histograms additionally roll up ``name_bucket``/``name_count``/
    ``name_sum`` into ``histograms[name]`` with buckets sorted by ``le``.
    """
    metrics: dict[str, float] = {}
    types: dict[str, str] = {}
    hist_raw: dict[str, list[tuple[float, float]]] = {}
    hist_counts: dict[str, float] = {}
    hist_sums: dict[str, float] = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            if line.startswith("# TYPE "):
                parts = line.split()
                types[parts[2]] = parts[3]
            continue
        m = LABEL_RE.match(line)
        if not m:
            continue
        name, label_raw, val_s = m.group(1), m.group(2), m.group(3)
        labels = _parse_label_string(label_raw)
        try:
            val = float(val_s)
        except ValueError:
            continue
        if val != val:  # NaN guard
            continue
        key = name
        if labels:
            key = name + "{" + ",".join(f'{k}="{v}"' for k, v in labels) + "}"
        metrics[key] = round(val, 6)
        base = name[: -len("_bucket")] if name.endswith("_bucket") else None
        if base and types.get(base) == "histogram":
            le_m = re.search(r'le="([^"]+)"', label_raw or "")
            le = float("inf") if le_m and le_m.group(1) == "+Inf" else float(le_m.group(1))
            hist_raw.setdefault(base, []).append((le, val))
        elif name.endswith("_count") and types.get(name[: -len("_count")]) == "histogram":
            hist_counts[name[: -len("_count")]] = val
        elif name.endswith("_sum") and types.get(name[: -len("_sum")]) == "histogram":
            hist_sums[name[: -len("_sum")]] = val
    histograms = {}
    for base, buckets in hist_raw.items():
        buckets.sort(key=lambda t: (t[0] == float("inf"), t[0]))
        histograms[base] = {
            "buckets": [[(None if b[0] == float("inf") else round(b[0], 9)), b[1]]
                        for b in buckets],
            "count": hist_counts.get(base),
            "sum": round(hist_sums.get(base, float("nan")), 6) if base in hist_sums else None,
        }
    return {"metrics": metrics, "histograms": histograms, "types": types}


def scrape_toad(host: str) -> dict:
    cmd = ["ssh", "-o", "ConnectTimeout=6", "-o", "BatchMode=yes", host,
           f"curl -s --max-time 12 http://127.0.0.1:{PORT}/metrics"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"{host}: scrape failed rc={proc.returncode}: {proc.stderr[:200]}")
    parsed = parse_metrics(proc.stdout)
    parsed["scrape_rc"] = 0
    parsed["raw_lines"] = sum(1 for ln in proc.stdout.splitlines() if ln.strip())
    return parsed


def main() -> int:
    out_date = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    snap = {"captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "endpoint": f"http://127.0.0.1:{PORT}/metrics (via ssh, read-only)",
            "toads": {}}
    failures = []
    for host in TOADS:
        try:
            snap["toads"][host] = scrape_toad(host)
        except Exception as exc:  # noqa: BLE001 — capture must report, not die
            failures.append(f"{host}: {exc}")
    snap["failures"] = failures
    snap["seed"] = SEED
    snap["seed_policy"] = SEED_POLICY
    snap["config"] = benchmark_config()
    snap["config_sha256"] = config_sha256()
    out = HERE / "telemetry" / f"live-capture-{out_date}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, indent=1, sort_keys=False, ensure_ascii=True) + "\n")
    print(f"WROTE {out} toads={len(snap['toads'])} failures={failures}")
    return 0 if len(snap["toads"]) == len(TOADS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
