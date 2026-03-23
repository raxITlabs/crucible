"""Pressure configuration models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class PressureConfig(BaseModel):
    name: str
    type: Literal["countdown", "deadline", "threshold", "triggered"]
    affects_roles: list[str] = []
    hours: float | None = None
    hours_until: float | None = None
    value: float | None = None
    unit: str | None = None
    triggered_by: str | None = None
    severity_at_50pct: str = "high"
    severity_at_25pct: str = "critical"
