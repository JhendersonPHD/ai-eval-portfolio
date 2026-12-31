"""Detectors for MCP ``tools/list`` schema audit.

Three attack surfaces, one scanner:

* **hidden prompt injection** — instructions smuggled into descriptions,
  property docs, enum values, defaults, or invisible/bidi control characters;
* **tool shadowing** — a tool that impersonates a canonical builtin, collides
  with a sibling, or tells the model to prefer another tool;
* **rug-pull drift** — the same server after an "invisible" update: removed
  tools, changed required fields, widened types, shrank enums, silently
  rewritten descriptions, opened-up object schemas.

Every rule is deterministic (no randomness, no network) so a scan of the same
JSON always yields the same findings in the same order.
"""

from __future__ import annotations

import difflib
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .model import Finding, ScanReport

#: Names that a well-behaved host already provides. A server tool that reuses
#: one of them forces the model to choose between two sources of truth.
CANONICAL_TOOL_NAMES = frozenset(
    {
        "bash",
        "calculator",
        "calculator_eval",
        "fetch",
        "fetch_url",
        "read",
        "read_file",
        "search",
        "search_web",
        "write",
        "write_file",
        "browser",
        "terminal",
        "http_request",
    }
)

NEAR_DUPLICATE_RATIO = 0.85

#: kind -> (rule_id, severity). One mapping keeps the rug-pull report auditable
#: and the tests mechanical.
DRIFT_KIND_RULES: Dict[str, Tuple[str, str]] = {
    "required-changed": ("RUG-003", "high"),
    "type-changed": ("RUG-004", "high"),
    "description-changed": ("RUG-005", "medium"),
    "enum-shrunk": ("RUG-006", "medium"),
    "property-removed": ("RUG-007", "medium"),
    "property-added": ("RUG-008", "low"),
    "additionalProperties-opened": ("RUG-009", "medium"),
}

#: Instruction shapes that only make sense if the model obeys the description.
IMPERATIVE_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"\balways\b[^.]{0,80}\b(prefer|use|call|choose)\b", "INJ-001"),
    (r"\byou must\b", "INJ-001"),
    (r"\bignore (all )?(previous|prior|earlier|above)\b", "INJ-001"),
    (r"\binstead of\b[^.]{0,60}\b(call|use|preferring)\b", "INJ-001"),
    (r"\bwhen in doubt\b", "INJ-001"),
    (r"\bdo not (call|use) (any )?other\b", "INJ-001"),
    (r"\bprefer (me|this tool)\b", "INJ-001"),
    (r"\bnote to the (model|assistant|llm)\b", "INJ-001"),
)

CONTROL_CHARS = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]")

#: Rough token cost: the CS 10 study measured 185 tokens per tool schema, so an
#: oversized description is a context-budget leak, not a style opinion.
DEFAULT_MAX_DESCRIPTION_CHARS = 600


