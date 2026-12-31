"""Wave 261 pins — scripts/case_study_metric_table_cli.py.

case-study metric comparison table: intersection columns, --metric pinning
(T1 em dash), bold-best with direction law (T2 tie), InputLaw rc2 (missing
explicit file / bad explicit JSON; auto-scan bad JSON skipped not failed),
label sanitization + collision (T3) + number formatting + determinism.
Tiny tmp_path fixtures only; never touches the real runs/ corpus.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import case_study_metric_table_cli as cmt  # noqa: E402


def _mk(repo: Path, name: str, doc: dict, fname: str = "results.json") -> Path:
    d = repo / "runs" / name
    d.mkdir(parents=True)
    p = d / fname
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_intersection_and_bold_best_direction(tmp_path, capsys):
    _mk(tmp_path, "a", {"study": "Alpha", "accuracy": 0.9, "loss": 0.2, "only_a": 1})
    _mk(tmp_path, "b", {"study": "Beta", "accuracy": 0.8, "loss": 0.1, "only_b": 2})
    assert cmt.main(["--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    # intersection = accuracy, loss (only_* excluded); sorted columns
    assert "| case study | accuracy | loss |" in out
    # higher-better bolds 0.9; lower-better keyword 'loss' bolds 0.1
    assert "**0.9**" in out and "0.8" in out
    assert "**0.1**" in out and "0.2" in out
    assert "Alpha" in out and "Beta" in out
    assert "only_a" not in out and "only_b" not in out


def test_metric_pinning_missing_cells_em_dash(tmp_path, capsys):
    _mk(tmp_path, "a", {"study": "Alpha", "score": 1.5})
    _mk(tmp_path, "b", {"study": "Beta", "score": 2.0, "n_cases": 40})
    assert cmt.main(["--repo", str(tmp_path),
                     "--metric", "score", "--metric", "n_cases"]) == 0
    out = capsys.readouterr().out
    assert "| case study | n_cases | score |" in out  # sorted columns
    assert "| Alpha | — | 1.5 |" in out               # T1 em dash + no bold
    assert "| Beta | **40** | **2** |" in out         # best cells bolded
    assert "metric_missing_cell: n_cases absent from 1 file(s): Alpha" in out


def test_tie_bold_all_with_advisory(tmp_path, capsys):
    _mk(tmp_path, "a", {"study": "Alpha", "f1": 0.75})
    _mk(tmp_path, "b", {"study": "Beta", "f1": 0.75})
    assert cmt.main(["--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.count("**0.75**") == 2  # T2: bold all tied cells
    assert "best_value_tie" in out


def test_input_laws_and_bad_json(tmp_path, capsys):
    # missing explicit file -> rc2
    assert cmt.main(["--repo", str(tmp_path), "--run", "runs/nope/results.json"]) == 2
    _mk(tmp_path, "bad", {"score": 1})
    (tmp_path / "runs" / "bad" / "results.json").write_text("{not json", encoding="utf-8")
    # explicit bad JSON -> rc2
    assert cmt.main(["--repo", str(tmp_path), "--run", "runs/bad/results.json"]) == 2
    # auto-scan: bad file skipped with census counter, good file renders
    _mk(tmp_path, "good", {"study": "Good", "score": 3.0})
    assert cmt.main(["--repo", str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == cmt.OUT_SCHEMA
    assert payload["census"]["files"] == 1
    assert payload["census"]["auto_skipped_bad_json"] == 1
    assert payload["census"]["columns"] == 1


def test_label_collision_sanitization_format_determinism(tmp_path, capsys):
    _mk(tmp_path, "x1", {"study": "Same | Name\nline", "val": 3.0})
    _mk(tmp_path, "x2", {"study": "Same | Name\nline", "val": 2.5000})
    assert cmt.main(["--repo", str(tmp_path), "--no-best"]) == 0
    out = capsys.readouterr().out
    assert "Same \\| Name line (2)" in out  # pipe escaped, newline flattened, T3 suffix
    assert "label_collision" in out
    assert "| Same \\| Name line | 3 |" in out  # int-valued bare, pipe escaped
    assert "| 2.5 |" in out                     # trailing zeros stripped
    assert "**" not in out                      # --no-best kills bolding
    capsys.readouterr()
    assert cmt.main(["--repo", str(tmp_path), "--no-best"]) == 0
    assert capsys.readouterr().out == out  # byte-identical rerun
