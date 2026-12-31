#!/usr/bin/env python3
"""Undefined-acronym detection for case-study Markdown (stdlib only).

An acronym is a token of 2+ uppercase letters/digits (``LLM``, ``TTFT``,
``pass@k``-style tokens excluded). It counts as *defined* when:

* it is in the built-in known set (or ``--known-file`` / ``--allow``),
* the same file defines it as ``Full Expansion (ACR)`` or
  ``ACR (full expansion)``, or
* it appears as ``<abbr title="...">ACR</abbr>``.

Fenced code blocks, inline code, URLs and link targets are stripped
(line numbers preserved) so identifiers like ``JSONL`` in a filename
or ``HTTP`` in a URL do not count as prose usage.

Usage:
    python3 tools/glossary_check.py [FILE.md ... | DIR ...]
        [--known-file glossary.json] [--allow TERM] [--min-length 2]
        [--json]
Default root: ``case-studies/`` next to the repo root.
Exit 0 clean, 1 undefined acronyms found, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Common in this portfolio + standard tech acronyms. Uppercase form.
KNOWN_ACRONYMS = {
    "AI", "API", "AST", "ATS", "AUC", "BLEU", "CAPTCHA", "CI", "CLI",
    "CPU", "CS", "CSS", "CUA", "CV", "DOM", "E2E", "FP", "FPR", "GB",
    "GPU", "HF", "HTML", "HTTP", "HTTPS", "ID", "IP", "JEPA", "JSON",
    "JSONL", "JS", "KV", "L3", "LAN", "LLM", "LICENSE", "MCP", "MIT",
    "ML", "MMLU", "OSS", "OWASP", "PNG", "QA", "RAM", "RAG", "README",
    "RFC", "RL", "ROI", "ROUGE", "ROC", "SDK", "SHA", "SLO", "SOW",
    "SQL", "TPR", "TTFT", "UI", "URL", "URI", "VLM", "VPC", "X11",
    "XML", "YAML",
    # All-caps prose words, not acronyms.
    "PASS", "FAIL", "SAME", "STRICT", "LOOSE", "LOCAL", "HOSTED",
    "INDEX", "NOT", "NEW", "OLD", "ALL", "ANY", "NONE", "ONLY",
}

_ACRONYM = re.compile(r"\b[A-Z][A-Z0-9]{1,}\b")
_EXPANSION_FIRST = re.compile(
    r"\b([A-Z][A-Za-z0-9 ,\-]{2,}?)\s*\(([A-Z][A-Z0-9]{1,})\)")
_ACRONYM_FIRST = re.compile(
    r"\b([A-Z][A-Z0-9]{1,})\s*\(([^)]{3,})\)")
_ABBR = re.compile(r'<abbr[^>]+title="[^"]+"[^>]*>\s*([A-Z][A-Z0-9]{1,})\s*</abbr>',
                   re.IGNORECASE)


def _blank(match):
    """Replace a span with spaces, keeping newlines (line numbers stable)."""
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def strip_non_prose(text):
    """Blank fenced code, inline code, URLs, and link/image targets."""
    text = re.sub(r"```.*?```", _blank, text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", _blank, text)
    text = re.sub(r"https?://\S+", _blank, text)
    text = re.sub(r"\]\([^)\s]+(?:\s+\"[^\"]*\")?\)", _blank, text)
    return text


def defined_acronyms(text):
    """Acronyms defined in ``text`` via expansion, reverse, or <abbr>."""
    defined = set()
    for match in _EXPANSION_FIRST.finditer(text):
        defined.add(match.group(2))
    for match in _ACRONYM_FIRST.finditer(text):
        expansion = match.group(2)
        # Require a real expansion: at least two words, not a number/unit.
        if len(expansion.split()) >= 2 and not re.fullmatch(r"[\d.]+.*", expansion):
            defined.add(match.group(1))
    defined.update(m.group(1).upper() for m in _ABBR.finditer(text))
    return defined


def extract_acronyms(text, min_length=2):
    """Return [(token, line_number)] for prose acronyms, in order."""
    found = []
    for lineno, line in enumerate(strip_non_prose(text).splitlines(), start=1):
        for match in _ACRONYM.finditer(line):
            token = match.group(0)
            if len(token) >= min_length:
                found.append((token, lineno))
    return found


def check_text(text, known=None, min_length=2):
    """Return [{acronym, line, count}] for undefined acronyms in ``text``.

    ``line`` is the first prose occurrence. Results sorted by first line.
    """
    known = {str(k).upper() for k in (KNOWN_ACRONYMS if known is None else known)}
    defined = defined_acronyms(text)
    first_seen, counts = {}, {}
    # All-caps prose words (e.g. **GROUNDING ERROR**) also occur lowercase
    # in the same file; true acronyms do not. Exclude those.
    lower_words = {w.lower() for w in re.findall(r"\b[A-Za-z][A-Za-z0-9]*\b", strip_non_prose(text))
                   if any(ch.islower() for ch in w)}
    for token, lineno in extract_acronyms(text, min_length):
        if token in known or token in defined or token.lower() in lower_words:
            continue
        first_seen.setdefault(token, lineno)
        counts[token] = counts.get(token, 0) + 1
    return [{"acronym": token, "line": first_seen[token], "count": counts[token]}
            for token in sorted(first_seen, key=lambda t: first_seen[t])]


def load_known(path):
    """Load extra known terms from JSON: array or {"terms": [...]}."""
    data = json.loads(Path(path).read_text())
    terms = data["terms"] if isinstance(data, dict) else data
    if not isinstance(terms, list):
        raise ValueError("known-file JSON must be an array or {\"terms\": [...]}")
    out = set()
    for term in terms:
        if isinstance(term, dict):
            term = term.get("term", "")
        out.add(str(term).upper())
    return out


def collect_files(paths):
    """Expand files/dirs (``*.md`` under dirs) to a sorted file list."""
    files = []
    for path in paths:
        p = Path(path)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(str(path))
    return files


def check_files(files, known=None, min_length=2):
    """Return [{file, acronym, line, count}] across ``files``."""
    rows = []
    for path in files:
        for issue in check_text(path.read_text(), known, min_length):
            rows.append({"file": str(path), **issue})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="Markdown files/dirs (default: case-studies/)")
    ap.add_argument("--known-file", help="JSON array or {\"terms\": [...]} of extra known terms")
    ap.add_argument("--allow", action="append", default=[], metavar="TERM",
                    help="extra known acronym (repeatable)")
    ap.add_argument("--min-length", type=int, default=2,
                    help="minimum acronym length (default 2)")
    ap.add_argument("--json", action="store_true", help="emit JSON rows")
    args = ap.parse_args(argv)

    known = set(KNOWN_ACRONYMS)
    try:
        if args.known_file:
            known |= load_known(args.known_file)
        known |= {a.upper() for a in args.allow}
        files = collect_files(args.paths or [REPO / "case-studies"])
        rows = check_files(files, known, args.min_length)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"glossary_check: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['file']}:{row['line']}: undefined acronym {row['acronym']} "
                  f"(x{row['count']})")
        print(f"{len(rows)} undefined acronym(s) across {len(files)} file(s)")
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
