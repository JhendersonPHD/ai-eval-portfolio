"""W183 mm2_visual_media_qa — HTML datetime / ISO-8601 lint laws T1-T8.

The class of bug this pins is the machine-readable moment that silently does
not exist: a `datetime` value that fails the WHATWG datetime-string grammar is
DROPPED by the parser (no console error, axe-core is silent, a human reviewer
sees a date), so the page publishes text like "Mar 5" to every syndication
consumer that reads the attribute. `2024-03-05T07:08:09+0530` is the trap case:
it looks like ISO 8601, is accepted by several libraries, and is NOT a valid
HTML datetime string because the ABNF requires a colon in the offset.

Pinned behaviours:
  1. T1 syntax / T2 impossible-instant / T3 attribute-less <time> with
     non-datetime text / T4 empty-or-whitespace datetime, with a clean page
     raising nothing and an exact by_code census.
  2. T5 inert foreign attribute / T6 non-canonical punctuation / T7 naive
     local value / T8 date-prose <del>/<ins>: advisory-only is rc 0, and
     --strict-advisories flips it to rc 1 with verdict REVIEW.
  3. The legal-but-surprising set: element text that IS a datetime string,
     P durations whose seconds designator is optional, the 23:59:60 leap
     second, 53-week ISO years, and T6+T7 firing TOGETHER on one value.
  4. Live-site invariants plus the read-only proof (mtime_ns before/after,
     no artefact inside --root).
  5. InputLaw rc 2 on stderr, byte determinism across runs, _rc never
     leaking into artefacts, and a complete T1..T8 law index in Markdown.

Spec basis: https://html.spec.whatwg.org/multipage/common-microformats.html ,
https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element ,
https://www.rfc-editor.org/rfc/rfc3339 ,
https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "html_time_datetime_iso_cli.py"
SITE = ROOT / "site"


def page(root: Path, name: str, body: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(
        f"<!doctype html><html><head><title>T</title></head><body>{body}"
        "</body></html>", encoding="utf-8")
    return root


def run(root: Path, *flags: str) -> int:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *flags],
        capture_output=True, text=True).returncode


def report(root: Path, scratch: Path, stamp: str = "r", *flags: str) -> dict:
    """Run the CLI over `root`, reading the JSON it writes into `scratch`.

    The artefact destination is always a scratch dir, never the audited tree:
    the live-site call must not be able to leave a file inside site/.
    """
    dest = scratch / f"{stamp}.json"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--quiet",
         "--json-out", str(dest), *flags],
        capture_output=True, text=True)
    # rc 1 means findings, which is a normal report; rc 2 is an InputLaw.
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(dest.read_text(encoding="utf-8"))


def codes(payload: dict) -> set:
    return {(row["page"], row["law"]) for row in payload["findings"]}


def test_error_laws_t1_t2_t3_t4(tmp_path: Path) -> None:
    """Every error law has teeth, and a well-formed page raises nothing."""
    fix = tmp_path / "err"
    # T1: basic-format offset (no colon) is not a valid datetime string.
    page(fix, "t1.html", "<time datetime='2024-03-05T07:08:09+0530'>x</time>")
    # T1: prose in the machine-readable field.
    page(fix, "t1b.html", "<time datetime='March 5, 2024'>x</time>")
    # T1: compact basic format, accepted by some libraries, not by HTML.
    page(fix, "t1c.html", "<time datetime='20240305T070809'>x</time>")
    # T2: a date that does not exist.
    page(fix, "t2.html", "<time datetime='2023-02-29'>x</time>")
    page(fix, "t2b.html", "<time datetime='2024-13-01'>x</time>")
    page(fix, "t2c.html", "<time datetime='2024-03-05T24:00:00Z'>x</time>")
    page(fix, "t2d.html", "<time datetime='2024-W54'>x</time>")
    # T3: <time> with no datetime and text that is not a datetime string.
    page(fix, "t3.html", "<time>last Tuesday</time>")
    # T4: present-but-empty and whitespace-only.
    page(fix, "t4.html", "<time datetime=''>x</time>")
    page(fix, "t4b.html", "<time datetime='   '>x</time>")
    # Clean: every one of these is a valid datetime string.
    page(fix, "clean.html",
         "<time datetime='2024-03-05T07:08:09Z'>Mar 5</time>"
         "<time datetime='2024-03-05'>Mar 5</time>"
         "<time datetime='2024-03'>Mar</time><time datetime='2024'>2024</time>"
         "<time datetime='2024-W07'>wk 7</time>"
         "<time datetime='2024-03-05T07:08:09+05:30'>IST</time>"
         "<time datetime='P3D'>three days</time>"
         "<ins datetime='2024-03-06'>fixed</ins>")

    payload = report(fix, tmp_path, "p1")
    got = codes(payload)
    assert {("t1.html", "T1"), ("t1b.html", "T1"), ("t1c.html", "T1")} <= got
    assert {("t2.html", "T2"), ("t2b.html", "T2"),
            ("t2c.html", "T2"), ("t2d.html", "T2")} <= got
    assert ("t3.html", "T3") in got
    assert {("t4.html", "T4"), ("t4b.html", "T4")} <= got
    assert not any(p == "clean.html" for p, _ in got), \
        f"valid datetime strings must raise nothing, got {sorted(got)}"
    assert payload["summary"]["by_code"] == {
        "T1": 3, "T2": 4, "T3": 1, "T4": 2}
    assert payload["summary"]["errors"] == 10
    assert payload["summary"]["advisories"] == 0
    assert payload["summary"]["verdict"] == "FAIL"
    assert run(fix) == 1


def test_advisory_laws_t5_t6_t7_t8(tmp_path: Path) -> None:
    """The softer class: inert, non-canonical, naive and prose-only dates."""
    fix = tmp_path / "adv"
    # T5: datetime is defined only on time/del/ins.
    page(fix, "t5.html", "<div datetime='2024-03-05'>notes</div>")
    # T6: HTML allows a space separator; RFC 3339 does not.
    page(fix, "t6.html", "<time datetime='2024-03-05 07:08:09Z'>x</time>")
    page(fix, "t6b.html", "<time datetime='2024-03-05T07:08:09z'>x</time>")
    page(fix, "t6c.html", "<time datetime='2024-w07'>x</time>")
    # T7: no offset at all -> ambiguous outside the visitor's own zone.
    page(fix, "t7.html", "<time datetime='2024-03-05T07:08:09'>x</time>")
    page(fix, "t7b.html", "<time datetime='07:08:09'>x</time>")
    # T6 AND T7 must both fire on one value: space separator, no offset.
    page(fix, "both.html", "<time datetime='2024-03-05 07:08:09'>x</time>")
    # T8: the edit date is prose, not data.
    page(fix, "t8.html", "<del>price changed Mar 5, 2024</del>")
    page(fix, "t8b.html", "<ins>2024-03-05 wording fix</ins>")
    # Clean: canonical, offset-bearing, with the attribute where HTML puts it.
    page(fix, "clean.html",
         "<del datetime='2024-03-05T07:08:09Z'>old</del>"
         "<time datetime='2024-03-05'>Mar 5</time>")

    payload = report(fix, tmp_path)
    got = codes(payload)
    assert ("t5.html", "T5") in got
    assert {("t6.html", "T6"), ("t6b.html", "T6"), ("t6c.html", "T6")} <= got
    assert {("t7.html", "T7"), ("t7b.html", "T7")} <= got
    assert {("t8.html", "T8"), ("t8b.html", "T8")} <= got
    assert not any(p == "clean.html" for p, _ in got), \
        f"canonical markup must be silent, got {sorted(got)}"
    s = payload["summary"]
    assert s["errors"] == 0, "none of this class may fail the build by default"
    assert s["advisories"] == 10
    assert s["verdict"] == "REVIEW"
    assert s["on_foreign"] == 1 and s["on_del"] == 1
    assert s["noncanonical"] == 4 and s["naive"] == 3
    assert {("both.html", "T6"), ("both.html", "T7")} <= got, \
        "T6 must not mask T7 behind an elif"
    assert run(fix) == 0, "advisory-only is a PASS"
    assert run(fix, "--strict-advisories") == 1


def test_legal_surprises_do_not_fire(tmp_path: Path) -> None:
    """The cases a hand-rolled regex gets wrong; each must stay silent.

    A naive "must end in S" duration rule would flag PT4H; a naive
    second<=59 rule would reject the leap second; a naive 52-week rule would
    reject 2020-W53; and HTML explicitly allows a <time> whose TEXT is the
    datetime. Pinning all four stops a future "improvement" from turning
    correct markup into noise.
    """
    fix = tmp_path / "sur"
    page(fix, "text.html", "<time>2024-03-05</time><time>2024-03</time>"
         "<time>2024</time><time>2024-03-05T07:08:09Z</time>")
    page(fix, "dur.html",
         "<time datetime='PT4H'>4 hours</time>"
         "<time datetime='P1DT2H30M30S'>x</time>"
         "<time datetime='PT5.5S'>x</time><time datetime='P2W'>x</time>"
         "<time datetime='PT4H18M'>x</time>")
    page(fix, "leap.html", "<time datetime='2016-12-31T23:59:60Z'>x</time>")
    page(fix, "wk53.html", "<time datetime='2020-W53'>x</time>"
         "<time datetime='2015-W53'>x</time>")
    page(fix, "wide.html", "<time datetime='100000-01-01'>x</time>"
         "<time datetime='2024-03-05T07:08:09.123456789+00:00'>x</time>")
    page(fix, "plain.html", "<time>Published last spring</time>"
         "<span datetime='2024-03-05'>not a time element</span>")

    payload = report(fix, tmp_path)
    got = codes(payload)
    assert not any(p in ("text.html", "dur.html", "leap.html", "wk53.html",
                         "wide.html") for p, _ in got), \
        f"these forms are legal, got {sorted(got)}"
    assert ("plain.html", "T3") in got, "text that is not a datetime must fire"
    assert ("plain.html", "T5") in got
    assert payload["summary"]["errors"] == 1
    assert payload["summary"]["advisories"] == 1
    s = payload["summary"]
    # The census counts datetime ATTRIBUTES only (11 here). The 15 <time>
    # elements include four whose legality comes from their TEXT, which the
    # attribute census deliberately does not double-count.
    assert s["datetime_attrs"] == 11 and s["valid"] == 11
    assert s["time_elements"] == 15 and s["zulu"] == 1
    assert s["kinds"] == {"date": 2, "date and time": 2, "duration": 5,
                          "week": 2}, f"kind census drifted: {s['kinds']}"


def test_live_site_invariants_read_only(tmp_path: Path) -> None:
    """The live tree is the point: no shipped datetime may be unparsable.

    site/ carries ZERO <time> elements and ZERO datetime attributes today, so
    the live value of this CLI is the regression gate: the first author who
    adds a datetime that Search Console will reject fails here.
    """
    assert SITE.is_dir()
    before = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}

    payload = report(SITE, tmp_path, "live")
    s = payload["summary"]
    assert s["pages"] >= 130
    assert s["unparsable"] == []
    assert s["errors"] == 0, \
        f"live datetimes must all parse: {payload['findings']}"
    assert s["time_elements"] == 0 and s["datetime_attrs"] == 0, \
        "site/ still ships no machine-readable dates; new ones must be linted"
    assert run(SITE) == 0 and run(SITE, "--strict-advisories") == 0

    after = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}
    assert before == after, "the audit is read-only: no site file may change"
    assert not list(SITE.rglob("time-iso*")), "no artefact inside --root"


def test_inputlaw_rc2_and_byte_determinism(tmp_path: Path) -> None:
    """Bad input is rc 2 on stderr, and repeat runs are byte-identical."""
    assert subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True).returncode == 2
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True)
    assert "time-iso-lint InputLaw:" in proc.stderr, proc.stderr
    (tmp_path / "file.html").write_text("<time datetime='bad'>x</time>",
                                        encoding="utf-8")
    assert subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "file.html")],
        capture_output=True, text=True).returncode == 2

    fix = tmp_path / "det"
    page(fix, "a.html",
         "<time datetime='2024-02-30'>x</time><time datetime='nope'>y</time>")
    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    for dest in (j1, j2):
        assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                               "--quiet", "--json-out", str(dest)]).returncode == 1
    first = json.loads(j1.read_text(encoding="utf-8"))
    second = json.loads(j2.read_text(encoding="utf-8"))
    assert first["findings"] == second["findings"]
    assert first["summary"] == second["summary"]
    assert first["schema"] == "l3-portfolio/html-time-datetime-iso/v1"
    assert "_rc" not in first, "the internal rc key must not leak into artefacts"

    md = tmp_path / "r.md"
    assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                           "--quiet", "--md-out", str(md)]).returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "| a.html | T2 | error |" in text
    assert all(code in text for code in
               ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8")), \
        "law index complete"
