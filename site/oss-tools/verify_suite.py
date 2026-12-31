#!/usr/bin/env python3
"""Runnable suite-verification runner for the OSS tools packages (et6 r1319z-2).

Runs each package's bounded pytest suite, checks PEP 621 `pyproject.toml`,
MIT `LICENSE`, `README.md`, `TUTORIAL.md` and H3 promo storyboard presence,
scans L3 SFW air-gap / private-path / RFC1918 hygiene, gates hub-matrix <->
LAUNCH-READINESS.md readiness parity (W398; reuses
`scripts/check_oss_readiness_parity.py`), cross-checks deltas against a
prior SUITE-VERIFICATION-MATRIX.md, and writes a fail-closed leak-gated
Markdown matrix (`--md-out`) plus a zero-CDN `status.html` (`--html-out`).

All heavy lifting reuses `audit_oss_tools_readiness.py` (single convention):
package discovery, presence checks, bounded per-package pytest
(`PYTHONPATH=<pkg>/src`, `-q -p no:cacheprovider`, subprocess timeout), the
fail-closed leak gate, and atomic writes. This module adds only what the
auditor lacks: prior-matrix delta parsing, per-package non-public IP scan,
the suite-verification Markdown/HTML renderers, and the CLI.

Determinism protocol: with the same root, same prior matrix, and the same
`--generated-at` / `--run-label`, `--md-out` and `--html-out` are
byte-identical. Pytest durations are measured but excluded from rendering;
pytest summary lines are normalized (timing tails stripped).

Usage:
    python3 verify_suite.py [--root DIR] [--md-out FILE] [--html-out FILE]
        [--timeout SEC] [--packages a,b,c] [--run-label LABEL]
        [--generated-at ISO8601Z] [--skip-pytest] [--fail-on-hygiene]

Exit codes: 0 = all packages pytest-green (or pytest skipped), parity-clean,
and, under ``--fail-on-hygiene``, every package hygiene-clean; 1 = at least
one package failed/timed out, any readiness-parity finding (W398 gate), or
(only under ``--fail-on-hygiene``) any hygiene hit; 2 = bad arguments
(unknown package, bad root).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as html_mod
import ipaddress
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import audit_oss_tools_readiness as aotr  # noqa: E402

DEFAULT_MD_NAME = "SUITE-VERIFICATION-MATRIX.md"
DEFAULT_HTML_NAME = "status.html"
DEFAULT_TIMEOUT_S = 120
MATRIX_TITLE = "OSS Tools Suite-Verification Matrix"
_SCOPE_FALLBACK = "l3-portfolio/oss-tools"

# Header cell names the prior-matrix parser keys on (must appear verbatim in
# the rendered matrix header so this runner's own output parses back).
_PRIOR_PASSED_COL = "pytest passed"
_PRIOR_FAILED_COL = "pytest failed"

# pytest timing tail ("... in 3.21s") stripped for deterministic rendering.
_TIMING_TAIL_RE = re.compile(r"\s+in\s+\d+(?:\.\d+)?(?:ms|s|m|h)\b.*$", re.IGNORECASE)
_INT_RE = re.compile(r"\d+")

_VERDICT_CSS: Mapping[str, str] = {
    "launch_ready": "ok",
    "code_ready_docs_gap": "warn",
    "scaffold_in_progress": "muted",
    "blocked_hygiene": "bad",
}

_CSS = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 1200px;
       padding: 0 1rem; line-height: 1.45; color: #1f2328; background: #ffffff; }
h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin-top: 1.6rem; }
.table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
table { border-collapse: collapse; width: 100%; min-width: 640px; margin: 0.8rem 0; font-size: 0.85rem; }
th, td { border: 1px solid #d0d7de; padding: 0.3rem 0.5rem; text-align: left; }
th { background: #f6f8fa; }
.meta { color: #57606a; font-size: 0.85rem; }
.ok { color: #1a7f37; font-weight: 600; } .warn { color: #9a6700; font-weight: 600; }
.bad { color: #cf222e; font-weight: 600; } .muted { color: #57606a; }
ul { padding-left: 1.2rem; } li { margin: 0.15rem 0; }
footer { margin-top: 2rem; color: #57606a; font-size: 0.8rem;
         border-top: 1px solid #d0d7de; padding-top: 0.5rem; }
"""


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def discover_packages(root: Path) -> list[Path]:
    """Package dirs under `root`: real, non-hidden, non-skip, with pyproject.toml.

    Sorted by name for deterministic ordering. Same skip set as the auditor.
    """
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f"root is not a directory: {root}")
    return sorted(
        (
            p
            for p in root.iterdir()
            if p.is_dir()
            and not p.is_symlink()
            and not p.name.startswith(".")
            and p.name not in aotr._SKIP_DIRS
            and (p / "pyproject.toml").is_file()
        ),
        key=lambda p: p.name,
    )


