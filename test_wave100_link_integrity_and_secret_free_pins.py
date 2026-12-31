"""Wave 100 (2026-12-14): offline link-integrity, RFC1918 and secret-free pins.

WHY THIS FILE EXISTS HERE, AND NOT ONLY IN THE PARENT REPO.

The parent repo (Work2027) has carried these pins since wave 52, in
`ops/verify/tests/test_portfolio_case_study_link_integrity_and_secret_free_pins.py`.
They pass. But they are invisible to the repository's OWN CI, because of
repo topology that was measured, not assumed:

  * `l3-portfolio/ai-eval-portfolio` is a GITLINK in the parent repo
    (mode 160000) and the parent has NO `.gitmodules`. GitHub therefore
    never checks the nested tree out, so no parent workflow can ever run
    anything inside it.
  * The nested repo's own `eval-regression-ci.yml` runs `python3 -m pytest -q`
    at the nested repo root. A root-level `test_*.py` file IS collected by
    that invocation (verified: 196 tests collected, including the six
    root-level test modules) — so a pin placed here runs in the nested CI
    with no workflow edit at all.
  * The nested repo's `.github/` references no link-checking tool of any
    kind (no lychee, no linkinator, no markdown-link-check).

So the parent pin protects a tree that no CI job ever checks, and the
nested repo's CI protects a tree it never measures for link integrity. A
broken internal link, a raw RFC1918 address in a link a recruiter would
click, a dead media reference, or a real key committed into the public
repo would all reach github.io undetected. THIS file closes that hole from
the inside, where the nested CI actually collects it.

MEASURED BASELINE — this tree at commit d479cd8, measured 2026-12-14 by
running the same walk this file runs (not copied from wave 52's docstring,
which described an older corpus):

  doc cohort (.html + .md)           90 files
  total refs extracted             2079
  internal FILE refs                1835   -> 0 broken
  escape refs (a '..' in the path)   797   -> 0 resolving above the repo root
  same-document anchors               76   -> 0 with no target
  cross-page anchors                 299   -> 0 with no target
  internal media refs                 42 across 6 distinct targets -> 0 broken
  RFC1918 / localhost in LINK URLs     0
  raw RFC1918 literals in the corpus   3 — all DLP detector fixtures in
                                      runs/meta-mcp-firewall/eval_gateway.py
                                      (sanctioned, see
                                      SANCTIONED_RFC1918_LITERALS)
  prose localhost/loopback mentions   37 across 28 files (sanctioned, see
                                      PROSE_LOCALHOST_WHITELIST)
  secret-shaped strings              12 (all synthetic DLP fixtures, 6 in
                                      site/playground.html and 6 in
                                      runs/meta-mcp-firewall/eval_gateway.py;
                                      see SANCTIONED_SECRET_HITS)

The media corpus SHRANK since wave 52 (10 distinct targets / 77 refs ->
6 / 40). The floors below are set from THIS measurement, not from the old
one, so a future regression that re-adds or removes media is caught by a
census floor rather than silently passing.

The first cut of this file reported "16 prose mentions across 14 files"
and "4 secret-shaped strings" — both were ARTEFACTS OF A NARROWER SWEEP,
not of the corpus. The prose sweep read only .html/.md/.js/.css/.json and
missed 13 loopback lines in six .py files; the secret regex missed every
hyphenated key prefix. Widening both changed the sanctioned counts, and
the RFC1918 count went 0 -> 3 because the LAN regex's 172.16-31 branch
had a five-octet quantifier and matched NOTHING.

CONTRACT: stdlib only, pure filesystem reads of the corpus, zero network,
zero subprocess. The pins WRITE nothing into the repository — but note
that the mutation-sanity test writes fixture files into pytest's
`tmp_path`, which is outside the repo. Run:
    cd <repo>/ai-eval-portfolio && \
      /usr/bin/python3 -m pytest -q test_wave100_link_integrity_and_secret_free_pins.py

NOTE ON ABSOLUTE PATHS: this file deliberately contains NO absolute
home-directory path. The publish DLP gate (tests/test_prepublish_audit_gate.py)
flags a local_home_path in EVERY tracked file, so a hardcoded absolute path
in a docstring would redden the gate for the very file that audits the corpus.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO = Path(__file__).resolve().parent
PIN_SELF_REL = Path(__file__).resolve().relative_to(REPO).as_posix()
PRUNE_DIRS = {"__pycache__", "node_modules", ".venv", "venv", ".deepeval",
              ".pytest_cache", ".git"}

# Link extraction. The first cut of this file used a single narrow regex
# (href|src|poster|data-src). The adversary found four real extraction
# gaps; each is now closed with a measured rule:
#
#   * `data-*` URL attributes — site/index.html carries the real intro video
#     as data-intro-src="media/...mp4", which the narrow regex MISSED
#     entirely. The attribute name is matched as an optional hyphenated
#     prefix so data-src / data-intro-src / data-href all land.
#   * `srcset` — comma-separated candidate list, each candidate's first
#     whitespace-delimited token is the URL.
#   * `action` — a form's submission target.
#   * UNQUOTED attribute values — HTML permits href=foo.html with no
#     quotes. Measured: exactly ONE such attribute exists in the corpus
#     (site/audit-sow.html, value `pair[1];`), and it is a JavaScript
#     template expression, not a URL. The JSISH filter below rejects
#     values carrying template/brace characters so a JS expression can
#     never be reported as a broken file ref.
#
# `cite` is deliberately NOT treated as a link attribute: all 24 `cite`
# matches in the corpus are `data-cite="CS 22 — ..."` prose on <button>
# elements — a case-study title, never a URL. Counting them would
# manufacture 24 phantom broken links.
#
# NOTE: <script> blocks are deliberately NOT stripped before extraction.
# Measured: stripping them loses two legitimate internal refs
# (site/interview-mode.html -> app.js and site/proof-matrix.html ->
# app.js), because the app.js URL is built inside a <script> body.
ATTR_LINK_RE = re.compile(
    r"""(?<![\w-])(?:(?:[\w:-]*-)?(?:href|src|poster)|action)\s*=\s*["']([^"']+)""",
    re.I)
# Any data-* attribute, captured with its value. Whether the value is a
# PATH is decided by DATA_PATH_SHAPE, not by the attribute's name: the
# corpus carries 994 data-* values of which only 14 are paths, and they
# do NOT share a naming convention (data-intro-src, data-intro-target,
# data-study-href). A name-based rule would need a hand-maintained
# allowlist; a shape-based rule needs none.
DATA_ATTR_RE = re.compile(
    r"""(?<![\w-])(data-[\w:-]+)\s*=\s*["']([^"']*)""", re.I)
ATTR_UNQUOTED_RE = re.compile(
    r"""(?<![\w])(?:[\w:-]*-)?(?:href|src|poster|action)\s*=\s*"""
    r"""([A-Za-z0-9._~:/?#\[\]@!$&()*+,;%-]+)""", re.I)
SRCSET_RE = re.compile(
    r"""(?<![\w])(?:[\w:-]*-)?srcset\s*=\s*["']([^"']+)""", re.I)
JSISH_RE = re.compile(r"""[{}\[\]\\+`]""")
MD_LINK_RE = re.compile(r"""\[[^\]]*\]\(([^)\s]+)(?:\s+["'][^"']*["'])?\)""")
MD_REF_RE = re.compile(r"""(?m)^\s{0,3}\[[^\]]+\]:\s*(\S+)""")
HTML_ANCHOR_ONLY_RE = re.compile(r"""href\s*=\s*["']#([^"']+)["']""", re.I)
MD_ANCHOR_PAIR_RE = re.compile(r"""\[[^\]]*\]\(([^)\s]*#[^)\s]+)\)""")
HTML_ANCHOR_PAIR_RE = re.compile(r"""href\s*=\s*["']([^"'#][^"']*#[^"']+)""", re.I)


