import importlib.util, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gshr", HERE / "tools" / "grounding_slice_hit_rate.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
EX = HERE / "tools" / "grounding_slice_hit_rate_example.jsonl"

def test_iou_identity_and_disjoint():
    assert mod.iou((0,0,10,10),(0,0,10,10)) == 1.0
    assert mod.iou((0,0,10,10),(20,20,30,30)) == 0.0

def test_per_slice_hit_rates_at_05():
    r = mod.score(mod.parse_jsonl(EX.read_text()))
    assert r["overall"] == {"n": 4, "hits": 3, "hit_rate": 0.75, "mean_iou": 0.6875}
    assert r["by_element_type"]["button"]["hit_rate"] == 1.0  # 0.75 IoU >= 0.5
    assert r["by_element_type"]["link"]["hit_rate"] == 0.5

def test_threshold_09_drops_partial():
    r = mod.score(mod.parse_jsonl(EX.read_text()), threshold=0.9)
    assert r["by_element_type"]["button"]["hit_rate"] == 0.5

def test_rejects_degenerate_and_bad_threshold():
    import pytest
    with pytest.raises(ValueError): mod.parse_jsonl('{"element_type":"button","pred":[5,5,5,10],"gold":[0,0,10,10]}')
    with pytest.raises(ValueError): mod.score(mod.parse_jsonl(EX.read_text()), threshold=0)

def test_cli_json_and_help():
    out = subprocess.run([sys.executable, str(HERE/"tools"/"grounding_slice_hit_rate.py"),
                          "--input", str(EX), "--json"], capture_output=True, text=True)
    assert out.returncode == 0 and json.loads(out.stdout)["overall"]["n"] == 4
    help_out = subprocess.run([sys.executable, str(HERE/"tools"/"grounding_slice_hit_rate.py"), "--help"],
                              capture_output=True, text=True)
    assert help_out.returncode == 0 and "--threshold" in help_out.stdout