def normalize_summary_line(line: str) -> str:
    """Strip pytest timing tails so rendered outputs are deterministic.

    ``"81 passed in 3.21s"`` -> ``"81 passed"``. Lines without a timing tail
    (including ``"pytest timed out after 120s"``) pass through unchanged.
    """
    return _TIMING_TAIL_RE.sub("", (line or "").strip()).strip()


def _split_md_row(line: str) -> list[str]:
    """Split a GFM table row on unescaped pipes, dropping the outer edges."""
    cells = re.split(r"(?<!\\)\|", line.strip())
    if cells and cells[0].strip() == "":
        cells = cells[1:]
    if cells and cells[-1].strip() == "":
        cells = cells[:-1]
    return [c.strip() for c in cells]


def parse_prior_matrix(md_text: str) -> dict[str, dict[str, int]]:
    """Extract `{package: {"passed": n, "failed": m}}` from a prior matrix.

    Header-driven: locates the table whose header cells contain both
    ``pytest passed`` and ``pytest failed`` (exact, case-insensitive), so
    column order does not matter and unrelated tables are ignored. Parses
    both the hand-written wave-582 matrix and this runner's own output.
    """
    result: dict[str, dict[str, int]] = {}
    passed_idx: int | None = None
    failed_idx: int | None = None
    for line in (md_text or "").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            passed_idx = failed_idx = None
            continue
        cells = _split_md_row(stripped)
        lowered = [c.lower() for c in cells]
        if passed_idx is None:
            if _PRIOR_PASSED_COL in lowered and _PRIOR_FAILED_COL in lowered:
                passed_idx = lowered.index(_PRIOR_PASSED_COL)
                failed_idx = lowered.index(_PRIOR_FAILED_COL)
            continue
        if passed_idx >= len(cells):
            continue  # malformed row
        if all(c and set(c) <= set("-: ") for c in cells):
            continue  # separator row
        name = cells[0].strip().strip("`").strip()
        m_passed = _INT_RE.search(cells[passed_idx])
        m_failed = _INT_RE.search(cells[failed_idx]) if failed_idx < len(cells) else None
        if not name or not m_passed:
            continue
        result[name] = {
            "passed": int(m_passed.group(0)),
            "failed": int(m_failed.group(0)) if m_failed else 0,
        }
    return result


_IPV4_ESCAPED_RE = re.compile(
    r"(?<![\d.])(\d{1,3}(?:\.|\\u002E)\d{1,3}"
    r"(?:\.|\\u002E)\d{1,3}(?:\.|\\u002E)\d{1,3})(?![\d.])"
)


def scan_non_public_ips(pkg_dir: Path) -> list[dict[str, Any]]:
    """Per-package RFC1918/CGNAT/loopback IPv4 hits (auditor has no such scan).

    Walks the same file surface as `_scan_package_hygiene` (skip dirs, text
    extensions, size cap) and reuses the auditor's numeric IP predicates so
    there are zero raw private IP literals in this source. Separators may be
    literal dots or the ``\\u002E`` JSON escape; hits report raw matched text.
    """
    hits: list[dict[str, Any]] = []
    for root, dirnames, filenames in os.walk(pkg_dir, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames if d not in aotr._SKIP_DIRS and not d.endswith(".egg-info")
        )
        root_p = Path(root)
        for fname in sorted(filenames):
            fpath = root_p / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() not in aotr._TEXT_EXTS and fname not in (
                "LICENSE",
                "Makefile",
                ".gitignore",
            ):
                continue
            try:
                if fpath.stat().st_size > aotr.MAX_SCAN_FILE_BYTES:
                    continue
                text = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = str(fpath.relative_to(pkg_dir))
            for line_no, line in enumerate(text.splitlines(), start=1):
                for match in _IPV4_ESCAPED_RE.finditer(line):
                    raw = match.group(1)
                    try:
                        ip_obj = ipaddress.ip_address(raw.replace("\\u002E", "."))
                    except ValueError:
                        continue
                    if aotr._is_non_public_ip(ip_obj):
                        hits.append({"file": rel, "line": line_no, "ip": raw})
    return hits


