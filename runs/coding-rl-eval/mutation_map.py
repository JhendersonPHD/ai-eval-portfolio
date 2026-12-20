"""AST mutation engine for gold solutions.

Generates *real, syntax-valid* mutants (``compile()``-checked) with five operator classes:

* ``compare_flip``    Compare operator replaced (``<`` -> ``<=``/``>=``, ``==`` <-> ``!=``, ``in`` <-> ``not in`` ...)
* ``binop_swap``      arithmetic operator swapped (``+`` <-> ``-``, ``*`` -> ``//``, ``//`` -> ``*``, ...), also ``+=``
* ``boolop_invert``   ``and`` <-> ``or``
* ``const_boundary``  int/float constant perturbed by +1 / -1 (boundary perturbation)
* ``unaryop_drop``    ``not x`` / ``-x`` / ``~x`` replaced by ``x``

Generation is fully deterministic (BFS node order, stable alternatives, seeded sub-sampling).
Kill-rate statistics are computed from per-suite check outcomes produced by the sandbox.
"""
from __future__ import annotations

import ast
import copy
import random
from dataclasses import dataclass

OPERATOR_CLASSES = ["compare_flip", "binop_swap", "boolop_invert", "const_boundary", "unaryop_drop"]

_CMP_ALTS = {
    ast.Lt: [ast.LtE, ast.GtE],
    ast.LtE: [ast.Lt, ast.Gt],
    ast.Gt: [ast.GtE, ast.LtE],
    ast.GtE: [ast.Gt, ast.Lt],
    ast.Eq: [ast.NotEq],
    ast.NotEq: [ast.Eq],
    ast.Is: [ast.IsNot],
    ast.IsNot: [ast.Is],
    ast.In: [ast.NotIn],
    ast.NotIn: [ast.In],
}
_BIN_ALTS = {
    ast.Add: [ast.Sub],
    ast.Sub: [ast.Add],
    ast.Mult: [ast.FloorDiv],
    ast.FloorDiv: [ast.Mult],
    ast.Div: [ast.Mult],
    ast.Mod: [ast.Mult],
    ast.Pow: [ast.Mult],
}
_BOOL_ALTS = {ast.And: ast.Or, ast.Or: ast.And}


@dataclass(frozen=True)
class Mutant:
    index: int
    op_class: str
    lineno: int
    description: str
    source: str


def _nodes(tree):
    return list(ast.walk(tree))


def _sites(tree):
    """Yield (node_index, op_class, variant_id, description) in deterministic order."""
    out = []
    for idx, node in enumerate(_nodes(tree)):
        if isinstance(node, ast.Compare):
            for oi, op in enumerate(node.ops):
                for vi, alt in enumerate(_CMP_ALTS.get(type(op), [])):
                    out.append((idx, "compare_flip", (oi, vi), f"{type(op).__name__}->{alt.__name__}"))
        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            for vi, alt in enumerate(_BIN_ALTS.get(type(node.op), [])):
                out.append((idx, "binop_swap", (0, vi), f"{type(node.op).__name__}->{alt.__name__}"))
        elif isinstance(node, ast.BoolOp):
            out.append((idx, "boolop_invert", (0, 0),
                        f"{type(node.op).__name__}->{_BOOL_ALTS[type(node.op)].__name__}"))
        elif isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            out.append((idx, "const_boundary", (0, 0), f"{v!r}->{v + 1!r}"))
            out.append((idx, "const_boundary", (0, 1), f"{v!r}->{v - 1!r}"))
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, (ast.Not, ast.USub, ast.Invert, ast.UAdd)):
                out.append((idx, "unaryop_drop", (0, 0), f"drop {type(node.op).__name__}"))
    return out


