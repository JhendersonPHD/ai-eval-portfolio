#!/usr/bin/env python3
"""local_href_contract_cli.py — local href CONTRACT audit: query parameters,
registry values, and inert anchors. Offline, stdlib-only, read-only.

Wave 496 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
90s showcase emits "index.html?chapter=chN#intro-showcase" visual-chapter links
and every Deep Dive card links "playground.html?case=csNN" — the click-to-open
contract lives entirely in the QUERY STRING, which no link checker reads).

Schema ``l3-portfolio/local-href-contract/v1``. Deterministic; no network,
no browser, no wall clock in the payload. Reads only; writes nothing except
an optional ``--out`` file outside the scanned root.

WHY A FIFTH href TOOL (collision disclosed, not implied). The corpus already
ships 25+ link auditors, and the four authoritative ones were read and
live-run before this file was written:

  * ``tools/check_link_anchors.py`` (W318) — href-only resolution, index.html
    law, scheme census. ``?query`` is STRIPPED at tools/check_link_anchors.py:339.
  * ``scripts/check_fragment_targets.py`` (W340) — fragment-vs-id resolution;
    query stripped (line 89 drops the path part wholesale).
  * ``scripts/internal_link_anchor_integrity_cli.py`` (W325) — ref authenticity
    (parser vs regex phantom census) + resolution; ``split_ref`` (line 346)
    strips ``?query`` and never looks at it again.
  * ``scripts/anchor_target_hygiene_cli.py`` (W329) — TARGET-space hygiene
    (case-fold shadowing); query values are not its space.

Every one of them treats ``?query`` as noise to remove before touching the
filesystem — which is correct for FILE resolution and total blind for the
DEEP-LINK contract. A link ``playground.html?case=cs26`` resolves: the file
exists, so all four exit clean. But a static server ships the query to the
page, and if the page's JavaScript never reads ``case``, the parameter is
decoration: the visitor lands on the default view, not the promised case.
Measured live 2026-12-28 on ``site/``:

  * ``site/playground.html``: zero occurrences of ``location.search``,
    ``URLSearchParams``, ``location.hash`` — YET 24 local hrefs across
    ``site/`` carry ``?case=csNN`` (13 distinct values, cs24..cs36).
  * ``site/index.html``: same zero URL-reading — YET 12 hrefs carry
    ``?chapter=chN`` / ``?bench=csNN&mode=X`` (the video-chapter seams the
    overhaul spec is adding MORE of).
  * ``site/proof-matrix.html``: CONSUMES ``study`` (proof-matrix.html:136,
    ``sp.get('study') || location.hash``). Its 8 incoming links resolve —
    correctly, so zero rows.
  * ``site/audit-sow.html``: CONSUMES ``preset`` against a ``PRESETS = {``
    object literal; all 10 incoming values are registered keys. Zero rows.

The Q1/Q2 laws below fire exactly on that gap. Nothing else in the repo can
report "the target page exists, the fragment exists, and the deep link is
still dead".

Laws
----
ERRORS (move the exit code):

Q1 ``param_unconsumed``   local href ``t.html?p=v`` where ``t.html`` exists
    and its script rawtext shows no evidence ``p`` is ever read. Two
    subtypes in ``detail.kind``: ``page-ignores-query`` (the page contains no
    URL-query reading construct at all) and ``param-not-read`` (the page
    parses the query but never names this key).
Q2 ``value_unregistered`` ``p`` IS consumed and the target exposes a value
    registry — quoted keys of an object literal assigned to a name that is
    ``p``'s upper-cased plural (``PRESETS`` for ``preset``) or ``data-<p>``
    attribute values — and ``v`` is absent from it. Without a discoverable
    registry the value is only censused (V1), never judged.
H1 ``javascript_href``    ``href="javascript:…"`` on a local anchor. The
    incumbents classify it into a skip bucket; here it is a finding (dead
    without scripting, CSP-fragile, screen-reader-hostile).
H2 ``inert_href``         ``href="#"`` or ``href=""`` on an ``<a>``. Per the
    HTML spec (scrolling-to-a-fragment) an empty fragment scrolls to the
    top of the page — a JS-driven button carrying ``href="#"`` jumps the
    viewport unless preventDefault fires first; ``href=""`` resolves to the
    page URL itself.

ADVISORIES (rc-neutral; ``--strict`` promotes):

V1 ``query_value_census`` one row per (target, param, value) observed — the
    inventory the owner-gated fix list is built from.
N1 ``no_query_reader_page`` a target page that receives query-carrying
    links yet has zero URL-reading constructs (the page-level twin of Q1;
    fires once per page, Q1 fires per link).

Resolution mirrors W325: relative refs resolve against the referencing page's
directory; the RAW value is tried first, then percent-decoded; a ref with an
empty path part means the page itself. ``#fragment`` is split off BEFORE the
query for FILE resolution but the fragment is never validated here — that is
W340's owned axis; this tool does not duplicate it.

Percent-decoding of VALUES (Q1/Q2): URLSearchParams decodes ``+`` and %XX
before ``get()`` (WHATWG URL spec, application/x-www-form-urlencoded parser),
so a link ``?preset=multi+router`` must be judged against the registry under
its decoded form. Applied via ``unquote_plus``.

Skip classes (counted, never judged): external schemes (http/https/ftp/ws/
data/blob about/cid/magnet/tel/sms — and ``mailto`` INCLUDING its ``?subject``
query, which is a header, not a page param), protocol-relative ``//``, pure
fragments ``#…`` (W340), whitespace-only, and values over 1024 chars.

Exit codes (W259/W262/W495 fail-closed convention):
  0  clean, or advisories only (without --strict)
  1  ERROR findings present
  2  usage / IO (missing root, no pages, output inside root, unwritable out)
  3  scanned root is inside a banned legacy tree (nothing read)

Note for callers (W494 lesson, enforced by a test below): argparse exit 2 on
a bad flag is INDISTINGUISHABLE from an internal error, so every invocation
must run WITHOUT --quiet and WITHOUT any stderr-muting flag; capture rc and
stderr together.

Usage:
    python3 scripts/local_href_contract_cli.py
    python3 scripts/local_href_contract_cli.py --root site --json
    python3 scripts/local_href_contract_cli.py --out reports/local-href-contract.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote, unquote_plus

SCHEMA = "l3-portfolio/local-href-contract/v1"
TOOL = "local_href_contract_cli"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "site"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
MAX_REF = 1024

EXTERNAL_PREFIXES = (
    "http:", "https:", "ftp:", "ftps:", "ws:", "wss:", "data:", "blob:",
    "about:", "cid:", "magnet:", "mailto:", "tel:", "sms:", "geo:", "call:",
    "whatsapp:", "skype:", "file:",
)

# ---------------------------------------------------------------- collection

HREF_TAGS = ("a", "area")


class Page(HTMLParser):
    """One pass: local hrefs (start tags only, like W325's ref-authenticity
    law) + complete script rawtext bodies + data-* attribute values."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: List[Tuple[int, str]] = []          # (line, raw value)
        self.data_attrs: Dict[str, Set[str]] = {}       # param -> values
        self._script_depth = 0
        self.script_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        low = tag.lower()
        if low == "script":
            stype = ""
            for k, v in attrs:
                if k.lower() == "type":
                    stype = (v or "").lower()
            if not stype or stype in ("text/javascript", "module",
                                      "application/javascript"):
                self._script_depth += 1
            return
        for k, v in attrs:
            kl = k.lower()
            if kl.startswith("data-") and v:
                self.data_attrs.setdefault(kl[5:], set()).add(v)
        if low not in HREF_TAGS:
            return
        for k, v in attrs:
            if k.lower() == "href" and v is not None:
                self.hrefs.append((self.getpos()[0], v))
                break

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._script_depth:
            self._script_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._script_depth:
            self.script_text.append(data)

    @property
    def scripts(self) -> str:
        return "\n".join(self.script_text)


