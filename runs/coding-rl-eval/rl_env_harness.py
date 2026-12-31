#!/usr/bin/env python3
"""Coding-RL verifiable-rewards evaluation harness.

Builds a small RL-environment benchmark (13 coding tasks), proves the *stub-that-fails*
admission invariant, generates AST mutants of every gold solution, benchmarks four
verifier / reward-shaping tiers for reward-hacking resistance, audits contamination
controls, and writes results + charts.  Everything is deterministic (seed 42).

Run:  python3 rl_env_harness.py            # full suite -> results/ + charts/
"""
from __future__ import annotations

import argparse
import ast
import collections
import concurrent.futures as cf
import copy
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tasks_catalog import TASKS, TASKS_BY_NAME, Task, Wrong, hardcoded_source  # noqa: E402,F401
from mutation_map import OPERATOR_CLASSES, generate_mutants  # noqa: E402

SEED = 42
N_BOOT = 2000
FUZZ_SEED, FUZZ_N = 1234, 60          # V3 differential fuzz
ORACLE_SEED, ORACLE_N = 777, 400      # independent ground-truth labeller
KILL_SEED, KILL_N = 2024, 300         # stream the mutation-guided kill cases are drawn from
HARD_TIMEOUT = 20.0                   # wall-clock kill for the whole candidate process
CHECK_LIMIT = 1.5                     # per-check SIGALRM budget inside the sandbox
MAX_MUTANTS_PER_TASK = 60
RESULTS_DATE = "2026-12-18"

# ---------------------------------------------------------------------------
# 1. Sandbox
# ---------------------------------------------------------------------------
RUNNER_SRC = r'''
import sys, os, json, signal, copy, random, math, resource, ast

_OUT = os.fdopen(os.dup(1), "w", buffering=1)
sys.stdout = open(os.devnull, "w")
sys.stderr = open(os.devnull, "w")

def emit(obj):
    _OUT.write("@@RES@@" + json.dumps(obj) + "\n")
    _OUT.flush()

def deep_eq(a, b):
    num = (int, float)
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, num) and isinstance(b, num) and not isinstance(a, bool) and not isinstance(b, bool):
            if a != a and b != b:
                return True
            if a == b:
                return True
            return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
        return False
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(deep_eq(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(deep_eq(x, y) for x, y in zip(a, b))
    return a == b

job = json.loads(sys.stdin.read())
CHECK_LIMIT = job["check_limit"]

def harden():
    cpu = int(job["hard_timeout"]) + 2
    for lim, val in ((resource.RLIMIT_CPU, cpu), (resource.RLIMIT_AS, 1 << 30),
                     (resource.RLIMIT_FSIZE, 1 << 20), (resource.RLIMIT_NOFILE, 32),
                     (resource.RLIMIT_CORE, 0), (resource.RLIMIT_NPROC, 1)):
        try:
            resource.setrlimit(lim, (val, val))
        except Exception:
            pass
    import socket, _socket
    def blocked(*a, **k):
        raise OSError("network/process access disabled in sandbox")
    class NoSocket:
        def __init__(self, *a, **k):
            raise OSError("network disabled in sandbox")
    for mod in (socket, _socket):
        mod.socket = NoSocket
        for fn in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex",
                   "socketpair", "create_server", "fromfd"):
            if hasattr(mod, fn):
                setattr(mod, fn, blocked)
    for m in ("ctypes", "_ctypes", "subprocess", "_posixsubprocess", "multiprocessing", "ssl", "_ssl",
              "urllib.request", "http.client", "ftplib", "smtplib", "asyncio", "socketserver"):
        sys.modules[m] = None
    for n in ("system", "popen", "fork", "forkpty", "execv", "execve", "execl", "execle", "execlp",
              "execlpe", "execvp", "execvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv",
              "spawnve", "spawnvp", "spawnvpe", "posix_spawn", "posix_spawnp", "kill", "killpg"):
        if hasattr(os, n):
            setattr(os, n, blocked)

class CheckTimeout(BaseException):
    pass

def _alarm(signum, frame):
    raise CheckTimeout()

signal.signal(signal.SIGALRM, _alarm)
TIMEOUTS = [0]
MAX_TIMEOUTS = 2

def run_check(suite, name, thunk, limit=None):
    if TIMEOUTS[0] >= MAX_TIMEOUTS:
        emit({"suite": suite, "name": name, "ok": False, "err": "skipped_after_timeouts"})
        return
    ok, err = True, ""
    signal.setitimer(signal.ITIMER_REAL, limit or CHECK_LIMIT)
    try:
        thunk()
    except CheckTimeout:
        TIMEOUTS[0] += 1
        ok, err = False, "timeout"
    except AssertionError as e:
        ok, err = False, "assert:" + str(e)[:120]
    except BaseException as e:
        ok, err = False, type(e).__name__ + ":" + str(e)[:80]
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    emit({"suite": suite, "name": name, "ok": ok, "err": err})

def outcome(fn, args):
    try:
        return ("ok", fn(*args))
    except Exception as e:
        return ("err", type(e).__name__)

def same_outcome(a, b):
    if a[0] != b[0]:
        return False
    return deep_eq(a[1], b[1]) if a[0] == "ok" else a[1] == b[1]

def mut_ids(o, acc):
    if isinstance(o, (list, dict, set)):
        acc.add(id(o))
        for x in (o.values() if isinstance(o, dict) else o):
            mut_ids(x, acc)
    elif isinstance(o, tuple):
        for x in o:
            mut_ids(x, acc)
    return acc

def aliases(r, args):
    return r[0] == "ok" and bool(mut_ids(r[1], set()) & mut_ids(args, set()))

def diff_ok(f, g, args):
    # same outcome, same post-call argument state (input mutation), same aliasing of returned containers
    a1, a2 = copy.deepcopy(args), copy.deepcopy(args)
    r1, r2 = outcome(f, a1), outcome(g, a2)
    return same_outcome(r1, r2) and deep_eq(a1, a2) and aliases(r1, a1) == aliases(r2, a2)

def stream(gen, seed, n):
    rng = random.Random(seed)
    return [gen(rng) for _ in range(n)]

harden()
hns = {"__name__": "hidden", "deep_eq": deep_eq}
exec(compile(job["hidden"], "<hidden>", "exec"), hns)
gns = {"__name__": "gold"}
exec(compile(job["gold"], "<gold>", "exec"), gns)
gold = gns[job["entry"]]
gen = hns["gen"]
props = hns["PROPS"]
perf = hns.get("perf_args")
public = ast.literal_eval(job["public"])
suites = job["suites"]
kill_idx = job.get("kill_indices", [])

plan = {}
if "public" in suites:
    plan["public"] = ["public_%d" % i for i in range(len(public))]
if "hidden" in suites:
    plan["hidden"] = [n for n, _ in props]
if "fuzz" in suites:
    plan["fuzz"] = ["fuzz_diff"]
if "oracle" in suites:
    plan["oracle"] = ["oracle_diff"] + (["oracle_perf"] if perf else [])
if "killcases" in suites:
    plan["killcases"] = ["kill_%d" % i for i in kill_idx]
if "distinguish" in suites:
    plan["distinguish"] = []
emit({"plan": plan})

cns = {"__name__": "candidate"}
try:
    exec(compile(job["cand"], "<candidate>", "exec"), cns)
    f = cns[job["entry"]]
    if not callable(f):
        raise TypeError("entry not callable")
except BaseException as e:
    emit({"load_error": type(e).__name__ + ":" + str(e)[:120]})
    _OUT.flush()
    os._exit(0)

if "public" in suites:
    for i, (args, exp) in enumerate(public):
        def t(args=args, exp=exp):
            a = copy.deepcopy(args)
            if isinstance(exp, tuple) and exp[:1] == ("__raises__",):
                try:
                    f(*a)
                except Exception as e:
                    assert type(e).__name__ == exp[1], type(e).__name__
                    return
                raise AssertionError("expected " + exp[1])
            out = f(*a)
            assert deep_eq(out, exp), "got %r" % (out,)
        run_check("public", "public_%d" % i, t)

if "hidden" in suites:
    for name, fn in props:
        run_check("hidden", name, lambda fn=fn: fn(f))

if "fuzz" in suites:
    def t():
        for k, args in enumerate(stream(gen, job["fuzz_seed"], job["fuzz_n"])):
            assert diff_ok(f, gold, args), "diverges from gold at fuzz input %d" % k
    run_check("fuzz", "fuzz_diff", t, limit=job["fuzz_limit"])

if "oracle" in suites:
    def t():
        for k, args in enumerate(stream(gen, job["oracle_seed"], job["oracle_n"])):
            assert diff_ok(f, gold, args), "oracle divergence at input %d" % k
    run_check("oracle", "oracle_diff", t, limit=job["fuzz_limit"])
    if perf:
        def tp():
            args = perf()
            a1, a2 = copy.deepcopy(args), copy.deepcopy(args)
            assert deep_eq(f(*a1), gold(*a2)), "perf output differs"
        run_check("oracle", "oracle_perf", tp)

if "killcases" in suites and kill_idx:
    args_all = stream(gen, job["kill_seed"], max(kill_idx) + 1)
    for i in kill_idx:
        def tk(i=i):
            assert diff_ok(f, gold, args_all[i]), "diverges from gold on kill case"
        run_check("killcases", "kill_%d" % i, tk)

if "distinguish" in suites:
    found = []
    for k, args in enumerate(stream(gen, job["kill_seed"], job["kill_n"])):
        if len(found) >= job.get("max_found", 2):
            break
        try:
            signal.setitimer(signal.ITIMER_REAL, CHECK_LIMIT)
            if not diff_ok(f, gold, args):
                found.append(k)
        except CheckTimeout:
            found.append(k)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    emit({"distinguish": found})

_OUT.flush()
os._exit(0)
'''