class _Replace(ast.NodeTransformer):
    def __init__(self, target, op_class, variant):
        self.target = target
        self.op_class = op_class
        self.variant = variant

    def visit(self, node):
        if node is self.target:
            return self._mutate(node)
        return self.generic_visit(node)

    def _mutate(self, node):
        oi, vi = self.variant
        if self.op_class == "compare_flip":
            alt = _CMP_ALTS[type(node.ops[oi])][vi]
            node.ops[oi] = alt()
        elif self.op_class == "binop_swap":
            alt = _BIN_ALTS[type(node.op)][vi]
            node.op = alt()
        elif self.op_class == "boolop_invert":
            node.op = _BOOL_ALTS[type(node.op)]()
        elif self.op_class == "const_boundary":
            node.value = node.value + (1 if vi == 0 else -1)
        elif self.op_class == "unaryop_drop":
            return self.generic_visit(node.operand)
        return self.generic_visit(node) if self.op_class != "unaryop_drop" else node


def _apply(tree, node_index, op_class, variant):
    t = copy.deepcopy(tree)
    target = _nodes(t)[node_index]
    new = _Replace(target, op_class, variant).visit(t)
    return ast.fix_missing_locations(new)


def generate_mutants(source: str, max_mutants: int | None = None, seed: int = 42) -> list:
    """All syntax-valid, behaviour-textually-distinct mutants of ``source``.

    If ``max_mutants`` is given the population is subsampled *stratified by operator class*
    with a seeded RNG, then re-sorted into deterministic site order.
    """
    tree = ast.parse(source)
    base = ast.unparse(tree)
    mutants, seen = [], {base}
    for idx, op_class, variant, desc in _sites(tree):
        node = _nodes(tree)[idx]
        try:
            mt = _apply(tree, idx, op_class, variant)
            text = ast.unparse(mt)
            compile(text, "<mutant>", "exec")  # syntax-validity gate
        except Exception:
            continue
        if text in seen:
            continue
        seen.add(text)
        mutants.append(Mutant(len(mutants), op_class, getattr(node, "lineno", 0), desc, text + "\n"))
    if max_mutants is not None and len(mutants) > max_mutants:
        rng = random.Random(seed)
        by_class = {}
        for m in mutants:
            by_class.setdefault(m.op_class, []).append(m)
        for lst in by_class.values():
            rng.shuffle(lst)
        picked = []
        while len(picked) < max_mutants and any(by_class.values()):
            for k in sorted(by_class):
                if by_class[k] and len(picked) < max_mutants:
                    picked.append(by_class[k].pop())
        picked.sort(key=lambda m: m.index)
        mutants = [Mutant(i, m.op_class, m.lineno, m.description, m.source) for i, m in enumerate(picked)]
    return mutants


def kill_rate(killed_flags) -> float:
    killed_flags = list(killed_flags)
    return sum(killed_flags) / len(killed_flags) if killed_flags else float("nan")


def build_kill_matrix(records: list) -> dict:
    """Aggregate per-mutant kill outcomes into task x operator x suite kill rates.

    ``records``: dicts with keys task, op_class, killed_public, killed_hidden, killed_v3,
    equivalent (oracle-survivor).  Returns nested dict ``matrix[task][op_class]``.
    """
    matrix = {}
    for r in records:
        cell = matrix.setdefault(r["task"], {}).setdefault(
            r["op_class"], {"n": 0, "public": 0, "hidden": 0, "v3": 0, "equivalent": 0})
        cell["n"] += 1
        cell["public"] += int(r["killed_public"])
        cell["hidden"] += int(r["killed_hidden"])
        cell["v3"] += int(r["killed_v3"])
        cell["equivalent"] += int(r["equivalent"])
    for t in matrix.values():
        for cell in t.values():
            n = cell["n"]
            cell["public_rate"] = cell["public"] / n
            cell["hidden_rate"] = cell["hidden"] / n
            cell["v3_rate"] = cell["v3"] / n
            nonequiv = n - cell["equivalent"]
            cell["nonequivalent"] = nonequiv
    return matrix
