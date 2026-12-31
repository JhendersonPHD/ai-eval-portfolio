#!/usr/bin/env python3
"""W373 (mm4, 2026-12-26) — nav aria-current uniqueness linter.

`aria-current` is the only machine-readable answer to "which link in this
navigation am I on right now?" (WCAG 4.1.2 Name, Role, Value). The WAI-ARIA
Authoring Practices attach `aria-current="page"` to exactly the current link
in the breadcrumb and disclosure-navigation examples; MDN enumerates the 7
valid tokens page|step|location|date|time|true|false
(https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-current ,
https://www.w3.org/WAI/ARIA/apg/patterns/breadcrumb/examples/breadcrumb/ ).
Sibling linters here check presence/naming (check_aria_landmarks.py,
check_breadcrumb_list.py, W371 check_iframe_title_attr.py) — none checks
UNIQUE declaration of the current page. nav.html is shared by every published
page, so a hardcoded aria-current="page" silently marks the WRONG page on the
other 146 copies.

FAIL (rc 1):
  N1 duplicate_current   2+ visible links in ONE navigation subtree declare a
                         truthy aria-current (any of page/step/location/date/
                         time/true) — AT announces two "current" positions.
  N2 wrong_value         a nav link declares aria-current="true". Legal
                         ARIA, wrong idiom for a page: ATs announce a bare
                         "current" with no kind instead of "current page".
  N3 bare_container      the navigation container itself (nav, role=
                         navigation, role=menubar) carries a truthy
                         aria-current — a container is never "the current
                         page"; the law is per-LINK.
  N4 breadcrumb_unmarked a breadcrumb nav (aria-label matching /breadcrumb|
                         面包屑/i, or class matching /breadcrumb/i) has >=1
                         crumb link but NO current crumb — the APG breadcrumb
                         pattern requires aria-current="page" on the last one.

ADVISORY (rc-neutral):
  A1 off_page_current    a truthy-current link whose path href does not
                         resolve to the audited file's own name. Same-
                         document fragment hrefs (#section) and self links
                         (href="index.html" in index.html) are EXEMPT: this
                         site's canonical nav convention is the anchor form
                         `<a href="#section" aria-current="page">`, so a
                         fragment-current is intentional, not a template bug.
  A2 current_on_nonlink  truthy aria-current on an <a> with no href (or an
                         empty one) — not focusable as a link; the
                         announcement is inconsistent across ATs.

Scope: links inside <nav>, [role=navigation], [role=menubar] subtrees.
Subtrees hidden from AT (aria-hidden="true", hidden, role=presentation/none)
are exempt. Content inside script/style/noscript/template/textarea ignored.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted by (file, line, law).

Usage:
    check_nav_aria_current.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
PATHs are files or directories (directories expand to *.html + *.htm).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-nav-aria-current/v1"

CURRENT_TOKENS = frozenset({"page", "step", "location", "date", "time",
                            "true", "false"})

_IGNORE = {"script", "style", "noscript", "template", "textarea"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param", "embed", "keygen"}
_NAV_TAGS = {"nav"}
_LINKY_ROLES = {"link", "menuitem", "menuitemradio", "menuitemcheckbox"}
_BREADCRUMB_LABEL_RE = re.compile(r"breadcrumb|面包屑", re.I)
_BREADCRUMB_CLASS_RE = re.compile(r"breadcrumb", re.I)

class _Collector(HTMLParser):
    """Navigation subtrees with their links; container attrs recorded."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict] = []          # {tag, ignored, nav_ref}
        self.navs: list[dict] = []

    def _ignored(self, tag: str) -> bool:
        parent = self.stack[-1]["ignored"] if self.stack else False
        return parent or tag in _IGNORE

    def _parent_nav(self) -> dict | None:
        return self.stack[-1]["nav_ref"] if self.stack else None

    def _open(self, tag: str, attrs_list) -> None:
        attrs = {k.lower(): (v if v is not None else "")
                 for k, v in attrs_list}
        ignored = self._ignored(tag)
        in_hidden = ((self.stack[-1]["in_hidden"] if self.stack else False)
                     or _is_hidden(attrs))
        role = attrs.get("role", "").strip().lower()
        nav_ref = self._parent_nav()
        if not ignored and not in_hidden and (
                tag in _NAV_TAGS or role in {"navigation", "menubar"}):
            nav_ref = {"line": self.getpos()[0], "attrs": attrs,
                       "container": tag if tag in _NAV_TAGS else role,
                       "links": [], "marks": []}
            self.navs.append(nav_ref)
        elif not ignored and nav_ref is not None:
            is_link = tag == "a" or role in _LINKY_ROLES
            if is_link:
                nav_ref["links"].append({
                    "line": self.getpos()[0], "tag": tag,
                    "href": attrs.get("href", "").strip(),
                    "aria_current": attrs.get("aria-current"),
                    "hidden": in_hidden,
                })
            elif "aria-current" in attrs and _truthy(attrs["aria-current"]):
                # non-link current marker (span last crumb) — counts for
                # N1 uniqueness and exempts a breadcrumb from N4
                nav_ref["marks"].append({"line": self.getpos()[0], "tag": tag,
                                         "hidden": in_hidden})
        if tag not in _VOID:
            self.stack.append({"tag": tag, "ignored": ignored,
                               "in_hidden": in_hidden, "nav_ref": nav_ref})

    def handle_starttag(self, tag, attrs_list):
        self._open(tag, attrs_list)

    def handle_startendtag(self, tag, attrs_list):
        # a self-closed <a .../> inside a nav still counts, but never nests
        depth = len(self.stack)
        self._open(tag, attrs_list)
        del self.stack[depth:]

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break


