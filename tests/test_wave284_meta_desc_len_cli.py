"""Wave 284 — portfolio_meta_desc_len_cli laws (E1/S1/L1/M1/P1/P2/X1,
duplicate GROUPS, band census, InputLaw rc 2, deterministic JSON)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "portfolio_meta_desc_len_cli.py")
spec = importlib.util.spec_from_file_location("w284mdl", SCRIPT)
w284 = importlib.util.module_from_spec(spec)
sys.modules["w284mdl"] = w284
spec.loader.exec_module(w284)

GOOD = ("Judge panel calibration harness: Cohen's kappa, swap-pair flips and "
        "verbosity bias computed from a committed fixture, fully offline.")  # 132


def page(root, rel, contents, reverse_attrs=False, extra=0):
    tags = []
    for c in contents:
        if reverse_attrs:
            tags.append(f'<meta content="{c}" name="description">')
        else:
            tags.append(f'<meta name="description" content="{c}">')
    for i in range(extra):
        tags.append(f'<meta name="description" content="{"y" * 90}{i}">')
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><head><title>t</title>" + "".join(tags)
                 + "</head><body>b</body></html>", encoding="utf-8")
    return p


def run(root, *argv):
    return w284.main(["--root", str(root), *argv])


def test_band_laws_missing_short_long_blank(tmp_path, capsys):
    page(tmp_path, "good.html", [GOOD])
    page(tmp_path, "stub.html", ["only a stub"])          # S1: 11 < 70
    page(tmp_path, "over.html", ["x" * 170])              # L1: 170 > 160
    page(tmp_path, "blank.html", ["   "])                 # E1 after collapse
    page(tmp_path, "none.html", [])                       # M1 warn
    rc = run(tmp_path, "--page", "good.html")
    assert rc == 0, capsys.readouterr().out
    capsys.readouterr()
    assert run(tmp_path) == 1
    out = capsys.readouterr().out
    for law in ("S1", "L1", "E1", "M1"):
        assert f"| {law} |" in out
    assert "GATE=FAIL" in out
    assert run(tmp_path, "--fail-on-missing") == 1


def test_duplicate_group_lists_members_with_band(tmp_path, capsys):
    # identical after entity decode + attribute-order flip -> ONE exact group
    page(tmp_path, "a.html", [GOOD.replace("'", "&#39;")])
    page(tmp_path, "b.html", [GOOD], reverse_attrs=True)
    page(tmp_path, "c.html", ["z" * 170])
    assert run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "## Duplicate groups" in out
    assert "**2 pages**, 132 chars [in-band]" in out
    assert "`a.html` (132 chars, in-band)" in out
    assert "`b.html` (132 chars, in-band)" in out
    payload = tmp_path.parent / "grp.json"
    run(tmp_path, "--json-out", str(payload), "--quiet")
    d = json.loads(payload.read_text("utf-8"))
    assert len(d["groups"]) == 1
    assert [m["page"] for m in d["groups"][0]["members"]] == ["a.html",
                                                              "b.html"]
    assert d["counts"]["P1"] == 2  # one finding per member page


def test_apostrophe_and_arrow_in_content_not_truncated(tmp_path):
    # regression for the real-site bug (kappa-calculator.html): a naive
    # regex capture died at the apostrophe / '=>' — the parser must not
    tricky = ("Kappa calculator: paste columns or a 2x2 matrix; flags the "
              "paradox (p_o=1.0, p_e=1.0 => kappa=0). Cohen's kappa "
              + "tail " * 10)
    page(tmp_path, "t.html", [tricky])
    hits = w284.extract_descs((tmp_path / "t.html").read_text("utf-8"))
    assert len(hits) == 1
    n = w284.norm(hits[0][0])
    assert n == w284.norm(tricky)
    assert len(n) > 70 and "Cohen's" in n and "=>" in n


def test_near_duplicate_and_extra_tags_advisories(tmp_path, capsys):
    variant = GOOD.replace("committed fixture", "committed judgment fixture")
    page(tmp_path, "n1.html", [GOOD])
    page(tmp_path, "n2.html", [variant])
    page(tmp_path, "x1.html", [GOOD[:100]], extra=1)
    assert run(tmp_path, "--near-dup-threshold", "0.6") == 0  # advisory only
    out = capsys.readouterr().out
    assert "GATE=PASS" in out and "X1=1" in out
    assert run(tmp_path, "--near-dup-threshold", "0.6",
               "--strict-advisories") == 1
    payload = tmp_path.parent / "nd.json"
    run(tmp_path, "--near-dup-threshold", "0.6", "--json-out", str(payload),
        "--quiet")
    d = json.loads(payload.read_text("utf-8"))
    assert d["schema"] == "l3-portfolio/meta-desc-len/v1"
    assert d["counts"]["X1"] == 1
    assert d["near_groups"]
    assert d["near_groups"][0]["similarity"] >= 0.6
    assert "n1.html" in d["near_groups"][0]["pages"]
    assert all(not f["page"].startswith("/") for f in d["findings"])


def test_input_laws_and_deterministic_json(tmp_path):
    page(tmp_path, "g.html", [GOOD])
    assert run(tmp_path, "--min-chars", "0") == 2
    assert run(tmp_path, "--min-chars", "200", "--max-chars", "100") == 2
    assert run(tmp_path, "--near-dup-threshold", "1.5") == 2
    assert run(tmp_path, "--max-examples", "0") == 2
    assert w284.main(["--root", str(tmp_path / "nope")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert w284.main(["--root", str(empty)]) == 2
    assert run(tmp_path, "--page", "missing.html") == 2
    assert run(tmp_path, "--out", str(tmp_path / "in.md")) == 2
    a, b = tmp_path.parent / "a.json", tmp_path.parent / "b.json"
    run(tmp_path, "--json-out", str(a), "--quiet")
    run(tmp_path, "--json-out", str(b), "--quiet")
    assert a.read_bytes() == b.read_bytes()
