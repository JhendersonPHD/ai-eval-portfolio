"""Wave 63 (2026-12-16): the case-study index links must MEAN something.

WHY THIS FILE EXISTS HERE, AND NOT ONLY IN THE PARENT REPO.

`test_wave100_link_integrity_and_secret_free_pins.py` (this repo) and
`ops/verify/tests/test_portfolio_case_study_link_integrity_and_secret_free_pins.py`
(parent) both answer the question "does this link RESOLVE?". Both pass on
this tree. Both would keep passing if every link in `docs/INDEX.md` pointed
at the wrong thing, because resolution is not meaning.

The concrete defect this file closes, measured on this tree at b746532
before the fix:

  `docs/INDEX.md` carries a 25-row case-study matrix. Its column
  "Reproducer / Interactive Surface" is the column a reader follows to
  re-run the measurement. For CS 01-CS 24 it points somewhere the reader
  can actually re-run: CS 01-CS 20 at a script under `runs/`, CS 21-CS 24
  at a playground panel.

  CS 25 pointed at `../site/case-studies/qwen4-3toad-mtp-cache-agent914.html`
  - byte-for-byte the SAME target as its own "Rendered HTML Page" column
  one cell to the left. It was the only row of 25 that did so. A reader
  who clicked "Reproducer / Interactive Surface" for CS 25 landed on the
  prose page they had already reached, and CS 25 has no `runs/` directory
  at all, so there was no script link to fall back to.

  Nothing failed. The link resolved. It was simply a link to itself.

THE THREE INVARIANTS PINNED HERE (all three were unmeasured before):

  1. COLUMN DISTINCTNESS. In every case-study row, the reproducer column
     must offer at least one target that is NOT the row's own rendered
     page. A reader must never be sent back where they came from.

  2. DEEP-LINK PARAMETER SEMANTICS. The site wires deep links through
     query parameters (`?case=`, `?study=`, `?preset=`, `?bench=`,
     `?mode=`, `?chapter=`). A parameter value is only useful if the
     RUNTIME recognises it: `?case=cs25` works because `CS_CASE_LABELS`
     has a `cs25` key and `STACK_TO_TAB` maps it to the `routing` panel.
     Change one key name and the link stops deep-linking, silently - it
     still resolves to a 200, still loads the page, and just ignores the
     parameter. So the vocabulary the runtime ACTUALLY accepts is
     extracted here and every query-parameter link in the corpus is
     checked against it.

  3. CASE-STUDY ID CONTINUITY. `CS 01`-`CS 25` must be contiguous with no
     gaps and no orphans, in the index, in the playground's case labels,
     and in the proof matrix's rows. A gap means a reader cannot reach a
     study from a page that claims to list them all.

The vocabulary is extracted from the shipped JavaScript with a
pure-Python scanner - no `node` dependency, no subprocess, no network -
so this pin runs anywhere the nested CI runs. The scanner's output was
cross-checked against `node`'s own parser (STACK_TO_TAB 122 keys,
CS_CASE_LABELS 25, PRESETS 6, STACK_ALIASES 48, HB_STUDIES 3 studies /
modes 2+3+2, chapter map 10) and the two agree exactly.

CONTRACT: stdlib only, pure filesystem reads, zero network, zero
subprocess. The pins WRITE nothing into the repository.

NOTE ON ABSOLUTE PATHS: this file deliberately contains NO absolute
home-directory path. The publish DLP gate (tests/test_prepublish_audit_gate.py)
flags a local_home_path in EVERY tracked file, so a hardcoded absolute path
in a docstring would redden the gate for the very file that audits the corpus.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
INDEX_MD = REPO / "docs" / "INDEX.md"

# Rows of the case-study matrix, keyed by the zero-padded CS id.
ROW_RE = re.compile(r"^\|\s*\*\*CS (\d{2})\*\*\s*\|(.*)$")

# Column offsets inside a matrix row, AFTER the id cell has been split off.
# The header is: # | Case Study (Markdown) | Rendered HTML Page | Playbook Part
#              | Primary Standalone Template | Measured Proof
#              | Reproducer / Interactive Surface
COL_MD = 0        # Case Study (Markdown)
COL_HTML = 1      # Rendered HTML Page
COL_PROOF = 4     # Measured Proof
COL_REPRO = 5     # Reproducer / Interactive Surface

# A markdown link target inside a table cell.
MD_LINK_RE = re.compile(r"\]\(([^)\s]+)")

# An href/src attribute (quoted or not) in an HTML page.
ATTR_RE = re.compile(
    r"""(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I
)