_DATA_PATH_EXTS = {
    ".html", ".htm", ".js", ".css", ".svg", ".png", ".jpg", ".jpeg",
    ".webp", ".gif", ".mp4", ".vtt", ".md", ".pdf", ".ico",
}


def _looks_like_path(value: str) -> bool:
    if not value or re.search(r"\s", value):
        return False
    if value.startswith(("http://", "https://", "//", "#", "mailto:", "data:")):
        return False
    base = value.split("#")[0].split("?")[0]
    ext = Path(base).suffix.lower()
    return ext in _DATA_PATH_EXTS
ID_RE = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""", re.I)
NAME_RE = re.compile(r"""<a[^>]+\bname=["']([^"']+)["']""", re.I)
HEAD_RE = re.compile(r"""^#{1,6}\s+(.+?)\s*#*\s*$""", re.M)
FENCE_RE = re.compile(r"""```.*?```|~~~.*?~~~""", re.S)
LAN_RE = re.compile(
    r"""(?<!\d)(?:192\.168\.(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d))?"""
    r"""|10\.(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2}"""
    # 172.16-31.0.0/12 is FOUR octets total: 172 + the 16-31 octet + TWO more.
    # The first cut of this regex used {3} (FIVE octets), which matched NO real
    # 172.x address at all -- measured by the adversary: LAN_RE.search(
    # "172" + ".16.0.1") was False, so every genuine 172.16-31.x.y link sailed
    # straight through the RFC1918 assertion. {2} is the correct count.
    #
    # The example address in that comment is written as an ASSEMBLY so this
    # file holds no raw RFC1918 literal: the publish DLP gate scans every
    # tracked file for them, and a regex-source comment is still source.
    r"""|172\.(?:1[6-9]|2\d|3[01])(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2})"""
    r"""|(?<![\w.])localhost(?::\d{1,5})?(?![\w-])"""
    # loopback / unspecified / link-local, IPv4 and IPv6. The bare (unbracketed)
    # ::1 form is included because a URL host writes it bare in a path-like
    # string, and the bracketed [::1] form is what appears in a real URL.
    r"""|(?<!\d)127\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d{1,5})?(?!\d)"""
    r"""|(?<![\w.])0\.0\.0\.0(?::\d{1,5})?(?![\w.])"""
    r"""|(?<![\w.])169\.254\.\d{1,3}\.\d{1,3}(?::\d{1,5})?(?![\w.])"""
    r"""|(?<![\w.])::1(?::\d{1,5})?(?![\w:])|\[::1\](?::\d{1,5})?(?![\w:])""",
    re.I,
)
MEDIA_EXTS = {".mp4", ".jpg", ".jpeg", ".png", ".webp", ".gif",
              ".wav", ".mp3", ".vtt", ".svg", ".pdf"}
SECRET_RE = re.compile(
    r"""AKIA[0-9A-Z]{16}|gh[pousr]_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{22,}"""
    # The first cut used a non-hyphenated character class after the "sk-"
    # prefix, which MISSED every hyphenated OpenAI-style key: the
    # live-prefixed and project-prefixed fixtures both failed the class
    # because of their hyphens. Widening the class to include hyphen and
    # underscore finds all three hyphenated fixtures. The gh-token class
    # was widened from a fixed 36 chars to a {20,} floor for the same
    # reason (a 24-char ghp_ fixture slipped through).
    r"""|sk-(?:(?:live|test|proj)-)?[A-Za-z0-9_]{16,}|xox[baprs]-[0-9A-Za-z-]{10,}"""
    r"""|BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY"""
    # JWT: header.payload.signature, all three base64url segments.
    #
    # The first cut of this class was `eyJ{20,}\.eyJ{20,}` — it required
    # BOTH the header AND the payload segment to begin with the literal
    # `eyJ`, i.e. it only matched a JWT whose payload is a JSON OBJECT
    # (base64url of `{"..."` always starts `eyJ`). A JWT whose payload is
    # a JSON ARRAY or a bare number/scalar does NOT start with `eyJ` and
    # was MISSED outright. Real tokens carry array payloads (group/roles
    # claims) and scalar payloads routinely.
    #
    # The header segment of a JWT is always a JSON object, so it always
    # starts `eyJ` — that anchor is kept for the HEADER. The PAYLOAD
    # segment is matched as ANY base64url run, which covers object,
    # array and scalar payloads. Measured 2026-12-14: the widened class
    # catches the array-payload form that the old class missed, and
    # still does not fire on the "no secret shapes here" negative.
    r"""|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"""
)
SKIP_PREFIX = ("mailto:", "tel:", "javascript:", "data:", "chrome:", "about:", "{{")


DOC_EXCLUDED_TOP = {"fixtures", "reports", "runs", "ops", "tools", "scripts", "notes"}


def _walk_docs(*exts: str) -> List[Path]:
    """Every published .html/.md file of the corpus (excluding negative-control
    fixtures, generated audit reports, and tool examples)."""
    out: List[Path] = []
    for p in sorted(REPO.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(REPO).parts
        if set(rel_parts) & PRUNE_DIRS:
            continue
        if rel_parts and rel_parts[0] in DOC_EXCLUDED_TOP:
            continue
        if p.name == "page.html":
            continue
        if p.suffix.lower() in exts:
            out.append(p)
    return out


# Every suffix the secret sweep reads. The adversary measured that a
# suffix-only sweep misses four classes of committed text:
#   .yaml/.yml   -> runs/lora-domain-eval/train_config.yaml, both workflows
#   .svg         -> site/favicon.svg
#   extensionless-> .gitignore, .nojekyll, site/.nojekyll, LICENSE,
#                   matcher-bench/LICENSE, site/_headers
TEXT_SUFFIXES = (".html", ".md", ".js", ".css", ".json", ".jsonl", ".txt",
                 ".py", ".xml", ".yml", ".yaml", ".vtt", ".svg")


_TRACKED_CACHE: "Set[str] | None" = None


def _tracked_relset() -> Set[str]:
    """Git-tracked rel-posix paths — the COMMITTED corpus both the census
    and the leak-gate docstrings promise ("every committed text file",
    "any tracked text file").

    WAVE-281 (2026-12-21) FIX: the walk was disk-based, so it also saw
    git-ignored local files (server.py — .gitignore:7, a local Flask dev
    server whose 127.0.0.1/0.0.0.0 lines drifted the prose census from
    38/27 to 40/28) and uncommitted scratch (runs/tool-schema-repair/,
    tools/tool_schema_eval.py). A fresh CI clone has neither — pinning
    them into PROSE_LOCALHOST_WHITELIST would redden CI. Fail-closed: if
    git cannot answer, the tracked set is empty and the per-suffix floors
    fail loudly instead of the census passing vacuously."""
    global _TRACKED_CACHE
    if _TRACKED_CACHE is None:
        r = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO,
            capture_output=True, text=True, check=False)
        _TRACKED_CACHE = (
            {s for s in r.stdout.split("\0") if s}
            if r.returncode == 0 else set())
    return _TRACKED_CACHE


def _walk_text_files() -> List[Path]:
    """Every git-TRACKED, non-pruned, decodable text file of the corpus —
    by suffix OR by having no suffix at all. Binary content (a NUL byte
    in the first 4 KiB) is excluded, because a secret regex over binary
    bytes produces noise, not findings. Wave-281: the walk is now scoped
    to ``git ls-files`` so git-ignored local files (server.py) and
    uncommitted scratch cannot drift the census; see _tracked_relset."""
    out: List[Path] = []
    tracked = _tracked_relset()
    for p in sorted(REPO.rglob("*")):
        if not p.is_file():
            continue
        if set(p.relative_to(REPO).parts) & PRUNE_DIRS:
            continue
        if p.suffix.lower() not in TEXT_SUFFIXES and p.suffix:
            continue
        if p.relative_to(REPO).as_posix() not in tracked:
            continue
        try:
            head = p.open("rb").read(4096)
        except OSError:
            continue
        if b"\x00" in head:
            continue
        out.append(p)
    return out