def package_hygiene_hit_count(rec: Mapping[str, Any]) -> int:
    """Total hygiene hits for one package record (the ``--fail-on-hygiene`` gate).

    Sums all four hygiene categories: L2/NSFW hard refs, secret tokens and
    private paths (auditor scan) plus non-public IPv4s (this module's scan).
    Zero means the package is hygiene-clean for the CI gate.
    """
    hyg = rec["hygiene"]
    return (
        len(hyg["l2_nsfw_hits"])
        + len(hyg["secret_hits"])
        + len(hyg["private_path_hits"])
        + len(rec["non_public_ip_hits"])
    )


# ---------------------------------------------------------------------------
# Model build
# ---------------------------------------------------------------------------


def build_model(
    root: Path,
    *,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    packages: str | Sequence[str] | None = None,
    run_label: str | None = None,
    generated_at: str | None = None,
    run_pytest: bool = True,
    prior: Mapping[str, Mapping[str, int]] | None = None,
    prior_source: str | None = None,
) -> dict[str, Any]:
    """Audit every package (real bounded pytest by default) + deltas + hygiene."""
    root = Path(root)
    if timeout_s <= 0:
        raise ValueError(f"timeout_s must be positive, got {timeout_s}")
    pkg_paths = discover_packages(root)
    if packages is not None:
        raw = packages.split(",") if isinstance(packages, str) else list(packages)
        wanted = [w.strip() for w in raw if w.strip()]
        by_name = {p.name: p for p in pkg_paths}
        missing = [w for w in wanted if w not in by_name]
        if missing:
            raise ValueError(f"unknown package(s): {', '.join(missing)}")
        pkg_paths = [by_name[w] for w in wanted]

    prior_map: dict[str, dict[str, int]] = {
        name: {"passed": int(v["passed"]), "failed": int(v["failed"])}
        for name, v in (prior or {}).items()
    }

    records: list[dict[str, Any]] = []
    for pkg_dir in pkg_paths:
        rec = aotr.audit_single_package(pkg_dir, run_pytest=run_pytest, timeout_s=timeout_s)
        rec["summary_line_normalized"] = normalize_summary_line(rec["pytest"]["summary_line"])
        rec["non_public_ip_hits"] = scan_non_public_ips(pkg_dir)
        pr = prior_map.get(rec["package"])
        rec["prior"] = dict(pr) if pr else None
        rec["delta_passed"] = (
            (rec["pytest"]["passed"] - pr["passed"]) if (pr and run_pytest) else None
        )
        records.append(rec)
    records.sort(key=lambda r: str(r["package"]))

    summary = {
        "package_count": len(records),
        "packages_green": sum(
            1 for r in records if r["pytest"]["executed"] and r["pytest"]["ok"]
        ),
        "total_pytest_passed": sum(int(r["pytest"]["passed"]) for r in records),
        "total_pytest_failed": sum(
            int(r["pytest"]["failed"]) + int(r["pytest"]["errors"]) for r in records
        ),
        "total_l2_nsfw_hits": sum(len(r["hygiene"]["l2_nsfw_hits"]) for r in records),
        "total_secret_hits": sum(len(r["hygiene"]["secret_hits"]) for r in records),
        "total_private_path_hits": sum(len(r["hygiene"]["private_path_hits"]) for r in records),
        "total_non_public_ip_hits": sum(len(r["non_public_ip_hits"]) for r in records),
        "pep621_ok_count": sum(1 for r in records if r["pyproject"]["pep621_ok"]),
        "mit_license_count": sum(1 for r in records if r["license"]["is_mit"]),
        "readme_count": sum(1 for r in records if r["readme"]["exists"]),
        "tutorial_count": sum(1 for r in records if r["has_tutorial"]),
        "storyboard_count": sum(1 for r in records if r["has_h3_storyboard"]),
    }

    ts_utc = generated_at or dt.datetime.now(dt.timezone.utc).replace(microsecond=0).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    return {
        "schema_version": 1,
        "generator": "verify_suite.py",
        "generated_at_utc": ts_utc,
        "run_label": run_label,
        "scope": root.name or _SCOPE_FALLBACK,
        "pytest_timeout_s": timeout_s,
        "pytest_executed": run_pytest,
        "prior_source": prior_source,
        "summary": summary,
        "packages": records,
    }


# ---------------------------------------------------------------------------
# Rendering — Markdown
# ---------------------------------------------------------------------------

