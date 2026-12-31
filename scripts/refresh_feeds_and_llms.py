#!/usr/bin/env python3
"""Wave 254 (2026-12-21): regenerate ``site/feed.xml`` (Atom) and
``site/llms.txt`` from the committed corpus — single source of truth, zero
hand-maintained feed data.

WHY THIS EXISTS
    ``site/feed.xml`` had drifted to 26 entries while the published corpus
    reached 36 case studies (CS 01-CS 36), and ``site/llms.txt`` carried
    hand-curated one-liners that silently rotted (CS 29 shipped an empty
    description; the Portfolio Home line still said "26-study catalog").
    Both files are DISCOVERY SURFACES (pinned by
    ``test_wave100_link_integrity_and_secret_free_pins.py`` and
    ``test_playbook_crosslinks.py``): every absolute URL they advertise must
    resolve to a committed file under ``site/``, and they must keep the
    ``docs/INDEX.md`` + playbook crosslinks intact. A generator derived from
    the corpus makes that structural instead of remembered.

SOURCE OF TRUTH (all committed files, stdlib parsing, no network)
    1. ``docs/INDEX.md`` section-2 matrix — one ``| **CS NN** |`` row per
       study; the row's ``../site/<page>.html`` target is the canonical page.
       This is the only source that covers CS 21-CS 23 (flagship HTML pages
       with no markdown case study) and CS 29 (whose page title carries no
       "CS NN" prefix).
    2. Each rendered HTML page — ``<link rel="canonical">`` (absolute public
       URL), ``<title>``, JSON-LD ``description`` / ``keywords`` / ``about`` /
       ``datePublished`` / ``dateModified``, falling back to
       ``<meta name="description">``.
    3. ``case-studies/*.md`` ``**Date:**`` header — per-study date fallback
       for pages whose JSON-LD carries no date.

LAWS PINNED BY test_wave254_refresh_feeds_and_llms_pins.py
    L1 COVERAGE: every INDEX.md ``CS NN`` row appears exactly once in both
       outputs, keyed by its page's canonical URL; ``llms.txt`` lists them
       ascending, ``feed.xml`` newest-first (descending).
    L2 DERIVED TEXT: llms.txt line = ``- [CS NN — Title](canonical): desc``;
       feed entry title = ``CS NN: Title``; entry id/link = canonical;
       ``<summary>`` = page description; ``<category>`` = JSON-LD keywords
       (or ``about`` joined) when the page provides one; feed ``<updated>``
       = the newest entry date; top-level ``<updated>`` = max entry date.
    L3 DETERMINISM: generation is a pure function of the committed tree —
       two runs are byte-identical, and ``--check`` returns rc 0 on an
       in-sync tree, rc 1 on drift, rc 2 on a broken registry.
    L4 NON-DESTRUCTIVE DEFAULTS: ``--dry-run`` writes nothing; ``--check``
       writes nothing; only the default write mode touches the two files.
    L5 CROSSLINKS INTACT: regenerated ``llms.txt`` keeps the ``docs/INDEX.md``
       and playbook references (the discovery-surface contract), and the
       study counts in the prose tracks the registry size.

CLI
    python3 scripts/refresh_feeds_and_llms.py            # write both files
    python3 scripts/refresh_feeds_and_llms.py --dry-run  # print, write nothing
    python3 scripts/refresh_feeds_and_llms.py --check    # rc 0/1/2, no writes
    python3 scripts/refresh_feeds_and_llms.py --root <dir>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from xml.sax.saxutils import escape

PUBLIC_BASE = "https://jonathonhendersonphd.com"
FEED_TITLE = "Jonathon Henderson, PhD — AI Evaluation & Agentic Systems Case Studies"
FEED_SUBTITLE = (
    "{count} quantified AI evaluation, LLM/VLM judge calibration, "
    "multi-provider router failover, and agentic reliability case studies "
    "with offline reproducers."
)
GENERATOR_URI = "https://github.com/JhendersonPHD/ai-eval-portfolio"
GENERATOR_NAME = "refresh_feeds_and_llms.py"
AUTHOR_NAME = "Jonathon Henderson, PhD"
AUTHOR_EMAIL = "jhendersonphd@gmail.com"
# Frozen fallback for a study whose page JSON-LD and markdown header both
# lack a date. A constant keeps generation deterministic (never "now").
DEFAULT_UPDATED = "2026-12-03T00:00:00Z"
TITLE_SUFFIX = " — Jonathon Henderson"
_CS_PREFIX_RX = re.compile(r"^CS (\d{1,2})\s*[—–:]\s*")
_INDEX_ROW_RX = re.compile(r"^\|\s*\*\*CS (\d{1,2})\*\*\s*\|(.*)$")
_SITE_LINK_RX = re.compile(r"\]\(\.\./site/([^)#\s]+\.html)\)")
_CANONICAL_RX = re.compile(r'<link rel="canonical" href="([^"]+)"')
_TITLE_RX = re.compile(r"<title>(.*?)</title>", re.S)
_META_DESC_RX = re.compile(r'<meta name="description" content="([^"]*)"')
_JSONLD_RX = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.S
)
_MD_DATE_RX = re.compile(r"^\*\*Date:\*\*\s*(\d{4})-(\d{2})-(\d{2})", re.M)

# --- llms.txt static template (prose sections; CS block + counts injected).
# Tokens: __COUNT__ = registry size, __MAXCS__ = largest CS number (2-digit),
# __CS_BLOCK__ = generated "- [CS NN — Title](url): desc" lines.
LLMS_TEMPLATE = """\
# Jonathon Henderson, PhD — AI Evaluation & Agentic Reliability Engineer

