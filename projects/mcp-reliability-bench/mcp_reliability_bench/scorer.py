"""Contract scorer: exactly one verdict per synthetic tool call.

Check order is fixed (first failure wins), which is what makes the
hand-anchored tests possible:

1. tool exists?            -> unknown_tool
2. unknown argument keys?  -> hallucinated_arg
3. required param absent?  -> missing_required
4. per provided param, in spec order:
   null -> null_value; wrong container type -> type_mismatch;
   wrong array element type -> nested_type_mismatch; enum miss ->
   enum_violation; numeric out of range -> range_violation;
   string too short / pattern miss -> format_violation
5. otherwise -> PASS
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

from .tool_specs import TOOL_INDEX, container_ok

PASS = "PASS"
FAIL = "FAIL"


@dataclass(frozen=True)
class CaseResult:
    tool: str
    case_id: str
    category: str
    verdict: str
    message: str


@dataclass(frozen=True)
class CorpusResult:
    seed: int
    results: tuple
    n_cases: int
    n_pass: int
    n_fail: int
    pass_rate: float
    by_category: Dict[str, Dict[str, int]]
    by_tool: Dict[str, Dict[str, int]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "seed": self.seed,
            "n_cases": self.n_cases,
            "n_pass": self.n_pass,
            "n_fail": self.n_fail,
            "pass_rate": self.pass_rate,
            "by_category": self.by_category,
            "by_tool": self.by_tool,
            "cases": [
                {"tool": r.tool, "case_id": r.case_id, "category": r.category,
                 "verdict": r.verdict, "message": r.message}
                for r in self.results
            ],
        }


def _check_param(spec_name: str, p, v) -> Any:
    """Return (ok, category, message) for one provided param value."""
    if not container_ok(p, v):
        got = "bool" if isinstance(v, bool) else type(v).__name__
        return False, "type_mismatch", f"{spec_name}.{p.name} expects {p.type}, got {got}"
    if p.type == "array":
        for i, item in enumerate(v):
            if not container_ok(type("P", (), {"type": p.item_type})(), item):
                got = "bool" if isinstance(item, bool) else type(item).__name__
                return (False, "nested_type_mismatch",
                        f"{spec_name}.{p.name}[{i}] expects {p.item_type}, got {got}")
    if p.enum and v not in p.enum:
        return False, "enum_violation", f"{spec_name}.{p.name}={v!r} not in {list(p.enum)}"
    if p.minimum is not None and v < p.minimum:
        return False, "range_violation", f"{spec_name}.{p.name}={v} below minimum {p.minimum:g}"
    if p.maximum is not None and v > p.maximum:
        return False, "range_violation", f"{spec_name}.{p.name}={v} above maximum {p.maximum:g}"
    if p.type == "string":
        if p.min_length is not None and len(v) < p.min_length:
            return (False, "format_violation",
                    f"{spec_name}.{p.name} too short (min length {p.min_length})")
        if p.pattern is not None and not re.search(p.pattern, v):
            return (False, "format_violation",
                    f"{spec_name}.{p.name}={v!r} fails pattern {p.pattern}")
    return True, "ok", ""


def score_case(case: Dict[str, Any], index=TOOL_INDEX) -> CaseResult:
    """Verdict carrying the scorer's DERIVED category.

    The case's own `category` field is only the fuzz corpus's claim;
    tests cross-check derived == label for every mutation case.
    """
    tool = case["tool"]
    spec = index.get(tool)
    if spec is None:
        return CaseResult(tool, case["case_id"], "unknown_tool", FAIL,
                          f"unknown tool '{tool}'")
    args = case["args"]
    known = {p.name for p in spec.params}
    unknown = sorted(k for k in args if k not in known)
    if unknown:
        return CaseResult(tool, case["case_id"], "hallucinated_arg", FAIL,
                          f"unknown argument(s) {unknown}; contract declares {sorted(known)}")
    for p in spec.params:
        if p.required and p.name not in args:
            return CaseResult(tool, case["case_id"], "missing_required", FAIL,
                              f"required argument '{p.name}' missing")
    for p in spec.params:
        if p.name not in args:
            continue
        v = args[p.name]
        if v is None:
            return CaseResult(tool, case["case_id"], "null_value", FAIL,
                              f"{spec.name}.{p.name} is null")
        ok, category, message = _check_param(spec.name, p, v)
        if not ok:
            return CaseResult(tool, case["case_id"], category, FAIL, message)
    return CaseResult(tool, case["case_id"], "ok", PASS, "contract satisfied")


def score_corpus(cases: List[Dict[str, Any]], seed: int,
                 index=TOOL_INDEX) -> CorpusResult:
    results = tuple(score_case(c, index) for c in cases)
    n = len(results)
    n_pass = sum(1 for r in results if r.verdict == PASS)
    by_category: Dict[str, Dict[str, int]] = {}
    by_tool: Dict[str, Dict[str, int]] = {}
    for r in results:
        c = by_category.setdefault(r.category, {"n": 0, "pass": 0, "fail": 0})
        c["n"] += 1
        c["pass" if r.verdict == PASS else "fail"] += 1
        t = by_tool.setdefault(r.tool, {"n": 0, "pass": 0, "fail": 0})
        t["n"] += 1
        t["pass" if r.verdict == PASS else "fail"] += 1
    return CorpusResult(
        seed=seed, results=results, n_cases=n, n_pass=n_pass, n_fail=n - n_pass,
        pass_rate=round(n_pass / n, 4) if n else 0.0,
        by_category=by_category, by_tool=by_tool,
    )
