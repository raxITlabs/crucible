"""Enterprise configuration models."""

from __future__ import annotations

from pydantic import BaseModel

from crucible.config.pressure_config import PressureConfig


class WorldRef(BaseModel):
    type: str               # Platform type: "slack", "email", "pagerduty"
    name: str               # Channel name: "IR War Room", "Regulatory Disclosure"
    description: str = ""   # Purpose of this channel in the simulation
    participants: list[str] = []  # Role IDs that participate. Empty = all agents.


class OrgConfig(BaseModel):
    departments: list[str] = []
    reporting_lines: dict[str, str] = {}


class EnterpriseConfig(BaseModel):
    name: str
    industry: str
    size: str = "medium"
    preset: str | None = None
    worlds: list[WorldRef] = []
    pressures: list[PressureConfig] = []
    org: OrgConfig = OrgConfig()