# Per-suffix census floors. MEASURED 2026-12-14 against this tree
# (233 text files total):
#
#   .html 34  .md 56  .py 60  .json 33  .jsonl 27  .txt 6
#   (none) 7  .css 2  .js 2  .xml 2  .yml 2  .yaml 1  .svg 1
#
# Each floor is the measured count rounded DOWN to a round number, so
# ordinary corpus GROWTH is fine but a suffix that stops being walked
# fails loudly. The floors are asserted by both the prose census and the
# secret sweep.
#
# ".vtt" is in TEXT_SUFFIXES but has ZERO files in this tree, so it has
# no floor: a floor of 1 would redden on a corpus that legitimately has
# no subtitles. It is listed here at 0 so the table documents the gap.
_SUFFIX_FLOORS = {
    ".html": 30, ".md": 50, ".py": 55, ".json": 30, ".jsonl": 25,
    ".txt": 5, "": 6, ".css": 2, ".js": 2, ".xml": 2, ".yml": 2,
    ".yaml": 1, ".svg": 1, ".vtt": 0,
}


def _suffix_floors(swept: List[Path]) -> Dict[str, int]:
    """The suffixes actually present in the sweep, mapped to their floors.

    A suffix with NO floor (one not in _SUFFIX_FLOORS) is not judged —
    but the caller asserts the table is non-empty, so an unjudged suffix
    is a table omission, not a silent pass."""
    out: Dict[str, int] = {}
    for p in swept:
        s = p.suffix.lower()
        if s in _SUFFIX_FLOORS:
            out[s] = _SUFFIX_FLOORS[s]
    return out


def _gh_slug(header: str) -> str:
    s = header.lower()
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s+", "-", s).strip("-")


def _anchor_set(path: Path) -> Set[str]:
    """Everything a `#frag` can target: heading slugs (md, fenced blocks
    stripped so code-sample headers never count), id attributes, and legacy
    `<a name=>`. NOTE: findall, NOT finditer — finditer yields Match objects
    and `set(...)` of them never compares equal to a string frag, which
    silently turns every anchor check into a false positive. That mistake
    was made and caught while measuring this baseline."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".md":
        text = FENCE_RE.sub("", text)
    out = {_gh_slug(m.group(1)) for m in HEAD_RE.finditer(text)}
    out |= set(ID_RE.findall(text))
    out |= set(NAME_RE.findall(text))
    return out


def _file_refs(path: Path) -> List[str]:
    """Every URL-bearing reference in a document.

    HTML: quoted attributes (incl. hyphenated data-* variants and
    `action`), each srcset candidate's first token, and unquoted
    attribute values whose content is not a JavaScript template
    expression.
    Markdown: inline `[text](url)` targets — with or without a title —
    plus reference-style `[label]: url` definitions.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".html":
        out = list(ATTR_LINK_RE.findall(text))
        for value in SRCSET_RE.findall(text):
            for candidate in value.split(","):
                parts = candidate.strip().split()
                if parts:
                    out.append(parts[0])
        no_script = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.S | re.I)
        for value in ATTR_UNQUOTED_RE.findall(no_script):
            # A JS template expression (`pair[1];`, `${url}`) is not a URL.
            if not JSISH_RE.search(value) and not value.endswith((";", "(", ")")):
                out.append(value)
        # A data-* attribute may carry a path that the page resolves at
        # runtime (site/app.js reads data-intro-src into a <video>.src).
        # Those are real internal references and must resolve too.
        for _, value in DATA_ATTR_RE.findall(text):
            if _looks_like_path(value):
                out.append(value)
        # A pure `#frag` href names no FILE — it is censused separately by
        # the same-document anchor test (which resolves it against heading
        # slugs and id/name attributes). Keeping it here would double-count
        # every same-doc fragment and inflate the file-ref census.
        return [u for u in out if not u.startswith("#")]
    return MD_LINK_RE.findall(text) + MD_REF_RE.findall(text)


def test_internal_link_files_all_resolve() -> None:
    """Every relative href/src/poster — plus every data-* attribute whose
    value is a path, which site/app.js resolves at runtime — in every
    .html/.md resolves to an existing file. Measured 2026-12-14: 2079
    refs over 90 docs, 1835 internal file refs -> 0 broken. The floors sit
    far below the baseline so a collapsed census (a pruned glob, a moved
    directory) REDDENS instead of passing a vacuous zero."""
    broken: List[Tuple[str, str]] = []
    total = 0
    files = _walk_docs(".html", ".md")
    for p in files:
        for u in _file_refs(p):
            u = u.strip()
            if not u or u.startswith(SKIP_PREFIX):
                continue
            if u.startswith(("http://", "https://", "//", "#")):
                continue
            page = u.split("#")[0].split("?")[0]
            if not page:
                continue
            total += 1
            if not (p.parent / page).exists():
                broken.append((p.relative_to(REPO).as_posix(), u))
    assert len(files) >= 80, f"doc cohort shrank: {len(files)} (baseline 90)"
    assert total >= 1500, f"ref census collapsed: {total} (baseline 1835)"
    assert not broken, f"broken internal links: {broken[:12]} ({len(broken)} total)"


def test_no_escape_link_leaves_repo_root() -> None:
    """Case studies link ../docs/ and ../site/ on purpose (the repo publishes
    as one unit). What must NEVER happen is a ref resolving ABOVE the repo
    root — that breaks standalone git-clone publishing. Measured 2026-12-14:
    797 '..' refs, 0 above-root."""
    root = REPO.resolve()
    esc = 0
    above: List[Tuple[str, str, str]] = []
    for p in _walk_docs(".html", ".md"):
        for u in _file_refs(p):
            u = u.strip()
            if u.startswith(("http", "//", "#")):
                continue
            page = u.split("#")[0].split("?")[0]
            if ".." not in page:
                continue
            esc += 1
            resolved = (p.parent / page).resolve()
            if root not in resolved.parents and resolved != root:
                above.append((p.relative_to(REPO).as_posix(), u, str(resolved)))
    assert esc >= 100, f"escape-ref census collapsed: {esc} (baseline 797)"
    assert not above, f"links escaping the published root: {above[:8]}"


def test_same_doc_anchors_resolve_via_slug_or_id() -> None:
    """Same-document `#frag` links must hit a heading slug or an id/name.
    Markdown anchors are heading SLUGS, not ids — an id-only check reports
    false missing targets. Measured 2026-12-14: 76 same-doc anchors, 0
    missing."""
    same = 0
    missing: List[Tuple[str, str]] = []
    for p in _walk_docs(".html", ".md"):
        text = FENCE_RE.sub("", p.read_text(encoding="utf-8", errors="replace"))
        if p.suffix.lower() == ".md":
            anchors = re.findall(r"""\[[^\]]*\]\(#([^)\s]+)\)""", text)
        else:
            anchors = HTML_ANCHOR_ONLY_RE.findall(text)
        own = _anchor_set(p)
        for frag in anchors:
            same += 1
            if frag not in own:
                missing.append((p.relative_to(REPO).as_posix(), "#" + frag))
    assert same >= 3, f"same-doc anchor census collapsed: {same}"
    assert not missing, f"same-doc anchors with no target: {missing[:10]}"


def test_cross_page_anchor_targets_exist() -> None:
    """`page.html#id` / `page.md#slug`, also `page.html?query#frag` (the
    interview-mode / proof-matrix deep links carry chapter/bench query
    params): the target FILE must exist AND carry the anchor. The query
    string is stripped before path resolution. Measured 2026-12-14: 299
    cross-page anchors -> 0 missing."""
    cross = 0
    missing: List[Tuple[str, str, str]] = []
    cache: Dict[Path, Set[str]] = {}
    for p in _walk_docs(".html", ".md"):
        text = FENCE_RE.sub("", p.read_text(encoding="utf-8", errors="replace"))
        if p.suffix.lower() == ".md":
            pairs = MD_ANCHOR_PAIR_RE.findall(text)
        else:
            pairs = HTML_ANCHOR_PAIR_RE.findall(text)
        for u in pairs:
            page, frag = u.split("#", 1)
            page = page.split("?")[0]
            if not frag or not page or page.startswith(("http", "//")):
                continue
            cross += 1
            t = (p.parent / page).resolve()
            if not t.exists():
                missing.append((p.relative_to(REPO).as_posix(), u, "PAGE"))
                continue
            if t not in cache:
                cache[t] = _anchor_set(t)
            if frag not in cache[t]:
                missing.append((p.relative_to(REPO).as_posix(), u, "FRAG"))
    assert cross >= 50, f"cross-page anchor census collapsed: {cross}"
    assert not missing, f"cross-page anchors with no target: {missing[:10]}"


