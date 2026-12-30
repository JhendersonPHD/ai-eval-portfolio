"""W267 tests for scripts/table_caption_a11y_cli.py.

Five targeted tests, each pinning a behaviour the presence-only predecessor
(scripts/check_table_a11y.py, W341) gets WRONG — the divergence this CLI exists
to close. A fixture is intentionally built so W341 scores it clean (or
miscounts) while this gate must fire.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "table_caption_a11y_cli.py"


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), *args],
        capture_output=True, text=True)


def page(site: Path, name: str, body: str) -> None:
    site.mkdir(parents=True, exist_ok=True)
    (site / name).write_text(
        "<!doctype html><html><head><title>t</title></head><body>"
        + body + "</body></html>", encoding="utf-8")


def report(site: Path) -> tuple[dict, int]:
    proc = run(site, "--json")
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(proc.stdout), proc.returncode


def rules(payload: dict, key: str = "findings") -> list[str]:
    return [row["rule"] for row in payload[key]]


# --------------------------------------------------------------------------

def test_empty_labels_pass_a_regex_gate_but_not_this_one(tmp_path: Path) -> None:
    """T1/T2/T3: presence != computability.

    W341 has NO ``aria-label\\s*=\\s*"..."`` content test and its caption test is
    ``<caption\\b``, so all three tables below are "labelled" to it. Here each
    gets exactly the rule its failure mode deserves.
    """
    site = tmp_path / "site"
    page(site, "index.html",
         # empty aria-label  -> T3 (+T1: still unlabelled)
         '<table aria-label=""><tr><th scope="col">A</th></tr></table>'
         # empty caption     -> T2 (+T1)
         '<table><caption>   </caption><tr><th scope="col">B</th></tr></table>'
         # no label at all   -> T1 only
         '<table><caption>Real</caption><tr><th scope="col">C</th></tr></table>')
    data, rc = report(site)
    assert rc == 1
    assert rules(data).count("T1 table_unlabelled") == 2
    assert "T3 aria_value_empty" in rules(data)
    assert "T2 caption_empty" in rules(data)
    # the third table is clean: a caption with text labels it
    clean = [r for r in data["findings"] if "Real" in r["detail"]]
    assert not clean
    assert data["census"]["tables"] == 3
    assert data["census"]["labelled_tables"] == 1


def test_scope_value_laws_and_hyphen_false_match(tmp_path: Path) -> None:
    """T4/T6 + the ``data-cs-repro-scope`` false pass.

    W341's ``SCOPE_RE = \\bscope\\s*=`` matches ``data-cs-repro-scope="x"``
    because ``\\b`` holds after a hyphen, so a ``<th>`` with only a hyphen-scope
    attribute is counted compliant. A parsed attribute map cannot be fooled.
    ``scope="banana"`` is likewise accepted by W341 (it only greps for the name).
    """
    site = tmp_path / "site"
    page(site, "index.html",
         '<table><caption>T</caption>'
         '<tr><th data-cs-repro-scope="artifact-only">A</th>'          # T6
         '<th scope="banana">B</th>'                                   # T4
         '<th scope="">C</th>'                                         # T6 (empty)
         '<th scope="colgroup">D</th></tr>'                            # legal
         '</table>')
    data, rc = report(site)
    assert rc == 1
    found = rules(data)
    assert found.count("T6 th_missing_scope") == 2      # hyphen-scope + scope=""
    assert found.count("T4 scope_value_invalid") == 1   # banana, once — no T6 dup
    assert data["pages"][0]["th"] == 4
    assert data["pages"][0]["th_scoped"] == 1           # only colgroup is legal


def test_empty_header_cell_and_accessible_content(tmp_path: Path) -> None:
    """T5: a header cell with no content leaves its whole axis anonymous.

    An empty ``<th></th>`` passes W341 as soon as it carries ``scope`` (it only
    greps the attribute). Here an img[alt] / aria-label / title counts as
    header content; bare markup does not.
    """
    site = tmp_path / "site"
    page(site, "index.html",
         '<table><caption>M</caption>'
         '<tr><th scope="col"></th>'                         # T5: blank axis
         '<th scope="col"><span></span></th>'                # T5: markup, no text
         '<th scope="col"><img alt="Delta"></th>'            # ok
         '<th scope="col" aria-label="Epsilon"></th>'        # ok
         '</tr></table>')
    data, rc = report(site)
    assert rc == 1
    empty = [r for r in data["findings"] if r["rule"] == "T5 th_empty_header"]
    assert len(empty) == 2
    assert not rules(data) .count("T6 th_missing_scope")
    # no label/scope noise: every cell here is scoped and the table is captioned
    assert set(rules(data)) == {"T5 th_empty_header"}


def test_precedence_and_conflicts_and_detached_caption(tmp_path: Path) -> None:
    """T8 advisory, T9 dangling id, T7 detached caption, A1 exemption, A3 census.

    The last one is the census reconciliation: ``<th`` text inside ``<script>``
    is counted by a tag-counting audit as a DOM header and by this parser as
    nothing — the two numbers are reported side by side so the gap is auditable.
    """
    site = tmp_path / "site"
    page(site, "index.html",
         # caption + aria-label -> T8 (advisory, name wins)
         '<table aria-label="Alpha"><caption>Vis</caption>'
         '<tr><th scope="col">a</th></tr></table>'
         # aria-labelledby -> missing id: T9, and the table stays unlabelled
         '<table aria-labelledby="ghost"><tr><th scope="col">b</th></tr></table>'
         # decorative: no caption/scope laws
         '<table role="presentation"><tr><td>x</td></tr></table>'
         # detached caption: not a child of the table at all
         '<caption>Orphan</caption>'
         '<script>var h = "<table><th>js</th></table>";</script>')
    data, rc = report(site)
    assert "T8 caption_and_aria" in rules(data, "advisories")
    assert "T9 labelledby_unresolved" in rules(data)
    assert "T7 caption_detached" in rules(data)
    assert data["census"]["decorative_tables"] == 1
    assert data["census"]["th_text_in_script"] == 2       # <table> and <th> text
    assert data["census"]["th"] == 2                      # the real DOM headers
    # the decorative table raises nothing: scoping is waived (ARIA 1.2)
    deco = [r for r in data["findings"] if r["table"] == 3]
    assert not deco
    # rc is still 1 from findings; without them, an advisory alone is not enough
    assert rc == 1
    strict = run(site, "--strict-advisories", "--json")
    assert strict.returncode == 1


def test_recursive_root_and_inputlaw(tmp_path: Path) -> None:
    """Sub-directories are audited (W341 globs ``site/*.html``) and bad input
    fails closed at rc 2 instead of reporting a clean pass."""
    site = tmp_path / "site"
    page(site, "index.html", '<table><caption>ok</caption>'
         '<tr><th scope="col">a</th></tr></table>')
    deep = site / "case-studies" / "sub"
    deep.mkdir(parents=True)
    (deep / "nested.html").write_text(
        "<html><body><table><tr><td>hidden</td></tr></table></body></html>",
        encoding="utf-8")
    data, rc = report(site)
    assert rc == 1
    assert data["census"]["pages"] == 2
    offenders = {r["page"] for r in data["findings"]}
    assert offenders == {"case-studies/sub/nested.html"}   # W341 never opens it

    # rc 2: missing root, empty corpus, escaping page, non-UTF-8 page
    assert run(tmp_path / "nope").returncode == 2
    (tmp_path / "empty").mkdir()
    assert run(tmp_path / "empty").returncode == 2
    assert run(site, "--page", "../index.html").returncode == 2
    assert run(site, "--page", "nope.html").returncode == 2
    (site / "bin.html").write_bytes(b"\xff\xfe\x00<table>")
    assert run(site).returncode == 2
    (site / "bin.html").unlink()

    # --md-out / --json-out are byte-deterministic
    a = tmp_path / "a.md"; b = tmp_path / "b.md"
    run(site, "--md-out", str(a))
    run(site, "--md-out", str(b))
    assert a.read_bytes() == b.read_bytes()
    assert "## Findings" in a.read_text()

    # the live repo corpus stays clean: every table is labelled and every
    # header cell has content, so the audit exits 0 on the real site. (W391
    # cleared the last T1/T5 findings; a regression here re-opens them.)
    live, lrc = report(REPO / "site")
    assert live["census"]["pages"] >= 89   # grows with each case study
    assert live["schema"] == "l3-portfolio/table-caption-a11y/v1"
    assert live["findings"] == [], live["findings"][:3]
    assert lrc == 0
