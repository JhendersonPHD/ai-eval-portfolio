"""Screenshot grid indexer — viewport + capture-time laws over QA screenshot sets.

Pure Python, stdlib only (``re`` + ``struct`` + ``datetime`` + ``pathlib``). No
CLI wrapper, no browser, no image library, no clock, no network: the module
reads the 24-byte PNG header of each file plus its filesystem mtime, and the
caller supplies ``reference_s`` when a future-timestamp law is wanted.

A *grid* is the set of screenshots of one page/slug at the viewport classes a
QA sweep is supposed to cover (``desktop`` / ``tablet`` / ``mobile``). The
indexer answers three questions no other repo tool answers:

1. **Coverage** — does every page in the sweep have a shot at every expected
   viewport class, with no duplicates?
2. **Viewport honesty** — does the intrinsic PNG width fall in the band that
   the class name claims, and does a dimension token written into the filename
   (``hub-1280x720-full.png``) match the pixels actually on disk?
3. **Capture coherence** — were the viewports of one page captured in the same
   sweep (mtime skew within ``max_skew_s``) rather than one stale shot
   alongside fresh ones?

Ownership split (one fact, one owner — W237 header law)
-------------------------------------------------------
* ``scripts/check_portfolio_shots.py`` (W97) — per-file bytes / pixel-count /
  aspect-ratio / contrast laws over PNGs. It knows nothing about grids.
* ``screenshot_hash_ded.py`` — pixel-similarity clustering and stagnant-run
  detection. It takes decoded pixel grids, not paths, and never looks at
  viewports or timestamps.
* ``scripts/css_breakpoint_device_ladder_cli.py`` — the CSS breakpoint ladder
  and per-file media-query posture. Its ``DEFAULT_LADDER`` widths are the
  source of the width bands below; this module consumes the numbers, it does
  not re-derive breakpoints.
* THIS module — the grid-level index: which file is which page at which
  viewport, when it was captured, and whether the set is complete and
  coherent. It decodes no pixels.

Why these numbers (measured on the live tree 2027-01-01, not guessed)
---------------------------------------------------------------------
``runs/viewport-contact-sheet/`` is the canonical three-class grid: 9 PNGs,
3 pages x {desktop 1440x900, tablet 834x1112, mobile 390x844}, all written in
the same second. Width bands are the ``DEFAULT_LADDER`` widths of
``css_breakpoint_device_ladder_cli.py`` grouped by that tool's own
phone/tablet/desktop bands; ``min_height`` is the shortest real viewport in
each band (iPhone SE 320x568, iPad landscape 1024x768, 1280x720 laptop), so a
full-page capture (taller) always passes and a cropped strip (shorter than the
viewport it claims) fails. Height is otherwise unconstrained: ``fullPage``
captures legitimately run to tens of thousands of pixels
(``runs/wave386-walkthrough-cards/mobile-390.png`` is 390x31120).

Report schema ``l3-portfolio/screenshot-grid-idx/v1``.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "l3-portfolio/screenshot-grid-idx/v1"

VIEWPORT_CLASSES = ("desktop", "tablet", "mobile")

# class -> (allowed intrinsic widths, minimum intrinsic height).
# Widths: css_breakpoint_device_ladder_cli.DEFAULT_LADDER grouped by band.
EXPECTED_VIEWPORTS = {
    "desktop": {"widths": (1280, 1440), "min_height": 720},
    "tablet": {"widths": (768, 834, 1024), "min_height": 768},
    "mobile": {"widths": (320, 360, 375, 390, 414, 440), "min_height": 568},
}

# A sweep is one run of the capture script; anything older than this in the
# same grid is a stale shot, not a slow capture. 15 minutes matches the
# longest Playwright sweep in this repo (walkthrough pages, 5 pages x 2
# viewports) with margin; tighten per call when a faster sweep is known.
DEFAULT_MAX_SKEW_S = 900

# Tolerance for a capture stamped slightly after the caller's reference clock
# (filesystem clock skew between the capture host and the checking host).
FUTURE_TOLERANCE_S = 60

IMAGE_EXT = (".png",)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Filename tokens that describe capture mode, not page identity; stripped
# before grouping so `hub-1280x720-full.png` and `hub-desktop.png` land in the
# same grid.
MODE_TOKENS = frozenset({"full", "fullpage", "fold", "viewport"})

CLASS_TOKENS = frozenset(VIEWPORT_CLASSES)

_DIMS_RE = re.compile(r"(?<![\d])(\d{2,5})x(\d{2,5})(?![\d])")
_WIDTH_TOKEN_RE = re.compile(r"(?:^|[-_])(\d{3,4})(?:$|[-_])")
_SPLIT_RE = re.compile(r"[^a-z0-9]+")

# Strict L3 air-gap: an L2 lane word or a raw private LAN IP in a screenshot
# filename means the sweep touched the wrong tree. Refuse to index it.
_AIRGAP_RE = re.compile(
    r"(?i)\b(?:l2|glassthorn|probate|explicit|nsfw|uncensored)\b")
_LAN_IP_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

VIOLATION = "violation"
ADVISORY = "advisory"


class GridError(ValueError):
    """Raised for a malformed request or an air-gap violation, never for a
    finding: a bad screenshot is reported, a bad call is refused."""


# ---------------------------------------------------------------- validation

def _check_airgap(text, what):
    if _AIRGAP_RE.search(text):
        raise GridError(f"air-gap word in {what}: {text!r}")
    if _LAN_IP_RE.search(text):
        raise GridError(f"raw LAN IP in {what}: {text!r}")


def _check_request(directory, classes, expected, max_skew_s, recursive):
    if not isinstance(directory, (str, Path)):
        raise GridError("directory must be a path")
    path = Path(directory)
    if not path.is_dir():
        raise GridError(f"not a directory: {path}")
    if not isinstance(recursive, bool):
        raise GridError("recursive must be a bool")
    if isinstance(classes, str) or not isinstance(classes, (tuple, list)) or not classes:
        raise GridError("classes must be a non-empty sequence")
    classes = tuple(classes)
    for cls in classes:
        if cls not in CLASS_TOKENS:
            raise GridError(f"unknown viewport class: {cls!r}")
    if len(set(classes)) != len(classes):
        raise GridError("classes must not repeat")
    if not isinstance(max_skew_s, int) or isinstance(max_skew_s, bool) or max_skew_s < 0:
        raise GridError("max_skew_s must be a non-negative int")
    spec = EXPECTED_VIEWPORTS if expected is None else expected
    if not isinstance(spec, dict) or not spec:
        raise GridError("expected must be a non-empty dict")
    for cls in classes:
        if cls not in spec:
            raise GridError(f"expected has no band for class {cls!r}")
        band = spec[cls]
        if not isinstance(band, dict) or "widths" not in band or "min_height" not in band:
            raise GridError(f"band for {cls!r} needs widths + min_height")
        widths = band["widths"]
        if isinstance(widths, (str, int)) or not tuple(widths):
            raise GridError(f"band widths for {cls!r} must be a non-empty sequence")
        for w in widths:
            if not isinstance(w, int) or isinstance(w, bool) or w <= 0:
                raise GridError(f"band width for {cls!r} must be a positive int")
        mh = band["min_height"]
        if not isinstance(mh, int) or isinstance(mh, bool) or mh <= 0:
            raise GridError(f"min_height for {cls!r} must be a positive int")
    return path, classes, spec


# ------------------------------------------------------------------- reading

def read_png_dims(path):
    """Return ``(width, height)`` from a PNG IHDR header.

    Reads 24 bytes; never decodes pixel data. Raises :class:`GridError` for a
    non-PNG or truncated header.
    """
    data = Path(path).read_bytes()
    if len(data) < 24 or data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
        raise GridError(f"not a PNG with an IHDR header: {path}")
    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if width <= 0 or height <= 0:
        raise GridError(f"degenerate PNG dimensions {width}x{height}: {path}")
    return width, height


def parse_shot_name(name):
    """Split a screenshot filename into ``(slug, viewport, declared)``.

    ``viewport`` is a class token (``desktop`` / ``tablet`` / ``mobile``) or
    ``None``. ``declared`` is ``(width, height)`` when the name carries a
    ``WIDTHxHEIGHT`` token or a bare ``-WIDTH`` token, else ``None``.
    """
    stem = Path(name).stem.lower()
    declared = None
    dims = _DIMS_RE.search(stem)
    if dims:
        declared = (int(dims.group(1)), int(dims.group(2)))
        stem = stem[:dims.start()] + "-" + stem[dims.end():]
    tokens = [t for t in _SPLIT_RE.split(stem) if t]
    viewport = None
    for token in tokens:
        if token in CLASS_TOKENS:
            viewport = token
            break
    if declared is None:
        for token in tokens:
            if token in CLASS_TOKENS:
                continue
            m = _WIDTH_TOKEN_RE.search(f"-{token}-")
            if m:
                declared = (int(m.group(1)), None)
                break
    kept = [t for t in tokens
            if t not in CLASS_TOKENS and t not in MODE_TOKENS and not t.isdigit()]
    slug = "-".join(kept) or "root"
    return slug, viewport, declared


def infer_viewport(declared_width, expected=None):
    """Return the single class whose band contains ``declared_width``, else ``None``.

    The band widths are disjoint by construction (mobile 320-440, tablet
    768-1024, desktop 1280-1440), so a declared width names exactly one class.
    This exists because most live sweeps write the viewport as a dimension
    token (``hub-1280x720-full.png``, ``matrix-390x844.png``) instead of a
    class word; without it those grids would report every viewport missing.
    """
    spec = EXPECTED_VIEWPORTS if expected is None else expected
    if not isinstance(declared_width, int) or isinstance(declared_width, bool):
        raise GridError("declared_width must be an int")
    if not isinstance(spec, dict) or not spec:
        raise GridError("expected must be a non-empty dict")
    hits = [cls for cls, band in spec.items() if declared_width in band["widths"]]
    return hits[0] if len(hits) == 1 else None


def _iso_utc(epoch_s):
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _finding(code, severity, slug, name, detail):
    return {"code": code, "severity": severity, "slug": slug,
            "file": name, "detail": detail}


# ------------------------------------------------------------------ indexing

def index_grid(directory, *, classes=VIEWPORT_CLASSES, expected=None,
               max_skew_s=DEFAULT_MAX_SKEW_S, recursive=False, reference_s=None):
    """Index one screenshot directory and apply the grid laws.

    Returns a report dict (schema :data:`SCHEMA`). Findings never raise; only a
    malformed request or an air-gap violation raises :class:`GridError`.

    ``reference_s`` is an optional caller-supplied epoch second. When given,
    a shot stamped later than ``reference_s + FUTURE_TOLERANCE_S`` is reported
    as ``future_timestamp``. The module reads no clock itself, so a report is
    reproducible for a fixed ``reference_s``.
    """
    path, classes, spec = _check_request(directory, classes, expected, max_skew_s, recursive)
    if reference_s is not None and (
            not isinstance(reference_s, int) or isinstance(reference_s, bool)):
        raise GridError("reference_s must be an int epoch second or None")

    iterator = path.rglob("*") if recursive else path.glob("*")
    # Sort by relative path, not name: two subdirectories can hold same-named
    # shots, and grouping must not merge them.
    shots = sorted((p for p in iterator if p.is_file() and p.suffix.lower() in IMAGE_EXT),
                   key=lambda p: p.relative_to(path).as_posix())

    findings = []
    grids = {}
    for shot in shots:
        _check_airgap(shot.name, "screenshot filename")
        rel = shot.relative_to(path).as_posix()
        slug, viewport, declared = parse_shot_name(shot.name)
        inferred = False
        if viewport is None and declared is not None:
            viewport = infer_viewport(declared[0], spec)
            inferred = viewport is not None
        entry = {"name": shot.name, "relpath": rel, "viewport": viewport,
                 "declared": declared,
                 "viewport_source": ("token" if viewport and not inferred
                                     else "width" if inferred else None),
                 "width": None, "height": None, "bytes": shot.stat().st_size,
                 "mtime_s": None, "captured_at": None, "age_s": None}
        try:
            entry["width"], entry["height"] = read_png_dims(shot)
        except GridError as exc:
            findings.append(_finding("unreadable_image", VIOLATION, slug, rel, str(exc)))
        mtime = shot.stat().st_mtime
        if mtime <= 0:
            findings.append(_finding("timestamp_unreadable", VIOLATION, slug, rel,
                                     f"mtime {mtime!r} is not a capture time"))
        else:
            entry["mtime_s"] = int(mtime)
            entry["captured_at"] = _iso_utc(mtime)
        # A grid is one page in one directory. Two directories that both hold
        # `mobile-390.png` are two grids, never one page with a duplicate shot.
        key = (shot.parent.relative_to(path).as_posix(), slug)
        grids.setdefault(key, []).append(entry)

    out_grids = []
    for key in sorted(grids):
        subdir, slug = key
        files = grids[key]
        stamped = [f for f in files if f["mtime_s"] is not None]
        newest = max((f["mtime_s"] for f in stamped), default=None)
        oldest = min((f["mtime_s"] for f in stamped), default=None)
        for f in stamped:
            f["age_s"] = newest - f["mtime_s"]
        counts = {cls: sum(1 for f in files if f["viewport"] == cls) for cls in classes}
        # A set whose files carry no viewport signal at all is not a grid: it is
        # chart output or an ad-hoc capture, and there is no coverage
        # expectation to fail. The advisory per file still reports it.
        is_grid = any(counts.values())
        grid = {"slug": slug, "subdir": subdir, "files": files, "viewports": counts,
                "is_grid": is_grid, "newest_s": newest, "oldest_s": oldest,
                "skew_s": None if newest is None else newest - oldest,
                "complete": is_grid and all(counts[c] == 1 for c in classes)}
        out_grids.append(grid)
        findings.extend(_grid_findings(grid, classes, spec, max_skew_s, reference_s))

    # Sorted by location first: two grids with the same slug in different
    # directories must not interleave, or the order stops being deterministic.
    findings.sort(key=lambda f: (f["file"], f["slug"], f["code"]))
    violations = sum(1 for f in findings if f["severity"] == VIOLATION)
    return {
        "schema": SCHEMA,
        "directory": str(path),
        "classes": list(classes),
        "max_skew_s": max_skew_s,
        "grids": out_grids,
        "findings": findings,
        "totals": {"files": len(shots), "grids": len(out_grids),
                   "complete_grids": sum(1 for g in out_grids if g["complete"]),
                   "findings": len(findings), "violations": violations,
                   "advisories": len(findings) - violations},
    }


def _grid_findings(grid, classes, spec, max_skew_s, reference_s):
    slug, out = grid["slug"], []
    for cls in classes:
        count = grid["viewports"][cls]
        if count == 0:
            if not grid["is_grid"]:
                continue  # no viewport signal anywhere: not a grid to complete
            out.append(_finding("missing_viewport", VIOLATION, slug, grid["subdir"],
                                f"no {cls} shot for page {slug!r}"))
        elif count > 1:
            dupes = sorted(f["relpath"] for f in grid["files"] if f["viewport"] == cls)
            out.append(_finding("duplicate_viewport", VIOLATION, slug, dupes[0],
                                f"{count} {cls} shots for page {slug!r}: {', '.join(dupes)}"))
    for f in grid["files"]:
        name, cls = f["relpath"], f["viewport"]
        if cls is None:
            out.append(_finding("unknown_viewport", ADVISORY, slug, name,
                                "no desktop/tablet/mobile token; not grid-validated"))
            continue
        band = spec[cls]
        if f["width"] is None:
            continue  # already reported as unreadable_image
        if f["width"] not in band["widths"]:
            out.append(_finding("width_out_of_band", VIOLATION, slug, name,
                                f"{cls} shot is {f['width']}px wide; band is "
                                f"{'/'.join(str(w) for w in band['widths'])}"))
        if f["height"] < band["min_height"]:
            out.append(_finding("height_below_viewport", VIOLATION, slug, name,
                                f"{cls} shot is {f['height']}px tall; a {cls} viewport is "
                                f"at least {band['min_height']}px"))
        if f["declared"] and f["declared"][0] != f["width"]:
            out.append(_finding("declared_width_mismatch", VIOLATION, slug, name,
                                f"filename declares {f['declared'][0]}px, PNG is {f['width']}px"))
        if f["mtime_s"] is not None and f["age_s"] > max_skew_s:
            out.append(_finding("stale_viewport", VIOLATION, slug, name,
                                f"captured {f['age_s']}s before the newest shot in this grid "
                                f"(limit {max_skew_s}s)"))
        if (reference_s is not None and f["mtime_s"] is not None
                and f["mtime_s"] > reference_s + FUTURE_TOLERANCE_S):
            out.append(_finding("future_timestamp", VIOLATION, slug, name,
                                f"captured_at {f['captured_at']} is after reference "
                                f"{_iso_utc(reference_s)}"))
    return out


# ------------------------------------------------------------------ reporting

def summarise(report):
    """One-line digest of a report: counts plus the finding codes present."""
    codes = sorted({f["code"] for f in report["findings"]})
    return {"files": report["totals"]["files"], "grids": report["totals"]["grids"],
            "complete_grids": report["totals"]["complete_grids"],
            "violations": report["totals"]["violations"],
            "advisories": report["totals"]["advisories"], "codes": codes}


def render_markdown(report):
    """Render a report as a deterministic Markdown table plus findings list."""
    lines = [f"# Screenshot grid index — `{report['directory']}`", "",
             f"Schema `{report['schema']}` · classes "
             f"{', '.join(report['classes'])} · max skew {report['max_skew_s']}s", "",
             "| page | viewport | file | pixels | captured (UTC) | age |",
             "|---|---|---|---|---|---|"]
    for grid in report["grids"]:
        for f in grid["files"]:
            dims = "unreadable" if f["width"] is None else f"{f['width']}x{f['height']}"
            age = "-" if f["age_s"] is None else f"{f['age_s']}s"
            lines.append(f"| {grid['slug']} | {f['viewport'] or '?'} | `{f['relpath']}` | "
                         f"{dims} | {f['captured_at'] or '-'} | {age} |")
    lines += ["", f"Grids: {report['totals']['grids']} "
                  f"({report['totals']['complete_grids']} complete) · "
                  f"files: {report['totals']['files']} · "
                  f"violations: {report['totals']['violations']} · "
                  f"advisories: {report['totals']['advisories']}", ""]
    if report["findings"]:
        lines += ["| severity | code | page | file | detail |", "|---|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['severity']} | {f['code']} | {f['slug']} | "
                         f"`{f['file']}` | {f['detail']} |")
    else:
        lines.append("No findings.")
    return "\n".join(lines) + "\n"
