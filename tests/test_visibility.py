"""Tests for VisibilityStrategy and ChronologicalStrategy."""

from crucible.visibility.base import VisibilityStrategy
from crucible.visibility.strategies.chronological import ChronologicalStrategy


class TestChronologicalStrategy:
    def test_newest_first(self):
        items = [
            {"id": 1, "created_at": "2024-01-01T00:00:00"},
            {"id": 2, "created_at": "2024-01-03T00:00:00"},
            {"id": 3, "created_at": "2024-01-02T00:00:00"},
        ]
        strategy = ChronologicalStrategy(limit=10)
        result = strategy.filter(items, agent_id="agent1")
        assert result[0]["id"] == 2
        assert result[1]["id"] == 3
        assert result[2]["id"] == 1

    def test_respects_limit(self):
        items = [
            {"id": i, "created_at": f"2024-01-{i+1:02d}T00:00:00"}
            for i in range(10)
        ]
        strategy = ChronologicalStrategy(limit=3)
        result = strategy.filter(items, agent_id="agent1")
        assert len(result) == 3

    def test_is_visibility_strategy_instance(self):
        strategy = ChronologicalStrategy(limit=5)
        assert isinstance(strategy, VisibilityStrategy)
