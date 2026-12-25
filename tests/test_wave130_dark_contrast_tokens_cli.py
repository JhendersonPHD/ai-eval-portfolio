"""W130 — pins for scripts/portfolio_dark_contrast_tokens_cli.py
(`l3-portfolio/dark-contrast-tokens/v1`).

Five pins, each aimed at a claim the tool makes rather than at its plumbing:

1. the worst-surface law — a token that clears AA on the page background but
   fails on an elevated panel is reported AT THE FAILING surface. Usage sites
   are unknowable at palette level, so a friendliest-surface pass would be a
   lie; the name-suffix role law picks the floor (text 4.5, UI 3.0);
2. soundness — a var cycle, a gradient, a named colour and an undeclared
   indirection land in `unresolved` with a reason and are never counted as
   measured passes, while a declared `var()` fallback IS knowable and resolves;
3. cross-theme drift — a `[data-theme=light]` override that drops a token below
   AA while its dark value clears it is `E3_cross_theme_drift`, the paired
   light ratio is published on the row, and a token both themes fail is NOT
   double-reported as drift;
4. the exit-code contract — 0 clean / 1 errors / 2 usage / 3 SFW, `--strict-ui`
   promoting the 3:1 advisory to an error without touching text findings, and
   rc 3 writing NOTHING at all rather than a partial report;
5. the live `site/` corpus — two runs are byte-identical, every published error
   really sits under its floor, and two hand-checkable WCAG anchors (21:1 for
   black on white, the #767676/#777777 AA boundary) agree with the maths.

Pure `tmp_path` fixtures except pin 5, which reads the repo's own stylesheets
read-only; no network, no clock, no writes outside the passed output paths.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "portfolio_dark_contrast_tokens_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("w130", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # @dataclass resolves cls.__module__ through sys.modules during exec.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


DT = load()

SURFACES = {"--bg": "#0b0d12", "--panel": "#141922", "--panel-inset": "#1b2230"}

WORST_CSS = """
:root{
  --bg:#0b0d12; --panel:#141922; --panel-inset:#1b2230;
  --fg:#e9edf4; --btn-fg:#76818f; --line:#2f3846;
}
"""

CLEAN_CSS = """
:root{ --bg:#0b0d12; --panel:#141922; --fg:#e9edf4; --line:#8fa0b8; }
"""


def write_sheet(root: Path, body: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "x.css").write_text(body, encoding="utf-8")
    return root


def run(root: Path, out_dir: Path, *extra: str) -> dict:
    """Run main() writing both artifacts under `out_dir`; return rc+payload."""
    jout = out_dir / "p.json"
    mout = out_dir / "p.md"
    rc = DT.main(["--root", str(root), "--quiet", "--json-out", str(jout),
                  "--md-out", str(mout), *extra])
    return {"rc": rc, "jpath": jout, "mpath": mout,
            "json": json.loads(jout.read_text(encoding="utf-8"))
            if jout.exists() else None,
            "md": mout.read_text(encoding="utf-8") if mout.exists() else None}


def by_code(payload: dict, code: str) -> list:
    return [f for f in payload["findings"] if f["code"] == code]


def ratios_against(value: str) -> dict:
    """Independent oracle: the tool's own maths, recomputed surface by surface."""
    fg = DT.parse_color(value)
    return {s: DT.contrast_ratio(fg, DT.parse_color(hexv))
            for s, hexv in SURFACES.items()}


def test_worst_surface_law_and_role_split(tmp_path):
    """The verdict is the WORST opaque surface, and the floor is the role's."""
    out = run(write_sheet(tmp_path / "worst", WORST_CSS), tmp_path / "o1")
    payload = out["json"]
    rows = {r["token"]: r for r in payload["sheets"][0]["rows"]}

    # --fg clears AA on all three surfaces; --btn-fg clears only on --bg.
    assert rows["--fg"]["verdict"] == "pass"
    assert rows["--btn-fg"]["verdict"] == "fail"
    oracle = ratios_against("#76818f")
    assert oracle["--bg"] >= DT.AA_TEXT > oracle["--panel-inset"]
    assert rows["--btn-fg"]["surface"] == min(oracle.items(), key=lambda kv: kv[1])[0]
    assert rows["--btn-fg"]["ratio"] == pytest.approx(
        round(min(oracle.values()), 2), abs=0.01)
    assert rows["--btn-fg"]["floor"] == DT.AA_TEXT
    e1 = by_code(payload, "E1_text_pair_below_aa")
    assert [f["token"] for f in e1] == ["--btn-fg"]
    assert e1[0]["surface"] == "--panel-inset" and e1[0]["level"] == "error"

    # --line is a UI boundary: floor 3.0, advisory `A3` by default, and it must
    # never be routed through the text rule even though it also fails 3:1.
    assert rows["--line"]["floor"] == DT.AA_UI
    a3 = by_code(payload, "A3_ui_pair_below_31")
    assert [f["token"] for f in a3] == ["--line"]
    assert a3[0]["level"] == "advisory" and not by_code(payload, "E2_ui_pair_below_31")
    assert payload["census"]["errors"] == 1 and payload["census"]["advisories"] == 1


def test_unresolved_values_are_never_counted_as_passes(tmp_path):
    """Cycles/gradients/named colours/indirection are `unresolved`, not measured;
    a declared var() fallback IS knowable and resolves."""
    root = write_sheet(tmp_path / "unres", """
:root{
  --bg:#0b0d12; --panel:#141922; --fg:#e9edf4;
  --a-fg:var(--b-fg); --b-fg:var(--a-fg);
  --grad-fg:linear-gradient(90deg,#ffffff,#000000);
  --named-fg:tomato;
  --ghost-fg:var(--nope);
  --fb-fg:var(--nope, #ffffff);
}
""")
    payload = run(root, tmp_path / "o2")["json"]
    reasons = {u["token"]: u["reason"] for u in payload["unresolved"]}
    assert reasons == {"--a-fg": "cyclic_var_reference",
                      "--b-fg": "cyclic_var_reference",
                      "--grad-fg": "gradient", "--named-fg": "not_a_color",
                      "--ghost-fg": "var_undefined"}
    sheet = payload["sheets"][0]
    measured = {r["token"] for r in sheet["rows"]}
    assert measured == {"--fg", "--fb-fg"}
    assert sheet["measured"] == len(measured)
    assert payload["census"]["unresolved"] == len(payload["unresolved"]) == 5
    # The fallback colour is the one used, and it is published as a real pass.
    row = [r for r in sheet["rows"] if r["token"] == "--fb-fg"][0]
    assert row["verdict"] == "pass"
    assert row["ratio"] == pytest.approx(min(
        DT.contrast_ratio(DT.parse_color("#ffffff"), DT.parse_color(v))
        for v in ("#0b0d12", "#141922")), 2)   # only two surfaces declared


def test_cross_theme_drift_and_published_light_ratio(tmp_path):
    """A light override that breaks AA the dark value keeps is an error, the row
    carries both ratios, and an always-bad token is not also called drift."""
    root = write_sheet(tmp_path / "drift", """
:root{ --bg:#0b0d12; --panel:#141922; --fg:#e9edf4; --muted:#9aa8bd;
       --dim:#7f7f7f; }
[data-theme=light]{ --bg:#ffffff; --panel:#f2f5fa; --fg:#111820;
                    --muted:#f0f0f0; }
""")
    out = run(root, tmp_path / "o3")
    payload = out["json"]
    drift = by_code(payload, "E3_cross_theme_drift")
    assert [f["token"] for f in drift] == ["--muted"]
    f = drift[0]
    assert f["level"] == "error" and f["theme"] == "light"
    assert f["ratio"] < DT.AA_TEXT and f["floor"] == DT.AA_TEXT
    assert f["note"].startswith("dark ") and " vs light " in f["note"]
    rows = {r["token"]: r for r in payload["sheets"][0]["rows"]}
    assert rows["--muted"]["verdict"] == "pass"          # dark theme is fine
    light_oracle = min(DT.contrast_ratio(DT.parse_color("#f0f0f0"),
                                        DT.parse_color(v))
                      for v in ("#ffffff", "#f2f5fa"))
    assert rows["--muted"]["light"] == pytest.approx(round(light_oracle, 2),
                                                    abs=0.01)
    # --dim is AA-deficient on BOTH palettes (4.40:1 worst dark, 3.66:1 worst
    # light): that is one E1 error and NOT a drift finding — drift requires
    # exactly one side to pass, which is the whole point of the rule.
    assert rows["--dim"]["verdict"] == "fail"
    assert [x["token"] for x in by_code(payload, "E1_text_pair_below_aa")] == [
        "--dim"]
    assert payload["sheets"][0]["has_light"] is True
    assert payload["census"]["errors"] == 2 and out["rc"] == 1


def test_exit_code_contract_and_strict_ui_flip(tmp_path):
    """0 clean, 1 errors, 2 usage faults, 3 SFW — and --strict-ui moves exactly
    the 3:1 UI bucket into errors while --json-out/--md-out stay untouched."""
    clean = run(write_sheet(tmp_path / "clean", CLEAN_CSS), tmp_path / "e0")
    assert clean["rc"] == 0 and clean["json"]["census"]["errors"] == 0
    assert "# Dark-mode CSS token-pair contrast audit (W130)" in clean["md"]
    assert DT.SCHEMA in clean["md"]

    root = write_sheet(tmp_path / "ui", """
:root{ --bg:#0b0d12; --fg:#e9edf4; --line:#2f3846; }
""")
    loose = run(root, tmp_path / "e1")
    assert loose["rc"] == 0
    assert [f["code"] for f in loose["json"]["findings"]] == ["A3_ui_pair_below_31"]
    strict = run(root, tmp_path / "e2", "--strict-ui")
    assert strict["rc"] == 1
    assert [f["code"] for f in strict["json"]["findings"]] == ["E2_ui_pair_below_31"]
    assert strict["json"]["findings"][0]["level"] == "error"
    assert not by_code(strict["json"], "E1_text_pair_below_aa")

    assert DT.main(["--root", str(tmp_path / "does-not-exist"), "--quiet"]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert DT.main(["--root", str(empty), "--quiet"]) == 2
    assert DT.main(["--root", str(root / "x.css"), "--quiet"]) == 2

    nsfw = write_sheet(tmp_path / "nsfw", CLEAN_CSS + "\n/* lewd */\n")
    jout, mout = tmp_path / "sfw.json", tmp_path / "sfw.md"
    rc = DT.main(["--root", str(nsfw), "--quiet", "--json-out", str(jout),
                  "--md-out", str(mout)])
    assert rc == 3
    assert not jout.exists() and not mout.exists()   # fail-closed writes nothing


def test_live_site_corpus_is_deterministic_and_self_consistent(tmp_path):
    """Two runs over the real `site/` stylesheets are byte-identical, published
    errors sit under their floors, and the luminance maths reproduces two
    hand-checkable WCAG anchors with no fixture help."""
    site = REPO / "site"
    a, b = run(site, tmp_path / "a"), run(site, tmp_path / "b")
    assert a["rc"] == b["rc"]
    assert a["jpath"].read_bytes() == b["jpath"].read_bytes()
    assert a["mpath"].read_bytes() == b["mpath"].read_bytes()
    payload = a["json"]
    assert payload["schema"] == DT.SCHEMA
    assert payload["root"].endswith("site")
    c = payload["census"]
    assert c["files"] >= 20 and c["sheets_measured"] >= 5
    assert c["tokens_measured"] >= 40 and c["sheets_with_light"] >= 1
    assert c["pairs"] >= 60
    for f in payload["findings"]:
        assert f["level"] in ("error", "advisory")
        if f["code"] == "A4_pure_black_surface":
            continue
        assert f["ratio"] < f["floor"], f
        assert f["surface"].startswith("--") or f["code"] == "E3_cross_theme_drift"
    assert all(u["value"] and u["reason"] for u in payload["unresolved"])
    assert a["md"].count("| `--") >= c["tokens_measured"] // 2

    assert DT.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(
        21.0, abs=0.001)
    assert DT.contrast_ratio(DT.parse_color("#767676"),
                            DT.parse_color("#ffffff")) >= 4.5
    assert DT.contrast_ratio(DT.parse_color("#777777"),
                            DT.parse_color("#ffffff")) < 4.5
    # Alpha-aware: a 50%-alpha red over the light background must not be scored
    # as if it were opaque.
    assert DT.parse_color("#f008")[3] == pytest.approx(136 / 255, abs=1e-6)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
