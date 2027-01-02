"""A11y tree node pruner (pure stdlib).

Strip invisible or non-interactive DOM/ARIA nodes, keeping a compact
clickable skeleton: interactive nodes are kept, non-interactive
containers are kept only when they have kept descendants, and leaves
that are neither interactive nor text-bearing are dropped. Input
nodes are dicts with a ``role`` (or ``tag``) and optional
``children``; visibility is read from ``visible``/``hidden``/
``aria_hidden``/``display``. Input trees are never mutated. No CLI.

Public API: ``is_visible``, ``is_interactive``, ``prune_tree``,
``prune_forest``, ``count_nodes``.
Report schema ``l3-portfolio/wt4-tree-flt-r54/v1``.
"""
SCHEMA = "l3-portfolio/wt4-tree-flt-r54/v1"

INTERACTIVE_ROLES = frozenset({
    "button", "link", "textbox", "checkbox", "radio", "combobox",
    "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "switch",
    "slider", "spinbutton", "option", "listbox", "searchbox",
    "input", "select", "textarea", "a", "img",  # img: clickable targets
})
_INTERACTIVE_TAGS = frozenset({
    "a", "button", "input", "select", "textarea", "img", "video",
})


def _role(node):
    role = node.get("role", node.get("tag"))
    return role.strip().lower() if isinstance(role, str) else ""


def is_visible(node):
    """False when hidden by flag, aria-hidden, or display:none."""
    if not isinstance(node, dict):
        raise ValueError(f"node must be a dict, got {node!r}")
    if node.get("visible") is False or node.get("hidden") is True:
        return False
    if node.get("aria_hidden") is True or node.get("aria-hidden") is True:
        return False
    display = node.get("display")
    if isinstance(display, str) and display.strip().lower() in ("none", "hidden"):
        return False
    return True


def is_interactive(node):
    """True for interactive roles/tags, or explicit ``interactive`` flag."""
    if node.get("interactive") is True:
        return True
    role = _role(node)
    return role in INTERACTIVE_ROLES or role in _INTERACTIVE_TAGS


def _has_text(node):
    for key in ("name", "label", "text", "value"):
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            return True
    return False


def prune_tree(node, keep_disabled=False):
    """Return a pruned copy of ``node``, or None if it drops out.

    Invisible nodes drop with their whole subtree. Disabled nodes
    drop unless ``keep_disabled``. Interactive nodes are kept;
    non-interactive nodes are kept only with kept children or
    text (statictext/heading/paragraph keep their label).
    """
    if not isinstance(node, dict):
        raise ValueError(f"node must be a dict, got {node!r}")
    if not is_visible(node):
        return None
    if node.get("disabled") is True and not keep_disabled:
        return None
    children = node.get("children") or []
    if not isinstance(children, list):
        raise ValueError(f"children must be a list, got {children!r}")
    kept_children = [pruned for child in children
                      if (pruned := prune_tree(child, keep_disabled)) is not None]
    if is_interactive(node) or kept_children or _has_text(node):
        pruned = {k: v for k, v in node.items() if k != "children"}
        if children:
            pruned["children"] = kept_children
        return pruned
    return None


def prune_forest(nodes, keep_disabled=False):
    """Prune a list of root nodes; dropped roots are omitted."""
    return [pruned for node in nodes
            if (pruned := prune_tree(node, keep_disabled)) is not None]


def count_nodes(node):
    """Count nodes in a tree (None -> 0)."""
    if node is None:
        return 0
    return 1 + sum(count_nodes(child) for child in node.get("children") or [])
