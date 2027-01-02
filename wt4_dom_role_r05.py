"""ARIA role matcher (pure stdlib).

Rank accessibility-tree candidates by role match and normalized
label token overlap against a target (role, label). Roles are
normalized through an alias map (``input``/``text-input`` ->
``textbox``, ``a`` -> ``link``, ...); labels are tokenized into
lowercase alphanumeric tokens and compared with Jaccard overlap.
Score is ``role_weight * role_match + label_weight * overlap``
with weights defaulting to 0.6 / 0.4 (must sum to 1.0). Ties keep
input order. No CLI.

Public API: ``normalize_role``, ``tokenize``, ``label_overlap``,
``score_candidate``, ``rank_candidates``.
Report schema ``l3-portfolio/wt4-dom-role-r05/v1``.
"""
import re

SCHEMA = "l3-portfolio/wt4-dom-role-r05/v1"
DEFAULT_ROLE_WEIGHT = 0.6
DEFAULT_LABEL_WEIGHT = 0.4
ROLE_ALIASES = {
    "a": "link", "anchor": "link", "hyperlink": "link",
    "input": "textbox", "text-input": "textbox", "text input": "textbox",
    "text_field": "textbox", "textinput": "textbox",
    "button": "button", "btn": "button",
    "checkbox": "checkbox", "check-box": "checkbox",
    "radio": "radio", "radio-button": "radio", "radiobutton": "radio",
    "select": "combobox", "dropdown": "combobox", "select-one": "combobox",
    "menuitem": "menuitem", "menu-item": "menuitem",
    "tab": "tab", "dialog": "dialog", "alertdialog": "alertdialog",
    "img": "img", "image": "img", "picture": "img",
    "heading": "heading", "h1": "heading", "h2": "heading",
    "h3": "heading", "h4": "heading", "h5": "heading", "h6": "heading",
    "navigation": "navigation", "nav": "navigation",
    "main": "main", "banner": "banner", "contentinfo": "contentinfo",
    "footer": "contentinfo", "form": "form", "search": "search",
    "tablist": "tablist", "tabpanel": "tabpanel", "menu": "menu",
    "listbox": "listbox", "option": "option", "switch": "switch",
    "slider": "slider", "progressbar": "progressbar",
    "spinbutton": "spinbutton", "textbox": "textbox", "link": "link",
    "generic": "generic", "statictext": "statictext",
    "text": "statictext", "paragraph": "paragraph",
}


def normalize_role(role):
    """Canonical ARIA role; unknown roles returned lowercased/stripped."""
    if not isinstance(role, str) or not role.strip():
        raise ValueError(f"role must be a non-empty string, got {role!r}")
    key = role.strip().lower()
    return ROLE_ALIASES.get(key, key)


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(label):
    """Lowercase alphanumeric tokens of a label (empty -> empty set)."""
    if label is None:
        return set()
    if not isinstance(label, str):
        raise ValueError(f"label must be a string, got {label!r}")
    return set(_TOKEN_RE.findall(label.lower()))


def label_overlap(a, b):
    """Jaccard overlap of label tokens; 1.0 when both empty, else 0.0."""
    ta, tb = tokenize(a), tokenize(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _candidate_fields(candidate):
    if not isinstance(candidate, dict):
        raise ValueError(f"candidate must be a dict, got {candidate!r}")
    if "role" not in candidate:
        raise ValueError(f"candidate needs 'role': {candidate!r}")
    label = candidate.get("name", candidate.get("label",
                                                candidate.get("text", "")))
    if label is None:
        label = ""
    return candidate["role"], label


def _weights(role_weight, label_weight):
    for name, w in (("role_weight", role_weight), ("label_weight", label_weight)):
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 <= w <= 1:
            raise ValueError(f"{name} must be in [0, 1], got {w!r}")
    if abs(role_weight + label_weight - 1.0) > 1e-9:
        raise ValueError("role_weight + label_weight must equal 1.0")
    return float(role_weight), float(label_weight)


def score_candidate(target_role, target_label, candidate,
                    role_weight=DEFAULT_ROLE_WEIGHT,
                    label_weight=DEFAULT_LABEL_WEIGHT):
    """Score one candidate against a target role/label."""
    role_weight, label_weight = _weights(role_weight, label_weight)
    role, label = _candidate_fields(candidate)
    role_match = normalize_role(role) == normalize_role(target_role)
    overlap = label_overlap(target_label, label)
    return {
        "role": normalize_role(role),
        "label": label,
        "role_match": role_match,
        "label_overlap": overlap,
        "score": role_weight * role_match + label_weight * overlap,
    }


def rank_candidates(target_role, target_label, candidates,
                    role_weight=DEFAULT_ROLE_WEIGHT,
                    label_weight=DEFAULT_LABEL_WEIGHT, top_k=None):
    """Rank candidates best-first; return scored dicts with ``index``.

    ``top_k`` (positive int) truncates the ranked list.
    """
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int)
                              or top_k <= 0):
        raise ValueError(f"top_k must be a positive int or None, got {top_k!r}")
    scored = []
    for index, candidate in enumerate(candidates):
        entry = score_candidate(target_role, target_label, candidate,
                                role_weight, label_weight)
        entry["index"] = index
        scored.append(entry)
    scored.sort(key=lambda e: -e["score"])  # stable: ties keep input order
    return scored[:top_k] if top_k is not None else scored
