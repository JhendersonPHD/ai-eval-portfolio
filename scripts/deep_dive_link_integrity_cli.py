#!/usr/bin/env python3
"""deep_dive_link_integrity_cli.py — explainer-card JSON -> deep-dive target
integrity (W515 / mm4, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22 Directive B).

Standalone pure-stdlib CLI. Reads the local EXPLAINER CARD JSON manifests that
declare, per 30-second explainer, the deep-dive route a visitor clicks through
to, and checks the two things no incumbent checks:

1. a declared ``deep_dive`` **fragment** (``page.html#anchor``) must resolve to a
   real ``id`` / legacy ``<a name>`` in that target page — not to an id-shaped
   literal inside ``<script>`` / ``<style>`` rawtext or an HTML comment, which a
   regex collector would call resolved while no browser can reach it;
2. a card whose deep dive lives in the case-study tree must carry a resolvable
   **case-study id**, and every indexed case study must be reachable from a
   card manifest that declares case studies at all.

Deliberately NOT re-implemented here (each is owned, and each is cited so the
next wave does not re-add it):
  - whole-site ``href`` fragment existence over HTML
    -> ``scripts/internal_link_anchor_integrity_cli.py`` (B3 broken_fragment,
       E3 fragment_phantom_target). This CLI only resolves fragments that a
       CARD JSON declares, which that sweep never reads.
  - deep-dive page EXISTENCE on disk
    -> ``scripts/check_video_meta_parity.py`` (L2, videos manifest),
       ``scripts/check_index_roster_parity.py`` (B2, hooks.json),
       ``scripts/tour_digest.py`` (``broken_deep_dive``, tour-digest entries).
    An unresolvable target is therefore an ADVISORY here (A2) that records the
    fragment laws could not be evaluated.
  - index-page HTML card -> deep-dive completeness
    -> ``scripts/check_flagship_explainer_coverage.py`` (K1-K4) and
       ``scripts/check_video_deepdive_coverage.py`` (D1-D3).

Counting law: IMPORTED, never retyped. The case-study id universe comes from
``tools/case_study_index.py`` (``build_index``), the same builder
``scripts/case_study_badge_reconcile_cli.py`` imports; the ``../``-relative
deep-dive normalisation comes from ``scripts/check_index_roster_parity.py``
(``deep_dive_rel``).

Laws (errors move rc; advisories only with --strict)
----------------------------------------------------
  F1 deepdive_fragment_unresolved  declared ``#fragment`` has no matching
                                   ``id`` / ``<a name>`` in the target page.
  F2 deepdive_fragment_phantom     the fragment matches only an id-shaped
                                   literal inside script/style rawtext or an
                                   HTML comment.
  C1 case_study_id_missing         the deep dive resolves under the
                                   case-study tree but its id is absent from
                                   the case-study index.
  C2 case_study_id_drift           an explicit ``case_study_id`` disagrees
                                   with the resolved target page stem.
  C3 case_study_card_missing       an indexed case study is declared by no
                                   entry of a manifest that declares case
                                   studies at all.

  A1 case_study_id_undeclared      a case-study card declares no explicit
                                   ``case_study_id`` (schema gap; the id is
                                   inferred from the page stem).
  A2 deepdive_target_unresolvable  the target page is absent / remote, so the
                                   fragment laws could not be evaluated.
  A3 deepdive_fragment_empty       the target ends in a bare ``#``.
  A4 case_study_index_unavailable  the case-study index could not be built;
                                   C1/C3 skipped.
  A6 manifest_missing              a built-in manifest is absent on disk.

rc 0 clean / 1 findings (--strict: advisories too) / 2 usage / 3 banned tree.
No clock, no network, no I/O beyond the files named. Findings sorted by
(manifest, law, entry, detail).
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
TOOLS = REPO / "tools"
for _p in (SCRIPTS, TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# The counting laws. Imported, never retyped.
import case_study_index as index_law  # noqa: E402
from check_index_roster_parity import deep_dive_rel  # noqa: E402

SCHEMA = "l3-portfolio/deep-dive-link-integrity/v1"
DEFAULT_SITE = REPO / "site"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
CASE_STUDY_DIR = "case-studies"

# repo-relative card manifests. hooks.json refs are written ``../`` relative to
# site/media/hooks/; deep_dive_rel (imported) normalises them to the site root.
DEFAULT_MANIFESTS: Tuple[str, ...] = (
    "site/media/videos/manifest.json",
    "site/media/hooks/hooks.json",
    "fixtures/tour-digest.json",
)

DEEP_DIVE_KEYS = ("deep_dive", "deepdive", "deep_dive_href")
CASE_STUDY_ID_KEYS = ("case_study_id", "case_study", "cs_id")

ERROR_LAWS = (
    "F1 deepdive_fragment_unresolved",
    "F2 deepdive_fragment_phantom",
    "C1 case_study_id_missing",
    "C2 case_study_id_drift",
    "C3 case_study_card_missing",
)
ADVISORY_LAWS = (
    "A1 case_study_id_undeclared",
    "A2 deepdive_target_unresolvable",
    "A3 deepdive_fragment_empty",
    "A4 case_study_index_unavailable",
    "A6 manifest_missing",
)
SEVERITY = {law: "ERROR" for law in ERROR_LAWS}
SEVERITY.update({law: "ADVISORY" for law in ADVISORY_LAWS})


class _TargetPage(HTMLParser):
    """One pass over a deep-dive target: true ids, legacy names, and the
    id-shaped literals that live in rawtext / comments (unreachable)."""

    _ID_LITERAL = ("id", "name")

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: Set[str] = set()
        self.names: Set[str] = set()
        self.phantom: Set[str] = set()
        self._buf: Optional[List[str]] = None
        self._buftag = ""

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        for key, value in attrs:
            if key is None or value is None:
                continue
            k = key.lower()
            if k == "id":
                self.ids.add(value)
            elif k == "name" and tag.lower() == "a":
                self.names.add(value)
        if tag.lower() in ("script", "style"):
            self._flush()
            self._buf = []
            self._buftag = tag.lower()

    def handle_startendtag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() in ("script", "style"):
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if self._buf is not None and tag.lower() == self._buftag:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._buf is not None:
            self._buf.append(data)

    def handle_comment(self, data: str) -> None:
        self._harvest(data)

    def _flush(self) -> None:
        if self._buf is None:
            return
        self._harvest("".join(self._buf))
        self._buf = None
        self._buftag = ""

    def _harvest(self, body: str) -> None:
        for attr in self._ID_LITERAL:
            for m in re.finditer(
                r"""(?<![\w-])%s\s*=\s*(?:"([^"]*)"|'([^']*)')""" % attr, body, re.I
            ):
                value = m.group(1) if m.group(1) is not None else m.group(2)
                if value:
                    self.phantom.add(value)