> Deterministic, evidence-backed AI evaluation and agentic reliability portfolio
> (__COUNT__ quantified case studies + interactive zero-backend simulators + fixed-scope
> $4,500 5-Day AI Eval & Reliability Audit). Every headline number traces to a
> committed offline reproducer under `runs/` in the repository; negative results ship.

## Profile
- Name: Jonathon Henderson, PhD (GitHub: `JhendersonPHD`)
- Focus: Staff/Senior AI Evaluation Engineering, LLM/VLM judge calibration, agentic
  tool-call & computer-use grounding gates, multi-provider router failover, and
  offline pytest/DeepEval regression suites.
- Availability: Open to Staff/Senior AI Evaluation & Reliability roles and fixed-scope
  B2B reliability audits (remote-capable).
- Contact: jhendersonphd@gmail.com
- Source Repository: https://github.com/JhendersonPHD/ai-eval-portfolio
- On-Site Playbook Linked Index (CS 01-CS __MAXCS__): https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md
- On-Site Enterprise AI Evaluation Practice Playbook: https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md
- Playbook Templates (01-06): https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/01-day1-vpc-intake-and-otel-schema.md | https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/02-golden-set-curation-and-wilson-gate.md | https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/03-judge-calibration-and-degeneracy-gate.md | https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/04-pareto-agentic-cua-harness-spec.md | https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/05-owasp-agentic-redteam-and-release-gates.md | https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md

## $4,500 5-Day AI Eval & Reliability Audit
- Terms: $4,500 fixed fee · 5 business days · 100% read-only (zero production writes) ·
  one executive readout + runnable offline regression gate, no retainer.
- Scope: 60-case adversarial and negative-control corpus replayed against your LLM,
  RAG, computer-use agent, or multi-model router surface; ranked failure telemetry with
  95% Wilson confidence intervals; copy-paste remediation patches.
