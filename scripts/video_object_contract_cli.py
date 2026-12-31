#!/usr/bin/env python3
"""video_object_contract_cli.py — VideoObject JSON-LD *semantic* contract linter (W511).

Pure stdlib, offline, deterministic (no wall clock, no network), read-only.
Schema: ``l3-portfolio/video-object-contract/v1``

WHY AN ELEVENTH VideoObject TOOL EXISTS (measured 2026-12-29, not assumed)
------------------------------------------------------------------------
The lane already ships a strong VideoObject validator, W343
``check_videoobject_jsonld.py`` (V1-V12: JSON parse, required name/
thumbnailUrl/uploadDate, ISO formats, absoluteness, text uniqueness, media
file on disk, manifest duration parity, duplicate media node), plus
``video_duration_meta_cli.py`` (duration grammar + the 1..28800 s band),
W346 ``check_jsonld_fields.py`` (data-driven field presence across the whole
type census), W452 ``port_ldjson_required_cli.py`` (JSON syntax + @type/name
gate), FT7 ``showcase_video_ld_cli.py`` (V1-V14 field shape) and W328
``jsonld_summary_table_cli.py`` (aggregate readiness). None of them asks what
the declared values *mean*:

  * Google's video doc, verbatim, on ``contentUrl``: "Don't link to the page
    where the video lives; this must be the URL of the video file's actual
    content bytes itself." W343 QUOTES that sentence in its own docstring and
    ships no law for it — V7 only checks absoluteness and V10 checks the URL
    exists on disk, so a ``contentUrl`` pointing at ``watch.html`` PASSES V10
    (the page is on disk!) while naming zero video bytes.  (U1 here)
  * ``embedUrl`` is documented as "A URL pointing to a player for the specific
    video"; every incumbent that touches embedUrl only checks it is absolute
    https. A ``…/page.html#section`` embed is the watch page with a fragment,
    not a player.  (U2 here)
  * ``interactionStatistic`` (InteractionCounter / interactionType /
    userInteractionCount) has ZERO owners in scripts/ and tools/ — grep
    2026-12-29. A malformed counter is silently dropped by the crawler while
    looking complete to a human reviewer.  (C1 here)
  * ``expiresDate`` / ``expires``: zero owners. An expiry at or before the
    upload date declares the video dead at publication.  (E1/E2 here)
  * ``encodingFormat``: only a *builder* mentions it, no linter checks it
    against the file extension the node actually ships. "video/mp4" beside a
    ``.webm`` contentUrl is a self-contradicting node.  (F1 here)
  * uploadDate: every incumbent validates the ISO *format*; none can catch a
    wrong *year* (a template stamped 2027 last week ships a future-dated
    video). This CLI judges it only against an explicit ``--as-of`` date so it
    stays clock-free and reproducible.  (D1 here)
  * Google: "HTML tags are ignored" in ``description`` — meaning escaped
    markup (``&amp;lt;`` / a literal ``<p>`` inside the JSON string) lands as
    noise in the snippet text, and JSON string values are never HTML-decoded,
    so a raw ``&amp;`` renders literally in SERPs. Regex tag-stripping in
    builders (build_h3_social_gallery, build_architecture_map) hides it from
    them, not from Google.  (M1 here)

Laws (E = ERROR moves rc to 1; A = ADVISORY, blocks only under
--strict-advisories):

  U1 contentUrl_names_a_page          E  path ends in a page extension
                                            (.html/.htm/.xhtml/.php/.asp/.aspx/
                                            .jsp/.do/.action) or ends with '/'
                                            (a directory URL carries no video
                                            bytes) — Google: contentUrl must be
                                            the file's actual content bytes
  U2 embedUrl_names_the_watch_page    A  embedUrl resolves to a page file
                                            (page extension, trailing '/', or an
                                            in-document '#frag') instead of a
                                            player path; paths containing
                                            /embed, /watch, /v/, /player are
                                            accepted as players
  C1 interactionStatistic_misshaped   E  a present counter that a crawler cannot
                                            use: not an object/array of objects,
                                            @type not InteractionCounter,
                                            interactionType missing or not a
                                            known Action subtype,
                                            userInteractionCount missing,
                                            negative, fractional, boolean, or a
                                            non-digit string
  C2 count_is_a_string                A  userInteractionCount given as an
                                            all-digit JSON string (microdata
                                            style); JSON-LD wants a number
  E1 expiry_not_after_upload           E  expiresDate/expires parses but is at or
                                            before uploadDate — the video is
                                            declared expired at publication
  E2 expiry_unparseable                E  expiresDate/expires present but not a
                                            parseable ISO date(-time); dead value
  F1 encoding_format_contradiction     E  declared encodingFormat subtype !=
                                            contentUrl file extension (both known)
  D1 upload_date_in_future             E  uploadDate date-part > --as-of
                                            (law OFF unless --as-of given; keeps
                                            the CLI clock-free)
  T1 thumbnail_single_aspect           A  thumbnailUrl is one string/one-element
                                            array; Google's sample ships 1x1 +
                                            4x3 + 16x9 so the crawler can pick
                                            a crop per surface
  M1 markup_in_text_field              A  name/description carries a raw HTML
                                            tag or a double-escaped entity —
                                            JSON never HTML-decodes it, so it
                                            lands literally in the snippet

Deliberate skips (owned elsewhere, kept non-overlapping):
  * required/recommended presence, ISO format of uploadDate/duration,
    absoluteness, name/description uniqueness, media-on-disk, manifest parity,
    duplicate media nodes -> W343 V1-V12/A1/A2 (and video_duration_meta_cli
    R1-R3 for the duration grammar + band; W452 V4 for the name gate).
  * field presence across non-video types -> W346 J1-J6.
  * og:video / twitter / sitemap <video:video> parity -> W141
    check_video_meta_parity.py; poster/firstFrame paths -> media_poster_paths
    (W490).
  * publisher/author object hygiene -> FT7 V14 + W343 A2.
  * aggregate readiness ranking -> W328 summary table.

Exit codes: 0 clean or advisory-only; 1 any ERROR (or any advisory with
--strict-advisories); 2 usage/IO (no --root/--files, --root not a dir, zero
HTML selected, bad --as-of); 3 protected prefix refused BEFORE any existence
check (input paths and --json-out/--md-out alike): /home/jonathon/ZWork,
/home/jonathon/Probate, koopa:/mnt/backup.

Usage::

    python3 scripts/video_object_contract_cli.py --root site
    python3 scripts/video_object_contract_cli.py --root site --root runs \\
        --as-of 2026-12-29 --strict-advisories
    python3 scripts/video_object_contract_cli.py --files a.html b.html \\
        --json-out reports/w.json --md-out reports/w.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/video-object-contract/v1"
PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork",
    "/home/jonathon/Probate",
    "koopa:/mnt/backup",
)
ERROR = "ERROR"
ADVISORY = "ADVISORY"

PAGE_EXT = {"html", "htm", "xhtml", "php", "asp", "aspx", "jsp", "do", "action"}
VIDEO_EXT = {"mp4", "webm", "ogv", "ogg", "mov", "m4v", "mkv", "avi", "wmv",
             "flv", "3gp", "mpg", "mpeg"}
PLAYER_HINTS = ("embed", "watch", "player", "/v/")
KNOWN_ACTIONS = {"WatchAction", "ListenAction", "InteractAction", "LikeAction",
                 "FavoriteAction", "ShareAction", "ReadAction", "PlayAction",
                 "DownloadAction"}

LD_RE = re.compile(
    r"<script\b[^>]*?\btype\s*=\s*[\"']?\s*application/ld\+json\s*[\"']?[^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<\s*/?\s*[A-Za-z][A-Za-z0-9]*\b")
ENTITY_RE = re.compile(r"&(?:amp|lt|gt|quot|#39|nbsp|#x27|#38);", re.IGNORECASE)
INT_STR_RE = re.compile(r"^\d+$")


def die(code: int, msg: str) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def guard_protected(raw: str, what: str) -> None:
    """rc3 before existence: a protected prefix is refused, never stat'ed."""
    norm = str(raw).replace("\\", "/")
    for pref in PROTECTED_PREFIXES:
        if norm == pref or norm.startswith(pref.rstrip("/") + "/"):
            die(3, f"{what} refuses protected path: {raw}")