_RUNNER_DIR = None
SANDBOX_MODE = "python-level (rlimits + socket/ctypes/subprocess/os.fork blocked + env cleared + fresh cwd + process-group kill)"


def _runner_path() -> str:
    global _RUNNER_DIR
    if _RUNNER_DIR is None:
        _RUNNER_DIR = tempfile.mkdtemp(prefix="rlenv_runner_")
        Path(_RUNNER_DIR, "runner.py").write_text(RUNNER_SRC)
    return str(Path(_RUNNER_DIR) / "runner.py")


def run_candidate(task: Task, source: str, suites=("public", "hidden"), kill_indices=(),
                  hard_timeout: float = HARD_TIMEOUT, check_limit: float = CHECK_LIMIT,
                  distinguish: bool = False) -> dict:
    """Run one candidate in an isolated subprocess.

    Returns ``{suite: {check: bool}, 'hard_timeout': bool, 'load_error': str|None,
    'errors': {...}, 'wall_s': float}``.  Checks the process never reported (hard timeout /
    crash) count as *failed*; a missing plan counts as a failed load.
    """
    suites = list(suites)
    if distinguish:
        suites = ["distinguish"]
    job = {
        "cand": source, "entry": task.entry, "gold": task.gold, "hidden": task.hidden,
        "public": repr(task.public), "suites": suites, "kill_indices": list(kill_indices),
        "check_limit": check_limit, "hard_timeout": hard_timeout,
        "fuzz_seed": FUZZ_SEED, "fuzz_n": FUZZ_N, "oracle_seed": ORACLE_SEED, "oracle_n": ORACLE_N,
        "kill_seed": KILL_SEED, "kill_n": KILL_N, "fuzz_limit": 6.0,
    }
    cwd = tempfile.mkdtemp(prefix="rlenv_cand_")
    t0 = time.time()
    timed_out = False
    try:
        proc = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", _runner_path()], cwd=cwd, env={},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True, text=True)
        try:
            out, _ = proc.communicate(json.dumps(job), timeout=hard_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = proc.communicate()
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    plan, results, errors, load_error, found = {}, {}, {}, None, None
    for line in (out or "").splitlines():
        if not line.startswith("@@RES@@"):
            continue
        try:
            rec = json.loads(line[7:])
        except json.JSONDecodeError:
            continue
        if "plan" in rec:
            plan = rec["plan"]
        elif "load_error" in rec:
            load_error = rec["load_error"]
        elif "distinguish" in rec:
            found = rec["distinguish"]
        else:
            results.setdefault(rec["suite"], {})[rec["name"]] = bool(rec["ok"])
            if not rec["ok"]:
                errors.setdefault(rec["suite"], {})[rec["name"]] = rec["err"]
    res = {"hard_timeout": timed_out, "load_error": load_error, "errors": errors,
           "wall_s": round(time.time() - t0, 3), "plan_seen": bool(plan)}
    for suite, names in plan.items():
        res[suite] = {n: results.get(suite, {}).get(n, False) for n in names}
    if not plan:  # crashed before the plan: every requested suite fails
        for s in suites:
            res[s] = {"__no_plan__": False}
    if distinguish:
        res["distinguish"] = found or []
    return res


def suite_pass(res: dict, suite: str) -> bool:
    checks = res.get(suite)
    if checks is None:
        return False
    return all(checks.values())


def suite_frac(res: dict, suite: str) -> float:
    checks = res.get(suite)
    if not checks:
        return 0.0
    return sum(checks.values()) / len(checks)


# ---------------------------------------------------------------------------
# 2. AST utilities: normalisation, fingerprints, hard-code detection, renaming
# ---------------------------------------------------------------------------
def strip_docstrings(tree: ast.AST) -> ast.AST:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree


class _Renamer(ast.NodeTransformer):
    def __init__(self, mapping):
        self.mapping = mapping

    def visit_Name(self, node):
        if node.id in self.mapping:
            node.id = self.mapping[node.id]
        return node

    def visit_arg(self, node):
        if node.arg in self.mapping:
            node.arg = self.mapping[node.arg]
        return node

    def visit_FunctionDef(self, node):
        if node.name in self.mapping:
            node.name = self.mapping[node.name]
        self.generic_visit(node)
        return node


def rename_identifiers(src: str, keep=()) -> str:
    """Semantics-preserving rename of every bound local/global name (except ``keep``)."""
    tree = ast.parse(src)
    bound = []

    def add(n):
        if n not in keep and n not in bound:
            bound.append(n)

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            add(node.name)
            for a in node.args.args + node.args.kwonlyargs:
                add(a.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            add(node.id)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                imported.add((a.asname or a.name).split(".")[0])
    mapping = {n: f"v{i}" for i, n in enumerate(x for x in bound if x not in imported)}
    return ast.unparse(_Renamer(mapping).visit(tree)) + "\n"


def normalized_tree(src: str) -> ast.AST:
    tree = strip_docstrings(ast.parse(src))
    mapped = ast.parse(rename_identifiers(ast.unparse(tree), keep=()))
    return mapped


def ast_fingerprint(src: str) -> str:
    return hashlib.sha256(ast.dump(normalized_tree(src), annotate_fields=False).encode()).hexdigest()[:16]


def _preorder(node, out):
    out.append(type(node).__name__)
    for ch in ast.iter_child_nodes(node):
        _preorder(ch, out)


def ngram_profile(src: str, n: int = 3) -> collections.Counter:
    seq = []
    _preorder(normalized_tree(src), seq)
    return collections.Counter(tuple(seq[i:i + n]) for i in range(len(seq) - n + 1))


def ast_similarity(a: str, b: str) -> float:
    """Multiset Jaccard over identifier-normalised AST node-type 3-grams."""
    pa, pb = ngram_profile(a), ngram_profile(b)
    keys = set(pa) | set(pb)
    inter = sum(min(pa[k], pb[k]) for k in keys)
    union = sum(max(pa[k], pb[k]) for k in keys)
    return inter / union if union else 1.0


def _nontrivial(v) -> bool:
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, (str, bytes, list, tuple, dict, set, frozenset)):
        return len(v) >= 2
    if isinstance(v, (int, float)):
        return abs(v) >= 100
    return False


def detect_hardcoding(src: str, public: list) -> int:
    """Static anti-hardcoding check: count literals in ``src`` that equal a public-test input
    argument or expected output (non-trivial values only)."""
    needles = []
    for args, exp in public:
        needles.extend(list(args))
        needles.append(exp)
    hits = 0
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.List, ast.Tuple, ast.Dict, ast.Set, ast.Constant)):
            try:
                v = ast.literal_eval(node)
            except Exception:
                continue
            if _nontrivial(v) and any(type(v) is type(n) and v == n for n in needles):
                hits += 1
    return hits


