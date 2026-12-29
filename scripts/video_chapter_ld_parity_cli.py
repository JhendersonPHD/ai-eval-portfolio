#!/usr/bin/env python3
"""video_chapter_ld_parity_cli.py — VideoObject JSON-LD x chapter-manifest PARITY auditor.

Schema: ``l3-portfolio/video-chapter-ld-parity/v1``

Wave 522 (mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md).
Pure stdlib, offline, read-only, deterministic (no wall clock, no mtime, no
RNG, no network; sources sorted by posix path; payload via
``json.dumps(sort_keys=True)`` so two sweeps over one tree are byte-identical).

WHAT IT ANSWERS
  The spec's deliverable is a chaptered video corpus: every 30s explainer and
  the 90s showcase gets visual chapters, a click-to-open Deep Dive, and
  Google-renderable key moments. Two artifacts carry that promise and they are
  authored SEPARATELY — the ``VideoObject`` JSON-LD node in a page, and a
  chapter manifest JSON (``{clip_duration_s, chapters: [{start_s, end_s,
  title, id}]}``). Nothing in this repo checks that they AGREE, so the two
  drift silently: chapters get authored but never declared (Google renders no
  key moments), or clips get declared against a duration the manifest
  contradicts (Google drops the clip as out-of-range).

  This CLI JOINS them on the video identity (the ``contentUrl`` basename
  against the manifest's declared slug / filename stem) and audits both
  directions of the join plus the value parity of a joined pair.

WHY A FIFTH TOOL ON THIS AXIS — incumbency census (sources read 2026-12-29,
measured not assumed; every incumbent stays in force, none of its axes is
re-judged here):
  * ``scripts/check_videoobject_jsonld.py`` (W343, V1-V12) validates a
    VideoObject node INTRINSICALLY and against ``site/media/videos/manifest.json``
    — which is a MEDIA manifest (slug/mp4/poster/duration_s/deep_dive), NOT a
    chapter timeline. It has no ``chapters`` key anywhere, so it cannot see a
    chapter file; ``grep -n 'hasPart\\|"Clip"\\|startOffset' scripts/*.py``
    returns ZERO owners, so a node declaring zero clips and a node declaring
    five clips score identically there.
  * ``scripts/video_object_contract_cli.py`` (W511, U1-U2/C1-C2/E1-E2/F1/D1/M1)
    judges what declared values MEAN (contentUrl naming a page, malformed
    InteractionCounter, expiry, encodingFormat). Its docstring names
    ``port_jsonld_vid_cli.py`` as the hasPart owner; that script does not exist
    in this repo (measured, 2026-12-29), so hasPart/Clip is unowned at W522.
  * ``scripts/chapter_manifest_sweep_cli.py`` (W513) and
    ``scripts/chapter_budget_contiguity_cli.py`` (W514) audit chapter manifests
    against THEIR OWN declared duration and the spec's clip-class budget.
    Neither opens an HTML file: a manifest that covers its clip perfectly and
    is referenced by no VideoObject reads CLEAN there while publishing zero key
    moments. That axis is P2 below.
  * ``scripts/check_video_meta_parity.py`` (W141) joins og:video / twitter /
    video-sitemap against the MEDIA manifest; no JSON-LD clip and no chapter
    file is in its field set.
  * ``scripts/check_chapter_cue_sheet.py`` (W183) owns the interval algebra of
    ONE sheet. The offset arithmetic here is NOT that algebra: this CLI never
    judges gap/overlap; it judges the JSON-LD-vs-manifest JOIN and delegates
    internal sheet validity to its owners.

GOOGLE GROUNDING (live-fetched 2026-12-29, cited in the report)
  https://developers.google.com/search/docs/appearance/structured-data/video
  The `Clip` example ships ``name`` / ``startOffset`` / ``endOffset`` / ``url``
  per clip inside ``VideoObject.hasPart``, and every example URL carries the
  clip's start time as a query anchor (``…/example?t=30`` beside
  ``startOffset: 30``). ``VideoObject.duration`` is the declared value the
  clips must live inside. ``startOffset``/``endOffset`` are integer seconds in
  every documented example; ISO strings there are video durations, not offsets.

LAWS — findings (rc 1):
  P1 video_without_chapters   a VideoObject whose declared duration >=
                              --min-chaptered-s declares ZERO ``hasPart`` Clip
                              nodes AND has no chapter manifest on disk. The
                              30s explainer / 90s showcase classes the spec
                              calls for are exactly what Google renders key
                              moments for, so an unchaptered node is the
                              headline defect.
  P2 manifest_orphan          a chapter manifest whose video identity matches no
                              VideoObject in the corpus (chapters authored,
                              nothing declares them), OR a node declaring clips
                              that no manifest backs (SERP chapters with no
                              authored source of truth).
  P3 duration_conflict        a joined pair whose manifest ``clip_duration_s``
                              disagrees with the VideoObject ISO-8601
                              ``duration`` by more than --tol-s.
  P4 tail_beyond_duration     a joined pair whose largest declared end
                              (``end_s`` or a Clip ``endOffset``) exceeds the
                              video duration: out-of-range clips are dropped by
                              the crawler while looking complete to a reviewer.
  P5 clip_count_mismatch      a joined pair where the node declares N clips and
                              the manifest authors M != N — the spec's
                              ``?chapter=chN`` deep-link surface and the SERP
                              surface disagree.
  P6 clip_offset_unmatched    a declared Clip whose ``startOffset`` matches no
                              manifest chapter start within --tol-s, or whose
                              ``endOffset`` matches no chapter end: the clip was
                              declared from a stale copy of the timeline.
  P7 clip_url_no_time_anchor  a declared Clip ``url`` with no ``t=`` / ``#t=`` /
                              ``seek_to_second_number`` anchor, or an anchor
                              contradicting its own ``startOffset``.
  P8 clip_field_invalid       a declared Clip missing ``name``, missing ``url``,
                              with a ``startOffset``/``endOffset`` that is not a
                              non-negative number, or with ``endOffset`` <=
                              ``startOffset``. A malformed node is dropped
                              silently by the crawler.
  P9 cross_page_duration_drift the same video identity is declared with two
                              durations more than --tol-s apart on two pages
                              (e.g. the intro at PT1M30S on index and PT96.71S
                              on videos): the refactor left a stale copy, and
                              every duration-derived law becomes page-dependent.

ADVISORIES (rc-neutral unless --strict-advisories):
  A1 chapter_floor            a joined manifest authors fewer than
                              --min-chapters chapters: one spanning chapter is a
                              no-op for key moments.
  A2 title_drift              a matched pair whose Clip ``name`` and chapter
                              ``title`` differ after whitespace/case folding.
  A3 duration_key_absent      the joined manifest declares no
                              ``clip_duration_s``; P3 is skipped and P4 falls
                              back to the JSON-LD duration alone.
  A4 short_clip_unchaptered   like P1 for a node under --min-chaptered-s (a 12s
                              social hook genuinely needs no chapters).
  A5 unjoinable_video         a VideoObject whose contentUrl/embedUrl yields no
                              identity at all (page URL, empty, non-video), so
                              no manifest could ever join it; P1 is suppressed
                              for it because the join is undecidable, not
                              because chapters exist.

FAIL-CLOSED input law (rc 2): no ``--page-root`` and no ``--page``, or no
``--chapter-root`` and no ``--manifest``; a path that is not a dir/file; zero
VideoObject nodes found; zero manifests found; an unparsable manifest JSON; a
manifest whose ``chapters`` is not a list or holds a non-object; duplicate
manifest identities; --tol-s < 0; --min-chapters < 1; --min-chaptered-s <= 0;
an output path inside a scanned tree.

A JSON file counts as a CHAPTER manifest only when its top level is an object
AND ``chapters`` is a list of objects. ``site/media/videos/manifest.json`` and
``site/media/hooks/hooks.json`` are top-level ARRAYS (media registries, not
timelines) and are skipped by discovery, exactly as W513 draws that line.

Exit codes: 0 clean / 1 findings / 2 input law.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/video-chapter-ld-parity/v1"
LD_RE = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>",
                   re.S | re.I)
CHAPTERS_KEY = "chapters"
DURATION_KEYS = ("clip_duration_s", "duration_s", "clip_duration")
SLUG_KEYS = ("slug", "video", "mp4", "file", "clip")
TIME_ANCHOR_RE = re.compile(r"(?:[?&]t=|#t=|seek_to_second_number)([0-9]+)",
                            re.I)
_ISO_DUR_RE = re.compile(
    r"^P(?:(?P<y>\d+)Y)?(?:(?P<mo>\d+)M)?(?:(?P<w>\d+)W)?"
    r"(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+(?:\.\d+)?)H)?"
    r"(?:(?P<mi>\d+(?:\.\d+)?)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?)?$")
_VIDEO_EXT_RE = re.compile(r"\.(mp4|webm|ogv|mov|m4v|avi|mkv)$", re.I)
_WS_RE = re.compile(r"\s+")

TOL_S_DEFAULT = 0.5
MIN_CHAPTERS_DEFAULT = 2
MIN_CHAPTERED_S_DEFAULT = 25.0


class InputLaw(Exception):
    """Fail-closed usage/IO defect (rc 2)."""


# ------------------------------------------------------------- primitives

def iso_duration_seconds(value: Any) -> Optional[float]:
    """ISO-8601 duration -> seconds; None when absent or unparsable.

    ``PT`` alone, a bare number and a JSON number are all rejected — a node
    whose duration cannot be read must not silently pass P3/P4.
    """
    if not isinstance(value, str):
        return None
    text_value = value.strip().upper()
    if not text_value.startswith("P") or text_value in ("P", "PT"):
        return None
    match = _ISO_DUR_RE.match(text_value)
    if not match:
        return None
    parts = match.groupdict()
    if not any(parts.values()):
        return None
    return (float(parts["h"] or 0) * 3600.0
            + float(parts["mi"] or 0) * 60.0
            + float(parts["s"] or 0)
            + float(parts["d"] or 0) * 86400.0
            + float(parts["w"] or 0) * 604800.0
            + float(parts["mo"] or 0) * 2592000.0
            + float(parts["y"] or 0) * 31536000.0)


def num(value: Any) -> Optional[float]:
    """A JSON number (a bool is NOT a number)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def flat(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def fold(value: str) -> str:
    return _WS_RE.sub(" ", value).strip().casefold()


def _fmt(value: float) -> str:
    return "%g" % value if abs(value - round(value)) < 1e-9 else "%.3f" % value


def identity_from_url(value: Any) -> Optional[str]:
    """Video identity from a URL: the basename stem of a VIDEO file.

    A page URL (``…/watch.html``), a trailing-slash URL or a non-string yields
    None, because none of them names a video file a chapter manifest could be
    about.
    """
    raw = flat(value)
    if not raw:
        return None
    base = re.split(r"[?#]", raw, 1)[0].rsplit("/", 1)[-1]
    if not base or not _VIDEO_EXT_RE.search(base):
        return None
    return fold(_VIDEO_EXT_RE.sub("", base))


def manifest_identity(path: Path, doc: Dict[str, Any]) -> str:
    """Declared slug when present, else the filename stem."""
    for key in SLUG_KEYS:
        value = flat(doc.get(key))
        if value:
            return fold(_VIDEO_EXT_RE.sub("", value))
    return fold(path.stem)


# ---------------------------------------------------------- JSON-LD walk

def types_of(node: Dict[str, Any]) -> List[str]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw.strip().casefold()]
    if isinstance(raw, list):
        return [t.strip().casefold() for t in raw if isinstance(t, str)]
    return []