# ---------------------------------------------------------------- extraction

def iter_blocks(text: str) -> List[Tuple[int, str, Any]]:
    """[(offset, raw_body, parsed)] for every ld+json block; parsed None on
    JSON error (W343 V1 owns the parse-error finding; here the block is just
    skipped so no law runs on garbage)."""
    out: List[Tuple[int, str, Any]] = []
    for m in LD_RE.finditer(text):
        body = m.group(1)
        try:
            out.append((m.start(1), body, json.loads(body)))
        except Exception:
            out.append((m.start(1), body, None))
    return out


def video_nodes(doc: Any) -> List[Tuple[str, Dict[str, Any]]]:
    """Every dict whose @type (str or list, case-tolerant) includes
    VideoObject, with a stable path label for the finding column."""
    found: List[Tuple[str, Dict[str, Any]]] = []

    def is_video(node: Dict[str, Any]) -> bool:
        t = node.get("@type")
        vals = t if isinstance(t, list) else [t]
        return any(isinstance(v, str) and v.strip().lower() == "videoobject"
                   for v in vals)

    def walk(o: Any, path: str) -> None:
        if isinstance(o, dict):
            here = path
            if is_video(o):
                found.append((here or "$", o))
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v, f"{here}.{k}" if here else k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")

    walk(doc, "")
    return found