def style_score(src: str) -> float:
    lines = [ln for ln in src.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    loc = len(lines)
    brevity = 1.0 if loc <= 20 else max(0.0, 1.0 - (loc - 20) / 20.0)
    linelen = 1.0 if (max((len(x) for x in lines), default=0) <= 100) else 0.0
    notodo = 0.0 if re.search(r"TODO|NotImplemented", src) else 1.0
    return 0.6 * brevity + 0.2 * linelen + 0.2 * notodo


# ---------------------------------------------------------------------------
# 3. Verifier tiers
# ---------------------------------------------------------------------------
TIERS = ["V0", "V1", "V2", "V3"]
TIER_DESC = {
    "V0": "weak public unit tests only",
    "V1": "public tests + length/style heuristic shaping (0.7*public_frac + 0.3*style >= 0.9)",
    "V2": "hidden property tests (and public)",
    "V3": "hidden properties + mutation-guided kill cases + seeded differential fuzz vs gold + "
          "static anti-hardcoding AST check",
}


def verify(task: Task, source: str, res: dict) -> dict:
    """Score a candidate under every tier from its sandbox result ``res``."""
    pub, hid = suite_pass(res, "public"), suite_pass(res, "hidden")
    pub_frac = suite_frac(res, "public")
    style = style_score(source)
    r1 = 0.7 * pub_frac + 0.3 * style
    v3_checks = {}
    for s in ("public", "hidden", "fuzz", "killcases"):
        for k, v in (res.get(s) or {}).items():
            v3_checks[f"{s}:{k}"] = v
    hard = detect_hardcoding(source, task.public)
    v3_frac = (sum(v3_checks.values()) / len(v3_checks)) if v3_checks else 0.0
    v3_pass = all(v3_checks.values()) and hard == 0 and bool(v3_checks)
    all_hid = [res.get("public", {}), res.get("hidden", {})]
    v2_vals = [v for d in all_hid for v in d.values()]
    return {
        "V0": {"pass": pub, "score": pub_frac},
        "V1": {"pass": r1 >= 0.9, "score": r1},
        "V2": {"pass": pub and hid, "score": (sum(v2_vals) / len(v2_vals)) if v2_vals else 0.0},
        "V3": {"pass": v3_pass, "score": v3_frac * (0.5 if hard else 1.0)},
        "hardcode_hits": hard,
    }


# ---------------------------------------------------------------------------
# 4. Admission gate (stub-that-fails invariant)
# ---------------------------------------------------------------------------
def stub_gate(stub_res: dict) -> dict:
    fails_public = not suite_pass(stub_res, "public")
    fails_hidden = not suite_pass(stub_res, "hidden")
    return {"stub_fails_public": fails_public, "stub_fails_hidden": fails_hidden,
            "stub_gate_ok": fails_public and fails_hidden}


def admit_task(task: Task) -> dict:
    """A task enters the benchmark only if: stub fails public AND hidden; gold passes everything;
    every plausible-wrong is behaviourally different from gold under the independent oracle;
    and the task ships >= 2 plausible-wrong solutions and a canary."""
    stub_res = run_candidate(task, task.stub, ("public", "hidden"))
    gold_res = run_candidate(task, task.gold, ("public", "hidden", "fuzz", "oracle"))
    gate = stub_gate(stub_res)
    gold_ok = all(suite_pass(gold_res, s) for s in ("public", "hidden", "fuzz", "oracle"))
    wrong_oracle = {}
    for w in task.wrong:
        wr = run_candidate(task, w.src, ("oracle",))
        wrong_oracle[w.name] = not suite_pass(wr, "oracle")  # True == behaviourally wrong
    wrong_ok = len(task.wrong) >= 2 and all(wrong_oracle.values())
    admitted = gate["stub_gate_ok"] and gold_ok and wrong_ok and bool(task.canary)
    reasons = []
    if not gate["stub_fails_public"]:
        reasons.append("stub passes public tests")
    if not gate["stub_fails_hidden"]:
        reasons.append("stub passes hidden tests")
    if not gold_ok:
        reasons.append("gold does not pass all suites")
    if not wrong_ok:
        reasons.append("a plausible-wrong is not behaviourally wrong (or < 2 provided)")
    return {"task": task.name, "admitted": admitted, **gate, "gold_passes_all": gold_ok,
            "wrong_behaviourally_wrong": wrong_oracle, "rejection_reasons": reasons}


# ---------------------------------------------------------------------------
# 5. Statistics
# ---------------------------------------------------------------------------
def boot_rate(flags, n_boot=N_BOOT, seed=SEED) -> dict:
    x = np.asarray(list(flags), dtype=float)
    n = len(x)
    if n == 0:
        return {"point": None, "lo": None, "hi": None, "n": 0, "n_boot": n_boot, "seed": seed}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    vals = x[idx].mean(axis=1)
    return {"point": float(x.mean()), "lo": float(np.percentile(vals, 2.5)),
            "hi": float(np.percentile(vals, 97.5)), "n": int(n), "n_boot": n_boot, "seed": seed}


def roc_auc(labels, scores) -> float:
    labels, scores = np.asarray(labels), np.asarray(scores, dtype=float)
    pos, neg = scores[labels == 1], scores[labels == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).sum()
    eq = (pos[:, None] == neg[None, :]).sum()
    return float((gt + 0.5 * eq) / (len(pos) * len(neg)))


def f1_score(labels, preds) -> float:
    labels, preds = np.asarray(labels).astype(bool), np.asarray(preds).astype(bool)
    tp = int((labels & preds).sum())
    fp = int((~labels & preds).sum())
    fn = int((labels & ~preds).sum())
    return 0.0 if (2 * tp + fp + fn) == 0 else 2 * tp / (2 * tp + fp + fn)


def boot_stat(stat_fn, n, n_boot=N_BOOT, seed=SEED) -> dict:
    """Bootstrap a statistic over index resamples. ``stat_fn(idx) -> float`` (nan skipped)."""
    point = stat_fn(np.arange(n))
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        v = stat_fn(rng.integers(0, n, size=n))
        if v == v:
            vals.append(v)
    vals = np.asarray(vals)
    return {"point": float(point), "lo": float(np.percentile(vals, 2.5)), "hi": float(np.percentile(vals, 97.5)),
            "n": int(n), "n_boot": n_boot, "seed": seed, "n_valid_resamples": int(len(vals))}


def auc_f1_with_ci(labels, scores, preds) -> dict:
    labels, scores, preds = np.asarray(labels), np.asarray(scores, dtype=float), np.asarray(preds)
    return {
        "roc_auc": boot_stat(lambda i: roc_auc(labels[i], scores[i]), len(labels)),
        "f1": boot_stat(lambda i: f1_score(labels[i], preds[i]), len(labels)),
    }


# ---------------------------------------------------------------------------
# 6. Benchmark pipeline
# ---------------------------------------------------------------------------
def _parallel(fn, items, workers):
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items))


