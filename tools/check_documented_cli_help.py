#!/usr/bin/env python3
"""Documented CLI --help checker (Wave 609). Stdlib only.

Scans site/**/*.html for `python3 <script> --help` and
`python3 run_all_benchmarks.py --<flag>`; verifies the script exists,
exits 0 on --help, and the documented flag appears in its help text.
CLI: python3 tools/check_documented_cli_help.py [site_dir] (rc 0 = clean)
"""
import re, subprocess, sys
from pathlib import Path

HELP_RE = re.compile(r"python3\s+(tools/[A-Za-z0-9_./-]+\.py)\s+--help")
FLAG_RE = re.compile(r"python3\s+run_all_benchmarks\.py\s+--([a-z-]+)")

def _help_text(root, script, cache):
    if script not in cache:
        p = Path(root) / script
        if not p.is_file():
            cache[script] = (None, "missing file")
        else:
            try:
                r = subprocess.run([sys.executable, str(p), "--help"],
                                   capture_output=True, text=True, timeout=15)
            except subprocess.TimeoutExpired:
                cache[script] = (None, "timeout 15s")
            else:
                cache[script] = ((r.stdout + r.stderr) if r.returncode == 0 else None,
                                 f"rc={r.returncode}" if r.returncode else "")
    return cache[script]

def audit(root):
    root = Path(root)
    cache, issues, seen = {}, [], set()
    for page in sorted((root / "site").rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="ignore")
        for script in HELP_RE.findall(text):
            if (script, page.name) in seen: continue
            seen.add((script, page.name))
            out, err = _help_text(root, script, cache)
            if out is None: issues.append(f"{page.name}: {script} --help {err}")
        for flag in FLAG_RE.findall(text):
            out, err = _help_text(root, "run_all_benchmarks.py", cache)
            if out is None: issues.append(f"{page.name}: run_all_benchmarks.py --help {err}")
            elif f"--{flag}" not in out: issues.append(f"{page.name}: --{flag} not in run_all_benchmarks --help")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent
    issues = audit(root)
    for i in issues: print("DRIFT", i)
    print(f"{len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
