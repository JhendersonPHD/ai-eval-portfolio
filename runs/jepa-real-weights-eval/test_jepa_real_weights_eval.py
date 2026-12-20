"""Offline verification suite for CS 29 JEPA real-weights eval + site drift guard."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SITE_HTML = HERE.parent.parent / "site" / "jepa-vs-llm-eval-translation-matrix.html"

RESULTS_SHA = "a1bf62f81a44d35f61c44ee258076c5346eecf4f47b9e63999eefba3af49b54a"

MODELS = {
    "vjepa2": ("facebook/vjepa2-vitl-fpc64-256", "b3c1679b7c34d3255ef3547f27c7b226aefab26f"),
    "ijepa": ("facebook/ijepa_vith14_1k", "f157467ea509bc356ff9f61fd3c0d840eec5e04e"),
    "dinov2": ("facebook/dinov2-base", "f9e44c814b77203eaa57a6bdbbd535f21ede1415"),
    "clip": ("openai/clip-vit-base-patch16", "57c216476eefef5ab752ec549e440a49ae4ae5f3"),
}

# headline values pinned from results.json (4dp unless noted)
PINNED = {
    "vjepa2": {"snr": 0.4494, "arrow": 0.9965, "rankme": 628.53, "top1": 0.6319},
    "ijepa": {"snr": 0.1500, "arrow": 0.5, "rankme": 328.51, "top1": 0.0486},
    "dinov2": {"snr": 0.2245, "arrow": 0.5, "rankme": 434.34, "top1": 0.0278},
    "clip": {"snr": 0.1232, "arrow": 0.5, "rankme": 366.41, "top1": 0.0139},
}

# exp4 real pair_stats raw/centered unrelated cosine (4dp)
PINNED_COS = {
    "vjepa2": (0.7010, 0.2561),
    "ijepa": (0.4600, 0.2418),
    "dinov2": (0.3140, 0.0232),
    "clip": (0.8536, 0.0963),
}


@pytest.fixture(scope="module")
def results() -> dict:
    return json.loads((HERE / "results.json").read_text(encoding="utf-8"))


def test_results_sha_pinned() -> None:
    """The committed results.json must not drift without a re-pin."""
    digest = hashlib.sha256((HERE / "results.json").read_bytes()).hexdigest()
    assert digest == RESULTS_SHA


def test_schema_top_level(results: dict) -> None:
    assert set(results) == {
        "study", "schema_version", "title", "generated_utc", "smoke", "seed",
        "seed_policy", "n_boot", "config", "config_sha256", "models", "dataset",
        "hardware", "telemetry", "runtime", "numerical_audit", "headline",
        "results", "calibration",
    }


def test_models_pinned(results: dict) -> None:
    assert set(results["models"]) == set(MODELS)
    for key, (repo, sha) in MODELS.items():
        entry = results["models"][key]
        assert entry["repo"] == repo
        assert entry["commit_sha"] == sha
        assert re.fullmatch(r"[0-9a-f]{40}", entry["commit_sha"])
        assert entry["resolution"] in (224, 256)


def test_model_revisions_match(results: dict) -> None:
    rev = json.loads((HERE / "model_revisions.json").read_text(encoding="utf-8"))
    assert set(rev) == {repo for repo, _ in MODELS.values()}
    for repo, sha in MODELS.values():
        assert rev[repo]["sha"] == sha


def test_headline_complete(results: dict) -> None:
    headline = results["headline"]
    assert set(headline) == set(MODELS)
    expected_keys = {
        "synth_snr_mean", "synth_linear_acc_clean", "synth_linear_acc_static_train_clean",
        "synth_linear_acc_static_train_aug", "arrow_div_rev", "arrow_auc_clip_pooled",
        "arrow_auc_half_pooled", "control_auc_clip_pooled", "rankme_clip_0_full_sample",
        "rankme_clip_75_full_sample", "rankme_token_0_full_sample", "top1_instance_75",
        "offdiag_cos_clip_0",
    }
    for key in MODELS:
        assert set(headline[key]) == expected_keys


@pytest.mark.parametrize("model", list(MODELS))
def test_headline_values(results: dict, model: str) -> None:
    h = results["headline"][model]
    pin = PINNED[model]
    assert round(h["synth_snr_mean"], 4) == pytest.approx(pin["snr"], abs=5.1e-5)
    assert round(h["arrow_auc_clip_pooled"], 4) == pytest.approx(pin["arrow"], abs=5.1e-5)
    assert round(h["rankme_token_0_full_sample"], 2) == pytest.approx(pin["rankme"], abs=5.1e-3)
    assert round(h["top1_instance_75"], 4) == pytest.approx(pin["top1"], abs=5.1e-5)


def test_offdiag_cos_clip_measured(results: dict) -> None:
    """CLIP's clip-level off-diagonal cosine is measured, not structural:
    0.8200 shows the anisotropy cone persists without a token axis."""
    assert round(results["headline"]["clip"]["offdiag_cos_clip_0"], 4) == pytest.approx(0.8200, abs=5.1e-5)


def test_vjepa2_dominates_retrieval_and_arrow(results: dict) -> None:
    h = results["headline"]
    assert h["vjepa2"]["top1_instance_75"] > h["ijepa"]["top1_instance_75"]
    assert h["vjepa2"]["top1_instance_75"] > h["dinov2"]["top1_instance_75"]
    assert h["vjepa2"]["top1_instance_75"] > h["clip"]["top1_instance_75"]
    assert h["vjepa2"]["arrow_auc_clip_pooled"] > 0.99
    for other in ("ijepa", "dinov2", "clip"):
        assert h[other]["arrow_auc_clip_pooled"] == 0.5


@pytest.mark.parametrize("model", list(MODELS))
def test_exp4_real_pair_stats(results: dict, model: str) -> None:
    ps = results["results"]["exp4"][model]["real"]["pair_stats"]
    raw, cen = PINNED_COS[model]
    assert round(ps["raw_cos_unrelated"]["point"], 4) == pytest.approx(raw, abs=5.1e-5)
    assert round(ps["centered_cos_unrelated"]["point"], 4) == pytest.approx(cen, abs=5.1e-5)
    assert ps["delta_centered_minus_raw_cos_unrelated"]["point"] < 0
    assert ps["raw_cos_unrelated"]["ci_lo"] < ps["raw_cos_unrelated"]["point"] < ps["raw_cos_unrelated"]["ci_hi"]


def test_centering_collapses_anisotropy(results: dict) -> None:
    """The anisotropy claim: centering removes most raw-cosine inflation."""
    ps_all = results["results"]["exp4"]
    for model in MODELS:
        raw = ps_all[model]["real"]["pair_stats"]["raw_cos_unrelated"]["point"]
        cen = ps_all[model]["real"]["pair_stats"]["centered_cos_unrelated"]["point"]
        delta = ps_all[model]["real"]["pair_stats"]["delta_centered_minus_raw_cos_unrelated"]["point"]
        assert delta == pytest.approx(cen - raw, abs=1e-9)
        assert cen < raw


def test_exp3_occlusion_levels(results: dict) -> None:
    exp3 = results["results"]["exp3"]
    assert set(exp3) == set(MODELS)
    for model in MODELS:
        assert set(exp3[model]) == {"0", "25", "50", "75"}


def test_seed_and_boot_budget(results: dict) -> None:
    assert results["seed"] == 42
    assert results["n_boot"] >= 1000


def test_charts_exist_and_nonempty() -> None:
    names = [
        "jepa_clutter_temporal_comparison.svg", "jepa_clutter_temporal_comparison.png",
        "jepa_occlusion_rankme_anisotropy.svg", "jepa_occlusion_rankme_anisotropy.png",
    ]
    for name in names:
        path = HERE / name
        assert path.is_file() and path.stat().st_size > 1000
        blob = path.read_bytes()
        if name.endswith(".svg"):
            head = blob.lstrip()
            if head.startswith(b"<?xml"):
                head = head.split(b"?>", 1)[1].lstrip()
            if head.lower().startswith(b"<!doctype"):
                head = head.split(b">", 1)[1].lstrip()
            assert head.startswith(b"<svg")
        else:
            assert blob.startswith(b"\x89PNG\r\n\x1a\n")


def test_run_script_present() -> None:
    script = (HERE / "run_jepa_real_eval.py").read_text(encoding="utf-8")
    assert "def main(" in script
    assert "results.json" in script


def test_site_html_charts_section() -> None:
    html = SITE_HTML.read_text(encoding="utf-8")
    assert 'id="charts"' in html
    for name in ("jepa_clutter_temporal_comparison.png", "jepa_occlusion_rankme_anisotropy.png"):
        assert f"media/charts/jepa-real-weights-eval/{name}" in html and (SITE_HTML.parent / "media/charts/jepa-real-weights-eval" / name).exists()
        assert (SITE_HTML.parent.parent / "runs" / "jepa-real-weights-eval" / name).is_file()


def test_site_default_results_matches_results_json() -> None:
    """Drift guard: the DEFAULT_RESULTS const embedded in the site html must
    agree with results.json (2dp rankme, 4dp otherwise)."""
    html = SITE_HTML.read_text(encoding="utf-8")
    match = re.search(r"const DEFAULT_RESULTS = (\{.*?\});", html, re.DOTALL)
    assert match, "DEFAULT_RESULTS const missing from site html"
    embedded = json.loads(match.group(1))["models"]
    assert set(embedded) == {repo for repo, _ in MODELS.values()}
    results = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    ps = results["results"]["exp4"]
    for model in MODELS:
        h = results["headline"][model]
        e = embedded[MODELS[model][0]]
        assert e["rankme"] == pytest.approx(h["rankme_token_0_full_sample"], abs=5.1e-3)
        assert e["arrow_of_time"] == pytest.approx(h["arrow_auc_clip_pooled"], abs=5.1e-4)
        assert e["clutter_snr"] == pytest.approx(h["synth_snr_mean"], abs=5.1e-4)
        assert e["raw_cosine"] == pytest.approx(
            ps[model]["real"]["pair_stats"]["raw_cos_unrelated"]["point"], abs=5.1e-4)
        assert e["centered_cosine"] == pytest.approx(
            ps[model]["real"]["pair_stats"]["centered_cos_unrelated"]["point"], abs=5.1e-4)


def test_no_rfc1918_in_cs29_text_artifacts() -> None:
    rfc = re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\b")
    targets = [HERE / "README.md", SITE_HTML]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert not rfc.search(text), f"RFC1918 literal in {path.name}"
