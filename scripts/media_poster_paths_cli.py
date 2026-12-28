#!/usr/bin/env python3
"""media_poster_paths_cli.py — video media PATH / POSTER / HASH auditor.

Schema: ``l3-portfolio/media-poster-paths/v1`` (tool_version 1.0.0)

Wave 474 (2026-12-28, mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-
2026-12-22.md). Read-only, pure stdlib (no Pillow, no ffprobe, no network),
deterministic (no clock, no mtime in output; every list sorted; JSON with
``sort_keys=True``), offline-safe.

WHAT IT ANSWERS
  For every ``<video>`` / ``<source>`` element on every local HTML page under
  ``--root`` plus every ``site/media/videos/manifest.json`` card entry:
  does the poster exist, do the media paths RESOLVE, are they written in a
  deploy-safe form, are the manifest's byte claims true, and are any two
  referenced media files BYTE-IDENTICAL (sha256)?

WHY THIS TOOL EXISTS — incumbency census (docstrings read 2026-12-28, all
stay in force; this CLI re-checks NONE of their axes):
  * check_poster_budgets.py (W324)   manifest-only: missing poster FILE,
        WebP canvas, 16:9, over-budget, poster_bytes staleness. Never reads
        HTML, never hashes, never sees ref FORM (relative/absolute/escape).
  * video_poster_dims_cli.py (W405)  per-page poster aspect vs declared
        dims. ``poster_missing`` = attribute SET but unresolvable; a video
        with NO poster attribute is SKIPPED, and there is no case-drift,
        no site-root escape, no hash axis.
  * port_media_manifest_cli.py (W454) codec web-safety + deep_dive target
        per manifest entry. No HTML, no hashes.
  * portfolio_media_orphan_cli.py (W131) unreferenced files under
        site/media (REVERSE direction; basename-anywhere matching).
  * media_mime_ext_check_cli.py (W120) magic bytes vs extension.
  * check_video_meta_parity.py (W141) manifest -> og:video -> sitemap chain.
  * check_video_explainer_parity.py (W425) MP4 -> VideoObject JSON-LD,
        CASE-STUDY pages only.
  * grep: ZERO incumbents import hashlib — content-dedup is fully unowned.
Unowned axes owned here: (1) `<video>` with no/empty poster AT ALL (W405
skips them), (2) case-sensitivity drift (Linux hosts 404 what macOS serves),
(3) reference FORM vs the site root (deploy-safe relative vs upward vs
above-site), (4) sha256 byte-identity over referenced media, (5) site-wide
HTML mp4 refs the manifest does not know (W425 covers only case-study pages
and only for JSON-LD parity).

LAWS (severity):
  M1 ``poster_absent``          [warn]  <video> carries no poster attribute
        (detail=attribute_missing) or an empty/whitespace value
        (detail=attribute_empty). JS-driven modal players are legitimate; the
        finding is a worklist, not a 404. A ``<source poster>`` (non-conforming
        per WHATWG media 4.8.8, honoured as fallback by some players) is
        disk-checked under M2/M4/M5 but never satisfies M1.
  M2 ``media_missing``          [error] manifest entry poster/mp4 or HTML
        video/source ref resolves to NO file on disk (zero-404 spec law).
  M3 ``ref_unparseable``        [error] ref present but unusable after
        stripping query/fragment (empty basename).
  M4 ``case_drift``            [error] exact path absent, case-insensitive
        sibling EXISTS — works on the dev mac, 404s on Linux hosting.
  M5 ``upward_ref``           [warn]  ``../`` traversal that still lands
        INSIDE the site root (fragile if the page is served at root).
        ``above_site`` [error] same but resolves OUTSIDE the root — 404 in
        production for any deploy that maps ``--root`` to the domain root.
  M6 ``bytes_stale``            [error] manifest ``poster_bytes`` /
        ``mp4_bytes`` != actual on-disk size (budget gates trust it).
  M7 ``stem_mismatch``          [warn]  manifest entry poster stem != mp4
        stem (build tooling pairs them by stem).
  M8 ``duplicate_bytes``        [warn]  >=2 distinct referenced media files
        share one sha256 — transport bytes without new information.
  M9 ``mp4_unmanifested``       [warn]  .mp4 referenced by HTML <video>/<source>
        basename is absent from the manifest (the spec's chain is
        manifest -> every <video> -> poster; a video outside the manifest
        is outside every downstream parity gate).

Ref FORM taxonomy (counted, not all findings): external (http:, https:,
``, data:, blob:, non-http schemes) is skipped for disk checks per HTML
URL rules; site_root (leading /, resolved under --root); relative; upward;
above_site. Query strings and fragments are stripped before resolution.

InputLaw rc 2 (fail closed, no report): --root missing / not a directory /
contains zero .html pages; --manifest missing, not valid JSON, not a list,
empty list, or an entry without a string ``slug``.

Exit: 0 = no errors (warnings allowed) | 1 = findings (with --strict,
warnings also trip) | 2 = InputLaw.
Flags: --root (default site), --manifest (default <root>/media/videos/
manifest.json), --json (machine payload to stdout instead of Markdown),
--out FILE (also write the Markdown), --strict, --skip-hash (sha256 pass
off: M8 suppressed, file_sha null).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_VERSION = "l3-portfolio/media-poster-paths/v1"
TOOL_VERSION = "1.0.0"

SEVERITY = {
    "M1_poster_absent": "warn",
    "M2_media_missing": "error",
    "M3_ref_unparseable": "error",
    "M4_case_drift": "error",
    "M5_upward_ref": "warn",
    "M5_above_site": "error",
    "M6_bytes_stale": "error",
    "M7_stem_mismatch": "warn",
    "M8_duplicate_bytes": "warn",
    "M9_mp4_unmanifested": "warn",
}

VIDEO_TAG_RE = re.compile(r"<video\b([^>]*)>", re.I)
SOURCE_TAG_RE = re.compile(r"<source\b([^>]*)>", re.I)
ATTR_RE_TMPL = r"(?:^|\s)%s\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))"
POSTER_RE = re.compile(ATTR_RE_TMPL % "poster", re.I)
SRC_RE = re.compile(ATTR_RE_TMPL % "src", re.I)
MP4_REF_RE = re.compile(r"\.(?:mp4)(?:[?#]|$)", re.I)
EXTERNAL_PREFIXES = ("http://", "https://", "//", "data:", "blob:", "about:")

MEDIA_EXTS = {".webp", ".mp4", ".png", ".jpg", ".jpeg", ".gif", ".svg",
              ".avif", ".webm", ".vtt", ".mov", ".m4v"}


def _attr(attrs: str, rx: re.Pattern) -> tuple[bool, str]:
    """(attribute_present, value) — HTML-quoted or bare form; empty ok."""
    m = rx.search(attrs)
    if m is None:
        return False, ""
    return True, (m.group(2) if m.group(2) is not None
                  else m.group(3) if m.group(3) is not None
                  else m.group(4) or "").strip()


def _strip_query(ref: str) -> str:
    return ref.split("#", 1)[0].split("?", 1)[0]


def _classify(ref: str, base: Path, root: Path) -> tuple[str, Path | None]:
    """(form, target_path or None for external/unparseable refs).

    ``base`` is the referencing page (pages) or the manifest's directory
    (manifest entries) — relative refs resolve against it.
    """
    low = ref.lower()
    if low.startswith(EXTERNAL_PREFIXES) or ":" in low.split("/", 1)[0]:
        return "external", None
    pure = _strip_query(ref)
    if not pure or not Path(pure).name:
        return "unparseable", None
    if pure.startswith("/"):
        return "site_root", root / pure.lstrip("/")
    target = base / pure
    resolved = target.resolve()
    root_res = root.resolve()
    if resolved != root_res and not str(resolved).startswith(str(root_res) + os.sep):
        return "above_site", target
    if ".." in Path(pure).parts:
        return "upward", target
    return "relative", target


def _case_match(target: Path) -> str | None:
    """Exact path missing: return the on-disk name that differs only by case."""
    parent = target.parent
    if not parent.is_dir():
        return None
    low = target.name.lower()
    for sib in sorted(parent.iterdir()):
        if sib.name.lower() == low and sib.name != target.name and sib.is_file():
            return sib.name
    return None


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Audit:
    def __init__(self, root: Path, manifest: list, manifest_path: Path,
                 skip_hash: bool) -> None:
        self.root = root
        self.root_res = root.resolve()
        self.manifest = manifest
        self.manifest_path = manifest_path
        self.skip_hash = skip_hash
        self.findings: list[dict] = []
        self.forms: dict[str, int] = {}
        self.videos = 0
        self.media_refs = 0
        self.pages: list[Path] = []
        self.hashed: dict[str, dict] = {}   # rel_posix -> {sha,bytes}
        self.manifest_mp4_names: set[str] = set()
        self.html_mp4_names: set[str] = set()

    def add(self, code: str, where: str, detail: str, **extra) -> None:
        rec = {"code": code, "severity": SEVERITY[code], "where": where,
               "detail": detail}
        rec.update({k: v for k, v in extra.items() if v is not None})
        self.findings.append(rec)

    def note_form(self, form: str) -> None:
        self.forms[form] = self.forms.get(form, 0) + 1

    def check_ref(self, ref: str, where) -> None:
        """Disk resolution + form + case drift for one media ref.

        ``where`` is the referencing page Path, or a ``manifest:<slug>``
        string whose refs resolve against the manifest's own directory.
        """
        self.media_refs += 1
        is_manifest = isinstance(where, str)
        base = (manifest_dir_of(self.manifest_path) if is_manifest
                else where.parent)
        loc = where if is_manifest else str(self._rel(where))
        form, target = _classify(ref, base, self.root)
        self.note_form(form)
        if form == "external":
            return
        if form == "unparseable":
            self.add("M3_ref_unparseable", loc,
                     f"ref {ref!r} has no usable basename")
            return
        if form == "above_site":
            self.add("M5_above_site", loc,
                     f"ref {ref!r} resolves outside the site root — 404 in "
                     "production", ref=ref)
            return
        if form == "upward":
            self.add("M5_upward_ref", loc,
                     f"ref {ref!r} traverses above its page dir (fragile at "
                     "deploy root)", ref=ref)
        if target is None:
            return
        if target.is_file():
            self.hash_file(target)
            return
        twin = _case_match(target)
        if twin is not None:
            self.add("M4_case_drift", loc,
                     f"ref {ref!r}: exact path missing, sibling {twin!r} "
                     "differs only by case — 404 on Linux hosts", ref=ref,
                     actual=twin)
            self.hash_file(target.parent / twin)
            return
        self.add("M2_media_missing", loc,
                 f"{'manifest' if is_manifest else 'page'} ref {ref!r} does "
                 "not resolve on disk", ref=ref)

    def _rel(self, p: Path) -> Path:
        try:
            return p.relative_to(self.root)
        except ValueError:
            return p

    def hash_file(self, f: Path) -> None:
        if self.skip_hash:
            return
        # `case-studies/../media/x.webp` and `media/x.webp` are ONE file:
        # lexically normalise before keying so upward refs never fake a dup.
        rel = self._rel(Path(os.path.normpath(str(f)))).as_posix()
        if rel in self.hashed:
            return
        try:
            self.hashed[rel] = {"sha256": _sha(f), "bytes": f.stat().st_size}
        except OSError:
            pass  # unreadable media is not this tool's law

    def run(self) -> None:
        self.pages = sorted(p for p in self.root.rglob("*.html") if p.is_file())
        for page in self.pages:
            html = page.read_text(encoding="utf-8", errors="replace")
            for m in VIDEO_TAG_RE.finditer(html):
                self.videos += 1
                attrs = m.group(1)
                present, poster = _attr(attrs, POSTER_RE)
                if not present or not poster.strip():
                    why = "attribute_missing" if not present else "attribute_empty"
                    self.add("M1_poster_absent", str(self._rel(page)),
                             f"poster {why.replace('_', ' ')}", why=why)
                else:
                    self.check_ref(poster, page)
                _, vsrc = _attr(attrs, SRC_RE)
                if vsrc:
                    self.check_ref(vsrc, page)
                    if is_media_ref(vsrc):
                        self._track_mp4(vsrc)
            for m in SOURCE_TAG_RE.finditer(html):
                sattrs = m.group(1)
                _, ssrc = _attr(sattrs, SRC_RE)
                if ssrc and is_media_ref(ssrc):
                    self.check_ref(ssrc, page)
                    self._track_mp4(ssrc)
                _, spost = _attr(sattrs, POSTER_RE)
                if spost and is_media_ref(spost):
                    self.check_ref(spost, page)
        for entry in self.manifest:
            slug = entry["slug"]
            mp4 = entry.get("mp4")
            poster = entry.get("poster")
            if poster:
                self.check_ref(poster, f"manifest:{slug}")
            if mp4:
                self.check_ref(mp4, f"manifest:{slug}")
                self.manifest_mp4_names.add(Path(_strip_query(mp4)).name.lower())
            for key, attr in (("poster_bytes", "poster"),
                              ("mp4_bytes", "mp4")):
                claim = entry.get(key)
                val = entry.get(attr)
                if claim is None or not val:
                    continue
                target = manifest_dir_of(self.manifest_path) / val
                if target.is_file() and target.stat().st_size != claim:
                    self.add("M6_bytes_stale", f"manifest:{slug}",
                             f"{key}={claim} but on-disk size is "
                             f"{target.stat().st_size}", field=key)
            if mp4 and poster and \
                    Path(_strip_query(mp4)).stem != Path(_strip_query(poster)).stem:
                self.add("M7_stem_mismatch", f"manifest:{slug}",
                         f"mp4 stem {Path(mp4).stem!r} != poster stem "
                         f"{Path(poster).stem!r}")
        for name in sorted(self.html_mp4_names - self.manifest_mp4_names):
            self.add("M9_mp4_unmanifested", "site",
                     f"{name} referenced by HTML <video>/<source> but absent "
                     "from the manifest", mp4=name)

    def _track_mp4(self, ref: str) -> None:
        if MP4_REF_RE.search(ref):
            base = Path(_strip_query(ref)).name.lower()
            if base:
                self.html_mp4_names.add(base)

    def duplicates(self) -> list[dict]:
        if self.skip_hash:
            return []
        groups: dict[str, list[str]] = {}
        for rel, info in self.hashed.items():
            groups.setdefault(info["sha256"], []).append(rel)
        return [{"sha256": sha, "bytes": self.hashed[paths[0]]["bytes"],
                 "files": sorted(paths)}
                for sha, paths in sorted(groups.items()) if len(paths) > 1]

    def payload(self) -> dict:
        dupes = self.duplicates()
        for d in dupes:
            paths = ", ".join(d["files"])
            self.add("M8_duplicate_bytes", paths,
                     f"{len(d['files'])} files share sha256 "
                     f"{d['sha256'][:16]}.. ({d['bytes']} B each)")
        errs = sum(1 for f in self.findings if f["severity"] == "error")
        warns = len(self.findings) - errs
        by_page: dict[str, int] = {}
        for f in self.findings:
            if not f["where"].startswith("manifest:"):
                by_page[f["where"]] = by_page.get(f["where"], 0) + 1
        return {
            "schema_version": SCHEMA_VERSION,
            "tool_version": TOOL_VERSION,
            "tool": "media_poster_paths_cli",
            "site_root": str(self.root),
            "manifest": str(self._rel(self.manifest_path)),
            "skip_hash": self.skip_hash,
            "forms": dict(sorted(self.forms.items())),
            "stats": {
                "pages_scanned": len(self.pages),
                "videos": self.videos,
                "media_refs_checked": self.media_refs,
                "forms": dict(sorted(self.forms.items())),
                "manifest_entries": len(self.manifest),
                "files_hashed": len(self.hashed),
                "hashed_bytes": sum(v["bytes"] for v in self.hashed.values()),
                "duplicate_groups": len(dupes),
                "errors": errs,
                "warnings": warns,
            },
            "findings": sorted(self.findings,
                               key=lambda f: (f["severity"] != "error",
                                              f["code"], f["where"],
                                              f["detail"])),
            "duplicate_groups": dupes,
            "file_sha256": {k: self.hashed[k] for k in sorted(self.hashed)},
            "by_page": dict(sorted(by_page.items())),
            "by_code": {c: sum(1 for f in self.findings if f["code"] == c)
                        for c in sorted({f["code"] for f in self.findings})},
        }


def manifest_dir_of(manifest_path: Path) -> Path:
    return manifest_path.parent


def is_media_ref(ref: str) -> bool:
    low = ref.lower()
    if low.startswith(EXTERNAL_PREFIXES):
        return False
    return Path(_strip_query(ref)).suffix.lower() in MEDIA_EXTS


def render_md(p: dict) -> str:
    st = p["stats"]
    out = [
        "# Video media paths, posters & byte-identity audit",
        "",
        f"Schema `{p['schema_version']}` v{p['tool_version']} · root "
        f"`{p['site_root']}` · manifest `{p['manifest']}`",
        "",
        f"**{st['errors']} errors, {st['warnings']} warnings** across "
        f"{st['pages_scanned']} pages / {st['videos']} `<video>` elements / "
        f"{st['media_refs_checked']} media refs / {st['manifest_entries']} "
        f"manifest entries · {st['files_hashed']} files hashed "
        f"({st['hashed_bytes']} B) · {st['duplicate_groups']} duplicate groups.",
        "",
        "| code | severity | count |",
        "|---|---|---|",
    ]
    if p["by_code"]:
        for code, n in p["by_code"].items():
            out.append(f"| `{code}` | {SEVERITY[code]} | {n} |")
    else:
        out.append("| — clean — | | 0 |")
    out.append("")
    for sev in ("error", "warn"):
        rows = [f for f in p["findings"] if f["severity"] == sev]
        if not rows:
            continue
        out += [f"## {'Errors' if sev == 'error' else 'Warnings'}", "",
                "| code | where | detail |", "|---|---|---|"]
        for f in rows:
            out.append(f"| `{f['code']}` | {f['where']} | {f['detail']} |")
        out.append("")
    if p["duplicate_groups"]:
        out += ["## Duplicate media (identical sha256)", "",
                "| sha256 | bytes | files |", "|---|---|---|"]
        for d in p["duplicate_groups"]:
            out.append(f"| `{d['sha256'][:16]}..` | {d['bytes']} | "
                       f"{' ; '.join(d['files'])} |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


class InputLawExit(SystemExit):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(2)


def load_manifest(path: Path) -> list:
    if not path.is_file():
        raise InputLawExit(f"manifest missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InputLawExit(f"manifest unreadable: {path} ({exc})") from exc
    if not isinstance(data, list) or not data:
        raise InputLawExit(f"manifest must be a non-empty list: {path}")
    for i, e in enumerate(data):
        if not isinstance(e, dict) or not isinstance(e.get("slug"), str) \
                or not e["slug"]:
            raise InputLawExit(f"manifest entry {i} has no string slug")
    return data


def build_payload(root: Path, manifest_path: Path, skip_hash: bool) -> dict:
    if not root.exists():
        raise InputLawExit(f"root missing: {root}")
    if not root.is_dir():
        raise InputLawExit(f"root is not a directory: {root}")
    pages = [p for p in root.rglob("*.html") if p.is_file()]
    if not pages:
        raise InputLawExit(f"root contains zero .html pages: {root}")
    manifest = load_manifest(manifest_path)
    audit = Audit(root, manifest, manifest_path, skip_hash)
    audit.run()
    return audit.payload()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="media_poster_paths_cli.py",
        description="Video media path/poster/byte-identity audit "
                    f"({SCHEMA_VERSION}).")
    ap.add_argument("--root", default="site", help="site directory to scan")
    ap.add_argument("--manifest", default=None,
                    help="video manifest JSON (default "
                    "<root>/media/videos/manifest.json)")
    ap.add_argument("--json", action="store_true",
                    help="print machine JSON instead of Markdown")
    ap.add_argument("--out", default=None, help="also write Markdown here")
    ap.add_argument("--strict", action="store_true",
                    help="warnings trip the exit code too")
    ap.add_argument("--skip-hash", action="store_true",
                    help="suppress the sha256 pass (M8 off, hashes null)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    manifest_path = Path(args.manifest) if args.manifest \
        else root / "media" / "videos" / "manifest.json"
    try:
        payload = build_payload(root, manifest_path, args.skip_hash)
    except InputLawExit as exc:
        print(f"rc2 InputLaw: {exc.reason}", file=sys.stderr)
        return 2
    md = render_md(payload)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=1))
    else:
        print(md, end="")
    bad = payload["stats"]["errors"] > 0 or (args.strict
                                             and payload["stats"]["warnings"] > 0)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
