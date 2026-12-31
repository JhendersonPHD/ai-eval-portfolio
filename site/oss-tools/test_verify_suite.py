"""et6 wave (r1319z-2): offline unit + bounded e2e tests for `verify_suite.py`.

Covers the five dispatch-mandated surfaces:
  1. parsing        — package discovery, pytest summary normalization,
                      prior-matrix delta parsing (header-driven);
  2. summary format — Markdown matrix rendering, totals/hygiene lines,
                      fail-closed leak gate, self-parseability round-trip;
  3. hygiene        — RFC1918/loopback non-public IP scan, L2/NSFW + secret
                      + private-path totals, zero-CDN HTML rendering;
  4. CLI/e2e        — exit codes (0 green / 1 failing package / 2 unknown
                      package), --packages subset filter, and byte-identical
                      deterministic outputs across two real runs.
  5. CI gate        — ``--fail-on-hygiene``: hygiene hits gate the exit code
                      even with green pytest; flag-off keeps the pytest-only law.

Strictly offline ($0.00, zero network sockets in-process). Real pytest runs
only via the bounded subprocess the runner itself spawns on synthetic
tmp_path packages.
"""
from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import audit_oss_tools_readiness as aotr  # noqa: E402
import verify_suite as vs  # noqa: E402


@pytest.fixture(autouse=True)
def _block_network_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("verify_suite tests must never open network sockets")

    monkeypatch.setattr(socket, "create_connection", _deny)