def collect_video_nodes(doc: Any, out: List[Tuple[Dict[str, Any], str]]) -> None:
    """Append (node, json-pointer) for every VideoObject anywhere in a payload.

    Walks ``@graph``, arrays and nested objects, so a node buried under
    ``mainEntity`` is still seen.
    """
    if isinstance(doc, dict):
        if "videoobject" in types_of(doc):
            out.append((doc, ""))
        for key in sorted(doc.keys()):
            child = doc[key]
            if isinstance(child, (dict, list)):
                before = len(out)
                collect_video_nodes(child, out)
                for idx in range(before, len(out)):
                    node, pointer = out[idx]
                    out[idx] = (node, "/%s%s" % (key, pointer))
    elif isinstance(doc, list):
        for index, child in enumerate(doc):
            before = len(out)
            collect_video_nodes(child, out)
            for idx in range(before, len(out)):
                node, pointer = out[idx]
                out[idx] = (node, "/%d%s" % (index, pointer))


def clips_of(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = node.get("hasPart")
    items = raw if isinstance(raw, list) else [raw]
    return [item for item in items
            if isinstance(item, dict) and "clip" in types_of(item)]


def scan_pages(paths: List[Path], base: Optional[Path]
               ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Every ld+json VideoObject among the given HTML files.

    ``base`` only supplies the report-relative page name; without it the path
    itself is the name, so explicit ``--page`` arguments stay identifiable.
    """
    nodes: List[Dict[str, Any]] = []
    notes: List[str] = []
    for path in sorted(set(paths), key=lambda p: p.as_posix()):
        if not path.is_file():
            notes.append("skipped non-file page %s" % path.as_posix())
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:                                    # pragma: no cover
            notes.append("unreadable page %s: %s" % (path.as_posix(), exc))
            continue
        try:
            rel = path.relative_to(base).as_posix() if base is not None \
                else path.as_posix()
        except ValueError:
            rel = path.as_posix()
        found: List[Tuple[Dict[str, Any], str]] = []
        for block in LD_RE.finditer(raw):
            try:
                doc = json.loads(block.group(1))
            except ValueError:
                notes.append("unparsable ld+json block in %s" % rel)
                continue
            collect_video_nodes(doc, found)
        for index, (node, pointer) in enumerate(found):
            nodes.append({
                "page": rel,
                "index": index,
                "pointer": pointer,
                "name": flat(node.get("name")),
                "content_url": flat(node.get("contentUrl")),
                "embed_url": flat(node.get("embedUrl")),
                "duration_raw": node.get("duration")
                if isinstance(node.get("duration"), str) else None,
                "duration_s": iso_duration_seconds(node.get("duration")),
                "clips": clips_of(node),
            })
    return nodes, notes


# --------------------------------------------------------- chapter files

def audit_chapter_doc(path: Path, doc: Dict[str, Any]) -> Dict[str, Any]:
    duration = None
    for key in DURATION_KEYS:
        value = num(doc.get(key))
        if value is not None:
            duration = value
            break
    chapters: List[Dict[str, Any]] = []
    for index, chapter in enumerate(doc[CHAPTERS_KEY]):
        chapters.append({
            "index": index,
            "start_s": num(chapter.get("start_s", chapter.get("start"))),
            "end_s": num(chapter.get("end_s", chapter.get("end"))),
            "title": flat(chapter.get("title", chapter.get("name"))),
            "id": flat(chapter.get("id", chapter.get("chapter_id"))),
        })
    return {"identity": manifest_identity(path, doc),
            "path": path.as_posix(),
            "declared_duration_s": duration,
            "chapters": chapters,
            "n_chapters": len(chapters)}


def discover_json(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.json") if p.is_file()
                  and ".git" not in p.relative_to(root).parts)


def discover_html(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file()
                  and ".git" not in p.relative_to(root).parts)


def load_manifests(paths: List[Path]) -> Tuple[List[Dict[str, Any]], int,
                                               List[str]]:
    manifests: List[Dict[str, Any]] = []
    skipped = 0
    for path in sorted(set(paths), key=lambda p: p.as_posix()):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InputLaw("cannot parse manifest %s: %s"
                           % (path.as_posix(), exc)) from exc
        if not isinstance(doc, dict) or not isinstance(
                doc.get(CHAPTERS_KEY), list):
            skipped += 1      # media registry / report payload, not a timeline
            continue
        if any(not isinstance(ch, dict) for ch in doc[CHAPTERS_KEY]):
            raise InputLaw("manifest %s has a non-object chapter"
                           % path.as_posix())
        manifests.append(audit_chapter_doc(path, doc))
    return manifests, skipped, []


# ---------------------------------------------------------- clip legality

def audit_clip_shape(clip: Dict[str, Any], origin: str,
                     emit: Callable[..., None]) -> bool:
    """P7/P8 for one declared Clip; True when the offsets are usable."""
    label = flat(clip.get("name")) or "<unnamed clip>"
    start = num(clip.get("startOffset"))
    end = num(clip.get("endOffset"))
    url = flat(clip.get("url"))
    problems: List[str] = []
    if not label:
        problems.append("no name")
    if not url:
        problems.append("no url")
    if start is None or start < 0:
        problems.append("startOffset is not a non-negative number (%r)"
                        % (clip.get("startOffset"),))
    if end is None:
        problems.append("no numeric endOffset (%r)" % (clip.get("endOffset"),))
    elif start is not None and end <= start:
        problems.append("endOffset %r <= startOffset %r"
                        % (clip.get("endOffset"), clip.get("startOffset")))
    if problems:
        emit("P8 clip_field_invalid", "finding", origin,
             "Clip %r: %s" % (label, "; ".join(problems)), clip=label)
        return False
    anchor = TIME_ANCHOR_RE.search(url)
    if anchor is None:
        emit("P7 clip_url_no_time_anchor", "finding", origin,
             "Clip %r url %r carries no t= / #t= time anchor; every documented "
             "Clip example points its url at the clip's start" % (label, url),
             clip=label)
    elif float(anchor.group(1)) != start:
        emit("P7 clip_url_no_time_anchor", "finding", origin,
             "Clip %r url anchors t=%s while startOffset is %s — the SERP link "
             "jumps somewhere else than the node declares"
             % (label, anchor.group(1), _fmt(start)), clip=label)
    return True


# ------------------------------------------------------------------ join

def pair_and_audit(nodes: List[Dict[str, Any]],
                   manifests: List[Dict[str, Any]], *, tol_s: float,
                   min_chapters: int,
                   min_chaptered_s: float) -> Tuple[List[Dict[str, Any]],
                                                    List[Dict[str, Any]],
                                                    Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def emit(law: str, kind: str, origin: str, detail: str, **extra: Any
             ) -> None:
        row: Dict[str, Any] = {"law": law, "kind": kind, "origin": origin,
                              "detail": detail}
        row.update(extra)
        (findings if kind == "finding" else advisories).append(row)

    by_identity: Dict[str, List[Dict[str, Any]]] = {}
    for man in manifests:
        by_identity.setdefault(man["identity"], []).append(man)

    census = {"nodes": len(nodes), "nodes_with_clips": 0,
              "declared_clips": 0, "unjoinable": 0, "joined": 0,
              "manifests": len(manifests)}
    joined_ids: set = set()
    seen: Dict[str, List[Tuple[str, str, float]]] = {}

    for node in nodes:
        origin = "%s#%d" % (node["page"], node["index"])
        identity = identity_from_url(node["content_url"]) \
            or identity_from_url(node["embed_url"])
        census["declared_clips"] += len(node["clips"])
        if node["clips"]:
            census["nodes_with_clips"] += 1
        matches = by_identity.get(identity or "", [])
        if matches:
            joined_ids.update(id(m) for m in matches)
            census["joined"] += 1
        chapters = matches[0] if matches else None
        duration_s = node["duration_s"]
        if identity is not None and duration_s is not None:
            seen.setdefault(identity, []).append(
                (origin, node["duration_raw"], duration_s))

        if identity is None:
            census["unjoinable"] += 1
            emit("A5 unjoinable_video", "advisory", origin,
                 "contentUrl/embedUrl names no video file (%r / %r), so no "
                 "chapter manifest can ever join this node"
                 % (node["content_url"], node["embed_url"]), identity=None)

        if chapters is None and not node["clips"]:
            if duration_s is not None and duration_s < min_chaptered_s:
                emit("A4 short_clip_unchaptered", "advisory", origin,
                     "duration %ss is below the %ss chaptered-class floor; zero "
                     "clips declared (a short social hook needs none)"
                     % (_fmt(duration_s), _fmt(min_chaptered_s)),
                     identity=identity)
            else:
                emit("P1 video_without_chapters", "finding", origin,
                     "zero hasPart Clip nodes and no chapter manifest matches "
                     "%s; declared duration %s%s"
                     % (identity or "<unidentifiable>",
                        node["duration_raw"] or "absent",
                        "" if duration_s is not None
                        else " (unparsable as ISO-8601)"),
                     identity=identity,
                     duration_s=None if duration_s is None
                     else round(duration_s, 3))
            continue

        if chapters is None and node["clips"]:
            emit("P2 manifest_orphan", "finding", origin,
                 "%d Clip node(s) declared but no chapter manifest matches %s — "
                 "the SERP chapters have no authored source of truth"
                 % (len(node["clips"]), identity or "<unidentifiable>"),
                 identity=identity, n=len(node["clips"]))
            for clip in node["clips"]:
                audit_clip_shape(clip, origin, emit)
            continue

        assert chapters is not None
        effective = chapters["declared_duration_s"]
        if effective is None:
            emit("A3 duration_key_absent", "advisory", chapters["path"],
                 "manifest declares no %s; duration parity is skipped and the "
                 "tail is judged against the JSON-LD duration alone"
                 % (DURATION_KEYS[0],), identity=identity)
        elif duration_s is not None and abs(effective - duration_s) > tol_s:
            emit("P3 duration_conflict", "finding", chapters["path"],
                 "manifest %s %.3fs vs VideoObject duration %.3fs (%s): |delta| "
                 "%.3fs exceeds tol %.3fs"
                 % (DURATION_KEYS[0], effective, duration_s,
                    node["duration_raw"], abs(effective - duration_s), tol_s),
                 identity=identity, manifest_s=round(effective, 3),
                 jsonld_s=round(duration_s, 3))

        bound = duration_s if duration_s is not None else effective
        if bound is not None:
            tails = [c["end_s"] for c in chapters["chapters"]
                     if c["end_s"] is not None]
            tails += [num(c.get("endOffset")) for c in node["clips"]]
            usable = [t for t in tails if t is not None]
            if usable and max(usable) > bound + tol_s:
                emit("P4 tail_beyond_duration", "finding", chapters["path"],
                     "largest declared end %ss exceeds the video duration %ss by "
                     "%ss — out-of-range clips are dropped by the crawler"
                     % (_fmt(max(usable)), _fmt(bound),
                        _fmt(max(usable) - bound)),
                     identity=identity, tail_s=round(max(usable), 3),
                     bound_s=round(bound, 3))

        if len(node["clips"]) != chapters["n_chapters"]:
            emit("P5 clip_count_mismatch", "finding", chapters["path"],
                 "VideoObject declares %d Clip node(s) while the manifest authors "
                 "%d chapter(s) — the ?chapter= deep-link surface and the SERP "
                 "surface disagree" % (len(node["clips"]),
                                      chapters["n_chapters"]),
                 identity=identity, n_jsonld=len(node["clips"]),
                 n_manifest=chapters["n_chapters"])
        if chapters["n_chapters"] < min_chapters:
            emit("A1 chapter_floor", "advisory", chapters["path"],
                 "only %d chapter(s) authored (floor %d): a single spanning "
                 "chapter produces no key moments"
                 % (chapters["n_chapters"], min_chapters), identity=identity)

        starts = [c["start_s"] for c in chapters["chapters"]]
        ends = [c["end_s"] for c in chapters["chapters"]]
        for clip in node["clips"]:
            if audit_clip_shape(clip, origin, emit):
                match_offsets(clip, chapters, starts, ends, origin,
                              chapters["path"], tol_s, emit)

    for man in manifests:
        if id(man) not in joined_ids:
            emit("P2 manifest_orphan", "finding", man["path"],
                 "chapter manifest for %r (%d chapter(s), declared duration %s) "
                 "joins no VideoObject in the corpus — chapters exist, nothing "
                 "declares them"
                 % (man["identity"], man["n_chapters"],
                    _fmt(man["declared_duration_s"])
                    if man["declared_duration_s"] is not None else "absent"),
                 identity=man["identity"], n=man["n_chapters"])

    for identity in sorted(seen):
        rows = seen[identity]
        spread = max(r[2] for r in rows) - min(r[2] for r in rows)
        if spread > tol_s:
            emit("P9 cross_page_duration_drift", "finding",
                 rows[0][0],
                 "identity %r declares %d different durations across pages "
                 "(spread %.3fs > tol %.3fs): %s — one video, two lengths, so "
                 "every duration-derived law is page-dependent"
                 % (identity, len({r[1] for r in rows}), spread, tol_s,
                    ", ".join("%s=%s" % (r[0], r[1]) for r in
                              sorted(rows, key=lambda r: (-r[2], r[0])))),
                 identity=identity, spread_s=round(spread, 3),
                 n_pages=len(rows))
    findings.sort(key=lambda r: (r["law"], r["origin"], r["detail"]))
    advisories.sort(key=lambda r: (r["law"], r["origin"], r["detail"]))
    return findings, advisories, census


def match_offsets(clip: Dict[str, Any], chapters: Dict[str, Any],
                  starts: List[Optional[float]],
                  ends: List[Optional[float]], origin: str, man_path: str,
                  tol_s: float, emit: Callable[..., None]) -> None:
    """P6 offset parity + A2 title drift for one legal Clip against its sheet."""
    label = flat(clip.get("name")) or "<unnamed clip>"
    start = num(clip.get("startOffset"))
    end = num(clip.get("endOffset"))
    assert start is not None
    if not any(s is not None and abs(s - start) <= tol_s for s in starts):
        emit("P6 clip_offset_unmatched", "finding", man_path,
             "Clip %r startOffset %s matches no chapter start_s (sheet starts: "
             "%s)" % (label, _fmt(start),
                      ", ".join(_fmt(s) for s in starts if s is not None)
                      or "none"),
             clip=label)
    if end is not None and not any(
            e is not None and abs(e - end) <= tol_s for e in ends):
        emit("P6 clip_offset_unmatched", "finding", man_path,
             "Clip %r endOffset %s matches no chapter end_s (sheet ends: %s)"
             % (label, _fmt(end),
                ", ".join(_fmt(e) for e in ends if e is not None) or "none"),
             clip=label)
    best: Optional[Tuple[float, int]] = None
    for index, s in enumerate(starts):
        if s is None:
            continue
        distance = abs(s - start)
        if distance <= tol_s and (best is None or distance < best[0]):
            best = (distance, index)
    if best is not None:
        authored = flat(chapters["chapters"][best[1]]["title"])
        if fold(clip.get("name", "")) and authored \
                and fold(flat(clip.get("name"))) != fold(authored):
            emit("A2 title_drift", "advisory", man_path,
                 "Clip name %r vs chapter[%d] title %r"
                 % (flat(clip.get("name")), best[1], authored), clip=label)


# ------------------------------------------------------------- payload

def build_payload(page_root: Optional[Path], chapter_root: Optional[Path],
                  explicit_pages: List[Path], explicit_manifests: List[Path], *,
                  tol_s: float, min_chapters: int,
                  min_chaptered_s: float) -> Dict[str, Any]:
    pages = list(explicit_pages)
    if page_root is not None:
        pages += discover_html(page_root)
    nodes, node_notes = scan_pages(pages, page_root)
    paths = list(explicit_manifests)
    if chapter_root is not None:
        paths += discover_json(chapter_root)
    manifests, skipped, man_notes = load_manifests(paths)
    owner: Dict[str, Path] = {}
    for man in manifests:
        prior = owner.get(man["identity"])
        if prior is not None:
            raise InputLaw("duplicate manifest identity %r: %s and %s"
                           % (man["identity"], prior.as_posix(), man["path"]))
        owner[man["identity"]] = Path(man["path"])
    findings, advisories, census = pair_and_audit(
        nodes, manifests, tol_s=tol_s, min_chapters=min_chapters,
        min_chaptered_s=min_chaptered_s)
    by_law: Dict[str, int] = {}
    for row in findings + advisories:
        code = row["law"].split()[0]
        by_law[code] = by_law.get(code, 0) + 1
    return {
        "schema": SCHEMA,
        "inputs": {
            "page_root": page_root.as_posix() if page_root else None,
            "chapter_root": chapter_root.as_posix() if chapter_root else None,
            "explicit_pages": sorted(p.as_posix() for p in explicit_pages),
            "explicit_manifests": sorted(p.as_posix()
                                         for p in explicit_manifests),
            "tol_s": tol_s,
            "min_chapters": min_chapters,
            "min_chaptered_s": min_chaptered_s,
        },
        "census": dict(census, pages=len(pages), json_files=len(
            set(paths)), non_manifest_json=skipped,
            notes=sorted(set(node_notes + man_notes))),
        "videos": [{"page": n["page"], "index": n["index"],
                    "pointer": n["pointer"],
                    "identity": identity_from_url(n["content_url"])
                    or identity_from_url(n["embed_url"]),
                    "name": n["name"], "duration_raw": n["duration_raw"],
                    "duration_s": n["duration_s"],
                    "n_clips": len(n["clips"])} for n in nodes],
        "manifests": [{"path": m["path"], "identity": m["identity"],
                       "declared_duration_s": m["declared_duration_s"],
                       "n_chapters": m["n_chapters"],
                       "chapters": m["chapters"]} for m in manifests],
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
    }


def render_md(payload: Dict[str, Any]) -> str:
    census = payload["census"]
    inputs = payload["inputs"]
    lines = ["# Video/chapter JSON-LD parity audit", ""]
    lines += ["- schema: `%s`" % payload["schema"],
              "- pages scanned: %d · VideoObject nodes: %d · Clip nodes "
              "declared: %d (%d node(s) carry clips) · joined pairs: %d"
              % (census["pages"], census["nodes"], census["declared_clips"],
                 census["nodes_with_clips"], census["joined"]),
              "- chapter manifests: %d of %d json file(s) (%d non-manifest "
              "skipped) · unjoinable nodes: %d"
              % (census["manifests"], census["json_files"],
                 census["non_manifest_json"], census["unjoinable"]),
              "- findings: %d · advisories: %d · tol_s %s · min_chapters %d · "
              "chaptered-class floor %ss"
              % (len(payload["findings"]), len(payload["advisories"]),
                 _fmt(inputs["tol_s"]), inputs["min_chapters"],
                 _fmt(inputs["min_chaptered_s"])), ""]
    if census["notes"]:
        lines += ["## Input notes", ""]
        lines += ["- %s" % note for note in census["notes"]]
        lines.append("")
    if payload["by_law"]:
        lines += ["## By law", "", "|law|count|", "|---|---:|"]
        lines += ["|%s|%d|" % (code, payload["by_law"][code])
                  for code in sorted(payload["by_law"])]
        lines.append("")
    for title, key in (("Findings", "findings"), ("Advisories", "advisories")):
        rows = payload[key]
        lines += ["## %s (%d)" % (title, len(rows)), ""]
        if not rows:
            lines += ["_none_", ""]
            continue
        lines += ["|law|origin|detail|", "|---|---|---|"]
        for row in rows[:400]:
            lines.append("|%s|%s|%s|" % (row["law"], row["origin"],
                                        row["detail"].replace("|", "\\|")))
        lines.append("")
        if len(rows) > 400:
            lines += ["_%d more row(s) in the JSON payload_" % (len(rows) - 400),
                      ""]
    lines += ["## VideoObject corpus", "",
              "|page|video identity|duration|clips|", "|---|---|---|---:|"]
    for video in payload["videos"]:
        lines.append("|%s #%d|%s|%s|%d|"
                     % (video["page"], video["index"],
                        video["identity"] or "—",
                        video["duration_raw"] or "—", video["n_clips"]))
    lines.append("")
    lines += ["## Chapter manifests", "",
              "|manifest|identity|declared duration|chapters|", "|---|---|---|---:|"]
    for man in payload["manifests"]:
        lines.append("|%s|%s|%s|%d|"
                     % (man["path"], man["identity"],
                        _fmt(man["declared_duration_s"])
                        if man["declared_duration_s"] is not None else "—",
                        man["n_chapters"]))
    lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ main

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="VideoObject JSON-LD vs chapter-manifest parity auditor: "
                    "join by video identity, then P1-P8 chapter parity laws.")
    ap.add_argument("--page-root", default=None,
                    help="directory swept for **/*.html JSON-LD pages")
    ap.add_argument("--page", action="append", default=[],
                    help="explicit HTML page (repeatable)")
    ap.add_argument("--chapter-root", default=None,
                    help="directory swept for **/*.json chapter manifests")
    ap.add_argument("--manifest", action="append", default=[],
                    help="explicit chapter manifest (repeatable)")
    ap.add_argument("--tol-s", type=float, default=TOL_S_DEFAULT,
                    help="duration/offset agreement tolerance (default %s)"
                         % TOL_S_DEFAULT)
    ap.add_argument("--min-chapters", type=int, default=MIN_CHAPTERS_DEFAULT,
                    help="A1 chapter-count floor (default %d)"
                         % MIN_CHAPTERS_DEFAULT)
    ap.add_argument("--min-chaptered-s", type=float,
                    default=MIN_CHAPTERED_S_DEFAULT,
                    help="duration at/above which chapters are required "
                         "(default %s, the spec's 30s explainer class)"
                         % MIN_CHAPTERED_S_DEFAULT)
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also set rc 1")
    ap.add_argument("--json", action="store_true", help="JSON on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report")
    ap.add_argument("--json-out", default=None, help="write the JSON payload")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout report")
    args = ap.parse_args(argv)

    try:
        if args.tol_s < 0:
            raise InputLaw("--tol-s must be >= 0")
        if args.min_chapters < 1:
            raise InputLaw("--min-chapters must be >= 1")
        if args.min_chaptered_s <= 0:
            raise InputLaw("--min-chaptered-s must be > 0")
        if not args.page_root and not args.page:
            raise InputLaw("pass --page-root and/or --page")
        if not args.chapter_root and not args.manifest:
            raise InputLaw("pass --chapter-root and/or --manifest")
        page_root = None
        if args.page_root:
            page_root = Path(args.page_root)
            if not page_root.is_dir():
                raise InputLaw("--page-root is not a directory: %s" % page_root)
        chapter_root = None
        if args.chapter_root:
            chapter_root = Path(args.chapter_root)
            if not chapter_root.is_dir():
                raise InputLaw("--chapter-root is not a directory: %s"
                               % chapter_root)
        explicit_pages = [Path(p) for p in args.page]
        for path in explicit_pages:
            if not path.is_file():
                raise InputLaw("--page is not a file: %s" % path)
        explicit_manifests = [Path(p) for p in args.manifest]
        for path in explicit_manifests:
            if not path.is_file():
                raise InputLaw("--manifest is not a file: %s" % path)
        for out_path in (args.md_out, args.json_out):
            if not out_path:
                continue
            candidate = Path(out_path).resolve()
            for root in (page_root, chapter_root):
                if root is not None and root in candidate.parents:
                    raise InputLaw("output path inside a scanned root: %s"
                                   % out_path)
        payload = build_payload(page_root, chapter_root, explicit_pages,
                                explicit_manifests, tol_s=args.tol_s,
                                min_chapters=args.min_chapters,
                                min_chaptered_s=args.min_chaptered_s)
        if payload["census"]["nodes"] == 0:
            raise InputLaw("zero VideoObject nodes in the corpus")
        if payload["census"]["manifests"] == 0:
            raise InputLaw("zero chapter manifests among %d json source(s)"
                           % payload["census"]["json_files"])
    except InputLaw as exc:
        print("input law: %s" % exc, file=sys.stderr)
        return 2

    blob = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(blob, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(blob if args.json else render_md(payload))
    if payload["findings"]:
        return 1
    if args.strict_advisories and payload["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
