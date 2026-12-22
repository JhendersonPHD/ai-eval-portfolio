#!/usr/bin/env python3
"""check_video_deepdive_coverage.py — HTML smoke verifier: every project /
case-study card exposes a VIDEO PREVIEW TRIGGER and a WORKING DEEP-DIVE
TARGET.

Pure stdlib (``html.parser`` + ``pathlib`` + ``json``), read-only, offline:
no network, no browser, no third-party parser. Strict L2/L3 air-gap — the
only inputs are an HTML page and the files it references on disk.

Laws (W341 / Wave 161, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22 Directive B):

V1 ``video_trigger_missing``      card has no ``<video>`` and no
                                  ``data-video``/``data-preview`` trigger.
V2 ``video_src_missing``          a referenced mp4 is absent under the site.
V3 ``video_poster_missing``       a referenced poster is absent.
V4 ``video_preload_tax``          ``<video>`` without ``preload="none"``
                                  (spec: zero auto-load bandwidth tax).
V5 ``video_trigger_unnamed``      trigger carries no accessible name
                                  (no ``aria-label`` / ``title`` / text).
V6 ``chapter_track_missing``      ``<track kind="chapters">`` target absent.
D1 ``deepdive_target_missing``    card exposes no deep-dive link/button.
D2 ``deepdive_target_broken``     link target absent on disk (or unsupported
                                  scheme); drawer target id absent in page.
D3 ``deepdive_target_remote``     deep-dive href is remote (air-gap).
M1 ``manifest_parity``            referenced mp4/poster missing from
                                  ``media/videos/manifest.json`` (enforced
                                  only when that manifest exists).

A deep-dive target is an ``<a href>`` whose class tokens include ``more``,
``ex-cta``, ``deep``, ``deep-link`` or ``deep-cta``, or a ``<button>``/``<a>``
carrying ``aria-controls`` / ``data-deep`` (drawer target — the id must exist
in the same document). A video preview trigger is a ``<video>`` (src from the
``src`` attribute or ``<source>`` children) or a ``<button>``/``<a>`` carrying
``data-video`` / ``data-preview``.

Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/video-deepdive-coverage/v2"
REPORT_NAME = "video-deepdive-coverage"
DEEP_CLASSES = {"more", "ex-cta", "deep", "deep-link", "deep-cta"}
VIDEO_TRIGGER_ATTRS = ("data-video", "data-preview", "data-video-src")
DEEP_TRIGGER_ATTRS = ("aria-controls", "data-deep")
REMOTE_PREFIXES = ("http://", "https://", "//")
UNSUPPORTED_SCHEMES = ("mailto:", "javascript:", "tel:", "data:")
CARD_KIND_EXPLAINER = "explainer-card"
# Project / case-study cards only (spec Directive B inventory). Decorative
# and metric cards (sys-card, vp-delta-card, pi-card, rc-card …) are out
# of scope.
PROJECT_CARD_CLASSES = {"card", CARD_KIND_EXPLAINER}


def _tokens(value: Optional[str]) -> List[str]:
    return (value or "").split()


def _is_card(tag: str, classes: List[str]) -> bool:
    return tag == "article" and any(t in PROJECT_CARD_CLASSES for t in classes)


class _CardParser(HTMLParser):
    """Collect every ``<article class="card|-card">`` with its videos,
    triggers, deep-dive links and the document's id set."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: List[Dict[str, Any]] = []
        self.ids: set = set()
        self._depth = 0
        self._card: Optional[Dict[str, Any]] = None
        self._video: Optional[Dict[str, Any]] = None
        self._capture: Optional[tuple] = None      # (buffer, setter)

    # -- helpers ---------------------------------------------------------
    def _set_label(self, text: str) -> None:
        if self._card is not None and not self._card["label"] and text.strip():
            self._card["label"] = " ".join(text.split())

    def _set_text(self, text: str) -> None:
        if self._card is not None and self._capture is not None:
            target = self._capture[1]
            target(text)

    # -- HTMLParser hooks ------------------------------------------------
    def handle_starttag(self, tag: str, attrs) -> None:
        a = {k: (v if v is not None else "") for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        classes = _tokens(a.get("class"))
        if _is_card(tag, classes):
            self._depth += 1
            if self._depth == 1:
                self._card = {
                    "id": a.get("id", ""),
                    "data_si": a.get("data-si", ""),
                    "kind": CARD_KIND_EXPLAINER if CARD_KIND_EXPLAINER in classes
                            else "card",
                    "classes": classes,
                    "label": "",
                    "videos": [],
                    "triggers": [],
                    "deep_links": [],
                    "deep_drawers": [],
                    "chapter_tracks": [],
                }
                self.cards.append(self._card)
            return
        if self._card is None:
            return
        if tag == "video":
            self._video = {
                "poster": a.get("poster", ""),
                "src": a.get("src", ""),
                "sources": [],
                "preload": a.get("preload"),
                "controls": "controls" in a,
                "aria_label": a.get("aria-label", ""),
                "title": a.get("title", ""),
                "text": "",
            }
            self._card["videos"].append(self._video)
        elif tag == "source" and self._video is not None:
            if a.get("src"):
                self._video["sources"].append(a["src"])
        elif tag == "track" and self._video is not None:
            if a.get("kind", "").lower() == "chapters" and a.get("src"):
                self._card["chapter_tracks"].append(a["src"])
        elif tag in ("h2", "h3", "h4"):
            self._capture = ([], self._set_label)
        elif tag in ("a", "button"):
            has_video = any(k in a for k in VIDEO_TRIGGER_ATTRS)
            has_deep = any(k in a for k in DEEP_TRIGGER_ATTRS)
            href = a.get("href", "")
            entry = {
                "tag": tag,
                "href": href,
                "classes": classes,
                "aria_label": a.get("aria-label", ""),
                "title": a.get("title", ""),
                "text": "",
            }
            if has_video:
                self._card["triggers"].append({
                    "kind": "attr",
                    "attr": next(k for k in VIDEO_TRIGGER_ATTRS if k in a),
                    "target": next(a[k] for k in VIDEO_TRIGGER_ATTRS if k in a),
                    "name": a.get("aria-label") or a.get("title") or "",
                    "text": "",
                })
                self._capture = ([], lambda t, e=self._card["triggers"][-1]:
                                 e.__setitem__("text", " ".join(t.split())))
            if has_deep:
                self._card["deep_drawers"].append({
                    "tag": tag,
                    "attr": next(k for k in DEEP_TRIGGER_ATTRS if k in a),
                    "target": next(a[k] for k in DEEP_TRIGGER_ATTRS if k in a),
                    "name": a.get("aria-label") or a.get("title") or "",
                    "text": "",
                })
                if self._capture is None:
                    self._capture = ([], lambda t, e=self._card["deep_drawers"][-1]:
                                     e.__setitem__("text", " ".join(t.split())))
            if tag == "a" and href and (set(classes) & DEEP_CLASSES):
                self._card["deep_links"].append(entry)
                if self._capture is None:
                    self._capture = ([], lambda t, e=entry:
                                     e.__setitem__("text", " ".join(t.split())))

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "article" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                self._card = None
                self._video = None
                self._capture = None
            return
        if tag == "video":
            self._video = None
        if self._capture is not None and tag in ("h2", "h3", "h4", "a", "button"):
            buf, setter = self._capture
            setter("".join(buf))
            self._capture = None

    def handle_data(self, data: str) -> None:
        if self._capture is not None:
            self._capture[0].append(data)
        if self._video is not None:
            self._video["text"] += data


def _resolve(site: Path, page_dir: Path, ref: str) -> Optional[Path]:
    """Map a page-relative / root-relative ref to a path under ``site``."""
    rel = ref.split("?", 1)[0].split("#", 1)[0]
    if not rel:
        return None
    base = site if rel.startswith("/") else page_dir
    return (base / rel.lstrip("/")).resolve()


def _card_label(card: Dict[str, Any], index: int) -> str:
    return (card["label"] or card["id"] or card["data_si"]
            or f"card[{index}]")


def audit_page(site: Path, page: Path,
               manifest: Optional[Path] = None) -> Dict[str, Any]:
    """One HTML page -> one payload. Unreadable input fails closed (rc 2)."""
    html = page.read_text(encoding="utf-8")
    parser = _CardParser()
    parser.feed(html)
    page_dir = page.parent
    if manifest is None:
        default = site / "media" / "videos" / "manifest.json"
        manifest = default if default.is_file() else None
    manifest_mp4: set = set()
    manifest_posters: set = set()
    if manifest is not None:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
        entries = raw if isinstance(raw, list) else raw.get("videos", [])
        for e in entries:
            if isinstance(e, dict):
                if e.get("mp4"):
                    manifest_mp4.add(Path(str(e["mp4"])).name)
                if e.get("poster"):
                    manifest_posters.add(Path(str(e["poster"])).name)

    findings: List[Dict[str, str]] = []
    rows: List[Dict[str, Any]] = []
    with_video = 0
    with_deep = 0

    def add(card_label: str, rule: str, detail: str) -> None:
        findings.append({"card": card_label, "rule": rule, "detail": detail})

    for index, card in enumerate(parser.cards):
        label = _card_label(card, index)
        video_refs: List[str] = []
        posters: List[str] = []

        # -- V1..V5 video preview trigger -------------------------------
        if not card["videos"] and not card["triggers"]:
            add(label, "video_trigger_missing",
                "card exposes no <video> and no data-video/data-preview trigger")
        for v in card["videos"]:
            srcs = ([v["src"]] if v["src"] else []) + list(v["sources"])
            if not srcs:
                add(label, "video_src_missing", "<video> has no src and no <source>")
            for src in srcs:
                video_refs.append(src)
                target = _resolve(site, page_dir, src)
                if target is None or not target.is_file():
                    add(label, "video_src_missing", f"video src absent on disk: {src}")
                elif manifest is not None and target.name not in manifest_mp4:
                    add(label, "manifest_parity", f"mp4 not in manifest: {target.name}")
            if v["poster"]:
                posters.append(v["poster"])
                ptarget = _resolve(site, page_dir, v["poster"])
                if ptarget is None or not ptarget.is_file():
                    add(label, "video_poster_missing",
                        f"poster absent on disk: {v['poster']}")
                elif manifest is not None and ptarget.name not in manifest_posters:
                    add(label, "manifest_parity",
                        f"poster not in manifest: {ptarget.name}")
            if v["preload"] != "none":
                add(label, "video_preload_tax",
                    f'<video> preload={v["preload"]!r} (spec requires "none")')
            if not (v["aria_label"] or v["title"] or v["text"].strip()):
                add(label, "video_trigger_unnamed",
                    "<video> trigger carries no accessible name")
        for t in card["triggers"]:
            target = _resolve(site, page_dir, t["target"])
            if target is None or not target.is_file():
                add(label, "video_src_missing",
                    f'{t["attr"]} target absent on disk: {t["target"]}')
            if not (t["name"] or t["text"]):
                add(label, "video_trigger_unnamed",
                    f'{t["attr"]} trigger carries no accessible name')
        for trk in card["chapter_tracks"]:
            ttarget = _resolve(site, page_dir, trk)
            if ttarget is None or not ttarget.is_file():
                add(label, "chapter_track_missing",
                    f"chapters track absent on disk: {trk}")

        # -- D1..D3 deep-dive target ------------------------------------
        deep_ok = False
        for link in card["deep_links"]:
            href = link["href"].strip()
            if href.lower().startswith(REMOTE_PREFIXES):
                add(label, "deepdive_target_remote",
                    f"deep-dive href is remote (air-gap): {href}")
                continue
            if href.lower().startswith(UNSUPPORTED_SCHEMES):
                add(label, "deepdive_target_broken",
                    f"deep-dive href uses an unsupported scheme: {href}")
                continue
            if href.startswith("#"):
                frag = href[1:]
                if frag not in parser.ids:
                    add(label, "deepdive_target_broken",
                        f"deep-dive fragment id absent in page: #{frag}")
                    continue
                deep_ok = True
                continue
            target = _resolve(site, page_dir, href)
            if target is None or not target.is_file():
                add(label, "deepdive_target_broken",
                    f"deep-dive target absent on disk: {href}")
                continue
            deep_ok = True
        for drawer in card["deep_drawers"]:
            tgt = drawer["target"].lstrip("#")
            if tgt not in parser.ids:
                add(label, "deepdive_target_broken",
                    f'drawer target id absent in page: {drawer["attr"]}={tgt}')
            else:
                deep_ok = True
        if not card["deep_links"] and not card["deep_drawers"]:
            add(label, "deepdive_target_missing",
                "card exposes no deep-dive link (more/ex-cta/deep) and no "
                "aria-controls/data-deep drawer target")

        if card["videos"] or card["triggers"]:
            with_video += 1
        if deep_ok:
            with_deep += 1
        rows.append({
            "card": label,
            "kind": card["kind"],
            "video_trigger": bool(card["videos"] or card["triggers"]),
            "deepdive_target": deep_ok,
            "video_refs": sorted(set(video_refs)),
            "posters": sorted(set(posters)),
        })

    findings.sort(key=lambda f: (f["card"], f["rule"], f["detail"]))
    return {
        "schema": SCHEMA,
        "site": str(site),
        "source": str(page.relative_to(site)) if page.is_relative_to(site) else str(page),
        "cards_audited": len(parser.cards),
        "cards_with_video_trigger": with_video,
        "cards_with_deepdive_target": with_deep,
        "chapter_tracks": sum(len(c["chapter_tracks"]) for c in parser.cards),
        "manifest": str(manifest.relative_to(site)) if manifest is not None else None,
        "cards": rows,
        "findings": findings,
        "finding_count": len(findings),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        f"# Video preview + Deep Dive coverage — {payload['source']}",
        "",
        f"- cards audited: {payload['cards_audited']}",
        f"- with video preview trigger: {payload['cards_with_video_trigger']}",
        f"- with deep-dive target: {payload['cards_with_deepdive_target']}",
        f"- chapter tracks: {payload['chapter_tracks']}",
        f"- findings: {payload['finding_count']}",
        "",
        "| card | kind | video trigger | deep dive |",
        "|---|---|---|---|",
    ]
    for row in payload["cards"]:
        lines.append(
            f"| {row['card']} | {row['kind']} | "
            f"{'yes' if row['video_trigger'] else 'NO'} | "
            f"{'yes' if row['deepdive_target'] else 'NO'} |")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['rule']}` — **{f['card']}**: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Video preview trigger + deep-dive target coverage audit")
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--page", default="index.html", help="page relative to --site")
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    page = site / args.page
    try:
        payload = audit_page(site, page)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"manifest JSON error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        print(render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
