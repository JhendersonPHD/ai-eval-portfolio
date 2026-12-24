#!/usr/bin/env python3
"""W404 (2026-12-24) — site/feed.xml superset builder.

Contract (stdlib-only, zero-dependency, deterministic, idempotent):
  Emits the committed ``site/feed.xml`` Atom feed covering
    * the 36+ quantified case studies (base: refresh_feeds_and_llms.py,
      imported by unique importlib spec — path-unbound), PLUS
    * the 8 OSS eval-tool walkthrough surfaces (site/media/hooks/
      hooks.json deep-dives; title/summary from each deep-dive page's
      <title>/meta[name=description]; <updated> = git last-commit date
      in UTC Z, W252 freshness convention; link/id = absolute
      PUBLIC_BASE/<page>), PLUS
    * one release-notes entry per "## <Month Year> (N)" section of
      reports/release-notes.md (<updated> = first day of that month;
      link/id = GitHub blob URL + month anchor).

  Laws (pinned by test_wave404_walkthrough_release_feed_pins.py):
    L1  every entry carries non-empty id/title/updated/link@href/summary;
    L2  all 8 hooks.json surfaces + >=1 release entry are covered;
    L3  every <id> and link@href is ABSOLUTE https:// (PUBLIC_BASE or
        github blob); no relative, http://, or file:// URLs;
    L4  entries sort newest-first; feed <updated> == newest entry; rebuild
        byte-identical; --check rc 0 on the committed tree;
    L5  stdlib imports only (AST-checked), no sys-path bind.

  Usage:
    build_walkthrough_release_feed.py            # write site/feed.xml
    build_walkthrough_release_feed.py --check    # rc 0 in sync / rc 1 drift
"""
from __future__ import annotations

import ast
import calendar
import html
import importlib.util
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ATOM = "http://www.w3.org/2005/Atom"
GITHUB_BASE = "https://github.com/JhendersonPHD/ai-eval-portfolio"
RELEASE_NOTES_REL = "reports/release-notes.md"
MONTH_RE = re.compile(r"^## ([A-Z][a-z]+) (\d{4}) \((\d+)\)\s*$")
TITLE_SUFFIX = " — Jonathon Henderson"