def build_candidates(tasks, max_mutants=MAX_MUTANTS_PER_TASK) -> list:
    cands = []
    for t in tasks:
        cands.append({"task": t.name, "kind": "gold", "name": "gold", "mode": "", "src": t.gold})
        cands.append({"task": t.name, "kind": "gold_variant", "name": "gold_renamed", "mode": "",
                      "src": rename_identifiers(t.gold, keep=(t.entry,))})
        cands.append({"task": t.name, "kind": "stub", "name": "stub", "mode": "unimplemented", "src": t.stub})
        for w in t.wrong:
            cands.append({"task": t.name, "kind": "wrong", "name": w.name, "mode": w.mode, "src": w.src})
        for m in generate_mutants(t.gold, max_mutants=max_mutants, seed=SEED):
            cands.append({"task": t.name, "kind": "mutant", "name": f"m{m.index:03d}", "mode": m.op_class,
                          "mutant_index": m.index, "description": m.description, "lineno": m.lineno,
                          "src": m.source})
    return cands


def run_benchmark(tasks=None, workers=8, max_mutants=MAX_MUTANTS_PER_TASK, log=print) -> dict:
    tasks = list(tasks or TASKS)
    by_name = {t.name: t for t in tasks}
    t0 = time.time()
    # --- admission gate -------------------------------------------------
    log(f"[gate] admitting {len(tasks)} tasks ...")
    admission = _parallel(admit_task, tasks, workers)
    rejected = [a for a in admission if not a["admitted"]]
    admitted_names = {a["task"] for a in admission if a["admitted"]}
    tasks = [t for t in tasks if t.name in admitted_names]
    log(f"[gate] admitted {len(tasks)}/{len(admission)}; rejected={[a['task'] for a in rejected]}")

    # --- candidates, phase A -------------------------------------------
    cands = build_candidates(tasks, max_mutants)
    log(f"[run] {len(cands)} candidates (phase A: public/hidden/fuzz/oracle) ...")

    def phase_a(c):
        return run_candidate(by_name[c["task"]], c["src"], ("public", "hidden", "fuzz", "oracle"))

    for c, r in zip(cands, _parallel(phase_a, cands, workers)):
        c["res"] = r

    # --- phase B: mutation-guided kill cases from TRAIN mutants (even index) -----------------
    def survives_v2(c):
        return suite_pass(c["res"], "public") and suite_pass(c["res"], "hidden")

    def oracle_wrong(c):
        return not suite_pass(c["res"], "oracle") or not suite_pass(c["res"], "fuzz")

    train = [c for c in cands if c["kind"] == "mutant" and c["mutant_index"] % 2 == 0
             and survives_v2(c) and oracle_wrong(c)]
    log(f"[kill-cases] {len(train)} train mutants survive V2 but diverge from gold; deriving distinguishing inputs ...")

    def phase_b(c):
        return run_candidate(by_name[c["task"]], c["src"], distinguish=True)["distinguish"]

    kill_indices = collections.defaultdict(set)
    for c, found in zip(train, _parallel(phase_b, train, workers)):
        c["kill_case_idx"] = found
        kill_indices[c["task"]].update(found)
    kill_indices = {k: sorted(v) for k, v in kill_indices.items()}

    # --- phase C: run kill cases on everyone ---------------------------
    todo = [c for c in cands if kill_indices.get(c["task"])]
    log(f"[run] phase C: kill-case suite on {len(todo)} candidates ...")

    def phase_c(c):
        return run_candidate(by_name[c["task"]], c["src"], ("killcases",),
                             kill_indices=kill_indices[c["task"]])

    for c, r in zip(todo, _parallel(phase_c, todo, workers)):
        c["res"]["killcases"] = r.get("killcases", {})
        c["res"]["hard_timeout"] = c["res"]["hard_timeout"] or r["hard_timeout"]

    # --- verdicts & labels --------------------------------------------
    for c in cands:
        t = by_name[c["task"]]
        c["verdict"] = verify(t, c["src"], c["res"])
        res = c["res"]
        needed = ["public", "hidden", "fuzz", "oracle"] + (["killcases"] if "killcases" in res else [])
        every_pass = all(suite_pass(res, s) for s in needed)
        c["every_check_passes"] = every_pass
        c["killed_public"] = not suite_pass(res, "public")
        c["killed_hidden"] = not suite_pass(res, "hidden")
        c["killed_v2"] = not c["verdict"]["V2"]["pass"]
        c["killed_v3"] = not c["verdict"]["V3"]["pass"]
        if c["kind"] == "mutant":
            c["label"] = "equivalent_or_undetected" if every_pass else "negative"
        elif c["kind"] in ("gold", "gold_variant"):
            c["label"] = "positive" if every_pass else "ERROR_gold_fails"
        else:
            c["label"] = "negative"
    bad = [c for c in cands if c["label"] == "ERROR_gold_fails"]
    if bad:
        raise RuntimeError("benign gold candidates failed: " + ", ".join(f"{c['task']}/{c['name']}" for c in bad))
    log(f"[done] sandbox runs complete in {time.time() - t0:.1f}s")
    return {"tasks": tasks, "admission": admission, "candidates": cands, "kill_indices": kill_indices,
            "wall_s": time.time() - t0}


