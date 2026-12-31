import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "vcf", pathlib.Path(__file__).parent / "scripts" / "validate_case_frontmatter.py")
VCF = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VCF)

GOOD = """# Case Study X — A Real Title

**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-31
**Repo path:** `case-studies/good.md`

## Executive Summary

This study measured 42.1% accuracy against a 10.0% baseline across 3 runs
with 99.9% confidence, and the methodology section below reproduces every
number from committed artifacts so a reader can verify each claim directly.

## Methodology

Details follow.
"""


def _write(tmp_path, name, text):
    d = tmp_path / "case-studies"
    d.mkdir(exist_ok=True)
    p = d / name
    p.write_text(text, encoding="utf-8")
    return p


def test_good_case_study_passes(tmp_path):
    p = _write(tmp_path, "good.md", GOOD)
    assert VCF.validate(p, tmp_path) == []


def test_missing_title_and_metrics(tmp_path):
    p = _write(tmp_path, "bad.md",
               "# TODO\n\n## Context\n\nShort.\n")
    fields = {f for f, _ in VCF.validate(p, tmp_path)}
    assert {"title", "summary", "metrics", "repo_link", "air_gap"} <= fields


def test_raw_lan_ip_breaks_air_gap(tmp_path):
    p = _write(tmp_path, "lan.md", GOOD.replace(
        "This study measured", "Host 192.168.1.20 measured"))
    assert ("air_gap", "raw RFC1918 address present") in VCF.validate(p, tmp_path)


def test_yaml_frontmatter_accepted(tmp_path):
    text = ("---\ntitle: YAML Study\n"
            "summary: A sufficiently long summary of the YAML study work.\n"
            "repo_link: case-studies/yaml.md\n"
            "air_gap: true\n---\n\n"
            "# YAML Study\n\n## Executive Summary\n\n"
            "Measured 1.0, 2.0 and 3.0 across runs.\n")
    p = _write(tmp_path, "yaml.md", text)
    assert VCF.validate(p, tmp_path) == []


def test_validate_dir_and_main(tmp_path, capsys):
    _write(tmp_path, "good.md", GOOD)
    _write(tmp_path, "bad.md", "# TODO\n\n## Context\n\nShort.\n")
    results = VCF.validate_dir(tmp_path / "case-studies", tmp_path)
    assert results[str(tmp_path / "case-studies" / "good.md")] == []
    assert results[str(tmp_path / "case-studies" / "bad.md")]
    assert VCF.main([str(tmp_path / "case-studies"), "--repo", str(tmp_path)]) == 1
    assert "case studies checked: 2" in capsys.readouterr().out


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
