"""Base visibility strategy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class VisibilityStrategy(ABC):
    """Abstract base class for visibility filtering strategies."""

    @abstractmethod
    def filter(self, items: list[dict[str, Any]], agent_id: str) -> list[dict[str, Any]]:
        """Filter and order items visible to a given agent."""
        ...