def _is_hidden(attrs: dict) -> bool:
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    if "hidden" in attrs:
        return True
    return (attrs.get("role") or "").strip().lower() in {"presentation", "none"}


def _truthy(val) -> bool:
    if val is None:
        return False
    v = val.strip().lower()
    return v != "" and v != "false"


def _norm_href(href: str) -> str:
    h = href.split("?", 1)[0].split("#", 1)[0].strip()
    return h.lstrip("./").rstrip("/")


def audit_text(text: str, *, file_path: Path | None = None) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    c = _Collector()
    c.feed(text)
    c.close()
    findings: list[dict] = []
    own = file_path.name.casefold() if file_path is not None else None

    for nav in c.navs:
        visible = [ln for ln in nav["links"] if not ln["hidden"]]
        currents = [ln for ln in visible if _truthy(ln["aria_current"])]
        marks = [m for m in nav.get("marks", []) if not m["hidden"]]
        declared = sorted(currents + marks, key=lambda x: x["line"])

        # N3 container-level declaration
        if _truthy(nav["attrs"].get("aria-current")):
            findings.append({
                "law": "N3", "kind": "bare_container", "line": nav["line"],
                "detail": f'nav container <{nav["container"]}> declares '
                          f'aria-current="{nav["attrs"]["aria-current"].strip()}" '
                          "— a container is never the current page; the "
                          "declaration belongs on a link",
            })

        # N1 uniqueness across links AND non-link current markers
        if len(declared) > 1:
            lines = ", ".join(str(x["line"]) for x in declared)
            findings.append({
                "law": "N1", "kind": "duplicate_current",
                "line": declared[0]["line"],
                "detail": f"{len(declared)} elements in one navigation declare "
                          f"a truthy aria-current (lines {lines}) — ATs present "
                          "two current positions for one page",
            })

        for cur in currents:
            tok = (cur["aria_current"] or "").strip().lower()
            if tok not in CURRENT_TOKENS:
                findings.append({
                    "law": "A3", "kind": "invalid_token", "line": cur["line"],
                    "detail": f'aria-current="{cur["aria_current"]}" is not one '
                              "of page|step|location|date|time|true|false — "
                              "ATs ignore it, leaving the nav with no current "
                              "link",
                })
            elif tok == "true":
                findings.append({
                    "law": "N2", "kind": "wrong_value", "line": cur["line"],
                    "detail": 'aria-current="true" on a nav link — use "page" '
                              "so ATs announce \"current page\" with its kind "
                              "instead of a bare \"current\"",
                })
            if own is not None and cur["href"]:
                resolved = _norm_href(cur["href"])
                if resolved and resolved.casefold() != own:
                    findings.append({
                        "law": "A1", "kind": "off_page_current",
                        "line": cur["line"],
                        "detail": f'aria-current link href="{cur["href"]}" '
                                  f"resolves to {resolved or '/'}, not {own} — "
                                  "a shared template nav marks the wrong page",
                    })
            elif own is not None and not cur["href"]:
                findings.append({
                    "law": "A2", "kind": "current_on_nonlink",
                    "line": cur["line"],
                    "detail": "truthy aria-current on an <a> with no href — "
                              "not focusable; current-page announcement is "
                              "inconsistent across ATs",
                })

        # N4 breadcrumb: >=1 crumb link, none current
        label = nav["attrs"].get("aria-label", "")
        cls = nav["attrs"].get("class", "")
        if _BREADCRUMB_LABEL_RE.search(label) or _BREADCRUMB_CLASS_RE.search(cls):
            crumbs = [ln for ln in visible if ln["href"]]
            if crumbs and not declared:
                findings.append({
                    "law": "N4", "kind": "breadcrumb_unmarked",
                    "line": nav["line"],
                    "detail": f"breadcrumb nav with {len(crumbs)} crumb links "
                              "declares no aria-current — the APG pattern "
                              "requires aria-current=\"page\" on the last crumb",
                })

    findings.sort(key=lambda f: (f["line"], f["law"]))
    return findings