_MD_HEADER_ROW = (
    "| Package | Version | Verdict | pytest passed | pytest failed | rc | Δ passed "
    "| pyproject | LICENSE | README | TUTORIAL | H3 storyboard "
    "| SFW hard | Secrets | Priv paths | Non-pub IPs |"
)
_MD_SEPARATOR = "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"


def _presence_cells(rec: Mapping[str, Any]) -> list[str]:
    pyp = rec["pyproject"]
    pyp_cell = "✓ PEP 621" if pyp["pep621_ok"] else f"✖ {', '.join(pyp['missing_fields'])}"
    lic_cell = "✓ MIT" if rec["license"]["is_mit"] else "✖ missing"
    rdm_cell = "✓" if rec["readme"]["exists"] else "✖ missing"
    tut_cell = (
        f"✓ `{aotr._md_cell(rec['tutorials'][0], max_len=40)}`"
        if rec["has_tutorial"]
        else "▲ missing"
    )
    h3_cell = (
        f"✓ `{aotr._md_cell(rec['storyboards'][0], max_len=40)}`"
        if rec["has_h3_storyboard"]
        else "▲ missing"
    )
    return [pyp_cell, lic_cell, rdm_cell, tut_cell, h3_cell]


def _matrix_row(rec: Mapping[str, Any]) -> str:
    pt = rec["pytest"]
    rc = "—" if pt["returncode"] is None else str(pt["returncode"])
    delta = rec["delta_passed"]
    delta_cell = "—" if delta is None else f"{delta:+d}"
    hyg = rec["hygiene"]
    cells = [
        str(rec["package"]),
        aotr._md_cell(rec["pyproject"].get("version") or "—", max_len=16),
        aotr._md_cell(rec["verdict_badge"], max_len=32),
        str(int(pt["passed"])),
        str(int(pt["failed"]) + int(pt["errors"])),
        rc,
        delta_cell,
        *_presence_cells(rec),
        str(len(hyg["l2_nsfw_hits"])),
        str(len(hyg["secret_hits"])),
        str(len(hyg["private_path_hits"])),
        str(len(rec["non_public_ip_hits"])),
    ]
    return "| " + " | ".join(cells) + " |"


def _totals_lines(model: Mapping[str, Any]) -> list[str]:
    s = model["summary"]
    n = s["package_count"]
    if model["pytest_executed"]:
        pytest_line = (
            f"- **Pytest totals:** `{s['total_pytest_passed']} passed` / "
            f"`{s['total_pytest_failed']} failed` · packages green "
            f"`{s['packages_green']}/{n}` · per-package timeout `{model['pytest_timeout_s']}s`"
        )
    else:
        pytest_line = (
            f"- **Pytest totals:** skipped (`--skip-pytest`) · per-package timeout "
            f"`{model['pytest_timeout_s']}s`"
        )
    presence_line = (
        f"- **Presence:** PEP 621 `{s['pep621_ok_count']}/{n}` · MIT LICENSE "
        f"`{s['mit_license_count']}/{n}` · README `{s['readme_count']}/{n}` · "
        f"TUTORIAL `{s['tutorial_count']}/{n}` · H3 storyboard `{s['storyboard_count']}/{n}`"
    )
    hygiene_line = (
        f"- **Hygiene (L3 SFW air-gap):** `{s['total_l2_nsfw_hits']}` SFW hard refs · "
        f"`{s['total_secret_hits']}` secret hits · `{s['total_private_path_hits']}` private "
        f"paths · `{s['total_non_public_ip_hits']}` non-public IPs"
    )
    return [pytest_line, presence_line, hygiene_line]


