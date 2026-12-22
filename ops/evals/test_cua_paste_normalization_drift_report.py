"""W290 pins for the CUA paste-normalization drift CLI."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_paste_normalization_drift_report.py"
FIXTURE = ROOT / "ops" / "evals" / "cua_paste_normalization_drift_example.jsonl"


def _load_cli():
    spec = importlib.util.spec_from_file_location("pnd", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pnd = _load_cli()


def _write(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "in.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def run_cli(*args: str):
    return subprocess.run(
        [sys.executable, str(CLI), *args], cwd=ROOT,
        capture_output=True, text=True)


def _cen(lines):
    with tempfile.TemporaryDirectory() as td:
        p = _write(Path(td), lines)
        return pnd.build_cen(pnd.load_records(p))


PASS_FIX = [
    '{"record_id": "p1", "source_id": "tt", "checks": '
    '[{"kind": "whitespace", "source": "ok", "expected": "ok", '
    '"pasted": "ok"}, {"kind": "newline", "source": "ok", '
    '"expected": "ok", "pasted": "ok"}, {"kind": "unicode", '
    '"source": "ok", "expected": "ok", "pasted": "ok"}, '
    '{"kind": "mangled", "source": "ok", "expected": "ok", '
    '"pasted": "ok"}]}',
]


def test_determinism_and_rc3_verdict(tmp_path):
    r1 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "t1.md"))
    r2 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "t2.md"))
    assert r1.returncode == r2.returncode == 3  # FAIL verdict by design
    assert (tmp_path / "t1.md").read_text() == (tmp_path / "t2.md").read_text()


def test_fixture_math():
    cen = _cen(FIXTURE.read_text().splitlines())
    assert cen["n_records"] == 3 and cen["sources"] == [
        "plain_textarea", "rich_text_editor"]
    assert cen["overall"] == {"checks": 12, "clean": 8,
                              "clean_ratio": 0.667, "whitespace": 1,
                              "newline": 1, "unicode": 1, "mangled": 1}
    assert cen["reasons"] == [
        "r2 clean ratio 0.25 < 0.75", "r2 mangled 1 > 0"]


def test_order_and_reversed_line_parity():
    lines = FIXTURE.read_text().splitlines()
    cen = _cen(lines)
    assert [(r["source_id"], r["record_id"]) for r in cen["records"]] == [
        ("plain_textarea", "r2"), ("plain_textarea", "r3"),
        ("rich_text_editor", "r1")]
    cen_rev = _cen(lines[::-1])
    assert cen_rev["records"] == cen["records"]
    assert cen_rev["per_source"] == cen["per_source"]


def test_classify_precedence_and_nbsp_law():
    # NEWLINE beats WHITESPACE: CRLF-only diff.
    assert pnd.classify({"kind": "newline", "source": "x",
                         "expected": "A\nB", "pasted": "A\r\nB"}) == \
        "newline"
    # NBSP drift classifies as WHITESPACE (str.split() treats NBSP as
    # whitespace) — ahead of UNICODE.
    assert pnd.classify({"kind": "unicode", "source": "x",
                         "expected": "a b", "pasted": "a\u00a0b"}) == \
        "whitespace"
    # Ligature -> UNICODE (NFKC equal).
    assert pnd.classify({"kind": "unicode", "source": "x",
                         "expected": "\ufb01le", "pasted": "file"}) == \
        "unicode"
    # Fullwidth forms -> UNICODE (NFKC folds compatibility chars;
    # curly quotes U+201C/D are NOT folded by NFKC -> would be MANGLED).
    assert pnd.classify({"kind": "unicode", "source": "x",
                         "expected": "\uff46\uff55\uff4c\uff4c",
                         "pasted": "full"}) == "unicode"
    # Content lost -> MANGLED.
    assert pnd.classify({"kind": "mangled", "source": "x",
                         "expected": "Total $42", "pasted": "Total"}) == \
        "mangled"
    # Identical -> CLEAN even when kind says otherwise (kind = metadata).
    assert pnd.classify({"kind": "mangled", "source": "x",
                         "expected": "plain", "pasted": "plain"}) == \
        "clean"


def test_budget_boundary():
    lines = ['{"record_id": "q1", "source_id": "tt", "checks": ['
             '{"kind": "whitespace", "source": "a", "expected": "a", '
             '"pasted": "a"}, {"kind": "newline", "source": "b", '
             '"expected": "b", "pasted": "b"}, {"kind": "unicode", '
             '"source": "c", "expected": "c", "pasted": "c"}, '
             '{"kind": "whitespace", "source": "d\\t\\te", '
             '"expected": "d e", "pasted": "d  e"}]}']
    cen = _cen(lines)
    r = cen["records"][0]
    # clean_ratio exactly 0.75 (boundary PASS) with ws drift tolerated
    assert r["clean_ratio"] == 0.75 and r["whitespace"] == 1
    assert r["mangled"] == 0 and r["within_budget"] is True
    # one mangled flips it even at ratio 1.0.
    lines2 = ['{"record_id": "q2", "source_id": "tt", "checks": ['
              '{"kind": "whitespace", "source": "a", "expected": "a", '
              '"pasted": "a"}, {"kind": "newline", "source": "b", '
              '"expected": "b", "pasted": "b"}, {"kind": "unicode", '
              '"source": "c", "expected": "c", "pasted": "c"}, '
              '{"kind": "mangled", "source": "d", "expected": "de", '
              '"pasted": "d"}]}']
    cen2 = _cen(lines2)
    assert cen2["records"][0]["mangled"] == 1
    assert cen2["records"][0]["clean_ratio"] == 0.75
    assert cen2["records"][0]["within_budget"] is False


def test_gate_fires_and_precedence(tmp_path):
    r = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g1.md"),
                "--fail-on-clean-ratio", "0.5")
    assert r.returncode == 4  # gate (r2 0.25 < 0.5) precedes rc 3
    assert "rc 4" in r.stderr and "r2=0.25" in r.stderr
    r2 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g2.md"),
                 "--fail-on-clean-ratio", "0.25")
    assert r2.returncode == 3  # r2 == 0.25 not < 0.25 -> strict non-fire
    pf = _write(tmp_path, PASS_FIX)
    r3 = run_cli("--in", str(pf), "--out", str(tmp_path / "g3.md"),
                 "--fail-on-clean-ratio", "1.5")
    assert r3.returncode == 4  # gate precedes the PASS rc 0
    r4 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g4.md"),
                 "--fail-on-clean-ratio", "-1")
    assert r4.returncode == 3 and "rc 3" in r4.stderr


def test_validation_rc3_families(tmp_path):
    good = ('{"record_id": "v", "source_id": "s", "checks": '
            '[{"kind": "whitespace", "source": "a", "expected": "a", '
            '"pasted": "a"}]}')
    bad_lines = [
        "{",  # bad JSON
        '{"record_id": "", "source_id": "s", "checks": '
        '[{"kind": "whitespace", "source": "a", "expected": "a", '
        '"pasted": "a"}]}',
        '{"record_id": "e", "source_id": "", "checks": '
        '[{"kind": "whitespace", "source": "a", "expected": "a", '
        '"pasted": "a"}]}',
        '{"record_id": "f", "source_id": "s", "checks": []}',
        '{"record_id": "g", "source_id": "s", "checks": '
        '[{"kind": "format", "source": "a", "expected": "a", '
        '"pasted": "a"}]}',
        '{"record_id": "h", "source_id": "s", "checks": '
        '[{"kind": "whitespace", "source": "a", "expected": "a", '
        '"pasted": 7}]}',
        '{"record_id": "i", "source_id": "s", "checks": '
        '[{"kind": "whitespace", "source": "a", "expected": "a"}]}',
    ]
    for bl in bad_lines:
        p = _write(tmp_path, [bl])
        r = run_cli("--in", str(p), "--out", str(tmp_path / "o.md"))
        assert r.returncode == 3, bl
    # duplicate record_id family
    p = _write(tmp_path, [good, good])
    r = run_cli("--in", str(p), "--out", str(tmp_path / "o.md"))
    assert r.returncode == 3 and "duplicate" in r.stderr


def test_envelope_and_md_sha(tmp_path):
    out = tmp_path / "r.md"
    env = tmp_path / "r.json"
    r = run_cli("--in", str(FIXTURE), "--out", str(out),
                "--json", str(env))
    assert r.returncode == 3
    d = json.loads(env.read_text(encoding="utf-8"))
    assert d["schema"] == "l3-portfolio/paste-normalization-drift/v1"
    assert d["verdict"] == "FAIL"
    assert d["md_sha256"] == hashlib.sha256(
        out.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    assert d["overall"]["clean_ratio"] == 0.667
    assert d["per_source"]["rich_text_editor"]["all_within"] is True
    assert d["per_source"]["plain_textarea"]["all_within"] is False


def test_zero_http_and_md_content(tmp_path):
    md_path = tmp_path / "z.md"
    r = run_cli("--in", str(FIXTURE), "--out", str(md_path))
    assert r.returncode == 3
    md = md_path.read_text(encoding="utf-8")
    assert "://" not in md  # ZERO-HTTP law
    assert "VERDICT: FAIL" in md
    assert "r2 clean ratio 0.25 < 0.75" in md
    assert "| r1 | rich_text_editor | 4 | 3 | 75.0% | 1 | 0 | 0 | 0 " \
           "| yes |" in md
    assert "| plain_textarea | 2 | 8 | 5 | 62.5% | 0 | 1 | 1 | 1 | NO |" \
        in md
    assert "- **r2** (plain_textarea): clean ratio 25.0% vs min 75.0%; " \
           "1 mangled check(s)." in md
    assert "overall clean ratio 66.7% (8/12)" in md


def test_clean_ratio_rounding():
    lines = ['{"record_id": "w1", "source_id": "tt", "checks": ['
             '{"kind": "whitespace", "source": "a", "expected": "a", '
             '"pasted": "a"}, {"kind": "newline", "source": "b", '
             '"expected": "b", "pasted": "bb"}, {"kind": "unicode", '
             '"source": "c", "expected": "c", "pasted": "cc"}]}']
    cen = _cen(lines)
    # 1/3 -> 0.333
    assert cen["records"][0]["clean_ratio"] == 0.333
