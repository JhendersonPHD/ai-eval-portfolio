"""Synthetic MCP tool contracts.

Five invented-but-realistic tools — the kind of surface an MCP server
exposes and a model calls. Each parameter is described with the subset of
JSON Schema the contract scorer understands: scalar types, required
flags, enums, numeric ranges, string min lengths, regex patterns and
array item types.

`samples` holds one or more contract-valid example values per string
parameter; the fuzzer's `random_valid_call` sampler draws from them so
generated valid calls are valid by construction.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

_TYPE_CHECKS = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


@dataclass(frozen=True)
class Param:
    name: str
    type: str
    required: bool = False
    enum: tuple = ()
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    min_length: Optional[int] = None
    pattern: Optional[str] = None
    item_type: Optional[str] = None
    samples: tuple = ()


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    params: tuple

    def param(self, name: str) -> Param:
        for p in self.params:
            if p.name == name:
                return p
        raise KeyError(f"{self.name}.{name}")


SEARCH_WEB = ToolSpec(
    name="search_web",
    description="Search the web for a query and return ranked hits.",
    params=(
        Param("query", "string", required=True, min_length=1,
              samples=("kv cache memory formula", "mcp schema drift", "token pricing")),
        Param("limit", "integer", minimum=1, maximum=50),
        Param("recency", "string", enum=("day", "week", "month", "year")),
    ),
)

FETCH_URL = ToolSpec(
    name="fetch_url",
    description="Fetch one URL and return its content.",
    params=(
        Param("url", "string", required=True, pattern=r"^https?://",
              samples=("https://example.com/a", "https://docs.example.com/x")),
        Param("max_bytes", "integer", minimum=256, maximum=1_000_000),
        Param("mode", "string", enum=("text", "html", "markdown")),
    ),
)

SEND_EMAIL = ToolSpec(
    name="send_email",
    description="Send an email message.",
    params=(
        Param("to", "string", required=True, pattern=r"^\S+@\S+$",
              samples=("user@example.com", "ops@example.com")),
        Param("subject", "string", required=True, min_length=1,
              samples=("Weekly sync", "Drift report")),
        Param("body", "string", required=True, min_length=1,
              samples=("All green.", "See attached.")),
        Param("cc", "array", item_type="string"),
        Param("priority", "string", enum=("low", "normal", "high")),
    ),
)

CREATE_EVENT = ToolSpec(
    name="create_event",
    description="Create a calendar event.",
    params=(
        Param("title", "string", required=True, min_length=1,
              samples=("Design review", "Wave retro")),
        Param("date", "string", required=True, pattern=r"^\d{4}-\d{2}-\d{2}$",
              samples=("2027-01-15", "2027-06-02")),
        Param("attendees", "array", item_type="string"),
        Param("duration_min", "integer", minimum=5, maximum=480),
    ),
)

GET_WEATHER = ToolSpec(
    name="get_weather",
    description="Forecast weather for a city.",
    params=(
        Param("city", "string", required=True, min_length=1,
              samples=("Phoenix", "Tucson", "Boston")),
        Param("units", "string", enum=("c", "f")),
        Param("days", "integer", minimum=1, maximum=14),
    ),
)

TOOLS = (SEARCH_WEB, FETCH_URL, SEND_EMAIL, CREATE_EVENT, GET_WEATHER)

TOOL_INDEX = {t.name: t for t in TOOLS}


def container_ok(param: Param, value) -> bool:
    """True when `value` has the parameter's declared container type.

    bool is NOT an integer here (JSON Schema keeps them distinct), and
    `number` accepts both int and float but not bool.
    """
    if param.type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if param.type == "boolean":
        return isinstance(value, bool)
    if param.type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPE_CHECKS[param.type])