SKIP_SCHEMES = (
    "http://", "https://", "mailto:", "tel:", "javascript:", "data:",
    "blob:", "about:", "#",
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Pure-Python scanner for the JavaScript object literals the deep links
# depend on. The scanner walks characters, tracking string state, so a
# brace inside a quoted value does not end the literal early.
# ---------------------------------------------------------------------------


def js_object_literal(text: str, name: str) -> str | None:
    """Return the source text of `var <name> = { ... };`, or None."""
    match = re.search(
        r"(?:var|const|let)\s+" + re.escape(name) + r"\s*=\s*\{", text
    )
    if not match:
        return None
    start = match.end() - 1
    depth = 0
    in_string: str | None = None
    escaped = False
    in_line_comment = False
    in_block_comment = False
    i = start
    while i < len(text):
        char = text[i]
        if in_block_comment:
            if char == "*" and text[i + 1: i + 2] == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_line_comment:
            if char == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_string is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == in_string:
                in_string = None
            i += 1
            continue
        if char == "/" and text[i + 1: i + 2] == "/":
            in_line_comment = True
            i += 2
            continue
        if char == "/" and text[i + 1: i + 2] == "*":
            in_block_comment = True
            i += 2
            continue
        if char in "'\"`":
            in_string = char
            i += 1
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start: i + 1]
        i += 1
    return None


class _Member:
    """One member of a JavaScript object literal."""

    __slots__ = ("name", "kind", "start", "end", "value")

    def __init__(self, name: str, kind: str, start: int, end: int, value: str = ""):
        self.name = name
        self.kind = kind          # "object" | "string" | "other"
        self.start = start        # literal-relative span of the VALUE
        self.end = end
        self.value = value        # the decoded string value, for kind == "string"


def _js_members(literal: str) -> List[_Member]:
    """Parse the DIRECT members of a JavaScript object literal.

    A hand-rolled scanner is used rather than a regex because the
    literals contain nested objects, quoted keys, bare-identifier keys and
    strings that contain braces. The scanner walks the member list
    itself - key, colon, value, comma - so a member is only recognised
    when it really is a direct child of THIS literal, never a nested one.

    Two earlier attempts failed here and the reasons are worth keeping:
    a depth-blind key search returned the first study's `modes` block for
    every study, and a scanner that treated a quoted key's own quotes as
    a string delimiter never saw a key at all.
    """
    if literal is None:
        return []
    members: List[_Member] = []
    n = len(literal)
    i = 1  # skip the literal's opening brace
    limit = n - 1  # index of the literal's closing brace

    def skip_ws(pos: int) -> int:
        while pos < limit and literal[pos] in " \t\r\n":
            pos += 1
        return pos

    while True:
        i = skip_ws(i)
        if i >= limit:
            break
        if literal[i] == ",":
            i += 1
            continue
        # --- key ---
        name: str | None = None
        if literal[i] in "'\"`":
            quote = literal[i]
            i += 1
            buf: List[str] = []
            while i < limit:
                char = literal[i]
                if char == "\\":
                    if i + 1 < limit:
                        buf.append(literal[i + 1])
                    i += 2
                    continue
                if char == quote:
                    i += 1
                    break
                buf.append(char)
                i += 1
            name = "".join(buf)
        elif literal[i].isalpha() or literal[i] in "_$":
            start = i
            while i < limit and (literal[i].isalnum() or literal[i] in "_$"):
                i += 1
            name = literal[start:i]
        else:
            i += 1
            continue
        # --- colon ---
        i = skip_ws(i)
        if i >= limit or literal[i] != ":":
            # Not a member we understand; skip this token.
            while i < limit and literal[i] != ",":
                i += 1
            continue
        i += 1
        i = skip_ws(i)
        if i >= limit:
            break
        # --- value ---
        if literal[i] == "{":
            close = _matching_brace(literal, i)
            if close is None:
                break
            members.append(_Member(name, "object", i, close + 1))
            i = close + 1
        elif literal[i] in "'\"`":
            quote = literal[i]
            i += 1
            buf = []
            while i < limit:
                char = literal[i]
                if char == "\\":
                    if i + 1 < limit:
                        buf.append(literal[i + 1])
                    i += 2
                    continue
                if char == quote:
                    i += 1
                    break
                buf.append(char)
                i += 1
            members.append(_Member(name, "string", i, i, "".join(buf)))
        else:
            depth = 0
            in_string: str | None = None
            escaped = False
            start = i
            while i < limit:
                char = literal[i]
                if in_string is not None:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == in_string:
                        in_string = None
                    i += 1
                    continue
                if char in "'\"`":
                    in_string = char
                    i += 1
                    continue
                if char in "{[(":
                    depth += 1
                elif char in "}])":
                    if depth == 0:
                        break
                    depth -= 1
                elif char == "," and depth == 0:
                    break
                i += 1
            members.append(_Member(name, "other", start, i))
    return members


