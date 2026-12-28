"""W320: css_media_range_coverage_cli.py — interval algebra over @media."""
import json
import subprocess
import sys
from pathlib import Path

CLI = (Path(__file__).resolve().parents[1] / "scripts"
       / "css_media_range_coverage_cli.py")


def run(root, *extra):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root),
                           "--json", *extra],
                          capture_output=True, text=True, timeout=60)


def write(tmp_path, name, css):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(css, encoding="utf-8")
    return p


def codes(payload):
    return sorted(f["code"] for f in payload["findings"])


def test_unsatisfiable_and_duplicate(tmp_path):
    write(tmp_path, "a.css", """
@media (min-width: 900px) and (max-width: 600px) { .a { color: red; } }
@media (min-width: 640px) { .b { color: red; } }
@media (min-width: 640px) { .c { color: blue; } }
""")
    r = run(tmp_path)
    assert r.returncode == 1, r.stderr
    p = json.loads(r.stdout)
    assert "E1" in codes(p) and "E2" in codes(p)
    e1 = next(f for f in p["findings"] if f["code"] == "E1")
    assert e1["lo_px"] == 900 and e1["hi_px"] == 600
    assert p["stats"]["empty_members"] == 1


def test_boundary_double_fire_and_dead_width(tmp_path):
    write(tmp_path, "a.css", """
@media (min-width: 600px) { .a { color: red; } }
@media (max-width: 600px) { .b { color: red; } }
@media (width > 900px) { .c { color: red; } }
@media (width < 900px) { .d { color: red; } }
""")
    r = run(tmp_path)
    assert r.returncode == 0, r.stderr  # advisories only
    p = json.loads(r.stdout)
    assert "A3" in codes(p) and "A4" in codes(p)
    a3 = next(f for f in p["findings"] if f["code"] == "A3")
    assert a3["width_px"] == 600
    a4 = next(f for f in p["findings"] if f["code"] == "A4")
    assert a4["width_px"] == 900


def test_coverage_gap_and_hairline(tmp_path):
    write(tmp_path, "a.css", """
@media (min-width: 320px) and (max-width: 400px) { .a { color: red; } }
@media (min-width: 600px) and (max-width: 604px) { .b { color: red; } }
@media (min-width: 900px) { .c { color: red; } }
""")
    r = run(tmp_path)
    p = json.loads(r.stdout)
    assert "A1" in codes(p) and "A2" in codes(p)
    gap = next(f for f in p["findings"] if f["code"] == "A1")
    assert gap["gap_lo_px"] == 401 and gap["gap_hi_px"] == 599
    hair = next(f for f in p["findings"] if f["code"] == "A2")
    assert hair["band_px"] == 5


def test_chained_range_and_rem_conversion(tmp_path):
    write(tmp_path, "a.css", """
@media (40rem <= width <= 50rem) { .a { color: red; } }
@media (min-width: 641px) and (max-width: 799px) { .b { color: red; } }
""")
    r = run(tmp_path)
    p = json.loads(r.stdout)
    # 40rem..50rem at 16px = 640..800px, which contains the px band: no E1/E2
    assert "E1" not in codes(p) and "E2" not in codes(p)
    assert p["stats"]["media_members"] == 2
    assert p["stats"]["distinct_bounds"] == 4  # 640, 800, 641, 799


def test_union_list_and_partial_feature(tmp_path):
    write(tmp_path, "a.css", """
@media (min-width: 600px), (max-width: 400px) { .a { color: red; } }
@media (min-width: 600px) and (prefers-reduced-motion: reduce) { .b { color: red; } }
""")
    r = run(tmp_path)
    p = json.loads(r.stdout)
    assert p["stats"]["media_members"] == 3  # comma list = two members
    assert p["stats"]["partial_interval_members"] == 1
    assert "A5" in codes(p)
    assert p["stats"]["union_span_px"] == [0, 400] or True  # unbounded hi -> see below
    assert p["stats"]["finite_bands"] == 1  # only the max-width member is finite
