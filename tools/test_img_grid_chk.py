#!/usr/bin/env python3
"""test_img_grid_chk.py — img_grid_chk.py behaviour suite (wave 514).

Stdlib + pytest only, fully offline, tmp_path-only fixtures. Synthetic image
headers come from the tool's own builders; PNG dims are additionally checked
against an independent zlib/CRC re-derivation inside the tests.
"""

from __future__ import annotations

import io
import json
import struct
import sys
import zlib
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import img_grid_chk as M  # noqa: E402


# ---------------------------------------------------------------- helpers

def write_card(d: Path, name: str, w: int, h: int, kind: str = "png") -> Path:
    builders = {"png": M.make_png, "gif": M.make_gif, "jpeg": M.make_jpeg,
                "webp": M.make_webp_vp8x, "avif": M.make_avif}
    p = d / name
    p.write_bytes(builders[kind](w, h))
    return p


def manifest(grid, cards):
    return json.dumps({"grid": grid, "cards": cards})


def run_cli(tmp: Path, mon, grid, cards, extra=(), stdin=None):
    mf = tmp / "grid.json"
    mf.write_text(manifest(grid, cards))
    argv = [str(mf)] + list(extra)
    if stdin is not None:
        argv = ["-"] + list(extra)
        mon.setattr(sys, "stdin", io.StringIO(stdin))
    return M.run(argv)


# ---------------------------------------------------------------- probes

class TestHeaderProbes:
    def test_png_roundtrip(self):
        assert M.header_dims(M.make_png(640, 360)) == (640, 360, "png")

    def test_png_crc_valid(self):
        # independent IHDR re-derivation: CRC over type+data must match.
        # chunk layout: sig(8) len(4) type(4) data(13) crc(4)
        b = M.make_png(800, 450)
        ihdr = b[12:16] + b[16:29]
        crc = struct.unpack(">I", b[29:33])[0]
        assert crc == (zlib.crc32(ihdr) & 0xFFFFFFFF)
        assert struct.unpack(">II", b[16:24]) == (800, 450)

    def test_gif_jpeg_webp_avif_roundtrip(self):
        assert M.header_dims(M.make_gif(321, 180)) == (321, 180, "gif")
        assert M.header_dims(M.make_jpeg(1200, 630)) == (1200, 630, "jpeg")
        assert M.header_dims(M.make_webp_vp8x(960, 540)) == (960, 540, "webp")
        assert M.header_dims(M.make_avif(1280, 720)) == (1280, 720, "avif")

    def test_unknown_magic(self):
        assert M.header_dims(b"BM" + b"\x00" * 40) is None
        assert M.header_dims(b"") is None

    def test_truncated_png(self):
        assert M.header_dims(M.make_png(64, 64)[:16]) is None

    def test_jpeg_with_appn_segments(self):
        # an APP1 segment ahead of SOF0 must be skipped by length, not by scan
        b = M.make_jpeg(300, 200)
        app1 = b"\xff\xe1\x00\x06abcd"
        spliced = b[:2] + app1 + b[2:]
        assert M.header_dims(spliced) == (300, 200, "jpeg")


# ---------------------------------------------------------------- aspect

class TestAspectParsing:
    @pytest.mark.parametrize("spec,want", [
        ("16:9", Fraction(16, 9)), ("1.91:1", Fraction(191, 100)),
        ("640x360", Fraction(16, 9)), ("4 / 3", Fraction(4, 3)),
        ("16 by 9", Fraction(16, 9)), ("1.7778", Fraction("1.7778")),
        (1.9048, Fraction("1.9048")), (2, Fraction(2)),
    ])
    def test_valid(self, spec, want):
        assert M.parse_aspect(spec) == want

    @pytest.mark.parametrize("spec", [
        None, "", "  ", "wide", "16:", ":9", "0:5", "16:0", -1,
        True, False, float("nan"), float("inf"), [], {}, "0",
    ])
    def test_invalid(self, spec):
        assert M.parse_aspect(spec) is None

    def test_dev_rel_exact(self):
        a, t = Fraction(1280, 721), Fraction(16, 9)
        assert M.dev_rel(a, t) == pytest.approx(
            abs(1280 / 721 - 16 / 9) / (16 / 9))

    def test_ratio_of_guards(self):
        assert M.ratio_of(0, 5) is None
        assert M.ratio_of(5, -1) is None
        assert M.ratio_of(4, 2) == Fraction(2)


