"""Agent protocol + the two reference agents shipped with the suite.

Any object with ``respond(axis, task) -> AgentResponse`` is an agent. The
fixture agents make the suite runnable offline at $0.00; ``register_agent``
is the plug-in point for a real LLM adapter (one ``respond`` implementation
per axis, calling the endpoint).
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from .tasks import AgentResponse


@runtime_checkable
class Agent(Protocol):
    name: str

    def respond(self, axis: str, task: Any) -> AgentResponse: ...


class OracleAgent:
    """Returns each task's fixture-declared reference solution (the ceiling)."""

    name = "oracle"

    def respond(self, axis: str, task: Any) -> AgentResponse:
        return task.oracle_response


class BaselineAgent:
    """Returns each task's scripted degraded response (a realistic weak agent).

    The baseline fails one thing per task on purpose: wrong tool, drifted
    number, fabricated claim, schema violation. It exists so the graders'
    discrimination is observable, not asserted.
    """

    name = "baseline"

    def respond(self, axis: str, task: Any) -> AgentResponse:
        return task.baseline_response


AGENT_REGISTRY: dict = {"oracle": OracleAgent(), "baseline": BaselineAgent()}
AGENT_NAMES: tuple = tuple(sorted(AGENT_REGISTRY))


def get_agent(name: str) -> Agent:
    try:
        return AGENT_REGISTRY[name]
    except KeyError:
        raise ValueError(
            f"unknown agent '{name}' (available: {', '.join(AGENT_NAMES)})"
        ) from None


def register_agent(name: str, agent: Agent) -> None:
    """Plug-in point: register a real (LLM-backed) agent implementation."""
    AGENT_REGISTRY[name] = agent
    global AGENT_NAMES
    AGENT_NAMES = tuple(sorted(AGENT_REGISTRY))
