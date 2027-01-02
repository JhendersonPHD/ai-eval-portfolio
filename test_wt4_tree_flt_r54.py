import copy

from wt4_tree_flt_r54 import (count_nodes, is_interactive, is_visible,
                              prune_forest, prune_tree)


def _tree():
    return {
        "role": "document", "name": "Page",
        "children": [
            {"role": "button", "name": "Submit"},
            {"role": "generic", "children": [
                {"role": "link", "name": "Home"},
                {"role": "generic"},  # empty leaf -> dropped
            ]},
            {"role": "button", "name": "Hidden", "visible": False},
            {"role": "textbox", "name": "Email", "disabled": True},
            {"role": "statictext", "name": "Welcome"},
            {"role": "generic", "aria_hidden": True, "children": [
                {"role": "button", "name": "Ghost"},
            ]},
        ],
    }


def test_visibility_and_interactive():
    assert not is_visible({"role": "button", "visible": False})
    assert not is_visible({"role": "button", "display": "none"})
    assert not is_visible({"role": "button", "aria-hidden": True})
    assert is_visible({"role": "button"})
    assert is_interactive({"role": "button"}) and is_interactive({"tag": "a"})
    assert not is_interactive({"role": "generic"})


def test_prune_keeps_clickable_skeleton():
    tree = _tree()
    snapshot = copy.deepcopy(tree)
    pruned = prune_tree(tree)
    assert tree == snapshot  # input not mutated
    assert count_nodes(pruned) == 5  # doc, Submit, generic, Home, Welcome
    roles = [c.get("role") for c in pruned["children"]]
    assert roles == ["button", "generic", "statictext"]
    assert pruned["children"][1]["children"][0]["name"] == "Home"
    # disabled kept on request
    assert count_nodes(prune_tree(tree, keep_disabled=True)) == 6
    assert prune_tree({"role": "button", "name": "X", "visible": False}) is None
    assert prune_tree({"role": "generic"}) is None


def test_forest_and_count():
    assert prune_forest([{"role": "generic"}, {"role": "button", "name": "Go"}]) == \
        [{"role": "button", "name": "Go"}]
    assert count_nodes(None) == 0 and count_nodes({"role": "button"}) == 1