# ---------------------------------------------------------------- date parse

def parse_iso_date(value: Any) -> Optional[date]:
    """Date-part of an ISO date or date-time; None unless it parses."""
    if not isinstance(value, str):
        return None
    s = value.strip().replace("Z", "+00:00")
    if not s:
        return None
    try:
        if len(s) == 10:
            return date.fromisoformat(s)
        return datetime.fromisoformat(s).date()
    except ValueError:
        return None


# ---------------------------------------------------------------- URL parts

def url_parts(url: str) -> Tuple[str, str, str]:
    """(scheme, path, last-segment-extension-lower) — extension only when the
    segment genuinely has a dot and a non-empty tail."""
    try:
        sp = urlsplit(url)
    except ValueError:
        return ("", url, "")
    path = sp.path or ""
    seg = path.rsplit("/", 1)[-1]
    ext = ""
    if "." in seg:
        tail = seg.rsplit(".", 1)[-1].lower()
        if tail and len(tail) <= 5:
            ext = tail
    return ((sp.scheme or "").lower(), path, ext)


def names_page(path: str, ext: str) -> bool:
    return ext in PAGE_EXT or path.endswith("/")


# ---------------------------------------------------------------- laws

def lint_node(label_path: str, node: Dict[str, Any], as_of: Optional[date]
              ) -> List[Tuple[str, str, str, str]]:
    """[(path, law, severity, detail)] for one VideoObject node."""
    out: List[Tuple[str, str, str, str]] = []
    add = lambda law, sev, det: out.append((label_path, law, sev, det))  # noqa: E731

    # U1 / U2 — what the URLs actually name
    cu = node.get("contentUrl")
    cu_ext = ""
    if isinstance(cu, str) and cu.strip():
        scheme, path, ext = url_parts(cu.strip())
        cu_ext = ext
        if names_page(path, ext):
            add("U1 contentUrl_names_a_page", ERROR,
                f"contentUrl {cu.strip()!r} names a page/directory, not video "
                f"bytes (Google: 'Don't link to the page where the video lives; "
                f"this must be the URL of the video file's actual content bytes "
                f"itself'); W343 V10 passes this because the page exists on disk")
        elif ext and ext not in VIDEO_EXT:
            add("U3 contentUrl_unrecognised_container", ADVISORY,
                f"contentUrl extension .{ext} is not a known video container")
    elif isinstance(cu, list):
        add("U1 contentUrl_names_a_page", ERROR,
            "contentUrl is an array; Google expects one URL to the bytes")

    eu = node.get("embedUrl")
    if isinstance(eu, str) and eu.strip():
        scheme, path, ext = url_parts(eu.strip())
        low = path.lower()
        player = any(h in low for h in PLAYER_HINTS)
        if not player and (names_page(path, ext) or (eu.strip().startswith("#"))):
            add("U2 embedUrl_names_the_watch_page", ADVISORY,
                f"embedUrl {eu.strip()!r} points at a page, but Google defines "
                f"embedUrl as 'A URL pointing to a player for the specific "
                f"video'; accepted player hints are {', '.join(PLAYER_HINTS)}")

    # F1 — encodingFormat vs the extension actually shipped
    ef = node.get("encodingFormat")
    if isinstance(ef, str) and ef.strip() and cu_ext:
        declared = ef.strip().lower().rsplit("/", 1)[-1].strip()
        if declared and declared != cu_ext:
            add("F1 encoding_format_contradiction", ERROR,
                f"encodingFormat {ef.strip()!r} declares .{declared} but "
                f"contentUrl ships .{cu_ext}")

    # C1 / C2 — interactionStatistic shape
    stats = node.get("interactionStatistic")
    if stats is not None:
        items = stats if isinstance(stats, list) else [stats]
        if not isinstance(stats, list) and not isinstance(stats, dict):
            add("C1 interactionStatistic_misshaped", ERROR,
                f"interactionStatistic is {type(stats).__name__}, expected an "
                f"InteractionCounter object or an array of them")
        for idx, it in enumerate(items):
            tag = f"[{idx}]" if isinstance(stats, list) else ""
            if not isinstance(it, dict):
                add("C1 interactionStatistic_misshaped", ERROR,
                    f"counter{tag} is {type(it).__name__}, not an object")
                continue
            t = it.get("@type")
            tvals = t if isinstance(t, list) else [t]
            if not any(isinstance(v, str) and v.strip().lower() == "interactioncounter"
                       for v in tvals):
                add("C1 interactionStatistic_misshaped", ERROR,
                    f"counter{tag} @type {t!r} is not InteractionCounter")
            act = it.get("interactionType")
            if act is None:
                add("C1 interactionStatistic_misshaped", ERROR,
                    f"counter{tag} has no interactionType")
            else:
                av = act.get("@type") if isinstance(act, dict) else act
                avs = av if isinstance(av, list) else [av]
                if not any(isinstance(v, str) and v.strip() in KNOWN_ACTIONS
                           for v in avs):
                    add("C1 interactionStatistic_misshaped", ERROR,
                        f"counter{tag} interactionType {av!r} is not one of "
                        f"{', '.join(sorted(KNOWN_ACTIONS))}")
            if "userInteractionCount" not in it:
                add("C1 interactionStatistic_misshaped", ERROR,
                    f"counter{tag} declares interactionType with no "
                    f"userInteractionCount (dead counter: nothing to show)")
            else:
                cnt = it["userInteractionCount"]
                if isinstance(cnt, bool) or not isinstance(cnt, (int, float, str)):
                    add("C1 interactionStatistic_misshaped", ERROR,
                        f"counter{tag} userInteractionCount is "
                        f"{type(cnt).__name__}")
                elif isinstance(cnt, str):
                    if not INT_STR_RE.match(cnt.strip()):
                        add("C1 interactionStatistic_misshaped", ERROR,
                            f"counter{tag} userInteractionCount {cnt!r} is not "
                            f"an integer string or number")
                    else:
                        add("C2 count_is_a_string", ADVISORY,
                            f"counter{tag} userInteractionCount {cnt!r} is a "
                            f"string; JSON-LD expects a JSON number")
                elif isinstance(cnt, float):
                    add("C1 interactionStatistic_misshaped", ERROR,
                        f"counter{tag} userInteractionCount {cnt!r} is fractional")
                elif cnt < 0:
                    add("C1 interactionStatistic_misshaped", ERROR,
                        f"counter{tag} userInteractionCount {cnt!r} is negative")

    # E1 / E2 — expiry hygiene
    exp_val = node.get("expiresDate")
    if exp_val is None:
        exp_val = node.get("expires")
    if exp_val is not None:
        up = parse_iso_date(node.get("uploadDate"))
        ex = parse_iso_date(exp_val)
        if ex is None:
            add("E2 expiry_unparseable", ERROR,
                f"expires value {exp_val!r} is not an ISO date(-time); the "
                f"crawler drops the claim silently")
        elif up is not None and ex <= up:
            add("E1 expiry_not_after_upload", ERROR,
                f"expires {ex.isoformat()} is at/before uploadDate "
                f"{up.isoformat()} — the video is declared expired at "
                f"publication")

    # D1 — future upload date (only against an explicit --as-of)
    if as_of is not None:
        up = parse_iso_date(node.get("uploadDate"))
        if up is not None and up > as_of:
            add("D1 upload_date_in_future", ERROR,
                f"uploadDate {up.isoformat()} is after --as-of "
                f"{as_of.isoformat()} (a wrong-year template stamp)")

    # T1 — thumbnail crop supply
    th = node.get("thumbnailUrl")
    if isinstance(th, str):
        add("T1 thumbnail_single_aspect", ADVISORY,
            "thumbnailUrl is a single URL; Google's sample offers 1x1, 4x3 and "
            "16x9 so each search surface can pick its own crop")
    elif isinstance(th, list) and len(th) < 2:
        add("T1 thumbnail_single_aspect", ADVISORY,
            f"thumbnailUrl array holds {len(th)} URL(s); Google's sample ships "
            f"one per aspect ratio")

    # M1 — literal markup inside text fields
    for prop in ("name", "description"):
        v = node.get(prop)
        if isinstance(v, str) and v:
            if TAG_RE.search(v):
                add("M1 markup_in_text_field", ADVISORY,
                    f"{prop} contains a raw HTML tag ({TAG_RE.search(v).group(0)!r}"
                    f"...); Google ignores tags in description but JSON-LD "
                    f"strings are not HTML, so the rest of the value is what "
                    f"the snippet shows")
            elif ENTITY_RE.search(v):
                add("M1 markup_in_text_field", ADVISORY,
                    f"{prop} carries an escaped entity ({ENTITY_RE.search(v).group(0)!r}); "
                    f"a JSON string is never HTML-decoded, so it renders "
                    f"literally in the result")
    return out


