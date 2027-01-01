"""Study status badge normalizer (pure Python, stdlib only).

Maps case-study metadata flags into a small, ordered set of concise,
accessible category pill labels for showcase cards. No I/O, no
network, no ``tools/*_cli.py`` wrapper.

Canonical badges (priority order, status first):
``published``/``draft``/``in-progress``/``preview``/``archived``/
``deprecated`` (from ``status``), then ``verified``,
``reproducible``, ``open-source``, ``live-demo``, ``video``,
``experimental``, ``flagship`` (from boolean-ish flags), then any
explicit ``badges``/``tags``/``categories`` tokens, humanized.

Each badge is ``{key, label, tone, aria_label}``: ``label`` is the
short pill text (<= 24 chars), ``tone`` is a CSS-ready category
(``ok``/``warn``/``info``/``muted``/``accent``), and ``aria_label``
is the full screen-reader phrasing (status badges get
``"Status: Published"``; others repeat the label). Output order is
fixed by priority, never by input order, and duplicates collapse.
"""
import html
import re

SCHEMA = "l3-portfolio/badge-label/v1"

_STATUS_ALIASES = {
    "published": "published", "publish": "published", "live": "published",
    "released": "published", "complete": "published", "done": "published",
    "draft": "draft", "wip": "draft", "unpublished": "draft",
    "in-progress": "in-progress", "in_progress": "in-progress",
    "inprogress": "in-progress", "ongoing": "in-progress",
    "work-in-progress": "in-progress", "active": "in-progress",
    "preview": "preview", "beta": "preview", "pre-release": "preview",
    "pre_release": "preview", "prerelease": "preview",
    "archived": "archived", "archive": "archived", "retired": "archived",
    "deprecated": "deprecated", "deprecate": "deprecated",
}

_STATUS_BADGES = {
    "published": ("Published", "ok"),
    "draft": ("Draft", "warn"),
    "in-progress": ("In progress", "info"),
    "preview": ("Preview", "info"),
    "archived": ("Archived", "muted"),
    "deprecated": ("Deprecated", "muted"),
}

# (canonical key, label, tone, alias keys in metadata dicts)
_FLAG_BADGES = [
    ("verified", "Verified", "ok",
     ("verified", "is_verified", "verified_results")),
    ("reproducible", "Reproducible", "ok",
     ("reproducible", "repro", "is_reproducible")),
    ("open-source", "Open source", "info",
     ("open_source", "opensource", "is_open_source", "open-source")),
    ("live-demo", "Live demo", "info",
     ("has_demo", "demo", "live_demo", "has_live_demo", "live-demo")),
    ("video", "Video walkthrough", "info",
     ("has_video", "video", "walkthrough", "has_walkthrough")),
    ("experimental", "Experimental", "warn",
     ("experimental", "is_experimental")),
    ("flagship", "Flagship", "accent",
     ("flagship", "is_flagship")),
]

_TOKEN_BADGES = {
    "verified": ("verified", "Verified", "ok"),
    "reproducible": ("reproducible", "Reproducible", "ok"),
    "open-source": ("open-source", "Open source", "info"),
    "open_source": ("open-source", "Open source", "info"),
    "live-demo": ("live-demo", "Live demo", "info"),
    "demo": ("live-demo", "Live demo", "info"),
    "video": ("video", "Video walkthrough", "info"),
    "walkthrough": ("video", "Video walkthrough", "info"),
    "experimental": ("experimental", "Experimental", "warn"),
    "flagship": ("flagship", "Flagship", "accent"),
    "published": ("published", "Published", "ok"),
    "draft": ("draft", "Draft", "warn"),
    "in-progress": ("in-progress", "In progress", "info"),
    "in_progress": ("in-progress", "In progress", "info"),
    "preview": ("preview", "Preview", "info"),
    "archived": ("archived", "Archived", "muted"),
    "deprecated": ("deprecated", "Deprecated", "muted"),
}

_STATUS_KEYS = ("status", "state", "publication_status", "study_status")
_EXPLICIT_KEYS = ("badges", "tags", "categories", "labels")
_TRUTHY = {"true", "yes", "y", "1", "on"}
_FALSY = {"false", "no", "n", "0", "off", ""}
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._~-]*$")


