"""Enterprise configuration models."""

from __future__ import annotations

from pydantic import BaseModel

from crucible.config.pressure_config import PressureConfig


class WorldRef(BaseModel):
    type: str
    name: str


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
