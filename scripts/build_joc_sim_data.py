#!/usr/bin/env python3
"""Wave 74 — build `site/joc-sim-data.js` for the Occlusion-Curve &
Latent-Collapse Explorer island (`site/joc.js`, namespace `.joc-*`).

Three sessions feed the explorer, every number produced by the real
`oss-tools/jepa-occlusion-probe` package (`evaluate`, `rankme`, `RATES`):

  1. `demo`      — the package fixture `demo_session.json`
                   (jepa-base passes, jepa-weak blocks).
  2. `healthy`   — deterministic sim: cosine 0.99 - 0.002*occ, geometric
                   spectrum ratio 0.75 -> RankMe flat, decision `pass`.
  3. `collapse`  — deterministic sim: cosine 0.98 - 0.004*occ and the
                   spectrum collapses to a rank-1-ish shape at occ >= 50
                   -> RankMe craters, decision `warn` on the ratio gate.

Laws pinned by `test_wave74_joc_pins.py`:

  L1  drift == q2(1 - cosine) and eff_rank == q2(rankme(spectrum)) for
      every probe with a spectrum.
  L2  rankme(uniform spectrum of length n) == n exactly; the collapse
      spectrum scores < 2.
  L3  cos_end == cosine at the worst observed occlusion;
      rank_ratio == q2(eff_rank_end / eff_rank_base).
  L4  the pass/warn/block decision re-derived from the thresholds equals
      the package verdict; the suite verdict is the worst model verdict.
  L5  evaluate() rejects warn_cos > pass_cos with SessionError.
  L6  every probe spectrum is non-increasing, all entries > 0, len >= 2.

`--check` re-derives the island and compares bytes with what is on disk.
Deterministic: no clock, no randomness, no network.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "oss-tools" / "jepa-occlusion-probe" / "src"))

from jepa_occlusion_probe import fixtures  # noqa: E402
from jepa_occlusion_probe.model import RATES, SessionError, evaluate  # noqa: E402

OUT = ROOT / "site" / "joc-sim-data.js"
GLOBAL = "__JOC_SIM__"


def geo(ratio: float, n: int = 8, top: float = 1.0) -> list:
    out, v = [], top
    for _ in range(n):
        out.append(round(v, 4))
        v *= ratio
    return out

COLLAPSED = [3.0, 1.2, 0.8, 0.5, 0.3, 0.2, 0.12, 0.08]


def session_healthy() -> dict:
    probes = [
        {
            "probe_id": f"h-{occ:02d}",
            "model_label": "joc-healthy",
            "occlusion": occ,
            "cosine": round(0.99 - 0.002 * occ, 4),
            "spectrum": geo(0.75),
        }
        for occ in RATES
    ]
    return {"suite": "joc-healthy-sim", "probes": probes}


def session_collapse() -> dict:
    probes = [
        {
            "probe_id": f"c-{occ:02d}",
            "model_label": "joc-collapse",
            "occlusion": occ,
            "cosine": round(0.98 - 0.004 * occ, 4),
            "spectrum": geo(0.8) if occ < 50 else COLLAPSED,
        }
        for occ in RATES
    ]
    return {"suite": "joc-collapse-sim", "probes": probes}


def sessions() -> list:
    return [
        fixtures.load_fixture("demo_session.json"),
        session_healthy(),
        session_collapse(),
    ]


def serialize(raw: dict) -> dict:
    rep = evaluate(raw)
    return {
        "suite": rep.suite,
        "t": {
            "pc": rep.pass_cos,
            "wc": rep.warn_cos,
            "pr": rep.pass_ratio,
            "wr": rep.warn_ratio,
        },
        "probes": [
            {
                "id": p.probe_id,
                "m": p.model_label,
                "o": p.occlusion,
                "c": p.cosine,
                "s": list(p.spectrum) if p.spectrum is not None else None,
                "d": p.drift,
                "e": p.eff_rank,
            }
            for p in rep.probes
        ],
        "models": [
            {
                "label": m.model_label,
                "ce": m.cos_end,
                "dw": m.drift_worst,
                "ee": m.eff_rank_end,
                "eb": m.eff_rank_base,
                "r": m.rank_ratio,
                "dec": m.decision,
            }
            for m in rep.models
        ],
        "decision": rep.decision,
    }


def build() -> str:
    blob = {
        "rates": list(RATES),
        "sessions": [serialize(raw) for raw in sessions()],
        # L5: the threshold law — a breaching pair must raise.
        "threshold_error": _threshold_error_witness(),
    }
    payload = json.dumps(blob, separators=(",", ":"), ensure_ascii=False)
    return f"window.{GLOBAL} = {payload};\n"


def _threshold_error_witness() -> dict:
    try:
        evaluate(
            {"suite": "w", "probes": [
                {"probe_id": "w0", "model_label": "w", "occlusion": 0,
                 "cosine": 0.9}
            ]},
            pass_cos=0.5, warn_cos=0.6,
        )
    except SessionError as exc:
        return {"raised": True, "message": str(exc)}
    return {"raised": False, "message": None}


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="compare the island with a fresh build; rc 1 on drift")
    args = ap.parse_args(argv)
    island = build()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != island:
            print(f"joc-sim-data DRIFT: {len(current)} B on disk "
                  f"vs {len(island)} B fresh", file=sys.stderr)
            return 1
        print(f"joc-sim-data --check: OK ({len(island)} B)")
        return 0
    OUT.write_text(island, encoding="utf-8")
    print(f"wrote {OUT} ({len(island)} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))