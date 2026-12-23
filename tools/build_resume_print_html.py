#!/usr/bin/env python3
"""build_resume_print_html.py - synthetic profile JSON -> printable single-file HTML CV.

Pure stdlib: argparse / html / json / os / re / sys. ZERO deps, NO wall
clock - the same profile renders byte-identical HTML every time. The
product is a PRINT artefact: one self-contained file with @page A4
margins, semantic headings, and zero external CDN references, safe to
open offline and print straight from the browser.

FOURTEEN laws:
 1  SCHEMA     top-level schema must be "l3-portfolio/resume-print-html/v1"
               else rc 2 (fail-closed). Unparseable JSON / unreadable
               file also rc 2.
 2  NAME       profile.name non-empty string <= 120 chars; optional
               headline string <= 160 chars.
 3  CONTACTS   optional dict; keys email/phone/location/url ONLY
               (bad_contact_key); values non-empty strings; email
               conservative form (bad_email); url http(s) scheme
               (bad_url). Advisory: empty contacts -> warning
               no_contacts, NEVER moves rc.
 4  EXPERIENCE required list, 1..20 entries; each dict with role+org
               non-empty <= 160 chars, optional start/end dates
               "YYYY" or "YYYY-MM" (bad_date / bad_month), start <= end
               (bad_range), optional bullets list 0..12, each non-empty
               <= 300 chars. An entry with ANY code is EXCLUDED from
               the HTML and recorded emitted=false (the drop is
               visible, never silent).
 5  EDUCATION  optional list 0..10; school+credential non-empty <= 160;
               same date laws as experience; excluded-entry rule as 4.
 6  SKILLS     optional list 0..20 groups; group name non-empty <= 160;
               items list 1..24, each non-empty <= 80 chars; excluded
               group rule as 4.
 7  SUMMARY    optional string <= 1200 chars (empty string allowed and
               omits the section).
 8  ESCAPE     every profile string passes html.escape(s, quote=True) -
               amp-first, attribute-safe.
 9  SKELETON   <!DOCTYPE html>, <html lang="en">, meta charset,
               <title>{name} - CV</title>, semantic main/header/section/
               h1/h2/h3/article/time, ONE inline <style>.
10  PRINT_CSS  @page { size: A4; margin: 18mm 16mm; } plus @media print
               rules (break-inside: avoid on articles, break-after:
               avoid on h2); system font stack only.
11  ZERO_CDN   zero <script>, <link>, <img>, @import, url( - the file
               renders identically offline.
12  ORDER      sections emit in fixed order Summary, Experience,
               Education, Skills; a section with no emitted content is
               OMITTED; contacts emit in fixed key order.
13  RC         0 clean / 1 violations / 2 bad schema or unreadable.
14  OUT        --out FILE writes byte-identical bytes to stdout
               (parents created).

CLI:
  build_resume_print_html.py PROFILE.json [--out FILE]
  build_resume_print_html.py - < PROFILE.json --format json
  --format html|json (default html; json emits the payload envelope
  {schema, counts, findings, warnings, entries, html}).
"""
import argparse
import html
import json
import os
import re
import sys

SPEC_SCHEMA = "l3-portfolio/resume-print-html/v1"
PAYLOAD_SCHEMA = "l3-portfolio/resume-print-html/payload/v1"