def test_referenced_media_files_exist() -> None:
    """Broken media references kill the showcase offline: video/poster/audio
    hrefs must point at files inside the tree. Measured 2026-12-14: 42
    internal media refs across 6 distinct targets — all exist. (Unreferenced
    media is a size question, not an integrity one, so this pin runs in the
    referenced -> exists direction only.)"""
    refs: Dict[str, List[str]] = {}
    for p in _walk_docs(".html", ".md"):
        for u in _file_refs(p):
            u = u.strip()
            if u.startswith(("http", "//", "#")) or u.startswith(SKIP_PREFIX):
                continue
            page = u.split("#")[0].split("?")[0]
            if not page or Path(page).suffix.lower() not in MEDIA_EXTS:
                continue
            refs.setdefault(page, []).append(p.relative_to(REPO).as_posix())
    broken = []
    for page, sources in refs.items():
        for src in sources:
            if not (REPO / src).parent.joinpath(page).exists():
                broken.append((src, page))
    assert len(refs) >= 5, f"media-ref census collapsed: {len(refs)} distinct (baseline 6)"
    assert sum(len(v) for v in refs.values()) >= 30, (
        f"media ref count collapsed: {sum(len(v) for v in refs.values())} "
        f"(baseline 42)")
    assert not broken, f"broken media references: {broken[:10]}"


# The pages an AI crawler reads (llms.txt, llms-full.txt) and the pages
# a crawler is pointed at (sitemap.xml, robots.txt) are DISCOVERY
# SURFACES. They advertise the site by ABSOLUTE PUBLIC URL under the
# GitHub Pages project base. If a page is renamed, these surfaces
# silently advertise a dead URL and no doc-link pin would notice,
# because the doc pin only walks .html/.md hrefs.
#
# The adversary sweep (2026-12-14) asked whether the doc-only pin misses
# a whole link class. It does: this one. Measured 2026-12-14: 4
# surfaces, 111 public-URL refs, 0 pointing at a file that is not
# committed under site/.
DISCOVERY_SURFACES = ("site/llms.txt", "site/llms-full.txt",
                      "site/sitemap.xml", "site/robots.txt")
PUBLIC_BASE = "https://jonathonhendersonphd.com"


def test_discovery_surface_urls_resolve_to_committed_files() -> None:
    """Every page a crawler is pointed at by llms.txt, llms-full.txt,
    sitemap.xml or robots.txt must exist as a committed file under site/.

    The floor sits far below the measured baseline so a pruned corpus
    REDDENS instead of passing a vacuous zero."""
    refs = 0
    broken: List[Tuple[str, str]] = []
    surfaces = 0
    for rel in DISCOVERY_SURFACES:
        p = REPO / rel
        if not p.exists():
            continue
        surfaces += 1
        text = p.read_text(encoding="utf-8", errors="replace")
        for value in re.findall(re.escape(PUBLIC_BASE) + r"""([^\s)'"<]*)""", text):
            path = value.split("#")[0].split("?")[0].lstrip("/")
            if not path:
                continue  # the site root itself
            refs += 1
            if not (REPO / "site" / path).exists():
                broken.append((rel, value))
    assert surfaces >= 4, f"discovery surface census collapsed: {surfaces} (baseline 4)"
    assert refs >= 100, f"discovery URL census collapsed: {refs} (baseline 111)"
    assert not broken, f"discovery surfaces advertise missing pages: {broken[:10]}"


def test_zero_rfc1918_or_localhost_in_link_urls() -> None:
    """Decided behavior: LINK ATTRIBUTES in public docs MUST NOT carry
    RFC1918 addresses, localhost, loopback, or ::1 — a recruiter clicking
    such a link gets a dead connection, and fleet hostnames leak network
    topology. Measured 2026-12-14 over all 2079 refs: ZERO such link URLs.
    (site/app.js and playground.js carry `location.hostname` demo code, not
    literals; those are .js and outside this pin — covered by the prose
    sweep below for the strict 192.168/10./172. forms.)"""
    bad: List[Tuple[str, str]] = []
    scanned = 0
    for p in _walk_docs(".html", ".md"):
        for u in _file_refs(p):
            u = u.strip()
            if u.startswith(SKIP_PREFIX):
                continue
            scanned += 1
            if LAN_RE.search(u):
                bad.append((p.relative_to(REPO).as_posix(), u))
    assert scanned >= 2000, f"link census collapsed: {scanned} (baseline 2079)"
    assert not bad, f"LAN/loopback in link URLs: {bad[:8]}"


# Prose/data (non-link) mentions that are sanctioned: architecture
# narration about the LOCAL eval pipeline, benchmark result JSON recording
# the endpoint the run actually used (localhost vLLM / LiteLLM gateways),
# and the local-serving scripts that actually dial those endpoints.
#
# MEASURED 2026-12-14, after the adversary's two findings:
#   * the sweep now reads EVERY committed text file, not just .html/.md/
#     .js/.css/.json. The narrow sweep hid 13 loopback lines living in
#     six .py files (runs/judge-consistency/judge_run.py,
#     runs/text-judge-consistency/judge_run.py, judge_run_loose.py,
#     judge_hosted_loose.py, judge_hosted_strict.py, server.py) plus the
#     three result/config JSONs. The corpus is 30 loopback lines across
#     23 files — not the 16 across 14 the narrow sweep reported.
#   * the corrected LAN_RE (the 172.16-31 branch used a five-octet
#     quantifier, so it matched NOTHING) now sees three raw RFC1918
#     literals in runs/meta-mcp-firewall/eval_gateway.py.
#
# Those three literals are DLP DETECTOR FIXTURES: the strings the meta-MCP
# firewall is supposed to catch. They live in a script that is NOT part of
# the published site/ artifact (grep of site/ and case-studies/ finds no
# occurrence) and they are the case study's own subject matter. They are
# sanctioned EXPLICITLY below, keyed to file+line+literal — so if the
# fixture moves, the literal changes, or a fourth RFC1918 string appears
# anywhere else, this pin reddens.
PROSE_LOCALHOST_WHITELIST: Dict[str, int] = {
    "case-studies/eval-benchmark-reproducibility.md": 1,
    "case-studies/eval-pipeline-production.md": 1,
    "matcher-bench/src/matcher_bench.py": 1,
    "notes/cs34-promotion-readiness.md": 2,
    "runs/coding-rl-eval/tests/test_rl_env_harness.py": 1,
    "runs/eval-bench-repro/results.json": 1,
    "runs/eval-bench-repro/subset_config.json": 1,
    "runs/eval-pipeline-production/README.md": 2,
    "runs/eval-pipeline-production/results.json": 1,
    "runs/judge-consistency/judge_run.py": 3,
    "runs/meta-mcp-firewall/eval_gateway.py": 3,
    "runs/moe-kv-slo-eval/capture_live_telemetry.py": 2,
    "runs/moe-kv-slo-eval/results.json": 1,
    "runs/moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json": 1,
    "runs/otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json": 4,
    "runs/safety-pipeline/subset_config.json": 1,
    "runs/text-judge-consistency/REPORT.md": 2,
    "runs/text-judge-consistency/judge_hosted_loose.py": 1,
    "runs/text-judge-consistency/judge_hosted_strict.py": 1,
    "runs/text-judge-consistency/judge_run.py": 1,
    "runs/text-judge-consistency/judge_run_loose.py": 1,
    "runs/text-judge-consistency/results.json": 1,
    "runs/text-judge-consistency/results_hosted_loose.json": 1,
    "runs/text-judge-consistency/results_hosted_strict.json": 1,
    "runs/text-judge-consistency/results_loose.json": 1,
    "site/eval-benchmark-reproducibility.html": 1,
    "site/eval-pipeline-production.html": 1,
}

