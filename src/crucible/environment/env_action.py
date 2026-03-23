"""Environment action types for CrucibleEnv."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ManualAction:
    """An explicit action with a type and arguments, injected by the harness."""

    action_type: str
    action_args: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMAction:
    """A placeholder indicating that the agent should generate its own action via LLM."""

    pass
