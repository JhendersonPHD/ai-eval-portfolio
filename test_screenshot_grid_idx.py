"""Tests for screenshot_grid_idx — viewport + capture-time laws over QA grids.

Fixtures are tiny synthetic PNGs written into pytest ``tmp_path`` (24-byte
header + IHDR is enough; the module never decodes pixels). No live-tree paths
are read, so the suite is deterministic and offline.
"""
import struct
import zlib

import pytest

import screenshot_grid_idx as sgi


# ---------- helpers ----------

def png(path, width, height, *, mtime=None):
    """Write a minimal valid PNG header (plus one IDAT) and stamp its mtime."""
    def chunk(tag, payload):
        body = tag + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00" + b"\x80\x80\x80" * width)
    path.write_bytes(sgi.PNG_SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat)
                     + chunk(b"IEND", b""))
    if mtime is not None:
        import os
        os.utime(path, (mtime, mtime))
    return path


def codes(report):
    return sorted(f["code"] for f in report["findings"])


def one(report, code, file=None):
    hits = [f for f in report["findings"] if f["code"] == code
            and (file is None or f["file"] == file)]
    assert len(hits) == 1, f"expected exactly one {code}, got {report['findings']}"
    return hits[0]


def grid_of(report, slug):
    return {g["slug"]: g for g in report["grids"]}[slug]


# ---------- module surface ----------

def test_schema_constant():
    assert sgi.SCHEMA == "l3-portfolio/screenshot-grid-idx/v1"


def test_viewport_classes_are_the_three_sweep_classes():
    assert sgi.VIEWPORT_CLASSES == ("desktop", "tablet", "mobile")


def test_error_is_valueerror():
    assert issubclass(sgi.GridError, ValueError)


def test_bands_are_disjoint_and_ordered():
    """Width inference is only sound while no width belongs to two classes."""
    seen = set()
    for cls in sgi.VIEWPORT_CLASSES:
        widths = set(sgi.EXPECTED_VIEWPORTS[cls]["widths"])
        assert not (seen & widths), f"{cls} band overlaps a narrower class"
        seen |= widths
    assert max(sgi.EXPECTED_VIEWPORTS["mobile"]["widths"]) \
        < min(sgi.EXPECTED_VIEWPORTS["tablet"]["widths"]) \
        < max(sgi.EXPECTED_VIEWPORTS["tablet"]["widths"]) \
        < min(sgi.EXPECTED_VIEWPORTS["desktop"]["widths"])


def test_bands_match_the_breakpoint_ladder_source():
    """Bands are consumed from css_breakpoint_device_ladder_cli.DEFAULT_LADDER.

    Hard-coded rather than imported: the ladder CLI lives in scripts/ and pulls
    its own deps, so the contract is asserted as numbers. If the ladder moves,
    this test is the tripwire.
    """
    assert sgi.EXPECTED_VIEWPORTS["mobile"]["widths"] == (320, 360, 375, 390, 414, 440)
    assert sgi.EXPECTED_VIEWPORTS["tablet"]["widths"] == (768, 834, 1024)
    assert sgi.EXPECTED_VIEWPORTS["desktop"]["widths"] == (1280, 1440)


def test_min_heights_are_shortest_real_viewport_per_band():
    assert sgi.EXPECTED_VIEWPORTS["mobile"]["min_height"] == 568   # iPhone SE 320x568
    assert sgi.EXPECTED_VIEWPORTS["tablet"]["min_height"] == 768   # iPad landscape 1024x768
    assert sgi.EXPECTED_VIEWPORTS["desktop"]["min_height"] == 720  # laptop 1280x720


def test_default_max_skew_is_positive_int():
    assert isinstance(sgi.DEFAULT_MAX_SKEW_S, int)
    assert sgi.DEFAULT_MAX_SKEW_S > 0
    assert sgi.FUTURE_TOLERANCE_S > 0


# ---------- read_png_dims ----------

def test_read_png_dims_reads_ihdr(tmp_path):
    p = png(tmp_path / "a.png", 1440, 900)
    assert sgi.read_png_dims(p) == (1440, 900)