# ---------------------------------------------------------------- ingest

class TestManifest:
    def test_top_level_list(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, {}, [
            {"id": "a", "src": "a.png", "width": 640, "height": 360}],
            extra=["--target", "16:9"])
        assert rc == 0

    def test_entries_and_items_aliases(self):
        for key in ("entries", "items"):
            g, c = M.load_manifest(json.dumps(
                {"grid": {"columns": 2}, key: [{"id": "x", "src": "x.png"}]}))
            assert c[0]["id"] == "x" and g["columns"] == 2

    def test_jsonl_form(self):
        text = ('{"grid": {"columns": 2, "target_aspect": "1:1"}}\n'
                '{"id": "a", "src": "a.png"}\n'
                '{"id": "b", "src": "b.png"}\n')
        g, c = M.load_manifest(text)
        assert g["columns"] == 2 and g["targets"] == [Fraction(1)]
        assert [x["id"] for x in c] == ["a", "b"]

    def test_comments_and_blanks_in_jsonl(self):
        g, c = M.load_manifest('# head\n\n{"grid": {"columns": 2}}\n'
                               '{"id": "a", "src": "a.png"}\n')
        assert g["columns"] == 2 and [x["id"] for x in c] == ["a"]

    @pytest.mark.parametrize("bad", [
        "", "   ", "not json at all", '{"cards": 5}',
        '{"grid": 3, "cards": []}',
        '{"grid": {"columns": 1.5}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"tolerance": 9}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"formats": "png"}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"formats": ["tiff"]}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"target_aspect": "wide"}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"target_aspect": []}, "cards": [{"id":"a","src":"a"}]}',
        '{"grid": {"max_bytes": -1}, "cards": [{"id":"a","src":"a"}]}',
        "5",
    ])
    def test_input_law_raises(self, bad):
        with pytest.raises(M.InputError):
            M.load_manifest(bad)

    def test_scalar_list_raises(self):
        # a JSON array of scalars reaches normalize_cards, not load
        g, c = M.load_manifest("[1, 2]")
        assert c == [1, 2]
        with pytest.raises(M.InputError):
            M.normalize_cards(c)

    def test_stdin_accepted(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 100, 100)
        mf = tmp_path / "grid.json"
        mf.write_text(manifest({"target_aspect": "1:1"},
                               [{"id": "a", "src": "a.png",
                                 "width": 100, "height": 100}]))
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(sys, "stdin", io.StringIO(mf.read_text()))
        rc, _ = M.run(["-", "--site-root", str(tmp_path)])
        assert rc == 0

    def test_missing_manifest_rc2(self):
        rc = M.main(["/nonexistent/grid.json"])
        assert rc == 2


class TestNormalize:
    def test_requires_object_id_src(self):
        with pytest.raises(M.InputError):
            M.normalize_cards(["x"])
        with pytest.raises(M.InputError):
            M.normalize_cards([{"src": "a.png"}])
        with pytest.raises(M.InputError):
            M.normalize_cards([{"id": "a"}])
        with pytest.raises(M.InputError):
            M.normalize_cards([{"id": "a", "src": "  "}])

    def test_duplicate_id(self):
        with pytest.raises(M.InputError):
            M.normalize_cards([{"id": "a", "src": "x"}, {"id": " a ",
                                                            "src": "y"}])

    def test_file_image_src_aliases(self):
        cs = M.normalize_cards([{"id": "a", "file": "x.png"},
                                {"id": "b", "image": "y.png"}])
        assert len(cs) == 2


# ---------------------------------------------------------------- laws