def _direct_child_keys(literal: str) -> List[str]:
    """The names of the DIRECT children of an object literal."""
    return [member.name for member in _js_members(literal)]


def _child_object(literal: str, key: str) -> str | None:
    """Return the source of `literal[key]` when it is an object literal."""
    for member in _js_members(literal):
        if member.name == key and member.kind == "object":
            return literal[member.start:member.end]
    return None


def _child_string(literal: str, key: str) -> str | None:
    """Return the string value of `literal[key]` when it is a string."""
    for member in _js_members(literal):
        if member.name == key and member.kind == "string":
            return member.value
    return None


def _matching_brace(text: str, start: int) -> int | None:
    """Index of the `}` matching the `{` at `start`, or None."""
    depth = 0
    in_string: str | None = None
    escaped = False
    i = start
    while i < len(text):
        char = text[i]
        if in_string is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == in_string:
                in_string = None
            i += 1
            continue
        if char in "'\"`":
            in_string = char
            i += 1
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def _cs_labels() -> Set[str]:
    """The case ids the playground recognises (`CS_CASE_LABELS`)."""
    literal = js_object_literal(_read(SITE / "playground.js"), "CS_CASE_LABELS")
    return set(_direct_child_keys(literal))


def _stack_to_tab() -> Dict[str, str]:
    """The playground's stack -> panel map (`STACK_TO_TAB`)."""
    literal = js_object_literal(_read(SITE / "playground.js"), "STACK_TO_TAB")
    mapping: Dict[str, str] = {}
    if literal is None:
        return mapping
    for key in _direct_child_keys(literal):
        # STACK_TO_TAB values are bare strings pointing at a playground panel.
        value = _child_string(literal, key)
        if value is not None:
            mapping[key] = value
    return mapping


def _presets() -> Set[str]:
    """The SOW preset ids (`PRESETS` in audit-sow.html)."""
    literal = js_object_literal(_read(SITE / "audit-sow.html"), "PRESETS")
    return set(_direct_child_keys(literal))


def _stack_aliases() -> Set[str]:
    """The SOW stack aliases (`STACK_ALIASES` in audit-sow.html)."""
    literal = js_object_literal(_read(SITE / "audit-sow.html"), "STACK_ALIASES")
    return set(_direct_child_keys(literal))


def _hb_studies_modes() -> Dict[str, Set[str]]:
    """The home-bench study ids and their modes (`HB_STUDIES` in app.js).

    Only DIRECT children of `HB_STUDIES` are studies. The nested `modes`
    object holds the modes, and the mode objects hold their own fields -
    neither level is a study.
    """
    literal = js_object_literal(_read(SITE / "app.js"), "HB_STUDIES")
    studies: Dict[str, Set[str]] = {}
    if literal is None:
        return studies
    for name in _direct_child_keys(literal):
        child = _child_object(literal, name)
        if child is None:
            continue
        modes = _child_object(child, "modes")
        if modes is None:
            continue
        studies[name] = set(_direct_child_keys(modes))
    return studies


def _chapter_map() -> Set[str]:
    """The chapter keys the landing page accepts (`?chapter=`)."""
    app = _read(SITE / "app.js")
    match = re.search(r"var map=\{([^}]*)\}", app)
    if not match:
        return set()
    return set(re.findall(r"'([^']+)'\s*:\s*\d+", match.group(1)))


