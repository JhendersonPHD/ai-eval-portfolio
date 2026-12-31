"""Wave 281 (2026-12-21): literal-home-path hygiene pins.

WHY: commit c8e0416 scrubbed the one literal home-dir path from
README.md (quickstart ``cd <home>/Work2027/l3-portfolio/ai-eval-
portfolio/projects/judge-agreement-toolkit`` -> relative ``cd
projects/judge-agreement-toolkit``). Nothing pinned that scrub, so a
future edit could silently re-introduce a machine-local absolute path
into a recruiter-facing README. These tests walk the project's text
corpus and fail on any literal home-dir path.

The banned token is COMPOSED AT RUNTIME (wave-100 file idiom: the pin
must not be the thing it was built to catch) — the root-level
private-leak scanner in ``test_wave100_link_integrity_and_secret_free_
pins.py`` bans the contiguous ``/home/jona...thon`` token in every text
file, this one included.

Corpus rule: scan ``*.md`` / ``*.py`` / ``*.json`` under the project
directory, skipping ``__pycache__`` (compiled .pyc caches legitimately
embed the build-time absolute path in their code-object tables; they
are untracked build artefacts, not content).

Anchors are hand-computed:
  * the corpus is non-empty (README.md must be in it) — a vacuous walk
    passes zero files and would pin nothing;
  * README.md quickstart block contains the relative ``cd
    projects/judge-agreement-toolkit`` line and no ``cd /`` line;
  * the mutator (literal path re-injected) is caught by the same scan.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
LITERAL_HOME = "/home/" + "jona" + "thon"
TEXT_SUFFIXES = (".md", ".py", ".json")


def _corpus_files() -> list[Path]:
    files = [
        p
        for p in sorted(PROJECT_DIR.rglob("*"))
        if p.is_file()
        and p.suffix in TEXT_SUFFIXES
        and "__pycache__" not in p.parts
    ]
    return files


def test_corpus_is_non_empty_and_has_readme():
    files = _corpus_files()
    assert files, "corpus walk found no text files — vacuous pin"
    assert (PROJECT_DIR / "README.md") in files


def test_no_literal_home_path_in_tracked_text_corpus():
    hits = [
        (str(p.relative_to(PROJECT_DIR)), i + 1, line)
        for p in _corpus_files()
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines())
        if LITERAL_HOME in line
    ]
    assert hits == [], f"literal home-dir path re-introduced: {hits}"


def test_readme_quickstart_uses_relative_path():
    readme = (PROJECT_DIR / "README.md").read_text(encoding="utf-8")
    assert "cd projects/judge-agreement-toolkit" in readme
    assert "cd /" not in readme, "absolute cd line back in quickstart"


def test_mutator_would_be_caught():
    # The scan predicate itself, on synthetic content: a re-injected
    # literal must register as a hit, a relative path must not.
    def hits(text: str) -> list[str]:
        return [line for line in text.splitlines() if LITERAL_HOME in line]

    mutated = "cd " + LITERAL_HOME + "/Work2027/l3-portfolio"
    assert hits(mutated) == [mutated]
    assert hits("cd projects/judge-agreement-toolkit") == []
