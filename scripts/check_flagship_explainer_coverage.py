#!/usr/bin/env python3
"""check_flagship_explainer_coverage.py — flagship project card -> deep dive ->
visual explainer -> chapter-cue COMPLETENESS checker (HTML -> MD / JSON).

Pure stdlib (``html.parser`` + ``pathlib`` + ``json`` + ``re``), read-only,
offline: no network, no browser, no third-party parser. Strict L2/L3 air-gap —
the only inputs are HTML pages, the chapter registry and the files they
reference on disk.

Scope (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md, Directive B Batch 1 +
Batch 2): the 12 flagship targets — the 6 dedicated case studies and the 6
flagship standalone projects. A flagship target is IN SCOPE when an
``<article class="card">`` on the index page links to it; a flagship target
with no card at all is itself a finding.

Laws
----
Card -> deep dive
  K1 ``flagship_card_missing``      a flagship deep-dive page is linked by no
                                    project card on the index page.
  K2 ``deepdive_target_missing``    a card for a flagship target exposes no
                                    ``<a href>`` at all.
  K3 ``deepdive_target_broken``     the card's deep-dive href is absent on
                                    disk or uses an unsupported scheme.
  K4 ``deepdive_target_remote``     the card's deep-dive href is remote
                                    (air-gap violation).

Deep dive -> visual explainer
  E1 ``explainer_section_missing``  the deep-dive page carries no visual
                                    explainer section
                                    (``class="video-explainer"`` /
                                    ``data-explainer``).
  E2 ``explainer_video_missing``    the explainer section embeds no
                                    ``<video>``.
  E3 ``explainer_src_missing``      a referenced mp4 / poster is absent on
                                    disk (or the ``<video>`` has no source).
  E4 ``explainer_preload_tax``      ``<video>`` without ``preload="none"``.
  E5 ``explainer_cta_missing``      the explainer section exposes no
                                    deep-dive CTA (``ve-cta`` / ``ex-cta`` /
                                    ``more`` / ``deep`` class, or an
                                    ``aria-controls`` drawer) whose target
                                    resolves in the same document.
  E6 ``manifest_parity``            the explainer mp4 / poster is absent from
                                    ``media/videos/manifest.json`` (enforced
                                    only when that manifest exists).

Explainer -> chapter cues (``site/video-chapters.js``, the W3C-WebVTT-shaped
``{t, end, label}`` beat registry, https://www.w3.org/TR/webvtt1/)
  C1 ``chapter_cues_missing``       the explainer mp4 has no registry track.
  C2 ``chapter_cue_count``          fewer than 2 cues.
  C3 ``chapter_cue_start``          the first cue does not start at 0.0.
  C4 ``chapter_cue_gap``            a cue does not start exactly where the
                                    previous cue ended (gap OR overlap).
  C5 ``chapter_cue_nonpositive``    a cue whose ``end`` is not after its
                                    ``t``.
  C6 ``chapter_cue_label``          a cue with an empty or duplicated label.
  C7 ``chapter_cue_end_mismatch``   the last cue does not end at the
                                    manifest ``duration_s`` (when known).

Payload schema: l3-portfolio/flagship-explainer-coverage/v1
Deterministic: no clock, no randomness; findings sorted by (target, rule,
detail). Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/flagship-explainer-coverage/v1"
REPORT_NAME = "flagship-explainer-coverage"
FLOAT_TOL = 1e-6

# Spec Directive B, Batch 1 (dedicated case studies) + Batch 2 (flagship
# standalone projects). Site-root-relative deep-dive routes.
FLAGSHIP_TARGETS: Tuple[str, ...] = (
    "case-studies/qwen4-3toad-mtp-cache-agent914.html",
    "case-studies/rdna4-moe-speculative-inference-failover.html",
    "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
    "case-studies/streaming-voice-vision-taint-a11y-verification.html",
    "case-studies/unified-kv-vulkan-inference-recovery.html",
    "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
    "eval-monitor-studio.html",
    "jepa-world-model-latent-prediction-eval.html",
    "jepa-vs-llm-eval-translation-matrix.html",
    "adversarial-guardrail-rag-eval.html",
    "coding-rl-verifiable-rewards-eval.html",
    "safety-eval-pipeline.html",
)

CARD_CLASSES = {"card", "explainer-card"}
DEEP_CLASSES = {"more", "ex-cta", "deep", "deep-link", "deep-cta", "ve-cta"}
EXPLAINER_CLASSES = {"video-explainer"}
EXPLAINER_ATTRS = ("data-explainer",)
REMOTE_PREFIXES = ("http://", "https://", "//")
UNSUPPORTED_SCHEMES = ("mailto:", "javascript:", "tel:", "data:")

_REGISTRY_RE = re.compile(
    r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*\})\s*;?\s*$", re.S)


def _tokens(value: Optional[str]) -> List[str]:
    return (value or "").split()


class _PageParser(HTMLParser):
    """Collect project cards, explainer sections, document ids and scripts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: List[Dict[str, Any]] = []
        self.explainers: List[Dict[str, Any]] = []
        self.ids: set = set()
        self._card: Optional[Dict[str, Any]] = None
        self._card_depth = 0
        self._ex: Optional[Dict[str, Any]] = None
        self._ex_depth = 0
        self._video: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs) -> None:
        a = {k: (v if v is not None else "") for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        classes = _tokens(a.get("class"))
        if self._card is None and tag == "article" and (set(classes) & CARD_CLASSES):
            self._card_depth = 1
            self._card = {"label": "", "hrefs": [], "deep": []}
            self.cards.append(self._card)
            return
        if self._card is not None:
            if tag == "article":
                self._card_depth += 1
            elif tag == "a" and a.get("href"):
                href = a["href"].strip()
                self._card["hrefs"].append(href)
                if set(classes) & DEEP_CLASSES:
                    self._card["deep"].append(href)
            elif tag in ("h2", "h3", "h4") and not self._card["label"]:
                self._card["label"] = tag
        if self._ex is None and (
                (set(classes) & EXPLAINER_CLASSES)
                or any(k in a for k in EXPLAINER_ATTRS)):
            self._ex_depth = 1
            self._ex = {"videos": [], "ctas": [], "classes": classes}
            self.explainers.append(self._ex)
            return
        if self._ex is not None:
            if tag in ("section", "div", "article"):
                self._ex_depth += 1
            if tag == "video":
                self._video = {"poster": a.get("poster", ""),
                               "src": a.get("src", ""),
                               "sources": [],
                               "preload": a.get("preload")}
                self._ex["videos"].append(self._video)
            elif tag == "source" and self._video is not None and a.get("src"):
                self._video["sources"].append(a["src"])
            elif tag in ("a", "button"):
                href = a.get("href", "")
                if (set(classes) & DEEP_CLASSES) or "aria-controls" in a:
                    self._ex["ctas"].append({
                        "href": href.strip(),
                        "controls": a.get("aria-controls", ""),
                    })

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "video":
            self._video = None
        if self._card is not None and tag == "article":
            self._card_depth -= 1
            if self._card_depth <= 0:
                self._card = None
        if self._ex is not None and tag in ("section", "div", "article"):
            self._ex_depth -= 1
            if self._ex_depth <= 0:
                self._ex = None


def _resolve(site: Path, page_dir: Path, ref: str) -> Optional[Path]:
    """Map a page-relative / root-relative ref to a path under ``site``."""
    rel = ref.split("?", 1)[0].split("#", 1)[0]
    if not rel:
        return None
    base = site if rel.startswith("/") else page_dir
    return (base / rel.lstrip("/")).resolve()


def _site_rel(site: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(site.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _load_manifest(site: Path) -> Optional[List[Dict[str, Any]]]:
    manifest = site / "media" / "videos" / "manifest.json"
    if not manifest.is_file():
        return None
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    entries = raw if isinstance(raw, list) else raw.get("videos", [])
    return [e for e in entries if isinstance(e, dict)]


def _load_registry(site: Path) -> Dict[str, Any]:
    """``site/video-chapters.js`` -> ``{beat, videos}`` (empty when absent)."""
    js = site / "video-chapters.js"
    if not js.is_file():
        return {"beat": None, "videos": {}}
    text = js.read_text(encoding="utf-8").strip()
    m = _REGISTRY_RE.search(text)
    if m is None:
        return {"beat": None, "videos": {}}
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError:
        return {"beat": None, "videos": {}}
    videos = data.get("videos") if isinstance(data, dict) else None
    return {"beat": data.get("beat") if isinstance(data, dict) else None,
            "videos": videos if isinstance(videos, dict) else {}}


def _chapter_findings(target: str, mp4: str,
                      cues: Optional[List[Dict[str, Any]]],
                      duration: Optional[float]) -> List[Dict[str, str]]:
    """C1-C7 over one explainer's chapter-cue track."""
    out: List[Dict[str, str]] = []

    def add(rule: str, detail: str) -> None:
        out.append({"target": target, "rule": rule, "detail": detail})

    if cues is None:
        add("chapter_cues_missing", f"no chapter track in video-chapters.js: {mp4}")
        return out
    if len(cues) < 2:
        add("chapter_cue_count", f"{len(cues)} cue(s); at least 2 required")
    if cues:
        first = float(cues[0].get("t", -1.0))
        if abs(first) > FLOAT_TOL:
            add("chapter_cue_start", f"first cue starts at {first}, expected 0.0")
    seen: Dict[str, int] = {}
    for i, cue in enumerate(cues):
        try:
            t = float(cue.get("t"))
            end = float(cue.get("end"))
        except (TypeError, ValueError):
            add("chapter_cue_nonpositive", f"cue {i} has a non-numeric t/end")
            continue
        if end - t <= FLOAT_TOL:
            add("chapter_cue_nonpositive",
                f"cue {i} end {end} is not after t {t}")
        if i:
            prev_end = float(cues[i - 1].get("end", t))
            if abs(t - prev_end) > FLOAT_TOL:
                add("chapter_cue_gap",
                    f"cue {i} starts at {t} but cue {i - 1} ends at {prev_end}")
        label = str(cue.get("label", "")).strip()
        if not label:
            add("chapter_cue_label", f"cue {i} has an empty label")
        else:
            seen[label] = seen.get(label, 0) + 1
    for label, count in sorted(seen.items()):
        if count > 1:
            add("chapter_cue_label", f"label repeated {count}x: {label}")
    if cues and duration is not None:
        last_end = float(cues[-1].get("end", -1.0))
        if abs(last_end - float(duration)) > FLOAT_TOL:
            add("chapter_cue_end_mismatch",
                f"last cue ends at {last_end}, manifest duration is {duration}")
    return out


def audit(site: Path, page: Path) -> Dict[str, Any]:
    """Index page + every flagship deep-dive page -> one payload."""
    index_html = page.read_text(encoding="utf-8")
    index = _PageParser()
    index.feed(index_html)

    manifest = _load_manifest(site)
    manifest_mp4 = {Path(str(e["mp4"])).name: e for e in manifest
                    if e.get("mp4")} if manifest is not None else {}
    manifest_posters = {Path(str(e["poster"])).name for e in manifest
                        if e.get("poster")} if manifest is not None else set()
    registry = _load_registry(site)

    findings: List[Dict[str, str]] = []
    rows: List[Dict[str, Any]] = []

    def add(target: str, rule: str, detail: str) -> None:
        findings.append({"target": target, "rule": rule, "detail": detail})

    # -- index cards -> flagship targets ---------------------------------
    # A LOCAL href maps to a target by its resolved site-relative path
    # (exact match, whether or not the file exists). A REMOTE or
    # UNSUPPORTED-SCHEME href cannot be resolved, so it maps by the
    # flagship basename its path tail names — otherwise a card whose
    # deep-dive link went remote would be misreported as "no card at all".
    by_basename = {Path(t).name: t for t in FLAGSHIP_TARGETS}
    card_by_target: Dict[str, Dict[str, Any]] = {}
    for card in index.cards:
        for href in card["hrefs"]:
            low = href.lower()
            rel: Optional[str] = None
            if low.startswith(REMOTE_PREFIXES) or low.startswith(UNSUPPORTED_SCHEMES):
                # Take the last path-ish segment: a scheme href such as
                # ``data:text/html,<page>`` keeps its tail after the comma.
                tail = href.split("?", 1)[0].split("#", 1)[0]
                tail = tail.replace(",", "/").rsplit("/", 1)[-1]
                rel = by_basename.get(tail)
            else:
                path = _resolve(site, page.parent, href)
                if path is None:
                    continue
                candidate = _site_rel(site, path)
                rel = candidate if candidate in FLAGSHIP_TARGETS else None
            if rel is not None:
                card_by_target.setdefault(rel, {"href": href, "deep": card["deep"]})

    for target in FLAGSHIP_TARGETS:
        entry = card_by_target.get(target)
        deepdive_ok = False
        if entry is None:
            add(target, "flagship_card_missing",
                "no project card on the index page links to this target")
        else:
            href = entry["href"]
            low = href.lower()
            if not entry["deep"]:
                add(target, "deepdive_target_missing",
                    "card exposes no deep-dive anchor (more/ex-cta/deep/ve-cta)")
            if low.startswith(REMOTE_PREFIXES):
                add(target, "deepdive_target_remote",
                    f"deep-dive href is remote (air-gap): {href}")
            else:
                # A scheme href (data:, mailto:) that named a flagship tail
                # resolves to no file on disk -> deepdive_target_broken.
                path = _resolve(site, page.parent, href)
                if path is None or not path.is_file():
                    add(target, "deepdive_target_broken",
                        f"deep-dive target absent on disk: {href}")
                else:
                    deepdive_ok = True

        # -- deep-dive page -> explainer section -------------------------
        page_path = site / target
        explainer_ok = False
        video_refs: List[str] = []
        cue_count: Optional[int] = None
        if page_path.is_file():
            dp = _PageParser()
            dp.feed(page_path.read_text(encoding="utf-8"))
            if not dp.explainers:
                add(target, "explainer_section_missing",
                    "deep-dive page carries no video-explainer section")
            else:
                ex = dp.explainers[0]
                if not ex["videos"]:
                    add(target, "explainer_video_missing",
                        "explainer section embeds no <video>")
                for v in ex["videos"]:
                    srcs = ([v["src"]] if v["src"] else []) + list(v["sources"])
                    if not srcs:
                        add(target, "explainer_src_missing",
                            "<video> has neither src nor <source>")
                    for src in srcs:
                        video_refs.append(src)
                        sp = _resolve(site, page_path.parent, src)
                        if sp is None or not sp.is_file():
                            add(target, "explainer_src_missing",
                                f"explainer mp4 absent on disk: {src}")
                            continue
                        explainer_ok = True
                        if manifest is not None and sp.name not in manifest_mp4:
                            add(target, "manifest_parity",
                                f"mp4 not in manifest: {sp.name}")
                        key = _site_rel(site, sp)
                        cues = registry["videos"].get(key)
                        entry_m = manifest_mp4.get(sp.name) if manifest else None
                        duration = (float(entry_m["duration_s"])
                                    if entry_m and entry_m.get("duration_s") is not None
                                    else None)
                        for f in _chapter_findings(target, key, cues, duration):
                            findings.append(f)
                        cue_count = len(cues) if cues is not None else None
                    if v["poster"]:
                        pp = _resolve(site, page_path.parent, v["poster"])
                        if pp is None or not pp.is_file():
                            add(target, "explainer_src_missing",
                                f"explainer poster absent on disk: {v['poster']}")
                        elif manifest is not None and pp.name not in manifest_posters:
                            add(target, "manifest_parity",
                                f"poster not in manifest: {pp.name}")
                    if v["preload"] != "none":
                        add(target, "explainer_preload_tax",
                            f'<video> preload={v["preload"]!r} '
                            '(spec requires "none")')
                if not ex["ctas"]:
                    add(target, "explainer_cta_missing",
                        "explainer section exposes no deep-dive CTA")
                for cta in ex["ctas"]:
                    ref = cta["href"] or ("#" + cta["controls"])
                    if ref.startswith("#"):
                        if ref[1:] not in dp.ids:
                            add(target, "explainer_cta_missing",
                                f"CTA target id absent in page: {ref}")
                    elif ref.lower().startswith(REMOTE_PREFIXES):
                        add(target, "explainer_cta_missing",
                            f"CTA href is remote (air-gap): {ref}")
                    else:
                        cp = _resolve(site, page_path.parent, ref)
                        if cp is None or not cp.is_file():
                            add(target, "explainer_cta_missing",
                                f"CTA target absent on disk: {ref}")
        else:
            add(target, "deepdive_target_broken",
                f"flagship target page absent on disk: {target}")

        rows.append({
            "target": target,
            "card": entry is not None,
            "deepdive_target": deepdive_ok,
            "explainer_section": explainer_ok,
            "video_refs": sorted(set(video_refs)),
            "chapter_cues": cue_count,
        })

    findings.sort(key=lambda f: (f["target"], f["rule"], f["detail"]))
    return {
        "schema": SCHEMA,
        "site": str(site),
        "source": _site_rel(site, page),
        "flagship_targets": list(FLAGSHIP_TARGETS),
        "targets_audited": len(FLAGSHIP_TARGETS),
        "targets_with_card": sum(1 for r in rows if r["card"]),
        "targets_with_deepdive_target": sum(1 for r in rows if r["deepdive_target"]),
        "targets_with_explainer_section": sum(1 for r in rows if r["explainer_section"]),
        "manifest": "media/videos/manifest.json" if manifest is not None else None,
        "registry_tracks": len(registry["videos"]),
        "targets": rows,
        "findings": findings,
        "finding_count": len(findings),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        f"# Flagship explainer + chapter-cue coverage — {payload['source']}",
        "",
        f"- flagship targets: {payload['targets_audited']}",
        f"- with index card: {payload['targets_with_card']}",
        f"- with valid local deep-dive target: {payload['targets_with_deepdive_target']}",
        f"- with visual explainer section: {payload['targets_with_explainer_section']}",
        f"- chapter registry tracks: {payload['registry_tracks']}",
        f"- findings: {payload['finding_count']}",
        "",
        "| target | card | deep dive | explainer | cues |",
        "|---|---|---|---|---|",
    ]
    for row in payload["targets"]:
        cues = "—" if row["chapter_cues"] is None else str(row["chapter_cues"])
        lines.append(
            f"| {row['target']} | {'yes' if row['card'] else 'NO'} | "
            f"{'yes' if row['deepdive_target'] else 'NO'} | "
            f"{'yes' if row['explainer_section'] else 'NO'} | {cues} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['rule']}` — **{f['target']}**: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Flagship card -> deep dive -> explainer -> chapter-cue "
                    "completeness audit")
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
        payload = audit(site, page)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"JSON error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
