#!/usr/bin/env python3
"""og_jsonld_parity_cli.py — Wave 330 (W330): cross-namespace parity between
the OpenGraph/Twitter social-card layer and in-page schema.org
``VideoObject`` JSON-LD, for every public portfolio page.

Read-only, pure stdlib (``html.parser`` + ``json`` + ``re``), offline.
Never writes anything except an optional ``--out`` JSON report.

WHY THIS EXISTS (the dedup proof, greps run 2026-12-25 ~23:20Z):
presence/completeness of ``og:title`` / ``og:description`` / ``og:image`` /
``twitter:card`` / ``canonical`` per public page is already owned three times
over — W248 ``check_social_card_completeness.py`` (C1-C5 sitemap-scoped,
public-only), W293 ``check_open_graph_meta.py`` (all pages), W343
``check_og_twitter_meta.py`` (M1-M4 + fallback). Same-value / card-parity
layers are owned by W170 ``check_og_card_parity.py``, W327
``og_meta_parity_audit_cli.py`` and W258 ``check_social_card_parity.py``;
asset truth by W237/W405; declaration-vs-actual by W326
``social_card_declaration_integrity_cli.py``; canonical integrity by W264.
What NO incumbent pairs is the two layers **against each other on the same
page**: W141 ``check_video_meta_parity.py`` is the only other script that
reads both ``og:video`` and ``VideoObject``, but it pairs the page against
``content/media/manifest.json`` and the video sitemap — never the page's own
meta tags against its own JSON-LD nodes. W163 ``check_videoobject_jsonld.py``
validates node internals only; W425 pairs manifest↔node. The overhaul spec
(PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22) writes BOTH layers per Deep Dive
page, so a page can ship an ``og:video`` pointing at clip A while its
structured data advertises clip B — a contradiction no incumbent flags. That
is this CLI's job.

Rule grounding (fetched 2026-12-25):
* https://ogp.me/ — ``og:video`` is a URL; the video vertical defines
  ``video:duration`` as "integer >=1 … length in seconds" (so
  ``og:video:duration`` content is seconds, not ISO-8601); ``og:image`` is
  "an image URL which should represent your object".
* https://developers.google.com/search/docs/appearance/structured-data/video
  (also cited by W163) — ``VideoObject.duration`` is an ISO 8601 duration
  (``PT1M54S``); ``contentUrl`` must be the video file's actual content
  bytes; ``embedUrl`` is the alternate playback URL; ``thumbnailUrl`` is a
  repeated URL; ``name``/``thumbnailUrl``/``uploadDate`` are required and
  ``name``/``description`` "must use unique text for each video".
* https://developers.google.com/search/docs/appearance/twitter-cards +
  https://developer.x.com/en/docs/x-for-websites/cards/overview/player-card
  — ``twitter:player`` is the player URL for a player card; a duration in
  seconds pairs with it via ``twitter:player:width/height`` style metadata.

LAWS. A page's *declared videos* are the basenames (path only, query and
fragment stripped) of every non-blank ``og:video`` + ``og:video:secure_url``
content. A page's *schema URLs* are the basenames of ``contentUrl`` and
``embedUrl`` of every ``VideoObject`` node found in that page's own
``application/ld+json`` blocks (``@graph`` / arrays / nesting walked).

X1 ``og_video_unpaired``            FINDING (public pages). A declared video
                                    basename matches no schema URL basename
                                    of any VideoObject node on the same page.
                                    Catches the overhaul hazard directly:
                                    markup advertises the 30s clip, search
                                    results rich-result the the 12s hook.
X2 ``video_card_without_schema``    FINDING (public pages). The page declares
                                    ``og:video`` (or ``og:video:secure_url``)
                                    but has ZERO VideoObject nodes — Google
                                    sees no video at all.
X3 ``duration_conflict``            FINDING (public pages). The page has a
                                    parseable ``og:video:duration`` integer
                                    seconds AND a VideoObject node with a
                                    parseable ISO-8601 ``duration``; the two
                                    seconds values differ. Dormant today
                                    (0 pages carry og:video:duration — live
                                    grep 2026-12-25), armed for the overhaul.
X4 ``poster_stale``                 ADVISORY. A page declares ``og:image``
                                    and has VideoObject nodes whose
                                    ``thumbnailUrl`` values are non-blank;
                                    no thumbnail basename equals the
                                    og:image basename. Deliberately not a
                                    finding: the branded social card PNG is
                                    a design choice, and W326 already
                                    audits og:image declaration truth.
TAXIS ``twitter_player_census``     CENSUS ONLY (counted, never flagged):
                                    pages with ``twitter:player`` — today 0
                                    site-wide; a player rollout must not
                                    silently desync from ``embedUrl``.

DELIBERATE NON-LAWS (documented so waves don't re-list them):
* og:title vs node ``name`` / og:description vs node ``description``
  equality — Google REQUIRES unique per-video schema text while social copy
  is written for feeds; forcing equality fights the platform guidance.
* canonical vs ``og:url``/``@id`` identity — owned by W327 (P-laws) and
  W328; ``link[rel=canonical]`` presence — W248 C5 / W293 / W264.
* sitemap↔file membership — W175; ``og:image`` asset bytes — W237/W405.

SCOPE. A page is PUBLIC iff a sitemap ``<loc>`` resolves to its file
(same rule as W248 S0: ``/`` -> ``index.html``, any http(s) host, path
only; ``unmapped_locs`` left to W175). All files under ``--site`` are
censused; X1-X4 findings are emitted for PUBLIC pages only — drafts and
``_build``/``node_modules`` trees never fire a law. No sitemap file: every
``.html`` not under a dot-dir / ``_build`` / ``node_modules`` is public and
``sitemap_present`` records the fallback.

EXIT CODES.
    0  clean (no findings; advisories tolerated without --strict)
    1  one or more findings (or advisories, under --strict)
    2  usage: root missing / zero pages / --out inside the audited tree
    3  banned root (/home/jonathon/ZWork, /home/jonathon/Probate)

USAGE.
    python3 scripts/og_jsonld_parity_cli.py --site site \
        --sitemap site/sitemap.xml [--out /tmp/w330.json] [--strict]
"""
import argparse
import json
import posixpath
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/og-jsonld-parity/v1"
DEFAULT_SITE = Path("site")
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
SKIP_DIR_PARTS = ("node_modules", "_build", ".git", ".astro")
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)
ISO_DUR_RE = re.compile(
    r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$",
    re.I,
)
_URL_META = ("og:video", "og:video:secure_url")