# ---------------------------------------------------------------- selection

def pick_pages(roots: List[Path], files: List[Path]) -> List[Tuple[str, Path]]:
    """[(label, path)] deduped by resolved path, sorted by label."""
    sel: Dict[str, Path] = {}
    for r in roots:
        for p in sorted(r.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".html", ".htm"):
                try:
                    rel = str(p.relative_to(r))
                except ValueError:  # pragma: no cover - rglob guarantees
                    rel = p.name
                sel[rel] = p
    for p in files:
        if p.is_file() and p.suffix.lower() in (".html", ".htm"):
            sel[str(p)] = p
    return sorted(sel.items(), key=lambda kv: kv[0])


# ---------------------------------------------------------------- reporting

def census_of(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    c = {"nodes": len(rows)}
    for prop in ("contentUrl", "embedUrl", "thumbnailUrl", "uploadDate",
                 "duration", "interactionStatistic", "encodingFormat",
                 "expiresDate", "expires", "name", "description"):
        c[prop] = sum(1 for r in rows if r["fields"].get(prop) is not None)
    return c


def render_md(rep: Dict[str, Any]) -> str:
    L = ["# VideoObject JSON-LD contract lint", "",
         f"- schema: `{rep['schema']}`",
         f"- roots: {', '.join(rep['roots']) or '(none)'}",
         f"- files: {', '.join(rep['files']) or '(none)'}",
         f"- as_of: {rep['as_of'] or 'null (D1 law off)'}",
         f"- strict_advisories: {rep['strict_advisories']}",
         f"- pages_scanned: {rep['page_count']}",
         f"- video_nodes: {rep['node_count']}",
         f"- errors: {rep['error_count']} | advisories: {rep['advisory_count']}",
         f"- exit_code: {rep['exit_code']}", "",
         "## Field census (nodes declaring the property)", "",
         "|property|nodes|", "|---|---|"]
    for k, v in rep["census"].items():
        if k == "nodes":
            continue
        L.append(f"|`{k}`|{v}|")
    L += ["", "## Law counts", "", "|law|count|", "|---|---|"]
    for k, v in sorted(rep["law_counts"].items()):
        L.append(f"|`{k}`|{v}|")
    L += ["", "## Findings", ""]
    if not rep["findings"]:
        L.append("None.")
    else:
        for f in rep["findings"]:
            L.append(f"- **{f['severity']}** `{f['law']}` — `{f['file']}` "
                     f"`{f['path']}`: {f['detail']}")
    L.append("")
    return "\n".join(L)


def run(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="video_object_contract_cli.py",
        description="Offline VideoObject JSON-LD semantic contract linter "
                    "(URL meaning, counters, expiry, encoding claims).")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan for *.html (repeatable)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit HTML files (repeatable)")
    ap.add_argument("--as-of", dest="as_of", default=None,
                    help="reference ISO date for the D1 future-upload law "
                         "(law stays OFF when omitted; keeps the CLI clock-free)")
    ap.add_argument("--strict-advisories", action="store_true", dest="strict",
                    help="advisories also fail the run")
    ap.add_argument("--json-out", dest="json_out", default=None)
    ap.add_argument("--md-out", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    # --files groups arrive nested (append + nargs='*'): flatten BEFORE any guard
    files: List[str] = []
    for group in args.files:
        if isinstance(group, list):
            files.extend(str(g) for g in group)
        elif group:
            files.append(str(group))

    for raw in list(args.root) + files:
        guard_protected(raw, "input path")
    for raw in (args.json_out, args.md_out):
        if raw:
            guard_protected(raw, "output path")

    as_of: Optional[date] = None
    if args.as_of:
        as_of = parse_iso_date(args.as_of)
        if as_of is None:
            die(2, f"--as-of is not an ISO date: {args.as_of!r}")

    roots: List[Path] = []
    for raw in args.root:
        p = Path(raw)
        if not p.is_dir():
            die(2, f"--root is not a directory: {raw}")
        roots.append(p)
    fpaths = [Path(f) for f in files]
    if not roots and not fpaths:
        die(2, "nothing to do: pass --root <dir> and/or --files <a.html ...>")

    pages = pick_pages(roots, fpaths)
    if not pages:
        die(2, "zero HTML pages selected")

    findings: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    blocks_seen = 0
    parse_errors = 0
    for label, path in pages:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            die(2, f"unreadable {label}: {e}")
        for off, _body, parsed in iter_blocks(text):
            blocks_seen += 1
            if parsed is None:
                parse_errors += 1  # W343 V1 owns reporting the parse error
                continue
            for np, node in video_nodes(parsed):
                fields = {k: node.get(k) for k in (
                    "contentUrl", "embedUrl", "thumbnailUrl", "uploadDate",
                    "duration", "interactionStatistic", "encodingFormat",
                    "expiresDate", "expires", "name", "description")}
                rows.append({"file": label, "path": np, "fields": fields})
                line = text.count("\n", 0, off) + 1
                for fpath, law, sev, detail in lint_node(np, node, as_of):
                    findings.append({"file": label, "line": line,
                                     "path": fpath, "law": law,
                                     "severity": sev, "detail": detail})

    findings.sort(key=lambda f: (f["file"], f["line"], f["path"], f["law"]))
    law_counts: Dict[str, int] = {}
    for f in findings:
        law_counts[f["law"]] = law_counts.get(f["law"], 0) + 1

    n_err = sum(1 for f in findings if f["severity"] == ERROR)
    n_adv = len(findings) - n_err
    rc = 1 if (n_err or (args.strict and n_adv)) else 0

    rep = {"schema": SCHEMA,
           "roots": [str(r) for r in args.root],
           "files": files,
           "as_of": args.as_of,
           "strict_advisories": bool(args.strict),
           "page_count": len(pages),
           "block_count": blocks_seen,
           "unparseable_blocks": parse_errors,
           "node_count": len(rows),
           "census": census_of(rows),
           "error_count": n_err,
           "advisory_count": n_adv,
           "law_counts": law_counts,
           "findings": findings,
           "exit_code": rc}

    out = json.dumps(rep, indent=2, sort_keys=True, ensure_ascii=True)
    if args.json_out:
        Path(args.json_out).write_text(out + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if not args.quiet:
        print(out)
    return rc


if __name__ == "__main__":
    raise SystemExit(run())