def test_read_png_dims_handles_tall_fullpage_capture(tmp_path):
    p = png(tmp_path / "tall.png", 390, 31120)
    assert sgi.read_png_dims(p) == (390, 31120)


@pytest.mark.parametrize("payload", [
    b"",
    b"\x89PNG\r\n\x1a\n",
    b"\x89PNG\r\n\x1a\n" + b"\x00" * 12,
    b"GIF89a" + b"\x00" * 32,
])
def test_read_png_dims_rejects_non_png(tmp_path, payload):
    p = tmp_path / "bad.png"
    p.write_bytes(payload)
    with pytest.raises(sgi.GridError):
        sgi.read_png_dims(p)


def test_read_png_dims_rejects_zero_dimension(tmp_path):
    p = tmp_path / "zero.png"
    p.write_bytes(sgi.PNG_SIGNATURE + b"\x00\x00\x00\x0dIHDR"
                  + struct.pack(">II", 0, 900) + b"\x08\x02\x00\x00\x00")
    with pytest.raises(sgi.GridError):
        sgi.read_png_dims(p)


# ---------- parse_shot_name ----------

@pytest.mark.parametrize("name,slug,viewport,declared", [
    ("home__desktop.png", "home", "desktop", None),
    ("docs__tablet.png", "docs", "tablet", None),
    ("pricing__mobile.png", "pricing", "mobile", None),
    ("mobile-390.png", "root", "mobile", (390, None)),
    ("desktop-1280.png", "root", "desktop", (1280, None)),
    ("hub-1280x720-full.png", "hub", None, (1280, 720)),
    ("matrix-390x844.png", "matrix", None, (390, 844)),
    ("agent-zombie-trace-mobile-390.png", "agent-zombie-trace", "mobile", (390, None)),
    ("hub-jepa-card-desktop.png", "hub-jepa-card", "desktop", None),
    ("home-desktop-fold.png", "home", "desktop", None),
])
def test_parse_shot_name(name, slug, viewport, declared):
    assert sgi.parse_shot_name(name) == (slug, viewport, declared)


def test_parse_shot_name_strips_mode_tokens_from_slug():
    """`full`/`fold`/`viewport` are capture modes, not page identity."""
    assert sgi.parse_shot_name("hub-desktop-full.png")[0] == "hub"
    assert sgi.parse_shot_name("hub-desktop-viewport.png")[0] == "hub"


def test_parse_shot_name_keeps_a_non_viewport_digit_run_out_of_declared():
    """`hk12` is a page id, not a 12 px width; only 3-4 digit tokens count."""
    slug, viewport, declared = sgi.parse_shot_name("mobile-390-hk12.png")
    assert (slug, viewport, declared) == ("hk12", "mobile", (390, None))


def test_parse_shot_name_is_case_insensitive():
    assert sgi.parse_shot_name("Home__Desktop.PNG") == ("home", "desktop", None)


# ---------- infer_viewport ----------

@pytest.mark.parametrize("width,cls", [
    (320, "mobile"), (390, "mobile"), (440, "mobile"),
    (768, "tablet"), (834, "tablet"), (1024, "tablet"),
    (1280, "desktop"), (1440, "desktop"),
])
def test_infer_viewport_known_widths(width, cls):
    assert sgi.infer_viewport(width) == cls


@pytest.mark.parametrize("width", [0, 100, 500, 1100, 1920, 2560])
def test_infer_viewport_unknown_width_is_none(width):
    assert sgi.infer_viewport(width) is None


def test_infer_viewport_ambiguous_band_is_none():
    spec = {"mobile": {"widths": (390,), "min_height": 568},
            "tablet": {"widths": (390,), "min_height": 768}}
    assert sgi.infer_viewport(390, spec) is None


def test_infer_viewport_rejects_non_int():
    with pytest.raises(sgi.GridError):
        sgi.infer_viewport("390")
    with pytest.raises(sgi.GridError):
        sgi.infer_viewport(True)


def test_infer_viewport_rejects_empty_spec():
    with pytest.raises(sgi.GridError):
        sgi.infer_viewport(390, {})


