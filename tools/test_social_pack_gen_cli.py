import json
import subprocess
import sys
from pathlib import Path

from tools.social_pack_gen_cli import InputError, generate, main, render_markdown

CLI = Path(__file__).with_name("social_pack_gen_cli.py")
GOOD = {"packs": [
    {"id": "grounding", "day_offset": 0, "benchmark_id": "CS 13",
     "measured": "85.42% grounding accuracy over 240 cases (Wilson 95% CI [0.7973, 0.8971])",
     "tool": "runs/vlm-grounding-eval/eval_grounding.py", "license": "MIT",
     "hook": "A grounding eval that reports its confidence interval."},
    {"id": "routing", "day_offset": 2, "benchmark_id": "CS 14",
     "measured": "63/63 classifier accuracy across 9 pools; burned rollover rungs 18 to 0",
     "tool": "runs/provider-routing-eval/eval_routing.py", "license": "MIT",
     "hook": "A timeout does not mean dead. We measured it."},
]}


def test_generate_drafts_and_schedule():
    packs = generate(GOOD)
    assert [p["day_offset"] for p in packs] == [0, 2]
    assert len(packs[0]["x"]) <= 280 and len(packs[0]["linkedin"]) <= 3000
    assert len(packs[0]["youtube_shorts"].split()) <= 110
    assert "85.42%" in packs[0]["linkedin"] and packs[0]["license"] == "MIT"
    assert "Draft only" in packs[0]["x"]
    md = render_markdown(packs)
    assert "| 0 | grounding | CS 13 |" in md and "### YouTube Shorts script" in md


def test_validation_rules():
    base = dict(GOOD["packs"][0])
    for patch in ({"day_offset": 1}, {"day_offset": -2}, {"license": "Apache-2.0"},
                  {"hook": "A revolutionary grounding eval."},
                  {"measured": "L2 GlassThorn grounding 85.42%"},
                  {"hook": ""}, {"benchmark_id": ""}):
        try:
            generate({"packs": [{**base, **patch}]})
            raise AssertionError(f"expected InputError for {patch}")
        except InputError:
            pass
    try:
        generate({"packs": [base, {**base, "id": "other"}]})
        raise AssertionError("expected duplicate day_offset")
    except InputError:
        pass
    try:
        generate({"packs": [{**base, "hook": "x" * 300}]})
        raise AssertionError("expected X length error")
    except InputError:
        pass
    for bad in ([], {"packs": []}, 42):
        try:
            generate(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "facts.json"
    src.write_text(json.dumps(GOOD))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["packs_count"] == 2
    out = tmp_path / "drafts.md"
    assert main([str(src), "--out", str(out)]) == 0
    assert "Channel-A SFW Social Launch" in out.read_text()
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "## grounding (day offset 0)" in r.stdout
