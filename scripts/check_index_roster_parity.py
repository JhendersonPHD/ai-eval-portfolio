#!/usr/bin/env python3
"""CI parity check: the 8-tool OSS roster vs the 8 hook clips across the three
discovery indexes — ``site/sitemap.xml``, ``site/llms.txt`` and
``site/media/hooks/hooks.json`` (plus ``site/oss-suite-data.js``).

Wave 238 (2026-12-23). Stdlib-only, read-only, deterministic, fail-closed.

WHY THIS CHECK EXISTS / WHAT IS UNOWNED HERE
    The OSS-tool roster lives in two places that are never joined by any
    existing check: ``site/oss-suite-data.js`` (``__OSS_SUITE__.tools[].id``)
    and ``site/media/hooks/hooks.json`` (one entry per rendered 12 s social
    hook). ``scripts/check_oss_hub_validation.py`` reads the island but never
    the hook registry; ``tools/hook_clip_parity_audit.py`` reads the registry
    but never the island. Nothing cross-checks them, so a tool can gain a hook
    clip (or lose one) with no signal.

    ``site/llms.txt`` is the machine-readable discovery contract for agents
    (llms-txt spec v2.1, https://llmstxt.org/ — an H2 section is a "file list"
    of ``[name](url)`` links to detail pages). ``scripts/refresh_feeds_and_llms.py``
    GENERATES it; NO check ever verifies it. If the OSS tools are absent from
    llms.txt, an agent reading that file never learns they exist — the exact
    defect this wave found live (0 of 8 tool ids mentioned).

    The hook MP4s are only reachable by a crawler through their ``deep_dive``
    landing page (media files themselves are deliberately kept OUT of the
    sitemap — that is ``hook_clip_parity_audit.py`` law H5, owned elsewhere).
    So a hook whose landing page is missing from ``<loc>`` is unindexable.
    Landing-page-in-sitemap is unowned: check_sitemap_sync (W175) compares
    the sitemap to on-disk ``*.html`` only, never to hooks.json.

LAWS (findings — non-zero exit)
    R1 roster_slug_mismatch   Every ``oss-suite-data.js`` tool id has a hook
                              entry whose slug is ``<id>-hook-12s`` and every
                              hook slug maps back to a tool id (bidirectional).
    B1 hook_page_not_in_sitemap  Each hook's ``deep_dive`` landing page (resolved
                              to the site root, where ``../`` correctly lands) is
                              present as a sitemap ``<loc>``.
    B2 hook_page_missing_on_disk  Each hook's ``deep_dive`` landing page exists
                              as a file under the site root.
    N1 tool_absent_from_llms  Each tool id is mentioned somewhere in llms.txt.
    N2 tool_page_absent_from_llms  At least one of a tool's explorer/landing
                              pages is linked (``[name](url)``) in llms.txt.
    N3 llms_html_url_not_in_sitemap  A ``.html`` site URL linked in llms.txt is
                              absent from the sitemap ``<loc>`` set (agents and
                              crawlers must not be pointed at unindexed pages).

ADVISORIES (informational, never fail the run)
    A1 hook_media_in_sitemap_deferred  Media-in-sitemap is owned by
                              ``tools/hook_clip_parity_audit.py`` H5; recorded
                              here only so the surface is named, never a finding.
    A2 roster_count           Tool / hook counts, flagged when != the expected
                              roster width.

EXIT CODES  0 clean · 2 findings · 1 bad input (missing/unparseable source).

NOT OWNED HERE (deliberately): mp4/poster byte parity + disk orphans + embed +
JSON-LD + hook-absence-from-sitemap (``tools/hook_clip_parity_audit.py``);
sitemap-vs-*.html sync (``check_sitemap_sync.py``); ``<video:video>`` blocks
(``check_video_sitemap.py``); island og/canonical (``check_oss_hub_validation.py``);
XML wellformedness / https / unique loc (``check_xml_feeds.py``).
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/index-roster-parity/v1"
SITE_BASE = "https://jonathonhendersonphd.com"
HOOK_SUFFIX = "-hook-12s"
DEFAULT_ROSTER = 8

_ISLAND_PREFIX = re.compile(r"\A\s*window\.__OSS_SUITE__\s*=\s*")
_LOC_RE = re.compile(r"<loc>(.*?)</loc>", re.DOTALL)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)")


class BadInput(Exception):
    """A required discovery source is missing or unparseable."""


# --------------------------------------------------------------------------
# parsing primitives
# --------------------------------------------------------------------------
def load_suite(site_root: Path) -> list[dict[str, Any]]:
    """Return the OSS tool list from ``oss-suite-data.js`` (id + explorer hrefs)."""
    path = site_root / "oss-suite-data.js"
    if not path.is_file():
        raise BadInput(f"missing island: {path}")
    text = path.read_text(encoding="utf-8", errors="replace")
    m = _ISLAND_PREFIX.search(text)
    if not m:
        raise BadInput("island malformed: missing window.__OSS_SUITE__ assignment")
    body = text[m.end():].strip()
    while body.endswith(";"):
        body = body[:-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive
        raise BadInput(f"island JSON unreadable: {exc}") from exc
    tools = data.get("tools")
    if not isinstance(tools, list) or not tools:
        raise BadInput("island malformed: tools[] missing or empty")
    out: list[dict[str, Any]] = []
    for t in tools:
        tid = t.get("id")
        if not isinstance(tid, str) or not tid:
            raise BadInput("island malformed: tool without id")
        pages: list[str] = []
        for ex in t.get("explorers", []) or []:
            href = str(ex.get("href", ""))
            page = href.split("#", 1)[0].strip()
            if page and not page.startswith(("http://", "https://")):
                pages.append(page)
        out.append({"id": tid, "pages": pages})
    return out


def load_hooks(site_root: Path) -> list[dict[str, Any]]:
    """Return hook entries (slug + deep_dive + mp4/poster names) from hooks.json."""
    path = site_root / "media" / "hooks" / "hooks.json"
    if not path.is_file():
        raise BadInput(f"missing hook registry: {path}")
    try:
        entries = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"hook registry unreadable: {exc}") from exc
    if not isinstance(entries, list) or not entries:
        raise BadInput("hook registry malformed: expected a non-empty list")
    out: list[dict[str, Any]] = []
    for e in entries:
        slug = str(e.get("slug", "")).strip()
        if not slug:
            raise BadInput("hook entry without slug")
        out.append(
            {
                "slug": slug,
                "deep_dive": str(e.get("deep_dive", "")).strip(),
                "mp4": str(e.get("mp4", "")).strip(),
                "poster": str(e.get("poster", "")).strip(),
            }
        )
    return out


def load_locs(sitemap: Path) -> set[str]:
    """Return the set of canonical <loc> URLs from sitemap.xml."""
    if not sitemap.is_file():
        raise BadInput(f"missing sitemap: {sitemap}")
    text = sitemap.read_text(encoding="utf-8", errors="replace")
    return {m.strip() for m in _LOC_RE.findall(text) if m.strip()}


def load_llms(site_root: Path) -> tuple[str, list[str]]:
    """Return (raw llms.txt text, list of markdown link URLs)."""
    path = site_root / "llms.txt"
    if not path.is_file():
        raise BadInput(f"missing llms.txt: {path}")
    text = path.read_text(encoding="utf-8", errors="replace")
    return text, [url for _name, url in _MD_LINK_RE.findall(text)]


# --------------------------------------------------------------------------
# normalisation helpers
# --------------------------------------------------------------------------
def loc_paths(locs: set[str]) -> set[str]:
    """Normalise <loc> URLs to site-root-relative paths (no trailing slash)."""
    out: set[str] = set()
    for loc in locs:
        p = loc.strip()
        if p.startswith(SITE_BASE):
            p = p[len(SITE_BASE):]
        elif re.match(r"https?://", p):
            p = "/" + p.split("/", 3)[-1]
        p = p.split("#", 1)[0].split("?", 1)[0].strip()
        p = p.rstrip("/") or "/"
        if not p.startswith("/"):
            p = "/" + p
        out.add(p)
    return out


def link_path(url: str) -> str | None:
    """Site-root-relative path for an llms link, or None for off-site URLs."""
    u = url.strip()
    if u.startswith(SITE_BASE):
        u = u[len(SITE_BASE):]
    elif re.match(r"https?://", u):
        return None  # off-site (github, external docs)
    u = u.split("#", 1)[0].split("?", 1)[0].strip()
    if not u:
        return "/"
    u = u.rstrip("/") or "/"
    if not u.startswith("/"):
        u = "/" + u
    return u


def slug_to_tool_id(slug: str) -> str | None:
    """Derive the tool id from a hook slug, or None if the LAW naming fails."""
    if slug.endswith(HOOK_SUFFIX):
        return slug[: -len(HOOK_SUFFIX)]
    return None


def deep_dive_rel(dd: str) -> str:
    """Resolve a hook deep_dive target to a site-root-relative path.

    ``../foo.html`` in hooks.json is written relative to the registry's own
    location (``site/media/hooks/``), so it lands at the site ROOT, not outside
    it. We normalise any leading ``../`` away and keep just the page name.
    """
    p = dd.strip().split("#", 1)[0].split("?", 1)[0]
    if p.startswith(("http://", "https://")):
        p = link_path(p) or p  # type: ignore[assignment]
    parts = [seg for seg in posixpath.normpath(p).split("/") if seg not in ("", ".", "..")]
    return posixpath.join(*parts) if parts else ""


# --------------------------------------------------------------------------
# the audit
# --------------------------------------------------------------------------
def scan(site_root: Path) -> dict[str, Any]:
    site_root = Path(site_root)
    tools = load_suite(site_root)
    hooks = load_hooks(site_root)
    locs = load_locs(site_root / "sitemap.xml")
    llms_text, llms_links = load_llms(site_root)

    tool_ids = [t["id"] for t in tools]
    tool_set = set(tool_ids)
    hook_slugs = [h["slug"] for h in hooks]
    findings: list[dict[str, Any]] = []
    advisories: list[dict[str, Any]] = []

    def add(law: str, subject: str, detail: str, source: str) -> None:
        findings.append({"law": law, "subject": subject, "detail": detail, "source": source})

    # R1 — roster join (island ids <-> hook slugs), bidirectional.
    hook_tool_ids: set[str] = set()
    for h in hooks:
        derived = slug_to_tool_id(h["slug"])
        if derived is None:
            add("R1", h["slug"],
                f"hook slug does not end in {HOOK_SUFFIX!r}; cannot join to a tool id",
                "media/hooks/hooks.json")
        else:
            if derived in hook_tool_ids:
                add("R1", derived, f"duplicate hook entries map to tool id {derived!r}",
                    "media/hooks/hooks.json")
            hook_tool_ids.add(derived)
            if derived not in tool_set:
                add("R1", h["slug"],
                    f"hook slug maps to tool id {derived!r} absent from oss-suite-data.js",
                    "media/hooks/hooks.json")
    for tid in tool_ids:
        if tid not in hook_tool_ids:
            add("R1", tid,
                f"tool has no hook entry with slug {tid + HOOK_SUFFIX!r}",
                "oss-suite-data.js")

    # B1/B2 — hook deep_dive landing page discoverability.
    loc_set = loc_paths(locs)
    for h in hooks:
        rel = deep_dive_rel(h["deep_dive"])
        if not rel:
            add("B1", h["slug"], "deep_dive target empty", "media/hooks/hooks.json")
            continue
        page = "/" + rel
        if not (site_root / rel).is_file():
            add("B2", h["slug"], f"deep_dive page {page!r} missing on disk",
                "media/hooks/hooks.json")
        if page not in loc_set:
            add("B1", h["slug"],
                f"deep_dive landing page {page!r} absent from sitemap <loc>",
                "media/hooks/hooks.json")

    # N1/N2 — llms.txt tool coverage.
    llms_lower = llms_text.lower()
    llms_paths = {link_path(u) for u in llms_links}
    llms_paths.discard(None)
    llms_paths = {p for p in llms_paths if p}  # type: ignore[assignment]
    for t in tools:
        tid = t["id"]
        if tid.lower() not in llms_lower:
            add("N1", tid, "tool id not mentioned anywhere in llms.txt", "llms.txt")
        page_paths = {"/" + p.lstrip("/") for p in t["pages"]}
        if page_paths and not (page_paths & llms_paths):
            add("N2", tid,
                f"none of tool's landing pages {sorted(page_paths)} are linked in llms.txt",
                "llms.txt")

    # N3 — llms.txt .html URLs must be indexed.
    for url in llms_links:
        p = link_path(url)
        if not p:
            continue
        if p.endswith(".html") and p not in loc_set:
            add("N3", p, "llms.txt links a .html page absent from sitemap <loc>",
                "llms.txt")

    # Advisories.
    if len(tool_ids) != DEFAULT_ROSTER or len(hooks) != DEFAULT_ROSTER:
        advisories.append({"law": "A2",
                           "detail": f"tool count {len(tool_ids)} / hook count "
                                     f"{len(hooks)} (expected {DEFAULT_ROSTER})"})
    hook_media_in_sitemap = [
        h["slug"] for h in hooks
        if h["mp4"] and ("/media/hooks/" + h["mp4"]).rstrip("/") in loc_set
    ]
    if hook_media_in_sitemap:
        advisories.append({"law": "A1",
                           "detail": f"hook media found in sitemap "
                                     f"{hook_media_in_sitemap} — owned by "
                                     f"hook_clip_parity_audit.py H5"})

    findings.sort(key=lambda f: (f["law"], f["source"], f["subject"]))
    advisories.sort(key=lambda a: (a["law"], a["detail"]))

    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "ok": not findings,
        "counts": {
            "tools": len(tool_ids),
            "hooks": len(hooks),
            "locs": len(loc_set),
            "llms_links": len(llms_links),
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "roster": {"tool_ids": sorted(tool_ids), "hook_slugs": sorted(hook_slugs)},
        "by_law": by_law,
        "findings": findings,
        "advisories": advisories,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    c = payload["counts"]
    lines = [
        "# Index roster parity (sitemap.xml / llms.txt / hooks.json)",
        "",
        f"- schema: `{payload['schema']}`",
        f"- result: {'CLEAN' if payload['ok'] else 'FINDINGS'} "
        f"({c['findings']} finding(s), {c['advisories']} advisory(ies))",
        f"- roster: {c['tools']} tools · {c['hooks']} hooks · {c['locs']} sitemap locs "
        f"· {c['llms_links']} llms links",
        "",
    ]
    if payload["by_law"]:
        lines.append("| law | count |")
        lines.append("|---|---|")
        for law in sorted(payload["by_law"]):
            lines.append(f"| {law} | {payload['by_law'][law]} |")
        lines.append("")
    if payload["findings"]:
        lines.append("## Findings")
        lines.append("")
        for f in payload["findings"]:
            lines.append(f"- **{f['law']}** `{f['subject']}` — {f['detail']} "
                         f"<sub>{f['source']}</sub>")
        lines.append("")
    if payload["advisories"]:
        lines.append("## Advisories")
        lines.append("")
        for a in payload["advisories"]:
            lines.append(f"- {a['law']}: {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CI parity: tools/hooks across sitemap.xml, llms.txt, hooks.json")
    here = Path(__file__).resolve().parent
    ap.add_argument("--site", default=str(here.parent / "site"),
                    help="site root (default: <repo>/site)")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--md", action="store_true", help="emit Markdown")
    ap.add_argument("--quiet", action="store_true", help="suppress human summary")
    args = ap.parse_args(argv)

    try:
        payload = scan(Path(args.site))
    except BadInput as exc:
        print(f"index_roster_parity: BAD INPUT — {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif args.md:
        print(render_markdown(payload))
    elif not args.quiet:
        c = payload["counts"]
        status = "CLEAN" if payload["ok"] else f"{c['findings']} FINDING(S)"
        print(f"index_roster_parity: {status} · "
              f"{c['tools']} tools · {c['hooks']} hooks · {c['locs']} locs · "
              f"{c['llms_links']} llms links")
        for f in payload["findings"]:
            print(f"  {f['law']:>3} {f['subject']:28} {f['detail']}")
        for a in payload["advisories"]:
            print(f"   A {a['law']}: {a['detail']}")

    return 0 if payload["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