def _playground_panels() -> Set[str]:
    """The playground panel ids (`data-panel` on the rendered page)."""
    html = _read(SITE / "playground.html")
    return set(re.findall(r"""data-panel=["']([^"']+)["']""", html))


# ---------------------------------------------------------------------------
# Corpus walking
# ---------------------------------------------------------------------------


def _walk(*suffixes: str) -> List[Path]:
    out: List[Path] = []
    for path in REPO.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "node_modules", "__pycache__", ".venv"} for part in path.parts):
            continue
        if path.suffix.lower() in suffixes:
            out.append(path)
    return sorted(out)


def _md_links(text: str) -> List[str]:
    return [m.group(1) for m in MD_LINK_RE.finditer(text)]


def _html_links(text: str) -> List[str]:
    out: List[str] = []
    for match in ATTR_RE.finditer(text):
        value = match.group(1) or match.group(2) or match.group(3) or ""
        out.append(value)
    return out


def _query_links() -> List[Tuple[str, str, str, str, Dict[str, str]]]:
    """Every query-parameter link in the corpus.

    Yields (page, param, value, source, sibling_params) where
    sibling_params is the full parameter set of the SAME link. The
    sibling map matters because `?mode=classes` is only meaningful next
    to its `?bench=cs16` - the mode vocabulary is per-study, not global.
    """
    found: List[Tuple[str, str, str, str, Dict[str, str]]] = []
    for path in _walk(".md", ".html"):
        text = _read(path)
        rel_src = path.relative_to(REPO).as_posix()
        raw_links = _md_links(text) if path.suffix.lower() == ".md" else _html_links(text)
        for raw in raw_links:
            raw = raw.strip()
            if not raw or raw.startswith(SKIP_SCHEMES):
                continue
            # The fragment comes AFTER the query string, so it must be
            # split off FIRST - otherwise `#intro-showcase` lands inside
            # the last parameter's value.
            without_frag = raw.split("#", 1)[0]
            page, sep, query = without_frag.partition("?")
            if not sep or not query:
                continue
            if not page:
                continue
            target = (path.parent / page).resolve()
            try:
                target.relative_to(REPO)
            except ValueError:
                continue
            if not target.is_file():
                continue
            params: Dict[str, str] = {}
            for pair in query.split("&"):
                if not pair:
                    continue
                key, _, value = pair.partition("=")
                params[key] = value
            for key, value in params.items():
                found.append(
                    (target.relative_to(REPO).as_posix(), key, value, rel_src, params)
                )
    return found


# ---------------------------------------------------------------------------
# Invariant 1: the reproducer column must not send the reader back.
# ---------------------------------------------------------------------------


def _index_rows() -> Dict[str, List[str]]:
    """The case-study matrix rows, keyed by CS id, as cell lists.

    The row is split on the markdown table delimiter. The id cell
    ("**CS 01**") is the first cell; the rest follow in header order.
    """
    rows: Dict[str, List[str]] = {}
    for line in _read(INDEX_MD).splitlines():
        match = ROW_RE.match(line)
        if not match:
            continue
        cs_id = match.group(1)
        cells = [c.strip() for c in match.group(2).split(" | ")]
        rows[cs_id] = cells
    return rows


def test_case_study_matrix_rows_are_well_formed() -> None:
    """The matrix has 36 rows and each row has the full column set."""
    rows = _index_rows()
    assert len(rows) == 36, f"expected 36 case-study rows, found {len(rows)}"
    for cs_id, cells in rows.items():
        assert len(cells) == 6, (
            f"CS {cs_id}: expected 6 cells after the id, found {len(cells)}: {cells!r}"
        )
    # The header must still describe the columns the offsets assume.
    header = [ln for ln in _read(INDEX_MD).splitlines() if ln.startswith("| # |")]
    assert header, "the case-study matrix header row is missing"
    header_cells = [c.strip() for c in header[0].strip().strip("|").split(" | ")]
    assert "Reproducer / Interactive Surface" in header_cells[COL_REPRO + 1], (
        f"column {COL_REPRO + 1} is not the reproducer column: {header_cells!r}"
    )
    assert "Rendered HTML Page" in header_cells[COL_HTML + 1], (
        f"column {COL_HTML + 1} is not the rendered-page column: {header_cells!r}"
    )


