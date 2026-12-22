#!/usr/bin/env python3
"""video_asset_validator.py — video-asset manifest validator & broken-link HTML report.

Wave 350 (2026-12-22). Pure-Python stdlib CLI that scans every ``<video>`` element's
``poster`` attribute and its ``<source>``/``src`` children in ``site/index.html`` and
``site/case-studies/*.html``, resolves each referenced asset against the disk AND
against ``site/media/videos/manifest.json``, and emits a crisp self-contained HTML
audit table. This is the automation behind the acceptance gate in
``PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md`` (L76):

    "No broken assets: site/media/videos/manifest.json matches every <video> and
     poster on disk; zero 404s."

Per-asset checks
----------------
- ``on_disk``      the resolved path exists on disk (the zero-404s law).
- ``in_manifest``  the resolved path equals a manifest entry's ``mp4``/``poster``
                   file resolved under the manifest's own directory (path-exact, so
                   two same-named files in different dirs never cross-match).
- ``manifest_scope`` the asset lives under ``media/videos/`` — the manifest's domain.
                   Assets elsewhere (e.g. the top-level ``media/reel-poster.webp``
                   demo-reel poster) are disk-checked but manifest-EXEMPT.
- ``unmanifested`` a ``media/videos/`` asset that is NOT listed in the manifest
                   (a finding: the manifest drifted behind the page).
- ``stale``        a manifest entry whose ``mp4``/``poster`` file is missing on disk
                   (a finding: the manifest lists a file that 404s).

``<video>`` source extraction handles BOTH idioms in the tree: a ``src`` attribute
directly on ``<video>`` and one or more ``<source src=...>`` children (the form the
live index.html uses). Self-closing ``<video .../>`` is handled by HTMLParser's
default startendtag -> starttag+endtag routing.

Exit codes: ``0`` clean, ``2`` findings (broken / unmanifested / stale).

Stdlib only, no network, hermetic. Conventions follow tools/audit_summary_sheet_html.py
(SCHEMA id, ``Fail``, ``esc``, obsidian house palette, ``render() -> (html, payload)``,
``main(argv) -> int``).
"""

from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCHEMA = "l3-portfolio/video-asset-validator/v1"

DEFAULT_SITE = Path(__file__).resolve().parents[1] / "site"
DEFAULT_MANIFEST = DEFAULT_SITE / "media" / "videos" / "manifest.json"

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"
C_AMBER = "#fbbf24"

# Status vocabulary (fixed order, worst first for the summary).
STATUS_BROKEN = "broken"          # referenced file 404s on disk
STATUS_UNMANIFESTED = "unmanifested"  # media/videos/ asset absent from manifest
STATUS_OK = "ok"                  # on disk + (manifested OR manifest-exempt)


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.detail = detail


def esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# --------------------------------------------------------------------------- html