def _load_base_module(root: Path):
    """Import refresh_feeds_and_llms.py by unique spec (no sys-path bind)."""
    spec = importlib.util.spec_from_file_location(
        "refresh_feeds_and_llms_w404", root / "scripts" / "refresh_feeds_and_llms.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load refresh_feeds_and_llms.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # @dataclass introspects sys.modules[cls.__module__]
    spec.loader.exec_module(mod)
    return mod


def _git_updated(root: Path, rel: str, fallback: str) -> str:
    """Last-commit date of a tracked file as YYYY-MM-DDTHH:MM:SSZ (W252)."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cI", "--", rel],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        raw = out.stdout.strip()
        if out.returncode == 0 and raw:
            dt = datetime.fromisoformat(raw).astimezone(timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OSError, ValueError):
        pass
    return fallback


def _page_meta(root: Path, page: str) -> tuple[str, str]:
    """(title, summary) from a site page's <title> and meta description."""
    text = (root / "site" / page).read_text(encoding="utf-8")
    m = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
    title = html.unescape(m.group(1)).strip() if m else page
    if title.endswith(TITLE_SUFFIX):
        title = title[: -len(TITLE_SUFFIX)].strip()
    m = re.search(
        r'<meta name="description" content="([^"]*)"', text
    )
    summary = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
    return title, summary


def _walkthrough_entries(root: Path, public_base: str, fallback_updated: str) -> list[dict]:
    hooks = json.loads((root / "site" / "media" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entries = []
    for hook in hooks:
        page = hook["deep_dive"].lstrip("./").lstrip("/")
        url = f"{public_base}/{page}"
        title, summary = _page_meta(root, page)
        entries.append(
            {
                "id": url,
                "title": title or hook.get("title", page),
                "updated": _git_updated(root, f"site/{page}", fallback_updated),
                "summary": summary or hook.get("eyebrow", ""),
                "origin": "walkthrough",
            }
        )
    return entries


def _release_entries(root: Path, fallback_updated: str) -> list[dict]:
    """One entry per '## <Month Year> (N)' section of reports/release-notes.md."""
    path = root / RELEASE_NOTES_REL
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    entries = []
    for i, line in enumerate(lines):
        m = MONTH_RE.match(line)
        if not m:
            continue
        month, year, count = m.group(1), int(m.group(2)), int(m.group(3))
        body = []
        for follow in lines[i + 1 :]:
            if follow.startswith("## "):
                break
            if follow.strip().startswith("- "):
                body.append(follow.strip()[2:].strip())
        anchor = f"{month.lower()}-{year}"
        url = f"{GITHUB_BASE}/blob/main/{RELEASE_NOTES_REL}#{anchor}"
        entries.append(
            {
                "id": url,
                "title": f"Release notes — {month} {year} ({count} record{'s' if count != 1 else ''})",
                "updated": f"{year:04d}-{month_num(month):02d}-01T00:00:00Z",
                "summary": " | ".join(body[:3])[:400],
                "origin": "release",
            }
        )
    return entries


def month_num(month: str) -> int:
    return datetime.strptime(month, "%B").month


def _entry_element(e: dict) -> ET.Element:
    q = lambda tag: f"{{{ATOM}}}{tag}"  # noqa: E731
    entry = ET.Element(q("entry"))
    ET.SubElement(entry, q("id")).text = e["id"]
    ET.SubElement(entry, q("title")).text = e["title"]
    link = ET.SubElement(entry, q("link"))
    link.set("href", e["id"])
    link.set("rel", "alternate")
    link.set("type", "text/html")
    ET.SubElement(entry, q("updated")).text = e["updated"]
    summary = ET.SubElement(entry, q("summary"))
    summary.set("type", "text")
    summary.text = e["summary"]
    return entry


def build(root: Path = ROOT) -> str:
    """Render the full superset feed text (CS + walkthroughs + releases)."""
    base = _load_base_module(root)
    public_base: str = base.PUBLIC_BASE
    base_text = base.render_feed_xml(base.build_registry(root))
    ET.register_namespace("", ATOM)
    feed = ET.fromstring(base_text)

    base_entries = feed.findall(f"{{{ATOM}}}entry")
    fallback = (
        base_entries[0].findtext(f"{{{ATOM}}}updated")
        if base_entries
        else "2026-06-07T00:00:00Z"
    )

    extras = _walkthrough_entries(root, public_base, fallback) + _release_entries(root, fallback)
    base_ids = {el.findtext(f"{{{ATOM}}}id") for el in base_entries}
    extras = [e for e in extras if e["id"] not in base_ids]  # CS registry wins duplicate pages

    for child in list(feed):
        if child.tag == f"{{{ATOM}}}entry":
            feed.remove(child)
    generator = feed.find(f"{{{ATOM}}}generator")
    if generator is not None:
        generator.set("uri", GITHUB_BASE)
        generator.text = "build_walkthrough_release_feed.py"

    all_entries = base_entries + [_entry_element(e) for e in extras]
    all_entries.sort(key=lambda el: el.findtext(f"{{{ATOM}}}updated") or "", reverse=True)
    for el in all_entries:
        feed.append(el)
    feed.find(f"{{{ATOM}}}updated").text = all_entries[0].findtext(f"{{{ATOM}}}updated")

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def main(argv: list[str] | None = None) -> int:
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    root = ROOT
    text = build(root)
    path = root / "site" / "feed.xml"
    on_disk = path.read_text(encoding="utf-8") if path.is_file() else ""
    if check:
        ok = on_disk == text
        print(json.dumps({"check": True, "in_sync": ok}))
        return 0 if ok else 1
    if on_disk != text:
        path.write_text(text, encoding="utf-8")
        print(json.dumps({"check": False, "wrote": str(path)}))
    else:
        print(json.dumps({"check": False, "wrote": None, "in_sync": True}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
