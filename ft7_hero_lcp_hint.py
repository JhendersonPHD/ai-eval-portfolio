"""Hero (LCP) image preload auditor (pure Python, stdlib only).

Audits already-authored HTML: above-the-fold hero images must not be
lazy-loaded, should carry ``fetchpriority="high"``, and should have a
matching ``<link rel="preload" as="image">`` in the head. Below-fold
images should be lazy.

Hero detection (deterministic, no layout engine): an ``<img>`` is a hero
when it has ``fetchpriority="high"``, a ``hero`` class/id token, sits
inside ``<header>``, or is the first ``<img>`` in the document (the LCP
proxy). All other images are below-fold.

Distinct from ``hero_preload_plan`` (picks one candidate from a metadata
list and renders preload links): this module audits rendered HTML and
reports mismatches.

Verified against https://web.dev/articles/optimize-lcp-image-loading
and https://developer.mozilla.org/en-US/docs/Web/HTML/Element/img
via search_hub (SearXNG tier1, 2027-01-02).
"""
import html
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-hero-lcp-hint/v1"


class HeroLcpError(ValueError):
    """Raised for malformed inputs."""


def _issue(code, message, severity="error", **extra):
    return {"code": code, "message": message, "severity": severity, **extra}


class _ImageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []
        self.preloads = []
        self._in_header = False

    def handle_starttag(self, tag, attrs):
        if tag == "header":
            self._in_header = True
        adict = dict(attrs)
        if tag == "img":
            self.images.append({"index": len(self.images), "src": adict.get("src"),
                                "attrs": adict, "in_header": self._in_header})
        elif tag == "link" and "preload" in adict.get("rel", "").lower().split():
            self.preloads.append(adict)

    def handle_endtag(self, tag):
        if tag == "header":
            self._in_header = False


def extract_images(html_text):
    """Return ``{"images": [...], "preloads": [...]}`` parsed from HTML."""
    parser = _ImageParser()
    parser.feed(html_text)
    return {"images": parser.images, "preloads": parser.preloads}


def _is_hero(image, is_first):
    attrs = image["attrs"]
    if attrs.get("fetchpriority", "").lower() == "high":
        return True
    tokens = set(attrs.get("class", "").lower().split()) | {attrs.get("id", "").lower()}
    if any("hero" in token for token in tokens):
        return True
    return bool(image["in_header"] or is_first)


def _positive_int(value):
    try:
        return int(value) > 0
    except (TypeError, ValueError):
        return False


def check_images(parsed, *, require_preload=True, require_fetchpriority=True):
    """Audit parsed images/preloads; return ``{schema, ok, issues, heroes}``."""
    images, preloads = parsed["images"], parsed["preloads"]
    issues, heroes = [], []
    preload_by_href = {}
    for preload in preloads:
        preload_by_href.setdefault(preload.get("href"), []).append(preload)
    for image in images:
        attrs = image["attrs"]
        is_hero = _is_hero(image, image["index"] == 0)
        if is_hero:
            heroes.append(image["index"])
        src = image.get("src")
        if not src:
            issues.append(_issue("missing_src", f"img[{image['index']}] has no src", index=image["index"]))
            continue
        if is_hero:
            if attrs.get("loading", "").lower() == "lazy":
                issues.append(_issue("lazy_hero", f"hero img[{image['index']}] {src!r} uses loading=lazy; hero must be eager", index=image["index"], src=src))
            if require_fetchpriority and attrs.get("fetchpriority", "").lower() != "high":
                issues.append(_issue("missing_fetchpriority", f"hero img[{image['index']}] {src!r} needs fetchpriority=high", index=image["index"], src=src))
            if require_preload:
                matches = preload_by_href.get(src, [])
                if not matches:
                    issues.append(_issue("missing_preload", f"hero img[{image['index']}] {src!r} has no matching preload link", index=image["index"], src=src))
                for preload in matches:
                    if preload.get("as", "").lower() != "image":
                        issues.append(_issue("preload_not_image", f"preload for {src!r} needs as=image", severity="warning", index=image["index"], src=src))
                    if preload.get("fetchpriority", "").lower() != "high":
                        issues.append(_issue("preload_not_high", f"preload for {src!r} should carry fetchpriority=high", severity="warning", index=image["index"], src=src))
            if not _positive_int(attrs.get("width")) or not _positive_int(attrs.get("height")):
                issues.append(_issue("missing_dimensions", f"hero img[{image['index']}] {src!r} needs positive width and height", index=image["index"], src=src))
            if not attrs.get("alt"):
                issues.append(_issue("missing_alt", f"hero img[{image['index']}] {src!r} needs alt text", index=image["index"], src=src))
        elif attrs.get("loading", "").lower() != "lazy":
            issues.append(_issue("not_lazy", f"below-fold img[{image['index']}] {src!r} should use loading=lazy", severity="warning", index=image["index"], src=src))
    return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
            "total_images": len(images), "hero_count": len(heroes),
            "heroes": heroes, "issues": issues}


def check_html(html_text, **kwargs):
    """Audit hero images in an HTML document."""
    return check_images(extract_images(html_text), **kwargs)


def check_file(path, **kwargs):
    """Read an .html/.htm file and audit its hero images."""
    path = Path(path)
    if path.suffix.lower() not in (".html", ".htm"):
        raise HeroLcpError(f"expected .html/.htm file, got {path.suffix!r}")
    return check_html(path.read_text(encoding="utf-8"), **kwargs)


def build_preload_link(src, *, fetchpriority="high"):
    """Render one ``<link rel="preload" as="image">`` tag for *src*."""
    if not isinstance(src, str) or not src:
        raise HeroLcpError("src must be a non-empty string")
    attrs = f'rel="preload" as="image" href="{html.escape(src, quote=True)}"'
    if fetchpriority:
        attrs += f' fetchpriority="{html.escape(str(fetchpriority), quote=True)}"'
    return f"<link {attrs}>"


def render_markdown(report):
    """Render a check report as Markdown."""
    lines = [f"# Hero LCP hint — {'PASS' if report['ok'] else 'FAIL'}",
             f"- schema: `{report['schema']}`",
             f"- images: {report['total_images']} (heroes: {report['hero_count']})"]
    for issue in report["issues"]:
        lines.append(f"- {issue['severity']} [{issue.get('index')}] `{issue['code']}`: {issue['message']}")
    if not report["issues"]:
        lines.append("- no issues")
    return "\n".join(lines) + "\n"