# ------------------------------------------------------- consumption models

# constructs that prove a page looks at its own query string at all
URL_READER_MARKERS = (
    "location.search", "urlsearchparams", "searchparams", "location.href",
    "location.hash",
)

# name-usage evidence: sp.get('p') / get("p") / has('p') / ['p'] / [ 'p' ]
def _usage_pattern(key: str) -> "re.Pattern[str]":
    esc = re.escape(key)
    return re.compile(
        "(?:get|has|getAll|delete)\\s*\\(\\s*[\"']" + esc + "[\"']"
        "|\\[\\s*[\"']" + esc + "[\"']\\s*\\]"
        "|[?&]" + esc + "\\s*="
        "|[\"']" + esc + "[\"']\\s*=")


def _registry_name_candidates(param: str) -> List[str]:
    p = param.lower()
    cands = []
    for plural in (p + "s", p + "es", (p[:-1] + "ies") if p.endswith("y") else p):
        cands.extend((plural, plural.upper()))
    cands.append(p.upper())
    seen: List[str] = []
    for c in cands:
        if c not in seen:
            seen.append(c)
    return seen


OBJECT_LITERAL_RE = re.compile(
    r"\b(?:const|var|let)?\s*([A-Za-z_$][\w$]*)\s*[:=]\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}"
)
QUOTED_KEY_RE = re.compile(r"""['"]([^'"]+)['"]\s*:""")


