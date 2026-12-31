"""Synthetic MCP server catalogue used by the demo, the tests and the tutorial.

No network, no Work2027 imports, no hostnames: eight tools that between them
trigger every detector family (injection, shadowing, hygiene, drift).
"""

from __future__ import annotations

import json
from importlib import resources
from typing import Any, Dict, List

FIXTURE_TOOLS = "tools.json"
FIXTURE_TOOLS_AFTER = "tools_after.json"


def load_fixture(name: str = FIXTURE_TOOLS) -> List[Dict[str, Any]]:
    """Load a bundled fixture tool list (``tools.json`` by default)."""
    text = resources.files("mcp_firewall_scan").joinpath(f"fixtures/{name}").read_text(encoding="utf-8")
    payload = json.loads(text)
    tools = payload.get("tools", payload) if isinstance(payload, dict) else payload
    if not isinstance(tools, list):
        raise ValueError(f"fixture {name} did not contain a list of tools")
    return tools


def load_tools_after() -> List[Dict[str, Any]]:
    return load_fixture(FIXTURE_TOOLS_AFTER)


def normalise(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Accept ``{"tools": [...]}``, ``{"result": {"tools": [...]}}`` or a bare list."""
    if isinstance(tools, dict):
        if "tools" in tools:
            return tools["tools"]
        result = tools.get("result")
        if isinstance(result, dict) and "tools" in result:
            return result["tools"]
    return tools
