"""Wave 241 (2026-12-17): the case-study METADATA SCHEMA, pinned offline.

WHY THIS FILE EXISTS HERE, AND NOT IN THE PARENT REPO.

The sibling pins answer link questions: `test_wave100_link_integrity_and_
secret_free_pins.py` asks "does this link RESOLVE?" and
`test_case_study_index_semantic_links.py` asks "does this link MEAN
something?". Neither asks whether the case-study FILES THEMSELVES carry a
consistent metadata header: the required bold-key block, the slug/Repo-path
self-consistency, the exactly-one artifact surface, the relative-asset-path
discipline, the ISO date, and the author sanitization stamp.

THE SCHEMA IS CORPUS-DERIVED, NOT VENDORED. There is no `schemas/*.json`
and no lockfile in this repo: the schema is the convention every file in
`case-studies/` already follows (verified on all 22 files at commit
be417c263b's successor tree before this module was written). These pins
freeze that convention so the NEXT case study is written into it - and so
a refactor that "helpfully" converts the header to YAML frontmatter,
reorders keys, renames a slug, or moves a file without updating its
`**Repo path:**` goes RED instead of drifting silently.

THE SEVEN LAWS PINNED HERE (all measured true on the live corpus):

  P1 REQUIRED KEYS IN HEADER ZONE + FROZEN ORDER. Every case study carries
     `**Audience:**`, `**Author:**`, `**Date:**`, `**Repo path:**` as
     bold-key lines within the first 60 lines, non-empty, in that order.
  P2 EXACTLY-ONE ARTIFACT SURFACE. Exactly one of `**Artifact path:**` /
     `**Interactive HTML companion:**` per file (both = 0, neither = 0 on
     the live corpus). An artifact path names a directory that exists
     under `runs/`; a companion names a relative HTML link that resolves.
  P3 SLUG UNIQUENESS + CHARSET. Basenames are unique and match
     `[a-z0-9]+(-[a-z0-9]+)*\\.md`; the `# Case Study N` number is unique
     across the corpus and >= 1; the corpus never shrinks below 22.
  P4 REPO-PATH SELF-CONSISTENCY. Each file's `**Repo path:**` value is
     exactly `case-studies/<own basename>` - a file moved without its
     metadata updated is caught here.
  P5 RELATIVE ASSET PATHS, NO EXTERNAL URLS. Every `](target)` in every
     case study is relative (no `http(s)://`, no leading `/`), resolves
     inside the portfolio root (no escaping `..`), and its path portion
     (before `#`) exists on disk. Anchors are w100's jurisdiction.
  P6 ISO DATE. The first token of `**Date:**` is a real `YYYY-MM-DD`.
  P7 AUTHOR SANITIZATION STAMP. Every `**Author:**` value is non-empty
     and contains "sanitiz" - publication hygiene, not style.

TEETH (proven at write time): the Repo-path of
`golden-set-construction.md` was mutated to a wrong basename -> P4 RED
while the other six pins stayed green; byte-identical revert (`git diff`
empty). Offline: stdlib only, no network, no external URLs fetched.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASE_STUDIES = ROOT / "case-studies"
REQUIRED_KEYS = ("Audience", "Author", "Date", "Repo path")
SURFACE_KEYS = ("Artifact path", "Interactive HTML companion")
HEADER_ZONE_LINES = 60
CORPUS_FLOOR = 22

_KEY_RX = re.compile(r"^\*\*([^*]+):\*\*\s*(.*)$")
_SLUG_RX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
_CS_NUMBER_RX = re.compile(r"^# Case Study (\d+)")
_LINK_RX = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def _case_study_files() -> list[Path]:
    files = sorted(CASE_STUDIES.glob("*.md"))
    assert files, f"no case studies under {CASE_STUDIES}"
    return files


def _header(text: str) -> list[tuple[str, str, int]]:
    """Return [(key, value, line_no)] bold-key lines in the header zone."""
    out = []
    for i, line in enumerate(text.splitlines()[:HEADER_ZONE_LINES]):
        m = _KEY_RX.match(line)
        if m:
            out.append((m.group(1), m.group(2).strip(), i + 1))
    return out


def _keys_of(text: str) -> dict[str, str]:
    return {k: v for k, v, _ in _header(text)}


def test_p1_required_keys_present_and_ordered():
    """P1: every file carries the four required bold keys, non-empty, in order."""
    for f in _case_study_files():
        entries = _header(f.read_text(encoding="utf-8"))
        by_key: dict[str, int] = {}
        for key, value, lineno in entries:
            if key in by_key:
                raise AssertionError(
                    f"{f.name}: duplicate metadata key {key!r} (lines "
                    f"{by_key[key]} and {lineno})"
                )
            by_key[key] = lineno
        positions = []
        for key in REQUIRED_KEYS:
            assert key in by_key, f"{f.name}: missing required key {key!r}"
            value = dict((k, v) for k, v, _ in entries)[key]
            assert value, f"{f.name}: empty value for {key!r}"
            positions.append(by_key[key])
        assert positions == sorted(positions), (
            f"{f.name}: required-key order drifted: "
            f"{[(k, by_key[k]) for k in REQUIRED_KEYS]} lines {positions}"
        )


def test_p2_exactly_one_artifact_surface_and_it_resolves():
    """P2: exactly one of Artifact path / HTML companion; the surface exists."""
    for f in _case_study_files():
        text = f.read_text(encoding="utf-8")
        keys = _keys_of(text)
        has_artifact = "Artifact path" in keys
        has_companion = "Interactive HTML companion" in keys
        assert has_artifact != has_companion, (
            f"{f.name}: expected EXACTLY ONE artifact surface, got "
            f"artifact={has_artifact} companion={has_companion}"
        )
        if has_artifact:
            m = re.match(r"`([^`]+)`", keys["Artifact path"])
            assert m, f"{f.name}: artifact path not backtick-quoted: {keys['Artifact path']!r}"
            target = ROOT / m.group(1).rstrip("/")
            assert target.is_dir(), (
                f"{f.name}: artifact dir {m.group(1)!r} does not exist "
                f"under the portfolio root"
            )
        else:
            m = _LINK_RX.search(keys["Interactive HTML companion"])
            assert m, (
                f"{f.name}: companion is not a markdown link: "
                f"{keys['Interactive HTML companion']!r}"
            )
            rel = m.group(1)
            assert not rel.startswith(("http://", "https://", "/")), (
                f"{f.name}: companion target not relative: {rel!r}"
            )
            assert (f.parent / rel).resolve().exists(), (
                f"{f.name}: companion target {rel!r} does not resolve"
            )


def test_p3_slug_uniqueness_charset_and_numbers_unique():
    """P3: basenames unique + slug charset; CS numbers unique; corpus >= 22."""
    files = _case_study_files()
    assert len(files) >= CORPUS_FLOOR, (
        f"corpus shrank below {CORPUS_FLOOR}: {len(files)} files"
    )
    basenames = [f.name for f in files]
    assert len(basenames) == len(set(basenames)), "duplicate basenames"
    numbers: dict[int, str] = {}
    for f in files:
        assert _SLUG_RX.match(f.name), f"bad slug charset: {f.name!r}"
        first = f.read_text(encoding="utf-8").splitlines()[0]
        m = _CS_NUMBER_RX.match(first)
        assert m, f"{f.name}: first line is not a '# Case Study N' title: {first!r}"
        n = int(m.group(1))
        assert n >= 1, f"{f.name}: CS number {n} < 1"
        assert n not in numbers, (
            f"CS number {n} claimed by both {numbers[n]!r} and {f.name!r}"
        )
        numbers[n] = f.name


def test_p4_repo_path_self_consistency():
    """P4: each file's Repo path metadata equals its own on-disk path."""
    for f in _case_study_files():
        keys = _keys_of(f.read_text(encoding="utf-8"))
        value = keys["Repo path"]
        m = re.match(r"`([^`]+)`", value)
        assert m, f"{f.name}: Repo path not backtick-quoted: {value!r}"
        expected = f"case-studies/{f.name}"
        assert m.group(1) == expected, (
            f"{f.name}: Repo path {m.group(1)!r} != own path {expected!r} "
            f"(moved without metadata update?)"
        )