def _basename(url: str) -> str:
    """Path basename of a URL/relative path, query + fragment stripped,
    lower-cased for comparison; '' for blank/anchor-less values."""
    u = str(url or "").strip()
    if not u:
        return ""
    u = u.split("#", 1)[0].split("?", 1)[0]
    tail = posixpath.basename(u.rstrip("/"))
    return tail.lower()


def _iso_seconds(value: Any) -> Optional[int]:
    """ISO-8601 duration -> whole seconds (floor); None if unparseable or
    a zero-length shell like ``P`` / ``PT`` with no digits."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    m = ISO_DUR_RE.match(text)
    if not m or not re.search(r"\d", text):
        return None
    d, h, mi, s = m.groups()
    total = (int(d or 0) * 86400 + int(h or 0) * 3600 + int(mi or 0) * 60)
    return total + int(float(s or 0))


def _meta_key(props: Dict[str, str]) -> str:
    return (props.get("property") or props.get("name") or "").strip().lower()


class PageParser(HTMLParser):
    """One pass per page: og/twitter meta pairs (never inside scripts) plus
    VideoObject nodes from every parseable application/ld+json block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: Dict[str, List[str]] = {}
        self.vnodes: List[Dict[str, Any]] = []
        self._in_json = False
        self._buf: List[str] = []

    def _add(self, key: str, value: str) -> None:
        self.meta.setdefault(key, []).append(value)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        d = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script":
            self._in_json = d.get("type", "").lower() == "application/ld+json"
            self._buf = []
            return
        if self._in_json:
            return
        if tag in ("meta", "link"):
            key = _meta_key(d)
            if key.startswith("og:") or key.startswith("twitter:"):
                self._add(key, d.get("content", ""))

    def handle_data(self, data: str) -> None:
        if self._in_json:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "script" or not self._in_json:
            return
        self._in_json = False
        try:
            doc = json.loads("".join(self._buf))
        except Exception:
            return  # malformed node JSON belongs to W163, not this audit
        self._collect(doc)

    def _collect(self, node: Any) -> None:
        if isinstance(node, dict):
            ty = node.get("@type")
            types = [ty] if isinstance(ty, str) else (ty if isinstance(ty, list) else [])
            if any(isinstance(t, str) and t.strip().lower() == "videoobject" for t in types):
                self.vnodes.append(node)
            for value in node.values():
                self._collect(value)
        elif isinstance(node, list):
            for value in node:
                self._collect(value)