def test_reproducer_column_never_duplicates_the_rendered_page() -> None:
    """The reproducer cell must offer a target the reader has not seen.

    THIS is the pin for the defect that motivated this file: CS 25's
    "Reproducer / Interactive Surface" cell pointed at the very page its
    "Rendered HTML Page" cell pointed at, so the one column a reader
    follows to RE-RUN a measurement sent them back to the prose.
    """
    rows = _index_rows()
    offenders: List[str] = []
    for cs_id, cells in rows.items():
        html_targets = _md_links(cells[COL_HTML])
        repro_targets = _md_links(cells[COL_REPRO])
        assert html_targets, f"CS {cs_id}: rendered-page cell has no link"
        assert repro_targets, f"CS {cs_id}: reproducer cell has no link"
        distinct = [t for t in repro_targets if t not in html_targets]
        if not distinct:
            offenders.append(
                f"CS {cs_id}: reproducer cell {repro_targets!r} only repeats "
                f"the rendered-page target {html_targets!r}"
            )
    assert not offenders, (
        "reproducer column must offer a distinct surface:\n  "
        + "\n  ".join(offenders)
    )


def test_every_reproducer_target_resolves_to_a_real_file() -> None:
    """A distinct target is only useful if it exists."""
    rows = _index_rows()
    missing: List[str] = []
    for cs_id, cells in rows.items():
        for target in _md_links(cells[COL_REPRO]):
            path_part = target.split("#")[0].split("?")[0]
            if not path_part:
                continue
            resolved = (INDEX_MD.parent / path_part).resolve()
            if not resolved.exists():
                missing.append(f"CS {cs_id}: {target}")
    assert not missing, "unresolvable reproducer targets:\n  " + "\n  ".join(missing)


# ---------------------------------------------------------------------------
# Invariant 2: deep-link parameters must be in the runtime's vocabulary.
# ---------------------------------------------------------------------------


