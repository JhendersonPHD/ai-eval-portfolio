#!/usr/bin/env python3
"""Case-study card schema validator (stdlib only).

Verifies every project card in a JSON index (``studies`` / ``entries`` /
``projects`` lists, or a bare list) or Markdown frontmatter carries the
four showcase fields: a non-empty ``title``, a ``metric`` citation, a
``repo`` link, and a ``license``. Field aliases are accepted (see
``_ALIASES``); a metric citation is a non-empty string/list, or a dict
with ``value`` plus ``source``/``url``; a repo link must be an
``http(s)://`` URL. ``--licenses`` restricts license values.

Usage:
    python3 tools/case_study_schema_validator.py FILE.json [FILE.md ...]
        [--json] [--out FILE] [--licenses MIT,Apache-2.0]

Exit 0 all cards valid, 1 any card invalid, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-schema/v1"
_ALIASES = {
    "title": ("title", "headline", "name"),
    "metric": ("metric", "metric_citation", "headline_metric", "metrics", "citation"),
    "repo": ("repo", "repo_url", "repository", "github"),
    "license": ("license", "licence"),
}
_LIST_KEYS = ("studies", "entries", "projects")
_URL = re.compile(r"^https?://\S+$")


def _present(card, field):
    for key in _ALIASES[field]:
        if key in card and card[key] not in (None, "", [], {}):
            return card[key]
    return None


def _metric_ok(value):
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value) and all(isinstance(v, (str, dict)) and v for v in value)
    if isinstance(value, dict):
        return bool(str(value.get("value", "")).strip()) and bool(
            value.get("source") or value.get("url"))
    return False


def validate_card(card, allowed_licenses=None):
    """Return (missing, errors) for one card dict."""
    missing, errors = [], []
    if not isinstance(_present(card, "title"), str) or not str(
            _present(card, "title")).strip():
        missing.append("title")
    metric = _present(card, "metric")
    if metric is None:
        missing.append("metric")
    elif not _metric_ok(metric):
        errors.append("metric: needs a value and a source/url")
    repo = _present(card, "repo")
    if repo is None:
        missing.append("repo")
    elif not isinstance(repo, str) or not _URL.match(repo.strip()):
        errors.append(f"repo: not an http(s) URL: {repo!r}")
    license_ = _present(card, "license")
    if license_ is None:
        missing.append("license")
    elif not isinstance(license_, str) or not license_.strip():
        errors.append("license: not a non-empty string")
    elif allowed_licenses and license_.strip() not in allowed_licenses:
        errors.append(f"license: {license_.strip()!r} not in allowed set")
    return missing, errors


def _card_id(card, fallback):
    for key in ("slug", "id", "name"):
        value = card.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return fallback


def extract_json_cards(data):
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), [])
    else:
        return []
    return [(_card_id(c, f"card-{i}"), c) for i, c in enumerate(items)
            if isinstance(c, dict)]


def extract_frontmatter(text):
    """Parse a leading ``---`` block into a flat str->str dict, or {}."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}
    fields = {}
    for line in lines[1:end]:
        match = re.match(r"([A-Za-z_][\w-]*)\s*:\s*(.+)$", line)
        if match:
            fields[match.group(1).lower()] = match.group(2).strip().strip("'\"")
    return fields


def collect(paths):
    """Return ([(id, card)], error) across JSON/Markdown inputs."""
    cards, seen = [], set()
    for path in paths:
        if not path.is_file():
            return [], f"missing file: {path}"
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return [], f"unreadable file: {path}: {exc}"
        if path.suffix.lower() == ".md":
            found = [(path.stem, extract_frontmatter(text))]
        else:
            try:
                found = extract_json_cards(json.loads(text))
            except json.JSONDecodeError as exc:
                return [], f"invalid JSON: {path}: {exc}"
        for cid, card in found:
            if cid in seen:
                return [], f"duplicate card id: {cid}"
            seen.add(cid)
            cards.append((cid, card))
    return cards, None


def build_report(cards, allowed_licenses=None):
    rows = []
    for cid, card in sorted(cards, key=lambda pair: pair[0]):
        missing, errors = validate_card(card, allowed_licenses)
        rows.append({"id": cid, "ok": not missing and not errors,
                     "missing": missing, "errors": errors})
    return {"schema": SCHEMA, "card_count": len(rows),
            "valid": sum(r["ok"] for r in rows),
            "invalid": sum(not r["ok"] for r in rows), "cards": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="JSON indexes or Markdown files")
    ap.add_argument("--json", action="store_true", help="print the JSON report")
    ap.add_argument("--out", type=Path, default=None, help="write the JSON report here")
    ap.add_argument("--licenses", default=None,
                    help="comma-separated allowed license values")
    args = ap.parse_args(argv)
    allowed = ({v.strip() for v in args.licenses.split(",") if v.strip()}
               if args.licenses else None)
    cards, error = collect(args.files)
    if error:
        print(error, file=sys.stderr)
        return 2
    if not cards:
        print("no cards found", file=sys.stderr)
        return 2
    report = build_report(cards, allowed)
    payload = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    if args.json or args.out:
        sys.stdout.write(payload)
    else:
        for row in report["cards"]:
            detail = "; ".join([f"missing {m}" for m in row["missing"]] + row["errors"])
            print(f"{'OK  ' if row['ok'] else 'FAIL'} {row['id']}" +
                  (f" — {detail}" if detail else ""))
        print(f"{report['valid']}/{report['card_count']} cards valid")
    return 0 if report["invalid"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