class _VideoParser(HTMLParser):
    """Collect ``<video>`` records: poster attr + every src (attr and <source>)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos: List[Dict[str, Any]] = []
        self._cur: Optional[Dict[str, Any]] = None

    def _flush(self) -> None:
        if self._cur is not None:
            self.videos.append(self._cur)
            self._cur = None

    def handle_starttag(self, tag: str, attrs: Sequence[tuple]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "video":
            self._flush()  # tolerate a malformed unclosed <video> before this one
            self._cur = {"poster": a.get("poster", ""), "src": a.get("src", ""), "sources": []}
        elif tag == "source" and self._cur is not None:
            s = a.get("src", "")
            if s:
                self._cur["sources"].append(s)

    def handle_endtag(self, tag: str) -> None:
        if tag == "video":
            self._flush()

    def close(self) -> None:
        super().close()
        self._flush()  # a trailing unclosed <video> at EOF


def extract_videos(html: str) -> List[Dict[str, Any]]:
    p = _VideoParser()
    p.feed(html)
    p.close()
    return p.videos


# --------------------------------------------------------------------------- manifest

def load_manifest(manifest_path: Path) -> List[Dict[str, Any]]:
    """Load the video manifest. Returns [] for a missing/empty manifest (not an error —
    a site with no 30s explainers yet legitimately has an empty/absent manifest)."""
    if not manifest_path.is_file():
        return []
    raw = manifest_path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:  # pragma: no cover - malformed manifest
        raise Fail("manifest_json", f"{manifest_path.name}: {e}") from e
    if not isinstance(data, list):
        raise Fail("manifest_shape", f"{manifest_path.name}: expected a JSON array of video objects")
    return [d for d in data if isinstance(d, dict)]


# --------------------------------------------------------------------------- audit

def resolve_pages(site: Path) -> List[Path]:
    """The mission surface: site/index.html + site/case-studies/*.html (existing only)."""
    pages: List[Path] = []
    idx = site / "index.html"
    if idx.is_file():
        pages.append(idx)
    cs = site / "case-studies"
    if cs.is_dir():
        pages.extend(sorted(p for p in cs.glob("*.html") if p.is_file()))
    return pages


def _asset_status(
    *,
    resolved: Path,
    on_disk: bool,
    in_manifest: bool,
    manifest_scope: bool,
) -> str:
    if not on_disk:
        return STATUS_BROKEN
    if manifest_scope and not in_manifest:
        return STATUS_UNMANIFESTED
    return STATUS_OK


def audit(
    site: Path,
    manifest_path: Optional[Path] = None,
    pages: Optional[Sequence[Path]] = None,
) -> Dict[str, Any]:
    """Run the full audit. Returns a payload dict (assets, manifest rows, findings)."""
    site = Path(site)
    manifest_path = Path(manifest_path) if manifest_path else (site / "media" / "videos" / "manifest.json")
    manifest_dir = manifest_path.parent
    manifest_dir_res = manifest_dir.resolve()
    entries = load_manifest(manifest_path)

    # Path-exact set of manifest-covered files (mp4 + poster of every entry).
    manifest_files: set = set()
    for e in entries:
        for field in ("mp4", "poster"):
            fn = e.get(field)
            if isinstance(fn, str) and fn.strip():
                manifest_files.add((manifest_dir / fn.strip()).resolve())

    if pages is None:
        pages = resolve_pages(site)

    assets: List[Dict[str, Any]] = []
    for page in pages:
        page = Path(page)
        page_dir = page.parent
        try:
            html = page.read_text(encoding="utf-8")
        except OSError as e:  # pragma: no cover - unreadable page
            raise Fail("page_read", f"{page.name}: {e}") from e
        for v in extract_videos(html):
            poster = (v.get("poster") or "").strip()
            srcs: List[str] = []
            own = (v.get("src") or "").strip()
            if own:
                srcs.append(own)
            srcs.extend(s.strip() for s in v.get("sources", []) if s and s.strip())
            for attr, rel in (("poster", poster), * (("src", s) for s in srcs)):
                if not rel:
                    continue
                resolved = (page_dir / rel).resolve()
                on_disk = resolved.exists()
                in_manifest = resolved in manifest_files
                manifest_scope = resolved.is_relative_to(manifest_dir_res)
                assets.append(
                    {
                        "page": str(page.relative_to(site)) if page.is_relative_to(site) else page.name,
                        "attr": attr,
                        "rel": rel,
                        "resolved": str(resolved),
                        "on_disk": on_disk,
                        "in_manifest": in_manifest,
                        "manifest_scope": manifest_scope,
                        "status": _asset_status(
                            resolved=resolved,
                            on_disk=on_disk,
                            in_manifest=in_manifest,
                            manifest_scope=manifest_scope,
                        ),
                    }
                )

    # Manifest staleness + unused-entry detection.
    referenced = {a["resolved"] for a in assets}
    manifest_rows: List[Dict[str, Any]] = []
    for e in entries:
        slug = e.get("slug") or "(no slug)"
        for field in ("mp4", "poster"):
            fn = e.get(field)
            if not (isinstance(fn, str) and fn.strip()):
                continue
            fn = fn.strip()
            resolved = (manifest_dir / fn).resolve()
            manifest_rows.append(
                {
                    "slug": slug,
                    "field": field,
                    "file": fn,
                    "on_disk": resolved.exists(),
                    "referenced": str(resolved) in referenced,
                }
            )

    findings: List[str] = []
    for a in assets:
        if a["status"] == STATUS_BROKEN:
            findings.append(f"broken: {a['page']} {a['attr']}={a['rel']} not on disk")
        elif a["status"] == STATUS_UNMANIFESTED:
            findings.append(f"unmanifested: {a['page']} {a['attr']}={a['rel']} (media/videos/ asset absent from manifest)")
    for m in manifest_rows:
        if not m["on_disk"]:
            findings.append(f"stale: manifest '{m['slug']}' {m['field']}={m['file']} missing on disk")

    counts = {
        "pages_scanned": len(list(pages)),
        "videos": sum(1 for _ in assets) and len({(a["page"], a["rel"], a["attr"]) for a in assets}),
        "assets": len(assets),
        "on_disk": sum(1 for a in assets if a["on_disk"]),
        "in_manifest": sum(1 for a in assets if a["in_manifest"]),
        "manifest_exempt": sum(1 for a in assets if not a["manifest_scope"]),
        "broken": sum(1 for a in assets if a["status"] == STATUS_BROKEN),
        "unmanifested": sum(1 for a in assets if a["status"] == STATUS_UNMANIFESTED),
        "manifest_entries": len(entries),
        "stale_manifest": sum(1 for m in manifest_rows if not m["on_disk"]),
        "findings": len(findings),
    }
    rc = 2 if (counts["broken"] or counts["unmanifested"] or counts["stale_manifest"]) else 0
    return {
        "schema": SCHEMA,
        "site": str(site),
        "manifest": str(manifest_path),
        "assets": assets,
        "manifest_rows": manifest_rows,
        "findings": findings,
        "counts": counts,
        "rc": rc,
    }


# --------------------------------------------------------------------------- render

_STYLE = (
    "body{background:%(bg)s;color:%(text)s;font:15px/1.5 ui-sans-serif,system-ui,sans-serif;margin:0;padding:28px}"
    "h1{font-size:20px;margin:0 0 4px}.sub{color:%(muted)s;font-size:13px;margin:0 0 18px}"
    ".grid{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 20px}"
    ".card{background:%(card)s;border:1px solid %(line)s;border-radius:12px;padding:12px 16px;min-width:120px}"
    ".card .k{color:%(muted)s;font-size:11px;letter-spacing:.06em;text-transform:uppercase}"
    ".card .v{font-size:22px;font-weight:700;margin-top:2px}"
    ".ok{color:%(pass)s}.warn{color:%(amber)s}.bad{color:%(warn)s}.dim{color:%(dim)s}"
    "table{border-collapse:collapse;width:100%%;background:%(card)s;border:1px solid %(line)s;border-radius:12px;overflow:hidden}"
    "th,td{text-align:left;padding:8px 12px;border-bottom:1px solid %(line)s;font-size:13px}"
    "th{color:%(muted)s;font-weight:600;text-transform:uppercase;letter-spacing:.05em;font-size:11px}"
    "td.mono,th.mono{font-family:ui-monospace,monospace;font-size:12px}"
    "h2{font-size:15px;margin:26px 0 8px;color:%(obs)s}"
    "tr:last-child td{border-bottom:none}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT, "muted": C_MUTED,
    "dim": C_DIM, "pass": C_PASS, "warn": C_WARN, "amber": C_AMBER, "obs": C_OBSIDIAN,
}


def _yn(val: bool, yes: str = "&#10003;", no: str = "&#10007;") -> str:
    return f'<span class="{"ok" if val else "bad"}">{yes if val else no}</span>'


def render(result: Dict[str, Any]) -> str:
    c = result["counts"]
    parts: List[str] = []
    parts.append("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">")
    parts.append("<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">")
    parts.append("<title>Video asset manifest audit</title>")
    parts.append(f"<style>{_STYLE}</style></head><body>")
    parts.append("<h1>Video asset &amp; manifest audit</h1>")
    parts.append(
        f'<p class="sub">{esc(result["schema"])} &middot; site={esc(result["site"])} '
        f'&middot; manifest={esc(result["manifest"])}</p>'
    )

    # Summary cards.
    verdict = ("ok", "CLEAN") if result["rc"] == 0 else ("bad", f'{c["findings"]} FINDING(S)')
    cards = [
        ("Pages scanned", str(c["pages_scanned"]), "text"),
        ("Assets checked", str(c["assets"]), "text"),
        ("On disk", f'{c["on_disk"]}/{c["assets"]}', "ok" if c["on_disk"] == c["assets"] else "bad"),
        ("In manifest", str(c["in_manifest"]), "text"),
        ("Manifest-exempt", str(c["manifest_exempt"]), "dim"),
        ("Broken (404)", str(c["broken"]), "ok" if c["broken"] == 0 else "bad"),
        ("Unmanifested", str(c["unmanifested"]), "ok" if c["unmanifested"] == 0 else "warn"),
        ("Stale manifest", str(c["stale_manifest"]), "ok" if c["stale_manifest"] == 0 else "warn"),
        ("Verdict", verdict[1], verdict[0]),
    ]
    parts.append('<div class="grid">')
    for k, v, cls in cards:
        parts.append(f'<div class="card"><div class="k">{esc(k)}</div><div class="v {cls}">{v}</div></div>')
    parts.append("</div>")

    # Asset table.
    parts.append("<h2>Referenced &lt;video&gt; assets</h2><table><thead><tr>")
    parts.append("<th>Page</th><th>Attr</th><th class='mono'>Reference</th><th>On disk</th>"
                 "<th>In manifest</th><th>Scope</th><th>Status</th></tr></thead><tbody>")
    if not result["assets"]:
        parts.append('<tr><td colspan="7" class="dim">No &lt;video&gt; assets found on the scanned pages.</td></tr>')
    for a in result["assets"]:
        st_cls = {STATUS_OK: "ok", STATUS_UNMANIFESTED: "warn", STATUS_BROKEN: "bad"}[a["status"]]
        in_man = "&#10003;" if a["in_manifest"] else ("&#8212;" if not a["manifest_scope"] else "&#10007;")
        in_man_cls = "ok" if a["in_manifest"] else ("dim" if not a["manifest_scope"] else "bad")
        scope = "media/videos/" if a["manifest_scope"] else "exempt"
        parts.append(
            f"<tr><td>{esc(a['page'])}</td><td>{esc(a['attr'])}</td>"
            f"<td class='mono'>{esc(a['rel'])}</td><td>{_yn(a['on_disk'])}</td>"
            f"<td><span class=\"{in_man_cls}\">{in_man}</span></td><td class='dim'>{scope}</td>"
            f"<td class=\"{st_cls}\">{esc(a['status'])}</td></tr>"
        )
    parts.append("</tbody></table>")

    # Manifest table.
    parts.append("<h2>Manifest entries</h2><table><thead><tr>")
    parts.append("<th>Slug</th><th>Field</th><th class='mono'>File</th><th>On disk</th><th>Referenced in page</th></tr></thead><tbody>")
    if not result["manifest_rows"]:
        parts.append('<tr><td colspan="5" class="dim">Manifest empty or absent.</td></tr>')
    for m in result["manifest_rows"]:
        parts.append(
            f"<tr><td>{esc(m['slug'])}</td><td>{esc(m['field'])}</td>"
            f"<td class='mono'>{esc(m['file'])}</td><td>{_yn(m['on_disk'])}</td>"
            f"<td>{_yn(m['referenced'])}</td></tr>"
        )
    parts.append("</tbody></table>")

    # Findings.
    if result["findings"]:
        parts.append("<h2>Findings</h2><ul>")
        for f in result["findings"]:
            cls = "bad" if f.startswith("broken") else "warn"
            parts.append(f'<li class="{cls}">{esc(f)}</li>')
        parts.append("</ul>")
    else:
        parts.append('<p class="ok">No findings &mdash; every referenced asset is on disk and every '
                     'media/videos/ asset is manifested; zero 404s.</p>')

    parts.append("</body></html>")
    return "".join(parts)


# --------------------------------------------------------------------------- cli

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="video_asset_validator.py",
        description="Validate every <video> src/poster against disk + manifest.json; emit an HTML audit table.",
    )
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE, help="site root (default: ../site)")
    ap.add_argument("--manifest", type=Path, default=None, help="manifest.json path (default: site/media/videos/manifest.json)")
    ap.add_argument("--out", type=Path, default=None, help="write the HTML report here (default: stdout)")
    ap.add_argument("--format", choices=("html", "json"), default="html", help="output format")
    ap.add_argument("--quiet", action="store_true", help="suppress the report body; print only the rc summary")
    args = ap.parse_args(argv)

    try:
        result = audit(args.site, args.manifest)
    except Fail as e:
        print(f"FAIL[{e.kind}]: {e.detail}", file=sys.stderr)
        return 1

    if args.format == "json":
        body = json.dumps(result, indent=2, sort_keys=True)
    else:
        body = render(result)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(body + "\n", encoding="utf-8")
    if not args.quiet and not args.out:
        print(body)

    c = result["counts"]
    if args.quiet or args.out:
        print(
            f"[video_asset_validator] rc={result['rc']} pages={c['pages_scanned']} "
            f"assets={c['assets']} on_disk={c['on_disk']}/{c['assets']} in_manifest={c['in_manifest']} "
            f"broken={c['broken']} unmanifested={c['unmanifested']} stale={c['stale_manifest']} "
            f"findings={c['findings']}",
            file=sys.stderr,
        )
    return result["rc"]


if __name__ == "__main__":
    sys.exit(main())