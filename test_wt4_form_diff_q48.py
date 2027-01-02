import pytest

from wt4_form_diff_q48 import diff_forms, normalize_value, verify_forms


def test_exact_and_whitespace_canonicalization():
    result = diff_forms({"name": "  Jane   Doe ", "email": "jane@example.com"},
                        {"name": "Jane Doe", "email": "jane@example.com"})
    assert result["ok"] and result["accuracy"] == 1.0
    assert result["fields"]["name"]["status"] == "ok"
    assert normalize_value("  A\t B  ") == "A B"


def test_numeric_bool_and_case_rules():
    assert diff_forms({"age": "42", "subscribe": "yes"},
                      {"age": 42, "subscribe": True})["ok"]
    assert diff_forms({"age": "42.5"}, {"age": 42.5})["ok"]
    assert not diff_forms({"age": "43"}, {"age": 42})["ok"]
    assert not diff_forms({"city": "PARIS"}, {"city": "Paris"})["ok"]
    assert diff_forms({"city": "PARIS"}, {"city": "Paris"},
                      rules={"city": {"case_insensitive": True}})["ok"]


def test_missing_extra_and_empty():
    result = diff_forms({"name": "Jane", "nickname": "JD"},
                        {"name": "Jane", "email": "jane@example.com",
                         "notes": ""})
    assert result["missing"] == ["email"] and result["extra"] == ["nickname"]
    assert not result["ok"]  # missing fails even non-strict
    assert diff_forms({"name": "Jane", "nickname": "JD"},
                      {"name": "Jane"})["ok"]  # extras tolerated non-strict
    assert not diff_forms({"name": "Jane", "nickname": "JD"},
                          {"name": "Jane"}, strict=True)["ok"]
    assert diff_forms({"notes": None}, {"notes": ""})["ok"]
    assert diff_forms({}, {"notes": ""})["ok"]  # empty expected not required
    with pytest.raises(ValueError):
        diff_forms([], {})


def test_batch_report():
    entries, report = verify_forms([
        {"id": "ok1", "submitted": {"age": "30"}, "expected": {"age": 30}},
        ({"age": "31"}, {"age": 30}),
    ])
    assert report["cases"] == 2 and report["passed"] == 1
    assert report["mean_accuracy"] == 0.5
    assert entries[0]["id"] == "ok1" and entries[1]["id"] is None
    assert verify_forms([])[1]["mean_accuracy"] == 1.0
