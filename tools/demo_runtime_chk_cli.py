#!/usr/bin/env python3
"""Demo runtime checker: run declared portfolio demos, verify flags + schema.

Input: ``{"demos": [...]}`` or a bare list of demo entries::

    {"id": "score-badge-demo", "script": "tools/score_badge_svg_cli.py",
     "args": ["--json"], "input_via": "stdin",
     "sample_input": {"metrics": [{"label": "accuracy", "value": 94.2,
                                   "unit": "%", "source": "eval/run.json"}]},
     "expected_exit": 0,
     "expected_schema": {"type": "object", "required": ["schema", "n"],
                         "properties": {"n": {"type": "integer"}}}}

For each demo: the script must exist under --root, exit 0 on --help, and
every ``--flag`` in ``args`` must appear in that help text. The demo is
then run with the sample input (stdin via ``-`` or a temp file, using a
``{input}`` placeholder in args when present) and stdout must parse as
JSON matching ``expected_schema`` (subset: type, required, properties,
items, enum, minimum/maximum). Strict L3 only: L2/GlassThorn rejected.
Exit 0 all pass, 1 any fail, 2 bad input. Stdlib only.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "l3-portfolio/demo-runtime/v1"
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool,
          "integer": int, "number": (int, float), "null": type(None)}


class InputError(ValueError):
    pass


def _is_type(value, type_name):
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[type_name])


def validate_schema(value, schema, where="$"):
    """Return list of mismatch strings for the supported schema subset."""
    if not isinstance(schema, dict):
        raise InputError(f"{where}: schema must be an object")
    errors = []
    type_name = schema.get("type")
    if type_name is not None:
        if type_name not in _TYPES:
            raise InputError(f"{where}: unknown type {type_name!r}")
        if not _is_type(value, type_name):
            return [f"{where}: expected {type_name}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: {value!r} not in enum {schema['enum']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{where}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{where}: {value} > maximum {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: missing required key {key!r}")
        for key, subschema in schema.get("properties", {}).items():
            if key in value:
                errors.extend(validate_schema(value[key], subschema, f"{where}.{key}"))
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors.extend(validate_schema(item, schema["items"], f"{where}[{i}]"))
    return errors


def _load_demos(data):
    rows = data["demos"] if isinstance(data, dict) and isinstance(data.get("demos"), list) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("input must be a non-empty list of demos or {demos: [...]}")
    for n, demo in enumerate(rows, 1):
        if not isinstance(demo, dict):
            raise InputError(f"demo {n}: object required")
        demo_id = demo.get("id") or demo.get("name")
        if not isinstance(demo_id, str) or not demo_id.strip():
            raise InputError(f"demo {n}: non-empty id/name required")
        if not isinstance(demo.get("script"), str) or not demo["script"].endswith(".py"):
            raise InputError(f"{demo_id}: script must be a .py path")
        if not isinstance(demo.get("args", []), list) or not all(
                isinstance(a, str) for a in demo.get("args", [])):
            raise InputError(f"{demo_id}: args must be a list of strings")
        if demo.get("input_via", "stdin") not in ("stdin", "file"):
            raise InputError(f"{demo_id}: input_via must be stdin or file")
        if "sample_input" not in demo and "sample_input_file" not in demo:
            raise InputError(f"{demo_id}: sample_input or sample_input_file required")
        if not isinstance(demo.get("expected_schema"), dict) or "type" not in demo["expected_schema"]:
            raise InputError(f"{demo_id}: expected_schema object with type required")
        if re.search(r"\bL2\b|GlassThorn", demo_id + " " + demo["script"], re.IGNORECASE):
            raise InputError(f"{demo_id}: L2 reference breaks the strict L3 air-gap")
    return rows


def _run(argv, input_text, timeout):
    try:
        return subprocess.run(argv, input=input_text, capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def audit_demos(data, root=None, timeout=15):
    """Return (rows, summary); each row has id, ok, and issues."""
    demos = _load_demos(data)
    root = Path(root) if root else Path(__file__).resolve().parent.parent
    rows = []
    for demo in demos:
        demo_id = demo.get("id") or demo.get("name")
        script = root / demo["script"]
        issues = []
        help_text = ""
        if not script.is_file():
            issues.append(f"script missing: {demo['script']}")
        else:
            result = _run([sys.executable, str(script), "--help"], None, timeout)
            if result is None:
                issues.append("--help timed out")
            elif result.returncode != 0:
                issues.append(f"--help rc={result.returncode}")
            else:
                help_text = result.stdout + result.stderr
                for arg in demo.get("args", []):
                    flag = arg.split("=")[0]
                    if flag.startswith("--") and flag not in help_text:
                        issues.append(f"flag {flag} not in --help")
        if not issues:
            try:
                sample = demo["sample_input"] if "sample_input" in demo else json.loads(
                    (root / demo["sample_input_file"]).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                issues.append(f"sample input unreadable: {exc}")
                sample = None
            if sample is not None:
                args = list(demo.get("args", []))
                stdin_text = None
                if demo.get("input_via", "stdin") == "file":
                    with tempfile.TemporaryDirectory() as tmp:
                        input_path = Path(tmp) / "sample.json"
                        input_path.write_text(json.dumps(sample), encoding="utf-8")
                        args = [a.replace("{input}", str(input_path)) for a in args]
                        if "{input}" not in " ".join(demo.get("args", [])):
                            args.append(str(input_path))
                        result = _run([sys.executable, str(script), *args], None, timeout)
                        _check_run(demo, result, issues, timeout)
                else:
                    args = [a.replace("{input}", "-") for a in args]
                    if "{input}" not in " ".join(demo.get("args", [])):
                        args.append("-")
                    result = _run([sys.executable, str(script), *args],
                                  json.dumps(sample), timeout)
                    _check_run(demo, result, issues, timeout)
        rows.append({"id": demo_id, "script": demo["script"], "ok": not issues,
                     "issues": issues})
    summary = {"schema": SCHEMA, "demos": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows)}
    return rows, summary


def _check_run(demo, result, issues, timeout):
    if result is None:
        issues.append(f"run timed out after {timeout}s")
        return
    expected_exit = demo.get("expected_exit", 0)
    if result.returncode != expected_exit:
        issues.append(f"rc={result.returncode}, expected {expected_exit}")
    try:
        parsed = json.loads(result.stdout)
    except json.JSONDecodeError:
        issues.append("stdout is not JSON")
        return
    try:
        issues.extend(validate_schema(parsed, demo["expected_schema"]))
    except InputError as exc:
        issues.append(f"schema error: {exc}")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="demo metadata JSON file, or - for stdin")
    ap.add_argument("--root", help="repo root scripts resolve against "
                                   "(default: parent of tools/)")
    ap.add_argument("--timeout", type=int, default=15)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_demos(json.loads(text), root=args.root, timeout=args.timeout)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"demo_runtime_chk: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
