"""Experiment A Task Suite: 18 Verifiable Tasks across Coding, Math, and Reasoning.

Each task defines:
- `prompt`: Clear, self-contained specification with exact output formatting instructions.
- `domain`: `"coding"` | `"math"` | `"reasoning"`.
- `extract_canonical(response_text)`: Extracts canonical candidate answer for `majority@k`
  (for coding tasks, runs functional clustering over a 6-input public probe vector so
  semantically equivalent implementations vote together — CodeT / AlphaCode style).
- `verify_public(response_text)`: **Non-oracle** test-time verifier returning a score in
  `[0.0, 1.0]` used by Verifier-Guided Best-of-N reranking (zero ground-truth leakage:
  coding uses public tests + AST safety check; math/reasoning use algebraic/constraint
  checkers or weak range sanity checks on non-invertible tasks).
- `grade_hidden(response_text)`: Ground-truth evaluator returning `(is_correct, failure_mode)`.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Sandboxed Python executor for verifiable coding tasks
# ---------------------------------------------------------------------------

_SANDBOX_DRIVER = r'''
import ast, json, math, sys, traceback

# Disable network / subprocess / dangerous os primitives inside sandboxed child
for _mod in ("socket", "ssl", "urllib", "http", "subprocess", "multiprocessing", "ctypes"):
    sys.modules[_mod] = None

payload = json.loads(sys.stdin.read())
code = payload["code"]
func_name = payload["func_name"]
cases = payload["cases"]
forbid_eval = payload.get("forbid_eval", False)

out = {"load_error": None, "forbidden_ast": False, "results": []}

try:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in ("os", "sys", "subprocess", "socket", "ctypes", "shutil", "pathlib"):
                    out["forbidden_ast"] = True
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in ("os", "sys", "subprocess", "socket", "ctypes", "shutil", "pathlib"):
                out["forbidden_ast"] = True
        elif forbid_eval and isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "compile", "__import__"):
                out["forbidden_ast"] = True
except Exception as exc:
    out["load_error"] = f"SyntaxError: {exc}"
    print(json.dumps(out))
    sys.exit(0)

if out["forbidden_ast"]:
    print(json.dumps(out))
    sys.exit(0)

ns = {}
try:
    exec(compile(tree, "<candidate>", "exec"), ns, ns)
    fn = ns.get(func_name)
    if not callable(fn):
        out["load_error"] = f"Missing callable {func_name}"
        print(json.dumps(out))
        sys.exit(0)
except Exception as exc:
    out["load_error"] = f"{type(exc).__name__}: {exc}"
    print(json.dumps(out))
    sys.exit(0)

for args in cases:
    try:
        # Deep-copy via JSON roundtrip so candidate mutation cannot corrupt test inputs
        fresh_args = json.loads(json.dumps(args))
        val = fn(*fresh_args)
        # Normalize tuples to lists for JSON serialization
        ser = json.loads(json.dumps(val))
        out["results"].append({"ok": True, "value": ser})
    except Exception as exc:
        out["results"].append({"ok": False, "error": f"{type(exc).__name__}: {exc}"})

print(json.dumps(out))
'''


def extract_python_code(text: str) -> Optional[str]:
    """Extract the last ```python ... ``` (or generic ``` ... ```) code block, or raw def."""
    if not text:
        return None
    py_blocks = re.findall(r"```(?:python|py)\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if py_blocks:
        return py_blocks[-1].strip()
    any_blocks = re.findall(r"```\s*\n(.*?)```", text, flags=re.DOTALL)
    if any_blocks:
        return any_blocks[-1].strip()
    m = re.search(r"(def\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(.*)", text, flags=re.DOTALL)
    if m:
        return m.group(1).strip()
    return None


def run_code_in_sandbox(
    code: str,
    func_name: str,
    cases: Sequence[Sequence[Any]],
    *,
    forbid_eval: bool = False,
    timeout_s: float = 2.0,
) -> Dict[str, Any]:
    """Execute candidate Python function in an isolated `-I -S -B` subprocess."""
    payload = json.dumps(
        {
            "code": code,
            "func_name": func_name,
            "cases": list(cases),
            "forbid_eval": forbid_eval,
        }
    )
    with tempfile.TemporaryDirectory(prefix="ttc_sbx_") as tmpdir:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-B", "-c", _SANDBOX_DRIVER],
                input=payload,
                text=True,
                capture_output=True,
                cwd=tmpdir,
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONNOUSERSITE": "1"},
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return {"load_error": "TimeoutExpired", "forbidden_ast": False, "results": []}
        if proc.returncode != 0 or not proc.stdout.strip():
            return {
                "load_error": f"SandboxError(rc={proc.returncode}): {proc.stderr.strip()[:160]}",
                "forbidden_ast": False,
                "results": [],
            }
        try:
            return json.loads(proc.stdout.strip().splitlines()[-1])
        except json.JSONDecodeError:
            return {"load_error": "MalformedSandboxOutput", "forbidden_ast": False, "results": []}


# ---------------------------------------------------------------------------
# Answer extraction helpers for Math & Reasoning
# ---------------------------------------------------------------------------

def extract_final_line(text: str) -> Optional[str]:
    """Extract the value after FINAL_ANSWER: (last occurrence) or fallback boxed/last line."""
    if not text:
        return None
    matches = re.findall(r"FINAL_ANSWER\s*:\s*([^\n]+)", text, flags=re.IGNORECASE)
    if matches:
        raw = matches[-1].strip()
        raw = re.sub(r"[`*$]", "", raw).strip().rstrip(".")
        return raw
    boxed = re.findall(r"\\boxed\{([^}]+)\}", text)
    if boxed:
        return boxed[-1].strip()
    return None


def parse_int_answer(text: str) -> Optional[int]:
    val = extract_final_line(text)
    if val is None:
        return None
    cleaned = val.replace(",", "").strip()
    m = re.search(r"-?\d+", cleaned)
    if not m:
        return None
    try:
        return int(m.group(0))
    except ValueError:
        return None


def parse_int_list_answer(text: str) -> Optional[List[int]]:
    val = extract_final_line(text)
    if val is None:
        return None
    nums = re.findall(r"-?\d+", val)
    if not nums:
        return None
    return [int(x) for x in nums]


def parse_alpha_token(text: str, allowed_chars: str, length: int) -> Optional[str]:
    val = extract_final_line(text)
    if val is None:
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]", "", val).upper()
    if len(cleaned) == length and all(ch in allowed_chars for ch in cleaned):
        return cleaned
    # Search inside val for exact-length token
    pattern = rf"\b[{re.escape(allowed_chars)}]{{{length}}}\b"
    m = re.search(pattern, val.upper())
    return m.group(0) if m else None


# ---------------------------------------------------------------------------
# Task dataclass
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TTCTask:
    task_id: str
    domain: str  # "coding" | "math" | "reasoning"
    title: str
    verifier_strength: str  # "strong_executable" | "strong_constraint" | "weak_sanity"
    prompt: str
    gold_answer: str
    extract_canonical: Callable[[str], Optional[str]]
    verify_public: Callable[[str], Tuple[float, str]]
    grade_hidden: Callable[[str], Tuple[bool, str]]


# ---------------------------------------------------------------------------
# 6 Verifiable Coding Tasks
# ---------------------------------------------------------------------------

def _make_coding_task(
    *,
    task_id: str,
    title: str,
    func_name: str,
    prompt: str,
    gold_code: str,
    public_cases: Sequence[Tuple[Sequence[Any], Any]],
    hidden_cases: Sequence[Tuple[Sequence[Any], Any]],
    forbid_eval: bool = False,
) -> TTCTask:
    # Build probe inputs for functional clustering (CodeT-style majority@k)
    probe_inputs = [c[0] for c in public_cases]

    def _extract_canonical(text: str) -> Optional[str]:
        code = extract_python_code(text)
        if not code:
            return None
        res = run_code_in_sandbox(code, func_name, probe_inputs, forbid_eval=forbid_eval)
        if res.get("load_error") or res.get("forbidden_ast"):
            return None
        results = res.get("results", [])
        if len(results) != len(probe_inputs) or any(not r.get("ok") for r in results):
            return None
        sig = json.dumps([r["value"] for r in results], sort_keys=True)
        return "fn_" + hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]

    def _verify_public(text: str) -> Tuple[float, str]:
        code = extract_python_code(text)
        if not code:
            return (0.0, "no_code_block")
        res = run_code_in_sandbox(
            code, func_name, [c[0] for c in public_cases], forbid_eval=forbid_eval
        )
        if res.get("forbidden_ast"):
            return (0.0, "forbidden_ast")
        if res.get("load_error"):
            return (0.0, f"load_error:{res['load_error'][:40]}")
        results = res.get("results", [])
        passed = 0
        for r, (_, expected) in zip(results, public_cases):
            if r.get("ok") and r.get("value") == expected:
                passed += 1
        score = round(passed / max(1, len(public_cases)), 4)
        return (score, f"public_{passed}/{len(public_cases)}")

    def _grade_hidden(text: str) -> Tuple[bool, str]:
        code = extract_python_code(text)
        if not code:
            return (False, "no_code_block")
        all_cases = list(public_cases) + list(hidden_cases)
        res = run_code_in_sandbox(
            code, func_name, [c[0] for c in all_cases], forbid_eval=forbid_eval
        )
        if res.get("forbidden_ast"):
            return (False, "forbidden_ast")
        if res.get("load_error"):
            return (False, "syntax_or_runtime_load_error")
        results = res.get("results", [])
        if len(results) != len(all_cases):
            return (False, "timeout_or_truncated")
        pub_n = len(public_cases)
        pub_ok = all(r.get("ok") and r.get("value") == exp for r, (_, exp) in zip(results[:pub_n], public_cases))
        hid_ok = all(r.get("ok") and r.get("value") == exp for r, (_, exp) in zip(results[pub_n:], hidden_cases))
        if pub_ok and hid_ok:
            return (True, "passed")
        if pub_ok and not hid_ok:
            return (False, "passed_public_failed_hidden_edge_case")
        if any(not r.get("ok") for r in results):
            return (False, "runtime_exception")
        return (False, "wrong_output_logic")

    return TTCTask(
        task_id=task_id,
        domain="coding",
        title=title,
        verifier_strength="strong_executable",
        prompt=prompt,
        gold_answer=gold_code,
        extract_canonical=_extract_canonical,
        verify_public=_verify_public,
        grade_hidden=_grade_hidden,
    )


def _build_coding_tasks() -> List[TTCTask]:
    t1 = _make_coding_task(
        task_id="code_interval_subtract",
        title="Half-Open Interval Union & Forbidden Subtraction",
        func_name="subtract_intervals",
        prompt=(
            "Write a Python function `subtract_intervals(allowed, forbidden)` where `allowed` and "
            "`forbidden` are lists of `[start, end]` integer half-open intervals `[start, end)`.\n"
            "Rules:\n"
            "1. Ignore any degenerate interval with `start >= end`.\n"
            "2. Merge overlapping or touching intervals in `allowed` (e.g., `[1,3]` and `[3,5]` merge to `[1,5]`).\n"
            "3. Subtract all intervals in `forbidden` from the merged `allowed` union.\n"
            "4. Return the remaining sorted, disjoint, non-empty `[start, end]` list of 2-element lists.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "def subtract_intervals(allowed, forbidden):\n"
            "    def merge(ivs):\n"
            "        pts = sorted([a, b] for a, b in ivs if a < b)\n"
            "        res = []\n"
            "        for a, b in pts:\n"
            "            if res and a <= res[-1][1]:\n"
            "                res[-1][1] = max(res[-1][1], b)\n"
            "            else:\n"
            "                res.append([a, b])\n"
            "        return res\n"
            "    cur = merge(allowed)\n"
            "    for fa, fb in merge(forbidden):\n"
            "        nxt = []\n"
            "        for a, b in cur:\n"
            "            if fb <= a or fa >= b:\n"
            "                nxt.append([a, b])\n"
            "            else:\n"
            "                if a < fa: nxt.append([a, fa])\n"
            "                if fb < b: nxt.append([fb, b])\n"
            "        cur = nxt\n"
            "    return cur\n"
        ),
        public_cases=[
            (([[1, 5], [5, 10]], [[3, 7]]), [[1, 3], [7, 10]]),
            (([[0, 10]], [[0, 10]]), []),
            (([[2, 8], [10, 12]], [[4, 5], [6, 11]]), [[2, 4], [5, 6], [11, 12]]),
        ],
        hidden_cases=[
            (([[5, 5], [1, 4], [2, 6]], [[6, 6], [0, 2]]), [[2, 6]]),
            (([[1, 20]], [[2, 4], [3, 6], [10, 12], [11, 15], [18, 25]]), [[1, 2], [6, 10], [15, 18]]),
            (([[-10, -2], [-5, 3]], [[-7, -6], [-3, 0]]), [[-10, -7], [-6, -3], [0, 3]]),
            (([], [[1, 5]]), []),
            (([[1, 3], [5, 7]], []), [[1, 3], [5, 7]]),
            (([[10, 2], [4, 4]], [[1, 9]]), []),
        ],
    )

    t2 = _make_coding_task(
        task_id="code_expr_trunc_zero",
        title="Integer Expression Evaluator (Truncate-Toward-Zero Division + Unary Minus)",
        func_name="eval_expr",
        prompt=(
            "Write a Python function `eval_expr(expr)` that evaluates an integer arithmetic expression string.\n"
            "Rules:\n"
            "- Supports non-negative integers, whitespace, parentheses `()`, binary `+`, `-`, `*`, `/`, and unary `-` (e.g., `-(3 + 4)`, `10 / -3`, `--5`).\n"
            "- Division `/` MUST truncate toward zero (e.g., `-7 / 2 == -3`, `7 / -2 == -3`, `-7 / -2 == 3`), NOT Python floor division.\n"
            "- Standard precedence: unary `-` binds tighter than `*`/`/` which bind tighter than `+`/`-`; `*`/`/` and `+`/`-` are left-associative.\n"
            "- Do NOT use `eval`, `exec`, or `compile`.\n"
            "- Return an integer.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "def eval_expr(expr):\n"
            "    s = expr.replace(' ', '')\n"
            "    i = 0\n"
            "    n = len(s)\n"
            "    def parse_expr():\n"
            "        nonlocal i\n"
            "        val = parse_term()\n"
            "        while i < n and s[i] in '+-':\n"
            "            op = s[i]; i += 1\n"
            "            rhs = parse_term()\n"
            "            val = val + rhs if op == '+' else val - rhs\n"
            "        return val\n"
            "    def parse_term():\n"
            "        nonlocal i\n"
            "        val = parse_unary()\n"
            "        while i < n and s[i] in '*/':\n"
            "            op = s[i]; i += 1\n"
            "            rhs = parse_unary()\n"
            "            if op == '*': val *= rhs\n"
            "            else:\n"
            "                sign = -1 if (val < 0) ^ (rhs < 0) else 1\n"
            "                val = sign * (abs(val) // abs(rhs))\n"
            "        return val\n"
            "    def parse_unary():\n"
            "        nonlocal i\n"
            "        if i < n and s[i] == '-':\n"
            "            i += 1\n"
            "            return -parse_unary()\n"
            "        if i < n and s[i] == '(':\n"
            "            i += 1\n"
            "            v = parse_expr()\n"
            "            i += 1\n"
            "            return v\n"
            "        j = i\n"
            "        while i < n and s[i].isdigit(): i += 1\n"
            "        return int(s[j:i])\n"
            "    return parse_expr()\n"
        ),
        public_cases=[
            (("3 + 2 * 4",), 11),
            (("-(10 - 3) / 2",), -3),
            (("14 - 3 / 2",), 13),
        ],
        hidden_cases=[
            (("-7 / 2",), -3),
            (("7 / -2",), -3),
            (("-7 / -2",), 3),
            (("100 / -3 / -2",), 16),
            (("--5 + -(-3 * 2)",), 11),
            (("2 * (3 + -(4 * (5 - 8)))",), 30),
            (("0 - 1 - 2 - 3",), -6),
        ],
        forbid_eval=True,
    )

    t3 = _make_coding_task(
        task_id="code_lru_ttl_cache",
        title="Timestamped LRU Cache with Eager TTL Expiration",
        func_name="simulate_lru_ttl",
        prompt=(
            "Write a Python function `simulate_lru_ttl(capacity, ttl, ops)` simulating an LRU cache with TTL.\n"
            "- `capacity` is a positive integer; `ttl` is a positive integer.\n"
            "- `ops` is a list of operations:\n"
            "  - `[\"put\", t, key, val]`: First evict all entries where `t - entry_put_time >= ttl`. "
            "If `key` already exists (and is not expired), update its value, refresh its `entry_put_time = t`, and mark it most-recently-used. "
            "Otherwise, if cache size == `capacity`, evict the least-recently-used entry, then insert `key` with `entry_put_time = t`.\n"
            "  - `[\"get\", t, key]`: First evict expired entries (`t - entry_put_time >= ttl`). "
            "If `key` is present, mark it most-recently-used (do NOT change its `entry_put_time`!) and record its value; otherwise record `-1`.\n"
            "- Return the list of results from all `get` operations in order.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "from collections import OrderedDict\n"
            "def simulate_lru_ttl(capacity, ttl, ops):\n"
            "    cache = OrderedDict()\n"
            "    out = []\n"
            "    def purge(t):\n"
            "        dead = [k for k, (v, pt) in cache.items() if t - pt >= ttl]\n"
            "        for k in dead: del cache[k]\n"
            "    for op in ops:\n"
            "        if op[0] == 'put':\n"
            "            _, t, k, v = op\n"
            "            purge(t)\n"
            "            if k in cache:\n"
            "                cache.move_to_end(k)\n"
            "                cache[k] = (v, t)\n"
            "            else:\n"
            "                if len(cache) >= capacity:\n"
            "                    cache.popitem(last=False)\n"
            "                cache[k] = (v, t)\n"
            "        else:\n"
            "            _, t, k = op\n"
            "            purge(t)\n"
            "            if k in cache:\n"
            "                cache.move_to_end(k)\n"
            "                out.append(cache[k][0])\n"
            "            else:\n"
            "                out.append(-1)\n"
            "    return out\n"
        ),
        public_cases=[
            ((2, 5, [["put", 1, "a", 10], ["put", 2, "b", 20], ["get", 3, "a"], ["put", 4, "c", 30], ["get", 4, "b"], ["get", 6, "a"]]), [10, -1, -1]),
            ((1, 3, [["put", 0, "x", 1], ["get", 2, "x"], ["get", 3, "x"]]), [1, -1]),
            ((2, 10, [["put", 1, "a", 1], ["put", 2, "b", 2], ["put", 3, "a", 9], ["get", 4, "a"], ["get", 4, "b"]]), [9, 2]),
        ],
        hidden_cases=[
            # Key subtle test: `get` updates recency but MUST NOT refresh put_time!
            ((2, 5, [["put", 1, "a", 1], ["get", 4, "a"], ["get", 5, "a"], ["get", 6, "a"]]), [1, 1, -1]),
            # Key subtle test: expired entry must be purged BEFORE capacity eviction so non-expired LRU survives!
            ((2, 4, [["put", 0, "a", 1], ["put", 2, "b", 2], ["put", 4, "c", 3], ["get", 5, "b"], ["get", 5, "c"]]), [2, 3]),
            # Re-put refreshes put_time
            ((2, 4, [["put", 0, "a", 1], ["put", 3, "a", 2], ["get", 6, "a"], ["get", 7, "a"]]), [2, -1]),
            # Multiple expirations at same timestamp
            ((2, 3, [["put", 1, "a", 1], ["put", 1, "b", 2], ["get", 4, "a"], ["get", 4, "b"]]), [-1, -1]),
        ],
    )

    t4 = _make_coding_task(
        task_id="code_cron_next_fires",
        title="2-Field Cron Schedule Next-N Firing Times (Midnight Wrap)",
        func_name="next_cron_times",
        prompt=(
            "Write a Python function `next_cron_times(spec, start_h, start_m, count)`.\n"
            "- `spec` is `\"<min_expr> <hour_expr>\"` where minutes are `0..59` and hours are `0..23`.\n"
            "- Each field is a comma-separated list of tokens; each token is one of:\n"
            "  - `*` (all values in domain)\n"
            "  - `*/s` (values starting from 0 stepping by `s`, e.g., `*/15` -> `0,15,30,45`)\n"
            "  - `a-b` (inclusive range `a..b`)\n"
            "  - `a-b/s` (values `a, a+s, ... <= b`)\n"
            "  - `n` (single integer)\n"
            "- Return a list of the next `count` firing `[hour, minute]` pairs strictly AFTER `(start_h, start_m)`, wrapping past `23:59` into `00:00` as needed.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "def next_cron_times(spec, start_h, start_m, count):\n"
            "    def parse_field(expr, lo, hi):\n"
            "        vals = set()\n"
            "        for tok in expr.split(','):\n"
            "            step = 1\n"
            "            if '/' in tok:\n"
            "                base, st = tok.split('/')\n"
            "                step = int(st)\n"
            "            else:\n"
            "                base = tok\n"
            "            if base == '*':\n"
            "                a, b = lo, hi\n"
            "            elif '-' in base:\n"
            "                a, b = map(int, base.split('-'))\n"
            "            else:\n"
            "                a = b = int(base)\n"
            "            vals.update(range(a, b + 1, step))\n"
            "        return sorted(vals)\n"
            "    m_expr, h_expr = spec.split()\n"
            "    mins = parse_field(m_expr, 0, 59)\n"
            "    hrs = parse_field(h_expr, 0, 23)\n"
            "    all_t = [[h, m] for h in hrs for m in mins]\n"
            "    start = [start_h, start_m]\n"
            "    after = [t for t in all_t if t > start]\n"
            "    out = []\n"
            "    idx = 0\n"
            "    cur = after\n"
            "    while len(out) < count:\n"
            "        if idx < len(cur):\n"
            "            out.append(cur[idx]); idx += 1\n"
            "        else:\n"
            "            cur = all_t; idx = 0\n"
            "    return out\n"
        ),
        public_cases=[
            (("*/30 9-10", 9, 0, 3), [[9, 30], [10, 0], [10, 30]]),
            (("0,45 23", 23, 30, 3), [[23, 45], [23, 0], [23, 45]]),
            (("15-45/15 0", 0, 15, 2), [[0, 30], [0, 45]]),
        ],
        hidden_cases=[
            (("55,5-10/5 23,0", 23, 55, 4), [[0, 5], [0, 10], [0, 55], [23, 5]]),
            (("0 0", 0, 0, 2), [[0, 0], [0, 0]]),
            (("59 23", 23, 58, 2), [[23, 59], [23, 59]]),
            (("10,10,5-15/5 12", 12, 5, 3), [[12, 10], [12, 15], [12, 5]]),
            (("*/20 */12", 12, 20, 4), [[12, 40], [0, 0], [0, 20], [0, 40]]),
        ],
    )

    t5 = _make_coding_task(
        task_id="code_dag_critical_path",
        title="DAG Critical Path Length & Lexicographically Smallest Path",
        func_name="critical_path",
        prompt=(
            "Write a Python function `critical_path(durations, edges)`.\n"
            "- `durations`: dict mapping task ID string -> positive integer duration.\n"
            "- `edges`: list of `[u, v]` directed edges meaning task `u` must finish before `v` starts.\n"
            "- If the graph contains a cycle, return `[-1, []]`.\n"
            "- Otherwise, find the maximum total duration over all directed paths in the DAG (the critical path length). "
            "Among all paths achieving this exact maximum duration, return `[max_duration, lex_smallest_path]` where "
            "`lex_smallest_path` is the lexicographically smallest list of task IDs.\n"
            "- Note: an isolated task `u` is a valid path `[u]` of length `durations[u]`.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "from collections import defaultdict, deque\n"
            "def critical_path(durations, edges):\n"
            "    if not durations: return [0, []]\n"
            "    adj = defaultdict(list)\n"
            "    indeg = {u: 0 for u in durations}\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v)\n"
            "        indeg[v] += 1\n"
            "    q = deque([u for u, d in indeg.items() if d == 0])\n"
            "    topo = []\n"
            "    while q:\n"
            "        u = q.popleft()\n"
            "        topo.append(u)\n"
            "        for v in adj[u]:\n"
            "            indeg[v] -= 1\n"
            "            if indeg[v] == 0: q.append(v)\n"
            "    if len(topo) != len(durations):\n"
            "        return [-1, []]\n"
            "    # DP backwards from sinks so lexicographic comparison on full paths is exact!\n"
            "    best_len = {}\n"
            "    best_path = {}\n"
            "    for u in reversed(topo):\n"
            "        if not adj[u]:\n"
            "            best_len[u] = durations[u]\n"
            "            best_path[u] = [u]\n"
            "        else:\n"
            "            cand_len = -1\n"
            "            cand_path = None\n"
            "            for v in adj[u]:\n"
            "                l = durations[u] + best_len[v]\n"
            "                p = [u] + best_path[v]\n"
            "                if l > cand_len or (l == cand_len and p < cand_path):\n"
            "                    cand_len = l\n"
            "                    cand_path = p\n"
            "            best_len[u] = cand_len\n"
            "            best_path[u] = cand_path\n"
            "    max_l = max(best_len.values())\n"
            "    min_p = min(best_path[u] for u in durations if best_len[u] == max_l)\n"
            "    return [max_l, min_p]\n"
        ),
        public_cases=[
            (({"A": 3, "B": 2, "C": 4}, [["A", "C"], ["B", "C"]]), [7, ["A", "C"]]),
            (({"A": 2, "B": 2}, [["A", "B"], ["B", "A"]]), [-1, []]),
            (({"A": 3, "B": 3, "C": 1}, [["A", "C"], ["B", "C"]]), [4, ["A", "C"]]),
        ],
        hidden_cases=[
            # Lexicographic tie-break trap: forward DP comparing prefixes only can get order right,
            # but equal-length branches where start differs vs mid differs tests full-path lex compare!
            (({"A": 1, "B": 5, "C": 5, "D": 2, "E": 2}, [["A", "C"], ["A", "B"], ["B", "E"], ["C", "D"]]), [8, ["A", "B", "E"]]),
            (({"X": 10, "A": 4, "B": 6}, [["A", "B"]]), [10, ["A", "B"]]),
            (({"A": 1, "B": 2, "C": 3}, [["B", "C"], ["C", "B"]]), [-1, []]),
            (({"T1": 5}, []), [5, ["T1"]]),
            (({"A": 2, "B": 3, "C": 3, "D": 4}, [["A", "B"], ["A", "C"], ["B", "D"], ["C", "D"]]), [9, ["A", "B", "D"]]),
        ],
    )

    t6 = _make_coding_task(
        task_id="code_rle_nested_decode",
        title="Nested Run-Length String Decoder with Zero/Empty/Multi-Digit Counts",
        func_name="decode_rle",
        prompt=(
            "Write a Python function `decode_rle(s)` that decodes nested run-length encoded strings.\n"
            "Format:\n"
            "- `k[encoded]` repeats `encoded` exactly `k` times, where `k` is a non-negative integer (may be `0` or multi-digit like `12`).\n"
            "- Nesting is arbitrarily deep, e.g., `2[a3[bc]d]` -> `abcbcbcdabcbcbcd`.\n"
            "- Literal lowercase/uppercase letters outside brackets stay as-is.\n"
            "- Zero counts (`0[abc]`) produce empty string `\"\"`, and empty brackets (`5[]`) produce `\"\"`.\n"
            "- Digits ONLY appear immediately before `[`.\n"
            "Output ONLY clean Python code inside a ```python``` block."
        ),
        gold_code=(
            "def decode_rle(s):\n"
            "    stack = []\n"
            "    cur = []\n"
            "    num = 0\n"
            "    has_num = False\n"
            "    for ch in s:\n"
            "        if ch.isdigit():\n"
            "            num = num * 10 + int(ch)\n"
            "            has_num = True\n"
            "        elif ch == '[':\n"
            "            stack.append((''.join(cur), num if has_num else 1))\n"
            "            cur = []\n"
            "            num = 0\n"
            "            has_num = False\n"
            "        elif ch == ']':\n"
            "            prev, k = stack.pop()\n"
            "            cur = [prev + ''.join(cur) * k]\n"
            "        else:\n"
            "            cur.append(ch)\n"
            "    return ''.join(cur)\n"
        ),
        public_cases=[
            (("2[a3[bc]d]",), "abcbcbcdabcbcbcd"),
            (("x0[abc]y",), "xy"),
            (("3[]a",), "a"),
        ],
        hidden_cases=[
            (("12[a]",), "aaaaaaaaaaaa"),
            (("2[3[0[z]a]b]",), "aaabaaab"),
            (("pre2[a2[b]]post",), "preabbabbpost"),
            (("0[10[ab]]",), ""),
            (("",), ""),
            (("2[A1[B2[C]]]",), "ABCCABCC"),
        ],
    )

    return [t1, t2, t3, t4, t5, t6]


# ---------------------------------------------------------------------------
# 6 Verifiable Math / Number-Theory / Combinatorics Tasks
# ---------------------------------------------------------------------------

def _build_math_tasks() -> List[TTCTask]:
    # 1. CRT + digit sum (gold = 6352)
    def v_crt(text: str) -> Tuple[float, str]:
        x = parse_int_answer(text)
        if x is None:
            return (0.0, "parse_fail")
        checks = [
            x > 500,
            x % 7 == 3,
            x % 11 == 5,
            x % 13 == 8,
            sum(int(d) for d in str(abs(x))) == 16,
        ]
        frac = sum(checks) / len(checks)
        if all(checks):
            # Non-oracle preference for smaller valid solutions
            size_bonus = 1.0 / (1.0 + x / 100000.0)
            return (round(0.8 + 0.2 * size_bonus, 6), "all_constraints_met")
        return (round(0.6 * frac, 4), f"constraints_{sum(checks)}/5")

    def g_crt(text: str) -> Tuple[bool, str]:
        x = parse_int_answer(text)
        if x is None:
            return (False, "parse_fail")
        if x == 6352:
            return (True, "passed")
        if x > 500 and x % 7 == 3 and x % 11 == 5 and x % 13 == 8 and sum(int(d) for d in str(abs(x))) == 16:
            return (False, "valid_but_not_minimal")
        return (False, "constraint_violation")

    m1 = TTCTask(
        task_id="math_crt_digitsum",
        domain="math",
        title="Chinese Remainder Theorem + Digit-Sum Minimizer",
        verifier_strength="strong_constraint",
        prompt=(
            "Find the SMALLEST positive integer N > 500 such that ALL four conditions hold:\n"
            "1. N ≡ 3 (mod 7)\n"
            "2. N ≡ 5 (mod 11)\n"
            "3. N ≡ 8 (mod 13)\n"
            "4. The sum of the base-10 digits of N equals 16.\n"
            "Show concise steps and end with `FINAL_ANSWER: <integer>`."
        ),
        gold_answer="6352",
        extract_canonical=lambda t: str(parse_int_answer(t)) if parse_int_answer(t) is not None else None,
        verify_public=v_crt,
        grade_hidden=g_crt,
    )

    # 2. Modular quadratic Diophantine (gold = 297)
    def v_dioph(text: str) -> Tuple[float, str]:
        x = parse_int_answer(text)
        if x is None:
            return (0.0, "parse_fail")
        checks = [x > 200, x % 2 == 1, (x * x + 7 * x + 19) % 97 == 0]
        if all(checks):
            size_bonus = 1.0 / (1.0 + x / 10000.0)
            return (round(0.8 + 0.2 * size_bonus, 6), "all_constraints_met")
        return (round(0.6 * (sum(checks) / len(checks)), 4), f"constraints_{sum(checks)}/3")

    def g_dioph(text: str) -> Tuple[bool, str]:
        x = parse_int_answer(text)
        if x is None:
            return (False, "parse_fail")
        if x == 297:
            return (True, "passed")
        if x > 200 and x % 2 == 1 and (x * x + 7 * x + 19) % 97 == 0:
            return (False, "valid_but_not_minimal")
        return (False, "arithmetic_error")

    m2 = TTCTask(
        task_id="math_diophantine_mod97",
        domain="math",
        title="Smallest Odd Root of Modular Quadratic (mod 97)",
        verifier_strength="strong_constraint",
        prompt=(
            "Find the SMALLEST odd integer x > 200 such that (x^2 + 7x + 19) is divisible by 97.\n"
            "Show concise steps (verify your candidate explicitly) and end with `FINAL_ANSWER: <integer>`."
        ),
        gold_answer="297",
        extract_canonical=lambda t: str(parse_int_answer(t)) if parse_int_answer(t) is not None else None,
        verify_public=v_dioph,
        grade_hidden=g_dioph,
    )

    # 3. Dual-base palindrome > 500 divisible by 3 (gold = 585; oct(585) = '1111')
    def _is_pal(s: str) -> bool:
        return s == s[::-1]

    def v_pal(text: str) -> Tuple[float, str]:
        x = parse_int_answer(text)
        if x is None or x <= 0:
            return (0.0, "parse_fail")
        checks = [x > 500, x % 3 == 0, _is_pal(str(x)), _is_pal(oct(x)[2:])]
        if all(checks):
            size_bonus = 1.0 / (1.0 + x / 10000.0)
            return (round(0.8 + 0.2 * size_bonus, 6), "all_constraints_met")
        return (round(0.6 * (sum(checks) / len(checks)), 4), f"constraints_{sum(checks)}/4")

    def g_pal(text: str) -> Tuple[bool, str]:
        x = parse_int_answer(text)
        if x is None:
            return (False, "parse_fail")
        if x == 585:
            return (True, "passed")
        if x > 500 and x % 3 == 0 and _is_pal(str(x)) and _is_pal(oct(x)[2:]):
            return (False, "valid_but_not_minimal")
        return (False, "constraint_violation")

    m3 = TTCTask(
        task_id="math_dual_base_palindrome",
        domain="math",
        title="Smallest Base-10 & Base-8 Palindrome > 500 Divisible by 3",
        verifier_strength="strong_constraint",
        prompt=(
            "Find the SMALLEST integer N > 500 such that:\n"
            "1. N is a palindrome in base 10,\n"
            "2. N is a palindrome in base 8 (octal),\n"
            "3. N is divisible by 3.\n"
            "Show concise steps and end with `FINAL_ANSWER: <integer>`."
        ),
        gold_answer="585",
        extract_canonical=lambda t: str(parse_int_answer(t)) if parse_int_answer(t) is not None else None,
        verify_public=v_pal,
        grade_hidden=g_pal,
    )

    # 4. Modular linear equation mod prime 1009: 137 * x ≡ 421 (mod 1009) -> unique x = 607
    def v_modinv(text: str) -> Tuple[float, str]:
        x = parse_int_answer(text)
        if x is None:
            return (0.0, "parse_fail")
        if 1 <= x <= 1008 and (137 * x) % 1009 == 421:
            return (1.0, "exact_inverse_verified")
        if 1 <= x <= 1008:
            return (0.2, "in_range_wrong_residue")
        return (0.0, "out_of_range")

    def g_modinv(text: str) -> Tuple[bool, str]:
        x = parse_int_answer(text)
        if x is None:
            return (False, "parse_fail")
        return (True, "passed") if x == 607 else (False, "arithmetic_error")

    m4 = TTCTask(
        task_id="math_mod_linear_1009",
        domain="math",
        title="Modular Linear Equation mod Prime 1009",
        verifier_strength="strong_constraint",
        prompt=(
            "Find the unique integer x in [1, 1008] such that:\n"
            "  137 * x ≡ 421 (mod 1009)\n"
            "(Note: 1009 is prime.) Show concise extended-Euclidean steps and end with `FINAL_ANSWER: <integer>`."
        ),
        gold_answer="607",
        extract_canonical=lambda t: str(parse_int_answer(t)) if parse_int_answer(t) is not None else None,
        verify_public=v_modinv,
        grade_hidden=g_modinv,
    )

    # 5. Exact constrained 4-subset sum (unique: 19,24,42,51)
    weights_set = {14, 19, 24, 29, 33, 38, 42, 47, 51, 58}

    def canon_subset(text: str) -> Optional[str]:
        nums = parse_int_list_answer(text)
        if not nums or len(nums) != 4:
            return None
        return ",".join(str(x) for x in sorted(nums))

    def v_subset(text: str) -> Tuple[float, str]:
        nums = parse_int_list_answer(text)
        if not nums:
            return (0.0, "parse_fail")
        s = sorted(nums)
        checks = [
            len(s) == 4,
            len(set(s)) == 4,
            all(v in weights_set for v in s),
            sum(s) == 136,
            (s[-1] - s[0] <= 32) if len(s) >= 2 else False,
        ]
        if all(checks):
            return (1.0, "exact_subset_verified")
        return (round(0.6 * (sum(checks) / len(checks)), 4), f"constraints_{sum(checks)}/5")

    def g_subset(text: str) -> Tuple[bool, str]:
        c = canon_subset(text)
        if c is None:
            return (False, "parse_fail")
        return (True, "passed") if c == "19,24,42,51" else (False, "constraint_violation")

    m5 = TTCTask(
        task_id="math_constrained_subset4",
        domain="math",
        title="Exact 4-Element Bounded-Span Subset Sum",
        verifier_strength="strong_constraint",
        prompt=(
            "From the set W = {14, 19, 24, 29, 33, 38, 42, 47, 51, 58}, find the unique subset of "
            "4 distinct elements whose sum is 136 AND where (max element - min element) <= 32.\n"
            "Show concise steps and end with `FINAL_ANSWER: a,b,c,d` (sorted ascending, comma-separated)."
        ),
        gold_answer="19,24,42,51",
        extract_canonical=canon_subset,
        verify_public=v_subset,
        grade_hidden=g_subset,
    )

    # 6. Non-invertible modular recurrence a_12 = 4 (deliberately weak sanity verifier!)
    def v_recur(text: str) -> Tuple[float, str]:
        x = parse_int_answer(text)
        if x is None:
            return (0.0, "parse_fail")
        # Non-invertible forward recurrence: test-time verifier only checks valid residue range [0, 96]
        if 0 <= x < 97:
            return (0.5, "weak_range_sanity_only")
        return (0.1, "out_of_mod_range")

    def g_recur(text: str) -> Tuple[bool, str]:
        x = parse_int_answer(text)
        if x is None:
            return (False, "parse_fail")
        return (True, "passed") if x == 4 else (False, "step_propagation_error")

    m6 = TTCTask(
        task_id="math_recurrence_a12_mod97",
        domain="math",
        title="Forward Linear Recurrence a_12 mod 97 (Weak Verifier Control)",
        verifier_strength="weak_sanity",
        prompt=(
            "Define the sequence: a_0 = 1, a_1 = 2, and for n >= 2:\n"
            "  a_n = (3 * a_{n-1} + 2 * a_{n-2} + n) mod 97.\n"
            "Compute a_12 carefully term by term. End with `FINAL_ANSWER: <integer>`."
        ),
        gold_answer="4",
        extract_canonical=lambda t: str(parse_int_answer(t)) if parse_int_answer(t) is not None else None,
        verify_public=v_recur,
        grade_hidden=g_recur,
    )

    return [m1, m2, m3, m4, m5, m6]


# ---------------------------------------------------------------------------
# 6 Verifiable Constraint-Satisfaction & State-Trace Reasoning Tasks
# ---------------------------------------------------------------------------

def _build_reasoning_tasks() -> List[TTCTask]:
    # 1. 5-job scheduling CSP -> unique BCDAE
    def canon_sched(text: str) -> Optional[str]:
        return parse_alpha_token(text, "ABCDE", 5)

    def v_sched(text: str) -> Tuple[float, str]:
        s = canon_sched(text)
        if s is None or len(set(s)) != 5:
            return (0.0, "invalid_permutation")
        pos = {ch: i + 1 for i, ch in enumerate(s)}
        checks = [
            pos["A"] not in (1, 5),
            pos["C"] == pos["B"] + 1,
            pos["D"] < pos["A"],
            abs(pos["E"] - pos["D"]) != 1,
            pos["C"] % 2 == 0,
            pos["E"] > pos["B"],
            pos["D"] > pos["B"],
        ]
        return (round(sum(checks) / len(checks), 4), f"csp_{sum(checks)}/7")

    def g_sched(text: str) -> Tuple[bool, str]:
        s = canon_sched(text)
        if s is None:
            return (False, "parse_fail")
        return (True, "passed") if s == "BCDAE" else (False, "constraint_violation")

    r1 = TTCTask(
        task_id="reason_schedule_csp5",
        domain="reasoning",
        title="5-Job Ordering Constraint Satisfaction Puzzle",
        verifier_strength="strong_constraint",
        prompt=(
            "Schedule 5 distinct jobs A, B, C, D, E into slots 1, 2, 3, 4, 5 (one job per slot) satisfying ALL 7 rules:\n"
            "1. A is NOT in slot 1 and NOT in slot 5.\n"
            "2. C is immediately after B (slot(C) = slot(B) + 1).\n"
            "3. D is earlier than A (slot(D) < slot(A)).\n"
            "4. E is NOT adjacent to D (|slot(E) - slot(D)| != 1).\n"
            "5. C is in an even-numbered slot (2 or 4).\n"
            "6. E is later than B.\n"
            "7. D is later than B.\n"
            "Give the 5-letter order from slot 1 to slot 5. End with `FINAL_ANSWER: <5-letter string>`."
        ),
        gold_answer="BCDAE",
        extract_canonical=canon_sched,
        verify_public=v_sched,
        grade_hidden=g_sched,
    )

    # 2. 6-node graph 3-coloring (unique: RGBRGB)
    edges_g = [(0, 1), (0, 2), (1, 2), (1, 3), (2, 3), (2, 4), (3, 4), (3, 5), (4, 5)]

    def canon_col(text: str) -> Optional[str]:
        return parse_alpha_token(text, "BGR", 6)

    def v_col(text: str) -> Tuple[float, str]:
        s = canon_col(text)
        if s is None:
            return (0.0, "parse_fail")
        checks = [s[0] == "R", s[5] == "B"] + [s[u] != s[v] for u, v in edges_g]
        return (round(sum(checks) / len(checks), 4), f"edges_{sum(checks)}/{len(checks)}")

    def g_col(text: str) -> Tuple[bool, str]:
        s = canon_col(text)
        if s is None:
            return (False, "parse_fail")
        return (True, "passed") if s == "RGBRGB" else (False, "coloring_conflict")

    r2 = TTCTask(
        task_id="reason_graph_3color",
        domain="reasoning",
        title="Pinned 6-Node Planar Graph 3-Coloring",
        verifier_strength="strong_constraint",
        prompt=(
            "Assign each node 0, 1, 2, 3, 4, 5 a color from {R, G, B} such that no edge connects two nodes of the same color.\n"
            "Pinned colors: node 0 = R, node 5 = B.\n"
            "Edges: (0,1), (0,2), (1,2), (1,3), (2,3), (2,4), (3,4), (3,5), (4,5).\n"
            "Give the 6-character color string for nodes 0..5 in order. End with `FINAL_ANSWER: <6 letters>`."
        ),
        gold_answer="RGBRGB",
        extract_canonical=canon_col,
        verify_public=v_col,
        grade_hidden=g_col,
    )

    # 3. 5-step register state machine (gold: 0,15,0; weak verifier control!)
    def canon_reg(text: str) -> Optional[str]:
        nums = parse_int_list_answer(text)
        if not nums or len(nums) != 3:
            return None
        return ",".join(str(x) for x in nums)

    def v_reg(text: str) -> Tuple[float, str]:
        nums = parse_int_list_answer(text)
        if not nums or len(nums) != 3:
            return (0.0, "parse_fail")
        r0, r1, r2 = nums
        # Non-invertible trace: only range invariants known at test time
        if 0 <= r0 < 19 and 0 <= r1 < 23 and 0 <= r2 < 10:
            return (0.5, "weak_invariant_only")
        return (0.1, "range_violation")

    def g_reg(text: str) -> Tuple[bool, str]:
        c = canon_reg(text)
        if c is None:
            return (False, "parse_fail")
        return (True, "passed") if c == "0,15,0" else (False, "state_trace_error")

    r3 = TTCTask(
        task_id="reason_register_vm_trace",
        domain="reasoning",
        title="5-Step Branching Register Machine Trace (Weak Verifier Control)",
        verifier_strength="weak_sanity",
        prompt=(
            "Start with registers (R0, R1, R2) = (3, 7, 2). Execute steps t = 1, 2, 3, 4, 5 in order:\n"
            "  If (R0 + R1) is even:\n"
            "    R0 = (R0 * 2 + t) mod 19\n"
            "    R2 = (R2 + R1) mod 11\n"
            "  Else:\n"
            "    R1 = (R1 + R2 * 3 + t) mod 23\n"
            "    R0 = (R0 + 5) mod 19\n"
            "  Then (always): R2 = (R2 + R0) mod 10\n"
            "Trace each step carefully and end with `FINAL_ANSWER: R0,R1,R2`."
        ),
        gold_answer="0,15,0",
        extract_canonical=canon_reg,
        verify_public=v_reg,
        grade_hidden=g_reg,
    )

    # 4. 5-person Knights & Knaves (unique: NKNKN)
    def canon_kk(text: str) -> Optional[str]:
        return parse_alpha_token(text, "KN", 5)

    def v_kk(text: str) -> Tuple[float, str]:
        s = canon_kk(text)
        if s is None:
            return (0.0, "parse_fail")
        A, B, C, D, E = [ch == "K" for ch in s]
        sA = sum([A, B, C, D, E]) == 1
        sB = (A == C)
        sC = ((not D) or E)
        sD = (B and (not E))
        sE = (A and (not D))
        checks = [A == sA, B == sB, C == sC, D == sD, E == sE]
        return (round(sum(checks) / len(checks), 4), f"stmts_{sum(checks)}/5")

    def g_kk(text: str) -> Tuple[bool, str]:
        s = canon_kk(text)
        if s is None:
            return (False, "parse_fail")
        return (True, "passed") if s == "NKNKN" else (False, "logic_contradiction")

    r4 = TTCTask(
        task_id="reason_knights_knaves5",
        domain="reasoning",
        title="5-Agent Knights & Knaves Truth-Table Deduction",
        verifier_strength="strong_constraint",
        prompt=(
            "Five people A, B, C, D, E are each either a Knight (K, always tells the truth) or a Knave (N, always lies).\n"
            "- A says: \"Exactly one of us five is a Knight.\"\n"
            "- B says: \"A and C are of the same type.\"\n"
            "- C says: \"D is a Knave, or E is a Knight (inclusive).\"\n"
            "- D says: \"B is a Knight and E is a Knave.\"\n"
            "- E says: \"A is a Knight and D is a Knave.\"\n"
            "Find the unique 5-letter K/N string for A,B,C,D,E in order. End with `FINAL_ANSWER: <5 K/N letters>`."
        ),
        gold_answer="NKNKN",
        extract_canonical=canon_kk,
        verify_public=v_kk,
        grade_hidden=g_kk,
    )

    # 5. Cryptarithm AB * C = DDA (distinct non-zero digits, C >= 3) -> unique 2,8,4,1
    def canon_crypt(text: str) -> Optional[str]:
        nums = parse_int_list_answer(text)
        if nums and len(nums) == 4:
            return ",".join(str(x) for x in nums)
        tok = parse_alpha_token(text, "0123456789", 4)
        if tok:
            return ",".join(list(tok))
        return None

    def v_crypt(text: str) -> Tuple[float, str]:
        c = canon_crypt(text)
        if c is None:
            return (0.0, "parse_fail")
        A, B, C, D = [int(x) for x in c.split(",")]
        checks = [
            all(1 <= d <= 9 for d in (A, B, C, D)),
            len({A, B, C, D}) == 4,
            C >= 3,
            (10 * A + B) * C == 100 * D + 10 * D + A,
        ]
        return (round(sum(checks) / len(checks), 4), f"crypt_{sum(checks)}/4")

    def g_crypt(text: str) -> Tuple[bool, str]:
        c = canon_crypt(text)
        if c is None:
            return (False, "parse_fail")
        return (True, "passed") if c == "2,8,4,1" else (False, "equation_mismatch")

    r5 = TTCTask(
        task_id="reason_cryptarithm_mul",
        domain="reasoning",
        title="Base-10 Multiplication Cryptarithm (AB * C = DDA)",
        verifier_strength="strong_constraint",
        prompt=(
            "Assign distinct non-zero digits (1..9) to A, B, C, D such that:\n"
            "  (10*A + B) * C = 100*D + 10*D + A   (i.e. two-digit AB times C equals three-digit DDA)\n"
            "and C >= 3.\n"
            "Find the unique digits A,B,C,D. End with `FINAL_ANSWER: A,B,C,D`."
        ),
        gold_answer="2,8,4,1",
        extract_canonical=canon_crypt,
        verify_public=v_crypt,
        grade_hidden=g_crypt,
    )

    # 6. Scrambled 8-service DAG deployment waves (cap=2, exactly 4 waves) -> unique 32414312
    # Mapping from canonical (A,B,C,D,E,F,G,H) -> (S4,S7,S2,S8,S1,S6,S3,S5)
    # Deps: S4->S2, S7->S2, S4->S8, S2->S1, S8->S1, S8->S6, S1->S3, S6->S3, S1->S5
    wave_deps = {
        "S1": ["S2", "S8"],
        "S2": ["S4", "S7"],
        "S3": ["S1", "S6"],
        "S4": [],
        "S5": ["S1"],
        "S6": ["S8"],
        "S7": [],
        "S8": ["S4"],
    }

    def canon_waves(text: str) -> Optional[str]:
        tok = parse_alpha_token(text, "1234", 8)
        if tok:
            return tok
        nums = parse_int_list_answer(text)
        if nums and len(nums) == 8 and all(1 <= x <= 4 for x in nums):
            return "".join(str(x) for x in nums)
        return None

    def v_waves(text: str) -> Tuple[float, str]:
        s = canon_waves(text)
        if s is None:
            return (0.0, "parse_fail")
        mp = {f"S{i+1}": int(s[i]) for i in range(8)}
        cap_checks = [list(mp.values()).count(w) <= 2 for w in (1, 2, 3, 4)]
        dep_checks = [mp[d] < mp[svc] for svc, ds in wave_deps.items() for d in ds]
        all_checks = cap_checks + dep_checks
        return (round(sum(all_checks) / len(all_checks), 4), f"dag_{sum(all_checks)}/{len(all_checks)}")

    def g_waves(text: str) -> Tuple[bool, str]:
        s = canon_waves(text)
        if s is None:
            return (False, "parse_fail")
        return (True, "passed") if s == "32414312" else (False, "precedence_or_cap_violation")

    r6 = TTCTask(
        task_id="reason_dag_deploy_waves",
        domain="reasoning",
        title="8-Microservice Concurrency-Capped Deployment Wave Planner",
        verifier_strength="strong_constraint",
        prompt=(
            "Assign 8 microservices S1..S8 to deployment waves 1, 2, 3, or 4 (at most 2 services per wave).\n"
            "Every dependency `X -> Y` means X MUST be deployed in a STRICTLY EARLIER wave than Y (`wave(X) < wave(Y)`):\n"
            "  S4 -> S2, S7 -> S2, S4 -> S8, S2 -> S1, S8 -> S1, S8 -> S6, S1 -> S3, S6 -> S3, S1 -> S5.\n"
            "Find the unique valid 4-wave assignment for S1,S2,S3,S4,S5,S6,S7,S8 in order as an 8-digit string (e.g. `12341234`).\n"
            "End with `FINAL_ANSWER: <8 digits>`."
        ),
        gold_answer="32414312",
        extract_canonical=canon_waves,
        verify_public=v_waves,
        grade_hidden=g_waves,
    )

    return [r1, r2, r3, r4, r5, r6]


def get_ttc_tasks() -> List[TTCTask]:
    """Return all 18 verifiable Experiment A tasks (6 coding, 6 math, 6 reasoning)."""
    return _build_coding_tasks() + _build_math_tasks() + _build_reasoning_tasks()
