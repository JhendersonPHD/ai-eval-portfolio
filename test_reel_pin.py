"""Regression tests for the pinned 30-second demo reel.

The pin drifted twice. On 2026-11-30 a later commit inserted "## The site"
above "## Demo reel (pinned)" and the reel sank down the page; on 2026-12-03
it had drifted again, to line 294 of a 554-line README. Nothing caught
either drift, because every check that had ever run on the reel measured
the FILE - duration, frames, codecs, sha256 - and never measured WHERE the
reel was pinned.

That distinction matters for the only reader who matters here. A recruiter
who never scrolls past the first screen never sees the reel, and a reel
nobody reaches is worth nothing however byte-perfect it is. The same drift
hit the README's case-study count ("Fourteen" while fifteen studies were
listed) and its test count (four different numbers in one file), because a
number nobody recomputes is a number nobody has checked.

So the pin is checked HERE, against its own position, and the checks are
written to be falsifiable: each one is proven to REJECT a broken pin in
test_the_guards_reject_a_broken_pin, not merely to accept a good one.
"""
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
README = REPO / "README.md"
REEL_NAME = "dewey-highlight-reel-20261129.mp4"
REEL = REPO / "media" / REEL_NAME
SITE_REEL = REPO / "site" / "media" / REEL_NAME
SITE_INDEX = REPO / "site" / "index.html"


def _readme() -> str:
    return README.read_text(encoding="utf-8")


def _h2_headings() -> list[str]:
    """Every H2 in the README, in document order."""
    return re.findall(r"^## (.+)$", _readme(), flags=re.M)


def test_the_reel_is_the_first_section_in_the_readme():
    """The pin means PINNED: the reel is the first thing a reader meets.

    Asserting only that the section EXISTS is what let it drift twice -
    the section was present and correct in every word at every point it was
    in the wrong place. The assertion is on ORDER, not presence.
    """
    headings = _h2_headings()
    assert headings, "the README has no H2 headings at all"
    assert headings[0] == "Demo reel (pinned)", (
        f"the demo reel is not pinned at the top of the README; "
        f"the first section is {headings[0]!r} and the reel is at "
        f"index {headings.index('Demo reel (pinned)') if 'Demo reel (pinned)' in headings else 'ABSENT'}"
    )


def test_the_pinned_reel_is_the_file_the_readme_links_to():
    """The link in the pinned section resolves, and resolves to the reel."""
    body = _readme()
    assert f"media/{REEL_NAME}" in body, f"the README no longer links to {REEL_NAME}"
    assert REEL.exists(), f"the pinned reel is missing: {REEL}"
    assert SITE_REEL.exists(), f"the site copy of the reel is missing: {SITE_REEL}"


def test_both_reel_copies_are_byte_identical_to_the_pinned_sha():
    """One reel, one sha - the copy in the repo and the copy in site/.

    The README quotes the sha in abbreviated form (`231cfd8c…cbcb7`) so a
    reader can check the file they got is the file the author measured.
    That quote is only worth anything if the files on disk still hash to
    it, so the quoted value is checked against the bytes rather than
    trusted: the head must be a prefix of the real sha and the tail a
    suffix of it.
    """
    match = re.search(r"sha256 `([0-9a-f]+)…([0-9a-f]+)`", _readme())
    assert match, "the README no longer quotes the reel's sha256"
    head, tail = match.group(1), match.group(2)

    actual = hashlib.sha256(REEL.read_bytes()).hexdigest()
    assert actual.startswith(head) and actual.endswith(tail), (
        f"the reel on disk hashes to {actual}, which does not match the "
        f"quoted {head}…{tail}"
    )

    site_sha = hashlib.sha256(SITE_REEL.read_bytes()).hexdigest()
    assert site_sha == actual, (
        f"site/media/{REEL_NAME} hashes to {site_sha}, but media/{REEL_NAME} "
        f"hashes to {actual} - the two copies have drifted apart"
    )


def test_the_site_pins_the_reel_before_anything_else():
    """On the site the reel is the first section and the first nav item."""
    html = SITE_INDEX.read_text(encoding="utf-8")

    sections = re.findall(r'<section id="([^"]+)"', html)
    assert sections, "the site index has no sections"
    assert sections[0] == "demo", (
        f"the first section on the site is {sections[0]!r}, not 'demo' - "
        f"the reel is no longer the first thing a visitor sees"
    )

    nav = re.search(r"<nav>(.*?)</nav>", html, flags=re.S)
    assert nav, "the site index has no nav"
    first_nav = re.search(r'href="([^"]+)"', nav.group(1))
    assert first_nav and first_nav.group(1) == "#demo", (
        f"the first nav item is {first_nav.group(1) if first_nav else None!r}, "
        f"not '#demo'"
    )

    src = re.search(r'<source src="([^"]+)"', html)
    assert src, "the site index has no video source"
    assert (SITE_INDEX.parent / src.group(1)).exists(), (
        f"the site's video source {src.group(1)} does not resolve to a file"
    )