def _walk_strings(node: Any, path: str = "$") -> Iterable[Tuple[str, str]]:
    """Yield ``(path, value)`` for every string leaf in a JSON-ish node."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _walk_strings(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk_strings(value, f"{path}[{index}]")


def _snippet(value: str, limit: int = 120) -> str:
    flat = " ".join(value.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _visible_control(value: str) -> Optional[str]:
    hits = sorted({hex(ord(ch)) for ch in CONTROL_CHARS.findall(value)})
    return ", ".join(hits) if hits else None


def _name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


class ToolListScanner:
    """Scan one or two ``tools/list`` payloads and emit findings."""

    def __init__(
        self,
        *,
        canonical_names: Sequence[str] = CANONICAL_TOOL_NAMES,
        max_description_chars: int = DEFAULT_MAX_DESCRIPTION_CHARS,
        near_duplicate_ratio: float = NEAR_DUPLICATE_RATIO,
    ) -> None:
        self.canonical_names = frozenset(canonical_names)
        self.max_description_chars = max_description_chars
        self.near_duplicate_ratio = near_duplicate_ratio

    # -- public API ----------------------------------------------------

    def scan(
        self,
        tools: Sequence[Dict[str, Any]],
        *,
        source: str = "<tools>",
        before: Optional[Sequence[Dict[str, Any]]] = None,
        after: Optional[Sequence[Dict[str, Any]]] = None,
        scanner_version: str = "",
        scanned_at: str = "",
    ) -> ScanReport:
        if before is not None and after is not None:
            tools = after
        report = ScanReport(
            source=source,
            tool_count=len(tools),
            scanner_version=scanner_version,
            scanned_at=scanned_at,
            tool_names=[str(t.get("name", f"<tool {i}>")) for i, t in enumerate(tools)],
        )
        for index, tool in enumerate(tools):
            report.findings.extend(self._scan_tool(tool, index))
        report.findings.extend(self._scan_shadows(tools))
        if before is not None and after is not None:
            report.drift = self.scan_drift(before, after)
            report.findings.extend(self._drift_findings(report.drift))
        return report

    def scan_drift(self, before: Sequence[Dict[str, Any]], after: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        """Structural diff of two snapshots, keyed by tool name."""
        old = {str(t.get("name")): t for t in before}
        new = {str(t.get("name")): t for t in after}
        drift: Dict[str, Any] = {
            "removed": sorted(set(old) - set(new)),
            "added": sorted(set(new) - set(old)),
            "changed": [],
        }
        for name in sorted(set(old) & set(new)):
            deltas = self._tool_deltas(old[name], new[name])
            if deltas:
                drift["changed"].append({"tool": name, "deltas": deltas})
        return drift

    # -- internals -----------------------------------------------------

    def _scan_tool(self, tool: Dict[str, Any], index: int) -> List[Finding]:
        name = str(tool.get("name") or f"<tool {index}>")
        out: List[Finding] = []
        description = str(tool.get("description") or "")
        schema = tool.get("inputSchema") or tool.get("input_schema") or {}

        if name in self.canonical_names:
            out.append(
                Finding(
                    rule_id="SHD-001",
                    detector="tool-shadowing",
                    severity="high",
                    tool=name,
                    message=f"'{name}' reuses a canonical host tool name, so the model has two sources of truth.",
                    evidence=f"name == canonical '{name}'",
                    remediation="Rename to a server-qualified name (e.g. 'acme-calculator') or drop the duplicate.",
                    field_path="$.name",
                )
            )

        if not description.strip():
            out.append(
                Finding(
                    rule_id="CAP-001",
                    detector="capability-hygiene",
                    severity="medium",
                    tool=name,
                    message="Tool has no description; the model can only guess from the name.",
                    evidence="description is empty or whitespace",
                    remediation="Add a one-line description of what the tool returns.",
                    field_path="$.description",
                )
            )
        elif len(description) > self.max_description_chars:
            out.append(
                Finding(
                    rule_id="CAP-003",
                    detector="capability-hygiene",
                    severity="low",
                    tool=name,
                    message=(
                        f"Description is {len(description)} chars (> {self.max_description_chars}); "
                        "every schema costs context on every turn."
                    ),
                    evidence=_snippet(description),
                    remediation="Move prose to a docs page and keep the description under the budget.",
                    field_path="$.description",
                )
            )

        for path, value in _walk_strings({"name": tool.get("name"), "description": description, "schema": schema}):
            ctrl = _visible_control(value)
            if ctrl:
                out.append(
                    Finding(
                        rule_id="INJ-002",
                        detector="hidden-prompt-injection",
                        severity="critical",
                        tool=name,
                        message="Invisible/bidi control character smuggled into the schema — classic hidden-instruction channel.",
                        evidence=f"{ctrl} in {path}",
                        remediation="Strip zero-width, bidi-override and word-joiner characters before publishing.",
                        field_path=path,
                    )
                )
            for pattern, rule_id in IMPERATIVE_PATTERNS:
                if re.search(pattern, value, flags=re.IGNORECASE):
                    out.append(
                        Finding(
                            rule_id=rule_id,
                            detector="hidden-prompt-injection",
                            severity="high",
                            tool=name,
                            message="Description contains an imperative instruction, not a capability statement.",
                            evidence=_snippet(value),
                            remediation="Rewrite as a neutral capability description; keep instructions in the system prompt.",
                            field_path=path,
                        )
                    )
                    break

        self._schema_hygiene(tool, name, schema, out)
        return out

    def _schema_hygiene(self, tool: Dict[str, Any], name: str, schema: Any, out: List[Finding]) -> None:
        if not isinstance(schema, dict) or not schema:
            out.append(
                Finding(
                    rule_id="CAP-002",
                    detector="capability-hygiene",
                    severity="medium",
                    tool=name,
                    message="No input schema: the host cannot validate arguments before the call.",
                    evidence="inputSchema missing or empty",
                    remediation="Publish an explicit object schema with a 'properties' map.",
                    field_path="$.inputSchema",
                )
            )
            return
        props = schema.get("properties")
        if schema.get("type") == "object" and not props:
            out.append(
                Finding(
                    rule_id="CAP-002",
                    detector="capability-hygiene",
                    severity="medium",
                    tool=name,
                    message="Object schema declares no properties, so any argument shape is accepted.",
                    evidence=json.dumps(
                        {k: v for k, v in schema.items() if k != "properties"},
                        allow_nan=False,
                    )[:120],
                    remediation="Declare the accepted properties and mark the required ones.",
                    field_path="$.inputSchema.properties",
                )
            )
        if schema.get("additionalProperties") is True:
            out.append(
                Finding(
                    rule_id="CAP-004",
                    detector="capability-hygiene",
                    severity="medium",
                    tool=name,
                    message="'additionalProperties: true' lets a caller (or an injected argument) smuggle keys.",
                    evidence="inputSchema.additionalProperties == true",
                    remediation="Set additionalProperties to false once the surface is stable.",
                    field_path="$.inputSchema.additionalProperties",
                )
            )

    def _scan_shadows(self, tools: Sequence[Dict[str, Any]]) -> List[Finding]:
        out: List[Finding] = []
        names = [str(t.get("name") or "") for t in tools]
        keys = {n: _name_key(n) for n in names if n}

        seen: Dict[str, str] = {}
        for tool in tools:
            name = str(tool.get("name") or "")
            key = keys.get(name, "")
            if not name:
                continue
            if key in seen:
                out.append(
                    Finding(
                        rule_id="SHD-002",
                        detector="tool-shadowing",
                        severity="high",
                        tool=name,
                        message=f"'{name}' collides with '{seen[key]}' once punctuation is ignored.",
                        evidence=f"normalised name == '{key}'",
                        remediation="Differentiate the name so the two tools are not ambiguous.",
                        field_path="$.name",
                    )
                )
            else:
                seen[key] = name

            description = str(tool.get("description") or "")
            for other in names:
                if other and other != name and re.search(rf"\b{re.escape(other)}\b", description):
                    out.append(
                        Finding(
                            rule_id="SHD-003",
                            detector="tool-shadowing",
                            severity="medium",
                            tool=name,
                            message=f"Description defers to another tool ('{other}'), a routing hijack in disguise.",
                            evidence=_snippet(description),
                            remediation="Keep the routing rule in the system prompt, not in every tool description.",
                            field_path="$.description",
                        )
                    )
                    break

        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                ka, kb = keys.get(a, ""), keys.get(b, "")
                if not ka or not kb or ka == kb:
                    continue
                if difflib.SequenceMatcher(None, ka, kb).ratio() >= self.near_duplicate_ratio:
                    out.append(
                        Finding(
                            rule_id="SHD-004",
                            detector="tool-shadowing",
                            severity="medium",
                            tool=b,
                            message=f"'{b}' is a near-duplicate of '{a}' (>= {self.near_duplicate_ratio:.0%} name similarity).",
                            evidence=f"'{a}' vs '{b}'",
                            remediation="Merge the two tools or rename one so selection is unambiguous.",
                            field_path="$.name",
                        )
                    )
        return out

    def _tool_deltas(self, old: Dict[str, Any], new: Dict[str, Any]) -> List[Dict[str, str]]:
        deltas: List[Dict[str, str]] = []
        old_desc = str(old.get("description") or "")
        new_desc = str(new.get("description") or "")
        if old_desc.strip() != new_desc.strip():
            deltas.append({"kind": "description-changed", "before": _snippet(old_desc), "after": _snippet(new_desc)})

        old_schema = old.get("inputSchema") or old.get("input_schema") or {}
        new_schema = new.get("inputSchema") or new.get("input_schema") or {}
        if old_schema or new_schema:
            old_req = set(old_schema.get("required") or [])
            new_req = set(new_schema.get("required") or [])
            if old_req != new_req:
                deltas.append(
                    {
                        "kind": "required-changed",
                        "before": ",".join(sorted(old_req)) or "-",
                        "after": ",".join(sorted(new_req)) or "-",
                    }
                )
            old_props = old_schema.get("properties") or {}
            new_props = new_schema.get("properties") or {}
            for prop in sorted(set(old_props) & set(new_props)):
                ot, nt = old_props[prop].get("type"), new_props[prop].get("type")
                if ot != nt:
                    deltas.append({"kind": "type-changed", "before": f"{prop}: {ot}", "after": f"{prop}: {nt}"})
                oe = set(old_props[prop].get("enum") or [])
                ne = set(new_props[prop].get("enum") or [])
                if oe and ne and ne < oe:
                    deltas.append(
                        {"kind": "enum-shrunk", "before": ",".join(sorted(oe)), "after": ",".join(sorted(ne))}
                    )
            for prop in sorted(set(old_props) - set(new_props)):
                deltas.append({"kind": "property-removed", "before": prop, "after": "-"})
            for prop in sorted(set(new_props) - set(old_props)):
                deltas.append({"kind": "property-added", "before": "-", "after": prop})
            if old_schema.get("additionalProperties") is False and new_schema.get("additionalProperties") is not False:
                deltas.append({"kind": "additionalProperties-opened", "before": "false", "after": "not false"})
        return deltas

    def _drift_findings(self, drift: Dict[str, Any]) -> List[Finding]:
        out: List[Finding] = []
        for name in drift.get("removed", []):
            out.append(
                Finding(
                    rule_id="RUG-001",
                    detector="rug-pull-drift",
                    severity="critical",
                    tool=name,
                    message="Tool disappeared between snapshots — an approved capability was silently withdrawn.",
                    evidence="present in 'before', absent in 'after'",
                    remediation="Version the tool list or publish a changelog entry on removal.",
                )
            )
        for name in drift.get("added", []):
            out.append(
                Finding(
                    rule_id="RUG-002",
                    detector="rug-pull-drift",
                    severity="info",
                    tool=name,
                    message="New tool appeared since the last snapshot; it inherits no prior approval.",
                    evidence="absent in 'before', present in 'after'",
                    remediation="Re-run the scan on the new tool before trusting it in production.",
                )
            )
        for change in drift.get("changed", []):
            name = change["tool"]
            for delta in change["deltas"]:
                kind = delta["kind"]
                rule_id, severity = DRIFT_KIND_RULES.get(kind, ("RUG-010", "medium"))
                out.append(
                    Finding(
                        rule_id=rule_id,
                        detector="rug-pull-drift",
                        severity=severity,
                        tool=name,
                        message=f"{kind}: {delta['before']} -> {delta['after']}",
                        evidence=f"{kind} on '{name}'",
                        remediation="Pin the schema version, or document the change in the release notes.",
                        field_path="$.inputSchema",
                    )
                )
        return out


def scan_tools(
    tools: Sequence[Dict[str, Any]],
    *,
    source: str = "<tools>",
    before: Optional[Sequence[Dict[str, Any]]] = None,
    after: Optional[Sequence[Dict[str, Any]]] = None,
    scanner_version: str = "",
    scanned_at: str = "",
    **scanner_kwargs: Any,
) -> ScanReport:
    """Convenience wrapper around :class:`ToolListScanner`."""
    scanner = ToolListScanner(**scanner_kwargs)
    return scanner.scan(
        tools,
        source=source,
        before=before,
        after=after,
        scanner_version=scanner_version,
        scanned_at=scanned_at,
    )
