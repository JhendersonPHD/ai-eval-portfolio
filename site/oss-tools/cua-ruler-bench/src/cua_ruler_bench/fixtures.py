"""Bundled demo fixture loader (importlib.resources, air-gap clean)."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any, Dict


def load_fixture() -> Dict[str, Any]:
    """Return the bundled demo session as a dict."""
    return json.loads(
        resources.files("cua_ruler_bench").joinpath("fixtures", "demo_session.json").read_text("utf-8")
    )
