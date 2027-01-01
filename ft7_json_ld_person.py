"""Person schema completeness check (pure Python, stdlib only).

Validates portfolio ``schema.org`` ``Person`` structured data: the
node must be a ``Person`` with a real ``name`` (and, when required,
``url`` / ``jobTitle``), ``url``/``sameAs`` entries must be absolute
https URLs, and no string value anywhere in the node may leak a
private contact token -- an email, phone number, LAN / tailnet
address, or secret reference. Distinct from ``qa/check_jsonld_fields``
(generic required-key registry): this module is Person-specific and
hygiene-first.

Public API:
    find_private_tokens(value) -> list[{kind, value, path}]
    check_person(person, **kwargs) -> dict
    check_persons(persons, **kwargs) -> dict
    build_person(name, **kwargs) -> dict
    to_json_ld_script(person, **kwargs) -> str
    strip_private_fields(person) -> dict
    extract_persons(html) -> list[dict]
    check_html(html, **kwargs) / check_json_text(text, **kwargs)
    check_file(path, **kwargs) -> dict
    render_markdown(report) -> str

Issue codes: ``missing_context``, ``wrong_type``, ``missing_name``,
``placeholder_name``, ``missing_url``, ``bad_url``, ``missing_job_title``,
``bad_same_as``, ``duplicate_same_as``, ``private_field``,
``private_token``, ``air_gap``. ``ok`` is True when there are no
error-severity issues.
"""
import json
import re
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-json-ld-person/v1"
CONTEXT = "https://schema.org"

_PRIVATE_FIELDS = {"telephone", "email", "homeLocation", "birthDate"}
_PLACEHOLDERS = {"john doe", "jane doe", "your name", "your name here",
                 "todo", "tbd", "n/a", "name", "person", "author"}
_TOKEN_PATTERNS = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\d)")),
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("tailnet", re.compile(r"\b[A-Za-z0-9-]+\.ts\.net\b", re.I)),
    ("local_domain", re.compile(r"\b[A-Za-z0-9-]+\.local\b", re.I)),
    ("secret_ref", re.compile(r"\bop://[^\s\"']+|\b(?:api[_-]?key|token)\s*[:=]\s*\S+", re.I)),
)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


class PersonError(ValueError):
    """Raised for malformed inputs."""


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def _is_https_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def find_private_tokens(value, *, path="$"):
    """Recursively find private contact tokens in strings.

    Returns ``[{kind, value, path}]``; dict keys are joined with
    ``.`` and list indices with ``[i]``. ``@context``/``@type``
    values are skipped (they are schema vocabulary, not prose).
    """
    findings = []
    if isinstance(value, str):
        for kind, pattern in _TOKEN_PATTERNS:
            for match in pattern.finditer(value):
                findings.append({"kind": kind, "value": match.group(0), "path": path})
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in ("@context", "@type"):
                continue
            findings.extend(find_private_tokens(item, path=f"{path}.{key}"))
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            findings.extend(find_private_tokens(item, path=f"{path}[{index}]"))
    return findings


def _type_names(person):
    raw = person.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, (list, tuple)):
        return [item for item in raw if isinstance(item, str)]
    return []


