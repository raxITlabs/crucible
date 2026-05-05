"""Public event schemas used at the crucible / external-driver boundary.

External orchestrators (e.g. an ADK Root Orchestrator) drive crucible
phase-by-phase via :class:`crucible.environment.env.CrucibleEnv`'s
``tick_pressure``/``apply_action``/``snapshot_world`` hooks.  The events those
hooks return - and the events emitted to downstream sinks - all conform to the
schemas in this module.

Both models are ``model_config = ConfigDict(extra="forbid")`` so unknown fields
fail loudly rather than being silently dropped.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


Role = Literal["attacker", "defender", "arbiter", "inject"]
PressureEventKind = Literal[
    "countdown_breach",
    "sla_breach",
    "scripted",
    "severity_changed",
]


class ActionEvent(BaseModel):
    """One agent action applied to one world, with its result.

    The shape mirrors the JSONL records that DirePhish's
    ``run_crucible_simulation.py`` historically wrote so existing fixtures
    round-trip through this model.
    """

    model_config = ConfigDict(extra="forbid")

    round: int
    timestamp: str  # ISO-8601 UTC
    simulation_id: str
    agent: str
    role: Role
    world: str
    action: str
    args: dict[str, Any]
    result: dict[str, Any] | None = None


class PressureEvent(BaseModel):
    """An event emitted by :class:`crucible.pressure.engine.PressureEngine` when
    a pressure crosses a threshold or is otherwise activated."""

    model_config = ConfigDict(extra="forbid")

    kind: PressureEventKind
    target: str
    payload: dict[str, Any]
    round: int


__all__ = ["ActionEvent", "PressureEvent", "Role", "PressureEventKind"]
