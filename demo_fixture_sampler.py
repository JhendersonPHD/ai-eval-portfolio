"""Demo fixture sampler (pure Python, stdlib only).

Builds deterministic, redacted sample slices for static portfolio
demos from JSON-like data. ``redact_value`` masks secret-like strings
(key prefixes, IPv4 addresses, ``op://`` refs) and whole values under
key/token/secret/password field names. ``sample_fixture`` picks a
slice by strategy (``first``, evenly spaced ``strided``, or seeded
``random``) without mutating the input. ``build_demo_fixture`` wraps
the slice in a schema envelope; ``to_json`` emits deterministic JSON.
Strict L3 air-gap on fixture names. No I/O, no CLI wrapper.
"""
import copy
import json
import random
import re

SCHEMA = "l3-portfolio/demo-fixture/v1"
_STRATEGIES = ("first", "strided", "random")
_SECRET_RE = re.compile(r"\b(?:sk|pk|ghp|gho|AKIA)-[A-Za-z0-9]{8,}")
_IPV4_RE = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
_OP_RE = re.compile(r"op://\S+")
_KEY_NAME_RE = re.compile(r"key|token|secret|password", re.I)


class SampleError(ValueError):
    pass


def redact_text(text, placeholder="REDACTED"):
    """Mask secret-like substrings inside one string."""
    if not isinstance(text, str):
        raise SampleError("text must be a string")
    text = _SECRET_RE.sub(placeholder, text)
    text = _IPV4_RE.sub(placeholder, text)
    return _OP_RE.sub(placeholder, text)


def redact_value(value, placeholder="REDACTED"):
    """Deep-redact JSON-like data; input is not mutated."""
    if isinstance(value, dict):
        return {key: (placeholder if _KEY_NAME_RE.search(str(key))
                      else redact_value(item, placeholder))
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact_value(item, placeholder) for item in value]
    if isinstance(value, str):
        return redact_text(value, placeholder)
    return value


def _pick_indices(total, limit, strategy, seed):
    if strategy == "first":
        return list(range(limit))
    if strategy == "strided":
        if limit == 1:
            return [total // 2]
        return sorted({round(i * (total - 1) / (limit - 1))
                       for i in range(limit)})
    return sorted(random.Random(seed).sample(range(total), limit))


def sample_fixture(data, *, limit, seed=0, strategy="first"):
    """Return a redacted, deep-copied slice of ``data`` (a list)."""
    if not isinstance(data, list) or not data:
        raise SampleError("data must be a non-empty list")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        raise SampleError("limit must be a positive integer")
    if limit > len(data):
        raise SampleError(f"limit {limit} exceeds data length {len(data)}")
    if strategy not in _STRATEGIES:
        raise SampleError(f"strategy must be one of {_STRATEGIES}")
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise SampleError("seed must be an integer")
    indices = _pick_indices(len(data), limit, strategy, seed)
    return [redact_value(copy.deepcopy(data[i])) for i in indices]


def build_demo_fixture(data, *, name, limit, seed=0, strategy="first"):
    """Sample ``data`` and wrap it in a schema envelope."""
    if not isinstance(name, str) or not name.strip():
        raise SampleError("name must be a non-empty string")
    if re.search(r"\bL2\b|GlassThorn", name, re.I):
        raise SampleError("name breaks the strict L3 air-gap")
    items = sample_fixture(data, limit=limit, seed=seed, strategy=strategy)
    return {"schema": SCHEMA, "name": name.strip(), "strategy": strategy,
            "seed": seed, "limit": limit, "total": len(data),
            "sampled": len(items), "items": items}


def to_json(fixture):
    """Deterministic JSON for one built fixture envelope."""
    return json.dumps(fixture, indent=2, sort_keys=True) + "\n"
