import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from breadcrumb_path_validate import (  # noqa: E402
    build_report, check_route, extract_routes, main,
)

HOME = {"name": "Home", "url": "/"}
GOOD = {"label": "Retrieval eval", "slug": "w330", "items": [
    {"name": "Home", "url": "/"},
    {"name": "Evals", "url": "/evals/"},
    {"name": "Retrieval eval", "url": "/evals/retrieval/"},
    {"name": "Wave 330", "url": "/evals/retrieval/w330/"},
]}


def test_good_route_no_issues():
    assert check_route(GOOD, HOME) == []


def test_first_crumb_must_be_home():
    bad = {**GOOD, "items": GOOD["items"][1:]}
    assert any("first crumb must be home" in i for i in check_route(bad, HOME))


def test_child_rule():
    bad = {**GOOD, "items": [
        {"name": "Home", "url": "/"},
        {"name": "Evals", "url": "/evals/"},
        {"name": "Other", "url": "/other/page/"},
    ]}
    assert any("is not a child of" in i for i in check_route(bad, HOME))


def test_last_slug_must_match_canonical():
    bad = {**GOOD, "slug": "w331"}
    assert any("last crumb slug" in i for i in check_route(bad, HOME))
    assert check_route({**GOOD, "slug": "w330"}) == []


def test_duplicate_and_empty_crumbs():
    dup = {**GOOD, "items": GOOD["items"] + [{"name": "Again", "url": "/evals/"}]}
    assert any("duplicate crumb url" in i for i in check_route(dup, HOME))
    assert check_route({**GOOD, "items": []}) == ["Retrieval eval: empty breadcrumb trail"]
    assert check_route({"label": "x"}) == ["x: missing items/breadcrumbs list"]
    assert any("missing name" in i for i in check_route(
        {**GOOD, "items": [{"url": "/"}]}, HOME))


def test_extract_routes_shapes():
    assert extract_routes([{"label": "a"}])[0] == [{"label": "a"}]
    routes, home, error = extract_routes({"home": HOME, "routes": [{"label": "a"}]})
    assert routes == [{"label": "a"}] and home == HOME and error is None
    assert extract_routes({"url": "x"})[2] and extract_routes("x")[2]


def _write(tmp_path, payload):
    src = tmp_path / "routes.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    src = _write(tmp_path, {"home": HOME, "routes": [GOOD]})
    assert main([str(src)]) == 0
    capsys.readouterr()  # drain human output from the first run
    assert main([str(src), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/breadcrumb-path/v1"
    assert report["route_count"] == 1 and report["issue_count"] == 0
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["route_count"] == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"routes": [{**GOOD, "slug": "wrong"}]}))]) == 1


def test_build_report_counts():
    report = build_report([GOOD, {"label": "x", "items": []}], HOME)
    assert report["route_count"] == 2 and report["issue_count"] == 1