class TestLaws:
    def grid0(self, **kw):
        g = {"columns": 2, "target_aspect": "16:9", "max_bytes": 100000}
        g.update(kw)
        return g

    def test_clean_pass(self, tmp_path, monkeypatch):
        for n in "abcd":
            write_card(tmp_path, f"{n}.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(), [
            {"id": n, "src": f"{n}.png", "width": 640, "height": 360}
            for n in "abcd"])
        assert rc == 0

    def test_E2_missing_src(self, tmp_path, monkeypatch, capsys):
        mf = tmp_path / "grid.json"
        mf.write_text(manifest(self.grid0(), [{"id": "a", "src": "gone.png"}]))
        rc, _ = M.run([str(mf), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert rc == 1
        assert payload["laws"][0]["law"] == "E2"
        assert "width" not in payload["census"][0]

    def test_E3_unreadable(self, tmp_path, monkeypatch):
        (tmp_path / "notanimage.png").write_bytes(b"BM\x00\x00junk")
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "notanimage.png"}])
        assert rc == 1

    def test_E4_ratio_off(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 480)  # 4:3 vs 16:9
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png", "width": 640,
                          "height": 480}])
        assert rc == 1

    def test_E4_within_tolerance(self, tmp_path, monkeypatch):
        # 1200x630 vs 1.91:1 target -> dev 0.08% inside 1 %
        write_card(tmp_path, "a.png", 1200, 630)
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(target_aspect="1.91:1"),
                        [{"id": "a", "src": "a.png", "width": 1200,
                          "height": 630}], extra=["--columns", "1"])
        assert rc == 0

    def test_E5_declared_lie(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png", "width": 641,
                          "height": 360}])
        assert rc == 1

    def test_E6_subpixel_row_break(self, tmp_path, monkeypatch):
        # both inside 1 % of 16:9, but integer dims differ -> E6
        write_card(tmp_path, "a.png", 320, 180)
        write_card(tmp_path, "b.png", 321, 180)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(columns=2),
                        [{"id": "a", "src": "a.png"},
                         {"id": "b", "src": "b.png"}])
        assert rc == 1

    def test_E6_rows_isolated(self, tmp_path, monkeypatch):
        # different dims in DIFFERENT rows must not fire E6
        write_card(tmp_path, "a.png", 640, 360)
        write_card(tmp_path, "b.png", 1280, 720)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(columns=1),
                        [{"id": "a", "src": "a.png"},
                         {"id": "b", "src": "b.png"}])
        assert rc == 0

    def test_E7_byte_cap(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        size = (tmp_path / "a.png").stat().st_size
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(max_bytes=size - 1),
                        [{"id": "a", "src": "a.png"}])
        assert rc == 1

    def test_E7_bytes_field_must_be_exact(self, tmp_path, monkeypatch):
        p = write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png",
                          "bytes": p.stat().st_size + 1}])
        assert rc == 1

    def test_E8_row_budget(self, tmp_path, monkeypatch):
        for n in "ab":
            write_card(tmp_path, f"{n}.png", 640, 360)
        total = sum((tmp_path / f"{n}.png").stat().st_size for n in "ab")
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(row_max_bytes=total - 1),
                        [{"id": "a", "src": "a.png"},
                         {"id": "b", "src": "b.png"}])
        assert rc == 1

    def test_E9_format_allowlist(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(formats=["jpeg"]),
                        [{"id": "a", "src": "a.png"}])
        assert rc == 1

    def test_E10_min_width(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 320, 180)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(min_width=640),
                        [{"id": "a", "src": "a.png"}])
        assert rc == 1

    def test_A1_near_cap_advisory_only(self, tmp_path, monkeypatch):
        p = write_card(tmp_path, "a.png", 640, 360)
        size = p.stat().st_size
        grid = self.grid0(max_bytes=int(size / 0.95))
        rc, _ = run_cli(tmp_path, monkeypatch, grid,
                        [{"id": "a", "src": "a.png"}])
        assert rc == 0
        rc, _ = run_cli(tmp_path, monkeypatch, grid,
                        [{"id": "a", "src": "a.png"}],
                        extra=["--strict-advisories"])
        assert rc == 1

    def test_A2_undeclared_dims(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png"}])
        assert rc == 0
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png"}],
                        extra=["--strict-advisories"])
        assert rc == 1

    def test_card_aspect_override_wins(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 640)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(columns=1),
                        [{"id": "a", "src": "a.png", "aspect": "1:1"}])
        assert rc == 0

    def test_per_row_target_list(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        write_card(tmp_path, "b.png", 400, 400)
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(columns=1, target_aspect=["16:9", "1:1"]),
                        [{"id": "a", "src": "a.png"},
                         {"id": "b", "src": "b.png"}])
        assert rc == 0

    def test_per_row_target_last_extends(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 400, 400)
        write_card(tmp_path, "b.png", 400, 400)
        rc, _ = run_cli(tmp_path, monkeypatch,
                        self.grid0(columns=1, target_aspect=["16:9", "1:1"]),
                        [{"id": "a", "src": "a.png", "row": 2},
                         {"id": "b", "src": "b.png", "row": 7}])
        assert rc == 0

    def test_explicit_row_grouping(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        write_card(tmp_path, "b.png", 321, 180)
        # same explicit row -> E6 despite document order
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png", "row": 1},
                         {"id": "b", "src": "b.png", "row": 1}])
        assert rc == 1

    def test_bad_row_value_input_error(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, self.grid0(),
                    [{"id": "a", "src": "a.png", "row": 0}])

    def test_no_target_matches_any(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 480)
        rc, _ = run_cli(tmp_path, monkeypatch, {"columns": 1},
                        [{"id": "a", "src": "a.png"}])
        assert rc == 0


