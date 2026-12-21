"""W310 — pass_at_k_curve_svg.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only, no live-census
pins. 24 tests over the statistical + rendering laws.
"""
import hashlib
import importlib.util
import json

from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "pass_at_k_curve_svg.py"
_spec = importlib.util.spec_from_file_location("w310_pass_at_k_curve_svg", TOOL)
pcv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pcv)

main = pcv.main
compute = pcv.compute
render_svg = pcv.render_svg


def _payload(series, **kw):
    d = {"series": series}
    d.update(kw)
    return d


# ------------------------------------------------------------ scoring laws


def test_default_series_pins():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    assert res["n_series"] == 3
    assert res["n_points"] == 9
    assert res["k_values"] == [1, 3, 5]
    assert res["series"][0]["name"] == "baseline"
    assert res["series"][0]["color"] == "#4ade80"
    assert res["series"][0]["points"] == [{"k": 1, "score": 0.42},
                                          {"k": 3, "score": 0.61},
                                          {"k": 5, "score": 0.68}]


def test_palette_cycle_law():
    series = [{"name": f"s{i}", "points": [{"k": 1, "score": 0.5}]}
              for i in range(5)]
    res = compute(_payload(series))
    assert [s["color"] for s in res["series"]] == [
        "#4ade80", "#60a5fa", "#fbbf24", "#f472b6", "#4ade80"]


def test_x_order_law():
    pts = [{"k": 5, "score": 0.9}, {"k": 1, "score": 0.4},
           {"k": 3, "score": 0.7}]
    res = compute(_payload([{"name": "m", "points": pts}]))
    assert [p["k"] for p in res["series"][0]["points"]] == [1, 3, 5]
    svg = render_svg(res)
    # x = 56 / 340 / 624 for sorted k (plot_w=568, n_k=3); y = 64+(1-s)*280
    assert 'points="56.00,232.00 340.00,148.00 624.00,92.00"' in svg


def test_baseline_polyline_pin():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert 'points="56.00,226.40 340.00,173.20 624.00,153.60"' in svg


def test_grid_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert svg.count('stroke="#2a3038"') == 5
    for lbl in ("0%", "25%", "50%", "75%", "100%"):
        assert lbl in svg
    assert 'y1="344"' in svg and 'y2="344"' in svg  # score-0 gridline
    assert 'y1="64"' in svg                          # score-1 gridline


def test_marker_title_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert "<title>baseline — k=1 score=0.42</title>" in svg
    assert "<title>fine-tuned — k=5 score=0.94</title>" in svg


def test_legend_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert '<rect x="56" y="30" width="10" height="10" fill="#4ade80"/>' in svg
    assert '<rect x="216" y="30" width="10" height="10" fill="#60a5fa"/>' in svg
    assert ">prompt-tuned</text>" in svg


def test_zero_external_asset_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    for banned in ("<script", "<image", "<link", "url(", "xlink"):
        assert banned not in svg
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg


def test_a11y_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert 'role="img"' in svg
    assert 'aria-labelledby="pak-title pak-desc"' in svg
    assert '<title id="pak-title">' in svg
    assert '<desc id="pak-desc">3 series, 9 points, k = 1, 3, 5</desc>' in svg


def test_default_title_law():
    res = compute(_payload(pcv.DEFAULT_SERIES))
    svg = render_svg(res)
    assert '<title id="pak-title">Pass@k decay curves</title>' in svg


def test_single_k_center_law():
    res = compute(_payload(
        [{"name": "m", "points": [{"k": 2, "score": 0.5}]}]))
    svg = render_svg(res)
    # n_k == 1 -> x = ML + plot_w/2 = 340; y(0.5) = 64 + 140 = 204
    assert 'points="340.00,204.00"' in svg


# ------------------------------------------------------------ violation laws


def test_violations_kinds_law():
    series = [
        "oops",                                            # series_not_object
        {"name": 5, "points": [{"k": 1, "score": 0.5}]},   # name_invalid
        {"name": "a", "points": "x"},                      # points_not_list
        {"name": "b", "points": ["z",
                                 {"k": 1, "score": 0.5},
                                 {"k": True, "score": 0.5},
                                 {"k": 1, "score": "x"},
                                 {"k": 1, "score": 1.5},
                                 {"k": 1, "score": 0.5}]},
    ]
    res = compute(_payload(series))
    kinds = [v["kind"] for v in res["violations"]]
    assert set(kinds) >= {"series_not_object", "name_invalid",
                          "points_missing_or_list", "point_not_object",
                          "k_not_positive_int", "non_numeric_score",
                          "out_of_range", "duplicate_k"}
    assert kinds == sorted(kinds)