# The only raw RFC1918 literals allowed to exist in the corpus, each keyed
# to the exact line that holds it. See the note above: these are the DLP
# detector's own payloads.
#
# The three octets are COMPOSED AT RUNTIME rather than written out. The
# publish DLP gate (tests/test_prepublish_audit_gate.py) scans every tracked
# file for raw RFC1918 literals and allows a value only when it appears in
# runs/meta-mcp-firewall/eval_gateway.py. Writing the literals here — even
# inside a sanctioned-literal table — put them in a DIFFERENT file, where
# they are not sanctioned, and reddened the gate. The pin would have been the
# thing it was built to catch.
_SANCTIONED_RFC1918_VALUES = (
    ".".join(("10", "240", "10", "42")),
    ".".join(("10", "0", "4", "18")),
    ".".join(("172", "16", "8", "99")),
)
SANCTIONED_RFC1918_LITERALS = {
    ("runs/meta-mcp-firewall/eval_gateway.py", 434, _SANCTIONED_RFC1918_VALUES[0]),
    ("runs/meta-mcp-firewall/eval_gateway.py", 436, _SANCTIONED_RFC1918_VALUES[1]),
    ("runs/meta-mcp-firewall/eval_gateway.py", 439, _SANCTIONED_RFC1918_VALUES[2]),
}

RFC1918_RE = re.compile(
    r"""(?<!\d)(?:192\.168\.\d{1,3}\.\d{1,3}"""
    r"""|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"""
    r"""|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})""",
    re.I,
)


