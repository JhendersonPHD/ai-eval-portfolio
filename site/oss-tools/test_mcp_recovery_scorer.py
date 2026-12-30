import json
import sys
from pathlib import Path

import pytest

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import mcp_recovery_scorer as mrs  # noqa: E402


def _ep(*attempts, task_id="t"):
    return {"task_id": task_id, "attempts": list(attempts)}


def test_mixed_episodes_rates():
    r = mrs.score_episodes([
        _ep({"ok": True}),
        _ep({"ok": False, "error_kind": "schema"}, {"ok": True}),
        _ep({"ok": False, "error_kind": "schema"}, {"ok": False, "error_kind": "schema"}),
        _ep({"ok": False, "error_kind": "timeout"}, {"ok": True}),
    ])
    assert r["total"] == 4 and r["first_try_success"] == 1
    assert r["first_try_success_rate"] == 0.25
    assert r["eventual_success"] == 3 and r["eventual_success_rate"] == 0.75
    assert r["recovered"] == 2 and r["recovery_rate"] == round(2 / 3, 4)
    assert r["schema_first_errors"] == 2 and r["schema_recovered"] == 1
    assert r["schema_recovery_rate"] == 0.5
    assert r["retried"] == 3 and r["retry_rate"] == 0.75
    assert r["mean_attempts"] == round(7 / 4, 4)
    assert r["per_error_kind"]["schema"] == {"count": 2, "recovered": 1, "recovery_rate": 0.5}
    assert r["per_error_kind"]["timeout"] == {"count": 1, "recovered": 1, "recovery_rate": 1.0}


def test_empty_input_all_zero_rates():
    r = mrs.score_episodes([])
    assert r["total"] == 0 and r["first_try_success_rate"] == 0.0
    assert r["recovery_rate"] == 0.0 and r["schema_recovery_rate"] == 0.0
    assert r["mean_attempts"] == 0.0 and r["per_error_kind"] == {}


def test_max_attempts_truncates_late_success():
    ep = _ep({"ok": False, "error_kind": "server"}, {"ok": False, "error_kind": "server"},
             {"ok": False, "error_kind": "server"}, {"ok": True})
    assert mrs.score_episodes([ep], max_attempts=3)["eventual_success"] == 0
    assert mrs.score_episodes([ep], max_attempts=4)["eventual_success"] == 1
    with pytest.raises(ValueError):
        mrs.score_episodes([ep], max_attempts=0)


def test_validation_errors():
    with pytest.raises(ValueError, match=r"episodes\[0\]\.attempts"):
        mrs.score_episodes([{"task_id": "x", "attempts": []}])
    with pytest.raises(ValueError, match="error_kind"):
        mrs.score_episodes([_ep({"ok": False, "error_kind": "weird"})])
    with pytest.raises(ValueError, match="error_kind"):
        mrs.score_episodes([_ep({"ok": False})])
    with pytest.raises(ValueError, match="not an object"):
        mrs.score_episodes(["nope"])
    with pytest.raises(ValueError, match="must be a list"):
        mrs.score_episodes({"episodes": []})


def test_success_attempt_error_kind_ignored_and_load_shapes():
    assert mrs.score_episodes([_ep({"ok": True, "error_kind": "bogus"})])["first_try_success"] == 1
    assert mrs.load_episodes({"episodes": []}) == []
    with pytest.raises(ValueError):
        mrs.load_episodes({"tasks": []})


def test_cli_demo_and_file(tmp_path, capsys):
    assert mrs.main(["--demo", "--json"]) == 0
    demo = json.loads(capsys.readouterr().out)
    assert demo["total"] == 5 and demo["schema_recovery_rate"] == 1.0
    assert demo["per_error_kind"]["unknown_tool"]["recovery_rate"] == 0.0
    f = tmp_path / "eps.json"
    f.write_text(json.dumps([_ep({"ok": True})]))
    assert mrs.main(["--input", str(f)]) == 0
    assert "episodes=1 first_try=1.0" in capsys.readouterr().out
    assert mrs.main(["--input", str(tmp_path / "missing.json")]) == 2
