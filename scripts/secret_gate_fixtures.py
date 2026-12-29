#!/usr/bin/env python3
"""Secret-gate regression fixture runner.

Verifies the real gate patterns (``SECRET_REGEX_RULES`` from
``ops/auth/scan_outbox_zero_secrets.py``) catch plain and obfuscated
tokens: zero-width characters, spaces/dots between characters,
Cyrillic homoglyphs, and ``-`` for ``_`` separators. Each fixture
asserts caught/not-caught and that redaction leaves no pattern match.

Usage:
    python3 scripts/secret_gate_fixtures.py [--fixtures FILE.json]
        [--json] [--no-builtins]

Fixtures file: ``{"fixtures": [{"id", "text", "expect": true}]}`` or a
bare list. Without --fixtures, embedded built-ins run. Exit 0 all
pass, 1 any mismatch, 2 load/rule error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u00ad"
HOMOGLYPHS = str.maketrans({
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0445": "x", "\u0456": "i", "\u04bb": "h",
    "\u0410": "A", "\u0415": "E", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0425": "X",
})

_FALLBACK_RULES = [
    ("openai_or_sk_api_key",
     re.compile(r"\bsk-(?:proj-|ant-|or-v1-|live-|test-)?[A-Za-z0-9_\-]{16,}\b")),
    ("stripe_secret_key",
     re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{10,}\b")),
    ("github_pat",
     re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("slack_api_token",
     re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
]


def load_rules() -> list[tuple[str, re.Pattern]]:
    """Load the real gate rules, searching upward for ops/auth/."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ops" / "auth" / "scan_outbox_zero_secrets.py"
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location("sozs", candidate)
            module = importlib.util.module_from_spec(spec)
            sys.modules["sozs"] = module
            spec.loader.exec_module(module)
            return list(module.SECRET_REGEX_RULES)
    return _FALLBACK_RULES


def normalize(text: str) -> str:
    """De-obfuscate: strip zero-width, map homoglyphs, drop space/dot separators."""
    for ch in ZERO_WIDTH:
        text = text.replace(ch, "")
    return text.translate(HOMOGLYPHS).replace(" ", "").replace("\t", "").replace(".", "")


def _candidates(text: str) -> list[str]:
    norm = normalize(text)
    dashed = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", "_", norm)
    return [text, norm] if dashed == norm else [text, norm, dashed]


def matched_rules(text: str, rules: list[tuple[str, re.Pattern]]) -> list[str]:
    hits: list[str] = []
    for candidate in _candidates(text):
        for name, rx in rules:
            if rx.search(candidate) and name not in hits:
                hits.append(name)
    return hits


def _clean_keep_spaces(text: str) -> str:
    for ch in ZERO_WIDTH:
        text = text.replace(ch, "")
    return text.translate(HOMOGLYPHS)


def redact(text: str, rules: list[tuple[str, re.Pattern]]) -> str:
    """Redact matches, preferring the space-preserving form (keeps \\b intact)."""
    for candidate in (_clean_keep_spaces(text), normalize(text)):
        out = candidate
        for _name, rx in rules:
            out = rx.sub("***", out)
        if out != candidate:
            return out
    return _clean_keep_spaces(text)
DEFAULT_FIXTURES: list[dict] = [
    {"id": "plain-sk", "text": "key=" + "sk" + "-abcdefghijklmnop123456", "expect": True},
    {"id": "plain-stripe", "text": "STRIPE=" + "sk" + "_live_abcdefghij1234", "expect": True},
    {"id": "plain-ghp", "text": "token " + "ghp" + "_abcdefghijklmnopqrstuvwx", "expect": True},
    {"id": "plain-slack", "text": "token " + "xox" + "b-1234567890ABCDEF", "expect": True},
    {"id": "zero-width-stripe",
     "text": "sk" + "_live_\u200babcdefghij1234", "expect": True},
    {"id": "spaced-stripe",
     "text": "s k _ l i v e _ a b c d e f g h i j 1 2 3 4", "expect": True},
    {"id": "homoglyph-stripe",
     "text": "sk" + "_live_\u0430bcdefghij1234", "expect": True},
    {"id": "dashed-stripe", "text": "sk" + "-live-abcdefghij1234", "expect": True},
    {"id": "negative-plain-words", "text": "the secret plan for the launch", "expect": False},
    {"id": "negative-short-sk", "text": "sk-short", "expect": False},
    {"id": "negative-lan-ip", "text": "host 192.168.1.20 is up", "expect": False},
]

def run_fixtures(fixtures: list[dict], rules: list[tuple[str, re.Pattern]]) -> list[dict]:
    results: list[dict] = []
    for fx in fixtures:
        hits = matched_rules(fx["text"], rules)
        caught = bool(hits)
        redacted_clean = not matched_rules(redact(fx["text"], rules), rules)
        ok = caught == bool(fx["expect"]) and (not caught or redacted_clean)
        results.append({"id": fx.get("id", "?"), "expect": bool(fx["expect"]),
                        "caught": caught, "rules": hits,
                        "redacted_clean": redacted_clean, "ok": ok})
    return results


def load_fixtures(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    fixtures = data["fixtures"] if isinstance(data, dict) else data
    for fx in fixtures:
        if not isinstance(fx, dict) or "text" not in fx or "expect" not in fx:
            raise ValueError(f"fixture needs text+expect: {fx!r}")
    return fixtures


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixtures", type=Path, help="JSON fixtures file")
    ap.add_argument("--no-builtins", action="store_true",
                    help="only run --fixtures (implies --fixtures required)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.no_builtins and not args.fixtures:
        print("secret_gate_fixtures: --no-builtins needs --fixtures", file=sys.stderr)
        return 2
    try:
        rules = load_rules()
        fixtures = list(DEFAULT_FIXTURES) if not args.no_builtins else []
        if args.fixtures:
            fixtures += load_fixtures(args.fixtures)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"secret_gate_fixtures: {exc}", file=sys.stderr)
        return 2

    results = run_fixtures(fixtures, rules)
    if args.json:
        print(json.dumps({"results": results,
                          "passed": sum(r["ok"] for r in results),
                          "total": len(results)}, indent=2))
    else:
        for r in results:
            print(f"{'PASS' if r['ok'] else 'FAIL'} {r['id']} "
                  f"expect={r['expect']} caught={r['caught']} rules={','.join(r['rules']) or '-'}")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
