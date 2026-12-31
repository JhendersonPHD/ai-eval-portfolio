#!/usr/bin/env python3
"""MIT-licensed. oss-tools PACKAGES --fixture determinism + LICENSE + zero-leak gate (Wave 464).

The W461 gate covers the 21 single-file CLIs in site/oss-tools/. This is its
sibling for the 8 installable packages under site/oss-tools/<name>/ : for every
package the documented one-command demo must

  1. run: `PYTHONPATH=src python3 -m <pkg>.cli --fixture` (h3-video-eval's
     equivalent is the `demo` subcommand) — from a temporary cwd, so bundled
     fixtures are proven not to depend on the caller's directory;
  2. return the pinned exit code. rc values are VERDICTS, not accidents:
     rc 2 = "CI must block" (agent-zombie-trace/cua/jepa/judge/kv/mcp demos
     showcase a blocked scan; kv-slo-bench returns 2 iff verdict != OK),
     rc 1 = warn (rag-injection-fuzz poisoned corpus), rc 0 = clean pass
     (h3-video-eval). A semantics change must trip this gate, not a reader;
  3. be byte-deterministic across two runs on stdout AND stderr AND every
     artifact file it writes (h3 writes demo.wav, filmstrip.html, 24 PPM
     frames — SHA-256 compared, not just names);
  4. write NOTHING outside its declared artifact allow-list, and keep total
     artifact bytes <= ARTIFACT_BUDGET (tiny synthetic fixtures only — a demo
     that starts shipping megabytes is a packaging bug);
  5. leak nothing: reuse W461's LEAKS patterns over stdout+stderr plus every
     text artifact (no lane names, private IPs, hostnames, /home/ paths, task ids);
  6. ship its licence honestly: LICENSE file exists, contains the MIT License
     header text, and pyproject.toml carries the OSI MIT classifier — the
     recruiter card's "MIT" claim is only true per-package, and w1028 covers
     just the single-file CLIs' shared LICENSE.

Exit 0 = all packages conform. Exit 1 = drift (one FAIL line each, no
tracebacks). Exit 2 = gate misconfiguration (missing package dir, unrunnable
module). Stdlib only, offline, no network, no clock, no RNG.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "site" / "oss-tools"
TIMEOUT = 90
ARTIFACT_BUDGET = 2_000_000  # bytes total per run — the h3 demo is ~368 KB
TEXT_SUFFIXES = (".html", ".txt", ".json", ".log", ".md", ".csv")
TEXT_CAP = 400_000  # per-file bytes scanned for leaks

# package dir -> (module, argv, pinned rc, allowed top-level artifacts)
PKGS: dict[str, tuple[str, tuple[str, ...], int, frozenset[str]]] = {
    "agent-zombie-trace":   ("agent_zombie_trace",  ("--fixture",), 2, frozenset()),
    "cua-ruler-bench":      ("cua_ruler_bench",     ("--fixture",), 2, frozenset()),
    # demo subcommand is this package's fixture mode; it renders a filmstrip.
    "h3-video-eval":        ("h3_video_eval",       ("demo",),      0,
                             frozenset({"demo.wav", "filmstrip.html", "frames"})),
    "jepa-occlusion-probe": ("jepa_occlusion_probe", ("--fixture",), 2, frozenset()),
    "judge-drift-check":    ("judge_drift_check",   ("--fixture",), 2, frozenset()),
    "kv-slo-bench":         ("kv_slo_bench",        ("--fixture",), 2, frozenset()),
    "mcp-firewall-scan":    ("mcp_firewall_scan",   ("--fixture",), 2, frozenset()),
    "rag-injection-fuzz":   ("rag_injection_fuzz",  ("--fixture",), 1, frozenset()),
}

MIT_RE = re.compile(r"MIT License", re.ASCII)
CLASSIFIER = "License :: OSI Approved :: MIT License"


def _run_pkg(name: str):
    """Run one fixture demo from a temp cwd.

    Returns (rc, stdout, stderr, files) where files maps relpath ->
    (sha256hex, size_bytes, text_prefix_for_text_files). Everything is read
    back inside the tempdir context, which vanishes on return.
    """
    mod, argv, _, _allowed = PKGS[name]
    src = SITE / name / "src"
    env = {**os.environ, "PYTHONPATH": str(src),
           "HOME": tempfile.gettempdir(), "TMPDIR": tempfile.gettempdir()}
    files: dict[str, tuple[str, int, str]] = {}
    with tempfile.TemporaryDirectory(prefix="w464_") as tmp:
        p = subprocess.run([sys.executable, "-m", mod + ".cli", *argv],
                           cwd=tmp, env=env, capture_output=True, text=True,
                           timeout=TIMEOUT)
        root = Path(tmp)
        for f in sorted(root.rglob("*")):
            if not f.is_file():
                continue
            data = f.read_bytes()
            rel = str(f.relative_to(root))
            text = (data[:TEXT_CAP].decode("utf-8", "replace")
                    if rel.endswith(TEXT_SUFFIXES) else "")
            files[rel] = (hashlib.sha256(data).hexdigest(), len(data), text)
    return p.returncode, p.stdout, p.stderr, files


def check_license(name: str) -> list[str]:
    """Per-package MIT honesty: LICENSE text + OSI classifier in pyproject."""
    root = SITE / name
    lic = root / "LICENSE"
    if not lic.is_file():
        return [f"{name}: LICENSE file missing"]
    issues = []
    if not MIT_RE.search(lic.read_text(encoding="utf-8", errors="replace")[:400]):
        issues.append(f"{name}: LICENSE lacks the MIT License header")
    py = root / "pyproject.toml"
    if not py.is_file():
        issues.append(f"{name}: pyproject.toml missing")
    elif CLASSIFIER not in py.read_text(encoding="utf-8", errors="replace"):
        issues.append(f"{name}: pyproject lacks the OSI MIT classifier")
    return issues


def main() -> int:
    sys.path.insert(0, str(HERE))
    from check_oss_tools_demo_fixture_w461 import LEAKS  # shared zero-leak law

    fails: list[str] = []
    for name in sorted(PKGS):
        if not (SITE / name / "src").is_dir():
            print(f"MISSING package {name}/src", file=sys.stderr)
            return 2
        fails += check_license(name)
        try:
            run1 = _run_pkg(name)
            run2 = _run_pkg(name)
        except (subprocess.TimeoutExpired, OSError) as exc:
            print(f"UNRUNNABLE {name}: {type(exc).__name__}", file=sys.stderr)
            return 2
        rc1, o1, e1, f1 = run1
        pinned = PKGS[name][2]
        allowed = PKGS[name][3]
        if rc1 != pinned:
            fails.append(f"{name}: fixture rc {rc1} != pinned {pinned}")
        if run1 != run2:
            fails.append(f"{name}: fixture not byte-deterministic "
                         "(stdout/stderr/artifacts differ across runs)")
        if "Traceback" in o1 + e1:
            fails.append(f"{name}: fixture leaked a traceback")
        stray = sorted(rel for rel in f1
                       if not any(rel == a or rel.startswith(a + "/")
                                  for a in allowed))
        if stray:
            fails.append(f"{name}: wrote undeclared artifacts: {stray[:4]}")
        total = sum(size for _, size, _ in f1.values())
        if total > ARTIFACT_BUDGET:
            fails.append(f"{name}: artifacts {total} B exceed budget "
                         f"{ARTIFACT_BUDGET} B")
        blob = o1 + e1 + "".join(text for _, _, text in
                                 (f1[rel] for rel in sorted(f1)))
        for pat in LEAKS:
            if pat.search(blob):
                fails.append(f"{name}: fixture output matches leak pattern "
                             f"{pat.pattern!r}")
    for f in fails:
        print("FAIL " + f)
    print(f"PKG-FIXTURE {'CLEAN' if not fails else f'{len(fails)} FINDING(S)'} "
          f"({len(PKGS)} packages)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