# ---------- request validation (bad call refused, bad shot reported) ----------

def test_missing_directory_raises(tmp_path):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path / "nope")


def test_non_path_directory_raises():
    with pytest.raises(sgi.GridError):
        sgi.index_grid(42)


@pytest.mark.parametrize("classes", [(), [], "desktop", ["desktop", "desktop"],
                                     ["desktop", "watch"], None, 7])
def test_bad_classes_raise(tmp_path, classes):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, classes=classes)


@pytest.mark.parametrize("skew", [-1, 1.5, "900", None, True])
def test_bad_max_skew_raises(tmp_path, skew):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, max_skew_s=skew)


@pytest.mark.parametrize("spec", [
    {}, {"desktop": {"widths": (1280,)}}, {"desktop": {"widths": (), "min_height": 720}},
    {"desktop": {"widths": 1280, "min_height": 720}},
    {"desktop": {"widths": (0,), "min_height": 720}},
    {"desktop": {"widths": (1280,), "min_height": 0}},
    {"desktop": {"widths": ("1280",), "min_height": 720}},
    {"desktop": {"widths": (1280,), "min_height": True}},
    {"desktop": "nope"},
])
def test_bad_expected_spec_raises(tmp_path, spec):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, expected=spec)


def test_expected_spec_missing_requested_class_raises(tmp_path):
    spec = {"desktop": {"widths": (1280,), "min_height": 720}}
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, classes=("desktop", "mobile"), expected=spec)


def test_bad_reference_s_raises(tmp_path):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, reference_s="now")


def test_bad_recursive_raises(tmp_path):
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path, recursive="yes")


# ---------- air-gap ----------

@pytest.mark.parametrize("name", [
    "l2-desktop.png", "glassthorn-mobile.png", "probate-tablet.png",
    "explicit-mobile.png", "nsfw-desktop.png", "uncensored-mobile.png",
])
def test_airgap_word_in_filename_raises(tmp_path, name):
    png(tmp_path / name, 1440, 900)
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path)


@pytest.mark.parametrize("name", [
    "home-192.168.1.20-desktop.png", "home-10.0.0.4-mobile.png",
    "home-172.16.0.9-tablet.png",
])
def test_raw_lan_ip_in_filename_raises(tmp_path, name):
    png(tmp_path / name, 1440, 900)
    with pytest.raises(sgi.GridError):
        sgi.index_grid(tmp_path)


def test_non_private_ip_like_token_is_not_an_airgap_violation(tmp_path):
    png(tmp_path / "home-127.0.0.1-desktop.png", 1440, 900)
    report = sgi.index_grid(tmp_path)
    assert report["totals"]["files"] == 1


# ---------- coverage laws ----------

def test_complete_grid_has_no_findings(tmp_path):
    for cls, (w, h) in {"desktop": (1440, 900), "tablet": (834, 1112),
                        "mobile": (390, 844)}.items():
        png(tmp_path / f"home__{cls}.png", w, h, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path)
    assert report["findings"] == []
    assert report["totals"] == {"files": 3, "grids": 1, "complete_grids": 1,
                               "findings": 0, "violations": 0, "advisories": 0}
    assert grid_of(report, "home")["complete"] is True


def test_missing_viewport_is_a_violation(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path)
    assert codes(report) == ["missing_viewport"]
    f = one(report, "missing_viewport")
    assert f["severity"] == sgi.VIOLATION
    assert f["slug"] == "home" and "tablet" in f["detail"]
    assert f["file"] == "."  # names the directory whose grid is incomplete
    assert report["totals"]["violations"] == 1