def _first_key(entry: Dict[str, Any], keys: Sequence[str]) -> Optional[str]:
    for k in keys:
        if k in entry and entry[k] is not None:
            return str(entry[k])
    return None


def load_entries(path: Path) -> List[Dict[str, Any]]:
    """Card entries of a manifest: a top-level list, or a dict with ``entries``."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = payload.get("entries") or []
    else:
        raise ValueError("%s: unsupported manifest shape" % path)
    return [r for r in rows if isinstance(r, dict)]


def split_target(value: str) -> Tuple[str, str]:
    """``page.html#frag`` -> (normalised page path, decoded fragment)."""
    parts = urlsplit(value.strip())
    return deep_dive_rel(parts.path or value), unquote(parts.fragment)


def parse_target_page(path: Path) -> _TargetPage:
    parser = _TargetPage()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def case_study_ids(case_studies: Path) -> List[str]:
    files = sorted(case_studies.glob("*.html"))
    return [e["id"] for e in index_law.build_index(files)]


def audit_manifest(
    manifest: Path,
    site: Path,
    index_ids: Set[str],
    index_ok: bool,
) -> Tuple[List[Dict[str, Any]], List[str], int, int]:
    findings: List[Dict[str, Any]] = []
    rel = str(manifest.relative_to(REPO)) if manifest.is_relative_to(REPO) else str(manifest)
    entries = load_entries(manifest)
    derived_ids: Set[str] = set()
    case_study_entries = 0

    def add(law: str, entry: str, detail: str, target: str = "") -> None:
        findings.append({
            "manifest": rel,
            "entry": entry,
            "law": law,
            "severity": SEVERITY[law],
            "detail": detail,
            "target": target,
        })

    for i, entry in enumerate(entries):
        name = str(entry.get("slug") or entry.get("id") or "entries[%d]" % i)
        raw = _first_key(entry, DEEP_DIVE_KEYS)
        if raw is None or not raw.strip():
            continue  # "no deep dive declared" is owned by K2 / D1, not here.
        raw = raw.strip()
        page_rel, fragment = split_target(raw)
        target = site / page_rel if page_rel else None
        is_case_study = page_rel.startswith(CASE_STUDY_DIR + "/")
        stem = posixpath.splitext(posixpath.basename(page_rel))[0] if page_rel else ""

        if is_case_study:
            case_study_entries += 1
            derived_ids.add(stem)
            declared = _first_key(entry, CASE_STUDY_ID_KEYS)
            if declared is None:
                add("A1 case_study_id_undeclared", name,
                    "case-study card declares no explicit case_study_id", raw)
            elif declared.strip() != stem:
                add("C2 case_study_id_drift", name,
                    "case_study_id %r != resolved page stem %r" % (declared, stem), raw)
            if index_ok and stem not in index_ids:
                add("C1 case_study_id_missing", name,
                    "case-study id %r is absent from the case-study index" % stem, raw)

        resolvable = bool(target and target.is_file())
        if not resolvable:
            add("A2 deepdive_target_unresolvable", name,
                "target page not a file under the site root (existence owned by "
                "check_video_meta_parity L2 / check_index_roster_parity B2 / "
                "tour_digest broken_deep_dive); fragment laws skipped", raw)
            continue

        if "#" not in raw:
            continue
        if not fragment.strip():
            add("A3 deepdive_fragment_empty", name, "bare '#' resolves to nothing", raw)
            continue

        page = parse_target_page(target)
        if fragment in page.ids or fragment in page.names:
            continue
        if fragment in page.phantom:
            add("F2 deepdive_fragment_phantom", name,
                "#%s exists only as a rawtext/comment id literal" % fragment, raw)
        else:
            add("F1 deepdive_fragment_unresolved", name,
                "#%s has no id / <a name> in %s" % (fragment, page_rel), raw)

    if index_ok and case_study_entries:
        for cid in sorted(index_ids - derived_ids):
            add("C3 case_study_card_missing", cid,
                "indexed case study is declared by no entry of this manifest")

    return findings, sorted(derived_ids), case_study_entries, len(entries)