def _badge(key, label, tone, aria_label=None):
    return {"key": key, "label": label, "tone": tone,
            "aria_label": aria_label or label}


def _is_truthy(value):
    """Boolean-ish flag check: bool/int, or yes/no string; else False."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in _TRUTHY
    return False


def normalize_status(value):
    """Normalize a raw status to a canonical key, or raise ValueError."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"status must be a non-empty string: {value!r}")
    key = _STATUS_ALIASES.get(value.strip().lower())
    if key is None:
        raise ValueError(f"unknown study status: {value!r}")
    return key


def _humanize_token(token):
    """Humanize an unknown badge token; return None if not slug-like."""
    if not isinstance(token, str) or not _SLUG_RE.match(token.strip()):
        return None
    words = [w for w in re.split(r"[-_]+", token.strip()) if w]
    if not words:
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


def normalize_badge(token):
    """Normalize one raw badge token to a badge dict, or None if empty."""
    if not isinstance(token, str) or not token.strip():
        return None
    known = _TOKEN_BADGES.get(token.strip().lower())
    if known is not None:
        key, label, tone = known
        aria = f"Status: {label}" if key in _STATUS_BADGES else label
        return _badge(key, label, tone, aria)
    label = _humanize_token(token)
    if label is None or len(label) > 24:
        return None
    return _badge(re.sub(r"[^a-z0-9]+", "-", token.strip().lower()).strip("-"),
                  label, "info")


def normalize_badges(metadata, *, max_badges=None):
    """Normalize metadata (dict) or a list of raw tokens to badges.

    Dict form reads ``status`` (aliases above) plus boolean-ish flags
    and explicit ``badges``/``tags``/``categories`` lists. A missing
    status yields no status badge (never invented). ``max_badges``
    truncates after priority ordering, keeping the status badge.
    """
    if max_badges is not None and (not isinstance(max_badges, int)
                                   or isinstance(max_badges, bool)
                                   or max_badges < 1):
        raise ValueError(f"max_badges must be a positive int: {max_badges!r}")
    if isinstance(metadata, (list, tuple)):
        candidates = [normalize_badge(t) for t in metadata]
    elif isinstance(metadata, dict):
        candidates = []
        for key in _STATUS_KEYS:
            if metadata.get(key) is not None:
                status = normalize_status(metadata[key])
                label, tone = _STATUS_BADGES[status]
                candidates.append(_badge(status, label, tone,
                                         f"Status: {label}"))
                break
        for key, label, tone, aliases in _FLAG_BADGES:
            if any(_is_truthy(metadata.get(a)) for a in aliases):
                candidates.append(_badge(key, label, tone))
        for key in _EXPLICIT_KEYS:
            value = metadata.get(key)
            if isinstance(value, str):
                value = [value]
            if isinstance(value, (list, tuple)):
                candidates.extend(normalize_badge(t) for t in value)
    else:
        raise ValueError(f"metadata must be a dict or list: {metadata!r}")

    seen, badges = set(), []
    for badge in candidates:
        if badge and badge["key"] not in seen:
            seen.add(badge["key"])
            badges.append(badge)
    return badges[:max_badges] if max_badges is not None else badges


def render_badges(badges):
    """Render badges as an accessible ``<ul>`` of pill ``<span>``s.

    Status badges get ``aria-label="Status: ..."``; others rely on
    their visible text. Empty input renders an empty string.
    """
    if not badges:
        return ""
    items = []
    for badge in badges:
        if not isinstance(badge, dict) or not badge.get("label"):
            raise ValueError(f"badge needs a label: {badge!r}")
        aria = badge.get("aria_label") or badge["label"]
        aria_attr = (f' aria-label="{html.escape(str(aria), quote=True)}"'
                     if aria != badge["label"] else "")
        items.append(
            f'<li><span class="badge badge--{html.escape(str(badge.get("tone", "info")))}"'
            f'{aria_attr}>{html.escape(str(badge["label"]))}</span></li>')
    return '<ul class="study-badges">' + "".join(items) + "</ul>"