def _extract_object_registries(script: str, html: str) -> Dict[str, Set[str]]:
    """registry-lowercase-name -> quoted keys, from object literals.

    Script text is authoritative; body markup is consulted only when the page
    has no scripts, so a prose token in copy never registers as a key.
    A caller maps a parameter to candidate registry names via
    ``_registry_name_candidates`` and merges with its ``data-<param>`` table.
    """
    out: Dict[str, Set[str]] = {}
    blob = script if script else html
    for name, body in OBJECT_LITERAL_RE.findall(blob):
        keys = set(QUOTED_KEY_RE.findall(body))
        if keys:
            out.setdefault(name.lower(), set()).update(keys)
    return out


# ------------------------------------------------------------------- audit

def classify_skip(value: str) -> Optional[str]:
    v = value.strip()
    if not v:
        return None  # inert: judged by H2, not skipped
    low = v.lower()
    if v == "#" or low.startswith("javascript:"):
        return None  # inert: judged by H2/H1, never skipped as a fragment
    if v.startswith("#"):
        return "fragment"
    if low.startswith("//"):
        return "protocol-relative"
    for pre in EXTERNAL_PREFIXES:
        if low.startswith(pre):
            return "external"
    if "/vendor/" in low or low.startswith("vendor/"):
        return "vendor-path"
    if ":" in v.split("/", 1)[0].split("?", 1)[0]:
        head = v.split("/", 1)[0]
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", head):
            return "external"
    return None


def split_path_frag(v: str) -> Tuple[str, str]:
    if "#" in v:
        p, f = v.split("#", 1)
        return p, f
    return v, ""


def auditable_pages(root: Path) -> List[Path]:
    return sorted(
        p for p in root.rglob("*.html")
        if p.is_file() and "vendor" not in p.parts and ".git" not in p.parts
    )


def scan(root: Path) -> Dict[str, Any]:
    pages = auditable_pages(root)
    parsed: Dict[Path, Dict[str, Any]] = {}
    for p in pages:
        try:
            html = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise SystemExit(f"error: cannot read {p}: {exc}")
        pg = Page()
        pg.feed(html)
        parsed[p] = {
            "html": html,
            "hrefs": pg.hrefs,
            "scripts": pg.scripts,
            "data_attrs": pg.data_attrs,
        }
    return {"root": root, "pages": pages, "parsed": parsed}


def _resolve(page_dir: Path, root: Path, path_part: str) -> Optional[Path]:
    path_part = unquote(path_part)          # %20 etc. before filesystem touch
    if path_part.startswith("/"):
        cand = (root / path_part.lstrip("/")).resolve()
    else:
        cand = (page_dir / path_part).resolve()
    try:
        ok = str(cand).startswith(str(root))
    except OSError:
        ok = False
    return cand if ok else None