# ---------------------------------------------------------------- CLI

def _expand(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        pp = Path(p)
        if pp.is_dir():
            out += sorted(pp.rglob("*.html")) + sorted(pp.rglob("*.htm"))
        elif pp.is_file():
            out.append(pp)
        else:
            raise FileNotFoundError(str(pp))
    return out


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_nav_aria_current.py",
        description="nav aria-current uniqueness linter (N1-N4 FAIL, A1-A3 advisory)")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        files = _expand(args.paths)
    except (FileNotFoundError, NotADirectoryError) as e:
        print(f"unreadable input: {e}", file=sys.stderr)
        return 2

    rows: list[dict] = []
    for fp in files:
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print(f"unreadable input: {e}", file=sys.stderr)
            return 2
        for f in audit_text(text, file_path=fp):
            rows.append({"file": str(fp), **f})
    rows.sort(key=lambda r: (r["file"], r["line"], r["law"]))
    fails = [r for r in rows if r["law"].startswith("N")]

    if args.format == "json":
        body = json.dumps({"schema": SCHEMA, "files": len(files),
                           "fail_count": len(fails),
                           "advisory_count": len(rows) - len(fails),
                           "findings": rows}, indent=2) + "\n"
    else:
        lines = [f"# check_nav_aria_current — {len(files)} file(s), "
                 f"{len(fails)} FAIL, {len(rows) - len(fails)} advisory", ""]
        for r in rows:
            mark = "FAIL" if r["law"].startswith("N") else "ADVISORY"
            lines.append(f"- **{r['law']}** `{r['kind']}` {mark} "
                         f"`{r['file']}:{r['line']}` — {r['detail']}")
        if not rows:
            lines.append("No findings: every navigation declares its current "
                         "link uniquely with aria-current=page (or none).")
        body = "\n".join(lines) + "\n"

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    if not args.quiet or args.format == "json":
        sys.stdout.write(body)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