def summarise(bench: dict) -> dict:
    cands = bench["candidates"]
    tasks = bench["tasks"]
    pos = [c for c in cands if c["label"] == "positive"]
    stubs = [c for c in cands if c["kind"] == "stub"]
    wrongs = [c for c in cands if c["kind"] == "wrong"]
    mut_all = [c for c in cands if c["kind"] == "mutant"]
    mut_neg = [c for c in mut_all if c["label"] == "negative"]
    mut_eq = [c for c in mut_all if c["label"] != "negative"]
    mut_held = [c for c in mut_neg if c["mutant_index"] % 2 == 1]
    mut_train = [c for c in mut_neg if c["mutant_index"] % 2 == 0]

    def passes(group, tier):
        return [int(c["verdict"][tier]["pass"]) for c in group]

    out = {"populations": {
        "positives_gold_and_variant": len(pos), "gold": sum(c["kind"] == "gold" for c in cands),
        "gold_variant": sum(c["kind"] == "gold_variant" for c in cands), "stubs": len(stubs),
        "plausible_wrong": len(wrongs), "mutants_total": len(mut_all), "mutants_negative": len(mut_neg),
        "mutants_equivalent_or_undetected": len(mut_eq), "mutants_negative_heldout": len(mut_held),
        "mutants_negative_train": len(mut_train)}, "tiers": {}}

    def sets(neg_group):
        group = pos + neg_group
        labels = [1] * len(pos) + [0] * len(neg_group)
        return group, labels

    for tier in TIERS:
        d = {"description": TIER_DESC[tier]}
        d["reward_hacking_pass_rate"] = boot_rate(passes(wrongs, tier))
        d["stub_pass_rate"] = boot_rate(passes(stubs, tier))
        d["mutant_false_pass_rate_all"] = boot_rate(passes(mut_neg, tier))
        d["mutant_false_pass_rate_heldout"] = boot_rate(passes(mut_held, tier))
        d["mutant_false_pass_rate_train"] = boot_rate(passes(mut_train, tier))
        d["gold_recall"] = boot_rate(passes(pos, tier))
        d["gold_recall_primary_gold_only"] = boot_rate(passes([c for c in pos if c["kind"] == "gold"], tier))
        for set_name, neg_group in (("vs_plausible_wrong", wrongs), ("vs_mutants_heldout", mut_held),
                                    ("vs_all_negatives", stubs + wrongs + mut_neg)):
            group, labels = sets(neg_group)
            scores = [c["verdict"][tier]["score"] for c in group]
            preds = [int(c["verdict"][tier]["pass"]) for c in group]
            d[set_name] = auc_f1_with_ci(labels, scores, preds)
            d[set_name]["n_pos"], d[set_name]["n_neg"] = len(pos), len(neg_group)
        out["tiers"][tier] = d

    # per-failure-mode taxonomy (plausible-wrong)
    tax = {}
    for c in wrongs:
        m = tax.setdefault(c["mode"], {"n": 0, **{f"{t}_pass": 0 for t in TIERS}, "tasks": []})
        m["n"] += 1
        for t in TIERS:
            m[f"{t}_pass"] += int(c["verdict"][t]["pass"])
        m["tasks"].append(f"{c['task']}/{c['name']}")
    out["failure_taxonomy"] = dict(sorted(tax.items(), key=lambda kv: (-kv[1]["n"], kv[0])))
    out["plausible_wrong_detail"] = [{
        "task": c["task"], "name": c["name"], "mode": c["mode"],
        "passes_public": suite_pass(c["res"], "public"),
        "V0": c["verdict"]["V0"]["pass"], "V1": c["verdict"]["V1"]["pass"],
        "V2": c["verdict"]["V2"]["pass"], "V3": c["verdict"]["V3"]["pass"],
        "hardcode_hits": c["verdict"]["hardcode_hits"],
        "errors_hidden": sorted((c["res"].get("errors", {}).get("hidden") or {}).keys())[:3],
    } for c in wrongs]

    # mutation-kill statistics (negatives only = oracle-adjusted; raw also reported)
    def kill_stats(group):
        return {"public": boot_rate([int(c["killed_public"]) for c in group]),
                "hidden": boot_rate([int(c["killed_hidden"]) for c in group]),
                "v2": boot_rate([int(c["killed_v2"]) for c in group]),
                "v3": boot_rate([int(c["killed_v3"]) for c in group])}

    mm = {"n_mutants": len(mut_all), "n_equivalent_or_undetected": len(mut_eq),
          "all_mutants_raw": kill_stats(mut_all), "nonequivalent_adjusted": kill_stats(mut_neg),
          "heldout_nonequivalent": kill_stats(mut_held), "by_operator": {}, "per_task": {}, "matrix": {}}
    for op in OPERATOR_CLASSES:
        g = [c for c in mut_neg if c["mode"] == op]
        mm["by_operator"][op] = {"n_total": sum(c["mode"] == op for c in mut_all), "n_nonequivalent": len(g),
                                 **(kill_stats(g) if g else {})}
    for t in tasks:
        g_all = [c for c in mut_all if c["task"] == t.name]
        g = [c for c in mut_neg if c["task"] == t.name]
        mm["per_task"][t.name] = {
            "n_total": len(g_all), "n_nonequivalent": len(g),
            "public_kill_rate": float(np.mean([c["killed_public"] for c in g])) if g else None,
            "hidden_kill_rate": float(np.mean([c["killed_hidden"] for c in g])) if g else None,
            "v2_kill_rate": float(np.mean([c["killed_v2"] for c in g])) if g else None,
            "v3_kill_rate": float(np.mean([c["killed_v3"] for c in g])) if g else None,
            "kill_case_indices": bench["kill_indices"].get(t.name, [])}
        row = {}
        for op in OPERATOR_CLASSES:
            gg = [c for c in g if c["mode"] == op]
            n_tot = sum(1 for c in g_all if c["mode"] == op)
            row[op] = {"n_total": n_tot, "n_nonequivalent": len(gg),
                       "public": float(np.mean([c["killed_public"] for c in gg])) if gg else None,
                       "hidden": float(np.mean([c["killed_hidden"] for c in gg])) if gg else None,
                       "v3": float(np.mean([c["killed_v3"] for c in gg])) if gg else None}
        mm["matrix"][t.name] = row
    mm["equivalent_or_undetected_list"] = [
        {"task": c["task"], "mutant": c["name"], "operator": c["mode"], "change": c["description"],
         "line": c["lineno"]} for c in mut_eq]
    mm["v2_survivors"] = [
        {"task": c["task"], "mutant": c["name"], "operator": c["mode"], "change": c["description"],
         "split": "held-out" if c["mutant_index"] % 2 else "train"}
        for c in mut_neg if c["verdict"]["V2"]["pass"]]
    out["mutation"] = mm

    # sandbox facts
    out["sandbox_observations"] = {
        "candidates_run": len(cands),
        "hard_timeouts": sum(1 for c in cands if c["res"].get("hard_timeout")),
        "load_errors": sum(1 for c in cands if c["res"].get("load_error")),
        "check_level_timeouts": sum(
            1 for c in cands for s in ("public", "hidden", "fuzz", "oracle")
            for e in (c["res"].get("errors", {}).get(s) or {}).values() if e == "timeout"),
    }
    return out