def check_person(person, *, require_context=False, require_url=False,
                 require_job_title=False):
    """Check one Person node; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(person, dict):
        raise PersonError(f"person must be a dict: {person!r}")
    issues = []
    if require_context and person.get("@context") != CONTEXT:
        issues.append(_issue("missing_context",
                             f"@context must be {CONTEXT!r}, got {person.get('@context')!r}"))
    types = _type_names(person)
    if not types:
        issues.append(_issue("wrong_type", "Person node has no @type"))
    elif not any(t.lower() == "person" for t in types):
        issues.append(_issue("wrong_type", f"@type should be Person, got {types!r}"))

    name = person.get("name")
    if not isinstance(name, str) or not name.strip():
        issues.append(_issue("missing_name", "Person has no name"))
    elif name.strip().lower() in _PLACEHOLDERS:
        issues.append(_issue("placeholder_name", f"name looks like a placeholder: {name!r}"))

    url = person.get("url")
    if url is None:
        if require_url:
            issues.append(_issue("missing_url", "Person has no url"))
    elif not _is_https_url(url):
        issues.append(_issue("bad_url", f"url must be an absolute https URL: {url!r}"))

    job_title = person.get("jobTitle")
    if job_title is None:
        if require_job_title:
            issues.append(_issue("missing_job_title", "Person has no jobTitle"))
    elif not isinstance(job_title, str) or not job_title.strip():
        issues.append(_issue("missing_job_title", "jobTitle is present but empty"))

    same_as = person.get("sameAs")
    if same_as is not None:
        if not isinstance(same_as, (list, tuple)) or not same_as:
            issues.append(_issue("bad_same_as", "sameAs must be a non-empty list of https URLs"))
        else:
            seen = set()
            for entry in same_as:
                if not _is_https_url(entry):
                    issues.append(_issue("bad_same_as",
                                         f"sameAs entry must be an absolute https URL: {entry!r}"))
                elif entry in seen:
                    issues.append(_issue("duplicate_same_as",
                                         f"sameAs entry repeated: {entry!r}", severity="warning"))
                seen.add(entry)

    for key in _PRIVATE_FIELDS:
        if key in person:
            issues.append(_issue("private_field", f"private contact field present: {key}"))
    for finding in find_private_tokens(person):
        issues.append(_issue("private_token",
                             f"{finding['kind']} token in {finding['path']}: {finding['value']!r}"))
    for key in ("name", "description", "jobTitle"):
        value = person.get(key)
        if isinstance(value, str) and _AIRGAP_RE.search(value):
            issues.append(_issue("air_gap", f"{key} breaks the strict L3 air-gap"))

    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues,
            "normalized": {
                "name": name.strip() if isinstance(name, str) else None,
                "url": url if isinstance(url, str) else None,
                "jobTitle": job_title if isinstance(job_title, str) else None,
                "sameAs": list(same_as) if isinstance(same_as, (list, tuple)) else None}}


def check_persons(persons, **kwargs):
    """Check a list (or ``{persons|items|@graph}`` wrapper); return a report."""
    if isinstance(persons, dict):
        persons = next((persons[k] for k in ("persons", "items", "@graph")
                        if isinstance(persons.get(k), list)), None)
    if not isinstance(persons, (list, tuple)):
        raise PersonError("persons must be a list or a {persons|items|@graph} wrapper")
    results = [check_person(person, **kwargs) for person in persons]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "persons": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


def build_person(name, *, url=None, job_title=None, description=None,
                 same_as=None, image=None, works_for=None,
                 context=CONTEXT):
    """Build a validated Person node, including only provided fields."""
    if not isinstance(name, str) or not name.strip():
        raise PersonError(f"name must be a non-empty string, got {name!r}")
    if url is not None and not _is_https_url(url):
        raise PersonError(f"url must be an absolute https URL: {url!r}")
    if same_as is not None:
        if not isinstance(same_as, (list, tuple)) or not same_as \
                or not all(_is_https_url(entry) for entry in same_as):
            raise PersonError("same_as must be a non-empty list of https URLs")
    person = {"@context": context, "@type": "Person", "name": name.strip()}
    if url:
        person["url"] = url
    if isinstance(job_title, str) and job_title.strip():
        person["jobTitle"] = job_title.strip()
    if isinstance(description, str) and description.strip():
        person["description"] = description.strip()
    if same_as:
        person["sameAs"] = list(same_as)
    if isinstance(image, str) and image.strip():
        person["image"] = image.strip()
    if isinstance(works_for, str) and works_for.strip():
        person["worksFor"] = works_for.strip()
    return person


def to_json_ld_script(person, *, context=CONTEXT):
    """Render a Person node as a ``<script type="application/ld+json">`` block."""
    node = dict(person)
    node.setdefault("@context", context)
    payload = json.dumps(node, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def strip_private_fields(person):
    """Return a copy of *person* with private contact fields removed.

    Removes ``telephone``/``email``/``homeLocation``/``birthDate``
    keys recursively; string values are left untouched (token hits
    still need a human rewrite). Input is not mutated.
    """
    if isinstance(person, dict):
        return {key: strip_private_fields(value) for key, value in person.items()
                if key not in _PRIVATE_FIELDS}
    if isinstance(person, (list, tuple)):
        return [strip_private_fields(item) for item in person]
    return person


class _LdScriptParser(HTMLParser):
    """Collect raw <script type="application/ld+json"> blocks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self._in_script = False
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").lower() == "application/ld+json":
            self._in_script = True
            self._buf = []

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._in_script:
            self._in_script = False
            self.blocks.append("".join(self._buf))


def _walk_persons(node, found):
    if isinstance(node, dict):
        if any(t.lower() == "person" for t in _type_names(node)):
            found.append(node)
        for value in node.values():
            _walk_persons(value, found)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _walk_persons(item, found)


def extract_persons(html_text):
    """Extract every Person node from ld+json blocks in an HTML document."""
    if not isinstance(html_text, str):
        raise PersonError(f"html must be a string, got {html_text!r}")
    parser = _LdScriptParser()
    parser.feed(html_text)
    persons = []
    for block in parser.blocks:
        try:
            parsed = json.loads(block)
        except ValueError:
            continue
        _walk_persons(parsed, persons)
    return persons


def check_html(html_text, **kwargs):
    """Lint every Person node embedded in an HTML document."""
    return check_persons(extract_persons(html_text), **kwargs)


def check_json_text(text, **kwargs):
    """Lint every Person node in a JSON document (dict, list, or @graph)."""
    if not isinstance(text, str):
        raise PersonError(f"text must be a string, got {text!r}")
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise PersonError(f"invalid JSON: {exc}") from exc
    persons = []
    _walk_persons(parsed, persons)
    return check_persons(persons, **kwargs)


def check_file(path, **kwargs):
    """Read a .html/.htm/.json file and lint its Person nodes."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise PersonError(f"cannot read {path!r}: {exc}") from exc
    suffix = PurePosixPath(str(path)).suffix.lower()
    if suffix in (".html", ".htm"):
        report = check_html(text, **kwargs)
    elif suffix == ".json":
        report = check_json_text(text, **kwargs)
    else:
        raise PersonError(f"unsupported Person file extension: {suffix!r}")
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render a check_* report as Markdown."""
    lines = [f"# Person JSON-LD Audit ({report['schema']})", "",
             f"- persons checked: {report['checked']}  ok: "
             f"{sum(1 for p in report['persons'] if p['ok'])}  "
             f"bad: {sum(1 for p in report['persons'] if not p['ok'])}", ""]
    for person in report["persons"]:
        label = person["normalized"].get("name") or "unnamed"
        if person["ok"]:
            lines.append(f"- OK `{label}`")
        else:
            codes = ", ".join(i["code"] for i in person["issues"])
            lines.append(f"- BAD `{label}` ({codes})")
    return "\n".join(lines) + "\n"
