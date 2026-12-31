#!/usr/bin/env python3
"""img_alt_filename_redundancy_cli.py — does an ``alt`` leak a file name or
repeat the text sitting next to the image? Read-only, stdlib-only, offline.

WHY THIS IS NOT A FIFTH GENERIC alt LINTER. Four alt tools ship in this repo
and their union covers "missing / short / long / role word / placeholder /
duplicate / context conflict":

* ``scripts/check_alt_text_quality.py`` (``alt-text-quality/v1``) owns the
  content axis Q1-Q7. Its Q5 ``alt_is_filename`` fires ONLY when the
  normalised alt is EXACTLY the src stem, the basename, or the raw ref
  (``_filenameish``). An alt that says "Bar chart from chart-v3-final.png
  showing latency" passes Q5, W348 and W129 untouched.
* ``scripts/html_img_alt_length_lint_cli.py`` (W348) owns element scope,
  length bands, speech time, role words anywhere (L4) and cross-page
  duplicates (L5).
* ``scripts/portfolio_img_alt_quality_cli.py`` (W129) owns context: link
  names, ``aria-label`` conflicts, ``aria-hidden`` discarding a name, and
  alt restating its own ``<figcaption>`` (A2).
* ``scripts/check_alt_coverage.py`` / ``check_accessibility_labels.py``
  (W326) own the coverage and presence floors.

The axes measured as unowned before writing (grep ``adjacent|sibling|camera|
IMG_`` across all four: zero hits) are the two below, plus tool-default names:

* **E1 ``alt_contains_filename``** — a file-name token survives inside the
  alt: an image extension (``….png``), or the ``src`` stem verbatim inside a
  longer sentence. Q5's equality test cannot see it. WHATWG: "Markup
  generators should generally avoid using the image's own filename as the
  alternative text"
  (https://html.spec.whatwg.org/multipage/images.html#alt).
* **E2 ``alt_camera_default_name``** — the alt is the tool's default file
  name: ``IMG_1234``, ``DSC 0042``, ``PXL_20240101``, ``Screenshot 2024-01-01
  at 10.22.33``, ``image 12``. Not a description at all, and not a role word
  (L4 owns ``image``/``photo`` as advisory; here the digits are the tell).
* **E3 ``alt_redundant_with_adjacent_text``** — the alt repeats real text
  next to the image. W3C WAI's alt decision tree: an image "shows content
  that is redundant to *real* text nearby → Use an empty ``alt`` attribute"
  and an image whose text "is also present as *real* text nearby → empty
  alt" (https://www.w3.org/WAI/tutorials/images/decision-tree/). W129 A2
  covers the ``<figcaption>`` case only; this law covers any block ancestor
  and EXCLUDES figcaption text so the two never double-count.
* **A1 ``alt_machine_token``** — a slug / percent-encoded token where a
  sentence belongs (advisory).

Deliberately NOT owned: presence, length, role words, placeholders, per-page
and cross-page duplicates, link accessible names, aria conflicts, figcaption
restatement. ``img`` only — W348 owns ``area`` and ``input[type=image]``.

Decorative convention shared with the family: ``alt=""``,
``role="presentation"``/``"none"`` and ``aria-hidden="true"`` are exempt from
every law and counted in the census.

Exit codes: 0 clean, 1 any E finding (or any advisory under
``--strict-advisories``), 2 InputLaw, 3 SfwViolation.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/img-alt-filename-redundancy/v1"
SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load sibling {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


try:  # one parser (W199), one SFW vocabulary (SRCSET)
    W199 = _load("w338_alt_scroll_sibling",
                 SCRIPTS / "check_table_scroll_wrap.py")
    SRCSET = _load("w338_alt_srcset_sibling",
                   SCRIPTS / "check_srcset_width_audit.py")
except SystemExit as exc:                                # pragma: no cover
    print(str(exc), file=sys.stderr)
    raise SystemExit(2)

Node = W199.Node
InputLaw = W199.InputLaw
SfwViolation = W199.SfwViolation
BANNED_SFW_TOKENS = SRCSET.BANNED_SFW_TOKENS

# ------------------------------------------------------------- vocabularies

EXT_RE = re.compile(
    r"\b[\w][\w\-.]*\.(?:png|jpe?g|gif|webp|avif|svg|bmp|tiff?)\b", re.I)
CAMERA_RE = re.compile(
    r"\b(?:img|dsc|dscf|dscn|pxl|pict|scan|screenshot|screen[\s_-]*shot|"
    r"untitled|image|whatsapp)[\s_\-]*\d{2,}\b", re.I)
SEP_RE = re.compile(r"[-_./%\\]")
DIGIT_RE = re.compile(r"\d")
PCT_RE = re.compile(r"%[0-9a-fA-F]{2}")
NONWORD_RE = re.compile(r"[^a-z0-9]+")
BLOCK_TAGS = frozenset((
    "figure", "a", "p", "li", "td", "th", "dd", "dt", "blockquote",
    "caption", "h1", "h2", "h3", "h4", "h5", "h6", "div", "section",
    "article", "aside", "main", "form", "fieldset"))
SKIP_TEXT_TAGS = frozenset(("script", "style", "noscript", "template",
                            "figcaption", "head"))
DECORATIVE_ROLES = frozenset(("presentation", "none"))

# E3 advisory by default: an author may have chosen the redundancy on
# purpose (a logo inside its own link text is the WAI example), and the
# census tells how common it is before a ratchet is set. --strict-advisories
# promotes it. E1/E2 are errors: a file name or a camera default is never a
# description.
SEVERITY = {"E1": "error", "E2": "error", "E3": "advisory", "A1": "advisory"}


def machine_stem(stem: str) -> bool:
    """Does this stem look like a machine-generated file name?

    Conservative on purpose: a false E1 on ordinary prose costs more than a
    missed leak. Evidence required is snake_case (never prose), or any
    digit-bearing segment (``chart-v3-final``, ``h3_promo_w351``,
    ``agent-zombie-trace-hook-12s``), or a run-together segment of 9+
    characters that no author writes in a sentence
    (``agent_zombie_trace_looping_corridor_hook`` via the underscore rule,
    ``screenshot-lipsyncseamflicker`` via this one). All-alpha hyphenated
    stems of ordinary words (``win-rate``, ``logo-mark``,
    ``latency-by-model``) are phrases, not file names.
    """
    segs = [s for s in SEP_RE.split(stem) if s]
    if not segs:
        return False
    if "_" in stem:
        return True
    if any(DIGIT_RE.search(s) for s in segs):
        return True
    return any(len(s) >= 9 for s in segs)


def norm(text: str) -> str:
    return NONWORD_RE.sub(" ", text.lower()).strip()


def visible_text(node: Node) -> str:
    """Whitespace-normalised text under ``node``, minus hidden/owned parts."""
    parts: List[str] = list(node.text)

    def walk(n: Node) -> None:
        for c in n.children:
            if c.tag in SKIP_TEXT_TAGS:
                continue
            parts.extend(c.text)
            walk(c)

    walk(node)
    return " ".join(" ".join(parts).split())


def images(root: Node) -> List[Node]:
    out: List[Node] = []

    def walk(n: Node) -> None:
        for c in n.children:
            if c.tag == "img":
                out.append(c)
            walk(c)

    walk(root)
    return out


def refs_of(img: Node) -> List[str]:
    src = img.attrs.get("src", "")
    if src:
        return [src]
    srcset = img.attrs.get("srcset", "")
    return [p.split()[0] for p in srcset.split(",") if p.strip()]


def is_decorative(img: Node) -> bool:
    if img.attrs.get("role", "").lower() in DECORATIVE_ROLES:
        return True
    if img.attrs.get("aria-hidden", "").lower() == "true":
        return True
    return "alt" in img.attrs and not img.attrs["alt"].strip()


def block_ancestor(img: Node) -> Optional[Node]:
    n = img.parent
    while n is not None and n.tag != "#root":
        if n.tag in BLOCK_TAGS:
            return n
        n = n.parent
    return None


def alt_of(img: Node) -> str:
    return img.attrs.get("alt", "").strip()


def src_stem(ref: str) -> str:
    path = unquote(urlsplit(ref).path)
    base = path.rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[0] if "." in base else base


def judge_img(img: Node, page: str) -> List[dict]:
    alt = alt_of(img)
    if not alt:
        return []
    nalt = norm(alt)
    findings: List[dict] = []
    fired_e1 = False

    m = EXT_RE.search(alt)
    if m:
        fired_e1 = True
        findings.append({
            "law": "E1", "page": page, "line": img.line,
            "detail": (f"alt carries the file-name token "
                       f"'{m.group(0)}': a screen reader announces the file "
                       f"name, which is not a textual replacement for the "
                       f"image (WHATWG: 'avoid using the image's own "
                       f"filename as the alternative text')"),
        })
    for ref in ([] if fired_e1 else refs_of(img)):
        stem = src_stem(ref)
        nstem = norm(stem)
        if not nstem or nalt in (nstem, norm(ref.rsplit("/", 1)[-1]),
                                 norm(ref)):
            continue          # exact match: Q5 alt_is_filename already owns
        if len(nstem) < 6 or not machine_stem(stem):
            continue          # "win-rate" is a phrase, "chart-v3-final" is not
        if re.search(r"(?<![a-z0-9])" + re.escape(nstem) + r"(?![a-z0-9])",
                     nalt):
            fired_e1 = True
            findings.append({
                "law": "E1", "page": page, "line": img.line,
                "detail": (f"alt repeats the src stem '{stem}' inside a "
                           f"sentence: the file name is not a description "
                           f"(Q5 only catches an alt that IS the stem)"),
            })
            break

    m = CAMERA_RE.search(alt)
    if m:
        findings.append({
            "law": "E2", "page": page, "line": img.line,
            "detail": (f"alt is the tool's default file name "
                       f"('{m.group(0)}'): no description of the image "
                       f"exists for a screen-reader user"),
        })

    anc = block_ancestor(img)
    if anc is not None and len(nalt) >= 12 and not nalt.isdigit():
        ntext = norm(visible_text(anc))
        if nalt in ntext:
            findings.append({
                "law": "E3", "page": page, "line": img.line,
                "detail": (f"alt repeats real text already inside "
                           f"<{anc.tag}>: WAI's alt decision tree asks for "
                           f"an empty alt when the image is redundant to "
                           f"nearby text (figcaption excluded: W129 A2)"),
            })

    # W129 precedent: never double-count a defect another law already
    # reported. A camera default or a file-name leak IS a machine token.
    if not fired_e1 and not findings and not re.search(r"\s", alt) \
            and len(alt) >= 8:
        if PCT_RE.search(alt) or len(SEP_RE.findall(alt)) >= 2 \
                or (DIGIT_RE.search(alt) and SEP_RE.search(alt)):
            findings.append({
                "law": "A1", "page": page, "line": img.line,
                "detail": (f"alt is a machine token ('{alt[:40]}'), not a "
                           f"sentence: it reads as punctuation to a screen "
                           f"reader"),
            })
    return findings


def sfw_guard(text: str) -> None:
    W199.sfw_guard(text, BANNED_SFW_TOKENS)


def run(root: Path, excludes: List[str]) -> dict:
    files = W199.walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    findings: List[dict] = []
    census = {"files_scanned": 0, "img_elements": 0,
              "decorative_skipped": 0, "alt_empty": 0, "alt_missing": 0,
              "alt_judged": 0, "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        rel = str(page.relative_to(root))
        census["files_scanned"] += 1
        sfw_guard(rel)
        tree_root, _ = W199.build_tree(html_text)
        for img in images(tree_root):
            census["img_elements"] += 1
            if "alt" not in img.attrs:
                census["alt_missing"] += 1        # W326/W348 L1 own this
            if is_decorative(img):
                if "alt" in img.attrs and not img.attrs["alt"].strip():
                    census["alt_empty"] += 1
                census["decorative_skipped"] += 1
                continue
            if not alt_of(img):
                continue
            census["alt_judged"] += 1
            for f in judge_img(img, rel):
                sfw_guard(f["detail"])
                findings.append(f)
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    for law in ("E1", "E2", "E3", "A1"):
        census["by_law"][law] = sum(1 for f in findings if f["law"] == law)
    return {"schema": SCHEMA, "root": str(root), "census": census,
            "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    lines = [
        f"# img alt filename / redundancy audit (`{SCHEMA}`)",
        "",
        f"root `{report['root']}` | files {c['files_scanned']} | img "
        f"{c['img_elements']} (decorative {c['decorative_skipped']}, empty "
        f"alt {c['alt_empty']}, no alt {c['alt_missing']}) | judged "
        f"{c['alt_judged']}",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: no alt leaks a file name or tool default, "
                     "none is a machine token, and none repeats the real "
                     "text next to its image.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} "
                         f"| {f['detail'].replace('|', chr(92) + '|')} |")
        lines.append("")
        lines.append("E1 file-name token in the alt (error) - E2 tool default "
                     "name (error) - E3 repeats adjacent real text (advisory, "
                     "WAI decision tree) - A1 machine token (advisory). "
                     "Presence, length, role words, placeholders and "
                     "duplicates stay with W326/W348/Q1-Q7/W129.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="img alt file-name / redundancy linter")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        report = run(root, args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' - no artifact written",
              file=sys.stderr)
        return 3

    payload = json.dumps(report, indent=1, sort_keys=True) + "\n"
    if args.md_out:
        Path(args.md_out).write_text(to_md(report), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")
    if args.json:
        sys.stdout.write(payload)
    elif not args.quiet:
        sys.stdout.write(to_md(report))
    errors = sum(1 for f in report["findings"]
                 if SEVERITY[f["law"]] == "error")
    advisories = sum(1 for f in report["findings"]
                     if SEVERITY[f["law"]] == "advisory")
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":                                # pragma: no cover
    sys.exit(main())