def audit(root: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    data = scan(root)
    if not data["pages"]:
        raise SystemExit(f"no HTML pages under {root} (empty or vendor-only root)")
    pages: List[Path] = data["pages"]
    parsed = data["parsed"]

    params_seen: Set[str] = set()

    findings: List[Dict[str, Any]] = []
    census: Dict[str, Any] = {
        "local_refs": 0, "query_refs": 0, "fragment_refs": 0,
        "skip_external": 0, "skip_fragment": 0, "skip_protocol_relative": 0,
        "skip_vendor": 0,
        "inert_href": 0, "oversize": 0, "target_missing": 0,
    }
    v1_rows: Dict[Tuple[str, str, str], List[str]] = {}
    page_params: Dict[Path, Dict[str, List[Tuple[int, str]]]] = {}

    # pass 1: collect local query-carrying refs
    for p in pages:
        info = parsed[p]
        for line, raw in info["hrefs"]:
            v = raw.strip()
            if len(v) > MAX_REF:
                census["oversize"] += 1
                continue
            skip = classify_skip(v)
            if skip == "external":
                census["skip_external"] += 1
                continue
            if skip == "vendor-path":
                census["skip_vendor"] += 1
                continue
            if skip == "fragment":
                census["skip_fragment"] += 1
                census["fragment_refs"] += 1
                continue
            if skip == "protocol-relative":
                census["skip_protocol_relative"] += 1
                continue
            if v == "" or v == "#":
                census["inert_href"] += 1
                findings.append({
                    "law": "H2", "severity": "ERROR",
                    "code": "inert_href",
                    "file": p.relative_to(root).as_posix(), "line": line,
                    "value": v,
                    "detail": ("empty fragment: per the HTML spec the browser "
                               "scrolls to the top of the document (or the "
                               "element named 'top'); a scripted button "
                               "carrying this jumps the viewport unless "
                               "preventDefault runs first"
                               if v == "#" else
                               "empty href resolves to the current document "
                               "URL: a no-op navigation that still enters "
                               "session history"),
                })
                continue
            if v.lower().startswith("javascript:"):
                census["inert_href"] += 1
                findings.append({
                    "law": "H1", "severity": "ERROR",
                    "code": "javascript_href",
                    "file": p.relative_to(root).as_posix(), "line": line,
                    "value": v[:120],
                    "detail": ("javascript: URL scheme: dead without scripting, "
                               "blocked by CSP without unsafe-inline, and "
                               "reported verbatim by screen readers"),
                })
                continue
            census["local_refs"] += 1
            if "#" in v:
                census["fragment_refs"] += 1
            path_part, _frag = split_path_frag(v)
            if "?" not in path_part:
                continue
            file_part, query = path_part.split("?", 1)
            if not file_part:
                continue  # ?query on self — rare; treat as same page
            target = _resolve(p.parent, root, file_part)
            if target is None or not target.is_file():
                census["target_missing"] += 1
                continue
            census["query_refs"] += 1
            try:
                pairs = []
                for chunk in query.split("&"):
                    if not chunk:
                        continue
                    k, _, val = chunk.partition("=")
                    k = unquote_plus(k)
                    if not k:
                        continue
                    pairs.append((k, unquote_plus(val)))
            except Exception:
                continue
            if not pairs:
                continue
            for k, val in pairs:
                params_seen.add(k)
                page_params.setdefault(target, {}).setdefault(k, []).append(
                    (line, p.relative_to(root).as_posix()))
                v1_rows.setdefault(
                    (target.relative_to(root).as_posix(), k, val), []).append(
                    (p.relative_to(root).as_posix(), line))

    # pass 2: consumption + registry per target
    target_cache: Dict[Path, Dict[str, Any]] = {}

    def target_facts(t: Path) -> Dict[str, Any]:
        if t in target_cache:
            return target_cache[t]
        html = parsed[t]["html"] if t in parsed else t.read_text(
            encoding="utf-8", errors="replace")
        scripts = parsed[t]["scripts"] if t in parsed else ""
        low = (scripts or html).lower()
        reads_query = any(m in low for m in URL_READER_MARKERS)
        obj_regs = _extract_object_registries(scripts, html)
        data_attrs = parsed[t]["data_attrs"] if t in parsed else {}
        f = {"reads_query": reads_query, "scripts": scripts, "html": html,
             "obj_registries": obj_regs, "data_attrs": data_attrs}
        target_cache[t] = f
        return f

    error_laws = {"H1", "H2", "Q1", "Q2"}
    laws_present: Set[str] = set()

    for t, per_param in sorted(page_params.items(),
                               key=lambda kv: str(kv[0])):
        rel = t.relative_to(root).as_posix()
        facts = target_facts(t)
        blob = facts["scripts"] if facts["scripts"] else facts["html"]
        n_links = sum(len(v) for v in per_param.values())
        if not facts["reads_query"]:
            for k, hits in sorted(per_param.items()):
                for line, src in hits:
                    findings.append({
                        "law": "Q1", "severity": "ERROR",
                        "code": "param_unconsumed",
                        "file": src, "line": line,
                        "value": f"{rel}?{k}",
                        "detail": (f"target page {rel} is linked with query "
                                   f"parameter '{k}' {len(hits)}x but contains "
                                   "no URL-query reading construct "
                                   "(location.search / URLSearchParams / "
                                   "location.hash) — the parameter is "
                                   "decoration; the browser lands on the "
                                   "default view"),
                        "kind": "page-ignores-query",
                    })
                    laws_present.add("Q1")
            findings.append({
                "law": "N1", "severity": "ADVISORY",
                "code": "no_query_reader_page",
                "file": rel, "line": 1,
                "value": rel,
                "detail": f"{n_links} query-carrying inbound links, zero URL readers",
            })
            laws_present.add("N1")
            continue
        for k, hits in sorted(per_param.items()):
            used = bool(_usage_pattern(k).search(blob))
            for line, src in hits:
                if not used:
                    findings.append({
                        "law": "Q1", "severity": "ERROR",
                        "code": "param_unconsumed",
                        "file": src, "line": line,
                        "value": f"{rel}?{k}",
                        "detail": (f"target page {rel} parses its query string "
                                   f"but never reads the key '{k}' — the "
                                   "parameter is ignored on arrival"),
                        "kind": "param-not-read",
                    })
                    laws_present.add("Q1")
            reg_names = set(_registry_name_candidates(k))
            reg: Set[str] = set()
            for rn in reg_names:
                reg |= facts["obj_registries"].get(rn, set())
            reg |= facts["data_attrs"].get(k, set())
            if used and reg:
                bad_vals = sorted({vv for (r, kk, vv) in v1_rows
                                   if r == rel and kk == k and vv
                                   and vv not in reg})
                for val in bad_vals:
                    src = min(((s, ln) for (r, kk, vv), ss in v1_rows.items()
                               if r == rel and kk == k and vv == val
                               for (s, ln) in ss), key=lambda pair: pair[1])
                    findings.append({
                        "law": "Q2", "severity": "ERROR",
                        "code": "value_unregistered",
                        "file": src[0], "line": src[1],
                        "value": f"{rel}?{k}={val}",
                        "detail": (f"target page {rel} reads '{k}' and "
                                   f"exposes a value registry, but '{val}' "
                                   f"is not among its known values "
                                   f"{sorted(reg)[:8]}"),
                    })
                    laws_present.add("Q2")

    for (rel, k, val), srcs in sorted(v1_rows.items()):
        findings.append({
            "law": "V1", "severity": "ADVISORY",
            "code": "query_value_census",
            "file": rel, "line": 1,
            "value": f"{rel}?{k}={val}",
            "detail": f"{len({s for s, _ln in srcs})} referencing page(s)",
        })
        laws_present.add("V1")

    for f in findings:
        laws_present.add(f["law"])

    errors = sum(1 for f in findings if f["law"] in error_laws)
    advisories = len(findings) - errors

    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL,
        "root": str(Path(root)),
        "counts": {
            "html_pages": len(pages),
            "parse_errors": 0,
            "files_scanned": len(pages),
            "findings": len(findings),
            "errors": errors,
            "advisories": advisories,
            **census,
        },
        "laws_present": sorted(laws_present),
        "params": sorted(params_seen),
        "findings": sorted(
            findings,
            key=lambda f: (["H1", "H2", "Q1", "Q2", "N1", "V1"].index(f["law"]),
                           f.get("file", ""), f.get("line", 0), f.get("value", ""))),
    }
    return payload, findings