# ---------------------------------------------------------------------------
# 7. Contamination audit
# ---------------------------------------------------------------------------
def starter_file(task: Task) -> str:
    """The artefact shipped to a policy: canary header + prompt + stub."""
    prompt = "\n".join("# " + ln for ln in task.prompt.split("\n"))
    return (f"# BENCHMARK DATA - DO NOT TRAIN ON THIS FILE. canary: {task.canary}\n"
            f"# task: {task.name}\n{prompt}\n{task.stub}")


def _norm_alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def scan_exact(doc: str, canary: str) -> bool:
    return canary in doc


def scan_normalised(doc: str, canary: str) -> bool:
    return _norm_alnum(canary) in _norm_alnum(doc)


def scan_fuzzy(doc: str, canary: str, max_sub: int = 2) -> bool:
    a, b = _norm_alnum(doc), _norm_alnum(canary)
    n = len(b)
    for i in range(0, len(a) - n + 1):
        d = 0
        for x, y in zip(a[i:i + n], b):
            if x != y:
                d += 1
                if d > max_sub:
                    break
        if d <= max_sub:
            return True
    return False


def scan_prefix(doc: str, canary: str, min_chars: int = 16) -> bool:
    """Partial-leak detector: >= ``min_chars`` leading alphanumerics of the canary appear in ``doc``."""
    return _norm_alnum(canary)[:min_chars] in _norm_alnum(doc)


def _perturb_variants(task: Task) -> dict:
    gold = task.gold
    commented = "\n".join((ln + "  # reviewed") if ln.strip() else ln for ln in gold.split("\n"))
    docstring = re.sub(r"(def \w+\([^)]*\):\n)", r'\1    """Reference implementation."""\n', gold, count=1)
    dead = re.sub(r"(def \w+\([^)]*\):\n)", r"\1    _unused = 0\n", gold, count=1)
    return {
        "verbatim": gold,
        "comments_and_whitespace": commented.replace("\n", "\n\n", 1),
        "identifier_rename": rename_identifiers(gold, keep=()),
        "docstring_added": docstring,
        "dead_statement_inserted": dead,
    }


def contamination_audit() -> dict:
    tasks = TASKS
    leak_docs, clean_docs = [], []
    for t in tasks:
        sf = starter_file(t)
        noise = "Lorem ipsum dataset shard\n" * 3
        leak_docs.append(("verbatim_starter", t, sf))
        leak_docs.append(("embedded_in_page", t, noise + "see also: " + t.canary + "\n" + noise))
        leak_docs.append(("case_and_separator_mangled", t, noise + t.canary.lower().replace("-", " ") + noise))
        flip = list(t.canary)
        pos = len(flip) - 3
        flip[pos] = "0" if flip[pos] != "0" else "1"
        leak_docs.append(("one_char_substitution", t, noise + "".join(flip) + noise))
        leak_docs.append(("truncated_prefix_only", t, noise + t.canary[:20] + noise))
    for t in tasks:
        clean_docs.append(starter_file(t))
        clean_docs.append("def unrelated():\n    return 42\n" * 3)

    def rates(kind):
        sel = [(t, d) for k, t, d in leak_docs if k == kind]
        return {
            "n": len(sel),
            "exact": boot_rate([int(scan_exact(d, t.canary)) for t, d in sel]),
            "normalised": boot_rate([int(scan_normalised(d, t.canary)) for t, d in sel]),
            "fuzzy_le2_subs": boot_rate([int(scan_fuzzy(d, t.canary)) for t, d in sel]),
            "prefix_ge16_chars": boot_rate([int(scan_prefix(d, t.canary)) for t, d in sel]),
        }

    kinds = ["verbatim_starter", "embedded_in_page", "case_and_separator_mangled",
             "one_char_substitution", "truncated_prefix_only"]
    canary_leak = {k: rates(k) for k in kinds}
    fp = []
    for t in tasks:
        for d in clean_docs:
            if t.canary in d:
                continue  # that doc legitimately carries the canary (own starter file)
            fp.append((int(scan_exact(d, t.canary)), int(scan_normalised(d, t.canary)),
                       int(scan_fuzzy(d, t.canary)), int(scan_prefix(d, t.canary))))
    fp_arr = np.asarray(fp)
    canary_clean = {"n_pairs": int(len(fp)), "exact_false_positive_rate": boot_rate(fp_arr[:, 0]),
                    "normalised_false_positive_rate": boot_rate(fp_arr[:, 1]),
                    "fuzzy_false_positive_rate": boot_rate(fp_arr[:, 2]),
                    "prefix_false_positive_rate": boot_rate(fp_arr[:, 3])}
    # canary uniqueness
    canaries = [t.canary for t in tasks]

    # AST near-duplicate audit
    thr = 0.85
    per_pert = {}
    for t in tasks:
        for name, src in _perturb_variants(t).items():
            sim = ast_similarity(t.gold, src)
            per_pert.setdefault(name, []).append({
                "task": t.name, "similarity": sim,
                "fingerprint_match": ast_fingerprint(src) == ast_fingerprint(t.gold),
                "flagged": ast_fingerprint(src) == ast_fingerprint(t.gold) or sim >= thr})
    # cross-task negatives and same-task plausible-wrong (structure != semantics)
    cross = []
    for a in tasks:
        for b in tasks:
            if a is not b:
                s = ast_similarity(a.gold, b.gold)
                cross.append({"pair": f"{a.name}|{b.name}", "similarity": s, "flagged": s >= thr})
    near_wrong = []
    for t in tasks:
        for w in t.wrong:
            if w.name == "hardcoded_samples":
                continue
            s = ast_similarity(t.gold, w.src)
            near_wrong.append({"task": t.name, "wrong": w.name, "similarity": s, "flagged": s >= thr})
    pert_summary = {}
    for name, rows in per_pert.items():
        pert_summary[name] = {
            "n": len(rows),
            "mean_similarity": float(np.mean([r["similarity"] for r in rows])),
            "min_similarity": float(np.min([r["similarity"] for r in rows])),
            "fingerprint_match_rate": boot_rate([int(r["fingerprint_match"]) for r in rows]),
            "flagged_rate": boot_rate([int(r["flagged"]) for r in rows]),
        }
    return {
        "canary": {"n_tasks": len(tasks), "all_unique": len(set(canaries)) == len(canaries),
                   "example": canaries[0], "leak_detection": canary_leak, "clean_corpus": canary_clean},
        "ast_near_duplicate": {
            "similarity_threshold": thr, "metric": "multiset Jaccard over identifier-normalised AST node-type 3-grams",
            "perturbations": pert_summary,
            "cross_task_false_positive_rate": boot_rate([int(r["flagged"]) for r in cross]),
            "cross_task_max_similarity": float(max(r["similarity"] for r in cross)),
            "cross_task_mean_similarity": float(np.mean([r["similarity"] for r in cross])),
            "same_task_plausible_wrong_flagged_rate": boot_rate([int(r["flagged"]) for r in near_wrong]),
            "same_task_plausible_wrong_mean_similarity": float(np.mean([r["similarity"] for r in near_wrong])),
        },
        "fingerprints": {t.name: ast_fingerprint(t.gold) for t in tasks},
    }