def sitemap_public(site: Path, sitemap: Path) -> Tuple[Optional[Set[str]], int]:
    """Set of site-relative POSIX paths a sitemap loc resolves to, or None
    when no sitemap file exists (fallback: every kept .html is public)."""
    if not sitemap.is_file():
        return None, 0
    locs = set(LOC_RE.findall(sitemap.read_text(encoding="utf-8", errors="replace")))
    public: Set[str] = set()
    unmapped = 0
    for loc in locs:
        m = re.match(r"^https?://[^/]+/(.*)$", loc)
        if not m:
            unmapped += 1
            continue
        rel = m.group(1).split("#", 1)[0].split("?", 1)[0]
        if rel == "" or rel.endswith("/"):
            rel += "index.html"
        if (site / rel).is_file():
            public.add(rel)
        else:
            unmapped += 1  # staleness is W175's stale_sitemap_url law
    return public, unmapped


def iter_pages(site: Path) -> List[Path]:
    pages = []
    for f in site.rglob("*.html"):
        rel = f.relative_to(site).as_posix()
        parts = set(Path(rel).parts)
        if parts & set(SKIP_DIR_PARTS) or any(p.startswith(".") for p in Path(rel).parts[:-1]):
            continue
        pages.append(f)
    return sorted(pages)


def node_urls(node: Dict[str, Any], keys: Tuple[str, ...]) -> List[str]:
    out = []
    for key in keys:
        val = node.get(key)
        vals = val if isinstance(val, list) else [val]
        for v in vals:
            if isinstance(v, str) and v.strip():
                out.append(v.strip())
    return out


def audit_page(parser: PageParser) -> Tuple[List[Dict[str, Any]], Dict[str, bool]]:
    """Law evaluation for one parsed page (public-scoping done by caller)."""
    findings: List[Dict[str, Any]] = []
    declared: Dict[str, int] = {}  # basename -> line-free ordinal, sorted later
    for key in _URL_META:
        for raw in parser.meta.get(key, []):
            bn = _basename(raw)
            if bn:
                declared[bn] = len(declared)
    schema_urls = {_basename(u) for n in parser.vnodes for u in node_urls(n, ("contentUrl", "embedUrl"))}
    schema_urls.discard("")
    posters = {_basename(u) for n in parser.vnodes for u in node_urls(n, ("thumbnailUrl",))}
    posters.discard("")

    flags = {
        "has_og_video": bool(declared),
        "has_video_nodes": bool(parser.vnodes),
        "has_og_image": any(_basename(v) for v in parser.meta.get("og:image", [])),
        "has_twitter_player": any(v.strip() for v in parser.meta.get("twitter:player", [])),
        "has_og_video_duration": False,
        "twitter_player_count": sum(1 for v in parser.meta.get("twitter:player", []) if v.strip()),
        "declared_videos": len(declared),
        "video_nodes": len(parser.vnodes),
    }

    if flags["has_og_video"] and not parser.vnodes:
        findings.append({"law": "X2", "code": "video_card_without_schema",
                         "detail": f"{len(declared)} declared video(s), 0 VideoObject nodes"})
    for bn in sorted(declared):
        if parser.vnodes and bn not in schema_urls:
            findings.append({"law": "X1", "code": "og_video_unpaired",
                             "detail": f"og:video basename {bn} matches no VideoObject contentUrl/embedUrl on this page"})

    durations = []
    for raw in parser.meta.get("og:video:duration", []):
        raw = raw.strip()
        if re.fullmatch(r"\d+", raw) and int(raw) >= 1:
            durations.append(int(raw))
    if durations:
        flags["has_og_video_duration"] = True
        node_secs = []
        for n in parser.vnodes:
            secs = _iso_seconds(n.get("duration"))
            if secs is not None:
                node_secs.append(secs)
        if node_secs:
            lo, hi = min(node_secs), max(node_secs)
            for d in sorted(set(durations)):
                if not (lo <= d <= hi):
                    findings.append({"law": "X3", "code": "duration_conflict",
                                     "detail": f"og:video:duration {d}s outside node durations {sorted(set(node_secs))}s"})

    og_images = {_basename(v) for v in parser.meta.get("og:image", [])}
    og_images.discard("")
    if flags["has_og_image"] and parser.vnodes and posters and not (og_images & posters):
        findings.append({"law": "X4", "code": "poster_stale", "severity": "advisory",
                         "detail": "og:image basename matches no VideoObject thumbnailUrl (branded card? OK)"})
    return findings, flags


