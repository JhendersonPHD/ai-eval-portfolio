"""Repo metric pill badges: test counts, licenses, update dates (pure Python).

Turns raw repo metadata into clean, accessible badge records
(``{key, label, value, aria_label, tone}``) in a fixed order, and renders
them as an accessible ``<ul>`` of pills. Test counts distinguish all-pass
from partial; licenses normalize common spellings; update dates become
deterministic relative labels (``today`` is injectable for tests).
Strict L3 air-gap on repo names.
"""
import html
import re
from datetime import date, datetime

SCHEMA = "l3-portfolio/repo-stat-badges/v1"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LICENSES = {
    "mit": ("mit", "MIT"), "apache-2.0": ("apache-2.0", "Apache-2.0"),
    "apache 2.0": ("apache-2.0", "Apache-2.0"), "apache2": ("apache-2.0", "Apache-2.0"),
    "bsd-3-clause": ("bsd-3-clause", "BSD-3-Clause"), "bsd3": ("bsd-3-clause", "BSD-3-Clause"),
    "bsd-2-clause": ("bsd-2-clause", "BSD-2-Clause"), "bsd2": ("bsd-2-clause", "BSD-2-Clause"),
    "gpl-3.0": ("gpl-3.0", "GPL-3.0"), "gplv3": ("gpl-3.0", "GPL-3.0"),
    "gpl-2.0": ("gpl-2.0", "GPL-2.0"), "gplv2": ("gpl-2.0", "GPL-2.0"),
    "isc": ("isc", "ISC"), "unlicense": ("unlicense", "Unlicense"),
    "proprietary": ("proprietary", "Proprietary"),
    "no license": ("no-license", "No License"), "none": ("no-license", "No License"),
}


class BadgeError(ValueError):
    pass


def _count(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BadgeError(f"{field} must be a non-negative integer")
    return value


def normalize_license(value):
    """Return ``{key, label}`` for a license string (known aliases canonicalized)."""
    if not isinstance(value, str) or not value.strip():
        raise BadgeError("license must be a non-empty string")
    cleaned = value.strip()
    if cleaned.lower() in _LICENSES:
        key, label = _LICENSES[cleaned.lower()]
        return {"key": key, "label": label}
    key = re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")
    if not key:
        raise BadgeError(f"license has no slug: {value!r}")
    return {"key": key, "label": cleaned}


def format_test_count(passed, total=None):
    """``"142 tests passing"`` / ``"141/142 tests passing"`` / ``"0 tests"``."""
    _count(passed, "passed")
    if total is None:
        if passed == 0:
            return "0 tests"
        return f"{passed:,} tests passing"
    _count(total, "total")
    if passed > total:
        raise BadgeError("passed must not exceed total")
    if total == 0:
        return "0 tests"
    if passed == total:
        return f"{total:,} tests passing"
    return f"{passed:,}/{total:,} tests passing"


def _parse_date(value, field="updated"):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _DATE_RE.match(value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            raise BadgeError(f"{field} must be a real date: {value!r}")
    raise BadgeError(f"{field} must be a date or YYYY-MM-DD string")


def format_updated(updated, *, today=None):
    """Relative update label relative to ``today`` (default: real today)."""
    updated_date = _parse_date(updated)
    today_date = _parse_date(today, "today") if today is not None else date.today()
    days = (today_date - updated_date).days
    if days < 0:
        raise BadgeError("updated date is in the future")
    if days == 0:
        return "updated today"
    if days == 1:
        return "updated yesterday"
    if days < 30:
        return f"updated {days} days ago"
    if days < 365:
        return f"updated {days // 30} months ago"
    return f"updated {days // 365} years ago"


def _badge(key, label, value, aria_label, tone):
    return {"key": key, "label": label, "value": value,
            "aria_label": aria_label, "tone": tone}


def build_repo_badges(repo, *, today=None):
    """Build badge records for a repo dict, in tests/license/updated order.

    Reads ``tests_passed``/``tests_total`` (aliases ``passed``/``total``),
    ``license``, and ``updated`` (aliases ``updated_at``/``last_updated``).
    Repo ``name``/``id`` is required and air-gap checked.
    """
    if not isinstance(repo, dict):
        raise BadgeError("repo must be an object")
    name = next((repo.get(f) for f in ("name", "id") if isinstance(repo.get(f), str)), None)
    if not name or not name.strip():
        raise BadgeError("repo name/id must be a non-empty string")
    if re.search(r"\bL2\b|GlassThorn", name, re.I):
        raise BadgeError("name breaks the strict L3 air-gap")
    badges = []
    passed = repo.get("tests_passed", repo.get("passed"))
    total = repo.get("tests_total", repo.get("total"))
    if passed is not None or total is not None:
        if passed is None:
            raise BadgeError("tests_total requires tests_passed")
        value = format_test_count(passed, total)
        tone = "ok" if total is None or passed == total else ("warn" if passed > 0 else "bad")
        badges.append(_badge("tests", "tests", value,
                             f"{name.strip()}: {value}", tone))
    if repo.get("license") is not None:
        license_info = normalize_license(repo["license"])
        badges.append(_badge("license", "license", license_info["label"],
                             f"{name.strip()} license: {license_info['label']}", "info"))
    updated = next((repo.get(f) for f in ("updated", "updated_at", "last_updated")
                    if repo.get(f) is not None), None)
    if updated is not None:
        value = format_updated(updated, today=today)
        age_days = ((_parse_date(today, "today") if today is not None else date.today())
                    - _parse_date(updated)).days
        badges.append(_badge("updated", "updated", value,
                             f"{name.strip()} {value}", "info" if age_days <= 30 else "muted"))
    return badges


def render_badges(badges):
    """Render badge records as an accessible ``<ul>`` of pills."""
    if not isinstance(badges, (list, tuple)):
        raise BadgeError("badges must be a list")
    items = []
    for badge in badges:
        if not isinstance(badge, dict) or not all(
                isinstance(badge.get(f), str) for f in ("label", "value", "aria_label", "tone")):
            raise BadgeError("each badge needs string label/value/aria_label/tone")
        items.append(
            f'  <li><span class="badge badge-{html.escape(badge["tone"], quote=True)}" '
            f'aria-label="{html.escape(badge["aria_label"], quote=True)}">'
            f'{html.escape(badge["label"])}: {html.escape(badge["value"])}</span></li>')
    if not items:
        return ""
    return '<ul class="repo-badges">\n' + "\n".join(items) + "\n</ul>\n"