def audit(
    site: Path,
    case_studies: Path,
    manifests: Sequence[Path],
) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    index_ids: Set[str] = set()
    index_ok = False
    try:
        index_ids = set(case_study_ids(case_studies))
        index_ok = True
    except Exception as exc:  # missing dir, unparsable page (no h1), ...
        findings.append({
            "manifest": str(case_studies),
            "entry": "-",
            "law": "A4 case_study_index_unavailable",
            "severity": SEVERITY["A4 case_study_index_unavailable"],
            "detail": "case-study index not built (%s); C1/C3 skipped" % exc,
            "target": "",
        })

    manifest_rows: List[Dict[str, Any]] = []
    for path in manifests:
        if not path.is_file():
            findings.append({
                "manifest": str(path),
                "entry": "-",
                "law": "A6 manifest_missing",
                "severity": SEVERITY["A6 manifest_missing"],
                "detail": "manifest absent on disk",
                "target": "",
            })
            continue
        rows, derived, n_cs, n_entries = audit_manifest(path, site, index_ids, index_ok)
        findings.extend(rows)
        manifest_rows.append({
            "path": str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path),
            "entries": n_entries,
            "case_study_entries": n_cs,
            "case_study_ids": derived,
        })

    findings.sort(key=lambda f: (f["manifest"], f["law"], f["entry"], f["detail"]))
    law_counts: Dict[str, int] = {}
    for f in findings:
        law_counts[f["law"]] = law_counts.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "ERROR")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "site": str(site),
        "case_study_dir": str(case_studies),
        "case_study_index_ids": sorted(index_ids),
        "manifests": manifest_rows,
        "findings_total": len(findings),
        "error_total": errors,
        "advisory_total": advisories,
        "law_counts": law_counts,
        "findings": findings,
        "clean": errors == 0,
    }


def render(payload: Dict[str, Any]) -> str:
    lines = ["deep-dive-link-integrity %s" % payload["schema"],
             "site: %s" % payload["site"]]
    for row in payload["manifests"]:
        lines.append("  %s: %d entries, %d case-study"
                     % (row["path"], row["entries"], row["case_study_entries"]))
    lines.append("case-study index ids: %d" % len(payload["case_study_index_ids"]))
    for f in payload["findings"]:
        lines.append("[%s] %s %s %s — %s"
                     % (f["severity"], f["law"], f["manifest"], f["entry"], f["detail"]))
    lines.append("errors %d · advisories %d"
                 % (payload["error_total"], payload["advisory_total"]))
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", type=Path, default=DEFAULT_SITE,
                        help="site root (default %s)" % DEFAULT_SITE)
    parser.add_argument("--case-studies", type=Path, default=None,
                        help="case-study HTML dir (default <site>/case-studies)")
    parser.add_argument("--manifest", type=Path, action="append", default=None,
                        help="card JSON manifest (repeatable; default: the three "
                             "built-in manifests)")
    parser.add_argument("--json", action="store_true", help="print the payload")
    parser.add_argument("--json-out", type=Path, help="write the payload here")
    parser.add_argument("--strict", action="store_true",
                        help="advisories also move the exit code")
    parser.add_argument("--quiet", action="store_true", help="no human report")
    args = parser.parse_args(argv)

    site = args.site.resolve() if args.site.exists() else args.site
    if any(str(site).startswith(b) for b in BANNED):
        print("deep-dive-link-integrity: banned tree, nothing read: %s" % site,
              file=sys.stderr)
        return 3
    if not site.is_dir():
        print("deep-dive-link-integrity: site not a directory: %s" % site,
              file=sys.stderr)
        return 2
    case_studies = args.case_studies or (site / CASE_STUDY_DIR)

    if args.manifest:
        manifests = list(args.manifest)
    else:
        manifests = [REPO / rel for rel in DEFAULT_MANIFESTS]

    try:
        payload = audit(site, case_studies, manifests)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("deep-dive-link-integrity: %s" % exc, file=sys.stderr)
        return 2

    if args.json_out:
        args.json_out.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False))
    elif not args.quiet:
        print(render(payload))
    if payload["error_total"]:
        return 1
    return 1 if (args.strict and payload["advisory_total"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