def render_matrix_markdown(model: Mapping[str, Any]) -> str:
    """Render the suite-verification matrix Markdown (fail-closed leak gate)."""
    s = model["summary"]
    label = model.get("run_label")
    lines: list[str] = [
        f"# {MATRIX_TITLE}",
        "",
        (
            f"- **Generated (UTC):** `{aotr._md_cell(model['generated_at_utc'], max_len=32)}` · "
            f"**Run label:** `{aotr._md_cell(label or '—', max_len=64)}` · "
            f"**Scope:** `{aotr._md_cell(model['scope'], max_len=64)}` · "
            f"**Packages:** {s['package_count']}"
        ),
        *_totals_lines(model),
        "",
        "## Verification Matrix",
        "",
        _MD_HEADER_ROW,
        _MD_SEPARATOR,
    ]
    lines.extend(_matrix_row(rec) for rec in model["packages"])

    lines.extend(["", "## Pytest Receipts", ""])
    cmd_hint = "`pytest -q -p no:cacheprovider tests/`"
    for rec in model["packages"]:
        pt = rec["pytest"]
        rc = "—" if pt["returncode"] is None else str(pt["returncode"])
        lines.append(
            f"- `{rec['package']}` — `{aotr._md_cell(rec['summary_line_normalized'], max_len=120)}` "
            f"(rc={rc}) · test files={len(pt['test_files'])} · cmd={cmd_hint} "
            f"(cwd=package, `PYTHONPATH=<pkg>/src`)"
        )

    lines.extend(["", "## Cross-Check vs Prior Matrix", ""])
    deltas = [r for r in model["packages"] if r["delta_passed"] is not None]
    if deltas:
        src = aotr._md_cell(model.get("prior_source") or "prior file", max_len=64)
        lines.append(f"Prior matrix parsed from `{src}` (header-driven; Δ = now − prior):")
        lines.append("")
        for rec in deltas:
            prior = rec["prior"] or {"passed": 0, "failed": 0}
            lines.append(
                f"- `{rec['package']}`: prior {prior['passed']}p → now "
                f"{rec['pytest']['passed']}p (Δ{rec['delta_passed']:+d})"
            )
    elif model.get("prior_source"):
        lines.append(
            f"- Prior file `{aotr._md_cell(model['prior_source'], max_len=64)}` present but no "
            "matching package rows — treated as first run."
        )
    else:
        lines.append("- no prior matrix at this output path — first run.")

    lines.extend(["", "## Hygiene Findings (file:line)", ""])
    any_hits = False
    for rec in model["packages"]:
        hyg = rec["hygiene"]
        for hit in hyg["l2_nsfw_hits"]:
            any_hits = True
            lines.append(
                f"- `{rec['package']}` SFW hard ref `{hit['file']}:{hit['line']}` — "
                f"`{aotr._md_cell(hit['match'], max_len=40)}`"
            )
        for hit in hyg["secret_hits"]:
            any_hits = True
            lines.append(f"- `{rec['package']}` secret hit `{hit['file']}`")
        for hit in hyg["private_path_hits"]:
            any_hits = True
            lines.append(f"- `{rec['package']}` private path `{hit['file']}`")
        for hit in rec["non_public_ip_hits"]:
            any_hits = True
            lines.append(
                f"- `{rec['package']}` non-public IP at `{hit['file']}:{hit['line']}` "
                "(raw value stays in source — leak gate keeps RFC1918 out of outputs)"
            )
    if not any_hits:
        lines.append("- none — SFW air-gap clean across all packages.")

    lines.extend(["", "## Remaining Gaps", ""])
    gap_recs = [r for r in model["packages"] if r["gaps"]]
    if gap_recs:
        for rec in gap_recs:
            lines.append(f"- [ ] `{rec['package']}`: {', '.join(rec['gaps'])}")
    else:
        lines.append("- none — all packages gap-free.")

    lines.extend(
        [
            "",
            "## Method & Determinism",
            "",
            "- Runner: `verify_suite.py` — reuses `audit_oss_tools_readiness.py` for package "
            "discovery, PEP 621 / MIT / README / TUTORIAL / H3 storyboard checks, bounded "
            "per-package `pytest` (subprocess timeout) and the fail-closed leak gate + atomic "
            "writes. Adds prior-matrix delta parsing, the per-package non-public IP scan, and "
            "the MD/HTML renderers.",
            "- Non-public IP findings cite `file:line` only; the raw value is intentionally "
            "not rendered (the fail-closed leak gate forbids raw RFC1918 literals in outputs).",
            "- Prior-matrix cross-check is header-driven: columns are located by the "
            "`pytest passed` / `pytest failed` header names, so both the hand-written wave-582 "
            "matrix and this runner's own output parse back deterministically.",
            "- Determinism protocol: same root + same prior matrix + same `--generated-at` and "
            "`--run-label` produce byte-identical `--md-out` / `--html-out`. Pytest durations "
            "are measured but excluded from rendering; summary lines are normalized.",
            "- Cite: https://docs.pytest.org/en/stable/explanation/pythonpath.html "
            "(pytest import modes / sys.path; live cite carried from wave 582).",
            "",
            "---",
            (
                f"`{aotr._md_cell(model['generated_at_utc'], max_len=32)}` | "
                f"`{aotr._md_cell(label or 'no-label', max_len=64)}` | verify_suite.py schema 1 | "
                + (
                    f"{s['packages_green']}/{s['package_count']} packages green"
                    if model["pytest_executed"]
                    else "pytest skipped"
                )
            ),
        ]
    )
    return aotr._assert_leak_free("\n".join(lines))