def test_non_monotonic_flag_law():
    res = compute(_payload([{"name": "m", "points": [
        {"k": 1, "score": 0.9}, {"k": 3, "score": 0.5}]}]))
    kinds = [v["kind"] for v in res["violations"]]
    assert "non_monotonic" in kinds
    assert res["n_points"] == 2  # flagged, still rendered


def test_duplicate_k_first_kept_law():
    res = compute(_payload([{"name": "m", "points": [
        {"k": 2, "score": 0.5}, {"k": 2, "score": 0.9}]}]))
    assert res["series"][0]["points"] == [{"k": 2, "score": 0.5}]
    assert res["violations"][0]["kind"] == "duplicate_k"


def test_violations_dont_block_law():
    res = compute(_payload([
        {"name": "good", "points": [{"k": 1, "score": 0.5}]},
        "junk",
    ]))
    assert res["n_series"] == 1
    assert res["n_points"] == 1
    assert res["violations"][0]["kind"] == "series_not_object"


def test_name_invalid_skips_series_law():
    res = compute(_payload([{"points": [{"k": 1, "score": 0.5}]}]))
    assert res["n_series"] == 0
    assert res["n_points"] == 0
    assert res["violations"][0]["kind"] == "name_invalid"


# ------------------------------------------------------------ CLI laws


def test_rc_laws(tmp_path):
    assert main(["--json", str(tmp_path / "nope.json")]) == 1
    p = tmp_path / "b.json"
    p.write_text("{oops", encoding="utf-8")
    assert main(["--json", str(p)]) == 1
    p = tmp_path / "s.json"
    p.write_text("[1,2]", encoding="utf-8")
    assert main(["--json", str(p)]) == 1  # top level not an object
    p = tmp_path / "s2.json"
    p.write_text("{}", encoding="utf-8")
    assert main(["--json", str(p)]) == 1  # series missing
    p = tmp_path / "s3.json"
    p.write_text('{"series": "x"}', encoding="utf-8")
    assert main(["--json", str(p)]) == 1  # series not a list


def test_empty_points_rc2(tmp_path, capsys):
    p = tmp_path / "e.json"
    p.write_text(json.dumps({"series": [{"name": "a", "points": []}]}))
    assert main(["--json", str(p)]) == 2
    out = capsys.readouterr().out
    assert "No scorable points" in out
    assert "<polyline" not in out


def test_no_json_uses_default(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "3 series, 9 points, k = 1, 3, 5" in out


def test_title_laws(tmp_path, capsys):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"title": "From payload",
                             "series": pcv.DEFAULT_SERIES}))
    assert main(["--json", str(p)]) == 0
    assert "From payload" in capsys.readouterr().out
    p2 = tmp_path / "t2.json"
    p2.write_text(json.dumps({"title": "From payload",
                              "series": pcv.DEFAULT_SERIES}))
    assert main(["--json", str(p2), "--title", "CLI wins"]) == 0
    cap = capsys.readouterr()
    assert "CLI wins" in cap.out
    assert "From payload" not in cap.out


def test_out_file_law(tmp_path, capsys):
    p = tmp_path / "k.svg"
    assert main(["--out", str(p)]) == 0
    assert capsys.readouterr().out == ""
    text = p.read_text(encoding="utf-8")
    assert text.startswith("<svg")
    assert "Pass@k decay curves" in text


def test_report_payload(tmp_path, capsys):
    p = tmp_path / "k.svg"
    assert main(["--out", str(p), "--report"]) == 0
    cap = capsys.readouterr()
    payload = json.loads(cap.err)
    assert payload["schema"] == "l3-portfolio/pass-at-k-curve-svg/v1"
    assert payload["n_series"] == 3 and payload["n_points"] == 9
    assert payload["k_values"] == [1, 3, 5]
    assert payload["svg_sha256"] == hashlib.sha256(
        p.read_bytes()).hexdigest()


def test_determinism(capsys):
    main([])
    first = capsys.readouterr().out
    main([])
    assert first == capsys.readouterr().out


def test_importable_api_shape():
    res = compute({"series": [{"name": "x",
                               "points": [{"k": 1, "score": 1}]}]})
    assert set(res) >= {"series", "n_series", "n_points", "k_values",
                        "violations"}
    assert isinstance(render_svg(res), str)
