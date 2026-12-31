#!/usr/bin/env python3
"""Benchmark-card roster CENSUS (Wave 441).

Distinct from W953/W950/W956 (five-way Copy/snippet/footnote parity over a
HARD-CODED five-page list) and W384 check_internal_anchors.py (generic
href="#frag" resolution, no card semantics): those gates can never notice a
SIXTH page that copies the benchmark card, because they only ever look at
the five pages the roster names. This gate derives the truth from content:

  C1 census  - every site/**/*.html carrying all JSON commands in a visible
               <pre> block must be a roster page or the card source itself;
               every roster page must actually carry the snippet.
  C2 landing - each roster entry's #audit-90s anchor exists exactly once and
               the command block AND the Footnote paragraph land within
               ANCHOR_PROX chars after it (a shared anchor landing on the
               wrong section passes W384 but misleads the recruiter).
  C3 prose   - every "N audit-90s cards/pages" cardinality phrase on the
               card page (spelled words or digits) equals len(audit_90s_pages);
               zero mentions is vacuous and never green.

Stdlib only, no network. Exit 0 = aligned, 1 = drift, 2 = input law
(root missing / card JSON missing or invalid / empty command list).
"""
import argparse, html, json, re, sys
from pathlib import Path

CARD_JSON = "site/recruiter-benchmark-card.json"
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
ANCHOR_RE = re.compile(r'id\s*=\s*(?:"audit-90s"|\'audit-90s\'|audit-90s(?![\w-]))')
CARDINAL_RE = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,2})"
    r"\s+audit-90s\s+(?:cards?\b|pages?\b)")
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
            "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
            "twelve": 12}
ANCHOR_PROX = 2400  # live max measured 2026-12-31: anchor->pre 1634, anchor->Footnote 1283


def _pre_lines(text):
    """All visible lines of every <pre> block, unescaped, document order."""
    out = []
    for block in PRE_RE.findall(text):
        visible = html.unescape(re.sub(r"<[^>]+>", "", block))
        out.extend(ln.strip() for ln in visible.splitlines())
    return out


def carriers(root, commands):
    """Sorted relative posix paths of pages carrying every command in a <pre>."""
    found = set()
    for page in sorted((root / "site").rglob("*.html")):
        lines = set(_pre_lines(page.read_text(encoding="utf-8", errors="replace")))
        if all(cmd in lines for cmd in commands):
            found.add(page.relative_to(root).as_posix())
    return found


def check_census(card, found):
    """C1: census == roster + card source, both directions."""
    roster = {f"site/{e.split('#', 1)[0]}" for e in card["audit_90s_pages"]}
    allowed = roster | {card["source"]}
    issues = []
    for page in sorted(found - allowed):
        issues.append(f"C1 carrier not in roster: {page} carries all "
                      f"{len(card['commands'])} commands but audit_90s_pages never names it")
    for page in sorted(roster - found):
        issues.append(f"C1 roster page missing snippet: {page}")
    return issues


def check_landing(card, root):
    """C2: per roster entry, single anchor + snippet/Footnote land after it."""
    commands = card["commands"]
    issues = []
    for entry in card["audit_90s_pages"]:
        page, _, frag = entry.partition("#")
        if frag != "audit-90s":
            issues.append(f"C2 {entry}: fragment is not #audit-90s")
            continue
        path = root / "site" / page
        if not path.is_file():
            issues.append(f"C2 {entry}: page missing")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [m.start() for m in ANCHOR_RE.finditer(text)]
        if not hits:
            issues.append(f"C2 {entry}: no id=\"audit-90s\" anchor")
            continue
        if len(hits) > 1:
            issues.append(f"C2 {entry}: {len(hits)} audit-90s anchors, want 1")
        anchor = hits[0]
        for m in PRE_RE.finditer(text):
            if commands[0] in _pre_lines(m.group(0)):
                if m.start() <= anchor:
                    issues.append(f"C2 {entry}: command block sits BEFORE the anchor")
                elif m.start() - anchor > ANCHOR_PROX:
                    issues.append(f"C2 {entry}: command block {m.start() - anchor} chars "
                                  f"after anchor (> {ANCHOR_PROX})")
                break
        else:
            issues.append(f"C2 {entry}: no <pre> carries command 1")
            continue
        foot = text.find("Footnote:", anchor)
        if foot < 0:
            issues.append(f"C2 {entry}: no Footnote paragraph after the anchor")
        elif foot - anchor > ANCHOR_PROX:
            issues.append(f"C2 {entry}: Footnote {foot - anchor} chars after anchor (> {ANCHOR_PROX})")
    return issues


def check_prose(card_text, card):
    """C3: every cardinality phrase on the card page equals the roster size."""
    want = len(card["audit_90s_pages"])
    hits = CARDINAL_RE.findall(card_text)
    if not hits:
        return [f"C3 vacuous: card page states no 'N audit-90s cards/pages' cardinality"]
    issues = []
    for word in hits:
        got = WORD_NUM.get(word, None) if not word.isdigit() else int(word)
        if got != want:
            issues.append(f"C3 prose '{word} audit-90s' != roster of {want} page(s)")
    return issues


def check_all(root):
    """All laws; raises ValueError on input law (caller maps to rc 2)."""
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f"root not a directory: {root}")
    json_path = root / CARD_JSON
    if not json_path.is_file():
        raise ValueError(f"card JSON missing: {CARD_JSON}")
    card = json.loads(json_path.read_text(encoding="utf-8"))
    if not card.get("commands"):
        raise ValueError("card JSON has no commands")
    source = root / card["source"]
    if not source.is_file():
        raise ValueError(f"card source page missing: {card['source']}")
    found = carriers(root, card["commands"])
    return (check_census(card, found) + check_landing(card, root)
            + check_prose(source.read_text(encoding="utf-8", errors="replace"), card))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    try:
        issues = check_all(args.root)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"INPUT LAW: {exc}")
        return 2
    for issue in issues:
        print("DRIFT", issue)
    print("ROSTER_CENSUS_OK" if not issues else f"ROSTER_CENSUS_DRIFT {len(issues)}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
