"""End-to-end pipeline + CLI: files, schema, statistics sanity, reproducibility."""
import json

from judge_agreement import cli

ARTIFACTS = {
    "synthetic_eval_logs.json",
    "reliability_summary.svg",
    "confusion_matrix.svg",
    "bootstrap_ci.svg",
}


def test_run_pipeline_end_to_end(tmp_path):
    out = tmp_path / "art"
    result = cli.run_pipeline(
        out, units=80, judges=3, categories=4, agreement=0.8, seed=123
    )
    assert {p.name for p in out.iterdir()} == ARTIFACTS
    assert sorted(result["files"]) == sorted(ARTIFACTS)

    doc = json.loads((out / "synthetic_eval_logs.json").read_text(encoding="utf-8"))
    assert doc["metadata"]["parameters"] == {
        "n_units": 80, "n_judges": 3, "n_categories": 4,
        "agreement": 0.8, "seed": 123,
    }
    assert len(doc["units"]) == 80

    s = doc["statistics"]
    assert -1.0 <= s["cohen_kappa_judge0_judge1"] <= 1.0
    assert -1.0 <= s["cohen_kappa_mean_pairwise"] <= 1.0
    assert s["krippendorff_alpha"] <= 1.0
    k = s["bootstrap_ci"]["kappa_judge0_judge1"]
    assert k[1] <= k[0] <= k[2]
    a = s["bootstrap_ci"]["krippendorff_alpha"]
    assert a[1] <= a[0] <= a[2]

    for name in ARTIFACTS - {"synthetic_eval_logs.json"}:
        assert (out / name).read_text(encoding="utf-8").startswith("<svg ")


def test_cli_main(tmp_path, capsys):
    rc = cli.main(
        ["--units", "40", "--judges", "2", "--seed", "5",
         "--out-dir", str(tmp_path / "o")]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "kappa" in out
    assert (tmp_path / "o" / "bootstrap_ci.svg").exists()


def test_pipeline_reproducible(tmp_path):
    cli.run_pipeline(tmp_path / "a", units=60, seed=77)
    cli.run_pipeline(tmp_path / "b", units=60, seed=77)
    for name in sorted(ARTIFACTS):
        assert (tmp_path / "a" / name).read_text(encoding="utf-8") == (
            tmp_path / "b" / name
        ).read_text(encoding="utf-8")
