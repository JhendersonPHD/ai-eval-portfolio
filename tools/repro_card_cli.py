#!/usr/bin/env python3
"""Benchmark reproducibility card: seed, dataset hash, scoring version audit.

Input JSON: a single manifest object, a list of manifests, or
{"manifests": [...]}. Each manifest must record:
  - seed: integer (aliases seed/random_seed/rng_seed; bool rejected)
  - dataset hash: hex string >= 16 chars (aliases dataset_hash,
    dataset_sha256, data_hash, sha256, or nested dataset.hash)
  - scoring version: non-empty string (aliases scoring_version,
    scorer_version, score_version, or nested scoring.version)
--strict additionally requires model and dataset name. Reports per-manifest
missing/invalid fields; exit 0 all reproducible, 1 any gap, 2 bad input.
Stdlib only.
"""
import argparse, json, sys
from pathlib import Path

SCHEMA = "l3-portfolio/repro-card/v1"
SEED_ALIASES = ("seed", "random_seed", "rng_seed")
HASH_ALIASES = ("dataset_hash", "dataset_sha256", "data_hash", "sha256")
VERSION_ALIASES = ("scoring_version", "scorer_version", "score_version")
MODEL_ALIASES = ("model", "model_id", "model_name")
DATASET_ALIASES = ("dataset", "dataset_name", "dataset_id")


class InputError(ValueError):
    pass


def _get(manifest, aliases, nested=None):
    for a in aliases:
        if a in manifest:
            return manifest[a]
    if nested:
        parent, key = nested
        sub = manifest.get(parent)
        if isinstance(sub, dict) and key in sub:
            return sub[key]
    return None


def _is_hex(value, min_len=16):
    return isinstance(value, str) and len(value) >= min_len and all(c in "0123456789abcdefABCDEF" for c in value)


def audit(manifest, strict=False):
    if not isinstance(manifest, dict):
        raise InputError("manifest must be a JSON object")
    name = manifest.get("name") or manifest.get("id") or manifest.get("benchmark") or "<unnamed>"
    problems = []
    seed = _get(manifest, SEED_ALIASES)
    if seed is None:
        problems.append("missing seed")
    elif isinstance(seed, bool) or not isinstance(seed, int):
        problems.append(f"seed must be an integer, got {seed!r}")
    digest = _get(manifest, HASH_ALIASES, ("dataset", "hash"))
    if digest is None:
        problems.append("missing dataset hash")
    elif not _is_hex(digest):
        problems.append(f"dataset hash must be hex >= 16 chars, got {digest!r}")
    version = _get(manifest, VERSION_ALIASES, ("scoring", "version"))
    if version is None:
        problems.append("missing scoring version")
    elif not isinstance(version, str) or not version.strip():
        problems.append(f"scoring version must be a non-empty string, got {version!r}")
    if strict:
        if not _get(manifest, MODEL_ALIASES):
            problems.append("missing model")
        if not _get(manifest, DATASET_ALIASES):
            problems.append("missing dataset name")
    return {"name": str(name), "ok": not problems, "problems": problems,
            "seed": seed, "dataset_hash": digest, "scoring_version": version}


def compute(data, strict=False):
    if isinstance(data, dict) and isinstance(data.get("manifests"), list):
        manifests = data["manifests"]
    elif isinstance(data, list):
        manifests = data
    elif isinstance(data, dict):
        manifests = [data]
    else:
        raise InputError("input must be a manifest object, list, or {manifests: [...]}")
    if not manifests:
        raise InputError("no manifests")
    cards = [audit(m, strict) for m in manifests]
    return {"schema": SCHEMA, "strict": strict, "n": len(cards),
            "reproducible": sum(1 for c in cards if c["ok"]),
            "cards": cards}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON manifest file, or - for stdin")
    ap.add_argument("--strict", action="store_true", help="also require model and dataset name")
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        result = compute(json.loads(text), args.strict)
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"repro_card: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for c in result["cards"]:
            print(f"{c['name']}: {'OK' if c['ok'] else 'GAP ' + '; '.join(c['problems'])}")
        print(f"{result['reproducible']}/{result['n']} reproducible")
    return 0 if result["reproducible"] == result["n"] else 1


if __name__ == "__main__":
    sys.exit(main())
