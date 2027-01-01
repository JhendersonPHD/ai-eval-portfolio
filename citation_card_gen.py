"""Eval citation card generator (pure Python, stdlib only).

Formats reproducible dataset/commit citations for portfolio projects
as BibTeX, APA-style plain text, or an accessible HTML card. Input is
a dict with ``title`` and ``authors`` (required) plus optional
``year``, ``url``, ``commit`` (7-40 hex chars), ``dataset``,
``version``, ``accessed`` (YYYY-MM-DD) and ``license``. Strict L3
air-gap: title, authors and dataset must not mention ``L2`` /
``GlassThorn``. All HTML output is escaped.
"""
import html
import re
from datetime import date

SCHEMA = "l3-portfolio/citation-card/v1"
_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_URL_RE = re.compile(r"^https?://\S+$")


class CitationError(ValueError):
    pass


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "citation"


def validate_citation(data):
    """Return a normalized citation dict or raise CitationError."""
    if not isinstance(data, dict):
        raise CitationError("citation must be an object")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise CitationError("title must be a non-empty string")
    authors = data.get("authors")
    if not isinstance(authors, list) or not authors:
        raise CitationError("authors must be a non-empty list")
    for author in authors:
        if not isinstance(author, str) or not author.strip():
            raise CitationError("authors must be non-empty strings")
    for field in ("title", "dataset"):
        value = data.get(field)
        if isinstance(value, str) and re.search(r"\bL2\b|GlassThorn", value, re.I):
            raise CitationError(f"{field} breaks the strict L3 air-gap")
    for author in authors:
        if re.search(r"\bL2\b|GlassThorn", author, re.I):
            raise CitationError("authors break the strict L3 air-gap")
    out = {"title": title.strip(), "authors": [a.strip() for a in authors]}
    year = data.get("year")
    if year is not None:
        if isinstance(year, bool) or not isinstance(year, int) or not 1900 <= year <= 2100:
            raise CitationError("year must be an integer between 1900 and 2100")
        out["year"] = year
    url = data.get("url")
    if url is not None:
        if not isinstance(url, str) or not _URL_RE.match(url.strip()):
            raise CitationError("url must be an http(s) URL")
        out["url"] = url.strip()
    commit = data.get("commit")
    if commit is not None:
        if not isinstance(commit, str) or not _COMMIT_RE.match(commit.strip()):
            raise CitationError("commit must be 7-40 hexadecimal characters")
        out["commit"] = commit.strip()
    accessed = data.get("accessed")
    if accessed is not None:
        if not isinstance(accessed, str) or not _DATE_RE.match(accessed.strip()):
            raise CitationError("accessed must be YYYY-MM-DD")
        try:
            date.fromisoformat(accessed.strip())
        except ValueError:
            raise CitationError("accessed must be a real calendar date")
        out["accessed"] = accessed.strip()
    for field in ("dataset", "version", "license"):
        value = data.get(field)
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise CitationError(f"{field} must be a non-empty string")
            out[field] = value.strip()
    return out


def citation_key(data):
    """BibTeX key: slugified title + year (year omitted if absent)."""
    citation = validate_citation(data)
    base = _slug(citation["title"])
    return f"{base}{citation['year']}" if "year" in citation else base


def format_bibtex(data):
    """Render the citation as a BibTeX @misc entry."""
    citation = validate_citation(data)
    fields = [("author", " and ".join(citation["authors"])),
              ("title", citation["title"])]
    if "year" in citation:
        fields.append(("year", str(citation["year"])))
    if "url" in citation:
        fields.append(("url", citation["url"]))
    if "dataset" in citation:
        fields.append(("note", f"Dataset: {citation['dataset']}"))
    if "commit" in citation:
        fields.append(("howpublished", f"Commit {citation['commit']}"))
    body = ",\n".join(f"  {name} = {{{value}}}" for name, value in fields)
    return f"@misc{{{citation_key(citation)},\n{body}\n}}\n"


def format_apa(data):
    """Render the citation as one APA-style plain-text line."""
    citation = validate_citation(data)
    authors = ", ".join(citation["authors"])
    year = f" ({citation['year']}). " if "year" in citation else ". "
    text = f"{authors}{year}{citation['title']}."
    if "url" in citation:
        text += f" {citation['url']}"
    if "commit" in citation:
        text += f" (commit {citation['commit']})"
    if "accessed" in citation:
        text += f" (accessed {citation['accessed']})"
    return text + "\n"


def render_card_html(data):
    """Render an accessible HTML citation card (<article>)."""
    citation = validate_citation(data)
    esc = html.escape
    rows = [f"  <dt>Authors</dt><dd>{esc(', '.join(citation['authors']))}</dd>"]
    if "year" in citation:
        rows.append(f"  <dt>Year</dt><dd>{citation['year']}</dd>")
    if "dataset" in citation:
        rows.append(f"  <dt>Dataset</dt><dd>{esc(citation['dataset'])}</dd>")
    if "version" in citation:
        rows.append(f"  <dt>Version</dt><dd>{esc(citation['version'])}</dd>")
    if "commit" in citation:
        rows.append(f"  <dt>Commit</dt><dd><code>{esc(citation['commit'])}</code></dd>")
    if "license" in citation:
        rows.append(f"  <dt>License</dt><dd>{esc(citation['license'])}</dd>")
    if "accessed" in citation:
        rows.append(f"  <dt>Accessed</dt><dd>{esc(citation['accessed'])}</dd>")
    if "url" in citation:
        rows.append(f'  <dt>URL</dt><dd><a href="{esc(citation["url"])}">'
                    f'{esc(citation["url"])}</a></dd>')
    return ('<article data-schema="' + SCHEMA + '">\n'
            f'  <h3>{esc(citation["title"])}</h3>\n'
            '  <dl>\n' + "\n".join(rows) + "\n  </dl>\n</article>\n")
