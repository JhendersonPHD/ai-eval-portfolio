#!/usr/bin/env python3
"""case_thumb_spec_cli.py — case-study THUMBNAIL manifest spec auditor.

Schema: ``l3-portfolio/case-thumb-spec/v1``

Read-only, pure stdlib, OFFLINE (no network, no clock, no mtime, no RNG),
byte-deterministic (findings sorted by (file, entry, law); JSON via
``json.dumps(sort_keys=True)``). Refuses the protected trees
(``/home/jonathon/ZWork``, ``/home/jonathon/Probate``, ``koopa:/mnt/backup``)
at rc 3 BEFORE any read.

QUESTION IT ANSWERS
  The Portfolio Video Overhaul ships every case study as a card: a
  thumbnail (poster/image) with declared pixel dims, a media file name,
  and a caption line the showcase template paints. Those cards are
  authored as JSON manifests by agents, not humans. Three defects make a
  card ship broken, and today NONE of them is gated at the manifest layer:

  (a) OFF-ASPECT DIMS. A 1280x704 or 1200x675 declaration letterboxes or
      crops inside the 16:9 showcase slot (YouTube thumbnail spec: 16:9,
      1280x720, min width 640; OG cards use the 1.91:1 / 1200x630
      convention) — and an aspect bug declared in the manifest propagates
      into every page that trusts it.

  (b) UNSAFE FILE NAMES. ``Poster Final.png``, ``h3_clip#2.webp``,
      ``../shared/x.jpg`` break static URL routing (space -> %20 or 404
      on naive servers), case-insensitive filesystems, and escape the
      media dir. ON-DISK hygiene is owned elsewhere; the DECLARED STRING
      is the artifact an agent writes first, and nothing gates it today.

  (c) EMPTY CAPTION. A card whose caption/alt/title is absent, whitespace
      or a placeholder ("TBD") renders a bare image in the showcase:
      no text for the viewer, nothing for a screen reader, and
      thumbnailUrl without alt violates the AI-search card spec
      (geodocs: engines attach the image via descriptive alt text).

WHY THIS AXIS — incumbency census (docstrings read 2026-12-29; no sibling
axis is re-graded here):
  ``tools/hook_clip_parity_audit.py`` (W230) owns H1-H5 over ONE file
    (site/media/hooks/hooks.json) with hardcoded 1280x720 / duration 12.0
    / mp4==slug. It is hooks-specific: it cannot be run over a new
    case-study card manifest, reads no caption-text law, and no filename
    charset law.
  ``scripts/check_video_poster_caption_parity.py`` (W179) owns V1/V2
    declared 16:9 parity and C1-C3 caption-FILE (WebVTT) checks — over
    ``site/media/videos/manifest.json`` only. C-laws grade the .vtt
    artifact, never a card's caption STRING; V-laws never see hooks.json
    or og-card JSONs.
  ``scripts/poster_aspect_parity_cli.py`` (W512) opens poster BYTES
    (header probes) plus fallback declarations on the videos manifest;
    the manifest-declared dim pair and the caption string are out of
    scope there by design.
  ``scripts/check_asset_filenames.py`` (et6) walks the FILESYSTEM flagging
    space / non-ASCII / case-collision of real files. A manifest naming
    ``My Poster.PNG`` has no file on disk yet — invisible to a disk walk.
    Declared-string hygiene (K3/K4) is disjoint from disk hygiene.
  ``scripts/deep_dive_link_integrity_cli.py`` (W515) reads hooks.json
    deep_dive ids only. Caption-text laws on card entries: zero owners.
  Terminal question — "does every case-study thumbnail manifest declare
  on-spec aspect, safe names, and a real caption?" — no incumbent answers
  it for ARBITRARY manifests at a CONFIGURABLE ratio target.

CARD SHAPE
  A JSON document is audited when it is a list whose dict entries are
  card-shaped, a dict with a list under entries|cards|items|hooks|
  thumbnails|cases|videos, or a dict with a single card under case_study.
  A card is card-shaped when it carries an id-ish key (slug|title|name)
  AND either a dim pair (width/height, image_width/height,
  poster_width/height, thumb_width/height) or a media-name key
  (mp4|poster|image|thumbnail|thumb|video|src|file). Media names and
  captions are resolved with a per-entry precedence: an explicit
  ``thumbnail``/``poster``/``image`` wins over generic ``src``/``file``.
  A caption is resolved caption > caption_text > alt > alt_text > title
  > name (the first PRESENT key decides; emptiness is graded, absence of
  ALL keys is K5). K3-K5 apply only to entries that DECLARE a media
  name: a metric row (bitrate fixture) paints no card to caption.
  Documents with no card-shaped entries are OUT OF SCOPE: counted in
  files_skipped, never a finding.

LAWS (ERRORs move rc; ADVISORYs move rc only with --strict-advisories)
  K1 aspect_off_target (ERROR)  declared dim pair deviates from
      --target-ratio (default 16:9 = the YouTube/showcase spec; pass
      --target-ratio 1.91:1 for OG-card manifests) by more than
      --tol (0.01, the W179/W324 tolerance). Deviation is relative on the
      float ratio, so 1280x720 scores exactly 0.000% off 16:9.
  K2 dims_unusable      (ERROR)  the manifest DECLARES dims somewhere
      (at least one entry carries a pair) but this entry names media
      with no usable positive-integer pair — unverifiable parity is a
      defect (W179 V4 semantics, card-manifest scope). If NO entry in
      the file carries a pair, that is a site-wide convention, not an
      entry defect: one file-level A1 instead of N errors.
  K3 filename_unsafe    (ERROR)  basename of a declared media string
      contains a codepoint outside the URL unreserved set
      [A-Za-z0-9._-] (RFC 3986 2.3: what needs no percent-encoding
      anywhere) — spaces, #, ?, %, non-ASCII all break static routing.
      A safe-but-uppercase name is advisory A2 (lowercase convention
      keeps checkouts on case-insensitive FS unique).
  K4 path_escape        (ERROR)  declared media string is absolute,
      contains a ``..`` segment, or (with --require-same-dir, default
      on) a directory separator at all: manifest names are siblings of
      the manifest inside the media dir (W230/W512 convention).
  K5 caption_missing    (ERROR)  a media-naming entry has no caption key
      present, or every present candidate is empty/whitespace, or equals
      a placeholder (tbd|todo|placeholder|lorem|...|?|n/a|none|untitled).
  A3 caption_identical_to_slug (ADVISORY)  caption equals the slug:
      "agent-zombie-trace" is not a caption a screen reader can use.

rc 0 clean / 1 findings (errors; with --strict-advisories, advisories too)
   / 2 input error / 3 protected path refused.

GROUNDING (live 2026-12-29, web_search this wave)
  * YouTube thumbnail: 16:9 required aspect, 1280x720 recommended,
    minimum width 640 — no crop/letterbox when the source is 16:9.
    https://www.kapwing.com/resources/youtube-thumbnail-sizes-2025-aspect-ratios-resolution-and-font/
    https://www.thumbnailcreator.com/specs
    https://fixphotolab.com/blog/youtube-thumbnail-size/
  * OG / social card: 1200x630 universal safe size = 1.91:1; AI-search
    card spec wants 1.91:1 OR 16:9, >= 1200x630, and descriptive alt
    text so engines can attach the image.
    https://omegapix.app/blog/og-image-size-guide
    https://geodocs.dev/technical/ai-card-thumbnail-image-spec
  * URL unreserved set ALPHA / DIGIT / "-" / "." / "_" / "~": the only
    bytes that never need percent-encoding. RFC 3986 section 2.3.
    https://datatracker.ietf.org/doc/html/rfc3986#section-2.3
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-thumb-spec/v1"
VERSION = "1.0.0"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")

SEVERITY = {"K1": "error", "K2": "error", "K3": "error", "K4": "error",
            "K5": "error", "A1": "advisory", "A2": "advisory",
            "A3": "advisory"}
NAMES = {"K1": "aspect_off_target", "K2": "dims_unusable",
         "K3": "filename_unsafe", "K4": "path_escape",
         "K5": "caption_missing", "A1": "dims_never_declared",
         "A2": "filename_uppercase", "A3": "caption_identical_to_slug"}
LAW_ORDER = ["K1", "K2", "K3", "K4", "K5", "A1", "A2", "A3"]

LIST_KEYS = ("entries", "cards", "items", "hooks", "thumbnails", "cases",
             "videos")
ID_KEYS = ("slug", "title", "name", "id")
MEDIA_KEYS = ("thumbnail", "thumb", "poster", "image", "mp4", "video",
              "src", "file")
CAPTION_KEYS = ("caption", "caption_text", "alt", "alt_text", "title",
                "name", "description")
DIM_PAIRS = (("width", "height"), ("image_width", "image_height"),
             ("poster_width", "poster_height"), ("thumb_width",
              "thumb_height"), ("w", "h"))
PLACEHOLDERS = {"tbd", "todo", "placeholder", "lorem", "...", "…", "?",
                "n/a", "na", "none", "untitled", "-", "fixme"}
SAFE_RE = re.compile(r"^[A-Za-z0-9._~-]+$")


def parse_ratio(raw):
    """'16:9' / '1.91:1' / bare float -> (num, den) floats; None invalid."""
    if raw is None:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)(?:\s*[:/]\s*(\d+(?:\.\d+)?))?\s*$",
                 str(raw))
    if m is None:
        return None
    num = float(m.group(1))
    den = float(m.group(2) or 1.0)
    if num <= 0 or den <= 0:
        return None
    return num, den


def _f(file, entry, law, detail, **metrics):
    return {"file": file, "entry": entry, "law": law, "name": NAMES[law],
            "severity": SEVERITY[law], "detail": detail,
            "metrics": {k: v for k, v in metrics.items() if v is not None}}


def _q(s, n=48):
    s = str("" if s is None else s)
    return s if len(s) <= n else s[:n - 1] + "\u2026"


def pos_int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 \
        else None


# ---------------------------------------------------------------- reading
def card_shaped(e):
    if not isinstance(e, dict):
        return False
    has_id = any(isinstance(e.get(k), str) and e.get(k).strip()
                 for k in ID_KEYS)
    has_dims = any(pos_int(e.get(a)) and pos_int(e.get(b))
                   for a, b in DIM_PAIRS) or any(
        isinstance(e.get(k), (int, float)) for a, b in DIM_PAIRS
        for k in (a, b))
    has_media = any(isinstance(e.get(k), str) and e.get(k).strip()
                    for k in MEDIA_KEYS)
    return has_id and (has_dims or has_media)


def extract_cards(doc):
    """List of card dicts, or None when the document holds no cards."""
    if isinstance(doc, list):
        objs = [e for e in doc if isinstance(e, dict)]
        cards = [e for e in objs if card_shaped(e)]
        return cards if cards and len(cards) == len(objs) else None
    if not isinstance(doc, dict):
        return None
    for k in LIST_KEYS:
        v = doc.get(k)
        if isinstance(v, list) and v:
            objs = [e for e in v if isinstance(e, dict)]
            if any(card_shaped(e) for e in objs) and len(objs) == len(v):
                return objs
    cs = doc.get("case_study")
    if isinstance(cs, dict) and card_shaped(cs):
        return [cs]
    return None


def entry_label(e, idx):
    for k in ID_KEYS:
        v = e.get(k)
        if isinstance(v, str) and v.strip():
            return _q(v.strip(), 32)
    return f"#{idx}"


def first_media(e):
    for k in MEDIA_KEYS:
        v = e.get(k)
        if isinstance(v, str) and v.strip():
            return k, v
    return None, None


def dim_pair(e):
    for a, b in DIM_PAIRS:
        if a in e or b in e:
            w, h = pos_int(e.get(a)), pos_int(e.get(b))
            if w is not None and h is not None:
                return a, b, w, h
            return a, b, w, h  # partial pair: caller reports unusable
    return None, None, None, None


def caption_of(e):
    for k in CAPTION_KEYS:
        if k in e:
            v = e[k]
            return k, (v if isinstance(v, str) else "")
    return None, None


# -------------------------------------------------------------- grading
def check_name(rel, key, name, idx, cfg, findings):
    """K3/K4/A2 on one declared media string."""
    raw = str(name)
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw):
        # absolute URL (https://cdn/site/og.png): remote hosting is a
        # legitimate card-image convention (og-card spec); only the
        # path's basename is graded for charset safety
        path = raw.split("?", 1)[0].split("#", 1)[0]
        base = path.rstrip("/").split("/")[-1]
        if not base:
            findings.append(_f(rel, idx, "K3",
                f"{key} URL '{_q(raw, 40)}' ends with no file name"))
        elif not SAFE_RE.match(base):
            findings.append(_f(rel, idx, "K3",
                f"{key} URL basename '{_q(base, 40)}' carries "
                "non-unreserved codepoints — percent-encoding territory",
                value=_q(base, 60)))
        elif base != base.lower():
            findings.append(_f(rel, idx, "A2",
                f"{key} URL basename '{_q(base, 40)}' is not lowercase",
                value=_q(base, 60)))
        return
    parts = raw.replace("\\", "/").split("/")
    if any(p == ".." for p in parts):
        findings.append(_f(rel, idx, "K4",
            f"{key} '{_q(raw, 40)}' traverses outside the manifest "
            "directory with '..'", value=_q(raw, 60)))
        return
    if cfg.require_same_dir and any(p not in ("", ".") for p in parts[:-1]):
        findings.append(_f(rel, idx, "K4",
            f"{key} '{_q(raw, 40)}' names a subdirectory; card media are "
            "siblings of the manifest inside the media dir (pass "
            "--allow-subdirs to relax)", value=_q(raw, 60)))
        return
    base = parts[-1]
    if not base:
        findings.append(_f(rel, idx, "K3",
            f"{key} resolves to an empty file name '{_q(raw, 40)}'"))
        return
    if not SAFE_RE.match(base):
        bad = sorted({c for c in base if c not in
                      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-~"})
        findings.append(_f(rel, idx, "K3",
            f"{key} basename '{_q(base, 40)}' carries "
            f"{len(bad)} non-unreserved codepoint(s) "
            f"'{''.join(bad)[:12]}' — needs percent-encoding or breaks "
            "static URLs / case-insensitive checkouts",
            value=_q(base, 60)))
    elif base != base.lower():
        findings.append(_f(rel, idx, "A2",
            f"{key} basename '{_q(base, 40)}' is not lowercase: safe "
            "today, collision-prone against a lowercase twin",
            value=_q(base, 60)))


def check_dims(rel, a, b, w, h, idx, cfg, findings, has_any_pair):
    if w is None or h is None:
        # pair keys are PRESENT (dim_pair returned them) but unusable: an
        # explicit null/0/string declaration is a defect, not a gap
        findings.append(_f(rel, idx, "K2",
            f"{a}/{b} pair is declared but not two positive integers "
            f"(got {w!r}, {h!r}) — parity unverifiable"))
        return
    if w / h > cfg.max_dim or h / w > cfg.max_dim:
        findings.append(_f(rel, idx, "K2",
            f"{a}x{b} = {w}x{h} exceeds sane pixel bounds (ratio "
            f"{w / h:.2f}) — dims unusable"))
        return
    off = abs((w / h) / (cfg.target[0] / cfg.target[1]) - 1.0)
    if off > cfg.tol:
        findings.append(_f(rel, idx, "K1",
            f"declared {w}x{h} = {w / h:.4f} deviates "
            f"{off * 100:.2f}% from target ratio "
            f"{cfg.target[0]:g}:{cfg.target[1]:g} (tol "
            f"{cfg.tol * 100:g}%) — the slot letterboxes or crops",
            ratio=round(w / h, 4), deviation_pct=round(off * 100, 3),
            dims=f"{w}x{h}"))


def check_caption(rel, e, idx, findings):
    key, text = caption_of(e)
    if key is None:
        findings.append(_f(rel, idx, "K5",
            f"card '{entry_label(e, idx)}' carries no caption/alt/title "
            "key at all: the showcase paints a bare image"))
        return
    t = (text or "").strip()
    if not t or t.casefold().strip(".!") in PLACEHOLDERS or t in {
            "…", "..."}:
        findings.append(_f(rel, idx, "K5",
            f"caption field {key} is empty or a placeholder "
            f"('{_q(t, 20)}') — nothing to paint, nothing for a screen "
            "reader", value=_q(t, 60)))
        return
    slug = e.get("slug")
    if isinstance(slug, str) and t.casefold() == slug.casefold():
        findings.append(_f(rel, idx, "A3",
            f"caption equals the slug '{_q(slug, 32)}': an id is not "
            "descriptive alt text", value=_q(t, 60)))


def audit_json(rel, text, cfg):
    try:
        doc = json.loads(text.lstrip("\ufeff"))
    except ValueError as exc:
        return ([], {"file": rel, "entries": 0, "skipped": True,
                     "note": f"not JSON: {exc}"}, [f"{rel}: not JSON"])
    cards = extract_cards(doc)
    if cards is None:
        return ([], {"file": rel, "entries": 0, "skipped": True,
                     "note": "no card-shaped entries"},
                [f"{rel}: not card-shaped"])
    findings = []
    notes = []
    has_any_pair = any(any(a in e or b in e for a, b in DIM_PAIRS)
                       for e in cards)
    if not has_any_pair:
        findings.append(_f(rel, -1, "A1",
            "no entry declares a pixel pair: aspect parity cannot be "
            "graded for this file (site-wide convention, not per-entry)"))
    for idx, e in enumerate(cards):
        a, b, w, h = dim_pair(e)
        key, name = first_media(e)
        if a is None:
            if has_any_pair and name is not None:
                findings.append(_f(rel, idx, "K2",
                    f"entry names media '{_q(name, 32)}' but declares no "
                    "width/height pair — parity unverifiable"))
        else:
            check_dims(rel, a, b, w, h, idx, cfg, findings, has_any_pair)
        if name is None:
            # no thumbnail/video declared: a metric row, not a card the
            # showcase paints — filename and caption laws cannot apply
            continue
        check_name(rel, key, name, idx, cfg, findings)
        check_caption(rel, e, idx, findings)
    findings.sort(key=lambda f: (f["entry"], f["law"]))
    return (findings,
            {"file": rel, "entries": len(cards), "skipped": False,
             "note": None}, notes)


# ------------------------------------------------------------------ sweep
def discover(roots, files):
    out, seen = [], set()
    for root in roots:
        rp = Path(root)
        if not rp.exists():
            continue
        cands = [rp] if rp.is_file() else list(rp.rglob("*"))
        for p in cands:
            if p.is_file() and p.suffix.lower() == ".json":
                k = str(p)
                if k not in seen:
                    seen.add(k)
                    out.append(p)
    for f in files:
        p = Path(f)
        k = str(p)
        if k not in seen:
            seen.add(k)
            out.append(p)
    return sorted(out, key=str)


def _protected(path):
    pp = Path(path)
    p = str(pp.resolve()) if pp.is_absolute() else str(path)
    return any(p == pre or p.startswith(pre + "/") for pre in
               PROTECTED_PREFIXES)


def render_md(doc):
    L = ["# W518 — MM4 case thumbnail spec audit", ""]
    L += [f"Schema `{doc['schema']}`. Files audited {doc['files_audited']} "
          f"(skipped: {doc['files_skipped']}), card entries "
          f"{doc['totals']['entries']}. Target ratio "
          f"{doc['cfg']['target_ratio']}, tolerance "
          f"{doc['cfg']['tol'] * 100:g}%, same-dir "
          f"{'on' if doc['cfg']['require_same_dir'] else 'off'}.", ""]
    L += [f"**Errors {doc['error_count']} | advisories "
          f"{doc['advisory_count']}**.", ""]
    if doc["findings"]:
        L += ["| law | name | sev | file | entry | detail |",
              "|---|---|---|---|---|---|"]
        for f in doc["findings"]:
            detail = f["detail"].replace("|", "\\|")
            L.append(f"| {f['law']} | {f['name']} | {f['severity']} | "
                     f"{f['file']} | {f['entry']} | {detail} |")
        L.append("")
    else:
        L += ["No defects raised. A clean rc certifies only the files "
              "that are actually card-shaped.", ""]
    rows = [r for r in doc["per_file"] if not r["skipped"]]
    if rows:
        L += ["## Files", "", "| file | entries |", "|---|---|"]
        for r in rows:
            L.append(f"| {r['file']} | {r['entries']} |")
        L.append("")
    if doc["notes"]:
        shown = doc["notes"][:20]
        L += ["## Notes", ""] + [f"- {n}" for n in shown]
        if len(doc["notes"]) > len(shown):
            L.append(f"- (+{len(doc['notes']) - len(shown)} more skipped)")
        L.append("")
    L += ["## Law index", ""]
    for law in LAW_ORDER:
        L.append(f"- **{law}** `{NAMES[law]}` — {SEVERITY[law]}")
    L += ["", "## Incumbency (delegated, not re-graded)", "",
          "- hooks.json hard registry/duration/basename law: W230 H1; "
          "caption .vtt files: W179 C1-C3; videos-manifest declared "
          "aspect V1-V4: W179; poster BYTES: W512; on-disk filename "
          "hygiene: et6 check_asset_filenames.", "",
          "## Grounding", ""]
    for url, why in doc["grounding"]:
        L.append(f"- {why}: {url}")
    L.append("")
    return "\n".join(L)


def build(argv=None):
    ap = argparse.ArgumentParser(
        prog="case_thumb_spec_cli",
        description="Audits case-study thumbnail JSON manifests for "
                    "declared-aspect parity, safe file names and "
                    "non-empty captions. Offline, stdlib, deterministic.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory or .json file to scan (rglob *.json)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit manifest paths")
    ap.add_argument("--target-ratio", default="16:9",
                    help="e.g. 16:9 (showcase/YouTube) or 1.91:1 (OG)")
    ap.add_argument("--tol", type=float, default=0.01,
                    help="relative deviation tolerance (default 1%%)")
    ap.add_argument("--max-dim", type=float, default=10.0,
                    help="reject declared ratios beyond this (default 10)")
    ap.add_argument("--allow-subdirs", dest="require_same_dir",
                    action="store_false",
                    help="permit declared names to name subdirectories")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--quiet", action="store_true", help="suppress Markdown")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move rc")
    args = ap.parse_args(argv)

    target = parse_ratio(args.target_ratio)
    if target is None:
        print(f"case_thumb_spec: bad --target-ratio {args.target_ratio!r}",
              file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "bad_target_ratio"}
    if args.tol <= 0 or args.tol >= 1:
        print("case_thumb_spec: --tol must be in (0,1)", file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "bad_tol"}

    roots = list(args.root)
    files = [f for group in args.files for f in (group or [])]
    for p in roots + files:
        if _protected(p):
            print(f"case_thumb_spec: refusing protected path {p}",
                  file=sys.stderr)
            return 3, {"schema": SCHEMA, "error": "protected_path",
                       "path": str(p)}
    if not roots and not files:
        print("case_thumb_spec: pass --root and/or --files",
              file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "no_inputs"}

    cfg = args
    cfg.target = target
    targets = discover(roots, files)
    if not targets:
        print("case_thumb_spec: no .json files under the given roots",
              file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "no_json_files"}
    missing = [str(p) for p in targets
               if not Path(p).exists() or Path(p).is_dir()]
    if missing:
        print("case_thumb_spec: unreadable inputs: " + ", ".join(missing),
              file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "unreadable",
                   "paths": sorted(missing)}

    findings, per_file, notes = [], [], []
    skipped = 0
    for p in targets:
        rel = str(p)
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            notes.append(f"{rel}: unreadable ({exc.strerror})")
            skipped += 1
            per_file.append({"file": rel, "entries": 0, "skipped": True,
                             "note": f"unreadable: {exc.strerror}"})
            continue
        fs, stat, ns = audit_json(rel, text, cfg)
        findings.extend(fs)
        per_file.append(stat)
        notes.extend(ns)
        if stat["skipped"]:
            skipped += 1
    findings.sort(key=lambda f: (f["file"], f["entry"], f["law"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    rc = 1 if (errors or (advisories and args.strict_advisories)) else 0
    doc = {
        "schema": SCHEMA, "version": VERSION, "rc": rc,
        "files_audited": len([r for r in per_file if not r["skipped"]]),
        "files_skipped": skipped,
        "cfg": {"target_ratio": f"{target[0]:g}:{target[1]:g}",
                "tol": args.tol, "max_dim": args.max_dim,
                "require_same_dir": args.require_same_dir},
        "totals": {"entries": sum(r["entries"] for r in per_file),
                   "cards_media": sum(1 for r in per_file
                                       if not r["skipped"])},
        "error_count": errors, "advisory_count": advisories,
        "law_counts": {law: sum(1 for f in findings if f["law"] == law)
                       for law in LAW_ORDER},
        "findings": findings, "per_file": per_file, "notes": sorted(notes),
        "grounding": [
            ("https://www.kapwing.com/resources/youtube-thumbnail-sizes-2025-aspect-ratios-resolution-and-font/",
             "YouTube thumbnails: 16:9, 1280x720, min width 640"),
            ("https://www.thumbnailcreator.com/specs",
             "16:9 required aspect; other ratios crop/letterbox"),
            ("https://omegapix.app/blog/og-image-size-guide",
             "OG card safe size 1200x630 = 1.91:1"),
            ("https://geodocs.dev/technical/ai-card-thumbnail-image-spec",
             "AI-search card spec: 1.91:1 or 16:9, >=1200x630, "
             "descriptive alt text"),
            ("https://datatracker.ietf.org/doc/html/rfc3986#section-2.3",
             "URL unreserved set A-Za-z0-9-._~ never needs encoding"),
        ],
    }
    if args.out:
        Path(args.out).write_text(render_md(doc), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(doc, sort_keys=True,
                                                 indent=1,
                                                 ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    if args.json:
        print(json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False))
    elif not args.quiet:
        print(render_md(doc))
    return rc, doc


def main(argv=None):
    rc, _ = build(argv)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
