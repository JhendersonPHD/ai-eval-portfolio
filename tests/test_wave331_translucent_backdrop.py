"""Pins for the W331 soundness fix in scripts/check_color_token_contrast.py.

A translucent backdrop (`background: rgba(accent, .14)`) paints a tint over an
ancestor surface the block does not declare. Measuring the tint as an opaque
colour fabricates a `1.00:1` ratio — on the live corpus that was 951 of 1248
reported errors. W162's SOUNDNESS RULE in this same repo requires such a pair
to land in `unresolved`, never in a failure.

Each pin targets a consumer-visible behaviour, not an implementation detail.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

_spec = importlib.util.spec_from_file_location(
    "w108", SCRIPTS / "check_color_token_contrast.py")
w108 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(w108)

CLI = SCRIPTS / "check_color_token_contrast.py"


def _fixture(tmp_path: Path, css: str, html: str | None = None) -> Path:
    root = tmp_path / "fx"
    root.mkdir(parents=True, exist_ok=True)
    (root / "t.css").write_text(css, encoding="utf-8")
    (root / "t.html").write_text(
        html or '<!doctype html><html><head>'
                '<link rel="stylesheet" href="t.css"></head><body></body></html>',
        encoding="utf-8")
    return root


def _audit(root: Path):
    aud = w108.Auditor(root, [], False, False)
    aud.run()
    return aud


def test_translucent_backdrop_is_unresolved_not_a_failure(tmp_path: Path):
    """The regression: accent-on-its-own-tint must NOT be a 1.00:1 error."""
    root = _fixture(tmp_path, """
:root { --acc: #3ad6f2; --tint: rgba(58,214,242,.14); }
.badge { background: var(--tint); color: var(--acc); }
""")
    aud = _audit(root)
    assert aud.errors == [], f"fabricated errors: {aud.errors}"
    assert aud.unresolved.get("translucent_backdrop") == 1
    # A translucent backdrop is NOT the same thing as "no background at all".
    assert "no_background_in_block" not in aud.unresolved


def test_border_on_translucent_backdrop_is_also_unresolved(tmp_path: Path):
    """UI props (E2) take the same path; the tint is equally unknowable."""
    root = _fixture(tmp_path, """
:root { --acc: #3ee0a8; --tint: rgba(62,224,168,.14); }
.pill { background: var(--tint); border-color: var(--acc); }
""")
    aud = _audit(root)
    assert aud.errors == []
    assert aud.unresolved.get("translucent_backdrop") == 1


def test_opaque_background_still_measured_and_still_fails(tmp_path: Path):
    """The fix must not soften real findings: opaque pairs are unchanged."""
    root = _fixture(tmp_path, """
:root { --ink: #10161f; --panel: #0e141f; }
.badge { background: var(--panel); color: var(--ink); }
""")
    aud = _audit(root)
    assert len(aud.errors) == 1
    assert aud.errors[0]["code"] == "E1"
    assert "on #0e141f" in aud.errors[0]["detail"]
    assert "translucent_backdrop" not in aud.unresolved


def test_opaque_background_wins_over_earlier_translucent_one(tmp_path: Path):
    """A block declaring both prefers the opaque surface, not the tint."""
    root = _fixture(tmp_path, """
:root { --ink: #10161f; --tint: rgba(58,214,242,.14); --panel: #0e141f; }
.badge { background: var(--tint); background-color: var(--panel);
         color: var(--ink); }
""")
    aud = _audit(root)
    assert len(aud.errors) == 1
    assert "on #0e141f" in aud.errors[0]["detail"]


def test_translucent_foreground_over_opaque_backdrop_still_composites(tmp_path: Path):
    """Only the BACKDROP was unsound; translucent fg keeps its A2 composite."""
    root = _fixture(tmp_path, """
:root { --ink: rgba(255,255,255,.5); --panel: #0e141f; }
.badge { background: var(--panel); color: var(--ink); }
""")
    aud = _audit(root)
    assert "A2" in [a["code"] for a in aud.advisories]
    assert aud.errors == []
    assert "translucent_backdrop" not in aud.unresolved


def test_cli_json_and_exit_code_reflect_unresolved(tmp_path: Path):
    """End-to-end: rc 0 and the reason is published in unresolved_reasons."""
    root = _fixture(tmp_path, """
:root { --acc: #3ad6f2; --tint: rgba(58,214,242,.14); }
.badge { background: var(--tint); color: var(--acc); }
""")
    out = tmp_path / "o.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json-out", str(out)],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(out.read_text())
    assert payload["errors"] == 0
    assert payload["rc"] == 0
    assert payload["unresolved_reasons"]["translucent_backdrop"] == 1
