import pytest

from ft7_repo_license_chk import (
    LicenseChkError,
    check_entries,
    check_entry,
    check_source_file,
    extract_header_license,
    normalize_license,
    render_header,
    render_markdown,
    scan_directory,
)

GOOD = {"id": "eval-poster", "license": "MIT", "license_file": "LICENSE",
        "header_license": "MIT"}


def codes(result):
    return {i["code"] for i in result["issues"]}


def test_normalize_license_aliases_and_unknown():
    assert normalize_license("apache2") == {"key": "apache-2.0",
                                            "label": "Apache-2.0", "known": True}
    assert normalize_license("GPLv3")["key"] == "gpl-3.0"
    unknown = normalize_license("CC-BY-4.0")
    assert unknown["known"] is False and unknown["key"] == "cc-by-4-0"
    with pytest.raises(LicenseChkError):
        normalize_license("  ")


def test_extract_header_license_spdx_and_fallbacks():
    assert extract_header_license("# SPDX-License-Identifier: Apache-2.0\nx=1") \
        == "Apache-2.0"
    assert extract_header_license("/* License: BSD-3-Clause */") == "BSD-3-Clause"
    assert extract_header_license("Released under the MIT License.") == "MIT"
    assert extract_header_license("no license here") is None
    assert extract_header_license("x\n" * 30 + "# SPDX-License-Identifier: MIT") is None


def test_good_entry_and_missing_fields():
    assert check_entry(GOOD)["ok"] is True
    assert "missing_license" in codes(check_entry({"id": "x"}))
    assert "missing_license_file" in codes(
        check_entry({"id": "x", "license": "MIT"}))
    assert "non_oss_license" in codes(
        check_entry({**GOOD, "license": "Proprietary"}))
    assert "header_mismatch" in codes(
        check_entry({**GOOD, "header_license": "Apache-2.0"}))
    assert "missing_header" in codes(
        check_entry({**GOOD, "header_license": None}, require_header=True))
    assert "unknown_license" in codes(
        check_entry(GOOD, allowed_licenses=["Apache-2.0"]))
    assert "air_gap" in codes(check_entry({**GOOD, "id": "GlassThorn demo"}))
    assert check_entries({"entries": [GOOD]})["ok"] is True


def test_render_header_styles():
    assert render_header("mit") == "# SPDX-License-Identifier: MIT\n"
    assert render_header("Apache-2.0", style="js") == \
        "// SPDX-License-Identifier: Apache-2.0\n"
    assert render_header("ISC", style="html") == \
        "<!-- SPDX-License-Identifier: ISC -->\n"
    with pytest.raises(LicenseChkError):
        render_header("MIT", style="xml")


def test_scan_directory_and_source_file(tmp_path):
    (tmp_path / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nlicense = {text = "MIT"}\n', encoding="utf-8")
    (tmp_path / "tool.py").write_text(
        "# SPDX-License-Identifier: MIT\nprint('hi')\n", encoding="utf-8")
    (tmp_path / "bare.py").write_text("print('no header')\n", encoding="utf-8")
    report = scan_directory(tmp_path, require_header=True)
    assert report["ok"] is True
    assert report["license_files"] == ["LICENSE"]
    assert report["header_licenses"] == [{"file": "tool.py", "license": "MIT"}]
    assert check_source_file(tmp_path / "tool.py")["ok"] is True
    assert check_source_file(tmp_path / "bare.py")["ok"] is False
    assert "tool.py" in render_markdown(report)
    with pytest.raises(LicenseChkError):
        scan_directory(tmp_path / "missing")


def test_scan_directory_missing_license_file(tmp_path):
    (tmp_path / "README.md").write_text("# Demo\n\nLicense: MIT\n",
                                        encoding="utf-8")
    report = scan_directory(tmp_path)
    assert report["ok"] is False
    assert "missing_license_file" in codes(report)
    assert report["normalized"]["license"]["label"] == "MIT"