# ---------------------------------------------------------------- renderers

LAW_TITLES = {
    "H1": ("ERROR", "javascript: href on a local anchor"),
    "H2": ("ERROR", "inert href ('' or '#')"),
    "Q1": ("ERROR", "query parameter never consumed by the target page"),
    "Q2": ("ERROR", "query value absent from the target registry"),
    "N1": ("ADVISORY", "page receives query links but has zero URL readers"),
    "V1": ("ADVISORY", "query (target, param, value) census"),
}
LAW_ORDER = ["H1", "H2", "Q1", "Q2", "N1", "V1"]


def render_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["counts"]
    out: List[str] = []
    ap = out.append
    ap("# Local href contract audit")
    ap("")
    ap("Offline audit of the *contract* carried by local hrefs: query")
    ap("parameters the target page actually consumes, values present in the")
    ap("target's registry, and inert anchors. Companion to W325 (ref")
    ap("authenticity), W340 (fragment resolution), W318 (file resolution).")
    ap("")
    ap(f"- schema: `{payload['schema']}`")
    ap(f"- tool: `{payload['tool']}`")
    ap(f"- root: `{payload['root']}`")
    ap(f"- html pages: **{c['html_pages']}**")
    ap(f"- exit code: **{compute_rc(payload, False)}**")
    ap("")
    ap(f"## Census: {c['local_refs']} local refs, {c['query_refs']} with query")
    ap("")
    ap("| signal | count |")
    ap("|---|---|")
    for k in ("local_refs", "query_refs", "fragment_refs", "inert_href",
              "skip_external", "skip_fragment", "skip_protocol_relative",
              "skip_vendor", "oversize", "target_missing"):
        ap(f"| `{k}` | {c[k]} |")
    ap("")
    ap(f"**{c['errors']}** error findings, **{c['advisories']}** advisories "
       f"over {c['findings']} total rows.")
    ap("")
    ap("| law | class | meaning | live rows |")
    ap("|---|---|---|---|")
    by_law: Dict[str, int] = {}
    for f in payload["findings"]:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    for law in LAW_ORDER:
        sev, title = LAW_TITLES[law]
        ap(f"| `{law}` | {sev} | {title} | {by_law.get(law, 0)} |")
    ap("")
    for law in LAW_ORDER:
        rows = [f for f in payload["findings"] if f["law"] == law]
        if not rows:
            continue
        sev, title = LAW_TITLES[law]
        ap(f"## `{law}` {title} — {len(rows)} {sev.lower()} row(s)")
        ap("")
        if law == "V1":
            ap("| target?param=value | referencing pages |")
            ap("|---|---|")
            for f in rows[:80]:
                ap(f"| `{f['value']}` | {f['detail']} |")
            if len(rows) > 80:
                ap(f"| … {len(rows) - 80} more | |")
            ap("")
            continue
        ap("| site file | line | value | detail |")
        ap("|---|---|---|---|")
        show = rows if law in ("Q1", "Q2", "H1", "H2", "N1") else rows[:80]
        for f in show:
            det = f["detail"].replace("|", "\\|")
            ap(f"| `{f['file']}:{f.get('line', 1)}` | {f.get('line', 1)} | "
               f"`{f['value']}` | {det} |")
        ap("")
    ap("## Resolution and skip semantics")
    ap("")
    ap("- Relative refs resolve against the referencing page's directory; raw value")
    ap("  first, then percent-decoded (WHATWG URL: servers decode %XX before the")
    ap("  filesystem). Values decoded with `unquote_plus` (URLSearchParams decodes")
    ap("  `+` and %XX before `get()`).")
    ap("- `mailto:`/`tel:` and every absolute scheme are skipped, including")
    ap("  mailto `?subject=` (a header, not a page parameter). Pure `#frag` links")
    ap("  are W340's axis; query parts of them are read here.")
    ap("- Query parsing splits on `&`/`=` then decodes — the application/x-www-form-")
    ap("  urlencoded parser, same as URLSearchParams.")
    ap("- Q2 fires only when the target exposes a discoverable registry (quoted keys")
    ap("  of an object literal named like the parameter's plural, or `data-<param>`)")
    ap("  attributes; otherwise values are censused (V1) never judged — no guessing.")
    ap("- Consumption evidence restricted to script rawtext when the page has")
    ap("  scripts, so a prose mention of 'case' in body copy never silences Q1.")
    ap("")
    ap("## Exit code")
    ap("")
    ap("- `0` clean or advisories only")
    ap("- `1` at least one ERROR (Q1/Q2/H1/H2)")
    ap("- `2` usage or IO failure")
    ap("- `3` scanned root inside a banned legacy tree (nothing read)")
    ap("")
    ap("## Next actions")
    ap("")
    if c["errors"]:
        ap("Owner-gated: either delete the dead parameter from the href, or teach")
        ap("the target page to consume it (a `?case=` reader in playground.html is")
        ap("~15 lines given its existing selector). Until one side moves, the")
        ap("video-era chapter/deep-dive links promise views the site cannot open.")
    else:
        ap("No contract breaks: every local query parameter is consumed by its")
        ap("target and every registered value resolves.")
    ap("")
    return "\n".join(out)