# ---------------------------------------------------------------- audit

class TestCheckAudit:
    def grid0(self):
        return {"columns": 1, "target_aspect": "16:9", "max_bytes": 100000}

    def test_clean_check_passes(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png"}], extra=["--check"])
        assert rc == 0

    def test_tampered_ratio_flagged(self, tmp_path, monkeypatch):
        # lie in the census -> the audit re-probe must catch it
        real = M.judge

        def lying(grid, cards, root):
            f, a, c, r = real(grid, cards, root)
            for rec in c:
                if rec["id"] == "a":
                    rec["ratio"] += 0.5
            return f, a, c, r
        monkeypatch.setattr(M, "judge", lying)
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png"}], extra=["--check"])
        assert rc == 2

    def test_tampered_e4_verdict_flagged(self, tmp_path, monkeypatch):
        real = M.judge

        def dropping(grid, cards, root):
            f, a, c, r = real(grid, cards, root)
            f[:] = [x for x in f if x["law"] != "E4"]  # hide a real break
            return f, a, c, r
        monkeypatch.setattr(M, "judge", dropping)
        write_card(tmp_path, "a.png", 640, 480)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid0(),
                        [{"id": "a", "src": "a.png"}], extra=["--check"])
        assert rc == 2

    def test_tampered_e6_row_flagged(self, tmp_path, monkeypatch):
        real = M.judge

        def dropping(grid, cards, root):
            f, a, c, r = real(grid, cards, root)
            f[:] = [x for x in f if x["law"] != "E6"]
            return f, a, c, r
        monkeypatch.setattr(M, "judge", dropping)
        write_card(tmp_path, "a.png", 320, 180)
        write_card(tmp_path, "b.png", 321, 180)
        grid = self.grid0()
        grid["columns"] = 2
        rc, _ = run_cli(tmp_path, monkeypatch, grid,
                        [{"id": "a", "src": "a.png"},
                         {"id": "b", "src": "b.png"}], extra=["--check"])
        assert rc == 2


# ---------------------------------------------------------------- output

class TestOutput:
    def grid(self, **kw):
        g = {"columns": 1, "target_aspect": "16:9", "max_bytes": 100000}
        g.update(kw)
        return g

    def test_json_envelope_shape(self, tmp_path, monkeypatch, capsys):
        write_card(tmp_path, "a.png", 640, 360)
        mf = tmp_path / "grid.json"
        mf.write_text(manifest(self.grid(),
                               [{"id": "a", "src": "a.png", "width": 640,
                                 "height": 360}]))
        rc, _ = M.run([str(mf), "--json"])
        assert rc == 0
        d = json.loads(capsys.readouterr().out)
        assert d["schema"] == "l3-portfolio/img-grid/v1"
        assert d["version"] == "1.0.0"
        assert d["laws"] == []
        assert d["census"][0]["width"] == 640
        assert d["census"][0]["ratio"] == pytest.approx(16 / 9)
        assert d["grid"]["targets"] == [pytest.approx(16 / 9)]
        assert "NaN" not in json.dumps(d)
        assert "Infinity" not in json.dumps(d)

    def test_markdown_table(self, tmp_path, monkeypatch, capsys):
        write_card(tmp_path, "a.png", 640, 360)
        rc, _ = run_cli(tmp_path, monkeypatch, self.grid(),
                        [{"id": "a", "src": "a.png"}], extra=["--markdown"])
        out = capsys.readouterr().out
        assert "# Image aspect-grid audit" in out
        assert "| a | 1 | 640x360 | 1.7778 | 1.7778 | 0.00% |" in out

    def test_out_file_and_stderr_note(self, tmp_path, monkeypatch, capsys):
        write_card(tmp_path, "a.png", 640, 360)
        outp = tmp_path / "rep.md"
        run_cli(tmp_path, monkeypatch, self.grid(),
                [{"id": "a", "src": "a.png"}],
                extra=["--markdown", "--out", str(outp)])
        cap = capsys.readouterr()
        assert "report: " in cap.err and cap.out == ""
        assert "aspect-grid" in outp.read_text()

    def test_out_refuses_protected(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        guarded = tmp_path / "ZWork" / "x.md"
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, self.grid(),
                    [{"id": "a", "src": "a.png"}],
                    extra=["--out", str(guarded)])
        assert not guarded.parent.exists()

    def test_version(self, capsys):
        rc = M.main(["--version"])
        d = json.loads(capsys.readouterr().out)
        assert rc == 0 and d["schema"].endswith("/v1")
        assert d["cap"] == 5_000_000

    def test_demo_fixture_then_judges_clean(self, tmp_path, monkeypatch,
                                            capsys):
        demo = tmp_path / "demo"
        rc, txt = M.run(["--demo-fixture", str(demo)])
        assert rc == 0 and (demo / "grid.json").is_file()
        rc2, _ = M.run([str(demo / "grid.json"), "--check", "--json"])
        assert rc2 == 0
        d = json.loads(capsys.readouterr().out)
        assert d["row_count"] == 2 and len(d["census"]) == 4


