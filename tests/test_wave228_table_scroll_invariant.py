"""Wave 228 — per-table mobile scroll invariant (strengthens W224's global
wrap-count heuristic): every <table> must either sit inside <main> on a page
whose loaded CSS has a `main table` bare-table overflow rule, or inside a
scroll wrapper whose class is actually defined with overflow-x:auto in a
CSS file (or inline <style>) that page loads, or carry inline
style="overflow-x:auto". Catches the W228 hub bug: 9 tables in
.ocm-wrap/.rifpm-wrap, classes with no rule anywhere, no <main>."""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))
VOID = {"meta", "link", "br", "img", "input", "hr", "source", "wbr"}


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.tables = []  # (in_main, [(class, style), ...])

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.tables.append(
                (any(t == "main" for t, _, _ in self.stack),
                 [(c, s) for _, c, s in self.stack]))
        if tag not in VOID:
            self.stack.append((tag, a.get("class", ""), a.get("style", "")))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def _loaded_css(page: Path, text: str) -> str:
    css = ""
    for href in re.findall(r'<link[^>]+href="([^"]+\.css)"', text):
        p = (page.parent / href).resolve()
        if p.exists():
            css += p.read_text(encoding="utf-8", errors="ignore") + "\n"
    css += "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", text, re.S))
    return css


def _wrapper_classes(ancestors):
    out = []
    for cls, style in ancestors:
        if "overflow-x" in style:
            out.append("__inline__")
        for token in cls.split():
            if token == "tw" or "wrap" in token or "scroll" in token:
                out.append(token)
    return out


def _class_has_overflow(css: str, cls: str) -> bool:
    if cls == "__inline__":
        return True
    for m in re.finditer(r"\." + re.escape(cls) + r"(?![\w-])[^{]*\{([^}]*)\}", css):
        if "overflow-x" in m.group(1):
            return True
    return False


def test_every_table_scrolls_on_mobile():
    failures = []
    for p in PAGES:
        text = p.read_text(encoding="utf-8", errors="ignore")
        parser = _Tables()
        parser.feed(text)
        if not parser.tables:
            continue
        css = _loaded_css(p, text)
        has_bare_rule = bool(re.search(r"main table[^{]*\{[^}]*overflow-x", css))
        for in_main, ancestors in parser.tables:
            if in_main and has_bare_rule:
                continue
            wrappers = _wrapper_classes(ancestors)
            if not any(_class_has_overflow(css, w) for w in wrappers):
                failures.append((p.name, wrappers))
    assert not failures, failures


def test_hub_wrappers_defined_in_style_css():
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    assert _class_has_overflow(css, "ocm-wrap")
    assert _class_has_overflow(css, "rifpm-wrap")
