"""Bundled demo-fixture loader (importlib.resources; no filesystem path leaks)."""

import json
from importlib import resources


def load_fixture(name: str = "demo_session.json"):
    """Parse a bundled fixture JSON by name and return the raw session dict."""
    text = resources.files("jepa_occlusion_probe").joinpath("fixtures", name).read_text(encoding="utf-8")
    return json.loads(text)
