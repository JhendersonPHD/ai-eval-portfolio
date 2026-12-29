import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import output_token_ratio as cli  # noqa: E402


def rec(prompt, completion, category="qa"):
    return {"id": "x", "category": category,
            "prompt_tokens": prompt, "completion_tokens": completion}


def test_mean_median_and_aggregate_ratio():
    # ratios 2.0, 1.0, 0.5 -> mean 1.1667, median 1.0; pooled 40/40 = 1.0
    r = cli.score([rec(10, 20), rec(10, 10), rec(20, 10)])
    assert r["mean_ratio"] == pytest.approx(7 / 6)
    assert r["median_ratio"] == pytest.approx(1.0)
    assert r["aggregate_ratio"] == pytest.approx(1.0)
    assert r["mean_prompt_tokens"] == pytest.approx(40 / 3)


def test_per_category_flag_and_min_n():
    records = [rec(10, 30, "chat") for _ in range(3)] + [rec(10, 30, "rare")]
    r = cli.score(records)
    assert r["per_category"]["chat"]["flagged"] is True   # mean 3.0, n=3
    assert r["per_category"]["rare"]["flagged"] is False  # n=1 < min_n
    assert cli.score(records, flag_threshold=3.01)["per_category"]["chat"]["flagged"] is False


def test_zero_prompt_skips_and_text_fallback():
    records = [
        rec(0, 10),  # zero prompt: usable, ratio None
        {"id": "text", "category": "qa", "prompt": "one two",
         "completion": "one two three four"},  # word-count fallback ratio 2.0
        {"id": "bad", "category": "qa", "prompt_tokens": "many"},
        {"id": "neg", "category": "qa", "prompt_tokens": -1, "completion_tokens": 5},
    ]
    r = cli.score(records)
    assert r["total"] == 4 and r["usable"] == 2 and r["skipped"] == 2
    assert r["per_category"]["qa"]["zero_prompt"] == 1
    assert r["mean_ratio"] == pytest.approx(2.0)


def test_uncategorized_and_empty():
    r = cli.score([{"id": "x", "prompt_tokens": 5, "completion_tokens": 5}])
    assert "uncategorized" in r["per_category"]
    assert cli.score([])["mean_ratio"] is None


def test_cli_json_plain_missing_and_fail_on_flag(tmp_path):
    p = tmp_path / "runs.jsonl"
    p.write_text("\n".join(json.dumps(rec(10, 30, "chat")) for _ in range(3)) + "\n",
                 encoding="utf-8")
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/output-token-ratio/v1"
    plain = subprocess.run([sys.executable, script, "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "mean_ratio: 3.0000" in plain.stdout
    flagged = subprocess.run([sys.executable, script, "--input", str(p),
                              "--fail-on-flag"], capture_output=True, text=True)
    assert flagged.returncode == 2
    missing = subprocess.run([sys.executable, script, "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
