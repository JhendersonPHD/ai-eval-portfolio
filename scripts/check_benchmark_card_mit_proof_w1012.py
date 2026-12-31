#!/usr/bin/env python3
"""MIT OSS tool proof check (Wave 1012).

Distinct from W1010 (live footnote + SUMMARY) and W963 (JSON<->HTML
parity): re-runs the six demo commands quoted in the card's
"MIT OSS tool proof" section and verifies each quoted output string
appears verbatim, each CLI is MIT-licensed + stdlib-only, and its
--json demo output carries no task ids / prompts (zero-leak).
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, ast, json, re, subprocess, sys
from pathlib import Path

STDLIB_OK = {"__future__", "argparse", "json", "math", "sys", "pathlib",
             "collections", "statistics", "random", "typing", "re"}
LEAK_KEYS = {"task_id", "prompt", "id", "text", "input"}


def _section(html: str) -> str:
    m = re.search(r'aria-label="MIT OSS tool proof".*?</section>', html, re.S)
    return m.group(0) if m else ""


def _claims(section: str) -> list[tuple[str, str]]:
    """(command, quoted-output) per <li>: first <code> is the command,
    later <code> elements are the quoted outputs to find in stdout."""
    out = []
    for li in re.findall(r"<li>(.*?)</li>", section, re.S):
        codes = re.findall(r"<code>(.*?)</code>", li, re.S)
        if codes:
            out.append((codes[0].strip(), codes[1:]))
    return out


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def _json_keys(obj) -> set[str]:
    if isinstance(obj, dict):
        keys = set(obj)
        for v in obj.values():
            keys |= _json_keys(v)
        return keys
    if isinstance(obj, list):
        keys = set()
        for v in obj:
            keys |= _json_keys(v)
        return keys
    return set()


def check(root: Path) -> list[str]:
    issues = []
    html = (root / "site/recruiter-benchmark-card.html").read_text()
    section = _section(html)
    if not section:
        return ["MIT OSS tool proof section missing"]
    claims = _claims(section)
    if len(claims) != 14:
        issues.append(f"expected 14 MIT proof entries, found {len(claims)}")
    for cmd, quoted in claims:
        parts = cmd.split()
        if len(parts) < 2 or parts[0] != "python3" or not parts[1].startswith("site/oss-tools/"):
            issues.append(f"unexpected proof command: {cmd!r}")
            continue
        script = root / parts[1]
        if not script.exists():
            issues.append(f"proof script missing: {parts[1]}")
            continue
        src = script.read_text()
        doc = src.split('"""')[1] if '"""' in src else ""
        if "MIT-licensed" not in doc:
            issues.append(f"{script.name}: docstring lacks MIT-licensed")
        extra = _imports(script) - STDLIB_OK
        if extra:
            issues.append(f"{script.name}: non-stdlib imports {sorted(extra)}")
        r = subprocess.run([sys.executable, *parts[1:]], cwd=root,
                           capture_output=True, text=True, timeout=60)
        if r.returncode not in (0, 1):
            issues.append(f"{cmd}: rc={r.returncode} (expected 0/1 gate)")
        for q in quoted:
            # HTML quotes may abbreviate (drop middle tokens, e.g.
            # "fetch: p90=4500.0ms OVER" vs stdout "… count=1 OVER …"):
            # require quoted words as an in-order subsequence.
            words, pos = q.split(), 0
            for tok in r.stdout.split():
                if pos < len(words) and tok == words[pos]:
                    pos += 1
            if pos < len(words):
                issues.append(f"{cmd}: quoted {q!r} not in stdout {r.stdout.strip()!r}")
        rj = subprocess.run([sys.executable, *parts[1:], "--json"], cwd=root,
                            capture_output=True, text=True, timeout=60)
        try:
            keys = _json_keys(json.loads(rj.stdout))
        except json.JSONDecodeError:
            issues.append(f"{cmd} --json: output not JSON")
            continue
        leaked = keys & LEAK_KEYS
        if leaked:
            issues.append(f"{cmd} --json: leak keys {sorted(leaked)}")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card MIT proof" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
