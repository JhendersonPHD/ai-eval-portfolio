"""mcp-firewall-scan — audit MCP ``tools/list`` schemas before the model does."""

from __future__ import annotations

from .fixtures import load_fixture, load_tools_after, normalise
from .model import (
    DECISION_BLOCK,
    DECISION_PASS,
    DECISION_WARN,
    SEVERITY_ORDER,
    Finding,
    ScanReport,
)
from .report import render_html, render_json
from .scanner import CANONICAL_TOOL_NAMES, DRIFT_KIND_RULES, ToolListScanner, scan_tools

__version__ = "0.1.0"

__all__ = [
    "CANONICAL_TOOL_NAMES",
    "DECISION_BLOCK",
    "DECISION_PASS",
    "DECISION_WARN",
    "DRIFT_KIND_RULES",
    "Finding",
    "SEVERITY_ORDER",
    "ScanReport",
    "ToolListScanner",
    "__version__",
    "load_fixture",
    "load_tools_after",
    "normalise",
    "render_html",
    "render_json",
    "scan_tools",
]