DATE_RE = re.compile(r"^\d{4}(-\d{2})?$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
URL_RE = re.compile(r"^https?://\S+$")

MAX_NAME = 120
MAX_HEADLINE = 160
MAX_SUMMARY = 1200
MAX_TEXT = 160
MAX_EXP = 20
MAX_EDU = 10
MAX_SKILL_GROUPS = 20
MAX_BULLETS = 12
MAX_BULLET_LEN = 300
MAX_SKILL_ITEMS = 24
MAX_SKILL_ITEM_LEN = 80

CONTACT_KEYS = ("email", "phone", "location", "url")

PRINT_CSS = """\
:root { color-scheme: light; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: ui-serif, Georgia, "Times New Roman", Times, serif;
  font-size: 10.5pt;
  line-height: 1.45;
  color: #1a1a1a;
  background: #ffffff;
}
.cv { max-width: 180mm; margin: 0 auto; padding: 12mm 4mm; }
header { border-bottom: 2px solid #1a1a1a; padding-bottom: 4mm; margin-bottom: 5mm; }
h1 { font-size: 22pt; margin: 0 0 1mm; letter-spacing: 0.2px; }
.headline { font-size: 11.5pt; color: #444444; margin: 0 0 2mm; font-style: italic; }
.contacts {
  list-style: none; display: flex; flex-wrap: wrap; gap: 2mm 6mm;
  margin: 0; padding: 0; font-size: 9.5pt;
}
.contacts a { color: #1a1a1a; }
h2 {
  font-size: 12.5pt; text-transform: uppercase; letter-spacing: 1.2px;
  border-bottom: 1px solid #999999; padding-bottom: 1mm; margin: 6mm 0 3mm;
}
h3 { font-size: 11pt; margin: 0 0 0.5mm; }
.meta { color: #555555; font-size: 9.5pt; margin: 0 0 1.5mm; }
.bullets { margin: 0 0 4mm; padding-left: 5mm; }
.bullets li { margin-bottom: 1mm; }
.skill-group { margin-bottom: 3mm; }
.skill-group h3 { margin-bottom: 1.5mm; }
.skills {
  list-style: none; display: flex; flex-wrap: wrap; gap: 1.5mm 3mm;
  margin: 0; padding: 0;
}
.skills li {
  border: 1px solid #bbbbbb; border-radius: 2mm; padding: 0.5mm 2mm;
  font-size: 9.5pt;
}
section { margin-bottom: 2mm; }
@page { size: A4; margin: 18mm 16mm; }
@media print {
  body { font-size: 10pt; }
  .cv { max-width: none; padding: 0; }
  article, .skill-group { break-inside: avoid; page-break-inside: avoid; }
  h2 { break-after: avoid; page-break-after: avoid; }
  p, li { widows: 2; orphans: 2; }
  a { color: inherit; text-decoration: none; }
}
"""


def _text_ok(value, limit):
    return isinstance(value, str) and value.strip() != "" and len(value) <= limit


def _dates_ok(entry, codes):
    for key in ("start", "end"):
        if key in entry:
            val = entry[key]
            if not isinstance(val, str) or not DATE_RE.match(val):
                codes.append("bad_date")
            elif len(val) == 7 and not MONTH_RE.match(val):
                codes.append("bad_month")
    start, end = entry.get("start"), entry.get("end")
    if (isinstance(start, str) and isinstance(end, str)
            and DATE_RE.match(start) and DATE_RE.match(end)
            and start > end):
        codes.append("bad_range")


def _validate_list_entries(items, text_fields, section, max_count, count_code,
                           with_bullets=False):
    """Validate a list-of-entries section. Returns (violation_or_None, entries).

    text_fields: tuple of (dict_key, violation_code) pairs; every listed
    field must be a non-empty string <= MAX_TEXT.
    """
    violation = None
    entries = []
    if not isinstance(items, list):
        return "bad_" + section, entries
    if len(items) > max_count:
        violation = count_code
    for index, item in enumerate(items):
        codes = []
        if not isinstance(item, dict):
            codes.append("bad_entry")
        else:
            for key, code in text_fields:
                if not _text_ok(item.get(key), MAX_TEXT):
                    codes.append(code)
            _dates_ok(item, codes)
            if with_bullets:
                bullets = item.get("bullets")
                if bullets is not None:
                    if not isinstance(bullets, list):
                        codes.append("bad_bullets")
                    else:
                        if len(bullets) > MAX_BULLETS:
                            codes.append("bad_bullets_count")
                        for b in bullets:
                            if (not isinstance(b, str) or b.strip() == ""
                                    or len(b) > MAX_BULLET_LEN):
                                codes.append("bad_bullet")
        entries.append({
            "section": section,
            "index": index,
            "emitted": not codes,
            "codes": sorted(set(codes)),
        })
    return violation, entries


def validate_profile(profile):
    """Return (violations, warnings, entries). Fixed deterministic order."""
    violations = []
    warnings = []

    name = profile.get("name")
    if not _text_ok(name, MAX_NAME):
        violations.append("bad_name")
    if "headline" in profile and not _text_ok(profile["headline"], MAX_HEADLINE):
        violations.append("bad_headline")

    contacts = profile.get("contacts", {})
    if not isinstance(contacts, dict):
        violations.append("bad_contacts")
        contacts = {}
    else:
        for key in CONTACT_KEYS:
            if key not in contacts:
                continue
            val = contacts[key]
            if not isinstance(val, str) or val.strip() == "":
                violations.append("bad_contact_value")
            elif key == "email" and not EMAIL_RE.match(val):
                violations.append("bad_email")
            elif key == "url" and not URL_RE.match(val):
                violations.append("bad_url")
        for key in contacts:
            if key not in CONTACT_KEYS:
                violations.append("bad_contact_key")
        if not contacts:
            warnings.append("no_contacts")

    if "summary" in profile:
        summary = profile["summary"]
        if not isinstance(summary, str) or len(summary) > MAX_SUMMARY:
            violations.append("bad_summary")

    exp = profile.get("experience")
    exp_violation, exp_entries = _validate_list_entries(
        exp, (("role", "bad_role"), ("org", "bad_org")), "experience",
        MAX_EXP, "bad_experience_count", with_bullets=True)
    if exp_violation:
        violations.append(exp_violation)
    elif isinstance(exp, list) and not exp:
        violations.append("bad_experience_empty")
    violations.extend(sorted({c for e in exp_entries for c in e["codes"]}))

    if "education" in profile:
        edu = profile["education"]
        edu_violation, edu_entries = _validate_list_entries(
            edu, (("school", "bad_school"),
                  ("credential", "bad_credential")), "education",
            MAX_EDU, "bad_education_count")
        if edu_violation:
            violations.append(edu_violation)
        violations.extend(sorted({c for e in edu_entries for c in e["codes"]}))
    else:
        edu_entries = []

    if "skills" in profile:
        skills = profile["skills"]
        if not isinstance(skills, list):
            violations.append("bad_skills")
            skill_entries = []
        else:
            if len(skills) > MAX_SKILL_GROUPS:
                violations.append("bad_skills_count")
            skill_entries = []
            for index, group in enumerate(skills):
                codes = []
                if not isinstance(group, dict):
                    codes.append("bad_entry")
                else:
                    if not _text_ok(group.get("name"), MAX_TEXT):
                        codes.append("bad_skill_name")
                    items = group.get("items")
                    if not isinstance(items, list) or not items:
                        codes.append("bad_skill_items")
                    else:
                        if len(items) > MAX_SKILL_ITEMS:
                            codes.append("bad_skill_items_count")
                        for item in items:
                            if (not isinstance(item, str) or item.strip() == ""
                                    or len(item) > MAX_SKILL_ITEM_LEN):
                                codes.append("bad_skill_item")
                skill_entries.append({
                    "section": "skills",
                    "index": index,
                    "emitted": not codes,
                    "codes": sorted(set(codes)),
                })
            violations.extend(sorted({c for e in skill_entries
                                      for c in e["codes"]}))
    else:
        skill_entries = []

    return violations, warnings, exp_entries + edu_entries + skill_entries


def _esc(value):
    return html.escape(value if isinstance(value, str) else "", quote=True)


def _render_entry_article(entry, emitted):
    role = _esc(entry.get("role", ""))
    org = _esc(entry.get("org", ""))
    start = entry.get("start")
    end = entry.get("end")
    start_tag = ""
    if isinstance(start, str):
        start_tag = '<time datetime="%s">%s</time>' % (_esc(start), _esc(start))
    if isinstance(end, str):
        end_html = '<time datetime="%s">%s</time>' % (_esc(end), _esc(end))
    else:
        end_html = "present"
    meta = "%s &middot; %s &ndash; %s" % (org, start_tag, end_html)
    lines = ['<article class="entry">', "<h3>%s</h3>" % role,
             '<p class="meta">%s</p>' % meta]
    bullets = entry.get("bullets")
    if isinstance(bullets, list) and bullets:
        lines.append('<ul class="bullets">')
        for bullet in bullets:
            lines.append("<li>%s</li>" % _esc(bullet))
        lines.append("</ul>")
    lines.append("</article>")
    return "\n".join(lines)


def render_html(profile, entries):
    emitted = {(e["section"], e["index"]) for e in entries if e["emitted"]}
    lines = []
    add = lines.append
    add("<!DOCTYPE html>")
    add('<html lang="en">')
    add("<head>")
    add('<meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width, initial-scale=1">')
    add("<title>%s - CV</title>" % _esc(profile.get("name", "")))
    add("<style>")
    add(PRINT_CSS)
    add("</style>")
    add("</head>")
    add("<body>")
    add('<main class="cv">')
    add("<header>")
    add("<h1>%s</h1>" % _esc(profile.get("name", "")))
    headline = profile.get("headline")
    if isinstance(headline, str) and headline.strip():
        add('<p class="headline">%s</p>' % _esc(headline))
    contacts = profile.get("contacts")
    contact_items = []
    if isinstance(contacts, dict):
        for key in CONTACT_KEYS:
            val = contacts.get(key)
            if not isinstance(val, str) or val.strip() == "":
                continue
            if key == "url":
                contact_items.append('<li><a href="%s">%s</a></li>'
                                     % (_esc(val), _esc(val)))
            else:
                contact_items.append("<li>%s</li>" % _esc(val))
    if contact_items:
        add('<ul class="contacts">')
        lines.extend(contact_items)
        add("</ul>")
    add("</header>")

    summary = profile.get("summary")
    if isinstance(summary, str) and summary.strip():
        add('<section id="summary">')
        add("<h2>Summary</h2>")
        add("<p>%s</p>" % _esc(summary))
        add("</section>")

    exp = profile.get("experience")
    exp_articles = []
    if isinstance(exp, list):
        for index, entry in enumerate(exp):
            if ( "experience", index) in emitted and isinstance(entry, dict):
                exp_articles.append(_render_entry_article(entry, emitted))
    if exp_articles:
        add('<section id="experience">')
        add("<h2>Experience</h2>")
        lines.extend(exp_articles)
        add("</section>")

    edu = profile.get("education")
    edu_articles = []
    if isinstance(edu, list):
        for index, entry in enumerate(edu):
            if ("education", index) in emitted and isinstance(entry, dict):
                school = _esc(entry.get("school", ""))
                credential = _esc(entry.get("credential", ""))
                start = entry.get("start")
                end = entry.get("end")
                start_tag = ('<time datetime="%s">%s</time>'
                             % (_esc(start), _esc(start))) \
                    if isinstance(start, str) else ""
                end_tag = ('<time datetime="%s">%s</time>'
                           % (_esc(end), _esc(end))) \
                    if isinstance(end, str) else "present"
                edu_articles.append(
                    '<article class="entry">\n<h3>%s</h3>\n'
                    '<p class="meta">%s &middot; %s &ndash; %s</p>\n'
                    "</article>" % (credential, school, start_tag, end_tag))
    if edu_articles:
        add('<section id="education">')
        add("<h2>Education</h2>")
        lines.extend(edu_articles)
        add("</section>")

    skills = profile.get("skills")
    skill_blocks = []
    if isinstance(skills, list):
        for index, group in enumerate(skills):
            if ("skills", index) in emitted and isinstance(group, dict):
                items = "".join("<li>%s</li>" % _esc(i)
                                for i in group.get("items", []))
                skill_blocks.append(
                    '<article class="skill-group">\n<h3>%s</h3>\n'
                    '<ul class="skills">%s</ul>\n</article>'
                    % (_esc(group.get("name", "")), items))
    if skill_blocks:
        add('<section id="skills">')
        add("<h2>Skills</h2>")
        lines.extend(skill_blocks)
        add("</section>")

    add("</main>")
    add("</body>")
    add("</html>")
    return "\n".join(lines) + "\n"


def render(profile):
    if not isinstance(profile, dict) or profile.get("schema") != SPEC_SCHEMA:
        return {
            "schema": PAYLOAD_SCHEMA,
            "counts": {"entries_total": 0, "entries_emitted": 0,
                       "entries_excluded": 0, "violations": 1, "warnings": 0,
                       "schema_ok": False},
            "findings": ["bad_schema"],
            "warnings": [],
            "entries": [],
            "html": "",
        }
    violations, warnings, entries = validate_profile(profile)
    return {
        "schema": PAYLOAD_SCHEMA,
        "counts": {
            "entries_total": len(entries),
            "entries_emitted": sum(1 for e in entries if e["emitted"]),
            "entries_excluded": sum(1 for e in entries if not e["emitted"]),
            "violations": len(violations),
            "warnings": len(warnings),
            "schema_ok": True,
        },
        "findings": violations,
        "warnings": warnings,
        "entries": entries,
        "html": render_html(profile, entries),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="build_resume_print_html.py",
        description="Synthetic profile JSON -> printable single-file HTML CV.")
    ap.add_argument("profile", help="profile JSON path, or - for stdin")
    ap.add_argument("--format", choices=("html", "json"), default="html",
                    help="output format (default html)")
    ap.add_argument("--out", help="write the rendered bytes to this path")
    args = ap.parse_args(argv)

    if args.profile == "-":
        text = sys.stdin.read()
    else:
        try:
            with open(args.profile, encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            print("rc: profile unreadable: %s" % args.profile,
                  file=sys.stderr)
            return 2
    try:
        profile = json.loads(text)
    except json.JSONDecodeError:
        print("rc: unparseable JSON profile", file=sys.stderr)
        return 2

    payload = render(profile)
    counts = payload["counts"]
    if args.format == "json":
        out = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    else:
        out = payload["html"]
    sys.stdout.write(out)
    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(out)
    print("rc: entries=%d emitted=%d excluded=%d violations=%d warnings=%d"
          % (counts["entries_total"], counts["entries_emitted"],
             counts["entries_excluded"], counts["violations"],
             counts["warnings"]), file=sys.stderr)
    if not counts["schema_ok"]:
        return 2
    return 1 if counts["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
