"""Public portfolio air-gap filter (pure Python, stdlib only).

Scans draft showcase text for disallowed internal workspace tokens,
private domains, and LAN addresses, so nothing fleet-internal leaks
into a public page. No CLI wrapper.

Terms match on word boundaries (case-insensitive by default); patterns
match anywhere. ``scan`` reports per-term counts and 1-based line
numbers; ``redact`` replaces every hit with a placeholder.

Public API: ``scan`` / ``scan_markdown`` (alias) / ``scan_file`` /
``redact``. Report schema ``l3-portfolio/airgap-term-filter/v1``.
"""
import re
from pathlib import Path

SCHEMA = "l3-portfolio/airgap-term-filter/v1"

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


def _term_regex(term, case_sensitive):
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(term) + r"(?![A-Za-z0-9_-])", flags)


def _collect(text, name, regex):
    lines = sorted({i + 1 for i, line in enumerate(text.splitlines())
                    if regex.search(line)})
    return {"name": name, "count": len(regex.findall(text)),
            "lines": lines} if lines else None


def scan(text, terms=None, patterns=None, *, case_sensitive=False, allow=None):
    """Scan text; return ``{schema, ok, hits, total_hits, checked}``."""
    terms = list(DEFAULT_TERMS if terms is None else terms)
    patterns = list(DEFAULT_PATTERNS if patterns is None else patterns)
    exempt = {str(a).lower() for a in (allow or ())}
    hits = []
    for term in terms:
        if str(term).lower() in exempt:
            continue
        hit = _collect(text, term, _term_regex(term, case_sensitive))
        if hit:
            hits.append(hit)
    for name, pattern in patterns:
        flags = 0 if case_sensitive else re.IGNORECASE
        hit = _collect(text, name, re.compile(pattern, flags))
        if hit:
            hits.append(hit)
    return {"schema": SCHEMA, "ok": not hits, "hits": hits,
            "total_hits": sum(h["count"] for h in hits),
            "checked": len(terms) + len(patterns)}


def scan_markdown(text, **kwargs):
    """Alias for :func:`scan`."""
    return scan(text, **kwargs)


def scan_file(path, **kwargs):
    """Scan a text file on disk."""
    return scan(Path(path).read_text(encoding="utf-8"), **kwargs)


def redact(text, terms=None, patterns=None, replacement="\u2039internal\u203a",
           *, case_sensitive=False, allow=None):
    """Replace every hit with ``replacement``; return (redacted, report)."""
    report = scan(text, terms, patterns, case_sensitive=case_sensitive,
                  allow=allow)
    exempt = {str(a).lower() for a in (allow or ())}
    for term in (DEFAULT_TERMS if terms is None else terms):
        if str(term).lower() not in exempt:
            text = _term_regex(term, case_sensitive).sub(replacement, text)
    for _name, pattern in (DEFAULT_PATTERNS if patterns is None else patterns):
        flags = 0 if case_sensitive else re.IGNORECASE
        text = re.compile(pattern, flags).sub(replacement, text)
    return text, report