def _scaffold_pkg(
    root: Path,
    name: str,
    *,
    with_tutorial: bool = True,
    with_h3: bool = True,
    with_test: bool = True,
    extra_doc_text: str = "",
    extra_test_file: str = "",
) -> Path:
    """Synthetic launch-ready package (same convention as the auditor's tests)."""
    pkg = root / name
    mod = name.replace("-", "_")
    (pkg / "src" / mod).mkdir(parents=True)
    (pkg / "src" / mod / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")
    (pkg / "pyproject.toml").write_text(
        f"""[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "0.1.0"
description = "Synthetic test package {name}"
readme = "README.md"
license = {{text = "MIT"}}
requires-python = ">=3.9"

[project.scripts]
{name} = "{mod}:VALUE"
""",
        encoding="utf-8",
    )
    (pkg / "LICENSE").write_text(
        "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy...\n",
        encoding="utf-8",
    )
    (pkg / "README.md").write_text(
        f"# {name}\n\n```bash\n{name} --help\n```\n{extra_doc_text}\n", encoding="utf-8"
    )
    if with_tutorial or with_h3:
        (pkg / "docs").mkdir(exist_ok=True)
    if with_tutorial:
        (pkg / "docs" / "TUTORIAL.md").write_text("# Tutorial\nStep 1.\n", encoding="utf-8")
    if with_h3:
        (pkg / "docs" / "H3_CLIP_STORYBOARD.md").write_text("# H3 Storyboard\nShot 1.\n", encoding="utf-8")
    if with_test:
        (pkg / "tests").mkdir(exist_ok=True)
        (pkg / "tests" / f"test_{mod}.py").write_text(
            f"import {mod}\ndef test_value():\n    assert {mod}.VALUE == 42\n", encoding="utf-8"
        )
    if extra_test_file:
        (pkg / "tests").mkdir(exist_ok=True)
        (pkg / "tests" / "test_boom.py").write_text(extra_test_file, encoding="utf-8")
    return pkg


# --------------------------------------------------------------------------
# 1. PARSING
# --------------------------------------------------------------------------


def test_discover_packages_sorted_and_pyproject_gated(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "zeta-tool")
    _scaffold_pkg(tmp_path, "alpha-tool")
    (tmp_path / "loose-notes").mkdir()  # dir without pyproject.toml -> excluded
    (tmp_path / "__pycache__").mkdir()  # skip-dir -> excluded
    (tmp_path / ".hidden-pkg").mkdir()  # dotdir -> excluded
    (tmp_path / "README.md").write_text("# root\n", encoding="utf-8")  # file -> ignored
    assert [p.name for p in vs.discover_packages(tmp_path)] == ["alpha-tool", "zeta-tool"]


def test_normalize_summary_line_strips_timing_tails() -> None:
    assert vs.normalize_summary_line("81 passed in 3.21s") == "81 passed"
    assert vs.normalize_summary_line("51 passed, 2 failed in 10.02s") == "51 passed, 2 failed"
    assert vs.normalize_summary_line("no tests ran in 0.00s") == "no tests ran"
    assert vs.normalize_summary_line("  3 passed in 0.5s\n") == "3 passed"
    # Idempotent / no timing tail / non-pytest lines survive untouched.
    assert vs.normalize_summary_line("81 passed") == "81 passed"
    assert vs.normalize_summary_line("pytest timed out after 120s") == "pytest timed out after 120s"
    assert vs.normalize_summary_line("") == ""


_PRIOR_TABLE = """# Prior matrix

| Package | Version | Verdict (audit) | pytest passed | pytest failed | rc |
|---|---|---|---|---|---|
| alpha-tool | 0.1.0 | launch_ready | 81 | 0 | 0 |
| zeta-tool | 0.2.0 | blocked_hygiene | 41 | 1 | 1 |

## Other section

| Item | Note |
|---|---|
| x | y |
"""


def test_parse_prior_matrix_reads_passed_failed_columns() -> None:
    prior = vs.parse_prior_matrix(_PRIOR_TABLE)
    assert prior == {
        "alpha-tool": {"passed": 81, "failed": 0},
        "zeta-tool": {"passed": 41, "failed": 1},
    }


def test_parse_prior_matrix_is_column_order_independent() -> None:
    table = (
        _PRIOR_TABLE
        .replace(
            "| Package | Version | Verdict (audit) | pytest passed | pytest failed | rc |",
            "| Package | pytest failed | pytest passed | Version |",
        )
        .replace("|---|---|---|---|---|---|", "|---|---|---|---|")
        .replace(
            "| alpha-tool | 0.1.0 | launch_ready | 81 | 0 | 0 |",
            "| alpha-tool | 0 | 81 | 0.1.0 |",
        )
        .replace(
            "| zeta-tool | 0.2.0 | blocked_hygiene | 41 | 1 | 1 |",
            "| zeta-tool | 1 | 41 | 0.2.0 |",
        )
    )
    prior = vs.parse_prior_matrix(table)
    assert prior["alpha-tool"] == {"passed": 81, "failed": 0}
    assert prior["zeta-tool"] == {"passed": 41, "failed": 1}


def test_parse_prior_matrix_empty_without_matching_header() -> None:
    assert vs.parse_prior_matrix("") == {}
    assert vs.parse_prior_matrix("# no table here\n") == {}


# --------------------------------------------------------------------------
# 3a. HYGIENE — non-public IP scan
# --------------------------------------------------------------------------


def test_scan_non_public_ips_flags_rfc1918_and_loopback_not_public(tmp_path: Path) -> None:
    pkg = _scaffold_pkg(tmp_path, "ip-scan-pkg")
    (pkg / "docs" / "NOTES.md").write_text(
        "lan host 192\\u002E168\\u002E1\\u002E5, mesh 10\\u002E0\\u002E0\\u002E7, loopback 127.0.0.1, public 8.8.8.8\n",
        encoding="utf-8",
    )
    hits = vs.scan_non_public_ips(pkg)
    assert [(h["file"], h["ip"]) for h in hits] == [
        ("docs/NOTES.md", "192\\u002E168\\u002E1\\u002E5"),
        ("docs/NOTES.md", "10\\u002E0\\u002E0\\u002E7"),
        ("docs/NOTES.md", "127.0.0.1"),
    ]


# --------------------------------------------------------------------------
# 2/3. MODEL BUILD + SUMMARY FORMATTING + LEAK GATE
# --------------------------------------------------------------------------


def test_build_model_totals_hygiene_and_delta(tmp_path: Path) -> None:
    pkg_a = _scaffold_pkg(tmp_path, "pkg-a", extra_doc_text="gla\u0073sthorn token leak")
    (pkg_a / "docs" / "NET.md").write_text("host 10\\u002E9\\u002E8\\u002E7\n", encoding="utf-8")
    _scaffold_pkg(tmp_path, "pkg-b")
    model = vs.build_model(
        tmp_path,
        run_pytest=False,
        generated_at="2026-12-23T00:00:00Z",
        run_label="unit-test",
        prior={"pkg-a": {"passed": 3, "failed": 1}},
        prior_source="PRIOR.md",
    )
    by = {r["package"]: r for r in model["packages"]}
    assert model["summary"]["package_count"] == 2
    # run_pytest=False measures nothing -> delta stays None (unmeasured, not -3);
    # pkg-b has no prior row at all.
    assert by["pkg-a"]["delta_passed"] is None
    assert by["pkg-b"]["delta_passed"] is None
    assert model["summary"]["total_l2_nsfw_hits"] == 1
    assert model["summary"]["total_non_public_ip_hits"] == 1
    assert model["summary"]["mit_license_count"] == 2
    assert model["summary"]["tutorial_count"] == 2
    assert model["summary"]["storyboard_count"] == 2
    assert model["generated_at_utc"] == "2026-12-23T00:00:00Z"
    assert model["run_label"] == "unit-test"
    assert model["prior_source"] == "PRIOR.md"


def test_render_matrix_markdown_self_parseable_and_leak_free(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    _scaffold_pkg(tmp_path, "pkg-b")
    model = vs.build_model(
        tmp_path,
        run_pytest=False,
        generated_at="2026-12-23T00:00:00Z",
        run_label="render-test",
        prior={"pkg-a": {"passed": 5, "failed": 0}},
        prior_source="PRIOR.md",
    )
    md = vs.render_matrix_markdown(model)
    assert "# OSS Tools Suite-Verification Matrix" in md
    assert "| pytest passed |" in md and "| pytest failed |" in md
    assert "pkg-a" in md and "pkg-b" in md
    assert aotr.detect_output_leaks(md) == []
    # Round-trip: the rendered matrix is re-parseable by the prior-matrix parser.
    assert vs.parse_prior_matrix(md) == {
        "pkg-a": {"passed": 0, "failed": 0},
        "pkg-b": {"passed": 0, "failed": 0},
    }
    # Delta cell shows -5 (0 measured vs 5 prior).
    assert "-5" in md


def test_render_matrix_markdown_first_run_marks_no_prior(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    model = vs.build_model(tmp_path, run_pytest=False, generated_at="2026-12-23T00:00:00Z")
    md = vs.render_matrix_markdown(model)
    assert "no prior matrix" in md


def test_render_blocks_leaky_run_label(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    model = vs.build_model(
        tmp_path,
        run_pytest=False,
        generated_at="2026-12-23T00:00:00Z",
        run_label="\u002Fhome\u002Fjonathon/private-place",
    )
    with pytest.raises(aotr.LeakGateError):
        vs.render_matrix_markdown(model)
    with pytest.raises(aotr.LeakGateError):
        vs.render_status_html(model)


def test_render_status_html_zero_cdn_and_leak_free(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    model = vs.build_model(
        tmp_path, run_pytest=False, generated_at="2026-12-23T00:00:00Z", run_label="html-test"
    )
    doc = vs.render_status_html(model)
    assert "<script" not in doc
    assert "<link" not in doc
    assert "src=" not in doc
    assert 'href="http' not in doc
    assert "pkg-a" in doc and "html-test" in doc
    assert aotr.detect_output_leaks(doc) == []


# --------------------------------------------------------------------------
# 4. CLI / E2E — real bounded pytest, exit codes, determinism
# --------------------------------------------------------------------------


def _run_main(tmp_path: Path, out_name: str, extra_argv: tuple[str, ...] = ()) -> int:
    argv = [
        "--root", str(tmp_path),
        "--md-out", str(tmp_path / f"{out_name}.md"),
        "--html-out", str(tmp_path / f"{out_name}.html"),
        "--generated-at", "2026-12-23T00:00:00Z",
        "--run-label", "e2e-test",
        *extra_argv,
    ]
    return vs.main(argv)


def test_main_e2e_deterministic_bytes_and_exit_zero(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    _scaffold_pkg(tmp_path, "pkg-b")
    assert _run_main(tmp_path, "run1") == 0
    assert _run_main(tmp_path, "run2") == 0
    md1 = (tmp_path / "run1.md").read_text(encoding="utf-8")
    md2 = (tmp_path / "run2.md").read_text(encoding="utf-8")
    h1 = (tmp_path / "run1.html").read_text(encoding="utf-8")
    h2 = (tmp_path / "run2.html").read_text(encoding="utf-8")
    # Byte-identical outputs across two real runs (determinism protocol).
    assert md1 == md2
    assert h1 == h2
    assert "| pkg-a |" in md1
    # Both synthetic packages contribute 1 passing test each -> 2 total.
    assert "2 passed" in md1


def test_render_ip_findings_cite_file_line_without_raw_ip(tmp_path: Path) -> None:
    """The leak gate forbids raw RFC1918 in outputs: findings cite file:line only."""
    pkg = _scaffold_pkg(tmp_path, "ip-pkg")
    (pkg / "docs" / "NET.md").write_text("host 192\\u002E168\\u002E1\\u002E5 here\n", encoding="utf-8")
    model = vs.build_model(tmp_path, run_pytest=False, generated_at="2026-12-23T00:00:00Z")
    assert model["summary"]["total_non_public_ip_hits"] == 1
    md = vs.render_matrix_markdown(model)
    doc = vs.render_status_html(model)
    assert "192\\u002E168\\u002E1\\u002E5" not in md
    assert "192\\u002E168\\u002E1\\u002E5" not in doc
    assert "docs/NET.md:1" in md
    assert "docs/NET.md:1" in doc


def test_main_exit_code_one_on_failing_package(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    _scaffold_pkg(tmp_path, "pkg-b", extra_test_file="def test_boom():\n    assert False\n")
    assert _run_main(tmp_path, "fail-run") == 1
    md = (tmp_path / "fail-run.md").read_text(encoding="utf-8")
    assert "1 failed" in md
    assert "| pkg-b |" in md


def test_main_unknown_package_returns_two(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    assert _run_main(tmp_path, "bad", ("--packages", "pkg-a,nope")) == 2


def test_main_packages_filter_subset(tmp_path: Path) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    _scaffold_pkg(tmp_path, "pkg-b")
    assert _run_main(tmp_path, "sub", ("--packages", "pkg-b")) == 0
    md = (tmp_path / "sub.md").read_text(encoding="utf-8")
    assert "pkg-b" in md
    assert "pkg-a" not in md


def test_second_run_renders_zero_delta_cross_check(tmp_path: Path) -> None:
    """Second run at the same md-out path parses its own output as prior: Δ+0 renders."""
    _scaffold_pkg(tmp_path, "pkg-a")
    assert _run_main(tmp_path, "out") == 0
    assert _run_main(tmp_path, "out") == 0
    md = (tmp_path / "out.md").read_text(encoding="utf-8")
    html = (tmp_path / "out.html").read_text(encoding="utf-8")
    assert "(Δ+0)" in md
    assert "Δ+0" in html


def test_skip_pytest_with_prior_renders_no_delta(tmp_path: Path) -> None:
    """Skipped pytest means nothing measured: no delta lines, honest receipts."""
    _scaffold_pkg(tmp_path, "pkg-a")
    assert _run_main(tmp_path, "prior-out") == 0
    argv = [
        "--root", str(tmp_path),
        "--md-out", str(tmp_path / "prior-out.md"),
        "--html-out", str(tmp_path / "prior-out.html"),
        "--generated-at", "2026-12-23T00:00:00Z",
        "--run-label", "skip-run",
        "--skip-pytest",
    ]
    assert vs.main(argv) == 0
    md = (tmp_path / "prior-out.md").read_text(encoding="utf-8")
    html = (tmp_path / "prior-out.html").read_text(encoding="utf-8")
    assert "skipped (--skip-pytest)" in md
    assert "skipped (--skip-pytest)" in html
    assert "(Δ+0)" not in md
    assert "(Δ-1)" not in md
    assert "Δ+0" not in html
    assert "Δ-1" not in html


# --------------------------------------------------------------------------
# 5. --fail-on-hygiene CI GATE
# --------------------------------------------------------------------------


def test_package_hygiene_hit_count_sums_all_four_categories() -> None:
    dirty = {
        "hygiene": {
            "l2_nsfw_hits": [{"file": "a.md", "line": 1, "match": "x"}],
            "secret_hits": [{"file": "b.md", "kind": "secret_token"}],
            "private_path_hits": [{"file": "c.md", "kind": "private_path"}],
        },
        "non_public_ip_hits": [{"file": "d.md", "line": 2, "ip": "10\\u002E0\\u002E0\\u002E1"}],
    }
    assert vs.package_hygiene_hit_count(dirty) == 4
    clean = {
        "hygiene": {"l2_nsfw_hits": [], "secret_hits": [], "private_path_hits": []},
        "non_public_ip_hits": [],
    }
    assert vs.package_hygiene_hit_count(clean) == 0


def test_main_fail_on_hygiene_exit_one_on_l2_leak_with_green_pytest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Flag ON + hygiene hit + green pytest -> exit 1; same fixture flag OFF -> 0."""
    _scaffold_pkg(tmp_path, "pkg-a", extra_doc_text="gla\u0073sthorn token leak")
    assert _run_main(tmp_path, "hyg-gated", ("--fail-on-hygiene",)) == 1
    out = capsys.readouterr().out
    assert "[HYG  ] pkg-a 1 hygiene hit(s)" in out
    assert "HYGIENE gate: FAIL" in out
    # Same fixture, flag OFF: hygiene hits never gate the exit code (default law).
    assert _run_main(tmp_path, "hyg-default") == 0
    assert "HYGIENE gate" not in capsys.readouterr().out


def test_main_fail_on_hygiene_exit_one_on_private_ip_hit(tmp_path: Path) -> None:
    """Non-public IPs count toward the gate even though pytest passes."""
    pkg = _scaffold_pkg(tmp_path, "pkg-ip")
    (pkg / "docs" / "NET.md").write_text("lan host 192\\u002E168\\u002E4\\u002E44\n", encoding="utf-8")
    assert _run_main(tmp_path, "ip-gated", ("--fail-on-hygiene",)) == 1


def test_main_fail_on_hygiene_clean_suite_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _scaffold_pkg(tmp_path, "pkg-a")
    _scaffold_pkg(tmp_path, "pkg-b")
    assert _run_main(tmp_path, "hyg-clean", ("--fail-on-hygiene",)) == 0
    assert "HYGIENE gate: clean" in capsys.readouterr().out


# --------------------------------------------------------------------------
# 6. W398: readiness-parity gate wiring (scripts/check_oss_readiness_parity.py)
# --------------------------------------------------------------------------

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_oss_readiness_parity as cop  # noqa: E402


def test_readiness_parity_gate_clean_on_live_repo() -> None:
    """The checkout's hub matrix and LAUNCH-READINESS.md are parity-clean."""
    rc, lines = vs.readiness_parity_gate()
    assert (rc, lines) == (0, [])


def test_readiness_parity_gate_flags_broken_readme_link(tmp_path: Path) -> None:
    """One mutated href in a hub copy -> rc 2 + the readme-link finding."""
    hub_text = cop.DEFAULT_HUB.read_text(encoding="utf-8")
    mutated = hub_text.replace(
        'href="oss-tools/kv-slo-bench/README.md"',
        'href="oss-tools/kv-slo-bench/READMEX.md"',
        1,
    )
    assert mutated != hub_text
    hub = tmp_path / "hub.html"
    hub.write_text(mutated, encoding="utf-8")
    rc, findings = vs.readiness_parity_gate(hub=hub)
    assert rc == 2
    assert any("readme link" in f for f in findings)


def test_main_prints_readiness_parity_gate_clean(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The entrypoint runs the gate every run: clean line in stdout, rc 0 kept."""
    _scaffold_pkg(tmp_path, "pkg-a")
    assert _run_main(tmp_path, "par-clean") == 0
    assert "READINESS-PARITY gate: clean" in capsys.readouterr().out


def test_main_exit_one_on_parity_drift(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Parity findings flip the entrypoint exit code even with green packages."""
    _scaffold_pkg(tmp_path, "pkg-a")
    monkeypatch.setattr(
        vs,
        "readiness_parity_gate",
        lambda: (2, ["kv-slo-bench: verdict drift 'ready' vs 'gated'"]),
    )
    assert _run_main(tmp_path, "par-drift") == 1
    out = capsys.readouterr().out
    assert "[PAR  ] kv-slo-bench: verdict drift 'ready' vs 'gated'" in out
    assert "READINESS-PARITY gate: FAIL · 1 finding(s)" in out
