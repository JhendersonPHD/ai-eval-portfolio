"""W216 — tools/check_image_filename_kebab_case.py (image filename hygiene).

Six pins on tiny tmp_path fixtures only (hard lock: no repo trees copied).
Covers every finding kind (E1-E8), the rc-neutral advisories plus --strict,
and the property that matters for the only consumer of this tool: a rename
plan that is proposed, counted against real references, and never applied.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import check_image_filename_kebab_case as m  # noqa: E402


def touch(root: Path, rel: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG\r\n\x1a\n")
    return p


def kinds(rows):
    return sorted({r["kind"] for r in rows})


def test_snake_and_upper_fire_e1_with_deterministic_target(tmp_path):
    touch(tmp_path, "charts/guardrail_rag_summary.png")
    touch(tmp_path, "media/PORTFOLIO-INTRO-poster.webp")
    touch(tmp_path, "clean/clean-kebab-name.png")  # own dir: no A3 mix
    touch(tmp_path, "charts/hero.min.png")  # dot in stem: E1 + A1, target drops "min"
    rc, payload, findings, advs = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert payload["totals"]["E1"] == 3
    assert payload["kebab"] == 1 and payload["non_kebab"] == 3
    assert kinds(advs) == ["A1"]
    detail = {f["path"]: f["detail"] for f in findings}
    assert "'guardrail-rag-summary.png'" in detail["charts/guardrail_rag_summary.png"]
    assert "'portfolio-intro-poster.webp'" in detail["media/PORTFOLIO-INTRO-poster.webp"]
    assert "'hero-min.png'" in detail["charts/hero.min.png"]


def test_every_other_finding_kind(tmp_path):
    touch(tmp_path, "a/Shot.PNG")            # E1 + E2
    touch(tmp_path, "a/bad name.png")        # E1 + E3
    touch(tmp_path, "a/trailing..png")        # E4 via ".." (a trailing dot is not
                                          # collectable: suffix must be an image ext)
    touch(tmp_path, "a/con.png")             # E5
    touch(tmp_path, "a/caf\u00e9-chart.png")  # E6
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert kinds(findings) == ["E1", "E2", "E3", "E4", "E5", "E6"]
    by_path = {}
    for f in findings:
        by_path.setdefault(f["path"], set()).add(f["kind"])
    assert by_path["a/Shot.PNG"] == {"E1", "E2"}
    assert by_path["a/bad name.png"] == {"E1", "E3"}
    assert {"E4"} <= by_path["a/trailing..png"]
    assert {"E5"} <= by_path["a/con.png"]
    assert {"E6"} <= by_path["a/caf\u00e9-chart.png"]


def test_path_too_long_is_e7(tmp_path):
    deep = "/".join(["seg" + "x" * 40] * 6) + "/ok-name.png"
    touch(tmp_path, deep)
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert payload["totals"]["E7"] == 1
    assert "bytes" in findings[0]["detail"]


def test_rename_collision_is_e8(tmp_path):
    touch(tmp_path, "d/a_b.png")
    touch(tmp_path, "d/a-b.png")
    touch(tmp_path, "d/A B.png")
    rc, payload, findings, _ = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    assert payload["totals"]["E8"] == 3
    assert "would overwrite" in next(f for f in findings if f["kind"] == "E8")["detail"]


def test_clean_tree_is_rc0_and_advisories_only_flip_under_strict(tmp_path):
    touch(tmp_path, "m/hero-01.png")
    touch(tmp_path, "m/" + "n" * 105 + ".png")  # A2 long basename, still kebab
    rc, payload, findings, advs = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 0 and findings == []
    assert kinds(advs) == ["A2"]
    rc2, _, _, _ = m.run(["--root", str(tmp_path), "--quiet", "--strict"])
    assert rc2 == 1


def test_rename_plan_is_proposed_never_applied(tmp_path):
    touch(tmp_path, "c/chart_x.png")
    (tmp_path / "index.html").write_text(
        '<img src="c/chart_x.png"><img src="c/other.png">', encoding="utf-8")
    before = sorted(p.name for p in tmp_path.rglob("*"))
    rc, payload, _, _ = m.run(["--root", str(tmp_path), "--quiet",
                               "--emit-rename-plan", "--json-out",
                               str(tmp_path / "out.json"),
                               "--md-out", str(tmp_path / "out.md")])
    assert rc == 1
    plan = {r["current"]: r for r in payload["rename_plan"]}
    assert plan["chart_x.png"]["proposed"] == "chart-x.png"
    assert plan["chart_x.png"]["ref_files"] == 1
    # nothing on disk changed except the report we asked for
    after = sorted(p.name for p in tmp_path.rglob("*"))
    assert set(after) - set(before) == {"out.json", "out.md"}
    assert "chart_x.png -> chart-x.png" in (tmp_path / "out.md").read_text()
    assert (tmp_path / "c" / "chart_x.png").exists()
    assert json.loads((tmp_path / "out.json").read_text())["schema"] == m.SCHEMA


def test_mixed_convention_directory_is_a3(tmp_path):
    touch(tmp_path, "media/ok-name.png")
    touch(tmp_path, "media/bad_name.png")
    touch(tmp_path, "other/only-kebab.png")
    rc, payload, findings, advs = m.run(["--root", str(tmp_path), "--quiet"])
    assert rc == 1
    a3 = [a for a in advs if a["kind"] == "A3"]
    assert [a["path"] for a in a3] == ["media"]
    assert "1 kebab and 1 non-kebab" in a3[0]["detail"]
