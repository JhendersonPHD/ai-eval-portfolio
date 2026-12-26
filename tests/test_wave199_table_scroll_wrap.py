"""tests for scripts/check_table_scroll_wrap.py (mm2 wave 199) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W198 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: W1 fires on a bare wide table; inline-style
wrapper turns W1 into an A1 tabindex advisory and tabindex="0" is clean;
a linked-stylesheet class exempts while overflow on the table itself is
A2 (never a W1 pass); input-law rc=2 on an empty root and bad knobs while
lowered knobs flip the same corpus to rc=0; presentation tables are exempt
and byte-output is deterministic across runs.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_table_scroll_wrap.py"


def _load():
    spec = _ilu.spec_from_file_location("w199_table_scroll_wrap", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str]) -> Tuple[int, str, str]:
    mod = _load()
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


SIX = ("<tr><th>A</th><th>B</th><th>C</th><th>D</th><th>E</th><th>F</th></tr>"
       "<tr><td>1</td><td>2</td><td>3</td><td>4</td><td>5</td><td>6</td></tr>")


def _page(root: Path, body: str, name: str = "p.html") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    p = root / name
    p.write_text(f"<!doctype html><html><body>{body}</body></html>",
                 encoding="utf-8")
    return p


def _laws(json_out: Path) -> List[dict]:
    report = json.loads(json_out.read_text(encoding="utf-8"))
    return report["findings"]


def test_pin1_bare_wide_table_fires_w1(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _page(site, f"<h1>Metrics</h1><table>{SIX}</table>"
                 "<table><tr><th>x</th><th>y</th></tr></table>")
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    assert rc == 1, out
    laws = [f["law"] for f in _laws(j)]
    assert laws == ["W1"], laws  # 2-col table never flagged; page.html absent


def test_pin2_wrapper_a1_then_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _page(site, f'<div style="overflow-x:auto"><table>{SIX}</table></div>')
    j = tmp_path / "r.json"
    rc, _, _ = _run(["--root", str(site), "--json-out", str(j)])
    laws = [(f["law"], f["line"]) for f in _laws(j)]
    assert rc == 0 and [law for law, _ in laws] == ["A1"], laws
    rc2, out2, _ = _run(["--root", str(site), "--json-out", str(j),
                         "--strict-advisories"])
    assert rc2 == 1, out2  # advisory only fails in strict mode
    _page(site, f'<div style="overflow:auto" tabindex="0"><table>{SIX}'
                '</table></div>', name="q.html")
    rc3, out3, _ = _run(["--root", str(site), "--json-out", str(j)])
    assert rc3 == 0 and len(_laws(j)) == 1, out3  # q.html clean; p.html A1


def test_pin3_css_class_exempt_and_a2(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site).mkdir(parents=True, exist_ok=True)
    (site / "style.css").write_text(
        ".table-scroll{overflow-x:auto}.plain{color:red}\n", encoding="utf-8")
    _page(site, f'<link rel="stylesheet" href="style.css">'
                f'<div class="table-scroll"><table>{SIX}</table></div>'
                f'<table style="overflow-x:auto">{SIX}</table>')
    j = tmp_path / "r.json"
    rc, out, _ = _run(["--root", str(site), "--json-out", str(j)])
    laws = [f["law"] for f in _laws(j)]
    # class wrapper exempts table 1 from W1 but earns A1 (no tabindex);
    # overflow on the TABLE is A2 + still W1 (caption scrolls away) — a
    # table is never its own exempt wrapper
    assert rc == 1 and laws == ["A1", "A2", "W1"], (laws, out)
    report = json.loads(j.read_text(encoding="utf-8"))
    assert report["census"]["tables_wide"] == 2


def test_pin4_input_law_and_knobs(tmp_path: Path) -> None:
    rc, _, err = _run(["--root", str(tmp_path / "nothing")])
    assert rc == 2 and "InputLaw" in err, err
    site = tmp_path / "site"
    _page(site, f"<table>{SIX}</table>")
    rc2, _, err2 = _run(["--root", str(site), "--min-cols", "0"])
    assert rc2 == 2 and "min-cols" in err2, err2
    j = tmp_path / "r.json"
    rc3, _, _ = _run(["--root", str(site), "--min-cols", "6",
                      "--json-out", str(j)])
    assert rc3 == 1  # wide at the default boundary
    rc4, _, _ = _run(["--root", str(site), "--min-cols", "99",
                      "--min-width-px", "99999", "--json-out", str(j)])
    assert rc4 == 0 and _laws(j) == []  # knobs raised: not wide, not judged


def test_pin5_presentation_exempt_determinism(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _page(site, f'<table role="presentation">{SIX}</table>'
                f'<table aria-hidden="true">{SIX}</table>')
    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    rc_a, _, _ = _run(["--root", str(site), "--json-out", str(j1)])
    rc_b, _, _ = _run(["--root", str(site), "--json-out", str(j2)])
    assert rc_a == rc_b == 1, (rc_a, rc_b)  # presentation exempt, aria-hidden not
    assert j1.read_bytes() == j2.read_bytes()  # byte-deterministic
    report = json.loads(j1.read_text(encoding="utf-8"))
    assert report["census"]["tables_exempt_presentation"] == 1
    assert [f["law"] for f in report["findings"]] == ["W1"]
