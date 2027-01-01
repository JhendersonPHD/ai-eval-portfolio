"""Public portfolio term filter (pure Python, stdlib only).

Scans public portfolio files for private lane identifiers that must
stay behind the L2/L3 air-gap: lane names (ZWork, Probate,
GlassThorn, L1-Life, ...), fleet host names (thor, bowser, ...),
plus IPv4 addresses, tailnet/local domains, and email addresses.
Zero hits means the file is safe to publish.

Public API:
    scan_text(text, *, terms=None, patterns=None, case_sensitive=False) -> dict
    scan_file(path, *, terms=None, patterns=None, case_sensitive=False) -> dict
    scan_directory(path, *, extensions=None, recursive=False, **kwargs) -> dict
    render_markdown(report) -> str

A hit is ``{"name", "kind", "count", "lines"}`` where kind is
``"term"`` or ``"pattern"`` and lines are 1-based line numbers.
Terms match on word boundaries (not inside longer words), case
insensitively by default. Default term/pattern sets match
``airgap_term_filter.py``.
"""
import os
import re

SCHEMA = "l3-portfolio/ft7-airgap-term-scan/v1"
DEFAULT_TERMS = (
    "ZWork", "Probate", "GlassThorn", "L1-Life", "L2-GlassThorn",
    "L3-Career", "L4-SaaS", "L5-Promo", "paiton", "thor", "bowser",
    "mario", "luigi", "koopa", "kingboo", "donkeykong", "windtoad",
    "firetoad", "earthtoad", "tail32dd06",
)
DEFAULT_PATTERNS = (
    ("ipv4", r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    ("private_domain", r"\b[\w-]+\.(?:ts\.net|local)\b"),
    ("email", r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
)
DEFAULT_EXTENSIONS = (".md", ".txt", ".html", ".py", ".json")


class AirgapScanError(ValueError):
    """Raised for malformed inputs or unreadable files/directories."""


def _term_regex(term, case_sensitive):
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(term) + r"(?![A-Za-z0-9_-])", flags)


def _collect(text, name, kind, regex):
    lines = sorted({i + 1 for i, line in enumerate(text.splitlines()) if regex.search(line)})
    return {"name": name, "kind": kind, "count": len(regex.findall(text)), "lines": lines} if lines else None


def scan_text(text, *, terms=None, patterns=None, case_sensitive=False):
    """Scan text for private lane terms and patterns; ok when zero hits."""
    if not isinstance(text, str):
        raise AirgapScanError(f"text must be a string, got {text!r}")
    hits = []
    for term in (DEFAULT_TERMS if terms is None else terms):
        hit = _collect(text, term, "term", _term_regex(term, case_sensitive))
        if hit:
            hits.append(hit)
    for name, pattern in (DEFAULT_PATTERNS if patterns is None else patterns):
        hit = _collect(text, name, "pattern", re.compile(pattern))
        if hit:
            hits.append(hit)
    return {
        "schema": SCHEMA,
        "ok": not hits,
        "total_hits": sum(h["count"] for h in hits),
        "hits": hits,
    }


def scan_file(path, *, terms=None, patterns=None, case_sensitive=False):
    """Read a file and scan its contents."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise AirgapScanError(f"cannot read {path!r}: {exc}") from exc
    report = scan_text(text, terms=terms, patterns=patterns, case_sensitive=case_sensitive)
    report["path"] = str(path)
    return report


def scan_directory(path, *, extensions=None, recursive=False, terms=None, patterns=None,
                   case_sensitive=False):
    """Scan files in ``path`` (non-recursive by default) for private terms."""
    if not os.path.isdir(path):
        raise AirgapScanError(f"not a directory: {path!r}")
    allowed = set(extensions) if extensions is not None else set(DEFAULT_EXTENSIONS)
    if recursive:
        candidates = []
        for root, _dirs, files in os.walk(path):
            candidates.extend(os.path.join(root, f) for f in files)
    else:
        candidates = [os.path.join(path, entry.name) for entry in os.scandir(path)
                      if entry.is_file(follow_symlinks=False)]
    results = []
    for candidate in sorted(candidates):
        if os.path.splitext(candidate)[1].lower() not in allowed:
            continue
        results.append(scan_file(candidate, terms=terms, patterns=patterns,
                                 case_sensitive=case_sensitive))
    return {
        "schema": SCHEMA,
        "path": str(path),
        "files_checked": len(results),
        "ok": all(r["ok"] for r in results),
        "results": results,
    }


def render_markdown(report):
    """Render a scan_text/scan_file or scan_directory report as Markdown."""
    lines = [f"# Air-Gap Term Scan ({report['schema']})", ""]
    if "results" in report:
        lines.append(f"- files checked: {report['files_checked']}  ok: {report['ok']}")
        for result in report["results"]:
            status = "OK" if result["ok"] else f"BAD ({result['total_hits']} hits)"
            lines.append(f"- {status} `{result['path']}`")
    else:
        lines.append(f"- ok: {report['ok']}  total hits: {report['total_hits']}")
        for hit in report["hits"]:
            lines.append(f"- {hit['kind']} `{hit['name']}` x{hit['count']} (lines {', '.join(map(str, hit['lines']))})")
    return "\n".join(lines) + "\n"