def test_classes_subset_suppresses_the_other_missing_viewports(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert report["findings"] == []
    assert report["totals"]["complete_grids"] == 1


def test_duplicate_viewport_is_a_violation(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__desktop-fold.png", 1440, 720, mtime=1_700_000_000)
    png(tmp_path / "home__tablet.png", 834, 1112, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path)
    assert codes(report) == ["duplicate_viewport"]
    f = one(report, "duplicate_viewport")
    assert f["severity"] == sgi.VIOLATION
    assert "home__desktop-fold.png" in f["detail"]
    assert grid_of(report, "home")["complete"] is False


def test_unknown_viewport_is_an_advisory_not_a_violation(tmp_path):
    """A screenshot with no viewport signal is indexed, never silently dropped.

    No file in the set carries a viewport signal, so it is not a grid: the
    coverage law is not applied (a chart PNG is not a missing desktop shot) and
    no pixel law fires, because the band to check it against is unknown.
    """
    png(tmp_path / "home__banner.png", 1440, 100, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    f = one(report, "unknown_viewport", "home__banner.png")
    assert f["severity"] == sgi.ADVISORY
    assert f["slug"] == "home-banner"
    assert codes(report) == ["unknown_viewport"]
    assert report["totals"]["advisories"] == 1
    assert report["totals"]["violations"] == 0
    assert grid_of(report, "home-banner")["is_grid"] is False
    assert grid_of(report, "home-banner")["complete"] is False


def test_partial_viewport_signal_still_enforces_coverage(tmp_path):
    """One recognised viewport makes the set a grid: the rest must be there."""
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__banner.png", 1440, 100, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert grid_of(report, "home-banner")["is_grid"] is False
    assert grid_of(report, "home")["is_grid"] is True
    assert codes(report) == ["missing_viewport", "unknown_viewport"]
    assert one(report, "missing_viewport")["slug"] == "home"
    assert one(report, "missing_viewport")["severity"] == sgi.VIOLATION


def test_width_token_names_the_viewport_class(tmp_path):
    """The live convention: dimensions in the name, no class word."""
    png(tmp_path / "hub-1280x720-full.png", 1280, 720, mtime=1_700_000_000)
    png(tmp_path / "hub-390x844-full.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert report["findings"] == []
    files = {f["name"]: f for f in grid_of(report, "hub")["files"]}
    assert files["hub-1280x720-full.png"]["viewport"] == "desktop"
    assert files["hub-1280x720-full.png"]["viewport_source"] == "width"
    assert files["hub-390x844-full.png"]["viewport"] == "mobile"


def test_class_token_wins_over_width_token(tmp_path):
    """`mobile-1280.png` is a mobile shot by name; the pixel law still fires."""
    png(tmp_path / "home-mobile-1280.png", 1280, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("mobile",))
    files = grid_of(report, "home")["files"]
    assert files[0]["viewport"] == "mobile"
    assert files[0]["viewport_source"] == "token"
    assert one(report, "width_out_of_band")["severity"] == sgi.VIOLATION


def test_uninferable_width_token_stays_unknown(tmp_path):
    png(tmp_path / "home-1920x1080.png", 1920, 1080, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert one(report, "unknown_viewport")["severity"] == sgi.ADVISORY


def test_grids_are_separated_by_slug(tmp_path):
    for page in ("home", "pricing"):
        for cls, (w, h) in {"desktop": (1440, 900), "mobile": (390, 844)}.items():
            png(tmp_path / f"{page}__{cls}.png", w, h, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert [g["slug"] for g in report["grids"]] == ["home", "pricing"]
    assert report["totals"]["grids"] == 2
    assert report["totals"]["complete_grids"] == 2


def test_non_png_files_are_ignored(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    (tmp_path / "report.md").write_text("# not a screenshot\n")
    (tmp_path / "results.json").write_text("{}\n")
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert report["totals"]["files"] == 1
    assert report["findings"] == []


def test_recursive_false_ignores_subdirectories(tmp_path):
    (tmp_path / "sub").mkdir()
    png(tmp_path / "sub" / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    assert sgi.index_grid(tmp_path, classes=("desktop",))["totals"]["files"] == 0
    assert sgi.index_grid(tmp_path, classes=("desktop",), recursive=True)["totals"]["files"] == 1


def test_empty_directory_is_a_clean_empty_report(tmp_path):
    report = sgi.index_grid(tmp_path)
    assert report["grids"] == []
    assert report["findings"] == []
    assert report["totals"]["files"] == 0


# ---------- viewport honesty ----------

def test_width_out_of_band_is_a_violation(tmp_path):
    png(tmp_path / "home__desktop.png", 1044, 1492, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    f = one(report, "width_out_of_band")
    assert f["severity"] == sgi.VIOLATION
    assert "1044px" in f["detail"] and "1280/1440" in f["detail"]


def test_height_below_viewport_is_a_violation(tmp_path):
    """A cropped strip is not a viewport capture, however wide it is."""
    png(tmp_path / "home__mobile.png", 390, 292, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("mobile",))
    f = one(report, "height_below_viewport")
    assert f["severity"] == sgi.VIOLATION
    assert "292px" in f["detail"] and "568px" in f["detail"]


def test_fullpage_capture_passes_the_height_law(tmp_path):
    png(tmp_path / "home__mobile.png", 390, 31120, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("mobile",))
    assert report["findings"] == []


def test_declared_width_mismatch_is_a_violation(tmp_path):
    """The live lie: `matrix-1280x720.png` whose pixels are 1044 px wide."""
    png(tmp_path / "matrix-1280x720.png", 1044, 1492, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    f = one(report, "declared_width_mismatch")
    assert f["severity"] == sgi.VIOLATION
    assert "declares 1280px" in f["detail"] and "1044px" in f["detail"]


def test_matching_declared_width_is_not_a_finding(tmp_path):
    png(tmp_path / "hub-1280x720-full.png", 1280, 720, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert report["findings"] == []


def test_custom_expected_band_replaces_the_default(tmp_path):
    png(tmp_path / "home__desktop.png", 1920, 1080, mtime=1_700_000_000)
    spec = {"desktop": {"widths": (1920,), "min_height": 1080}}
    assert sgi.index_grid(tmp_path, classes=("desktop",), expected=spec)["findings"] == []
    assert "width_out_of_band" in codes(sgi.index_grid(tmp_path, classes=("desktop",)))


def test_unreadable_image_is_a_violation_and_never_raises(tmp_path):
    (tmp_path / "home__desktop.png").write_bytes(b"not a png at all")
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    f = one(report, "unreadable_image")
    assert f["severity"] == sgi.VIOLATION
    assert grid_of(report, "home")["files"][0]["width"] is None
    # coverage law still applies to the file we could not read
    assert "missing_viewport" not in codes(report)


def test_unreadable_image_suppresses_the_pixel_laws(tmp_path):
    (tmp_path / "home__desktop.png").write_bytes(b"nope")
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert codes(report) == ["unreadable_image"]


# ---------- capture coherence ----------

def test_stale_viewport_is_a_violation(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000 + 3600)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    f = one(report, "stale_viewport", "home__desktop.png")
    assert f["severity"] == sgi.VIOLATION
    assert "3600s" in f["detail"]
    assert grid_of(report, "home")["skew_s"] == 3600


def test_skew_within_the_limit_is_clean(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000 + 899)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert report["findings"] == []
    assert grid_of(report, "home")["skew_s"] == 899


def test_skew_limit_is_exclusive_at_the_boundary(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000 + 900)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert report["findings"] == []


def test_stale_shot_is_measured_against_its_own_grid_only(tmp_path):
    """Two pages captured in different sweeps are each internally coherent."""
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    png(tmp_path / "home__mobile.png", 390, 844, mtime=1_700_000_000 + 5)
    png(tmp_path / "pricing__desktop.png", 1440, 900, mtime=1_700_000_000 + 999_999)
    png(tmp_path / "pricing__mobile.png", 390, 844, mtime=1_700_000_000 + 999_999 + 5)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"))
    assert report["findings"] == []


def test_future_timestamp_only_fires_with_a_reference(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=2_000_000_000)
    assert sgi.index_grid(tmp_path, classes=("desktop",))["findings"] == []
    report = sgi.index_grid(tmp_path, classes=("desktop",), reference_s=1_900_000_000)
    f = one(report, "future_timestamp")
    assert f["severity"] == sgi.VIOLATION


def test_future_timestamp_tolerates_small_clock_skew(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    ref = 1_700_000_000 - sgi.FUTURE_TOLERANCE_S
    assert sgi.index_grid(tmp_path, classes=("desktop",), reference_s=ref)["findings"] == []
    ref = 1_700_000_000 - sgi.FUTURE_TOLERANCE_S - 1
    assert "future_timestamp" in codes(
        sgi.index_grid(tmp_path, classes=("desktop",), reference_s=ref))


def test_captured_at_is_utc_iso8601(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert report["grids"][0]["files"][0]["captured_at"] == "2023-11-14T22:13:20Z"


def test_zero_mtime_is_reported_not_crashed(tmp_path):
    import os
    p = png(tmp_path / "home__desktop.png", 1440, 900)
    os.utime(p, (0, 0))
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    assert one(report, "timestamp_unreadable")["severity"] == sgi.VIOLATION
    entry = grid_of(report, "home")["files"][0]
    assert entry["mtime_s"] is None and entry["captured_at"] is None
    assert grid_of(report, "home")["skew_s"] is None


# ---------- report shape / determinism ----------

def test_report_is_deterministic_regardless_of_file_creation_order(tmp_path):
    names = [("home__desktop.png", 1440, 900), ("home__tablet.png", 834, 1112),
             ("home__mobile.png", 390, 844)]
    for name, w, h in names:
        png(tmp_path / name, w, h, mtime=1_700_000_000)
    first = sgi.index_grid(tmp_path)
    other = tmp_path / "again"
    other.mkdir()
    for name, w, h in reversed(names):
        png(other / name, w, h, mtime=1_700_000_000)
    second = sgi.index_grid(other)
    assert [g["slug"] for g in first["grids"]] == [g["slug"] for g in second["grids"]]
    assert [f["name"] for f in first["grids"][0]["files"]] == \
           [f["name"] for f in second["grids"][0]["files"]]


def test_findings_are_sorted(tmp_path):
    png(tmp_path / "zeta__desktop.png", 1044, 100, mtime=1_700_000_000)
    png(tmp_path / "alpha__mobile.png", 390, 100, mtime=1_700_000_000 + 5000)
    report = sgi.index_grid(tmp_path)
    keys = [(f["file"], f["slug"], f["code"]) for f in report["findings"]]
    assert keys == sorted(keys)


def test_report_top_level_keys():
    report = sgi.index_grid(".")
    assert set(report) == {"schema", "directory", "classes", "max_skew_s",
                           "grids", "findings", "totals"}
    assert set(report["totals"]) == {"files", "grids", "complete_grids",
                                     "findings", "violations", "advisories"}


def test_totals_severity_split_adds_up():
    report = sgi.index_grid(".")
    t = report["totals"]
    assert t["violations"] + t["advisories"] == t["findings"] == len(report["findings"])


def test_grid_entry_shape(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    grid = sgi.index_grid(tmp_path, classes=("desktop",))["grids"][0]
    assert set(grid) == {"slug", "subdir", "files", "viewports", "is_grid", "newest_s",
                         "oldest_s", "skew_s", "complete"}
    assert grid["subdir"] == "."
    assert set(grid["files"][0]) == {"name", "relpath", "viewport", "declared",
                                     "viewport_source", "width", "height", "bytes",
                                     "mtime_s", "captured_at", "age_s"}


# ---------- summarise / render_markdown ----------

def test_summarise_clean_grid(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    assert sgi.summarise(sgi.index_grid(tmp_path, classes=("desktop",))) == {
        "files": 1, "grids": 1, "complete_grids": 1, "violations": 0,
        "advisories": 0, "codes": []}


def test_summarise_lists_codes_once(tmp_path):
    png(tmp_path / "a__desktop.png", 1044, 100, mtime=1_700_000_000)
    png(tmp_path / "b__desktop.png", 1044, 100, mtime=1_700_000_000)
    summary = sgi.summarise(sgi.index_grid(tmp_path, classes=("desktop",)))
    assert summary["codes"] == ["height_below_viewport", "width_out_of_band"]


def test_render_markdown_clean_grid(tmp_path):
    png(tmp_path / "home__desktop.png", 1440, 900, mtime=1_700_000_000)
    md = sgi.render_markdown(sgi.index_grid(tmp_path, classes=("desktop",)))
    assert md.startswith("# Screenshot grid index —")
    assert "| home | desktop | `home__desktop.png` | 1440x900 | 2023-11-14T22:13:20Z | 0s |" in md
    assert md.endswith("No findings.\n")


def test_render_markdown_renders_findings_and_is_stable(tmp_path):
    png(tmp_path / "home__desktop.png", 1044, 100, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",))
    md = sgi.render_markdown(report)
    assert "| severity | code | page | file | detail |" in md
    assert "width_out_of_band" in md and "height_below_viewport" in md
    assert md == sgi.render_markdown(report)


def test_render_markdown_marks_unreadable_and_unknown(tmp_path):
    (tmp_path / "home__desktop.png").write_bytes(b"nope")
    png(tmp_path / "home__banner.png", 1440, 900, mtime=1_700_000_000)
    md = sgi.render_markdown(sgi.index_grid(tmp_path, classes=("desktop",)))
    assert "| unreadable |" in md
    assert "| home-banner | ? | `home__banner.png` |" in md


# ---------- live-tree invariant (law, not a count pin) ----------

def test_live_contact_sheet_grid_is_complete_and_clean():
    """runs/viewport-contact-sheet/ is the declared canonical 3-class grid.

    Asserts the grid law holds, never a file count: adding a page or a
    viewport to the sweep is fine, leaving one missing or off-band is not.
    """
    from pathlib import Path
    sheet = Path(__file__).resolve().parent / "runs" / "viewport-contact-sheet"
    if not sheet.is_dir():
        pytest.skip("viewport contact sheet not present in this checkout")
    report = sgi.index_grid(sheet)
    assert report["totals"]["files"] > 0
    assert report["totals"]["complete_grids"] == report["totals"]["grids"]
    assert report["findings"] == [], report["findings"]


# ---------- recursive grouping ----------

def test_same_name_in_two_subdirs_is_two_grids(tmp_path):
    """`mobile-390.png` under two dirs is two pages, never one duplicate."""
    for sub in ("wave-a", "wave-b"):
        (tmp_path / sub).mkdir()
        png(tmp_path / sub / "mobile-390.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("mobile",), recursive=True)
    assert report["totals"]["files"] == 2
    assert report["totals"]["grids"] == 2
    assert codes(report) == []
    assert [g["subdir"] for g in report["grids"]] == ["wave-a", "wave-b"]
    assert {f["relpath"] for g in report["grids"] for f in g["files"]} == \
        {"wave-a/mobile-390.png", "wave-b/mobile-390.png"}


def test_recursive_findings_carry_the_relative_path(tmp_path):
    (tmp_path / "sub").mkdir()
    png(tmp_path / "sub" / "home__desktop.png", 1044, 900, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("desktop",), recursive=True)
    assert one(report, "width_out_of_band")["file"] == "sub/home__desktop.png"


def test_recursive_duplicate_within_one_dir_still_fires(tmp_path):
    (tmp_path / "sub").mkdir()
    png(tmp_path / "sub" / "home__mobile.png", 390, 844, mtime=1_700_000_000)
    png(tmp_path / "sub" / "home__mobile-fold.png", 390, 844, mtime=1_700_000_000)
    report = sgi.index_grid(tmp_path, classes=("mobile",), recursive=True)
    f = one(report, "duplicate_viewport")
    assert "sub/home__mobile-fold.png" in f["detail"]


def test_recursive_stale_viewport_is_scoped_to_its_subdir(tmp_path):
    """Skew is measured inside one directory, never across directories."""
    for sub, base in (("old", 1_600_000_000), ("new", 1_700_000_000)):
        (tmp_path / sub).mkdir()
        png(tmp_path / sub / "home__desktop.png", 1440, 900, mtime=base)
        png(tmp_path / sub / "home__mobile.png", 390, 844, mtime=base + 5)
    report = sgi.index_grid(tmp_path, classes=("desktop", "mobile"), recursive=True)
    assert report["findings"] == []