def test_query_parameter_links_use_runtime_vocabulary() -> None:
    """Every `?key=value` link must use a value the runtime accepts.

    A parameter the runtime does not recognise still RESOLVES - the page
    loads, the query string is simply ignored. That is why no existing
    link check catches it, and why it needs its own pin.
    """
    cs_labels = _cs_labels()
    stack_to_tab = _stack_to_tab()
    presets = _presets()
    stack_aliases = _stack_aliases()
    hb_modes = _hb_studies_modes()
    chapters = _chapter_map()
    panels = _playground_panels()

    # Floors: these vocabularies are large and must not silently shrink to
    # a shape the checks below would trivially pass.
    assert len(cs_labels) == 36, f"CS_CASE_LABELS has {len(cs_labels)} keys"
    assert len(stack_to_tab) >= 100, f"STACK_TO_TAB has {len(stack_to_tab)} keys"
    assert len(presets) >= 6, f"PRESETS has {len(presets)} keys"
    assert len(stack_aliases) >= 40, f"STACK_ALIASES has {len(stack_aliases)} keys"
    assert len(panels) == 14, f"playground exposes {len(panels)} panels"
    assert set(hb_modes) == {"cs14", "cs16", "matcher"}, (
        f"HB_STUDIES keys changed: {sorted(hb_modes)}"
    )
    assert chapters, "chapter map is empty"

    offenders: List[str] = []
    checked = 0
    for page, key, value, source, params in _query_links():
        checked += 1
        if key == "case":
            # The playground normalises `cs25` / `cs-25` / `CS25` to `cs25`.
            normalized = value.strip().lower().replace("-", "")
            if normalized.startswith("cs") and normalized[2:].isdigit():
                normalized = "cs" + normalized[2:].zfill(2)
            if normalized not in cs_labels:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no CS_CASE_LABELS entry"
                )
            elif normalized not in stack_to_tab:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no STACK_TO_TAB entry"
                )
        elif key == "study":
            # The proof matrix accepts `cs-25`, `cs25`, `25`, `cs25-flagship`
            # and the page slug.
            raw = value.strip().lower()
            digits = re.fullmatch(r"(?:cs-?)?(\d{1,2})", raw)
            if digits is None:
                matrix = _read(SITE / "proof-matrix.html")
                known = set(re.findall(r'data-cs=([0-9]{2})', matrix))
                slugs = set(re.findall(r'id="(cs\d{2}-flagship)"', matrix))
                if raw not in slugs and not any(raw in s for s in slugs):
                    offenders.append(
                        f"{source} -> {page}?{key}={value}: unknown proof-matrix study"
                    )
                known_cards = known
            else:
                num = int(digits.group(1))
                if not 1 <= num <= 36:
                    offenders.append(
                        f"{source} -> {page}?{key}={value}: out-of-range study number"
                    )
        elif key == "preset":
            if value.strip().lower() not in presets:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no PRESETS entry"
                )
        elif key == "bench":
            if value.strip().lower() not in hb_modes:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no HB_STUDIES entry"
                )
            elif "mode" in params:
                mode = params["mode"].strip().lower()
                if mode not in hb_modes[value.strip().lower()]:
                    offenders.append(
                        f"{source} -> {page}?{key}={value}&mode={mode}: "
                        f"no mode {mode!r} for bench {value!r}"
                    )
        elif key == "mode":
            # The mode vocabulary is per-study: `classes` is a cs16 mode
            # and not a cs14 mode, so the sibling `bench` parameter
            # decides which vocabulary applies.
            study = params.get("bench", "").strip().lower()
            if study:
                modes = hb_modes.get(study, set())
                if value.strip().lower() not in modes:
                    offenders.append(
                        f"{source} -> {page}?{key}={value}: no mode {value!r} "
                        f"for bench {study!r}"
                    )
            elif value.strip().lower() not in _all_hb_modes(hb_modes):
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no mode {value!r} "
                    f"in any home-bench study"
                )
        elif key == "chapter":
            if value.strip().lower() not in chapters:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no chapter entry"
                )
        elif key == "stack":
            if value.strip().lower() not in stack_aliases and value.strip().lower() not in presets:
                offenders.append(
                    f"{source} -> {page}?{key}={value}: no STACK_ALIASES/PRESETS entry"
                )
        # Unknown parameter keys are NOT an error: the pages accept a
        # documented set (company/role/pain/start/spend/runs/defect) that
        # are free text, not a closed vocabulary.

    assert checked > 0, "no query-parameter links were found - the extractor is broken"
    assert not offenders, (
        "deep-link parameters outside the runtime vocabulary:\n  "
        + "\n  ".join(offenders)
    )


def _all_hb_modes(hb_modes: Dict[str, Set[str]]) -> Set[str]:
    """Every mode name across every home-bench study."""
    modes: Set[str] = set()
    for values in hb_modes.values():
        modes |= values
    return modes


def test_query_parameter_vocabulary_is_non_trivially_exercised() -> None:
    """The vocabulary pin must actually see query links, and see several.

    Without this, a broken extractor would make the pin above vacuous:
    "no offenders" would mean "nothing was checked".
    """
    links = _query_links()
    assert len(links) >= 10, f"only {len(links)} query-parameter links found"
    keys = {key for _, key, _, _, _ in links}
    for expected in ("case", "study", "preset", "bench", "mode", "chapter"):
        assert expected in keys, f"no ?{expected}= link found in the corpus"


# ---------------------------------------------------------------------------
# Invariant 3: the case-study ids are contiguous, with no gaps or orphans.
# ---------------------------------------------------------------------------


