"""Portfolio airgap check: private tokens and local paths in public text.

Scans public showcase text for three leak categories: ``path`` (local
filesystem paths — ``/home/...``, ``~/...``, Windows drives, ``file://``
URIs, ``/mnt/...``, ``../`` escapes), ``token`` (private lane/host
names — ZWork, Probate, GlassThorn, fleet hosts), and ``address``
(IPv4, ``.ts.net``/``.local`` domains). Each hit carries its 1-based
line and a stripped snippet. Distinct from ``airgap_term_filter`` /
``ft7_airgap_term_scan`` (term/pattern counts only, no local-path
categories, no snippets). Pure stdlib; ``scan_files`` reads files.
"""
import re
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-airgap-r19/v1"
DEFAULT_TERMS = (
    "ZWork", "Probate", "GlassThorn", "L1-Life", "L2-GlassThorn",
    "L3-Career", "L4-SaaS", "L5-Promo", "paiton", "thor", "bowser",
    "mario", "luigi", "koopa", "kingboo", "donkeykong", "windtoad",
    "firetoad", "earthtoad", "tail32dd06",
)
_PATH_PATTERNS = (
    ("home_path", r"/home/[\w.-]+"),
    ("tilde_path", r"~/(?:[\w./-]+)?"),
    ("windows_path", r"\b[A-Za-z]:\\[^\s\"']+"),
    ("file_uri", r"file://[^\s\"']+"),
    ("mnt_path", r"/mnt/[\w.-]+"),
    ("relative_escape", r"(?:^|[\s\"'(])\.\./[\w./-]+"),
)
_ADDRESS_PATTERNS = (
    ("ipv4", r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    ("private_domain", r"\b[\w-]+\.(?:ts\.net|local)\b"),
)
_SNIPPET_MAX = 120


class AirgapR19Error(ValueError):
    """Raised for bad text, terms, or file inputs."""


def _term_regex(term):
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(term) +
                      r"(?![A-Za-z0-9_-])", re.I)


def _hits_for(text, name, category, regex):
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in regex.finditer(line):
            snippet = line.strip()
            if len(snippet) > _SNIPPET_MAX:
                snippet = snippet[:_SNIPPET_MAX - 1] + "\u2026"
            hits.append({"category": category, "name": name,
                         "line": lineno, "match": match.group(0),
                         "snippet": snippet})
    return hits


def scan_text(text, *, terms=None, case_sensitive=False):
    """Scan *text*; return ``{schema, ok, total_hits, hits}``.

    ``terms`` replaces DEFAULT_TERMS when given (must be non-empty
    strings). ``case_sensitive`` affects token terms only.
    """
    if not isinstance(text, str):
        raise AirgapR19Error(f"text must be a str, got {type(text).__name__}")
    if terms is None:
        terms = DEFAULT_TERMS
    elif isinstance(terms, (list, tuple)) and terms and all(
            isinstance(t, str) and t.strip() for t in terms):
        terms = tuple(terms)
    else:
        raise AirgapR19Error("terms must be a non-empty list of non-empty str")
    hits = []
    for name, pattern in _PATH_PATTERNS:
        hits += _hits_for(text, name, "path", re.compile(pattern))
    for name, pattern in _ADDRESS_PATTERNS:
        hits += _hits_for(text, name, "address", re.compile(pattern, re.I))
    for term in terms:
        regex = _term_regex(term) if not case_sensitive else \
            re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(term) +
                       r"(?![A-Za-z0-9_-])")
        hits += _hits_for(text, term, "token", regex)
    hits.sort(key=lambda h: (h["line"], h["category"], h["name"]))
    return {"schema": SCHEMA, "ok": not hits, "total_hits": len(hits),
            "hits": hits}


def scan_files(paths, *, terms=None, case_sensitive=False):
    """Scan each path in *paths*; return per-file reports + aggregate.

    Missing/unreadable files raise AirgapR19Error.
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    if not isinstance(paths, (list, tuple)) or not paths:
        raise AirgapR19Error("paths must be a non-empty list of paths")
    results = []
    for path in paths:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise AirgapR19Error(f"cannot read {path}: {exc}") from exc
        report = scan_text(text, terms=terms, case_sensitive=case_sensitive)
        results.append({"path": str(path), **report})
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in results),
            "total_hits": sum(r["total_hits"] for r in results),
            "files": results}


def render_markdown(report):
    """Render a scan_text or scan_files report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise AirgapR19Error("report must come from scan_text or scan_files")
    lines = [f"# Airgap: {'PASS' if report['ok'] else 'FAIL'} "
             f"({report['total_hits']} hits)", ""]
    files = report.get("files") or [{"path": "(text)", "hits": report["hits"]}]
    for entry in files:
        lines.append(f"## {entry['path']}")
        lines += [f"- line {h['line']} [{h['category']}/{h['name']}] "
                  f"{h['match']!r}: {h['snippet']}" for h in entry["hits"]] \
            or ["- clean"]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "DEFAULT_TERMS", "AirgapR19Error", "scan_text",
           "scan_files", "render_markdown"]
