"""Wave 262 pins — scripts/eval_fixture_schema_summary_cli.py.

Field-presence schema summary: required/optional at the 100% JSON-Schema
inference law (and the --required-pct override), S1 type-mismatch advisory,
cohorting by --cohort DOT.PATH with the <none> bucket, S2 schema_marker_split
+ nested --max-depth walking, InputLaw rc2 (bad root / zero inputs / explicit
bad JSON; auto-scan bad JSON skipped not failed) + byte-determinism.
Tiny tmp_path fixtures only; never touches the real runs/ corpus.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import eval_fixture_schema_summary_cli as efs  # noqa: E402


def _mk(repo: Path, name: str, doc: dict, fname: str = "results.json") -> Path:
    d = repo / "runs" / name
    d.mkdir(parents=True)
    p = d / fname
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_required_optional_100_percent_law(tmp_path, capsys):
    _mk(tmp_path, "a", {"study": "Alpha", "seed": 7, "only_a": 1})
    _mk(tmp_path, "b", {"study": "Beta", "seed": 8})
    assert efs.main(["--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    # study+seed present in both -> required; only_a in 1/2 -> optional 50.0
    assert "| seed | 2/2 | 100.0 | required | integer |" in out
    assert "| study | 2/2 | 100.0 | required | string |" in out
    assert "| only_a | 1/2 | 50.0 | optional | integer |" in out
    assert "Required (2): seed, study" in out
    assert "## Cohort: all (2 files)" in out
    # single cohort over distinct schema-less files -> no S2 (no markers)
    assert "schema_marker_split" not in out


def test_required_pct_threshold_and_type_mismatch(tmp_path, capsys):
    _mk(tmp_path, "a", {"schema": "s/1", "score": 0.5, "tag": "x"})
    _mk(tmp_path, "b", {"schema": "s/1", "score": 1, "tag": "y"})
    _mk(tmp_path, "c", {"schema": "s/1", "score": 2})
    assert efs.main(["--repo", str(tmp_path), "--required-pct", "66.6",
                     "--fixture", "runs/a/results.json",
                     "--fixture", "runs/b/results.json",
                     "--fixture", "runs/c/results.json"]) == 0
    out = capsys.readouterr().out
    # score 3/3, tag 2/3=66.7 >= 66.6 -> required; schema -> required
    assert "| tag | 3/3 | 100.0 | required |" not in out
    assert "| tag | 2/3 | 66.7 | required | string |" in out
    # score int+number -> S1 advisory, types joined '+'
    assert "| score | 3/3 | 100.0 | required | integer+number |" in out
    assert "type_mismatch [all]: score appears as integer+number in 3 file(s)" in out
    # markers all identical -> S2 must NOT fire
    assert "schema_marker_split" not in out


def test_cohort_split_and_none_bucket(tmp_path, capsys):
    _mk(tmp_path, "a", {"study": "A", "verdict": "pass", "n": 1})
    _mk(tmp_path, "b", {"study": "A", "verdict": "pass", "n": 2})
    _mk(tmp_path, "c", {"study": "B", "verdict": "fail", "n": 3})
    _mk(tmp_path, "d", {"verdict": "fail"})  # no study -> <none> bucket
    assert efs.main(["--repo", str(tmp_path), "--cohort", "study"]) == 0
    out = capsys.readouterr().out
    assert "## Cohort: A (2 files)" in out
    assert "## Cohort: B (1 files)" in out
    assert "## Cohort: <none> (1 files)" in out
    # per-cohort: n is required only in A (2/2) and B alone (1/1)
    assert "| n | 2/2 | 100.0 | required | integer |" in out
    # cohorting -> S2 suppressed (multi-cohort)
    assert "schema_marker_split" not in out
    assert "- [all]:" not in out


def test_max_depth_nested_and_schema_marker_split(tmp_path, capsys):
    _mk(tmp_path, "a", {"schema": "s/1", "headline": {"acc": 0.9,
                 "sub": {"deep": 1}}, "rows": [{"x": 1}]})
    _mk(tmp_path, "b", {"schema": "s/2", "headline": {"acc": 0.8}, "rows": []})
    assert efs.main(["--repo", str(tmp_path), "--max-depth", "2"]) == 0
    out = capsys.readouterr().out
    # arrays are leaf 'array', never recursed (rows[].x invisible)
    # depth 2: headline + its children seen; headline.sub.deep (3 segs) not walked
    assert "| headline | 2/2 | 100.0 | required | object |" in out
    assert "| headline.acc | 2/2 | 100.0 | required | number |" in out
    assert "| headline.sub | 1/2 | 50.0 | optional | object |" in out
    assert "headline.sub.deep" not in out
    assert "| rows | 2/2 | 100.0 | required | array |" in out
    # 2 distinct schema markers, single cohort -> S2 fires
    assert "schema_marker_split [all]: 2 distinct schema markers" in out

def test_input_laws_bad_json_and_determinism(tmp_path, capsys):
    assert efs.main(["--repo", str(tmp_path / "nope")]) == 2
    assert efs.main(["--repo", str(tmp_path)]) == 2  # zero inputs
    _mk(tmp_path, "bad", {"score": 1})
    (tmp_path / "runs" / "bad" / "results.json").write_text("{oops", encoding="utf-8")
    assert efs.main(["--repo", str(tmp_path), "--fixture", "runs/bad/results.json"]) == 2
    # auto-scan: bad JSON skipped with counter, not a hard fail
    _mk(tmp_path, "ok", {"schema": "s/1", "score": 0.5})
    assert efs.main(["--repo", str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/eval-fixture-schema-summary/v1"
    assert payload["census"]["files"] == 1
    assert payload["census"]["skipped_bad_json"] == 1
    assert payload["selection"]["auto_scan"] is True
    assert [c["name"] for c in payload["cohorts"]] == ["all"]
    # determinism: byte-identical re-run
    a = efs.main(["--repo", str(tmp_path)])
    md_a = capsys.readouterr().out
    b = efs.main(["--repo", str(tmp_path)])
    assert a == b == 0 and md_a == capsys.readouterr().out
