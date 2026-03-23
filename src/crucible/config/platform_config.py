"""Platform configuration Pydantic models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, field_validator


class ParamConfig(BaseModel):
    name: str
    type: str
    description: str


class ActionConfig(BaseModel):
    name: str
    description: str
    parameters: list[ParamConfig] = []
    category: str = "general"


class VisibilityConfig(BaseModel):
    strategy: str
    config: dict[str, Any] = {}


class SchemaColumnConfig(BaseModel):
    name: str
    type: str
    primary_key: bool = False
    autoincrement: bool = False
    nullable: bool = True
    unique: bool = False
    default: Any = None
    foreign_key: str | None = None


class SchemaTableConfig(BaseModel):
    name: str
    columns: list[SchemaColumnConfig]


class SchemaConfig(BaseModel):
    tables: list[SchemaTableConfig]


class AgentProfileField(BaseModel):
    name: str
    type: str
    required: bool = True
    enum: list[str] | None = None


class PlatformConfig(BaseModel):
    name: str
    display_name: str
    system_prompt_template: str = ""
    observation_template: str = ""
    observation_actions: list[str] = []
    actions: list[ActionConfig]
    schema: SchemaConfig | None = None
    visibility: VisibilityConfig | None = None
    agent_profile_fields: list[AgentProfileField] = []

    @field_validator("actions")
    @classmethod
    def actions_must_not_be_empty(cls, v: list[ActionConfig]) -> list[ActionConfig]:
        if not v:
            raise ValueError("At least one action is required")
        return v
