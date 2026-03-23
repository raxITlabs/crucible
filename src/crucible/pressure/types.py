"""Pressure type definitions."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ActivePressure:
    name: str
    type: str
    affects_roles: list[str] = field(default_factory=list)
    remaining_hours: float | None = None
    value: float | None = None
    unit: str | None = None
    severity: str = "normal"
    triggered: bool = False