def test_p5_relative_asset_paths_resolve_inside_root():
    """P5: every link is relative, resolves inside the root, no externals."""
    for f in _case_study_files():
        text = f.read_text(encoding="utf-8")
        for m in _LINK_RX.finditer(text):
            target = m.group(1)
            assert not target.startswith(("http://", "https://")), (
                f"{f.name}: external URL in a case study: {target!r}"
            )
            assert not target.startswith("/"), (
                f"{f.name}: absolute link target: {target!r}"
            )
            resolved = (f.parent / target).resolve()
            assert resolved.is_relative_to(ROOT), (
                f"{f.name}: link escapes the portfolio root: {target!r}"
            )
            assert resolved.exists(), (
                f"{f.name}: link target does not exist: {target!r}"
            )


def test_p6_dates_are_iso():
    """P6: first token of Date is a real YYYY-MM-DD."""
    for f in _case_study_files():
        value = _keys_of(f.read_text(encoding="utf-8"))["Date"]
        token = value.split()[0] if value.split() else ""
        datetime.date.fromisoformat(token)  # raises ValueError when malformed
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", token), (
            f"{f.name}: Date first token {token!r} is not ISO (full: {value!r})"
        )


def test_p7_author_carries_sanitization_stamp():
    """P7: every Author value is non-empty and mentions sanitization."""
    for f in _case_study_files():
        value = _keys_of(f.read_text(encoding="utf-8"))["Author"]
        assert value, f"{f.name}: empty Author"
        assert "sanitiz" in value.lower(), (
            f"{f.name}: Author lacks the sanitization stamp: {value!r}"
        )
