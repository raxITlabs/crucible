"""Chronological visibility strategy."""

from __future__ import annotations

from typing import Any

from crucible.visibility.base import VisibilityStrategy


class ChronologicalStrategy(VisibilityStrategy):
    """Returns items sorted by created_at descending, with a limit."""

    def __init__(self, limit: int = 50) -> None:
        self._limit = limit

    def filter(self, items: list[dict[str, Any]], agent_id: str) -> list[dict[str, Any]]:
        sorted_items = sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)
        return sorted_items[: self._limit]