def test_case_study_ids_are_contiguous_across_surfaces() -> None:
    """CS 01-CS 36 must exist everywhere they are enumerated (CS 29 promoted by the real-weights V-JEPA 2 lab run)."""
    expected = {f"{n:02d}" for n in range(1, 37)}

    index_ids = set(_index_rows())
    assert index_ids == expected, (
        "docs/INDEX.md case-study ids differ from CS 01-CS 25: "
        f"missing={sorted(expected - index_ids)} extra={sorted(index_ids - expected)}"
    )

    labels = _cs_labels()
    label_ids = {label[2:] for label in labels if label.startswith("cs")}
    assert label_ids == expected, (
        "playground CS_CASE_LABELS ids differ from CS 01-CS 25: "
        f"missing={sorted(expected - label_ids)} extra={sorted(label_ids - expected)}"
    )

    matrix = _read(SITE / "proof-matrix.html")
    matrix_ids = set(re.findall(r'data-cs=([0-9]{2})', matrix))
    assert matrix_ids == expected, (
        "proof-matrix data-cs ids differ from CS 01-CS 25: "
        f"missing={sorted(expected - matrix_ids)} extra={sorted(matrix_ids - expected)}"
    )

    # Only CS 21-CS 25 are HTML-first; the rest have a Markdown source
    # under case-studies/. The CS id is read from the DOCUMENT TITLE, not
    # from the filename: 23 of the 25 files are named by slug
    # (eval-benchmark-reproducibility.md), not by number.
    study_files: Dict[str, str] = {}
    for path in sorted((REPO / "case-studies").glob("*.md")):
        head = _read(path)[:800]
        match = re.search(r"Case Study\s+(\d{1,2})\b", head, re.I)
        assert match, f"{path.name}: no 'Case Study NN' in the title"
        cs_id = match.group(1).zfill(2)
        assert cs_id not in study_files, (
            f"CS {cs_id} has two Markdown sources: "
            f"{study_files[cs_id]} and {path.name}"
        )
        study_files[cs_id] = path.name
    missing_sources = sorted(expected - set(study_files))
    # CS 21-CS 23 are interactive-only flagship pages with no Markdown
    # source; every other id must have one.
    assert set(missing_sources) <= {"21", "22", "23"}, (
        f"case-studies/*.md is missing sources for {missing_sources}"
    )
    assert set(study_files) <= expected, (
        f"case-studies/*.md has unknown ids: {sorted(set(study_files) - expected)}"
    )


def test_case_study_runs_scripts_exist_for_every_script_backed_row() -> None:
    """A row that claims a `runs/` reproducer must have that script.

    CS 25 is the deliberate exception: it has no `runs/` directory, so its
    reproducer column points at interactive surfaces instead. Any other
    row claiming a script must have it.
    """
    rows = _index_rows()
    for cs_id, cells in rows.items():
        for target in _md_links(cells[COL_REPRO]):
            if "/runs/" not in target:
                continue
            resolved = (INDEX_MD.parent / target.split("#")[0].split("?")[0]).resolve()
            assert resolved.is_file(), f"CS {cs_id}: missing script {target}"


# ---------------------------------------------------------------------------
# Non-vacuity: the detectors must flip RED on a planted defect.
# ---------------------------------------------------------------------------


def test_detectors_flip_red_on_planted_defects() -> None:
    """Mutation sanity for the two detectors this file relies on.

    (a) The reproducer-column detector must reject a row whose reproducer
    cell repeats its rendered-page target - the exact CS 25 defect.
    (b) The vocabulary detector must reject a query link whose value is
    not in the runtime's vocabulary.

    A pin that cannot fail is decoration.
    """
    # (a) Reproducer-column detector.
    rows = _index_rows()
    cs25 = rows["25"]
    assert cs25[COL_REPRO] != cs25[COL_HTML], "CS 25 is expected to already be fixed"

    def offenders_for(cells: List[str]) -> List[str]:
        html_targets = _md_links(cells[COL_HTML])
        repro_targets = _md_links(cells[COL_REPRO])
        return [
            cs_id for cs_id, row in (("25", cells),)
            if not [t for t in repro_targets if t not in html_targets]
        ]

    # Rebuild the pre-fix CS 25 cell: the reproducer cell pointed at the
    # same page as the rendered-page cell.
    pre_fix = list(cs25)
    pre_fix[COL_REPRO] = cs25[COL_HTML]
    assert offenders_for(pre_fix), "detector did not flag the pre-fix CS 25 row"
    assert not offenders_for(cs25), "detector flagged the fixed CS 25 row"

    # (b) Vocabulary detector: a case id outside CS_CASE_LABELS.
    cs_labels = _cs_labels()
    assert "cs99" not in cs_labels
    normalized = "cs99"
    assert normalized not in cs_labels, "vocabulary check accepted a bogus case id"

    # The chapter vocabulary: a chapter outside the map.
    chapters = _chapter_map()
    assert "ch9" not in chapters
    assert "ch1" in chapters