def audit(site: Path, sitemap_path: Path, strict: bool) -> Dict[str, Any]:
    public, unmapped_locs = sitemap_public(site, sitemap_path)
    pages = iter_pages(site)
    all_findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {"pages_scanned": len(pages), "public_pages": 0, "draft_pages": 0,
              "pages_with_og_video": 0, "pages_with_video_nodes": 0, "pages_with_both": 0,
              "pages_with_og_video_duration": 0, "pages_with_twitter_player": 0,
              "twitter_player_tags": 0, "declared_videos_public": 0, "video_nodes_public": 0}
    for f in pages:
        rel = f.relative_to(site).as_posix()
        if public is not None and rel not in public:
            census["draft_pages"] += 1  # drafts never fire a law (W248 S0 scope)
            continue
        parser = PageParser()
        try:
            parser.feed(f.read_text(encoding="utf-8", errors="replace"))
            parser.close()
        except Exception as exc:  # unreadable page: report it, never crash
            all_findings.append({"page": rel, "law": "-", "code": "page_unreadable",
                                 "detail": f"{type(exc).__name__}: {exc}"})
            continue
        findings, flags = audit_page(parser)
        census["public_pages"] += 1
        census["pages_with_og_video"] += int(flags["has_og_video"])
        census["pages_with_video_nodes"] += int(flags["has_video_nodes"])
        census["pages_with_both"] += int(flags["has_og_video"] and flags["has_video_nodes"])
        census["pages_with_og_video_duration"] += int(flags["has_og_video_duration"])
        census["pages_with_twitter_player"] += int(flags["has_twitter_player"])
        census["twitter_player_tags"] += flags["twitter_player_count"]
        census["declared_videos_public"] += flags["declared_videos"]
        census["video_nodes_public"] += flags["video_nodes"]
        for item in findings:
            row = {"page": rel, **item}
            (advisories if item.get("severity") == "advisory" else all_findings).append(row)
    all_findings.sort(key=lambda r: (r["page"], r.get("law", ""), r["code"]))
    advisories.sort(key=lambda r: (r["page"], r.get("law", ""), r["code"]))
    blocking = list(all_findings)
    emitted = blocking + (advisories if strict else [])
    return {
        "schema": SCHEMA,
        "site": str(site),
        "sitemap_present": public is not None,
        "unmapped_locs": unmapped_locs,
        "strict": strict,
        "census": census,
        "findings": emitted,
        "advisories": advisories,
        "summary": {
            "blocking": len(blocking),
            "advisory": len(advisories),
            "advisories_emitted": bool(strict),
            "rc": 1 if emitted else 0,
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="og: video-card <-> VideoObject in-page parity (W330)")
    ap.add_argument("--site", default=str(DEFAULT_SITE), help="HTML root to audit (default: site)")
    ap.add_argument("--sitemap", default="", help="sitemap.xml (default: <site>/sitemap.xml)")
    ap.add_argument("--out", default="", help="optional JSON report path (must be outside --site)")
    ap.add_argument("--strict", action="store_true", help="advisories also set rc=1")
    ap.add_argument("--quiet", action="store_true", help="one-line summary instead of per-finding rows")
    args = ap.parse_args(argv)

    site = Path(args.site)
    resolved = str(site.resolve())
    for banned in BANNED_TREES:
        if resolved == banned or resolved.startswith(banned + "/"):
            print(f"banned tree refused (historical record): {banned}", file=sys.stderr)
            return 3  # before the existence check: refuse even a missing path
    if not site.is_dir():
        print(f"usage: site root is not a directory: {site}", file=sys.stderr)
        return 2
    if not iter_pages(site):
        print(f"usage: no .html pages under {site}", file=sys.stderr)
        return 2
    sitemap_path = Path(args.sitemap) if args.sitemap else site / "sitemap.xml"
    if args.out:
        out = Path(args.out)
        if resolved == str(out.parent.resolve()) or out.resolve().is_relative_to(site.resolve()):
            print("usage: --out must live outside the audited tree", file=sys.stderr)
            return 2

    report = audit(site, sitemap_path, args.strict)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                       encoding="utf-8")
    if args.quiet:
        c = report["census"]
        print(f"W330 rc={report['summary']['rc']} findings={report['summary']['blocking']} "
              f"advisories={report['summary']['advisory']} public={c['public_pages']} "
              f"ogvideo={c['pages_with_og_video']} nodes={c['pages_with_video_nodes']} "
              f"both={c['pages_with_both']} player={c['pages_with_twitter_player']} "
              f"sitemap={report['sitemap_present']}")
    else:
        for row in report["findings"]:
            print(f"{row.get('law','?'):>3} {row['code']:<28} {row['page']}  {row['detail']}")
        for row in report["advisories"]:
            print(f"ADV {row['law']} {row['code']:<28} {row['page']}  {row['detail']}")
        if not report["findings"] and not report["advisories"]:
            print("W330 clean: every public og:video declaration is paired with a matching "
                  "VideoObject URL on its own page.")
    return report["summary"]["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
