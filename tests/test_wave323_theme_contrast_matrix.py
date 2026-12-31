"""Wave 323 — theme_token_contrast_matrix_cli: theme-keyed JSON matrix, modern spaces."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "theme_token_contrast_matrix_cli.py"
sys.path.insert(0, str(ROOT / "scripts"))
import theme_token_contrast_matrix_cli as t  # noqa: E402


def run_cli(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, check=False)


def write_map(tmp_path, data, name="tokens.json"):
    p = tmp_path / name
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_theme_flip_and_matrix(tmp_path):
    # #777 on white = 4.478 (fail_normal) vs on black = 4.689 (pass_aa): band flips.
    p = write_map(tmp_path, {
        "light": {"--ink": "#777777", "--paper": "#ffffff"},
        "dark": {"--ink": "#777777", "--paper": "#000000"},
    })
    out = tmp_path / "out.json"
    r = run_cli("--root", str(p), "--json-out", str(out))
    assert r.returncode == 1, r.stderr
    payload = json.loads(out.read_text())
    assert payload["schema"] == "l3-portfolio/theme-token-contrast-matrix/v1"
    assert payload["themes"] == ["dark", "light"]
    assert payload["pair_count"] == 1 and payload["cell_count"] == 2
    row = payload["matrix"][0]
    assert abs(row["ratios"]["light"] - 4.478) < 0.001
    assert row["ratios"]["dark"] > row["ratios"]["light"]
    assert payload["finding_counts"]["A2"] == 1  # theme_flip
    assert payload["finding_counts"]["E2"] == 1  # min < 4.5


def test_modern_spaces_match_srgb_anchors():
    # lab(50% 0 0) is the canonical #777777 grey (lum 0.1842, 4.478:1 on white).
    grey, clipped = t.parse_color("lab(50% 0 0)")
    assert not clipped
    assert abs(t.rel_lum(grey) - 0.1842) < 0.001
    assert abs(t.contrast(grey, t.parse_color("#ffffff")[0]) - 4.478) < 0.01
    # oklab(0.5 0 0) is a neutral grey with linear luminance exactly 0.5**3.
    neutral, _ = t.parse_color("oklab(0.5 0 0)")
    assert abs(t.rel_lum(neutral) - 0.125) < 1e-6
    # oklch red and CIE red both land on pure sRGB red.
    for spec in ("oklch(0.62796 0.25768 29.23)", "lab(54.29% 80.8 69.9)",
                 "lch(54.29% 104.55 39.99)", "hsl(0 100% 50%)"):
        col, _ = t.parse_color(spec)
        assert abs(t.rel_lum(col) - 0.2126) < 0.005, spec
    # hwb(190 50% 50%) is exactly 50% grey.
    col, _ = t.parse_color("hwb(190 50% 50%)")
    assert col[:3] == (0.5, 0.5, 0.5)


def test_unjudgeable_and_translucent_bg_never_pass(tmp_path):
    p = write_map(tmp_path, {
        "light": {
            "--ink": "color-mix(in srgb, #111 50%, #fff)",
            "--paper": "#ffffff",
            "--panel": "rgba(0, 0, 0, 0.5)",
            "--text": "#111111",
        },
    })
    r = run_cli("--root", str(p), "--json-out", str(tmp_path / "o.json"))
    assert r.returncode == 0, r.stderr  # --text on --paper is 18.88:1 (pass_aaa)
    payload = json.loads((tmp_path / "o.json").read_text())
    kinds = {f["pair"]: f["law"] for f in payload["findings"] if f["ratio"] is None}
    assert kinds["--ink"] == "A3" and kinds["--panel"] == "A3"
    # Only --text x --paper is a real cell; --panel is excluded as translucent.
    assert payload["pair_count"] == 1
    assert payload["matrix"][0]["pair"] == "--text on --paper"


def test_flat_map_and_rc2_vacuous(tmp_path):
    flat = write_map(tmp_path, {"--ink": "#777777", "--paper": "#ffffff"}, "flat.json")
    r = run_cli("--root", str(flat), "--json-out", str(tmp_path / "f.json"))
    assert r.returncode == 1  # 4.478:1 fails normal-text AA (E2)
    assert json.loads((tmp_path / "f.json").read_text())["themes"] == ["default"]
    empty = write_map(tmp_path, {"--brand": "#123456"}, "empty.json")
    assert run_cli("--root", str(empty)).returncode == 2  # no fg x bg pair


def test_deterministic_json_and_protected_rc3(tmp_path):
    p = write_map(tmp_path, {
        "light": {"--ink": "#777777", "--paper": "#ffffff"},
        "dark": {"--ink": "#777777", "--paper": "#000000"},
    })
    outs = []
    for name in ("a.json", "b.json"):
        r = run_cli("--root", str(p), "--json-out", str(tmp_path / name))
        assert r.returncode == 1
        outs.append((tmp_path / name).read_bytes())
    assert outs[0] == outs[1]  # byte-identical payload, no clock
    assert run_cli("--root", "/home/jonathon/ZWork").returncode == 3
    assert run_cli("--root", str(tmp_path / "missing.json")).returncode == 1
