"""Bundled demo fixture loader (stdlib ``importlib.resources``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Tuple

from .metrics import parse_judgment_set

FIXTURE_NAME = "judgments.json"


def fixture_path() -> Path:
    """Filesystem path of the bundled demo fixture."""
    return Path(__file__).resolve().parent / "fixtures" / FIXTURE_NAME


def load_fixture() -> Any:
    """Load the bundled demo judgments document (``fixtures/judgments.json``)."""
    try:
        from importlib.resources import files

        text = files("judge_drift_check").joinpath("fixtures", FIXTURE_NAME).read_text(encoding="utf-8")
    except Exception:  # pragma: no cover - exotic loaders (frozen zips) fall back to the path
        text = fixture_path().read_text(encoding="utf-8")
    return json.loads(text)


def load_fixture_parsed() -> Tuple[list, list]:
    """``(items, judgments)`` for the bundled demo fixture."""
    return parse_judgment_set(load_fixture())


TUTOR_FIXTURE_NAME = "tutor_panel.json"


def tutor_fixture_path() -> Path:
    """Filesystem path of the bundled tutor-panel fixture."""
    return Path(__file__).resolve().parent / "fixtures" / TUTOR_FIXTURE_NAME


def load_tutor_fixture() -> Any:
    """Load the bundled tutor-panel judgments document (``fixtures/tutor_panel.json``)."""
    try:
        from importlib.resources import files

        text = files("judge_drift_check").joinpath("fixtures", TUTOR_FIXTURE_NAME).read_text(encoding="utf-8")
    except Exception:  # pragma: no cover - exotic loaders (frozen zips) fall back to the path
        text = tutor_fixture_path().read_text(encoding="utf-8")
    return json.loads(text)


def load_tutor_fixture_parsed() -> Tuple[list, list]:
    """``(items, judgments)`` for the bundled tutor-panel fixture."""
    return parse_judgment_set(load_tutor_fixture())
