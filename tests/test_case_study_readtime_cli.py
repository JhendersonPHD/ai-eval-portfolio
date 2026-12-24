"""tests for scripts/case_study_readtime_cli.py (mm2 wave 116) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112/W114/W115 idiom)
so main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "case_study_readtime_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w116_rtc", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rtc = _load()


def run(argv: List[str]) -> Tuple[int, str, str]:
    out, err, buf_out, buf_err = io.StringIO(), io.StringIO(), sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        rc = rtc.main(argv)
    finally:
        sys.stdout, sys.stderr = buf_out, buf_err
    return rc, out.getvalue(), err.getvalue()


def payload(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    rc, out, _ = run(argv)
    return rc, json.loads(out)


def codes(doc: Dict[str, Any], key: str) -> List[str]:
    return [f["code"] for f in doc[key]]


def tree(tmp_path: Path, md: Dict[str, str], html: Dict[str, str]) -> Tuple[str, str]:
    md_dir = tmp_path / "case-studies"
    html_dir = tmp_path / "site" / "case-studies"
    md_dir.mkdir(parents=True)
    html_dir.mkdir(parents=True)
    for name, body in md.items():
        (md_dir / name).write_text(body, encoding="utf-8")
    for name, body in html.items():
        (html_dir / name).write_text(body, encoding="utf-8")
    return str(md_dir), str(html_dir)


def argv(md_dir: str, html_dir: str, *extra: str) -> List[str]:
    return ["--md-dir", md_dir, "--html-dir", html_dir, "--json", *extra]


def prose(words: int) -> str:
    return " ".join(f"word{i}" for i in range(words))


# 1 — markdown extraction: code words leave the prose count, dwell is additive
def test_md_extraction_excludes_code_and_adds_dwell(tmp_path: Path) -> None:
    body = (
        f"# Title\n\n{prose(300)}\n\n"
        "```python\n" + prose(40) + "\n```\n\n"
        "![alt text here](img/pic.png)\n\n"
        "<!-- hidden comment words here -->\n"
        "A [linked label](https://example.com/x) stays.\n\n"
        "Run `kimi --model k3` and `ruff check .` first.\n"
    )
    md_dir, html_dir = tree(tmp_path, {"case-study-07-demo.md": body}, {})
    rc, doc = payload(argv(md_dir, html_dir))
    assert rc == 0  # only A1 (source unpublished), no errors
    card = doc["cards"][0]
    # 300 prose + "Title" (1) + "A linked label stays." (4) + "Run" (1)
    # + "and" (1) + "first." (1) — code fence, comment, alt text, image URL
    # and both inline `code` spans must NOT inflate prose
    assert card["prose_words"] == 308, card
    # code side: 40 fence words + ```python tag + 5 words inside two spans
    assert card["code_words"] == 46, card
    assert card["code_blocks"] == 1   # only the fence earns dwell seconds
    assert card["inline_code"] == 2
    assert card["chrome_words"] == 0  # markdown has no nav/footer zone
    assert card["images"] == 1
    assert card["minutes"] == round(308 / 238 + (12 + 30) / 60, 2)
    assert codes(doc, "advisories") == ["A1"]


# 2 — slug pairing + E1 drift carries measured words on BOTH sides
def test_slug_pairing_and_e1_drift_numbers(tmp_path: Path) -> None:
    md = {"case-study-25-qwen4-mtp.md": prose(1000)}
    html = {"qwen4-mtp.html": "<main><p>" + prose(500) + "</p></main>"}
    md_dir, html_dir = tree(tmp_path, md, html)
    rc, doc = payload(argv(md_dir, html_dir))
    assert rc == 1
    assert doc["census"]["paired_slugs"] == 1
    e1 = [f for f in doc["errors"] if f["code"] == "E1"]
    assert len(e1) == 1, doc["errors"]
    assert e1[0]["source_words"] == 1000
    assert e1[0]["published_words"] == 500
    assert e1[0]["drift_pct"] == 50.0
    assert e1[0]["source"].endswith("case-study-25-qwen4-mtp.md")
    assert e1[0]["published"] == "qwen4-mtp.html"
    # a pair within tolerance raises nothing
    html2 = {"qwen4-mtp.html": "<main><p>" + prose(900) + "</p></main>"}
    md_dir2, html_dir2 = tree(tmp_path / "b", md, html2)
    rc2, doc2 = payload(argv(md_dir2, html_dir2, "--drift-pct", "25"))
    assert rc2 == 0, doc2["errors"]
    assert doc2["cards"][0]["drift_pct"] == 10.0


# 3 — unpaired sides are opposite-severity laws, never both
def test_unpaired_sides_split_e2_and_a1(tmp_path: Path) -> None:
    md = {"case-study-03-orphan-source.md": prose(400)}
    html = {"orphan-published.html":
            "<nav>" + prose(30) + "</nav><main><p>" + prose(400)
            + "</p><pre><code>" + prose(25) + "</code></pre>"
            + "<p>Call <code>kubectl get pods</code> now.</p></main>"}
    md_dir, html_dir = tree(tmp_path, md, html)
    rc, doc = payload(argv(md_dir, html_dir))
    assert rc == 1  # E2 is an error; A1 alone would be rc 0
    assert codes(doc, "errors") == ["E2"]
    assert codes(doc, "advisories") == ["A1"]
    assert doc["census"]["published_without_source"] == 1
    assert doc["census"]["source_unpublished"] == 1
    assert doc["census"]["paired_slugs"] == 0
    drift = {c["kind"]: c["drift_pct"] for c in doc["cards"]}
    assert drift == {"source": None, "published": None}
    pub = next(c for c in doc["cards"] if c["kind"] == "published")
    # zones: 400 main + 1 "Call" + 1 "now." prose; nav and <pre>/<code> out
    assert pub["prose_words"] == 402, pub
    assert pub["chrome_words"] == 30
    assert pub["code_words"] == 25 + 3  # pre block + "kubectl get pods"
    assert pub["code_blocks"] == 1
    assert pub["inline_code"] == 1
    assert pub["minutes"] == round(402 / 238 + 30 / 60, 2)


# 4 — cap + thin-source advisories, and --strict-advisories promotes them
def test_cap_and_thin_advisories_and_strict_rc(tmp_path: Path) -> None:
    md = {
        "case-study-01-long.md": prose(4000),   # 16.8 min > 15 cap
        "case-study-02-short.md": prose(50),    # under 200-word floor
    }
    md_dir, html_dir = tree(tmp_path, md, {})
    rc, doc = payload(argv(md_dir, html_dir))
    assert rc == 0  # advisories only
    got = {(f["code"], f["name"]) for f in doc["advisories"] if "name" in f}
    assert ("A2", "case-study-01-long.md") in got
    assert ("A3", "case-study-02-short.md") in got
    a2 = next(f for f in doc["advisories"] if f["code"] == "A2")
    assert a2["minutes"] == round(4000 / 238, 2)
    assert a2["cap_min"] == 15.0
    a3 = next(f for f in doc["advisories"] if f["code"] == "A3")
    assert a3["prose_words"] == 50 and a3["floor"] == 200
    rc_s, _ = payload(argv(md_dir, html_dir, "--strict-advisories"))
    assert rc_s == 1
    # raising the cap and lowering nothing still flags the thin source only
    rc_c, doc_c = payload(argv(md_dir, html_dir, "--cap-min", "60"))
    assert rc_c == 0
    assert codes(doc_c, "advisories") == ["A1", "A1", "A3"]


# 5 — contract edges: rc 2 / rc 4 / rc 3 writes nothing / --json is pure
def test_contract_edges_and_sfw_writes_nothing(tmp_path: Path) -> None:
    md_dir, html_dir = tree(tmp_path, {"case-study-01-a.md": prose(300)}, {})
    assert run(["--md-dir", str(tmp_path / "nope"), "--html-dir", html_dir,
                "--quiet"])[0] == 2
    assert run(["--md-dir", md_dir, "--html-dir", html_dir, "--wpm", "0"])[0] == 4
    assert run(["--md-dir", md_dir, "--html-dir", html_dir, "--bogus"])[0] == 4

    # --json stdout must parse with no summary line riding along
    rc, out, _ = run(argv(md_dir, html_dir))
    assert json.loads(out)["schema"] == "l3-portfolio/case-study-readtime-card/v1"

    # determinism: two runs byte-identical
    _, out2, _ = run(argv(md_dir, html_dir))
    assert out == out2

    # SFW fail-closed: banned token in a scanned document blocks BOTH outputs
    bad_md, bad_html = tree(tmp_path / "sfw",
                            {"case-study-09-x.md": "this document is nude art"},
                            {})
    j_out = tmp_path / "sfw.json"
    m_out = tmp_path / "sfw.md"
    rc3, _, err3 = run(["--md-dir", bad_md, "--html-dir", bad_html,
                        "--json-out", str(j_out), "--md-out", str(m_out),
                        "--quiet"])
    assert rc3 == 3
    assert "SFW fail-closed" in err3
    assert not j_out.exists()
    assert not m_out.exists()

    # clean run DOES write both artifacts
    j_ok = tmp_path / "ok.json"
    m_ok = tmp_path / "ok.md"
    rc_ok, _, _ = run(["--md-dir", md_dir, "--html-dir", html_dir,
                       "--json-out", str(j_ok), "--md-out", str(m_ok),
                       "--quiet"])
    assert rc_ok == 0, "advisory-only corpus must exit 0"
    assert json.loads(j_ok.read_text())["census"]["sources_md"] == 1
    assert m_ok.read_text().startswith("# Case-Study Readtime Cards")
