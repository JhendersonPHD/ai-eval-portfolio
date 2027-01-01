"""Behavioural tests for tools/asset_weight_budget.py (schema
``l3-portfolio/asset-weight-budget/v1``). Stdlib only, offline, no clock, no
repo scan: every fixture is written into ``tmp_path``.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "asset_weight_budget.py"
assert TOOL.is_file(), TOOL
spec = importlib.util.spec_from_file_location("asset_weight_budget", TOOL)
assert spec is not None and spec.loader is not None, TOOL
awb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(awb)


def manifest(**overrides):
    doc = {
        "kb_base": 1000,
        "breakpoints": [
            {"name": "mobile", "max_width": 767, "per_asset_kb": 30,
             "total_kb": 170},
            {"name": "desktop", "min_width": 768, "per_asset_kb": 250,
             "total_kb": 750},
        ],
        "assets": [
            {"id": "hero", "variants": [
                {"breakpoint": "mobile", "file": "hero-480.avif",
                 "bytes": 24_000},
                {"breakpoint": "desktop", "file": "hero-1200.avif",
                 "bytes": 180_000},
            ]},
        ],
    }
    doc.update(overrides)
    return doc


def laws(record):
    return sorted({f["law"] for f in record["findings"]})


def severities(record):
    return {f["severity"] for f in record["findings"]}


def run(root, *extra):
    return subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                           *extra], capture_output=True, text=True)


# --- scope detection -------------------------------------------------------

def test_in_scope_manifest_reports_totals_and_headroom():
    record = awb.lint_document(manifest())
    assert record["in_scope"] is True
    assert record["findings"] == []
    assert record["order"] == ["mobile", "desktop"]
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["total_bytes"] == 24_000
    assert rows["mobile"]["headroom_bytes"] == 170_000 - 24_000
    assert rows["desktop"]["headroom_bytes"] == 750_000 - 180_000
    assert rows["mobile"]["total_budget_bytes"] == 170_000


@pytest.mark.parametrize("doc", [
    json.loads((Path(__file__).resolve().parent
                / "image_srcset_example.json").read_text()),
    [{"slug": "x", "mp4_bytes": 1, "poster_bytes": 1}],
    {"breakpoints": [], "assets": []},
    {"breakpoints": [{"name": "mobile"}], "assets": []},
    {"breakpoints": ["mobile"], "assets": [{"id": "a"}]},
    {"assets": [{"id": "a", "variants": []}]},
])
def test_out_of_scope_shapes_never_fire(doc):
    record = awb.lint_document(doc)
    assert record["in_scope"] is False
    assert record["findings"] == []


def test_alias_keys_are_accepted():
    doc = {
        "viewports": [{"name": "phone", "max_width": 480, "asset_bytes": 4096}],
        "media": [{"id": "m", "renditions": [
            {"device": "phone", "file": "m.webp", "size_bytes": 1024}]}],
    }
    record = awb.lint_document(doc)
    assert record["in_scope"] is True
    assert record["breakpoints_key"] == "viewports"
    assert record["assets_key"] == "media"
    assert record["findings"] == []


# --- E2 bytes -------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, -1, "24000", True, float("nan"),
                                 float("inf"), [1]])
def test_bytes_invalid_is_an_error(bad):
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = bad
    record = awb.lint_document(doc)
    assert "E2" in laws(record)
    assert severities(record) == {"error"}
    # a malformed variant must not be summed into the breakpoint total
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["total_bytes"] == 0


# --- E3 budgets -----------------------------------------------------------

def test_budget_declared_in_two_units_is_an_error():
    doc = manifest()
    doc["breakpoints"][0]["per_asset_bytes"] = 30_000
    record = awb.lint_document(doc)
    assert "E3" in laws(record)


@pytest.mark.parametrize("bad", [0, -5, "30", None, True])
def test_non_positive_or_non_numeric_budget_is_an_error(bad):
    doc = manifest()
    doc["breakpoints"][0]["per_asset_kb"] = bad
    assert "E3" in laws(awb.lint_document(doc))


def test_non_integer_kb_base_is_reported_as_e3_not_raised():
    for bad in (1.5, "1000", True, None if False else 0):
        doc = manifest(kb_base=bad)
        record = awb.lint_document(doc)
        assert "E3" in laws(record), bad
        assert record["kb_base"] == 1000


def test_kb_base_changes_the_verdict_exactly():
    doc = manifest()
    doc["breakpoints"][0]["per_asset_kb"] = 30
    doc["assets"][0]["variants"][0]["bytes"] = 30_720  # 30 KiB, not 30 KB
    assert "E4" in laws(awb.lint_document(doc))  # base 1000: 30720 > 30000
    record = awb.lint_document(doc, kb_base=1024)  # base 1024: exactly 30 KiB
    assert "E4" not in laws(record)
    assert severities(record) == {"advisory"}  # A1: 100% of the ceiling
    assert record["kb_base"] == 1024
    assert record["kb_base_source"] == "--kb-base"


def test_default_kb_base_is_1000_and_is_reported():
    doc = manifest()
    del doc["kb_base"]
    record = awb.lint_document(doc)
    assert (record["kb_base"], record["kb_base_source"]) == (1000, "default")


# --- E4 exceeded ----------------------------------------------------------

def test_per_asset_ceiling_exceeded():
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 30_001
    record = awb.lint_document(doc)
    assert "E4" in laws(record)
    assert any("per-asset ceiling" in f["detail"] for f in record["findings"])


def test_total_ceiling_exceeded_by_a_single_asset_that_passes_per_asset():
    doc = manifest()
    doc["breakpoints"][0]["per_asset_kb"] = 200
    doc["breakpoints"][0]["total_kb"] = 100
    doc["assets"][0]["variants"][0]["bytes"] = 150_000
    record = awb.lint_document(doc)
    details = [f["detail"] for f in record["findings"] if f["law"] == "E4"]
    assert len(details) == 1 and "total ceiling" in details[0]
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["headroom_bytes"] == 100_000 - 150_000  # negative


def test_total_sums_across_assets_of_one_breakpoint():
    doc = manifest()
    doc["assets"].append({"id": "card", "variants": [
        {"breakpoint": "mobile", "file": "card-480.avif", "bytes": 60_000},
        {"breakpoint": "desktop", "file": "card-1200.avif", "bytes": 90_000},
    ]})
    record = awb.lint_document(doc)
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["total_bytes"] == 84_000
    assert rows["mobile"]["assets"] == 2


def test_exact_fraction_boundary_is_inclusive():
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 30_000
    record = awb.lint_document(doc)
    assert not [f for f in record["findings"] if f["law"] == "E4"]


# --- E5 / E6 / E7 ---------------------------------------------------------

def test_variant_missing_for_a_declared_breakpoint():
    doc = manifest()
    doc["assets"][0]["variants"] = [doc["assets"][0]["variants"][0]]
    record = awb.lint_document(doc)
    assert "E5" in laws(record)
    assert any("desktop" in f["detail"] for f in record["findings"])


def test_asset_with_no_variants_at_all_is_e5():
    doc = manifest()
    doc["assets"].append({"id": "empty"})
    assert "E5" in laws(awb.lint_document(doc))


def test_unknown_breakpoint_is_e6_and_is_not_summed():
    doc = manifest()
    doc["assets"][0]["variants"].append(
        {"breakpoint": "tablet", "file": "hero-800.avif", "bytes": 90_000})
    record = awb.lint_document(doc)
    assert "E6" in laws(record)
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["total_bytes"] == 24_000


def test_duplicate_breakpoint_name_declaration_is_e6():
    doc = manifest()
    doc["breakpoints"].append({"name": "mobile", "max_width": 500,
                               "per_asset_kb": 10})
    assert "E6" in laws(awb.lint_document(doc))


def test_duplicate_variant_for_one_breakpoint_is_e7():
    doc = manifest()
    doc["assets"][0]["variants"].append(
        {"breakpoint": "mobile", "file": "hero-640.avif", "bytes": 20_000})
    record = awb.lint_document(doc)
    assert "E7" in laws(record)
    rows = {row["name"]: row for row in record["breakpoint_rows"]}
    assert rows["mobile"]["total_bytes"] == 24_000  # second copy not counted


# --- E8 / A6 narrow-vs-wide ----------------------------------------------

def test_narrow_variant_not_lighter_is_e8():
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 200_000  # mobile >= desktop
    doc["breakpoints"][0]["per_asset_kb"] = 500
    assert "E8" in laws(awb.lint_document(doc))


def test_narrow_variant_equal_weight_on_distinct_files_is_e8():
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 180_000
    doc["breakpoints"][0]["per_asset_kb"] = 500
    assert "E8" in laws(awb.lint_document(doc))


def test_same_file_in_both_classes_is_advisory_not_error():
    doc = manifest()
    doc["assets"][0]["variants"][1]["file"] = "hero-480.avif"
    record = awb.lint_document(doc)
    assert "A6" in laws(record)
    assert "E8" not in laws(record)
    assert severities(record) == {"advisory"}


def test_e8_is_skipped_without_file_evidence():
    doc = manifest()
    for variant in doc["assets"][0]["variants"]:
        del variant["file"]
    doc["assets"][0]["variants"][0]["bytes"] = 200_000
    doc["breakpoints"][0]["per_asset_kb"] = 500
    record = awb.lint_document(doc)
    assert "E8" not in laws(record) and "A6" not in laws(record)


def test_ordering_is_by_declared_width_not_declaration_order():
    doc = manifest()
    doc["breakpoints"] = [
        {"name": "desktop", "min_width": 768, "per_asset_kb": 250,
         "total_kb": 750},
        {"name": "mobile", "max_width": 767, "per_asset_kb": 30,
         "total_kb": 170},
    ]
    doc["assets"][0]["variants"] = [
        {"breakpoint": "desktop", "file": "hero-1200.avif", "bytes": 180_000},
        {"breakpoint": "mobile", "file": "hero-480.avif", "bytes": 200_000},
    ]
    record = awb.lint_document(doc)
    assert record["order"] == ["mobile", "desktop"]
    assert "E8" in laws(record)


# --- advisories -----------------------------------------------------------

def test_near_budget_is_advisory_and_threshold_is_configurable():
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 27_000  # 90% of 30 KB
    record = awb.lint_document(doc)
    assert "A1" in laws(record)
    assert severities(record) == {"advisory"}
    assert "A1" not in laws(awb.lint_document(doc, near_pct=95.0))


def _with_tablet():
    """A third, WIDER breakpoint that declares no ceiling at all."""
    doc = manifest()
    doc["breakpoints"].append({"name": "tablet", "min_width": 1024})
    doc["assets"][0]["variants"].append(
        {"breakpoint": "tablet", "file": "hero-1600.avif", "bytes": 240_000})
    return doc


def test_unbudgeted_breakpoint_is_advisory():
    record = awb.lint_document(_with_tablet())
    assert laws(record) == ["A2"]
    assert severities(record) == {"advisory"}
    row = {r["name"]: r for r in record["breakpoint_rows"]}["tablet"]
    assert "total_budget_bytes" not in row and row["total_bytes"] == 240_000


def test_declared_breakpoint_without_a_variant_is_still_an_error():
    doc = manifest()
    doc["breakpoints"].append({"name": "tablet", "min_width": 1024})
    record = awb.lint_document(doc)
    # both laws are true and independent: the class owes a variant (E5) AND
    # its weight is unbudgeted (A2)
    assert laws(record) == ["A2", "E5"]
    assert severities(record) == {"error", "advisory"}


def test_invalid_kb_base_falls_back_and_still_audits():
    doc = manifest(kb_base=1001)
    record = awb.lint_document(doc)
    assert "E3" in laws(record)
    assert record["kb_base"] == 1000 and record["kb_base_source"] == "default"
    # the rest of the audit still runs: totals and headroom are reported
    assert {r["name"] for r in record["breakpoint_rows"]} == {"mobile",
                                                              "desktop"}


def test_inverted_budgets_are_advisory():
    doc = manifest()
    doc["breakpoints"][0]["per_asset_kb"] = 300  # mobile ceiling > desktop
    record = awb.lint_document(doc)
    assert "A4" in laws(record)
    assert severities(record) == {"advisory"}


def test_unorderable_breakpoint_is_advisory_and_skipped_from_pairs():
    doc = manifest()
    doc["breakpoints"][0].pop("max_width")  # mobile now has no geometry
    doc["assets"][0]["variants"][0]["bytes"] = 200_000
    doc["breakpoints"][0]["per_asset_kb"] = 500
    record = awb.lint_document(doc)
    assert "A5" in laws(record)
    assert "E8" not in laws(record)
    assert record["unorderable"] == ["mobile"]
    assert record["order"] == ["desktop"]


# --- disk checks ----------------------------------------------------------

def test_declared_bytes_must_match_disk(tmp_path):
    (tmp_path / "hero-480.avif").write_bytes(b"x" * 100)
    (tmp_path / "hero-1200.avif").write_bytes(b"y" * 180_000)
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 24_000  # lies
    record = awb.lint_document(doc, assets_root=tmp_path)
    assert "E9" in laws(record)
    assert severities(record) == {"error"}


def test_matching_disk_sizes_are_clean(tmp_path):
    (tmp_path / "hero-480.avif").write_bytes(b"x" * 24_000)
    (tmp_path / "hero-1200.avif").write_bytes(b"y" * 180_000)
    assert awb.lint_document(manifest(), assets_root=tmp_path)["findings"] == []


def test_missing_file_is_advisory_and_leaves_the_budget_verdict(tmp_path):
    (tmp_path / "hero-1200.avif").write_bytes(b"y" * 180_000)
    record = awb.lint_document(manifest(), assets_root=tmp_path)
    assert "A3" in laws(record)
    assert severities(record) == {"advisory"}


def test_file_escaping_the_assets_root_is_refused(tmp_path):
    root = tmp_path / "assets"
    root.mkdir()
    secret = tmp_path / "outside.bin"
    secret.write_bytes(b"z" * 10)
    doc = manifest()
    doc["assets"][0]["variants"][0]["file"] = "../outside.bin"
    record = awb.lint_document(doc, assets_root=root)
    assert "E10" in laws(record)
    assert "E9" not in laws(record)


def test_absolute_file_is_refused(tmp_path):
    doc = manifest()
    doc["assets"][0]["variants"][0]["file"] = str(tmp_path / "hero-480.avif")
    assert "E10" in laws(awb.lint_document(doc, assets_root=tmp_path))


def test_no_assets_root_means_no_disk_laws():
    assert "E9" not in laws(awb.lint_document(manifest()))


# --- tree scan ------------------------------------------------------------

def test_tree_scan_counts_out_of_scope_without_dropping_them(tmp_path):
    (tmp_path / "a-manifest.json").write_text(json.dumps(manifest()))
    (tmp_path / "b-manifest.json").write_text(json.dumps(
        [{"slug": "v", "mp4_bytes": 1}]))
    report = awb.lint_tree(tmp_path)
    assert report["counts"]["files"] == 2
    assert report["counts"]["in_scope"] == 1
    assert report["counts"]["out_of_scope"] == 1
    assert {r["file"] for r in report["files"]} == {"a-manifest.json",
                                                   "b-manifest.json"}


def test_tree_scan_prunes_hidden_and_vendored_dirs(tmp_path):
    (tmp_path / "ok-manifest.json").write_text(json.dumps(manifest()))
    for junk in ("node_modules", ".git", "__pycache__"):
        (tmp_path / junk).mkdir()
        (tmp_path / junk / "x-manifest.json").write_text(json.dumps(manifest()))
    report = awb.lint_tree(tmp_path)
    assert report["counts"]["files"] == 1


def test_unparseable_json_is_an_error_finding_not_a_crash(tmp_path):
    bad = tmp_path / "broken-manifest.json"
    bad.write_text("{not json")
    report = awb.lint_tree(tmp_path)
    assert report["counts"]["errors"] == 1
    assert laws(report["files"][0]) == ["E0"]


def test_protected_archive_is_refused():
    with pytest.raises(awb.InputError):
        awb.lint_tree("/home/jonathon/ZWork")


# --- CLI ------------------------------------------------------------------

def test_cli_clean_manifest_exits_zero(tmp_path):
    (tmp_path / "m-manifest.json").write_text(json.dumps(manifest()))
    result = run(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "in_scope=1" in result.stdout


def test_cli_error_exits_one(tmp_path):
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 999_999
    (tmp_path / "m-manifest.json").write_text(json.dumps(doc))
    assert run(tmp_path).returncode == 1


def test_cli_advisory_exits_zero_unless_strict(tmp_path):
    (tmp_path / "m-manifest.json").write_text(json.dumps(_with_tablet()))
    assert run(tmp_path).returncode == 0
    assert run(tmp_path, "--strict-advisories").returncode == 1


def test_cli_json_report_is_parseable_and_versioned(tmp_path):
    (tmp_path / "m-manifest.json").write_text(json.dumps(manifest()))
    result = run(tmp_path, "--json")
    report = json.loads(result.stdout)
    assert report["schema"] == awb.SCHEMA
    assert report["files"][0]["kb_base"] == 1000


def test_cli_missing_root_exits_two():
    result = run("/nonexistent-root-xyz")
    assert result.returncode == 2
    assert "ERROR" in result.stderr


def test_cli_bad_near_pct_and_kb_base_exit_two(tmp_path):
    (tmp_path / "m-manifest.json").write_text(json.dumps(manifest()))
    assert run(tmp_path, "--near-pct", "0").returncode == 2
    assert run(tmp_path, "--near-pct", "101").returncode == 2
    assert run(tmp_path, "--kb-base", "1001").returncode == 2
    assert run(tmp_path, "--max-files", "0").returncode == 2


def test_cli_protected_archive_exits_three():
    assert run("/home/jonathon/ZWork").returncode == 3


def test_cli_only_selects_a_named_manifest(tmp_path):
    (tmp_path / "a-manifest.json").write_text(json.dumps(manifest()))
    doc = manifest()
    doc["assets"][0]["variants"][0]["bytes"] = 999_999
    (tmp_path / "b-manifest.json").write_text(json.dumps(doc))
    assert run(tmp_path).returncode == 1
    assert run(tmp_path, "--only", "a-manifest.json").returncode == 0
    assert run(tmp_path, "--only", "nope.json").returncode == 2


def test_cli_quiet_suppresses_stdout(tmp_path):
    (tmp_path / "m-manifest.json").write_text(json.dumps(manifest()))
    result = run(tmp_path, "--quiet")
    assert result.returncode == 0 and result.stdout == ""


def test_version_flag_reports_the_schema():
    result = subprocess.run([sys.executable, str(TOOL), "--version"],
                            capture_output=True, text=True)
    assert json.loads(result.stdout) == {"schema": awb.SCHEMA,
                                         "version": awb.VERSION}
