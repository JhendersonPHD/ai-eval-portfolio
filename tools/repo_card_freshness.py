#!/usr/bin/env python3
"""Repo card freshness check: flag stale benchmark timestamps on showcase cards.

Pure Python, stdlib only. Accepts a JSON list, or an object with
``entries`` / ``cards`` / ``repos`` / ``projects`` / ``items``. Each card
is identified by ``slug`` > ``url`` > ``path`` > ``id`` (extension
stripped, lowercased). The benchmark timestamp is resolved from, in
order: ``benchmark_date``, ``last_run``, ``last_run_at``, ``measured_at``,
``run_at``, ``updated_at``, ``timestamp``, ``date``, ``lastmod``.
Values may be ISO-8601 dates or datetimes (``Z`` accepted, offsets
normalized to UTC); unparseable values are ``invalid``.

Age vs ``--now`` (default: today, UTC) is bucketed against rolling
thresholds, defaulting to the house freshness-badge tiers
(30/90 days, see tools/freshness_badge_svg.py) plus an archived tier:
``fresh`` <= ``--fresh-days``, ``stale`` <= ``--stale-days``,
``old`` <= ``--old-days``, ``archived`` beyond, ``future`` when the
timestamp is after ``--now``, ``missing`` when no timestamp field is
present. A card may override any tier with its own integer
``fresh_days`` / ``stale_days`` / ``old_days`` fields.

Emits schema ``l3-portfolio/repo-card-freshness/v1`` with per-card rows
(slug, timestamp, age_days, status, issue) and counts by status.
``--json`` prints the report (default output is also JSON); ``--out``
writes it. Exit 0 when every card is fresh, 1 when any card is not
fresh, 2 on bad input.
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/repo-card-freshness/v1"
_LIST_KEYS = ("entries", "cards", "repos", "projects", "items")
_TS_KEYS = ("benchmark_date", "last_run", "last_run_at", "measured_at",
            "run_at", "updated_at", "timestamp", "date", "lastmod")
_EXTENSIONS = (".html", ".htm", ".md", ".json")
_STATUSES = ("fresh", "stale", "old", "archived", "future", "missing", "invalid")


def _strip_extension(name):
    lowered = name.lower()
    for ext in _EXTENSIONS:
        if lowered.endswith(ext):
            return name[: -len(ext)]
    return name


def resolve_slug(entry):
    """Resolve a card's canonical slug, or None when no locator exists."""
    for key in ("slug", "url", "path", "id"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            value = value.strip()
            if key == "url":
                value = urlparse(value).path.rstrip("/")
                value = value.rsplit("/", 1)[-1] if value else ""
            if value:
                return _strip_extension(value).lower()
    return None


def parse_timestamp(value):
    """Parse an ISO-8601 date/datetime to an aware UTC datetime, or None."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def resolve_timestamp(entry):
    """Return (raw_value, parsed_datetime_or_None, field_name_or_None)."""
    for key in _TS_KEYS:
        if key in entry and entry[key] not in (None, ""):
            return entry[key], parse_timestamp(entry[key]), key
    return None, None, None


def _threshold(entry, key, default):
    override = entry.get(key)
    return override if isinstance(override, int) and not isinstance(override, bool) and override >= 0 else default


def classify(age_days, fresh_days=30, stale_days=90, old_days=180):
    """Map age in days (may be negative) to a freshness status."""
    if age_days < 0:
        return "future"
    if age_days <= fresh_days:
        return "fresh"
    if age_days <= stale_days:
        return "stale"
    if age_days <= old_days:
        return "old"
    return "archived"


def check_card(entry, now, fresh_days=30, stale_days=90, old_days=180):
    """Build the report row for one card against ``now`` (aware UTC)."""
    slug = resolve_slug(entry)
    raw, parsed, field = resolve_timestamp(entry)
    row = {"slug": slug, "timestamp": raw, "timestamp_field": field,
           "age_days": None, "status": "missing", "issue": None}
    if field is None:
        row["issue"] = "missing benchmark timestamp"
    elif parsed is None:
        row["status"] = "invalid"
        row["issue"] = f"unparseable timestamp {raw!r}"
    else:
        age = (now.date() - parsed.date()).days
        row["age_days"] = age
        row["status"] = classify(
            age,
            _threshold(entry, "fresh_days", fresh_days),
            _threshold(entry, "stale_days", stale_days),
            _threshold(entry, "old_days", old_days),
        )
        if row["status"] != "fresh":
            row["issue"] = f"{row['status']}: {age} days old"
    return row


def extract_entries(data):
    """Return (entries, error). Accepts a list or a wrapper object."""
    if isinstance(data, list):
        if not data or not all(isinstance(item, dict) for item in data):
            return None, "expected a non-empty list of objects"
        return data, None
    if isinstance(data, dict):
        for key in _LIST_KEYS:
            if key in data:
                if not isinstance(data[key], list) or not data[key] \
                        or not all(isinstance(item, dict) for item in data[key]):
                    return None, f"{key} must be a non-empty list of objects"
                return data[key], None
    return None, "expected a list or an object with entries/cards/repos/projects/items"


def build_report(entries, now, fresh_days=30, stale_days=90, old_days=180):
    rows = [check_card(entry, now, fresh_days, stale_days, old_days)
            for entry in entries]
    counts = {status: 0 for status in _STATUSES}
    for row in rows:
        counts[row["status"]] += 1
    return {
        "schema": SCHEMA,
        "checked_at": now.date().isoformat(),
        "thresholds": {"fresh_days": fresh_days, "stale_days": stale_days,
                       "old_days": old_days},
        "card_count": len(rows),
        "counts": counts,
        "cards": rows,
        "issues": [f"{row['slug'] or '?'}: {row['issue']}" for row in rows if row["issue"]],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON file of repo/showcase cards")
    ap.add_argument("--now", default=None,
                    help="reference date/datetime (ISO-8601, UTC); default today UTC")
    ap.add_argument("--fresh-days", type=int, default=30)
    ap.add_argument("--stale-days", type=int, default=90)
    ap.add_argument("--old-days", type=int, default=180)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)

    if not 0 <= args.fresh_days < args.stale_days < args.old_days:
        print("repo_card_freshness: require 0 <= --fresh-days < --stale-days < --old-days",
              file=sys.stderr)
        return 2
    now = parse_timestamp(args.now) if args.now else datetime.now(timezone.utc)
    if now is None:
        print(f"repo_card_freshness: unparseable --now {args.now!r}", file=sys.stderr)
        return 2
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"repo_card_freshness: {exc}", file=sys.stderr)
        return 2
    entries, error = extract_entries(data)
    if error:
        print(f"repo_card_freshness: {error}", file=sys.stderr)
        return 2

    report = build_report(entries, now, args.fresh_days, args.stale_days, args.old_days)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if report["counts"]["fresh"] == report["card_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
