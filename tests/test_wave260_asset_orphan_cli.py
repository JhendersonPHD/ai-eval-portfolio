"""Wave 260 — portfolio_asset_orphan_cli.py law pins (<=5 tests).

Fixtures are tiny tmp_path trees only; test 5 reads the live repo READ-ONLY.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "pao", ROOT / "scripts" / "portfolio_asset_orphan_cli.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _fixture(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "site").mkdir(parents=True)
    (repo / "media").mkdir(parents=True)
    (repo / "site" / "index.html").write_text(
        '<video src="../media/hero.mp4"></video>'
        '<img src="/img/used.png?v=2" alt="x">', encoding="utf-8")
    return repo


def test_1_inputlaw_family(tmp_path):
    assert mod.main(["--repo", str(tmp_path / "ghost")]) == 2
    repo = _fixture(tmp_path)
    # zero assets under the requested roots
    (repo / "media" / "note.txt").write_text("no media here", encoding="utf-8")
    assert mod.main(["--repo", str(repo), "--asset-dir", "media"]) == 2
    # every explicit asset root absent
    assert mod.main(["--repo", str(repo), "--asset-dir", "nowhere"]) == 2


def test_2_orphan_and_referenced(tmp_path):
    repo = _fixture(tmp_path)
    (repo / "media" / "hero.mp4").write_bytes(b"\0")
    (repo / "media" / "stale.mp4").write_bytes(b"\0" * 7)
    (repo / "img").mkdir()
    (repo / "img" / "used.png").write_bytes(b"\0")
    (repo / "img" / "USED.JPG").write_bytes(b"\0")
    (repo / "site" / "a.md").write_text("![d](../img/USED.JPG)", encoding="utf-8")
    f, adv, c = mod.analyze(repo, ["media", "img"])
    assert [x["asset"] for x in f] == ["media/stale.mp4"]  # sorted, relative
    assert f[0]["law"] == "O1" and f[0]["kind"] == "orphan_unreferenced"
    assert f[0]["bytes"] == 7
    assert adv == []
    assert c["assets"] == 4 and c["referenced"] == 3
    # hero.mp4 referenced via ../media path form; used.png via ?query form;
    # USED.JPG matched case-insensitively by md image
    assert c["orphan_count"] == 1


def test_3_manifest_only_advisory(tmp_path):
    repo = _fixture(tmp_path)
    (repo / "media" / "hero.mp4").write_bytes(b"\0")
    (repo / "media" / "clip.webm").write_bytes(b"\0")
    (repo / "site" / "videos").mkdir(parents=True)
    (repo / "site" / "videos" / "manifest.json").write_text(
        json.dumps({"clips": ["../../media/clip.webm"]}), encoding="utf-8")
    rc = mod.main(["--repo", str(repo), "--asset-dir", "media", "--json"])
    assert rc == 0  # advisories alone never flip the exit code
    f, adv, c = mod.analyze(repo, ["media"])
    assert f == [] and [x["asset"] for x in adv] == ["media/clip.webm"]
    assert adv[0]["law"] == "O2" and adv[0]["kind"] == "manifest_only"
    assert c["manifest_only_count"] == 1 and c["referenced"] == 1


def test_4_token_boundaries(tmp_path):
    repo = _fixture(tmp_path)
    (repo / "media").joinpath("hero-poster.jpg").write_bytes(b"\0")
    (repo / "media").joinpath("poster.jpg").write_bytes(b"\0")
    (repo / "site" / "b.html").write_text(
        '<img src="../media/hero-poster.jpg 2x">', encoding="utf-8")
    f, _adv, _c = mod.analyze(repo, ["media"])
    # whitespace splits tokens: only hero-poster.jpg is referenced —
    # substring 'poster.jpg' inside the token must NOT count
    assert [x["asset"] for x in f] == ["media/poster.jpg"]
    # skip dirs: a reference inside a skipped fixture page does not count
    (repo / "fixtures").mkdir()
    (repo / "fixtures" / "x.html").write_text(
        "media/poster.jpg", encoding="utf-8")
    f2, _a2, _c2 = mod.analyze(repo, ["media"])
    assert [x["asset"] for x in f2] == ["media/poster.jpg"]


def test_5_live_smoke_determinism_and_outputs(tmp_path):
    repo = mod.REPO
    f1, adv1, c1 = mod.analyze(repo, list(mod.DEFAULT_ASSET_DIRS))
    assert c1["assets"] >= 100 and c1["page_files"] >= 200
    assert c1["orphan_count"] == len(f1) and c1["assets"] == (
        c1["referenced"] + c1["orphan_count"] + c1["manifest_only_count"])
    md = tmp_path / "r.md"
    jo = tmp_path / "r.json"
    assert mod.main(["--md-out", str(md), "--json-out", str(jo)]) in (0, 1)
    payload = json.loads(jo.read_text(encoding="utf-8"))
    assert payload["schema"] == mod.OUT_SCHEMA
    assert payload["repo"] == repo.name  # leak hygiene: basename only
    assert payload["asset_dirs"] == sorted(mod.DEFAULT_ASSET_DIRS)
    assert payload["findings"] == f1 and payload["advisories"] == adv1
    # byte-identical across re-runs (zero clock, sorted)
    md2 = tmp_path / "r2.md"
    jo2 = tmp_path / "r2.json"
    mod.main(["--md-out", str(md2), "--json-out", str(jo2)])
    assert md.read_bytes() == md2.read_bytes()
    assert jo.read_bytes() == jo2.read_bytes()
    assert md.read_text(encoding="utf-8").startswith("# Portfolio asset orphan report")