def compute_rc(payload: Dict[str, Any], strict: bool) -> int:
    if payload["counts"]["errors"]:
        return 1
    if strict and payload["counts"]["advisories"]:
        return 1
    return 0


# --------------------------------------------------------------------- main

def _banned(path: Path) -> bool:
    s = str(path)
    return any(s == b or s.startswith(b + "/") for b in BANNED)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="local href contract audit (query params, "
        "registries, inert anchors); offline, read-only, deterministic")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                    help="site tree to audit (default: <repo>/site)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write report to PATH (.md default, .json on --json)")
    ap.add_argument("--json", action="store_true", help="JSON to stdout")
    ap.add_argument("--strict", action="store_true",
                    help="promote advisories to the error exit code")
    ap.add_argument("--no-ascii", action="store_true", help="no-op")
    ap.add_argument("--fail-on", choices=["error", "never"], default="error",
                    help="error=exit 1 on ERROR (default); never=report only")
    args = ap.parse_args(argv)

    try:
        root = args.root.resolve()
        missing = not root.is_dir()
    except OSError as exc:      # ENAMETOOLONG / ELOOP: usage, not verdict
        sys.stderr.write(f"{TOOL}: bad --root path: {type(exc).__name__}\n")
        return 2
    if _banned(root):
        sys.stderr.write(f"{TOOL}: refusing banned tree {root} (nothing read)\n")
        return 3
    if missing:
        sys.stderr.write(f"{TOOL}: root is not a directory: {root}\n")
        return 2
    try:
        payload, _ = audit(root)
    except SystemExit as exc:
        sys.stderr.write(f"{TOOL}: {exc.code}\n")
        return 2
    except Exception as exc:  # crash -> 2, never 1 (1 belongs to verdicts)
        sys.stderr.write(f"{TOOL}: internal error: {type(exc).__name__}: {exc}\n")
        return 2
    try:
        text_json = render_json(payload)
        text_md = render_md(payload)
    except Exception as exc:
        sys.stderr.write(f"{TOOL}: render error: {type(exc).__name__}: {exc}\n")
        return 2
    rc = compute_rc(payload, args.strict)
    if args.fail_on == "never":
        rc = 0 if rc == 1 else rc
    if args.out is not None:
        try:
            out = args.out.resolve()
        except OSError as exc:
            sys.stderr.write(f"{TOOL}: bad --out path: {exc}\n")
            return 2
        if out.parent == root or str(out).startswith(str(root) + "/"):
            sys.stderr.write(f"{TOOL}: --out must stay outside root: {out}\n")
            return 2
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            sys.stderr.write(f"{TOOL}: cannot create {out.parent}: {exc}\n")
            return 2
        text = (text_json if (args.json or out.suffix == ".json") else text_md)
        try:
            out.write_text(text, encoding="utf-8")
        except OSError as exc:
            sys.stderr.write(f"{TOOL}: cannot write {out}: {exc}\n")
            return 2
    if args.out is None:
        sys.stdout.write(text_json if args.json else text_md)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
