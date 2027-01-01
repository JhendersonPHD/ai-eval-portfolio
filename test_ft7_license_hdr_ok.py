import pytest

from ft7_license_hdr_ok import (
    LicenseHdrError,
    check_file,
    check_header,
    extract_tag,
    normalize_tag,
    render_markdown,
    scan_folder,
)

MIT = "# SPDX-License-Identifier: MIT\nprint('hi')\n"


def codes(result):
    return {i["code"] for i in result["issues"]}


def test_normalize_and_extract():
    assert normalize_tag("MIT License") == {"key": "MIT", "label": "MIT License",
                                            "known": True, "oss": True}
    assert normalize_tag("Apache 2.0")["key"] == "Apache-2.0"
    assert normalize_tag("GPLv3")["key"] == "GPL-3.0-only"
    assert normalize_tag("Proprietary")["oss"] is False
    assert normalize_tag("Some Weird License")["known"] is False
    assert extract_tag(MIT)["key"] == "MIT"
    assert extract_tag("// License: Apache-2.0\ncode")["key"] == "Apache-2.0"
    assert extract_tag("Released under the MIT License.\n")["key"] == "MIT"
    assert extract_tag("print('no header')") is None
    assert extract_tag("\n" * 31 + "# SPDX-License-Identifier: MIT") is None


def test_check_header_rules():
    assert codes(check_header("# SPDX-License-Identifier: Proprietary\n")) == {"not_oss", "not_allowed"}
    assert codes(check_header("print('x')")) == {"missing_tag"}
    assert codes(check_header("# SPDX-License-Identifier: Weird-1.0\n")) == {"unknown_tag", "not_oss", "not_allowed"}
    assert codes(check_header(MIT, allowed_licenses=["Apache-2.0"])) == {"not_allowed"}
    assert check_header("# SPDX-License-Identifier: Proprietary\n", require_oss=False,
                        allowed_licenses=["Proprietary"])["ok"] is True
    with pytest.raises(LicenseHdrError):
        check_header(MIT, max_header_lines=0)


def test_scan_folder(tmp_path):
    (tmp_path / "good.py").write_text(MIT, encoding="utf-8")
    (tmp_path / "bad.py").write_text("print('untagged')\n", encoding="utf-8")
    (tmp_path / "skip.txt").write_text("not a source file", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "cached.py").write_text("print('x')\n", encoding="utf-8")
    report = scan_folder(tmp_path)
    assert report["checked"] == 2 and report["ok"] is False
    assert report["missing"] == [str(tmp_path / "bad.py")]
    assert scan_folder(tmp_path, require_all=False)["ok"] is True
    assert "bad.py" in render_markdown(report)
    with pytest.raises(LicenseHdrError):
        scan_folder(tmp_path / "good.py")


def test_empty_folder_and_check_file(tmp_path):
    (tmp_path / "notes.txt").write_text("hi", encoding="utf-8")
    report = scan_folder(tmp_path)
    assert report["checked"] == 0 and report["ok"] is False
    assert report["issues"][0]["code"] == "no_source_files"
    path = tmp_path / "good.py"
    path.write_text(MIT, encoding="utf-8")
    assert check_file(path)["ok"] is True
    assert check_file(path)["path"] == str(path)
    assert "MIT" in render_markdown(check_file(path))
    with pytest.raises(LicenseHdrError):
        check_file(tmp_path / "missing.py")
