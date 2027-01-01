"""Case-study prerequisite DAG: calm, deterministic reading order.

Pure Python, stdlib only. Studies declare prerequisite study ids; this
module validates the graph (unique slug ids, known prereqs, no self-links,
no cycles) and produces a stable topological order, reading levels
(level 0 = no prerequisites, read first), transitive prerequisite chains,
and a Markdown reading plan. Tie-breaks follow input order, so output is
reproducible. Strict L3 air-gap on ids and titles.
"""
import re

SCHEMA = "l3-portfolio/study-prereq-dag/v1"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_PREREQ_KEYS = ("prerequisites", "prereqs", "requires", "depends_on")


class DagError(ValueError):
    pass


def _air_gap(text, field):
    if re.search(r"\bL2\b|GlassThorn", text, re.I):
        raise DagError(f"{field} breaks the strict L3 air-gap")


def validate_study(study):
    """Normalize one study dict to ``{id, title?, prerequisites: [...]}``."""
    if not isinstance(study, dict):
        raise DagError("study must be an object")
    study_id = study.get("id")
    if not isinstance(study_id, str) or not _ID_RE.match(study_id.strip()):
        raise DagError(f"study id must be a lowercase slug: {study_id!r}")
    study_id = study_id.strip()
    _air_gap(study_id, "study id")
    normalized = {"id": study_id}
    if study.get("title") is not None:
        title = study["title"]
        if not isinstance(title, str) or not title.strip():
            raise DagError("study title must be a non-empty string")
        _air_gap(title, "study title")
        normalized["title"] = title.strip()
    prerequisites = []
    for key in _PREREQ_KEYS:
        if study.get(key) is not None:
            prerequisites = study[key]
            break
    if prerequisites is None:
        prerequisites = []
    if isinstance(prerequisites, str) or not isinstance(prerequisites, (list, tuple)):
        raise DagError("prerequisites must be a list of study ids")
    unique = []
    for prerequisite in prerequisites:
        if not isinstance(prerequisite, str) or not _ID_RE.match(prerequisite.strip()):
            raise DagError(f"prerequisite must be a lowercase slug: {prerequisite!r}")
        prerequisite = prerequisite.strip()
        if prerequisite == study_id:
            raise DagError(f"study cannot require itself: {study_id!r}")
        if prerequisite not in unique:
            unique.append(prerequisite)
    normalized["prerequisites"] = unique
    return normalized


def build_graph(studies):
    """Validate studies; return ``{id: set(prerequisite ids)}`` in input order."""
    if not isinstance(studies, (list, tuple)) or not studies:
        raise DagError("studies must be a non-empty list")
    graph = {}
    for study in studies:
        normalized = validate_study(study)
        if normalized["id"] in graph:
            raise DagError(f"duplicate study id: {normalized['id']!r}")
        graph[normalized["id"]] = set(normalized["prerequisites"])
    for study_id, prerequisites in graph.items():
        for prerequisite in prerequisites:
            if prerequisite not in graph:
                raise DagError(f"{study_id!r} requires unknown study {prerequisite!r}")
    return graph


def find_cycle(studies):
    """Return one cycle as a list of ids (start repeated at the end), or None."""
    graph = build_graph(studies)
    state, stack = {}, []

    def visit(node):
        state[node] = "open"
        stack.append(node)
        for prerequisite in sorted(graph[node]):
            if state.get(prerequisite) == "open":
                return stack[stack.index(prerequisite):] + [prerequisite]
            if prerequisite not in state:
                found = visit(prerequisite)
                if found:
                    return found
        stack.pop()
        state[node] = "done"
        return None

    for study_id in graph:
        if study_id not in state:
            found = visit(study_id)
            if found:
                return found
    return None


def topological_order(studies):
    """Stable Kahn topological order: prerequisites always precede dependents.

    Ties break by input order. Raises DagError naming the cycle if cyclic.
    """
    graph = build_graph(studies)
    remaining = {study_id: set(prereqs) for study_id, prereqs in graph.items()}
    order = []
    while remaining:
        ready = [study_id for study_id in graph
                 if study_id in remaining and not remaining[study_id]]
        if not ready:
            cycle = find_cycle(studies) or sorted(remaining)
            raise DagError("prerequisite cycle: " + " -> ".join(cycle))
        for study_id in ready:
            order.append(study_id)
            del remaining[study_id]
        for prerequisites in remaining.values():
            prerequisites.difference_update(ready)
    return order


def reading_levels(studies):
    """Partition studies into reading levels: level 0 has no prerequisites.

    A study lands in the first level after all of its prerequisites.
    Within a level, input order is preserved.
    """
    graph = build_graph(studies)
    placed, levels = set(), []
    pending = dict(graph)
    while pending:
        level = [study_id for study_id in graph
                 if study_id in pending and pending[study_id] <= placed]
        if not level:
            cycle = find_cycle(studies) or sorted(pending)
            raise DagError("prerequisite cycle: " + " -> ".join(cycle))
        levels.append(level)
        placed.update(level)
        for study_id in level:
            del pending[study_id]
    return levels


def prerequisite_chain(study_id, studies):
    """Topologically ordered transitive prerequisites of ``study_id`` (excluded)."""
    if not isinstance(study_id, str) or not study_id.strip():
        raise DagError("study_id must be a non-empty string")
    graph = build_graph(studies)
    if study_id not in graph:
        raise DagError(f"unknown study: {study_id!r}")
    needed, frontier = set(), set(graph[study_id])
    while frontier:
        node = frontier.pop()
        if node in needed:
            continue
        needed.add(node)
        frontier.update(graph[node])
    return [study_id for study_id in topological_order(studies) if study_id in needed]


def is_valid_order(order, studies):
    """True when every prerequisite appears before its dependent in ``order``."""
    if not isinstance(order, (list, tuple)) or len(order) != len(set(order)):
        return False
    try:
        graph = build_graph(studies)
    except DagError:
        return False
    if set(order) != set(graph):
        return False
    position = {study_id: index for index, study_id in enumerate(order)}
    return all(position[prerequisite] < position[study_id]
               for study_id, prerequisites in graph.items()
               for prerequisite in prerequisites)


def render_reading_plan(studies):
    """Markdown reading plan grouped by level (level 0 first)."""
    validated = {entry["id"]: entry for entry in
                 (validate_study(study) for study in studies)}
    lines = ["# Case-study reading plan", ""]
    for level_index, level in enumerate(reading_levels(studies)):
        heading = "Read first" if level_index == 0 else f"Level {level_index}"
        lines.append(f"## {heading}")
        lines.append("")
        for study_id in level:
            title = validated[study_id].get("title")
            lines.append(f"- {study_id}" + (f" — {title}" if title else ""))
        lines.append("")
    return "\n".join(lines)