- [Audit Overview & Engagement Scope](https://jonathonhendersonphd.com/audit.html): Fixed-scope $4,500 5-day audit overview, failure modes caught, and deliverables.
- [Interactive 1-Page Statement of Work (SOW)](https://jonathonhendersonphd.com/audit-sow.html): Pre-fillable 1-page Letter SOW with stack presets (`?stack=coding|rag|router&company=...`).
- [Sample Day-5 Executive Readout](https://jonathonhendersonphd.com/audit-sample-deliverable.html): Full anonymized Day-5 readout across Coding/CUA Agent, Regulated RAG, and Multi-Model Router stacks (`?stack=coding|rag|router&company=...`).
- [Published On-Site Practice Linked Index (CS 01-CS __MAXCS__)](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md): Bidirectional index linking all __COUNT__ studies to the 6-part On-Site Enterprise AI Evaluation Practice Playbook and 6 clone-ready templates (`docs/templates/01..06`).
- [On-Site Enterprise AI Evaluation Practice Playbook](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md): Air-gapped VPC SOP, OTel `gen_ai.*` intake, Wilson CIs, Cohen's kappa / Krippendorff's alpha calibration, 3-D Pareto, OWASP ASI01-ASI10 gates, and $25K-$45K 2-week SOW kit.
- [2-Week On-Site SOW & Day-10 Handover Template](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md): Ready-to-customize 10-day VPC engagement agreement.

## Case Studies (__COUNT__ Quantified Studies)
__CS_BLOCK__

## Interactive Surfaces & Discovery
- [Portfolio Home](https://jonathonhendersonphd.com/): Executive overview, __COUNT__-study catalog, and stack entry points.
- [Executive Recruiter Pack](https://jonathonhendersonphd.com/recruiter-pack.html): Key Flagship Projects -> 2026 Hiring Rubric Summary Table (CS 01–CS __MAXCS__).
- [60-Second Hiring-Manager Proof Matrix](https://jonathonhendersonphd.com/proof-matrix.html): Maps five Staff+ AI evaluation pillars and six hiring-manager skill clusters to all __COUNT__ case studies with measured deltas and runnable commands.
- [Live Interview Mode](https://jonathonhendersonphd.com/interview-mode.html): Structured 3-minute system-design walkthrough cards and principal-panel trade-off Q&A.
- [Interactive Eval Playground](https://jonathonhendersonphd.com/playground.html): Zero-backend in-browser simulators for judge stability, routing failover, CUA grounding, memory drift, Unified-KV recovery, RDNA4 speculative inference, and Viseme motion-graph scheduling.
- [Production Architecture Tour](https://jonathonhendersonphd.com/architecture.html): End-to-end architecture walkthrough of the evaluation harness and verification gates.
- [Eval Reproduction Guide](https://jonathonhendersonphd.com/eval-reproduction-guide.html): Plain-English guide to reproducing every flagship AI-eval harness offline — one-command regeneration, per-project pytest steps, and the determinism law (seed 42, timestamp-free artifacts, byte-identical re-renders).
- [Agent-Readable Index (JSON-LD)](https://jonathonhendersonphd.com/agent-index.html): Structured Schema.org JSON-LD catalog of all portfolio artifacts.
- [Full Portfolio Digest (llms-full.txt)](https://jonathonhendersonphd.com/llms-full.txt): Expanded machine-readable digest of all __COUNT__ case studies, reproducer paths, measured deltas, and $4,500 5-Day Audit scope.
- [XML Sitemap](https://jonathonhendersonphd.com/sitemap.xml): Generated canonical index of all published HTML pages.
- [Crawler Policy (robots.txt)](https://jonathonhendersonphd.com/robots.txt): Allows search and citation bots (GPTBot, OAI-SearchBot, ClaudeBot, Claude-SearchBot, PerplexityBot); disallows training-corpus collectors (Google-Extended, CCBot, anthropic-ai).
"""


@dataclass(frozen=True)
class Study:
    """One published case study, fully derived from committed files."""

    number: int
    title: str  # page title WITHOUT the "CS NN — " prefix / author suffix
    canonical: str  # absolute public URL of the rendered page
    description: str  # JSON-LD description, else meta description, else ""
    category: str | None  # JSON-LD keywords, else `about` joined, else None
    updated: str  # RFC 3339 UTC timestamp


class RegistryError(RuntimeError):
    """A docs/INDEX.md row points at a page that cannot be read."""


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _jsonld_blocks(page_text: str) -> list[dict]:
    out: list[dict] = []
    for block in _JSONLD_RX.findall(page_text):
        try:
            payload = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            out.append(payload)
    return out


def _category_from_jsonld(blocks: list[dict]) -> str | None:
    for payload in blocks:
        keywords = payload.get("keywords")
        if isinstance(keywords, str) and keywords.strip():
            return keywords.strip()
        if isinstance(keywords, (list, tuple)) and keywords:
            joined = ", ".join(str(k).strip() for k in keywords if str(k).strip())
            if joined:
                return joined
    for payload in blocks:
        about = payload.get("about")
        if isinstance(about, str) and about.strip():
            return about.strip()
        if isinstance(about, (list, tuple)) and about:
            joined = ", ".join(str(a).strip() for a in about if str(a).strip())
            if joined:
                return joined
    return None


def _date_from_jsonld(blocks: list[dict]) -> str | None:
    for key in ("datePublished", "dateModified"):
        for payload in blocks:
            value = payload.get(key)
            if isinstance(value, str):
                match = re.match(r"^(\d{4}-\d{2}-\d{2})", value.strip())
                if match:
                    return match.group(1) + "T00:00:00Z"
    return None


def _normalize_title(raw_title: str) -> str:
    title = unescape(raw_title).strip()
    if title.endswith(TITLE_SUFFIX):
        title = title[: -len(TITLE_SUFFIX)].rstrip()
    # Keep the numeric prefix in the title string ONLY as provenance; the
    # renderers re-attach "CS NN — " / "CS NN: " from Study.number so a page
    # that spells the prefix differently still renders identically.
    title = _CS_PREFIX_RX.sub("", title, count=1).strip()
    return title


def _md_date(root: Path, md_rel: str | None) -> str | None:
    if not md_rel:
        return None
    md_path = root / md_rel
    if not md_path.is_file():
        return None
    match = _MD_DATE_RX.search(_read(md_path)[:2000])
    if not match:
        return None
    y, m, d = match.groups()
    return f"{y}-{m}-{d}T00:00:00Z"


def _index_rows(root: Path) -> list[tuple[int, str | None, str]]:
    """Parse docs/INDEX.md matrix rows -> [(cs_number, md_rel, site_rel)].

    ``md_rel`` is ``case-studies/<file>.md`` when the row links one, else
    None (CS 21-CS 23 flagship rows carry ``*(Interactive Flagship HTML)*``).
    ``site_rel`` is the page path relative to ``site/``.
    """
    index_path = root / "docs" / "INDEX.md"
    if not index_path.is_file():
        raise RegistryError(f"missing {index_path}")
    rows: list[tuple[int, str | None, str]] = []
    for line in _read(index_path).splitlines():
        match = _INDEX_ROW_RX.match(line)
        if not match:
            continue
        number = int(match.group(1))
        rest = match.group(2)
        site_links = _SITE_LINK_RX.findall(rest)
        if not site_links:
            raise RegistryError(f"INDEX.md CS {number:02d} row has no ../site/*.html link")
        md_match = re.search(r"\]\((\.\./case-studies/[^)#\s]+\.md)\)", rest)
        md_rel = md_match.group(1)[3:] if md_match else None
        rows.append((number, md_rel, site_links[0]))
    if not rows:
        raise RegistryError("docs/INDEX.md carries no CS matrix rows")
    numbers = [n for n, _, _ in rows]
    if len(set(numbers)) != len(numbers):
        dupes = sorted({n for n in numbers if numbers.count(n) > 1})
        raise RegistryError(f"duplicate CS numbers in INDEX.md matrix: {dupes}")
    return sorted(rows)


def build_registry(root: Path) -> list[Study]:
    """Derive the full case-study registry from the committed tree."""
    studies: list[Study] = []
    for number, md_rel, site_rel in _index_rows(root):
        page_path = root / "site" / site_rel
        if not page_path.is_file():
            raise RegistryError(
                f"INDEX.md CS {number:02d} points at missing page site/{site_rel}"
            )
        page_text = _read(page_path)
        blocks = _jsonld_blocks(page_text)
        canonical_match = _CANONICAL_RX.search(page_text)
        if canonical_match:
            canonical = canonical_match.group(1).strip()
        else:
            canonical = PUBLIC_BASE + "/" + site_rel
        title_match = _TITLE_RX.search(page_text)
        title = _normalize_title(title_match.group(1)) if title_match else f"Case Study {number:02d}"
        description = ""
        for payload in blocks:
            value = payload.get("description")
            if isinstance(value, str) and value.strip():
                description = unescape(value).strip()
                break
        if not description:
            meta = _META_DESC_RX.search(page_text)
            if meta:
                description = unescape(meta.group(1)).strip()
        updated = _date_from_jsonld(blocks) or _md_date(root, md_rel) or DEFAULT_UPDATED
        studies.append(
            Study(
                number=number,
                title=title,
                canonical=canonical,
                description=description,
                category=_category_from_jsonld(blocks),
                updated=updated,
            )
        )
    studies.sort(key=lambda s: s.number)
    return studies


def load_oss_tools(root: Path) -> list[dict[str, str]]:
    """Derive the open-source eval-tool roster from ``site/oss-suite-data.js``.

    Returns ``[{"id", "desc", "page"}]`` with ``page`` = the tool's first
    on-site explorer page (site-root-relative, fragment stripped). Read-only,
    deterministic; a missing/malformed island yields ``[]`` so the case-study
    surface still generates (the roster parity gate reports the absence).
    """
    island = root / "site" / "oss-suite-data.js"
    if not island.is_file():
        return []
    text = _read(island)
    match = re.search(r"window\.__OSS_SUITE__\s*=\s*", text)
    if not match:
        return []
    body = text[match.end():].strip()
    while body.endswith(";"):
        body = body[:-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return []
    tools = data.get("tools")
    if not isinstance(tools, list):
        return []
    out: list[dict[str, str]] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        tid = tool.get("id")
        if not isinstance(tid, str) or not tid:
            continue
        page = ""
        for explorer in tool.get("explorers") or []:
            href = str((explorer or {}).get("href", "")).split("#", 1)[0].strip()
            if href and not href.startswith(("http://", "https://")):
                page = href.lstrip("./").lstrip("/")
                break
        if not page:
            continue
        desc = re.sub(r"\s+", " ", str(tool.get("desc", ""))).strip()
        out.append({"id": tid, "desc": desc, "page": page})
    return out


def render_oss_tools_block(tools: list[dict[str, str]]) -> str:
    """llms.txt H2 file-list for the OSS eval tools (empty string when none)."""
    if not tools:
        return ""
    lines = [f"## Open-Source AI Eval Tools ({len(tools)} tools)"]
    for tool in tools:
        lines.append(
            f"- [{tool['id']}]({PUBLIC_BASE}/{tool['page']}): {tool['desc']}"
        )
    return "\n".join(lines) + "\n"


def render_llms_txt(studies: list[Study], root: Path | None = None) -> str:
    """L2: ascending CS list inside the frozen prose template.

    When ``root`` is supplied the OSS eval-tool roster from
    ``site/oss-suite-data.js`` is appended as a derived H2 section.
    """
    max_cs = max(s.number for s in studies)
    cs_block = "\n".join(
        f"- [CS {s.number:02d} — {s.title}]({s.canonical}): {s.description}"
        for s in studies
    )
    text = (
        LLMS_TEMPLATE.replace("__COUNT__", str(len(studies)))
        .replace("__MAXCS__", f"{max_cs:02d}")
        .replace("__CS_BLOCK__", cs_block)
    )
    if root is not None:
        text += render_oss_tools_block(load_oss_tools(root))
    return text


def render_feed_xml(studies: list[Study]) -> str:
    """L2: Atom feed, newest study first, byte-deterministic."""
    count = len(studies)
    newest = max(s.updated for s in studies)
    lines: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f"  <id>{PUBLIC_BASE}/feed.xml</id>",
        f"  <title>{escape(FEED_TITLE)}</title>",
        f"  <subtitle>{escape(FEED_SUBTITLE.format(count=count))}</subtitle>",
        f'  <link href="{PUBLIC_BASE}/feed.xml" rel="self" type="application/atom+xml"/>',
        f'  <link href="{PUBLIC_BASE}/" rel="alternate" type="text/html"/>',
        f"  <updated>{newest}</updated>",
        "  <author>",
        f"    <name>{escape(AUTHOR_NAME)}</name>",
        f"    <email>{escape(AUTHOR_EMAIL)}</email>",
        f"    <uri>{PUBLIC_BASE}/</uri>",
        "  </author>",
        f'  <generator uri="{GENERATOR_URI}">{GENERATOR_NAME}</generator>',
    ]
    for study in sorted(studies, key=lambda s: s.number, reverse=True):
        lines.append("  <entry>")
        lines.append(f"    <id>{escape(study.canonical)}</id>")
        lines.append(f"    <title>{escape(f'CS {study.number:02d}: {study.title}')}</title>")
        lines.append(
            f'    <link href="{escape(study.canonical)}" rel="alternate" type="text/html"/>'
        )
        lines.append(f"    <updated>{study.updated}</updated>")
        if study.category:
            lines.append(f'    <category term="{escape(study.category)}"/>')
        lines.append(f'    <summary type="text">{escape(study.description)}</summary>')
        lines.append("  </entry>")
    lines.append("</feed>")
    return "\n".join(lines) + "\n"


def generate(root: Path) -> tuple[str, str]:
    """Return (feed_xml, llms_txt) for the committed tree under ``root``."""
    studies = build_registry(root)
    return render_feed_xml(studies), render_llms_txt(studies, root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Regenerate site/feed.xml + site/llms.txt from the corpus."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="portfolio root (default: this script's parent directory)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="print both artifacts to stdout; write nothing",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="rc 0 when the committed files match generation, 1 on drift",
    )
    parser.add_argument(
        "--llms-only",
        action="store_true",
        help="write/check site/llms.txt only; site/feed.xml is owned by "
             "scripts/build_feed.py (W408) and is left untouched",
    )
    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    try:
        feed_text, llms_text = generate(root)
    except RegistryError as exc:
        print(f"refresh_feeds_and_llms: ERROR: {exc}", file=sys.stderr)
        return 2

    feed_path = root / "site" / "feed.xml"
    llms_path = root / "site" / "llms.txt"

    if args.dry_run:
        sys.stdout.write(feed_text)
        sys.stdout.write("\n--- llms.txt ---\n")
        sys.stdout.write(llms_text)
        return 0

    if args.check:
        drift = []
        if not args.llms_only and (
            not feed_path.is_file() or _read(feed_path) != feed_text
        ):
            drift.append(feed_path.relative_to(root).as_posix())
        if not llms_path.is_file() or _read(llms_path) != llms_text:
            drift.append(llms_path.relative_to(root).as_posix())
        if drift:
            print(f"refresh_feeds_and_llms: DRIFT in {', '.join(drift)}", file=sys.stderr)
            return 1
        print("refresh_feeds_and_llms: in sync (feed.xml + llms.txt)")
        return 0

    if not args.llms_only:
        feed_path.write_text(feed_text, encoding="utf-8")
    llms_path.write_text(llms_text, encoding="utf-8")
    studies = build_registry(root)
    print(
        f"refresh_feeds_and_llms: wrote site/llms.txt ({len(studies)} studies, "
        f"{len(load_oss_tools(root))} OSS tools)"
        + ("" if args.llms_only else f" and site/feed.xml ({len(studies)} entries)")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())