# ---------------------------------------------------------------------------
# Rendering — zero-CDN HTML
# ---------------------------------------------------------------------------


def _esc(value: Any) -> str:
    return html_mod.escape("" if value is None else str(value))


def _html_delta_class(delta: Any) -> str:
    if delta is None:
        return "muted"
    if delta > 0:
        return "ok"
    if delta < 0:
        return "bad"
    return "muted"


def render_status_html(model: Mapping[str, Any]) -> str:
    """Render the zero-CDN status page (inline CSS only, fail-closed leak gate)."""
    s = model["summary"]
    label = model.get("run_label")
    totals = "".join(
        f"<li>{_esc(ln.lstrip('- '))}</li>" for ln in _totals_lines(model)
    )
    head_cells = "".join(
        f"<th>{_esc(c.strip())}</th>" for c in _MD_HEADER_ROW.strip().strip("|").split("|")
    )
    rows: list[str] = []
    for rec in model["packages"]:
        pt = rec["pytest"]
        rc = "—" if pt["returncode"] is None else str(pt["returncode"])
        delta = rec["delta_passed"]
        delta_cell = "—" if delta is None else f"{delta:+d}"
        hyg = rec["hygiene"]
        tds = [
            f"<td>{_esc(rec['package'])}</td>",
            f"<td>{_esc(rec['pyproject'].get('version') or '—')}</td>",
            f"<td class=\"{_VERDICT_CSS.get(rec['verdict'], 'muted')}\">{_esc(rec['verdict_badge'])}</td>",
            f"<td>{_esc(pt['passed'])}</td>",
            f"<td>{_esc(pt['failed'] + pt['errors'])}</td>",
            f"<td>{_esc(rc)}</td>",
            f"<td class=\"{_html_delta_class(delta)}\">{_esc(delta_cell)}</td>",
        ]
        tds.extend(f"<td>{_esc(c)}</td>" for c in _presence_cells(rec))
        tds.extend(
            f"<td>{_esc(n)}</td>"
            for n in (
                len(hyg["l2_nsfw_hits"]),
                len(hyg["secret_hits"]),
                len(hyg["private_path_hits"]),
                len(rec["non_public_ip_hits"]),
            )
        )
        rows.append("<tr>" + "".join(tds) + "</tr>")

    receipts = "".join(
        f"<li><code>{_esc(rec['package'])}</code> — <code>{_esc(rec['summary_line_normalized'])}</code> "
        f"(rc={_esc('—' if rec['pytest']['returncode'] is None else rec['pytest']['returncode'])}) · "
        f"test files={_esc(len(rec['pytest']['test_files']))}</li>"
        for rec in model["packages"]
    )

    cross_items: list[str] = []
    for rec in model["packages"]:
        if rec["delta_passed"] is None:
            continue
        prior = rec["prior"] or {"passed": 0, "failed": 0}
        cross_items.append(
            f"<li><code>{_esc(rec['package'])}</code>: prior {_esc(prior['passed'])}p → now "
            f"{_esc(rec['pytest']['passed'])}p (Δ{rec['delta_passed']:+d})</li>"
        )
    if not cross_items:
        cross_items.append(
            "<li>no prior matrix rows — first run at this output path.</li>"
            if not model.get("prior_source")
            else f"<li>prior file <code>{_esc(model['prior_source'])}</code> present but no "
            "matching package rows — treated as first run.</li>"
        )
    cross_src = (
        f" (from <code>{_esc(model['prior_source'])}</code>)" if model.get("prior_source") else ""
    )

    hygiene_items: list[str] = []
    for rec in model["packages"]:
        hyg = rec["hygiene"]
        for hit in hyg["l2_nsfw_hits"]:
            hygiene_items.append(
                f"<li><code>{_esc(rec['package'])}</code> SFW hard ref "
                f"<code>{_esc(hit['file'])}:{_esc(hit['line'])}</code> — "
                f"<code>{_esc(hit['match'])}</code></li>"
            )
        for hit in rec["non_public_ip_hits"]:
            hygiene_items.append(
                f"<li><code>{_esc(rec['package'])}</code> non-public IP at "
                f"<code>{_esc(hit['file'])}:{_esc(hit['line'])}</code> "
                "(raw value stays in source — leak gate keeps RFC1918 out of outputs)</li>"
            )
    if not hygiene_items:
        hygiene_items.append("<li>none — SFW air-gap clean across all packages.</li>")

    gap_items: list[str] = []
    for rec in model["packages"]:
        if rec["gaps"]:
            gap_items.append(
                f"<li><code>{_esc(rec['package'])}</code>: {_esc(', '.join(rec['gaps']))}</li>"
            )
    if not gap_items:
        gap_items.append("<li>none — all packages gap-free.</li>")

    footer_green = (
        f"{_esc(s['packages_green'])}/{_esc(s['package_count'])} packages green"
        if model["pytest_executed"]
        else "pytest skipped"
    )
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(MATRIX_TITLE)}</title>
<style>{_CSS}</style>
</head>
<body>
<h1>{_esc(MATRIX_TITLE)}</h1>
<p class="meta">Generated (UTC): <code>{_esc(model['generated_at_utc'])}</code> · Run label:
<code>{_esc(label or '—')}</code> · Scope: <code>{_esc(model['scope'])}</code> · Packages:
{_esc(s['package_count'])}</p>
<ul class="meta">{totals}</ul>
<h2>Verification Matrix</h2>
<div class="table-wrap">
<table>
<thead><tr>{head_cells}</tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
</div>
<h2>Pytest Receipts</h2>
<ul>{receipts}</ul>
<h2>Cross-Check vs Prior Matrix{_esc(cross_src)}</h2>
<ul>{''.join(cross_items)}</ul>
<h2>Hygiene Findings</h2>
<ul>{''.join(hygiene_items)}</ul>
<h2>Remaining Gaps</h2>
<ul>{''.join(gap_items)}</ul>
<h2>Method &amp; Determinism</h2>
<p class="meta">Runner <code>verify_suite.py</code> reuses
<code>audit_oss_tools_readiness.py</code> (bounded per-package pytest, presence checks, leak
gate, atomic writes) and adds prior-matrix delta parsing, the non-public IP scan, and these
renderers. Same root + same prior matrix + same <code>--generated-at</code>/<code>--run-label</code>
→ byte-identical outputs; pytest durations are measured but excluded from rendering. IP findings cite <code>file:line</code>; raw RFC1918 values stay in source (leak gate).</p>
<footer><code>{_esc(model['generated_at_utc'])}</code> · <code>{_esc(label or 'no-label')}</code> ·
verify_suite.py schema 1 · {footer_green}</footer>
</body>
</html>
"""
    return aotr._assert_leak_free(doc)


def write_outputs(model: Mapping[str, Any], md_path: Path, html_path: Path) -> None:
    """Render + leak-gate both outputs and write them atomically."""
    aotr._write_atomic(Path(md_path), render_matrix_markdown(model))
    aotr._write_atomic(Path(html_path), render_status_html(model))


def readiness_parity_gate(
    hub: Path | None = None,
    readiness: Path | None = None,
) -> tuple[int, list[str]]:
    """W398: hub matrix <-> LAUNCH-READINESS.md parity through the W396 CLI.

    Returns the contract of ``scripts/check_oss_readiness_parity.py`` main():
    ``(0, [])`` clean, ``(2, findings)`` drift, ``(1, [error])`` import/IO
    failure (fail-closed). Defaults are the checker's repo-anchored paths, so
    even a tmp-root e2e run gates against the checkout's real hub.
    """
    scripts_dir = OSS_DIR.parent.parent / "scripts"
    try:
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import check_oss_readiness_parity as parity  # noqa: E402
    except ImportError as exc:
        return 1, [f"parity checker import failed: {exc}"]
    hub_path = hub if hub is not None else parity.DEFAULT_HUB
    readiness_path = (
        readiness if readiness is not None else parity.DEFAULT_READINESS
    )
    for p in (hub_path, readiness_path):
        if not p.is_file():
            return 1, [f"missing input: {p}"]
    findings = parity.check(hub_path, readiness_path)
    return (2, findings) if findings else (0, findings)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="verify_suite.py",
        description=(
            "Runnable suite-verification runner: bounded per-package pytest + presence + "
            "hygiene -> Markdown matrix + zero-CDN status.html."
        ),
    )
    ap.add_argument("--root", default=None, help="oss-tools root (default: this script's directory)")
    ap.add_argument("--md-out", default=None, help=f"Markdown output (default: <root>/{DEFAULT_MD_NAME})")
    ap.add_argument("--html-out", default=None, help=f"HTML output (default: <root>/{DEFAULT_HTML_NAME})")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S, help=f"per-package pytest timeout seconds (default {DEFAULT_TIMEOUT_S})")
    ap.add_argument("--packages", default=None, help="comma-separated package subset (default: all discovered)")
    ap.add_argument("--run-label", default=None, help="label embedded in outputs (determinism key)")
    ap.add_argument("--generated-at", default=None, help="UTC timestamp ISO8601 (default: now; determinism key)")
    ap.add_argument("--skip-pytest", action="store_true", help="skip pytest runs (presence/hygiene only)")
    ap.add_argument(
        "--fail-on-hygiene",
        action="store_true",
        help=(
            "CI mode: exit 1 when any package carries hygiene hits (L2/NSFW, "
            "secret, private path, non-public IP) even if its pytest suite is green"
        ),
    )
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else OSS_DIR
    md_out = Path(args.md_out) if args.md_out else root / DEFAULT_MD_NAME
    html_out = Path(args.html_out) if args.html_out else root / DEFAULT_HTML_NAME

    prior_text = ""
    if md_out.is_file():
        try:
            prior_text = md_out.read_text(encoding="utf-8")
        except OSError:
            prior_text = ""
    prior = parse_prior_matrix(prior_text)

    try:
        model = build_model(
            root,
            timeout_s=args.timeout,
            packages=args.packages,
            run_label=args.run_label,
            generated_at=args.generated_at,
            run_pytest=not args.skip_pytest,
            prior=prior,
            prior_source=md_out.name if prior_text else None,
        )
    except ValueError as exc:
        print(f"verify_suite: {exc}", file=sys.stderr)
        return 2

    write_outputs(model, md_out, html_out)

    all_green = True
    for rec in model["packages"]:
        pt = rec["pytest"]
        green = pt["ok"] if pt["executed"] else True
        all_green = all_green and green
        flag = "ok  " if green else "FAIL"
        rc_s = "rc=—" if pt["returncode"] is None else f"rc={pt['returncode']}"
        version = rec["pyproject"].get("version") or "?"
        delta_s = f" Δ{rec['delta_passed']:+d}" if rec["delta_passed"] is not None else ""
        print(
            f"[{flag}] {rec['package']} v{version} {pt['passed']}p/{pt['failed']}f "
            f"{rc_s} {rec['verdict']}{delta_s}"
        )
    s = model["summary"]
    if model["pytest_executed"]:
        print(
            f"TOTAL {s['total_pytest_passed']}p/{s['total_pytest_failed']}f · "
            f"{s['packages_green']}/{s['package_count']} green"
        )
    else:
        print(f"TOTAL pytest skipped · {s['package_count']} packages")
    print(f"wrote {md_out}")
    print(f"wrote {html_out}")
    hygiene_dirty: list[tuple[str, int]] = []
    for rec in model["packages"]:
        hits = package_hygiene_hit_count(rec)
        if hits:
            hygiene_dirty.append((str(rec["package"]), hits))
    if args.fail_on_hygiene:
        if hygiene_dirty:
            for name, hits in hygiene_dirty:
                print(f"[HYG  ] {name} {hits} hygiene hit(s)")
            print(
                f"HYGIENE gate: FAIL · {len(hygiene_dirty)}/{s['package_count']} packages dirty · "
                f"{s['total_l2_nsfw_hits']} SFW hard, {s['total_secret_hits']} secret, "
                f"{s['total_private_path_hits']} private paths, "
                f"{s['total_non_public_ip_hits']} non-public IPs"
            )
            all_green = False
        else:
            print("HYGIENE gate: clean")

    # W398: readiness-parity gate — the W396 checker's laws run at the suite
    # entrypoint so hub matrix vs LAUNCH-READINESS.md drift fails CI cleanly.
    par_rc, par_lines = readiness_parity_gate()
    if par_rc == 0:
        print("READINESS-PARITY gate: clean")
    else:
        for _par_line in par_lines:
            print(f"[PAR  ] {_par_line}")
        _why = "input error" if par_rc == 1 else f"{len(par_lines)} finding(s)"
        print(f"READINESS-PARITY gate: FAIL · {_why}")
        all_green = False
    return 0 if all_green else 1


if __name__ == "__main__":
    raise SystemExit(main())
