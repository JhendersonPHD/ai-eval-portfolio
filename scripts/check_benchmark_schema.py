#!/usr/bin/env python3
"""Wave 176 (2026-12-21) — benchmark JSON schema validator & CLI reporter.

Validates the case-study benchmark JSON documents under ``runs/*/results.json``
(plus any explicit file arguments) against three law families, deterministically
and offline (stdlib only):

  * **units** — every time-like metric key (latency / ttft / ttfa / itl / tpot /
    e2e / wall / elapsed / duration / prefill tokens; ``response_time`` bigram;
    token-boundary matched, case-insensitive — ``queue`` / ``decode`` /
    ``response`` alone are NOT time words) carrying a numeric or numeric-
    container value must declare its unit: either a unit suffix (``_ms`` ``_s``
    ``_sec`` ``_seconds`` ``_minutes`` ``_min``), an infix unit (``_s_`` as in
    ``extract_wall_s_cached_run``), a count-tail exemption (``_total``
    ``_count`` ``_size`` ``_depth`` ``_num``), a ratio suffix exemption (``_x``
    ``_ratio`` ``_pct`` ``_percent`` ``_pp``), or an entry in a top-level
    ``"units"`` map (``{key-or-path: unit}``). Violation kind:
    ``missing_units``.
  * **confidence intervals** — for every ``*_ci_low`` / ``*_ci_high`` pair (and
    the bare ``ci_low`` / ``ci_high``) at one dict level: both finite,
    ``low <= high`` (``ci_inverted``), and when a numeric sibling value with the
    same stem exists, ``low <= value <= high`` (``ci_bounds``).
    Non-numeric pair members: ``ci_non_numeric``.
  * **non-negative timings** — every time-like leaf that is a number must be
    finite and ``>= 0`` (``negative_timing``); every ``*_units`` counter
    (budget/cost/etc.) must be finite and ``>= 0`` (``negative_units``);
    non-finite numbers anywhere in a checked leaf: ``non_finite``.

Dict/list containers inherit the parent key's classification: a time-like
container's numeric leaves are checked for non-negativity/finite-ness but do
not need their own unit suffixes (the container name carries it).

Exit codes: ``0`` = clean, ``2`` = violations found, ``1`` = usage/IO error —
identical contract to ``scripts/validate_eval_runs.py`` (wave 283),
``scripts/check_sitemap_sync.py`` (wave 175) and
``scripts/check_xml_feeds.py`` (wave 294).

Findings are sorted by (file, kind, path, detail) so repeated runs produce
byte-identical output. Pure functions (``iter_targets``, ``check_document``,
``scan``, ``main``) are importable for pytest (see
``test_check_benchmark_schema_pins.py``).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_RUNS = REPO / "runs"

TIME_STEMS = ("latenc", "ttft", "ttfa", "itl", "tpot", "e2e", "wall",
              "elapsed", "duration", "prefill")
_KEY_SPLIT_RE = re.compile(r"[_\-\.\[\]/]+")


def _time_like_key(key: str) -> bool:
    """Token-boundary time-key test: 'title' is NOT time-like; 'itl_ms' is.
    'response_time' matches as a bigram; queue/decode/response alone are not
    time words (queue_depth counts, decode_tps is a rate, raw_response is
    text)."""
    low = key.lower()
    if "response_time" in low:
        return True
    for tok in _KEY_SPLIT_RE.split(low):
        for stem in TIME_STEMS:
            if tok == stem or tok.startswith(stem):
                return True
    return False


UNIT_SUFFIX_RE = re.compile(r"(_ms|_s|_sec|_seconds?|_minutes?|_min)$", re.I)
RATIO_SUFFIX_RE = re.compile(r"(_x|_ratio|_pct|_percent|_pp)$", re.I)
UNIT_INFIX_RE = re.compile(r"_(ms|s|sec|seconds?|min|minutes?)_", re.I)
COUNT_TAIL_RE = re.compile(r"_(total|count|size|depth|num)$", re.I)
CI_LOW_RE = re.compile(r"(^|_)ci_low$", re.I)
CI_HIGH_RE = re.compile(r"(^|_)ci_high$", re.I)
UNITS_COUNTER_RE = re.compile(r"_units$", re.I)
HIDDEN_RE = re.compile(r"^\.")

KNOWN_KINDS = (
    "missing_units",
    "ci_inverted",
    "ci_bounds",
    "ci_non_numeric",
    "negative_timing",
    "negative_units",
    "non_finite",
    "not_object",
    "parse_error",
)


def _vio(kind: str, path: str, detail: str) -> Dict[str, str]:
    return {"kind": kind, "path": path, "detail": detail}


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v: float) -> bool:
    return math.isfinite(v)


def iter_targets(root: Path, excludes: List[str]) -> List[Path]:
    """Deterministic target list: ``root/*/results.json`` when *root* is a
    directory (hidden dirs skipped, ``--exclude`` globs applied to the run
    dirname), else the explicit files given."""
    out: List[Path] = []
    if root.is_dir():
        for sub in sorted(root.iterdir()):
            if not sub.is_dir() or HIDDEN_RE.match(sub.name):
                continue
            if any(sub.match(ex) for ex in excludes):
                continue
            cand = sub / "results.json"
            if cand.is_file():
                out.append(cand)
    return out


def check_document(doc: Any, units_map: Dict[str, str]) -> List[Dict[str, str]]:
    """Validate one benchmark document. Returns violations (unsorted)."""
    if not isinstance(doc, dict):
        return [_vio("not_object", "$", f"top level is {type(doc).__name__}, expected object")]
    vio: List[Dict[str, str]] = []
    _walk(doc, "$", vio, units_map, time_like=False)
    _check_ci(doc, "$", vio)
    for sub_key in ("headline", "metrics", "cases", "runs"):
        sub = doc.get(sub_key)
        if isinstance(sub, dict):
            _check_ci(sub, f"$.{sub_key}", vio)
    return vio


def _unit_ok(key: str, path: str, units_map: Dict[str, str]) -> bool:
    if (UNIT_SUFFIX_RE.search(key) or RATIO_SUFFIX_RE.search(key)
            or UNIT_INFIX_RE.search(key) or COUNT_TAIL_RE.search(key)):
        return True
    if key in units_map or path in units_map:
        return True
    base = key.split(".")[-1]
    return base in units_map


def _walk(node: Any, path: str, vio: List[Dict[str, str]],
          units_map: Dict[str, str], time_like: bool) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            child_path = f"{path}.{k}"
            child_time = _time_like_key(k)
            if (child_time
                    and (isinstance(v, (dict, list)) or _is_num(v))
                    and not _unit_ok(k, child_path, units_map)
                    and not CI_LOW_RE.search(k)
                    and not CI_HIGH_RE.search(k)):
                vio.append(_vio("missing_units", child_path,
                                f"time-like key {k!r} carries no unit suffix, "
                                f"ratio exemption, or units-map entry"))
            _walk(v, child_path, vio, units_map,
                  time_like=child_time or time_like)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", vio, units_map, time_like)
    elif _is_num(node):
        if not _finite(node):
            vio.append(_vio("non_finite", path, repr(node)))
        elif time_like and node < 0:
            vio.append(_vio("negative_timing", path, f"{node} < 0"))
        elif UNITS_COUNTER_RE.search(path.split(".")[-1].split("[")[0]) and node < 0:
            vio.append(_vio("negative_units", path, f"{node} < 0"))


def _ci_stem(k: str, rx: "re.Pattern[str]") -> Optional[str]:
    m = rx.search(k)
    if not m:
        return None
    return k[:m.start()]


def _ci_value_key(stem: str, mapping: Dict[str, Any]) -> Optional[str]:
    if not stem:
        return None
    for cand in (stem, stem + "_ms", stem + "_s", stem + "_sec", stem + "_seconds"):
        if cand in mapping and _is_num(mapping[cand]):
            return cand
    return None


def _check_ci(mapping: Dict[str, Any], path: str,
              vio: List[Dict[str, str]]) -> None:
    lows: Dict[str, str] = {}
    highs: Dict[str, str] = {}
    for k in mapping:
        stem = _ci_stem(k, CI_LOW_RE)
        if stem is not None:
            lows[stem] = k
        stem = _ci_stem(k, CI_HIGH_RE)
        if stem is not None:
            highs[stem] = k
    for stem in sorted(set(lows) & set(highs)):
        lo_key, hi_key = lows[stem], highs[stem]
        lo, hi = mapping[lo_key], mapping[hi_key]
        lo_path = f"{path}.{lo_key}"
        hi_path = f"{path}.{hi_key}"
        if not (_is_num(lo) and _is_num(hi)):
            vio.append(_vio("ci_non_numeric", lo_path,
                            f"{lo_key}={lo!r} / {hi_key}={hi!r} not both numeric"))
            continue
        if not (_finite(lo) and _finite(hi)):
            vio.append(_vio("non_finite", lo_path, f"{lo!r} / {hi!r}"))
            continue
        if lo > hi:
            vio.append(_vio("ci_inverted", lo_path, f"{lo_key}={lo} > {hi_key}={hi}"))
            continue
        value_key = _ci_value_key(stem, mapping)
        if value_key:
            val = mapping[value_key]
            if not _finite(val):
                vio.append(_vio("non_finite", f"{path}.{value_key}", repr(val)))
            elif not (lo <= val <= hi):
                vio.append(_vio("ci_bounds", f"{path}.{value_key}",
                                f"{val} outside [{lo}, {hi}]"))


def scan(files: List[Path], base: Optional[Path] = None) -> Tuple[int, List[Dict[str, str]]]:
    """Scan *files*; returns (n_files, violations sorted by file/kind/path/detail).
    *base* makes violation ``file`` values repo-relative when given."""
    vio: List[Dict[str, str]] = []
    n = 0
    for f in files:
        n += 1
        name = str(f.relative_to(base)) if base is not None else f.name
        try:
            doc = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            vio.append({"file": name, **_vio("parse_error", "$", str(exc)[:120])})
            continue
        units_map = doc.get("units") if isinstance(doc, dict) else None
        if not isinstance(units_map, dict):
            units_map = {}
        for v in check_document(doc, units_map):
            vio.append({"file": name, **v})
    vio.sort(key=lambda v: (v["file"], v["kind"], v["path"], v["detail"]))
    return n, vio


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="*",
                    help="results.json files, or a runs/ directory (default: repo runs/)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob(s) matched against run dirname (repeatable)")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    args = ap.parse_args(argv)

    files: List[Path] = []
    base: Optional[Path] = None
    if not args.targets:
        root = DEFAULT_RUNS
        if not root.is_dir():
            print(f"error: default runs dir missing: {root}", file=sys.stderr)
            return 1
        files = iter_targets(root, args.exclude)
        base = REPO
    else:
        for t in args.targets:
            p = Path(t)
            if p.is_dir():
                files.extend(iter_targets(p, args.exclude))
            elif p.is_file():
                files.append(p)
            else:
                print(f"error: no such target: {t}", file=sys.stderr)
                return 1
    if not files:
        print("error: no target files", file=sys.stderr)
        return 1

    n, vio = scan(files, base)
    by_kind: Dict[str, int] = {}
    for v in vio:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1

    if args.json:
        print(json.dumps({"files": n, "violations": len(vio),
                          "by_kind": dict(sorted(by_kind.items())),
                          "items": vio}, indent=2, ensure_ascii=False))
    else:
        for v in vio:
            print(f"{v['file']}: {v['kind']} {v['path']} — {v['detail']}")
        summary = ", ".join(f"{k}={c}" for k, c in sorted(by_kind.items())) or "none"
        print(f"scanned {n} file(s): {len(vio)} violation(s) [{summary}]")
    return 2 if vio else 0


if __name__ == "__main__":
    sys.exit(main())
