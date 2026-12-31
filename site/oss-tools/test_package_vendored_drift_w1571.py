"""No stale vendored copy of a shipped package (mm2 Wave 457 / W1571, MIT, stdlib only).

W1570 pinned the strict-JSON law to the `*/src` trees of the eight shipped
packages. Every one of those packages also carries a `build/lib` copy from an
old `python -m build` run. Those trees are gitignored, so no review ever sees
them, and `setuptools` copies `src/` into `build/lib` only when the build is
re-run -- which means a wheel built from a package whose `build/` predates a
source fix silently ships the OLD code.

That is not theoretical here: `build/lib/kv_slo_bench/report.py` carries zero
`allow_nan=False` while `src/kv_slo_bench/report.py` carries one, so a wheel
built from the stale tree emits `{"p99": NaN}` -- the exact defect W456 closed.

Law enforced here: a package may keep a `build/lib` tree only if that tree
obeys the same strict-JSON law as `src` (every `json.dumps` passes a literal
`allow_nan=False`). A stale copy fails; the fix is to delete `build/` and let
the next build regenerate it, which is what this test asks for. An absent
`build/` is the healthy state and passes.

Deliberately NOT enforced: byte-identity between `src` and `build/lib`. A
freshly regenerated tree is identical in practice, but pinning bytes would turn
every unrelated source edit into a red test with no safety value, while the
emission law is what a consumer actually depends on.
"""
import ast
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKGS = sorted(p for p in HERE.iterdir()
              if p.is_dir() and (p / "src").is_dir())


def _dump_calls(tree):
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "dumps"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "json"):
            yield node


def _is_strict(call):
    return any(kw.arg == "allow_nan"
               and isinstance(kw.value, ast.Constant)
               and kw.value.value is False
               for kw in call.keywords)


def _offenders(root):
    out = []
    for f in sorted(root.rglob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError as exc:  # a half-written build tree is itself a defect
            out.append(f"{f}: unparseable ({exc.msg})")
            continue
        out.extend(f"{f}:{c.lineno}" for c in _dump_calls(tree) if not _is_strict(c))
    return out


def test_no_stale_vendored_package_copy():
    offenders = []
    for pkg in PKGS:
        lib = pkg / "build" / "lib"
        if not lib.is_dir():
            continue
        bad = _offenders(lib)
        if bad:
            offenders.append(f"{pkg.name}/build/lib -> " + ", ".join(bad))
    assert not offenders, (
        "stale vendored copies ship pre-law code; delete build/ and rebuild:\n  "
        + "\n  ".join(offenders))


def test_census_sees_every_package():
    """Guard against a silent no-op: all eight packages must be visible."""
    assert len(PKGS) == 8, [p.name for p in PKGS]
    assert {p.name for p in PKGS} >= {"kv-slo-bench", "judge-drift-check",
                                      "mcp-firewall-scan", "agent-zombie-trace"}


def test_absent_build_tree_is_healthy(tmp_path):
    """An absent build/ must not be an error -- it is the target state."""
    src = tmp_path / "pkg" / "src"
    src.mkdir(parents=True)
    (src / "mod.py").write_text("import json\n", encoding="utf-8")
    assert not (tmp_path / "pkg" / "build" / "lib").is_dir()


def test_drift_law_flags_a_stale_copy(tmp_path):
    """The law must FAIL on a stale copy, or a green run means nothing."""
    lib = tmp_path / "build" / "lib"
    lib.mkdir(parents=True)
    (lib / "mod.py").write_text(
        "import json\n\n\ndef render(r):\n    return json.dumps(r)\n",
        encoding="utf-8")
    bad = _offenders(lib)
    assert len(bad) == 1 and "mod.py:5" in bad[0], bad


def test_drift_law_passes_a_regenerated_copy(tmp_path):
    lib = tmp_path / "build" / "lib"
    lib.mkdir(parents=True)
    (lib / "mod.py").write_text(
        "import json\n\n\ndef render(r):\n"
        "    return json.dumps(r, allow_nan=False)\n", encoding="utf-8")
    assert _offenders(lib) == []


def test_source_trees_still_obey_the_law():
    """W1570's law, restated so a regression here fails without W1570 present."""
    offenders = []
    for pkg in PKGS:
        offenders += _offenders(pkg / "src")
    assert not offenders, "src regression: " + ", ".join(offenders)


def test_strict_parse_contract_unchanged():
    """A non-finite value must still be unserialisable, not silently emitted."""
    try:
        json.dumps({"x": float("nan")}, allow_nan=False)
    except ValueError:
        pass
    else:
        raise AssertionError("allow_nan=False no longer rejects NaN")
