"""Wave 79 pins — tools/json_repair_scorecard.py.

Targeted coverage for the structured-output JSON repair-rate scorecard:
count-derived rates (hand-checkables), the monotone repair law, the
name-ascending sort law, macro-vs-pooled means, worst-strict / largest-gain
argmin/argmax laws, Markdown scorecard structure (table rows, 1-decimal
gain law, pooled/macro callout lines), SVG accessibility laws (role=img,
aria-labelledby, shape/label-not-colour: 16 bar rects + direct % labels +
legend swatches + rotated mode names), deterministic bytes, tmp_path
roundtrip idempotence, and the CLI contract.
"""
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "json_repair_scorecard.py"


def _load():
    spec = importlib.util.spec_from_file_location("json_repair_scorecard", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


JRS = _load()
SUMMARY = JRS.build_summary()
MD = JRS.render_markdown(SUMMARY)
SVG = JRS.render_svg()
BY_NAME = {r["name"]: r for r in SUMMARY["modes"]}


# ------------------------------------------------------------------- maths


def test_rates_derive_from_counts_hand_checkables():
    assert BY_NAME["code-fences"]["strict_rate"] == pytest.approx(70 / 120)
    assert BY_NAME["code-fences"]["repaired_rate"] == 1.0
    assert BY_NAME["truncated-output"]["strict_rate"] == pytest.approx(33 / 76)
    assert BY_NAME["truncated-output"]["repaired_rate"] == pytest.approx(54 / 76)
    for r in SUMMARY["modes"]:
        assert r["strict_rate"] == pytest.approx(r["strict_pass"] / r["n"])
        assert r["repaired_rate"] == pytest.approx(r["repaired_pass"] / r["n"])
        assert r["gain"] == pytest.approx(r["repaired_rate"] - r["strict_rate"])


def test_monotone_repair_law():
    for r in SUMMARY["modes"]:
        assert r["repaired_rate"] >= r["strict_rate"]   # superset law
        assert r["gain"] >= 0.0


def test_counts_out_of_range_raise(monkeypatch):
    bad = [("bad-mode", 10, 11, 5)]
    monkeypatch.setattr(JRS, "SYNTHETIC_MODES", bad)
    with pytest.raises(ValueError, match="out of"):
        JRS.mode_records()


def test_sort_law_name_ascending():
    names = [r["name"] for r in SUMMARY["modes"]]
    assert names == sorted(names)
    assert names[0] == "code-fences" and names[-1] == "unescaped-newlines"


def test_macro_vs_pooled_means():
    m = SUMMARY["means"]
    assert m["macro_strict"] == pytest.approx(0.665681, abs=1e-5)
    assert m["macro_repaired"] == pytest.approx(0.940511, abs=1e-5)
    assert m["pooled_strict"] == pytest.approx(634 / 940)
    assert m["pooled_repaired"] == pytest.approx(897 / 940)
    assert m["macro_gain"] == pytest.approx(0.274830, abs=1e-5)
    # the two laws are reported separately and are NOT equal on this census
    assert abs(m["macro_strict"] - m["pooled_strict"]) > 0.005
    assert abs(m["macro_repaired"] - m["pooled_repaired"]) > 0.005


def test_argmin_argmax_laws():
    assert SUMMARY["worst_strict_mode"] == "truncated-output"
    assert SUMMARY["largest_gain_mode"] == "code-fences"
    assert BY_NAME["code-fences"]["gain"] == pytest.approx(5 / 12)
    assert SUMMARY["census"] == {"modes": 8, "samples": 940}


def test_envelope_schema_and_determinism():
    assert SUMMARY["schema"] == JRS.SCHEMA
    assert set(SUMMARY) >= {"census", "modes", "means", "laws",
                            "worst_strict_mode", "largest_gain_mode"}
    assert len(SUMMARY["laws"]) == 6
    a = json.dumps(JRS.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    b = json.dumps(JRS.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    assert a == b  # no clock, no RNG in the envelope


# ---------------------------------------------------------------- markdown


def test_markdown_scorecard_laws():
    lines = MD.splitlines()
    assert lines[0] == "# JSON Repair Scorecard — strict vs repaired extraction"
    table = [ln for ln in lines if ln.startswith("| ") and "---" not in ln]
    header, data = table[0], table[1:]
    assert "Failure mode" in header and "Gain (pp)" in header
    assert len(data) == 8
    names = [ln.split("|")[1].strip() for ln in data]
    assert names == sorted(names)                      # sort law in MD too
    row = next(ln for ln in data if ln.startswith("| code-fences "))
    assert "| 120 | 58.3 | 100.0 | 41.7 |" in row      # 1-decimal law
    assert "**Pooled** (n=940)" in MD and "(634 parsed)" in MD
    assert "**Macro**" in MD and "66.6%" in MD
    assert "**Worst strict**: truncated-output" in MD
    assert "**Largest repair gain**: code-fences" in MD
    assert JRS.render_markdown(JRS.build_summary()) == MD  # deterministic


# --------------------------------------------------------------------- SVG


def test_svg_accessibility_laws():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="jsr-title jsr-desc"' in SVG
    assert '<title id="jsr-title">' in SVG
    assert '<desc id="jsr-desc">' in SVG
    desc = SVG.split('<desc id="jsr-desc">')[1].split("</desc>")[0]
    for r in SUMMARY["modes"]:
        assert r["name"] in desc
    assert "Pooled strict 67.4%" in desc
    assert "pooled repaired 95.4%" in desc


def test_svg_labels_not_colour_alone():
    # 16 bar rects (8 strict + 8 repaired), each with a direct % label
    assert SVG.count('width="30"') == 16
    assert SVG.count("<title>") == 16                  # per-bar tooltips
    assert ">58%<" in SVG and ">100%<" in SVG          # code-fences pair
    assert ">43%<" in SVG and ">71%<" in SVG           # truncated pair
    for grid in ("0%", "25%", "50%", "75%"):
        assert f">{grid}<" in SVG
    assert "strict parse" in SVG and "repaired parse" in SVG
    assert 'width="12" height="12"' in SVG             # legend swatches


def test_svg_mode_names_and_footer():
    assert SVG.count('rotate(-24') == 8                # one label per mode
    for name in BY_NAME:
        assert f">{name}</text>" in SVG
    assert "worst strict: truncated-output" in SVG
    assert "largest gain: code-fences (+41.7 pp)" in SVG
    assert "8 modes, 940 samples" in SVG
    assert JRS.render_svg() == SVG                     # deterministic


# -------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = JRS.write_artifacts(tmp_path / "run")
    assert paths["json"].exists() and paths["svg"].exists() and paths["md"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == JRS.SCHEMA
    assert paths["svg"].read_text(encoding="utf-8") == SVG
    assert paths["md"].read_text(encoding="utf-8") == MD
    again = JRS.write_artifacts(tmp_path / "run")
    for key in ("json", "svg", "md"):
        assert again[key].read_bytes() == paths[key].read_bytes()


def test_main_cli(tmp_path, capsys):
    rc = JRS.main(["--out-dir", str(tmp_path / "cli")])
    assert rc == 0
    assert (tmp_path / "cli" / "json_repair_scorecard.json").exists()
    assert (tmp_path / "cli" / "json_repair_scorecard.svg").exists()
    assert (tmp_path / "cli" / "json_repair_scorecard.md").exists()
    out = capsys.readouterr().out
    assert "JSON-REPAIR: modes=8 samples=940" in out
    assert "worst=truncated-output largest_gain=code-fences" in out

    rc = JRS.main(["--out-dir", str(tmp_path / "cli"), "--json"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == JRS.SCHEMA
    assert JRS.RUN_DIR == REPO / "runs" / "json-repair-scorecard"