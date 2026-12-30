"""Wave 236 — every named table wrapper class used in site/ is defined
with overflow-x:auto in style.css, and sticky thead for the named wrappers."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))
WRAPPER_TOKENS = ("tw", "ocm-wrap", "rifpm-wrap", "oc-wrap", "ar-scroll",
                  "ck-table-wrap", "bro-table-scroll")


def test_named_wrappers_defined_with_overflow():
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    used = set()
    inline_css = ""
    for p in PAGES:
        for cls in re.findall(r'class="([^"]+)"', p.read_text(encoding="utf-8", errors="ignore")):
            inline_css += "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", p.read_text(encoding="utf-8", errors="ignore"), re.S))
            for token in cls.split():
                if token in WRAPPER_TOKENS:
                    used.add(token)
    missing = [t for t in sorted(used)
               if not re.search(r"\." + re.escape(t) + r"(?![\w-])[^{]*\{[^}]*overflow-x", css + inline_css)]
    assert not missing, missing


def test_named_wrappers_have_sticky_thead():
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    for token in ("tw", "ocm-wrap", "rifpm-wrap", "oc-wrap", "ck-table-wrap"):
        assert re.search(r"\." + re.escape(token) + r" thead th[,{][^}]*position:sticky", css), token