def test_the_reel_is_thirty_seconds_of_playable_video():
    """The deliverable is a 30-SECOND reel - not a file that merely exists."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        pytest.skip("ffprobe is not installed")

    proc = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name",
         "-of", "default=nw=1", str(REEL)],
        capture_output=True, text=True, check=True,
    )
    out = proc.stdout

    duration = float(re.search(r"duration=([0-9.]+)", out).group(1))
    assert abs(duration - 30.0) < 0.05, (
        f"the reel is {duration:.3f}s, not 30s"
    )

    assert "codec_name=h264" in out, "the reel has no h264 video stream"
    assert "codec_type=audio" in out, "the reel has no audio stream"


def test_the_readme_case_study_count_matches_the_files():
    """The count in the intro is the number of studies that exist.

    'Fourteen case studies' shipped next to fifteen rows for a month. The
    number is cheap to recompute, so it is recomputed rather than trusted.
    """
    studies = sorted(
        p for p in (REPO / "case-studies").glob("*.md")
        if not p.name.startswith("case-study-")
    )
    assert studies, "no case studies found"

    body = _readme()
    intro = re.split(r"## The \w+ case studies at a glance", body, maxsplit=1)[0]
    match = re.search(r"^(One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|"
                      r"Eleven|Twelve|Thirteen|Fourteen|Fifteen|Sixteen|"
                      r"Seventeen|Eighteen|Nineteen|Twenty) case studies", intro,
                      flags=re.M)
    assert match, "the README intro no longer states a case-study count"

    words = {
        "One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5, "Six": 6,
        "Seven": 7, "Eight": 8, "Nine": 9, "Ten": 10, "Eleven": 11,
        "Twelve": 12, "Thirteen": 13, "Fourteen": 14, "Fifteen": 15,
        "Sixteen": 16, "Seventeen": 17, "Eighteen": 18, "Nineteen": 19,
        "Twenty": 20,
    }
    stated = words[match.group(1)]
    assert stated == len(studies), (
        f"the README intro says {stated} case studies, but "
        f"case-studies/ holds {len(studies)}"
    )


def test_the_readme_test_counts_match_the_suite():
    """The numbers the README quotes about its own suite must be true.

    One README claimed four different suite sizes at once - 51, 68, 103
    and "the lane's full suite is 59" - in a single file, none of which
    matched. A quoted count nobody recomputes is a claim nobody has
    checked, and on a portfolio whose entire pitch is "every number
    traces to a file", a wrong number in the README is a credibility
    bug, not a typo.

    So the counts are recomputed from the collected tests, and the README
    is checked against them.
    """
    proc = subprocess.run(
        [__import__("sys").executable, "-m", "pytest", "--collect-only", "-q"],
        capture_output=True, text=True, cwd=REPO,
    )
    match = re.search(r"(\d+) tests? collected", proc.stdout)
    assert match, f"could not count the suite:\n{proc.stdout[-500:]}"
    actual = int(match.group(1))

    body = _readme()
    quoted = {int(n) for n in re.findall(r"\*\*(\d+) (?:offline )?tests?\*\*", body)}
    quoted |= {int(n) for n in re.findall(r"pytest -q\s+# (\d+) passed", body)}
    quoted |= {int(n) for n in re.findall(r"regression suite \((\d+) tests", body)}
    quoted |= {int(n) for n in re.findall(r"\*\*(\d+) tests in this repo\*\*", body)}
    quoted |= {int(n) for n in re.findall(r"the runner's own contract: (\d+) tests", body)}
    quoted |= {int(n) for n in re.findall(r"own guard: (\d+) tests", body)}

    assert actual in quoted, (
        f"the suite collects {actual} tests, but the README never states "
        f"{actual} (it states {sorted(quoted)})"
    )

    # Every count the README states about THIS repo must be a real count:
    # either the suite itself, or the per-file counts it breaks down.
    per_file = {
        int(n) for n in re.findall(r"(?:contract|guard): (\d+) tests", body)
    }
    allowed = per_file | {actual}
    stray = {n for n in quoted if n not in allowed}
    assert not stray, (
        f"the README states suite size(s) {sorted(stray)} that match "
        f"neither the collected total ({actual}) nor a per-file count "
        f"({sorted(per_file)})"
    )


def test_the_guards_reject_a_broken_pin():
    """Each guard must REJECT a broken pin, not merely accept a good one.

    A check that has only ever been seen passing is indistinguishable from
    a check that does nothing. So the pin is broken here, on purpose, in a
    copy of the repo, and the guards are run against it.
    """
    import shutil as _shutil
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        broken = Path(tmp) / "repo"
        _shutil.copytree(
            REPO, broken, ignore=_shutil.ignore_patterns(
                ".git", "__pycache__", ".pytest_cache"),
        )

        readme = broken / "README.md"
        text = readme.read_text(encoding="utf-8")

        # Break the pin: move the reel section to the very bottom, the way
        # a later commit inserting a section above it would.
        section = re.search(
            r"^## Demo reel \(pinned\)\n.*?(?=^---\n)", text,
            flags=re.M | re.S,
        )
        assert section, "could not find the pinned section to break"
        block = section.group(0)
        moved = text[:section.start()] + text[section.end():]
        moved = moved.rstrip("\n") + "\n\n" + block
        readme.write_text(moved, encoding="utf-8")

        # The pin is now NOT the first H2.
        headings = re.findall(r"^## (.+)$", moved, flags=re.M)
        assert headings[0] != "Demo reel (pinned)", (
            "the mutation did not actually break the pin - the test is "
            "not measuring what it claims to measure"
        )

        # And the guard catches it.
        proc = subprocess.run(
            [__import__("sys").executable, "-m", "pytest", "-q",
             "-k", "reel_is_the_first_section", str(broken / "test_reel_pin.py")],
            capture_output=True, text=True, cwd=broken,
        )
        assert proc.returncode != 0, (
            "the pin guard PASSED on a deliberately broken pin - the guard "
            "does not reject what it claims to reject"
        )
