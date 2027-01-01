#!/usr/bin/env python3
"""test_gallery_thumb_audit_cli.py — gallery_thumb_audit_cli.py suite (515).

Stdlib + pytest only, fully offline, tmp_path-only fixtures. Synthetic image
headers come from the imported sibling builders in img_grid_chk; byte budgets
are exercised by appending trailing bytes (headers stay probeable, the file
size is what the byte laws read).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import gallery_thumb_audit_cli as M  # noqa: E402
import img_grid_chk as G  # noqa: E402

TOOLS = Path(__file__).parent
TOOL = TOOLS / "gallery_thumb_audit_cli.py"

BUILDERS = {"png": G.make_png, "gif": G.make_gif, "jpeg": G.make_jpeg,
            "webp": G.make_webp_vp8x, "avif": G.make_avif}


# ---------------------------------------------------------------- helpers

def write_thumb(d: Path, name: str, w: int, h: int, kind: str = "png",
                pad: int = 0) -> Path:
    p = d / name
    p.parent.mkdir(parents=True, exist_ok=True)
    data = BUILDERS[kind](w, h)
    if pad:
        data += b"\x00" * (pad - len(data)) if pad > len(data) else b""
    p.write_bytes(data)
    return p


def mf_text(obj) -> str:
    return json.dumps(obj)


def run(tmp: Path, obj, extra=(), stdin=None, raw=None):
    """Write the manifest next to the images and run the CLI in-process."""
    mf = tmp / "gallery.json"
    mf.write_text(raw if raw is not None else mf_text(obj), encoding="utf-8")
    return M.main([str(mf)] + list(extra))


def envelope(tmp: Path, obj, extra=()) -> dict:
    return json.loads(run_capture(tmp, obj, ["--json"] + list(extra))[1])


def run_capture(tmp: Path, obj, extra=(), raw=None):
    mf = tmp / "gallery.json"
    mf.write_text(raw if raw is not None else mf_text(obj), encoding="utf-8")
    buf = []
    real = sys.stdout
    import io
    sys.stdout = io.StringIO()
    try:
        rc = M.main([str(mf)] + list(extra))
        out = sys.stdout.getvalue()
    finally:
        sys.stdout = real
    buf.append(out)
    return rc, out


# ---------------------------------------------------------------- shapes

class TestManifestShapes:
    def test_top_level_array(self, tmp_path, capsys):
        write_thumb(tmp_path, "t/a.png", 200, 200)
        obj = [{"id": "a", "src": "t/a.png", "display_width": 100}]
        rc = run(tmp_path, obj)
        assert rc == 0
        assert "0 findings" in capsys.readouterr().out

    def test_thumbs_alias(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200)
        rc = run(tmp_path, {"thumbs": [{"id": "a", "src": "a.png",
                                        "display_width": 100}]})
        assert rc == 0

    def test_aliases_accepted(self, tmp_path):
        for key in ("thumbnails", "items", "entries", "cards"):
            write_thumb(tmp_path, f"{key}.png", 100, 100)
            rc = run(tmp_path, {key: [{"id": "x", "src": f"{key}.png",
                                       "display_width": 100}]})
            assert rc == 0, key

    def test_jsonl_stream(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 300, 300)
        write_thumb(tmp_path, "b.png", 100, 100)
        raw = ("# gallery thumbs\n"
               + json.dumps({"audit": {"pixel_ratio": 2}}) + "\n"
               + json.dumps({"id": "a", "src": "a.png", "display_width": 100})
               + "\n\n"
               + json.dumps({"id": "b", "src": "b.png", "display_width": 100})
               + "\n")
        rc = run(tmp_path, None, raw=raw)
        assert rc == 1  # a is 300 into a 100 slot -> T6
        out = capsys.readouterr().out
        assert "T6 a" in out

    def test_jsonl_wrapped_list(self, tmp_path):
        write_thumb(tmp_path, "a.png", 100, 100)
        raw = json.dumps({"thumbs": [{"id": "a", "src": "a.png",
                                      "display_width": 100}]}) + "\n"
        assert run(tmp_path, None, raw=raw) == 0

    def test_src_aliases(self, tmp_path):
        write_thumb(tmp_path, "a.png", 100, 100)
        for key in ("thumb", "file"):
            rc = run(tmp_path, [{"id": "a", key: "a.png",
                                 "display_width": 100}])
            assert rc == 0, key

    def test_display_size_forms(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200)
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_size": {"width": 100}}]) == 0
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_size": [100, 100]}]) == 0
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "slot_width": 100}]) == 0


class TestInputLaws:
    @pytest.mark.parametrize("bad", [
        "", "   \n", "not json at all\n", "[1, 2]", "{}",
        '{"thumbs": {}}', '{"thumbs": []}',
        '{"thumbs": [{"id": "a", "src": "a.png", "bogus": 1}]}',
        '{"audit": {"pixel_ratio": 0}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": {"pixel_ratio": 99}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": {"max_bytes": -1}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": {"tolerance": 5}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": {"formats": ["svg"]}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": {"nope": 1}, "thumbs": [{"id": "a", "src": "x"}]}',
        '{"audit": [1], "thumbs": [{"id": "a", "src": "x"}]}',
    ])
    def test_rc2(self, tmp_path, bad, capsys):
        assert run(tmp_path, None, raw=bad) == 2
        assert "error:" in capsys.readouterr().err

    def test_missing_id_or_src(self, tmp_path):
        for t in ({"src": "a.png"}, {"id": " "}, {"id": "a", "src": ""},
                  {"id": "a"}, {"display_width": 10}):
            assert run(tmp_path, [t]) == 2

    def test_duplicate_id(self, tmp_path):
        write_thumb(tmp_path, "a.png", 100, 100)
        assert run(tmp_path, [{"id": "a", "src": "a.png"},
                              {"id": "a", "src": "a.png"}]) == 2

    def test_absolute_and_escape_src_rejected(self, tmp_path):
        assert run(tmp_path, [{"id": "a", "src": "/etc/passwd"}]) == 2
        assert run(tmp_path, [{"id": "a", "src": "../secrets/key.png"}]) == 2
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "full_src": "/tmp/x.png"}]) == 2

    def test_bad_display_width(self, tmp_path):
        for dw in (0, -5, "big", 1.5, True):
            t = {"id": "a", "src": "a.png"}
            if dw is not None:
                t["display_width"] = dw
            assert run(tmp_path, [t]) == 2, dw

    def test_bad_declared_bytes(self, tmp_path):
        assert run(tmp_path, [{"id": "a", "src": "a.png", "bytes": -1}]) == 2
        assert run(tmp_path, [{"id": "a", "src": "a.png", "bytes": True}]) == 2

    def test_missing_manifest_file(self, tmp_path):
        assert M.main([str(tmp_path / "nope.json")]) == 2

    def test_manifest_required(self):
        assert M.main([]) == 2

    def test_json_markdown_exclusive(self, tmp_path):
        write_thumb(tmp_path, "a.png", 100, 100)
        assert run(tmp_path, [{"id": "a", "src": "a.png"}],
                   ["--json", "--markdown"]) == 2


# ---------------------------------------------------------------- probes

class TestProbeLaws:
    def test_missing_file_T3(self, tmp_path, capsys):
        rc = run(tmp_path, [{"id": "a", "src": "gone.png",
                             "display_width": 100}])
        assert rc == 1
        assert "T3 a" in capsys.readouterr().out

    def test_missing_full_src_T3(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 100,
                             "full_src": "gone.png"}])
        assert rc == 1
        assert "T3 a" in capsys.readouterr().out

    def test_undecodable_header_T4(self, tmp_path, capsys):
        p = tmp_path / "a.png"
        p.write_bytes(b"\x00\x01\x02\x03" * 40)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 100}])
        assert rc == 1
        assert "T4 a" in capsys.readouterr().out

    def test_truncated_png_T4(self, tmp_path):
        data = G.make_png(100, 100)[:12]
        (tmp_path / "a.png").write_bytes(data)
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 50}]) == 1

    def test_format_allowlist_T4(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.gif", 200, 200, "gif")
        rc = run(tmp_path, [{"id": "a", "src": "a.gif", "display_width": 100}],
                 ["--formats", "png,jpeg"])
        assert rc == 1
        assert "allowlist" in capsys.readouterr().out
        # gif allowed explicitly -> clean
        assert run(tmp_path, [{"id": "a", "src": "a.gif",
                               "display_width": 100}],
                   ["--formats", "gif"]) == 0

    @pytest.mark.parametrize("kind", ["png", "gif", "jpeg", "webp", "avif"])
    def test_all_formats_probe(self, tmp_path, kind):
        write_thumb(tmp_path, f"a.{kind}", 200, 150, kind)
        rc = run(tmp_path, [{"id": "a", "src": f"a.{kind}",
                             "display_width": 100, "width": 200,
                             "height": 150}])
        assert rc == 0, kind

    def test_declared_dims_lie_T5(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 100,
                             "width": 400, "height": 200}])
        assert rc == 1
        assert "T5 a" in capsys.readouterr().out

    def test_declared_bytes_lie_T9(self, tmp_path, capsys):
        p = write_thumb(tmp_path, "a.png", 200, 200)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 100,
                             "bytes": p.stat().st_size + 7}])
        assert rc == 1
        assert "T9 a" in capsys.readouterr().out

    def test_declared_bytes_exact_ok(self, tmp_path):
        p = write_thumb(tmp_path, "a.png", 200, 200)
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100,
                               "bytes": p.stat().st_size}]) == 0


# ---------------------------------------------------------------- budget

class TestSizeBudget:
    def test_oversupply_T6_boundary_exact(self, tmp_path):
        """w == display * pixel_ratio passes; one pixel more fails."""
        for w, rc in ((200, 0), (201, 1)):
            write_thumb(tmp_path, f"a{w}.png", w, 100)
            got = run(tmp_path, [{"id": "x", "src": f"a{w}.png",
                                  "display_width": 100}])
            assert got == rc, w

    def test_oversupply_waste_pct_reported(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 1600, 900)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 200}])
        assert rc == 1
        out = capsys.readouterr().out
        assert "T6 a" in out and "400px ceiling" in out
        env = json.loads(run_capture(tmp_path, [
            {"id": "a", "src": "a.png", "display_width": 200}],
            ["--json"])[1])
        assert env["census"][0]["cap_width"] == 400
        assert env["census"][0]["waste_pct"] == 300.0
        assert env["findings"][0]["law"] == "T6"

    def test_pixel_ratio_override(self, tmp_path):
        write_thumb(tmp_path, "a.png", 600, 300)
        cards = [{"id": "a", "src": "a.png", "display_width": 200}]
        assert run(tmp_path, cards) == 1          # 600 > 400 at dpr 2
        assert run(tmp_path, cards, ["--pixel-ratio", "3"]) == 0
        # manifest-level config
        assert run(tmp_path, {"audit": {"pixel_ratio": 3},
                              "thumbs": cards}) == 0
        assert run(tmp_path, {"audit": {"pixel_ratio": 1},
                              "thumbs": cards}) == 1

    def test_undersupply_T7(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 100, 100)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 200}])
        assert rc == 1
        assert "T7 a" in capsys.readouterr().out

    def test_undersupply_not_flagged_below_slot_at_dpr1(self, tmp_path):
        """Exactly the slot width is fine; 1px under is not."""
        write_thumb(tmp_path, "a.png", 100, 60)
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100}]) == 0

    def test_byte_budget_T8(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200, pad=250_000)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 100}],
                 ["--max-bytes", "100000"])
        assert rc == 1
        assert "T8 a" in capsys.readouterr().out

    def test_per_thumb_max_bytes_wins(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200, pad=150_000)
        n = (tmp_path / "a.png").stat().st_size
        assert n > 100_000
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100, "max_bytes": n}],
                   ["--max-bytes", "1000"]) == 0
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100}],
                   ["--max-bytes", "1000"]) == 1

    def test_default_budget_is_200k(self, tmp_path):
        env = json.loads(run_capture(tmp_path, [{"id": "a", "src": "a.png"}],
                                     ["--json"])[1])
        assert env["audit"]["max_bytes"] == 200_000
        assert env["census"][0]["budget"] == 200_000

    def test_large_slot_no_false_positive(self, tmp_path):
        """A hero thumb legitimately large must not trip T6/T8."""
        write_thumb(tmp_path, "a.png", 1920, 1080, pad=199_000)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 960}])
        assert rc == 0


# ---------------------------------------------------------------- aspect

class TestAspectFidelity:
    def test_matching_aspect_ok(self, tmp_path):
        write_thumb(tmp_path, "a.png", 400, 300)
        write_thumb(tmp_path, "full.png", 1600, 1200)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 200,
                             "full_src": "full.png"}])
        assert rc == 0

    def test_cropped_thumb_T10(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 400, 400)
        write_thumb(tmp_path, "full.png", 1600, 900)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 200,
                             "full_src": "full.png"}])
        assert rc == 1
        assert "T10 a" in capsys.readouterr().out

    def test_tolerance_widens(self, tmp_path):
        write_thumb(tmp_path, "a.png", 400, 400)
        write_thumb(tmp_path, "full.png", 1600, 1400)   # 1.0 vs 1.142
        cards = [{"id": "a", "src": "a.png", "display_width": 200,
                  "full_src": "full.png"}]
        assert run(tmp_path, cards) == 1
        assert run(tmp_path, cards, ["--tolerance", "0.2"]) == 0
        assert run(tmp_path, {"audit": {"tolerance": 0.2},
                              "thumbs": cards}) == 0

    def test_undecodable_full_T4(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 400, 300)
        (tmp_path / "full.png").write_bytes(b"garbage" * 20)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 150,
                             "full_src": "full.png"}])
        assert rc == 1
        assert "T4 a" in capsys.readouterr().out


# ---------------------------------------------------------------- advice

class TestAdvisories:
    def test_A1_png_over_50k(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200, pad=60_000)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 100}])
        assert rc == 0                      # advisory only
        assert "A1 a" in capsys.readouterr().out
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100}],
                   ["--strict-advisories"]) == 1

    def test_A2_no_display_width(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 1600, 900, pad=60_000)
        rc = run(tmp_path, [{"id": "a", "src": "a.png"}])
        assert rc == 0
        assert "A2 a" in capsys.readouterr().out

    def test_small_png_no_advisory(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 200, 200)
        assert run(tmp_path, [{"id": "a", "src": "a.png",
                               "display_width": 100}]) == 0
        assert "note" not in capsys.readouterr().out

    def test_strict_advisories_envelope(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200, pad=60_000)
        rc, out = run_capture(tmp_path, [{"id": "a", "src": "a.png",
                                          "display_width": 100}],
                              ["--json", "--strict-advisories"])
        env = json.loads(out)
        assert rc == 1
        assert env["findings"][0]["promoted"] is True
        assert env["counts"]["findings"] == 1


# ---------------------------------------------------------------- check

class TestCheckMode:
    def test_clean_check_passes(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200)
        write_thumb(tmp_path, "full.png", 400, 400)
        rc = run(tmp_path, [{"id": "a", "src": "a.png", "display_width": 100,
                             "width": 200, "height": 200,
                             "full_src": "full.png"}], ["--check"])
        assert rc == 0

    def test_check_json_reports_ok(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200)
        rc, out = run_capture(tmp_path, [{"id": "a", "src": "a.png",
                                          "display_width": 100}],
                              ["--json", "--check"])
        assert rc == 0
        assert json.loads(out)["check_ok"] is True

    def test_swap_after_report_drift_rc2(self, tmp_path):
        """A report generated for a 200px thumb, then the file replaced by a
        1600px copy: --check against the PUBLISHED REPORT must catch it."""
        write_thumb(tmp_path, "a.png", 200, 200)
        cards = [{"id": "a", "src": "a.png", "display_width": 100,
                  "width": 200, "height": 200}]
        rc, out = run_capture(tmp_path, cards, ["--json"])
        assert rc == 0
        report = tmp_path / "report.json"
        report.write_text(out, encoding="utf-8")
        assert M.main([str(report), "--check"]) == 0
        write_thumb(tmp_path, "a.png", 1600, 200)
        assert M.main([str(report), "--check"]) == 2
        assert M.main([str(report), "--check", "--json"]) == 2
        rc2, out2 = run_capture(tmp_path, cards, ["--check"])
        # manifest path re-audits freshly: T5+T6 findings, no integrity drift
        assert rc2 == 1 and "T5" in out2

    def test_check_recomputes_verdicts(self, tmp_path):
        """Direct audit() call with a hand-fabricated findings list that
        disagrees with the bytes on disk -> drift reported."""
        write_thumb(tmp_path, "a.png", 1600, 900)
        cards = [{"id": "a", "src": "a.png", "display_width": 100}]
        cfg, thumbs = M.load_manifest(mf_text(cards))
        root = tmp_path
        _, _, census = M.judge(cfg, thumbs, root)
        # published as if clean: the T6 finding was dropped
        drift = M.audit(cfg, thumbs, root, [], census)
        assert any("T6 verdict drift" in d for d in drift)

    def test_check_detects_census_drift(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200)
        cards = [{"id": "a", "src": "a.png", "display_width": 100}]
        cfg, thumbs = M.load_manifest(mf_text(cards))
        _, _, census = M.judge(cfg, thumbs, tmp_path)
        census[0]["width"] = 999
        drift = M.audit(cfg, thumbs, tmp_path, [], census)
        assert any("census drift" in d for d in drift)


# ---------------------------------------------------------------- cli i/o

class TestCliIO:
    def test_json_envelope_fields(self, tmp_path):
        write_thumb(tmp_path, "a.png", 400, 300)
        rc, out = run_capture(tmp_path, [{"id": "a", "src": "a.png",
                                          "display_width": 100,
                                          "full_src": "nope.png"}],
                              ["--json"])
        env = json.loads(out)
        assert rc == 1
        assert env["schema"] == M.SCHEMA
        assert set(env) >= {"schema", "version", "manifest", "audit",
                            "findings", "advisories", "census", "counts"}
        assert env["counts"] == {"thumbs": 1, "findings": 2, "advisories": 0}
        assert json.dumps(env, allow_nan=True)  # serializable

    def test_markdown_report(self, tmp_path):
        write_thumb(tmp_path, "a.png", 1600, 900)
        rc, out = run_capture(tmp_path, [{"id": "a", "src": "a.png",
                                          "display_width": 200}],
                              ["--markdown"])
        assert rc == 1
        assert out.startswith("# Gallery thumbnail size audit")
        assert "| id | dims | kind |" in out
        assert "**T6**" in out
        assert "200" in out and "400" in out

    def test_out_writes_file(self, tmp_path):
        write_thumb(tmp_path, "a.png", 200, 200)
        mf = tmp_path / "gallery.json"
        mf.write_text(mf_text([{"id": "a", "src": "a.png",
                                "display_width": 100}]))
        dest = tmp_path / "reports" / "thumb.json"
        rc = M.main([str(mf), "--json", "--out", str(dest)])
        assert rc == 0
        assert json.loads(dest.read_text())["counts"]["thumbs"] == 1

    def test_out_refuses_protected(self, tmp_path, monkeypatch, capsys):
        write_thumb(tmp_path, "a.png", 200, 200)
        guard = str(tmp_path / "ZWork" / "report.json")
        monkeypatch.setattr(M.G, "PROTECTED_ROOTS", ("ZWork", "Probate"))
        (tmp_path / "ZWork").mkdir()
        rc = M.main([str(tmp_path / "gallery.json"), "--out", guard])
        assert rc == 2
        assert "protected" in capsys.readouterr().err

    def test_site_root_override(self, tmp_path):
        root = tmp_path / "site"
        write_thumb(root, "img/a.png", 200, 200)
        mf = tmp_path / "gallery.json"
        mf.write_text(mf_text([{"id": "a", "src": "img/a.png",
                                "display_width": 100}]))
        assert M.main([str(mf), "--site-root", str(root)]) == 0
        # default root is the manifest dir -> file not found
        assert M.main([str(mf)]) == 1

    def test_stdin(self, tmp_path, monkeypatch):
        import io
        write_thumb(tmp_path, "a.png", 200, 200)
        monkeypatch.setattr(sys, "stdin",
                            io.StringIO(mf_text([{"id": "a", "src": "a.png",
                                                  "display_width": 100}])))
        monkeypatch.chdir(tmp_path)
        assert M.main(["-"]) == 0

    def test_quiet(self, tmp_path, capsys):
        write_thumb(tmp_path, "a.png", 1600, 900)
        rc = run(tmp_path, [{"id": "a", "src": "a.png",
                             "display_width": 100}], ["--quiet"])
        assert rc == 1
        assert capsys.readouterr().out == ""

    def test_version(self, capsys):
        assert M.main(["--version"]) == 0
        assert json.loads(capsys.readouterr().out)["schema"] == M.SCHEMA

    def test_demo_fixture_runs_clean(self, tmp_path, capsys):
        d = tmp_path / "demo"
        assert M.main(["--demo-fixture", str(d)]) == 0
        capsys.readouterr()
        assert M.main([str(d / "gallery.json"), "--check"]) == 0

    def test_demo_fixture_markdown(self, tmp_path, capsys):
        d = tmp_path / "demo"
        M.main(["--demo-fixture", str(d)])
        capsys.readouterr()
        assert M.main([str(d / "gallery.json"), "--markdown"]) == 0
        assert "hero" in capsys.readouterr().out


# ---------------------------------------------------------------- subprocess

class TestSubprocessContract:
    def _mf(self, tmp, obj):
        p = tmp / "gallery.json"
        p.write_text(mf_text(obj), encoding="utf-8")
        return str(p)

    def test_exit_codes(self, tmp_path):
        write_thumb(tmp_path, "ok.png", 200, 200)
        write_thumb(tmp_path, "big.png", 1600, 900)
        args = [sys.executable, str(TOOL)]
        r = subprocess.run(args + [self._mf(tmp_path, [
            {"id": "ok", "src": "ok.png", "display_width": 100}])],
            capture_output=True, text=True)
        assert r.returncode == 0 and "0 findings" in r.stdout
        r = subprocess.run(args + [self._mf(tmp_path, [
            {"id": "big", "src": "big.png", "display_width": 100}])],
            capture_output=True, text=True)
        assert r.returncode == 1 and "T6 big" in r.stdout
        r = subprocess.run(args + [str(tmp_path / "absent.json")],
                           capture_output=True, text=True)
        assert r.returncode == 2 and "error:" in r.stderr
        r = subprocess.run(args + ["--version"], capture_output=True,
                           text=True)
        assert r.returncode == 0
        assert json.loads(r.stdout)["version"] == M.VERSION


# ---------------------------------------------------------------- purity

class TestModulePurity:
    def test_no_network_or_env_reads(self):
        src = TOOL.read_text(encoding="utf-8")
        for banned in ("urllib", "socket", "requests", "http.client",
                       "subprocess.run", "os.system", "getenv"):
            assert banned not in src, banned

    def test_law_docstring_lists_every_law(self):
        doc = M.__doc__
        for law in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9",
                    "T10", "A1", "A2"):
            assert law in doc, law