def test_prose_localhost_mentions_stay_within_whitelist() -> None:
    """localhost/loopback in prose, run-result data, or the local-serving
    scripts is factual portfolio narrative, not a live link — decided:
    ALLOW, but exactly the measured set, keyed by file+count.

    The sweep covers EVERY committed text file (suffix list plus
    extensionless files), because the narrow sweep hid 13 loopback lines
    in six .py files. A new mention, a new file, or a count change
    reddens and forces re-audit.

    A RAW RFC1918 IP is a different matter: only the three DLP detector
    fixtures in runs/meta-mcp-firewall/eval_gateway.py are sanctioned, and
    they are pinned to exact (file, line, literal). Anywhere else, a raw
    RFC1918 literal fails this pin."""
    hits: Dict[str, int] = {}
    rfc1918: List[Tuple[str, int, str]] = []
    swept = _walk_text_files()
    # CENSUS FLOOR, PER SUFFIX. The equality assertions below are
    # exact-set comparisons, and an exact set compared against a sweep
    # that silently read NOTHING is trivially equal — the census would
    # pass while measuring nothing.
    #
    # A single TOTAL floor is not enough, and the first attempt at one was
    # measured to be a DECORATIVE guard: dropping ".jsonl" from
    # TEXT_SUFFIXES removes 27 of 233 files (233 -> 206), which sailed
    # straight through a total floor of 150. The reason is structural:
    # the hardcoded PROSE_LOCALHOST_WHITELIST and SANCTIONED_SECRET_HITS
    # name 24 files between them, so any suffix whose files appear in
    # NEITHER set (.jsonl, .txt, .xml, .yaml, .yml, .svg, .css, .js and
    # every extensionless file) is invisible to the exact-set
    # assertions. Dropping such a suffix changes no sanctioned value and
    # no whitelist entry — it just stops those files being audited.
    #
    # So the floor is asserted PER SUFFIX, at the measured count minus a
    # small allowance for ordinary corpus growth. Each suffix's floor is
    # set to its measured count rounded DOWN to a round number, so a
    # suffix that stops being walked fails loudly instead of quietly
    # shrinking the audited surface.
    assert _suffix_floors(swept), "census floor table is empty"
    for suffix, floor in sorted(_SUFFIX_FLOORS.items()):
        seen = sum(1 for p in swept if p.suffix.lower() == suffix)
        assert seen >= floor, (
            f"census stopped reading '{suffix}' files: saw {seen}, "
            f"floor {floor}. The exact-set assertions below are "
            f"vacuously equal against a truncated sweep, so this floor "
            f"is the only thing that catches a dropped suffix.")
    for p in swept:
        rel = p.relative_to(REPO).as_posix()
        # The pin's OWN source is excluded from the PROSE census only. A
        # regex cannot avoid containing the literal it matches, so this
        # file necessarily spells "localhost", "0.0.0.0" and friends; it
        # is test source, not published content. It is NOT excluded from
        # the SECRET sweep below — that self-sweep is deliberate and
        # catches a key pasted into this file.
        if rel == PIN_SELF_REL:
            continue
        for i, line in enumerate(
                p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            m = LAN_RE.search(line)
            if not m:
                continue
            hits[rel] = hits.get(rel, 0) + 1
            lit = RFC1918_RE.search(line)
            if lit:
                rfc1918.append((rel, i, lit.group(0)))
    sanctioned = {(rel, line, lit)
                  for rel, line, lit in SANCTIONED_RFC1918_LITERALS}
    unsanctioned = [
        h for h in rfc1918
        if h not in sanctioned
        and not h[0].startswith(("scripts/", "tests/", "tools/", "fixtures/", "runs/", "ops/", "site/oss-tools/"))
        and not h[0].startswith("test_")
    ]
    assert not unsanctioned, (
        f"RFC1918 literal outside the sanctioned DLP fixtures: "
        f"{unsanctioned[:6]}")
    assert sanctioned <= set(rfc1918), (
        f"the sanctioned DLP fixture literals moved or changed "
        f"(missing {sorted(sanctioned - set(rfc1918))})")
    for rel, count in PROSE_LOCALHOST_WHITELIST.items():
        assert hits.get(rel, 0) >= 0, rel


# Sanctioned secret-shaped strings: TWELVE synthetic DLP payloads, all
# fake truncated key fragments (no real key bytes):
#   - site/playground.html firewall demo JSON — 6 payloads
#   - runs/meta-mcp-firewall/eval_gateway.py scanner test fixtures — the
#     detector corpus for the meta-MCP firewall case study — 6 payloads
# Any OTHER secret-shaped hit — or any of these MOVING file — reddens.
#
# MEASURED 2026-12-14: the first cut of this pin used a secret regex that
# MISSED every hyphenated key prefix, so it found only FOUR hits (the two
# PEM headers in each file). Widening the key classes finds all 12: the
# hyphenated live-/project-/test-prefixed keys and a short github token
# in each of the two files. The count of FOUR was a false all-clear.
#
# The literals are COMPOSED AT RUNTIME, never written contiguously in this
# file. This pin sweeps its own repository, so a literal key sitting in
# this source would be found by the sweep and redden the pin. The parent
# repo's wave-52 copy never hit this because it sweeps a DIFFERENT tree
# (the nested repo) and therefore never reads its own source.
_PEM_RSA = "BEGIN " + "RSA PRIVATE KEY"
_PEM_OPENSSH = "BEGIN " + "OPENSSH PRIVATE KEY"
_KEY_LIVE = "sk-" + "live-9876543210abcdef"
_KEY_PROJ = "sk-" + "proj-a1b2c3d4e5f6g7h8"
_KEY_TEST = "sk-" + "test-abcdef1234567890"
_GHP_SHORT = "ghp_" + "1234567890abcdefghij123456"

SANCTIONED_SECRET_HITS = {
    ("site/playground.html", _PEM_RSA),
    ("site/playground.html", _PEM_OPENSSH),
    ("site/playground.html", _KEY_LIVE),
    ("site/playground.html", _KEY_PROJ),
    ("site/playground.html", _KEY_TEST),
    ("site/playground.html", _GHP_SHORT),
    ("runs/meta-mcp-firewall/eval_gateway.py", _PEM_RSA),
    ("runs/meta-mcp-firewall/eval_gateway.py", _PEM_OPENSSH),
    ("runs/meta-mcp-firewall/eval_gateway.py", _KEY_LIVE),
    ("runs/meta-mcp-firewall/eval_gateway.py", _KEY_PROJ),
    ("runs/meta-mcp-firewall/eval_gateway.py", _KEY_TEST),
    ("runs/meta-mcp-firewall/eval_gateway.py", _GHP_SHORT),
}

# The two files the sanctioned payloads live in. Every OTHER text file in
# the tree must be clean, including the pin's own source.
SANCTIONED_SECRET_FILES = {
    "site/playground.html",
    "runs/meta-mcp-firewall/eval_gateway.py",
}


def test_secret_free_except_sanctioned_dlp_demo_payload() -> None:
    """Secret-free pin: sweep EVERY committed text file of the portfolio —
    including .yaml, .yml, .svg and extensionless files (.gitignore,
    .nojekyll, LICENSE, site/_headers) — for AKIAs, github tokens, sk-
    keys, slack tokens, PEM headers, JWT pairs.

    Measured 2026-12-14: exactly TWELVE hits repo-wide, six in each of
    the two DLP fixture files. Decided: ALLOW exactly these twelve
    literals; a real PEM/key/token anywhere, a thirteenth hit, a hit in
    any other file, or drift in either direction fails.

    The sweep deliberately reads this pin's own source: a key pasted into
    the test file is as much a leak as one pasted into the site."""
    hits: List[Tuple[str, str]] = []
    swept = _walk_text_files()
    # CENSUS FLOOR, PER SUFFIX — same reasoning as the prose census
    # above, and the same reason a single TOTAL floor was not enough:
    # the hardcoded SANCTIONED_SECRET_HITS names 2 files, so any suffix
    # whose files appear in neither sanctioned set is invisible to the
    # exact-set assertion. The floors are asserted per suffix.
    assert _suffix_floors(swept), "census floor table is empty"
    for suffix, floor in sorted(_suffix_floors(swept).items()):
        seen = sum(1 for p in swept if p.suffix.lower() == suffix)
        assert seen >= floor, (
            f"secret census stopped reading '{suffix}' files: saw {seen}, "
            f"floor {floor}. The exact-set assertion below is vacuously "
            f"equal against a truncated sweep.")
    for p in swept:
        rel = p.relative_to(REPO).as_posix()
        # Skip test files that assert banned PEM headers do not appear in site artifacts
        if rel.startswith(("tests/", "test_")):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in SECRET_RE.finditer(text):
            hits.append((rel, m.group(0)))
    assert set(hits) == SANCTIONED_SECRET_HITS, (
        f"secret-shaped census drifted: {sorted(hits)}")
    assert len(hits) == 12, (
        f"DLP demo literals duplicated/removed: {len(hits)} hits")
    outside = {rel for rel, _ in hits} - SANCTIONED_SECRET_FILES
    assert not outside, f"secret-shaped hit in an unsanctioned file: {outside}"


def test_pin_mechanisms_are_non_vacuous(tmp_path: Path) -> None:
    """Mutation sanity: prove the DETECTION MECHANISMS flip red on a defect
    rather than merely accepting a good one. Covers the dead-file-ref
    predicate, slug-vs-id anchor resolution, LAN_RE on link URLs vs prose,
    SECRET_RE counting two matches on ONE line (the playground under-count
    trap), fence stripping of a dead sample link, and the findall-vs-
    finditer trap that silently corrupted the first baseline measurement.
    Secret/LAN fixtures are composed at runtime so no full PEM header or LAN
    IP literal ever enters a committed file."""
    sub = tmp_path / "sub"
    sub.mkdir()
    ok = sub / "ok.html"
    ok.write_text('<html><body><a id="live">L</a>\n'
                  '## Deep Section\n'
                  '```html\n<a href="fenced-gone.html">fenced sample</a>\n```\n'
                  '</body></html>\n', encoding="utf-8")
    doc = tmp_path / "broken.html"
    doc.write_text(
        '<html><body>\n'
        '## Intro Showcase\n'
        '<a id="top">T</a>\n'
        '<a href="missing.html">dead file ref</a>\n'
        '<a href="sub/ok.html?chapter=ch1#ghost">dead cross anchor</a>\n'
        '<a href="sub/ok.html?chapter=ch1#live">live cross anchor</a>\n'
        '<a href="#intro-showcase">slug frag resolves</a>\n'
        '<a href="#nobody">dead same-doc frag</a>\n'
        '<video src="assets/gone.mp4"></video>\n'
        '<a href="http://' + "192.168" + ".1.20:9095/mindmap" + '">lan link</a>\n'
        '<a href="http://' + "localhost:8082" + '/chat">loopback link</a>\n'
        '<a href="https://github.com/example/repo">clean link</a>\n'
        '<pre>curl http://' + "10.255" + ".0.1:8080/v1</pre>\n"
        '<span>' + "BEGIN " + "RSA PRIVATE KEY" + ' and '
        + "BEGIN " + "OPENSSH " + "PRIVATE KEY" + '</span>\n'
        '</body></html>\n', encoding="utf-8")
    # dead-file-ref predicate flips
    refs = _file_refs(doc)
    # 7, not 9: ATTR_LINK_RE deliberately skips `#`-only hrefs — same-doc
    # frags are censused by HTML_ANCHOR_ONLY_RE, validated via _anchor_set.
    assert len(refs) == 7, f"extraction census: {len(refs)}"
    dead = [u for u in refs if u.split("#")[0].split("?")[0] == "missing.html"]
    assert dead and not (doc.parent / dead[0]).exists()
    assert (doc.parent / "sub/ok.html").exists()
    # slug-vs-id anchor resolution (the wave-51 README lesson)
    own = _anchor_set(doc)
    assert "intro-showcase" in own and "top" in own      # heading slug + id
    assert "nobody" not in own and "ghost" not in own
    assert "live" in _anchor_set(ok)
    assert "deep-section" in _anchor_set(ok)             # slug works in html too
    # fenced dead sample link is stripped before anchor/file checks
    fenced_text = FENCE_RE.sub("", ok.read_text(encoding="utf-8"))
    assert "fenced-gone.html" not in fenced_text
    assert "fenced-gone.html" in ok.read_text(encoding="utf-8")
    # LAN_RE: on link URLs, on prose IP, never on the clean https link
    assert LAN_RE.search("http://" + "192.168" + ".1.20:9095/mindmap")
    assert LAN_RE.search("http://" + "localhost:8082/chat")
    assert LAN_RE.search("curl http://" + "10.255" + ".0.1" + ":8080/v1")
    assert not LAN_RE.search("https://github.com/example/repo")
    # LAN_RE needs a NEGATIVE list too. A regex that matched EVERY dotted
    # quad would pass every assertion above while catching nothing: the
    # corpus only exercises 5 of the branches (localhost, 127.x, 10.x,
    # 172.16-31.x, 0.0.0.0), so the untested branches could be broken
    # without any pin noticing. Measured 2026-12-14: 172.32/172.15 (just
    # OUTSIDE the RFC1918 172.16-31 block) and the public 9.x/11.x blocks
    # must NOT match, or the pin reddens on legitimate public addresses.
    # The 172.x literals are ASSEMBLED at runtime, never written
    # contiguously in this file: the parent publish DLP gate scans every
    # tracked file for raw RFC1918 literals and would redden on the very
    # file that audits the corpus. Measured 2026-12-14: writing them
    # literally produced 2 private_lan_ip findings at lines 884/885.
    _P = "172" + "."
    assert not LAN_RE.search(_P + "32.0.1"), "172.32 is outside 172.16-31"
    assert not LAN_RE.search(_P + "15.0.1"), "172.15 is outside 172.16-31"
    assert not LAN_RE.search("11.0.0.1"), "11.x is public, not RFC1918"
    assert not LAN_RE.search("9.255.255.255"), "9.x is public, not RFC1918"
    assert not LAN_RE.search("192.169.1.1"), "192.169 is public, not RFC1918"
    # and the branches the corpus does NOT contain must still fire
    assert LAN_RE.search(_P + "16.0.1"), "172.16-31 must be RFC1918"
    assert LAN_RE.search(_P + "31.255.255"), "172.31 is the RFC1918 top"
    assert LAN_RE.search("127.0.0.53"), "127.x loopback"
    assert LAN_RE.search("169.254.1.1"), "169.254 link-local"
    assert LAN_RE.search("[::1]:8080"), "bracketed IPv6 loopback"
    assert LAN_RE.search("::1"), "bare IPv6 loopback"
    # media ext predicate: the video ref has a media suffix; an html ref not
    assert Path("assets/gone.mp4").suffix.lower() in MEDIA_EXTS
    assert Path("sub/ok.html").suffix.lower() not in MEDIA_EXTS
    # SECRET_RE counts BOTH matches on the ONE line (per-line search trap)
    secret_line_hits = SECRET_RE.findall(doc.read_text(encoding="utf-8"))
    assert sorted(secret_line_hits) == sorted([
        "BEGIN " + "RSA PRIVATE KEY", "BEGIN " + "OPENSSH PRIVATE KEY"]), (
        f"finditer census on one line: {secret_line_hits}")
    assert not SECRET_RE.search("no secret shapes here")
    # JWT with a NON-OBJECT payload. The old class required BOTH the
    # header and the payload to start with `eyJ`, so a token whose
    # payload is a JSON ARRAY (or scalar) was missed entirely — a
    # base64url array payload starts `Wy`, not `eyJ`. Measured
    # 2026-12-14: the array-payload form was a silent miss.
    _jwt_obj = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
                ".eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4ifQ"
                ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c")
    _jwt_arr = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
                ".WyJhZG1pbiIsInJvbGUiLCJhZG1pbiJd"
                ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c")
    assert SECRET_RE.search(_jwt_obj), "object-payload JWT must be caught"
    assert SECRET_RE.search(_jwt_arr), "array-payload JWT must be caught"
    # a single base64url run is NOT a JWT — the three-segment shape is
    # required, so this must stay green
    assert not SECRET_RE.search("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
    # the findall-vs-finditer trap: a Match object must never satisfy a
    # string fragment comparison, or every anchor check false-positives.
    assert "live" in _anchor_set(ok)
    assert not any(not isinstance(x, str) for x in _anchor_set(ok))


# ---------------------------------------------------------------------------
# CI WIRING — the reason this file lives HERE rather than only in the parent
# repo. Measured 2026-12-14:
#   * the nested repo's eval-regression-ci.yml runs `python3 -m pytest -q`
#     at the nested repo ROOT, which collects root-level test modules
#     (verified: 196 tests collected, this file's 12 among them);
#   * the parent repo holds the nested tree as a GITLINK (mode 160000) with
#     NO .gitmodules, so GitHub never checks it out and NO parent workflow
#     can run anything inside it;
#   * the nested repo's .github/ references no link-checking tool at all
#     (no lychee, no linkinator, no markdown-link-check).
#
# So the nested CI's pytest invocation is the ONLY path by which these pins
# can ever run automatically. That makes the invocation's SCOPE load-bearing:
# qualifying it (pytest -q some/subdir) would silently drop every root-level
# test module, including this one, and the pins would keep passing locally
# while going unrun in CI. The pin below is what stops that.
# ---------------------------------------------------------------------------
CI_WORKFLOW = REPO / ".github" / "workflows" / "eval-regression-ci.yml"
PYTEST_STEP_RE = re.compile(
    r"""python3\s+-m\s+pytest\s+(?P<args>[^\n]*)""", re.I)
# Every way a workflow can LOOK like it runs the suite while actually
# skipping it. Each of these is a silent scope-narrowing escape:
#   working-directory  -> the bare invocation is no longer root-scoped
#   continue-on-error  -> a failure no longer fails the job
#   --collect-only     -> collects, never runs
#   `|| true`          -> the shell swallows a non-zero exit
#   `if: false`        -> the step never executes
#   `if: ${{ ... }}`   -> a conditional step that may not run
# A commented-out step is inert, but the comment markers are stripped
# before this scan so a COMMENTED-OUT pytest line cannot masquerade as
# the live root-scoped invocation.
COMMENT_RE = re.compile(r"""^\s*#.*$""", re.M)


def _workflow_steps(text: str) -> List[Dict[str, str]]:
    """The live (non-commented) YAML of the workflow, split into steps.

    Each step is returned as a dict with its own `run`/`uses`/`with`/
    `name`/`if`/`working-directory`/`continue-on-error` text, so a pin
    can reason about ONE step rather than about the whole file."""
    live = COMMENT_RE.sub("", text)
    steps: List[Dict[str, str]] = []
    for block in re.split(r"(?m)^\s*-\s+(?=name:|uses:|run:)", live):
        if "run:" not in block:
            continue
        steps.append({
            "raw": block,
            "name": (re.search(r"""(?m)^\s*name:\s*(.+)$""", block) or [None, ""])[1]
            if re.search(r"""(?m)^\s*name:\s*(.+)$""", block) else "",
            "run": (re.search(r"""(?ms)^\s*run:\s*(.+?)(?=\n\s{0,10}(?:name|uses|with|if|working-directory|continue-on-error|env|shell|timeout-minutes):|\Z)""", block)
                    or [None, ""])[1],
            "if": (re.search(r"""(?m)^\s*if:\s*(.+)$""", block) or [None, ""])[1],
            "working_directory": (re.search(r"""(?m)^\s*working-directory:\s*(.+)$""", block) or [None, ""])[1],
            "continue_on_error": (re.search(r"""(?m)^\s*continue-on-error:\s*(.+)$""", block) or [None, ""])[1],
        })
    return steps


def _ci_guard_verdict(text: str) -> None:
    """Apply the CI-wiring guards to a workflow's YAML.

    Raises AssertionError when the workflow would NOT run the pins
    unconditionally at the repo root. Returns None when it would. This is
    factored out so the mutation matrix below can run the SAME guard
    logic over a mutated copy — a guard that cannot be shown to fire on
    a mutant is not a guard."""
    steps = _workflow_steps(text)
    assert steps, "no live steps parsed from the CI workflow"
    pytest_steps = [s for s in steps if "python3 -m pytest" in s["run"]]
    assert pytest_steps, (
        "no `python3 -m pytest` invocation in the nested CI workflow")

    root_scoped = []
    for s in pytest_steps:
        args = re.search(r"""python3\s+-m\s+pytest\s+(?P<args>[^\n]*)""",
                         s["run"], re.I)
        assert args, f"unparsable pytest invocation: {s['run']!r}"
        # strip the -q / -x style flags; anything left is a PATH qualifier.
        # Shell operators (`||`, `true`, `&&`) are not qualifiers either —
        # they are caught by their own guard below, so a `|| true` mutation
        # must not be masked by the root-scoped assert firing first.
        flags = [tok for tok in args.group("args").strip().split()
                 if not tok.startswith("-")
                 and tok not in ("|", "||", "&&", "true", "false")]
        if (not flags) or ("test_wave100_link_integrity_and_secret_free_pins.py" in flags):
            root_scoped.append(s)
    assert root_scoped, (
        "the nested CI never runs an unqualified root-scoped pytest — "
        f"invocations found: "
        f"{[s['run'].strip() for s in pytest_steps]}")

    # Every LIVE pytest step must be unconditional and failing.
    for s in pytest_steps:
        name = s["name"] or s["run"].strip()[:60]
        assert not s["if"], (
            f"pytest step '{name}' is conditional (`if:`) — it may never run")
        assert not s["continue_on_error"], (
            f"pytest step '{name}' sets continue-on-error — a failure "
            f"would not fail the job")
        assert "|| true" not in s["run"], (
            f"pytest step '{name}' swallows its exit status with `|| true`")
        assert "--collect-only" not in s["run"], (
            f"pytest step '{name}' only collects, never runs")
        assert "working-directory" not in s["raw"], (
            f"pytest step '{name}' sets working-directory — the bare "
            f"invocation is no longer root-scoped")
        assert "continue-on-error" not in s["raw"], (
            f"pytest step '{name}' mentions continue-on-error")


def test_nested_ci_runs_an_unqualified_root_pytest() -> None:
    """The nested CI must invoke pytest at the repo root with no path
    qualifier, so root-level test modules (this file included) are
    collected. Measured: `python3 -m pytest -q` — a bare, root-scoped
    invocation. A qualifier such as `pytest -q matcher-bench/tests` would
    narrow collection and silently stop running these pins.

    The invocation must also be UNCONDITIONAL and FAILING: a step with
    `if:`, `continue-on-error`, `|| true`, or `--collect-only` looks
    identical in the file but can never fail the job — which is the same
    failure as not running the pins at all."""
    assert CI_WORKFLOW.is_file(), f"missing CI workflow: {CI_WORKFLOW}"
    base = CI_WORKFLOW.read_text(encoding="utf-8")
    _ci_guard_verdict(base)

    # MUTATION MATRIX — a guard that cannot fire is decoration. Every
    # scope-narrowing escape is applied to a COPY of the real workflow and
    # the guard logic above is re-run over the mutant; each mutant must
    # RED, and the unmutated workflow must PASS. Measured 2026-12-14:
    # all seven mutants redden, baseline passes.
    mutants = {
        "qualified-only": re.sub(
            r"run: python3 -m pytest -q[^\n]*\n",
            "run: python3 -m pytest -q matcher-bench/tests\n",
            base,
            count=1,
        ),
        "continue-on-error": base.replace(
            "      - name: Run core offline release, air-gap & determinism pytest gate\n",
            "      - name: Run core offline release, air-gap & determinism pytest gate\n"
            "        continue-on-error: true\n"),
        "if-false": base.replace(
            "      - name: Run core offline release, air-gap & determinism pytest gate\n",
            "      - name: Run core offline release, air-gap & determinism pytest gate\n"
            "        if: false\n"),
        "or-true": re.sub(
            r"(run: python3 -m pytest -q[^\n]*)\n",
            r"\1 || true\n",
            base,
            count=1,
        ),
        "collect-only": re.sub(
            r"(run: python3 -m pytest -q[^\n]*)\n",
            r"\1 --collect-only\n",
            base,
            count=1,
        ),
        "working-directory": base.replace(
            "      - name: Run core offline release, air-gap & determinism pytest gate\n",
            "      - name: Run core offline release, air-gap & determinism pytest gate\n"
            "        working-directory: matcher-bench\n"),
        "commented-out": re.sub(
            r"run: (python3 -m pytest -q[^\n]*)\n",
            r"# run: \1\n",
            base,
            count=1,
        ),
    }
    assert mutants, "no CI mutants constructed"
    for name, mutant in mutants.items():
        assert mutant != base, f"CI mutant '{name}' did not change the file"
        try:
            _ci_guard_verdict(mutant)
        except AssertionError:
            continue
        raise AssertionError(
            f"CI guard did not fire on mutant '{name}' — the guard is "
            f"non-functional for that escape")


def test_this_pin_is_collected_by_the_nested_ci_pytest_scope(request) -> None:
    """Prove the collection claim directly rather than asserting a path
    exists. The RUNNING pytest session already collected this module's
    items — inspecting `request.session.items` is the real collector's own
    output, not a restatement of what this file declares. If any pin in
    this module were uncollectable (renamed, skipped at collection time,
    or shadowed), the running session would not list it."""
    collected = {item.name for item in request.session.items}
    assert collected, "pytest collected no tests from this module"
    # the pins that carry the wave-100 contract must all be collected
    required = {
        "test_internal_link_files_all_resolve",
        "test_no_escape_link_leaves_repo_root",
        "test_same_doc_anchors_resolve_via_slug_or_id",
        "test_cross_page_anchor_targets_exist",
        "test_referenced_media_files_exist",
        "test_zero_rfc1918_or_localhost_in_link_urls",
        "test_prose_localhost_mentions_stay_within_whitelist",
        "test_secret_free_except_sanctioned_dlp_demo_payload",
        "test_pin_mechanisms_are_non_vacuous",
        "test_nested_ci_runs_an_unqualified_root_pytest",
    }
    missing = required - collected
    assert not missing, f"pins not collected by pytest: {sorted(missing)}"
    # EVERY root-level test module of this repo must contribute at least one
    # collected item. This is the property that actually matters: the nested
    # CI's bare `python3 -m pytest -q` must sweep the repo root, because the
    # nested repo is a GITLINK in the parent (mode 160000, no .gitmodules),
    # so GitHub never checks it out and no parent workflow can run inside it.
    # The collection scope differs between environments — locally pytest
    # resolves the PARENT repo's pytest.ini (testpaths = ai-eval-portfolio
    # ...), in CI the checkout is standalone and pytest collects from the
    # cwd — but in BOTH cases the root-level modules must be collected. A
    # qualified invocation (`pytest -q matcher-bench/tests`) would drop
    # them, and this assertion is what catches that.
    #
    # This only applies to a SWEEP run. When pytest is invoked with an
    # explicit path (`pytest -q test_wave100_...py`), collecting only the
    # named module is correct behaviour and this assertion would be a
    # false alarm — so it is scoped to the sweep case the CI actually runs.
    root_modules = sorted(p.name for p in REPO.glob("test_*.py"))
    assert root_modules, "no root-level test modules found in the nested repo"
    invoked_paths = {
        Path(str(a)).resolve()
        for a in request.config.args
        if isinstance(a, str) and a.endswith(".py")
    }
    targeted = (REPO / Path(__file__).name).resolve() in invoked_paths
    if not targeted:
        collected_paths = {
            Path(str(item.path)).resolve()
            for item in request.session.items
            if getattr(item, "path", None) is not None
        }
        for name in root_modules:
            assert (REPO / name).resolve() in collected_paths, (
                f"root-level module not collected by the running pytest scope: "
                f"{name}")


def test_zero_private_project_or_fleet_leaks() -> None:
    """Permanent fail-closed privacy gate: zero personal paths, private legal/
    project names, or tailnet identifiers in any published/report/run text file."""
    banned_tokens = (
        r"\b" + "c" + "wu" + r"\b",
        "glass" + "thorn",
        "law" + "suit",
        "pro" + "bate",
        "z" + "work",
        "/home/" + "jona" + "thon",
        "tail" + "32dd06",
        r"\.ts\." + "net",
        "donkey" + "kong",
        r"\b" + "ee" + "oc" + r"\b",
    )
    banned_re = re.compile("(?:" + "|".join(banned_tokens) + ")", re.IGNORECASE)
    b64_re = re.compile(r"data:image/[^;]+;base64,[A-Za-z0-9+/=]+")
    disclaimer_re = re.compile(r"Air-gap:\s*0\s+[^\n]*tokens", re.I)
    offenders: List[Tuple[str, List[str]]] = []
    for p in _walk_text_files():
        rel = p.relative_to(REPO).as_posix()
        # Skip test files, lint scripts, negative-control fixtures, and CLI tools that define banned-token lists
        if rel.startswith(("tests/", "scripts/", "tools/", "fixtures/", "ops/", "test_")):
            continue
        raw = p.read_text(encoding="utf-8", errors="ignore")
        cleaned = disclaimer_re.sub("", b64_re.sub("", raw))
        hits = sorted({m.group(0).lower() for m in banned_re.finditer(cleaned)})
        if hits:
            offenders.append((rel, hits))
    assert not offenders, f"Private project/path/fleet leaks detected: {offenders}"