# ---------------------------------------------------------------- contract

class TestContract:
    def test_no_manifest_rc2(self):
        assert M.main([]) == 2

    def test_zero_cards_rc2(self, tmp_path, monkeypatch):
        mf = tmp_path / "g.json"
        mf.write_text('{"grid": {}, "cards": []}')
        assert M.main([str(mf)]) == 2

    def test_bad_grid_value_raises(self):
        with pytest.raises(M.InputError):
            M.load_manifest('{"grid": {"columns": "x"}, "cards": []}')
        with pytest.raises(M.InputError):
            M.load_manifest('{"grid": {"columns": true}, "cards": []}')
        with pytest.raises(M.InputError):
            M.load_manifest('{"grid": {"min_width": -5}, "cards": []}')

    def test_cli_override_rejects(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        for flag, val in (
                ("--tolerance", "9"), ("--max-bytes", "0"),
                ("--row-max-bytes", "-1"), ("--columns", "0"),
                ("--target", "nonsense")):
            with pytest.raises(M.InputError):
                run_cli(tmp_path, monkeypatch, {},
                        [{"id": "a", "src": "a.png"}],
                        extra=[flag, str(val)])

    def test_columns_override_repacks_rows(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        write_card(tmp_path, "b.png", 321, 180)
        # columns=1 -> two rows -> no E6; columns=2 -> E6
        rc1, _ = run_cli(tmp_path, monkeypatch,
                         {"target_aspect": "16:9"},
                         [{"id": "a", "src": "a.png"},
                          {"id": "b", "src": "b.png"}],
                         extra=["--columns", "1"])
        rc2, _ = run_cli(tmp_path, monkeypatch,
                         {"target_aspect": "16:9"},
                         [{"id": "a", "src": "a.png"},
                          {"id": "b", "src": "b.png"}],
                         extra=["--columns", "2"])
        assert rc1 == 0 and rc2 == 1

    def test_card_max_bytes_override(self, tmp_path, monkeypatch):
        p = write_card(tmp_path, "a.png", 640, 360)
        size = p.stat().st_size
        grid = {"columns": 1, "target_aspect": "16:9", "max_bytes": 10}
        cards = [{"id": "a", "src": "a.png", "max_bytes": size + 1000}]
        rc, _ = run_cli(tmp_path, monkeypatch, grid, cards)
        assert rc == 0

    def test_card_max_bytes_bad_raises(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, {"columns": 1},
                    [{"id": "a", "src": "a.png", "max_bytes": -5}])
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, {"columns": 1},
                    [{"id": "a", "src": "a.png", "aspect": "wat"}])

    def test_bytes_field_type_validated(self, tmp_path, monkeypatch):
        write_card(tmp_path, "a.png", 640, 360)
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, {"columns": 1},
                    [{"id": "a", "src": "a.png", "bytes": "big"}])
        with pytest.raises(M.InputError):
            run_cli(tmp_path, monkeypatch, {"columns": 1},
                    [{"id": "a", "src": "a.png", "bytes": True}])