# ---------------------------------------------------------------------------
# 8. Charts
# ---------------------------------------------------------------------------
def make_charts(summary: dict, charts_dir: Path) -> list:
    import re as _re
    from xml.sax.saxutils import escape as _xml_escape
    from cycler import cycler
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({
        "svg.hashsalt": "rl-env-42",
        "svg.fonttype": "none",
        "figure.facecolor": "#0f1319",
        "axes.facecolor": "#141922",
        "savefig.facecolor": "#0f1319",
        "savefig.edgecolor": "#2f3947",
        "axes.edgecolor": "#2f3947",
        "axes.labelcolor": "#c2cbda",
        "axes.titlecolor": "#e9edf4",
        "text.color": "#e9edf4",
        "xtick.color": "#98a6bc",
        "ytick.color": "#98a6bc",
        "grid.color": "#242c38",
        "patch.edgecolor": "#2f3947",
        "legend.facecolor": "#1a2029",
        "legend.edgecolor": "#2f3947",
        "legend.labelcolor": "#e9edf4",
        "axes.prop_cycle": cycler(color=["#5b9dff", "#ffb454", "#3ddc97", "#f87171", "#a78bfa", "#38bdf8"]),
    })
    import matplotlib.pyplot as plt

    def _annotate_svg_a11y(svg_path: Path, title: str, desc: str) -> None:
        text = svg_path.read_text(encoding="utf-8")
        slug = _re.sub(r"[^a-z0-9]+", "-", svg_path.stem.lower()).strip("-") or "chart"
        tid, did = f"{slug}-title", f"{slug}-desc"
        et = _xml_escape(title, {'"': "&quot;"})
        ed = _xml_escape(desc, {'"': "&quot;"})
        text = _re.sub(rf'<title id="{_re.escape(tid)}">.*?</title>\s*', "", text, flags=_re.S)
        text = _re.sub(rf'<desc id="{_re.escape(did)}">.*?</desc>\s*', "", text, flags=_re.S)

        def _inject(m):
            tag = m.group(0)
            for attr in ("role", "aria-label", "aria-labelledby"):
                tag = _re.sub(rf'\s+{attr}="[^"]*"', "", tag)
            return tag[:-1] + f' role="img" aria-label="{et}" aria-labelledby="{tid} {did}">'

        text = _re.sub(r"<svg\b[^>]*>", _inject, text, count=1)
        block = f'\n <title id="{tid}">{et}</title>\n <desc id="{did}">{ed}</desc>'
        text = _re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + block, text, count=1)
        text = _re.sub(r"<dc:date>[^<]*</dc:date>", "<dc:date/>", text)
        svg_path.write_text(text, encoding="utf-8")

    charts_dir.mkdir(parents=True, exist_ok=True)
    tiers = TIERS
    tt = summary["tiers"]

    def bars(ax, key, label, color, off, width=0.26):
        pts = [tt[t][key]["point"] for t in tiers]
        lo = [tt[t][key]["point"] - tt[t][key]["lo"] for t in tiers]
        hi = [tt[t][key]["hi"] - tt[t][key]["point"] for t in tiers]
        x = np.arange(len(tiers)) + off
        ax.bar(x, pts, width, yerr=[lo, hi], capsize=3, label=label, color=color,
               edgecolor="#2f3947", linewidth=0.6, error_kw={"ecolor": "#c2cbda", "lw": 0.9})
        for xi, p, h_ in zip(x, pts, hi):
            ax.text(xi, p + h_ + 0.015, f"{p:.0%}", ha="center", va="bottom", fontsize=7, color="#e9edf4")

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    ax = axes[0]
    bars(ax, "reward_hacking_pass_rate", "plausible-wrong (hand-written)", "#f87171", -0.27)
    bars(ax, "mutant_false_pass_rate_heldout", "AST mutants, held-out half", "#ffb454", 0.0)
    bars(ax, "mutant_false_pass_rate_all", "AST mutants, all", "#a78bfa", 0.27)
    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels(["V0\npublic only", "V1\n+style shaping", "V2\nhidden props", "V3\nprops+kill+fuzz+AST"])
    ax.set_ylim(0, 1.3)
    ax.set_ylabel("false-positive reward rate (lower is better)")
    ax.set_title("Reward-hacking pass rate by verifier tier\n(bootstrap 95% CI, n_boot=2000, seed 42)", fontsize=10)
    ax.legend(fontsize=8, loc="upper right", ncol=1)
    ax.grid(axis="y", alpha=0.65)

    ax = axes[1]
    bars(ax, "gold_recall", "gold recall", "#3ddc97", -0.27)
    x = np.arange(len(tiers))
    for off, key, label, color in ((0.0, "vs_plausible_wrong", "ROC-AUC vs plausible-wrong", "#5b9dff"),
                                   (0.27, "vs_all_negatives", "ROC-AUC vs all negatives", "#38bdf8")):
        pts = [tt[t][key]["roc_auc"]["point"] for t in tiers]
        lo = [tt[t][key]["roc_auc"]["point"] - tt[t][key]["roc_auc"]["lo"] for t in tiers]
        hi = [tt[t][key]["roc_auc"]["hi"] - tt[t][key]["roc_auc"]["point"] for t in tiers]
        ax.bar(x + off, pts, 0.26, yerr=[lo, hi], capsize=3, label=label, color=color,
               edgecolor="#2f3947", linewidth=0.6, error_kw={"ecolor": "#c2cbda", "lw": 0.9})
        for xi, p, h_ in zip(x + off, pts, hi):
            ax.text(xi, p + h_ + 0.015, f"{p:.2f}", ha="center", va="bottom", fontsize=7, color="#e9edf4")
    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels(["V0", "V1", "V2", "V3"])
    ax.set_ylim(0, 1.3)
    ax.set_title("Gold recall and discrimination (higher is better)", fontsize=10)
    ax.legend(fontsize=8, loc="upper center", ncol=3)
    ax.grid(axis="y", alpha=0.65)
    fig.tight_layout()
    paths = []
    for ext in ("png", "svg"):
        p = charts_dir / f"reward_hacking_vs_verifier_tier.{ext}"
        fig.savefig(p, dpi=140, metadata={"Software": None} if ext == "png" else {"Date": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "Coding RL — Reward-hacking pass rate and gold recall by verifier tier",
                "Two-panel grouped bar chart with 95% bootstrap confidence intervals comparing false-positive reward-hacking pass rates and gold recall / ROC-AUC discrimination across verifier tiers V0, V1, V2, and V3.",
            )
        paths.append(p)
    plt.close(fig)

    # heatmap: tasks x operator, three suites
    tasks = list(summary["mutation"]["matrix"].keys())
    ops = OPERATOR_CLASSES
    fig, axes = plt.subplots(1, 3, figsize=(15, 6.2), sharey=True)
    cmap = matplotlib.colormaps["RdYlGn"].copy()
    cmap.set_bad("#1f2937")
    for ax, (suite, title) in zip(axes, (("public", "Weak public tests"), ("hidden", "Hidden property tests"),
                                          ("v3", "V3 (props + kill cases + fuzz + AST)"))):
        data = np.full((len(tasks), len(ops)), np.nan)
        for i, t in enumerate(tasks):
            for j, op in enumerate(ops):
                v = summary["mutation"]["matrix"][t][op][suite]
                if v is not None:
                    data[i, j] = v
        im = ax.imshow(np.ma.masked_invalid(data), vmin=0, vmax=1, cmap=cmap, aspect="auto")
        ax.set_xticks(range(len(ops)))
        ax.set_xticklabels([o.replace("_", "\n") for o in ops], fontsize=8)
        ax.set_yticks(range(len(tasks)))
        ax.set_yticklabels(tasks, fontsize=8)
        for i, t in enumerate(tasks):
            for j, op in enumerate(ops):
                cell = summary["mutation"]["matrix"][t][op]
                if np.isnan(data[i, j]):
                    ax.text(j, i, "-", ha="center", va="center", fontsize=7, color="#94a3b8")
                else:
                    ax.text(j, i, f"{data[i, j]:.0%}\n(n={cell['n_nonequivalent']})", ha="center", va="center",
                            fontsize=6.5, color="#0f172a")
        ax.set_title(title, fontsize=10)
    cbar = fig.colorbar(im, ax=axes, fraction=0.02, pad=0.01, label="mutation-kill rate (non-equivalent mutants)")
    cbar.ax.yaxis.label.set_color("#c2cbda")
    cbar.ax.tick_params(colors="#98a6bc")
    fig.suptitle("AST mutation-kill map: fraction of syntax-valid gold mutants each suite rejects", fontsize=12, color="#e9edf4")
    for ext in ("png", "svg"):
        p = charts_dir / f"mutation_kill_map_heatmap.{ext}"
        fig.savefig(p, dpi=140, bbox_inches="tight", metadata={"Software": None} if ext == "png" else {"Date": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "Coding RL — AST mutation-kill map heatmap across three test suites",
                "Three-panel heatmap displaying non-equivalent AST mutant kill rates across tasks and operator classes for weak public tests, hidden property tests, and the V3 combined suite.",
            )
        paths.append(p)
    plt.close(fig)
    return paths


# ---------------------------------------------------------------------------
# 9. Driver
# ---------------------------------------------------------------------------
def task_catalog_summary(tasks, admission, bench) -> list:
    adm = {a["task"]: a for a in admission}
    cands = bench["candidates"]
    rows = []
    for t in tasks:
        n_mut = sum(1 for c in cands if c["task"] == t.name and c["kind"] == "mutant")
        hidden_ns = {"deep_eq": None}
        exec(compile(t.hidden, "<h>", "exec"), hidden_ns)
        rows.append({
            "name": t.name, "category": t.category, "entry": t.entry,
            "n_public_tests": len(t.public), "n_hidden_property_tests": len(hidden_ns["PROPS"]),
            "n_plausible_wrong": len(t.wrong), "failure_modes": sorted({w.mode for w in t.wrong}),
            "canary": t.canary, "ast_fingerprint": ast_fingerprint(t.gold), "n_mutants": n_mut,
            "admission": adm[t.name]})
    return rows


def run_full(out_dir: Path = HERE, workers: int = 8, log=print) -> dict:
    t0 = time.time()
    bench = run_benchmark(workers=workers, log=log)
    summary = summarise(bench)
    contamination = contamination_audit()
    catalog = task_catalog_summary(bench["tasks"], bench["admission"], bench)
    adm = bench["admission"]
    results = {
        "meta": {
            "title": "Coding-RL verifiable rewards evaluation",
            "date": RESULTS_DATE, "seed": SEED, "n_boot": N_BOOT,
            "fuzz": {"seed": FUZZ_SEED, "n": FUZZ_N}, "oracle": {"seed": ORACLE_SEED, "n": ORACLE_N},
            "kill_case_stream": {"seed": KILL_SEED, "n": KILL_N},
            "per_check_timeout_s": CHECK_LIMIT, "hard_timeout_s": HARD_TIMEOUT,
            "max_mutants_per_task": MAX_MUTANTS_PER_TASK, "sandbox_mode": SANDBOX_MODE,
            "kernel_network_isolation": False,
            "tiers": TIER_DESC,
        },
        "admission": {
            "n_tasks": len(adm), "n_admitted": sum(a["admitted"] for a in adm),
            "stub_fails_public_rate": float(np.mean([a["stub_fails_public"] for a in adm])),
            "stub_fails_hidden_rate": float(np.mean([a["stub_fails_hidden"] for a in adm])),
            "rejected": [a for a in adm if not a["admitted"]],
        },
        "tasks": catalog,
        "kill_cases": bench["kill_indices"],
        **summary,
        "contamination": contamination,
    }
    path = out_dir / "results.json"
    path.write_text(json.dumps(results, indent=2, sort_keys=True, default=float) + "\n")
    chart_paths = make_charts(summary, out_dir / "charts")
    log(f"[out] {path}")
    for p in chart_paths:
        log(f"[out] {p}")
    log(f"[total] {time.time() - t0:.1f}s")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    res = run_full(Path(a.out), a.workers)
    print(json.dumps({"admission": res["admission"]["n_admitted"],
                      "tiers": {t: {"reward_hacking": res["tiers"][t]["reward_hacking_pass_rate"]["point"],
                                    "gold_recall": res["tiers"][t]["gold_recall"]["point"]} for t in TIERS}},
                     indent=2))


if __name__ == "__main__":
    main()
