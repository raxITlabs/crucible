"""Tests for PressureEngine."""

from crucible.config.pressure_config import PressureConfig
from crucible.pressure.engine import PressureEngine


def _countdown_config(name="deadline", hours=10, roles=None):
    return PressureConfig(
        name=name,
        type="countdown",
        hours=hours,
        affects_roles=roles or [],
    )


def _triggered_config(name="alert", roles=None):
    return PressureConfig(
        name=name,
        type="triggered",
        triggered_by="some_event",
        affects_roles=roles or [],
    )


class TestPressureEngine:
    def test_countdown_ticks_down(self):
        engine = PressureEngine([_countdown_config(hours=10)], hours_per_round=2)
        engine.tick()
        active = engine.get_all_active()
        assert len(active) == 1
        assert active[0].remaining_hours == 8

    def test_countdown_severity_escalation(self):
        engine = PressureEngine([_countdown_config(hours=10)], hours_per_round=1)
        # Tick to 50% (5 hours remaining)
        for _ in range(5):
            engine.tick()
        active = engine.get_all_active()
        assert active[0].remaining_hours == 5
        assert active[0].severity == "high"

        # Tick to 25% (2.5 hours remaining -> after 3 more ticks = 2h)
        for _ in range(3):
            engine.tick()
        assert active[0].remaining_hours == 2
        assert active[0].severity == "critical"

    def test_role_filtering(self):
        configs = [
            _countdown_config(name="a", hours=10, roles=["analyst"]),
            _countdown_config(name="b", hours=10, roles=["commander"]),
        ]
        engine = PressureEngine(configs)
        analyst_pressures = engine.get_for_role("analyst")
        assert len(analyst_pressures) == 1
        assert analyst_pressures[0].name == "a"

    def test_triggered_not_active_until_triggered(self):
        engine = PressureEngine([_triggered_config()])
        assert len(engine.get_all_active()) == 0

    def test_triggered_pressure_ticks_after_trigger(self):
        cfg = PressureConfig(
            name="alert",
            type="triggered",
            triggered_by="event",
            hours=10,
        )
        engine = PressureEngine([cfg], hours_per_round=1)
        assert len(engine.get_all_active()) == 0
        engine.trigger("alert")
        assert len(engine.get_all_active()) == 1
        engine.tick()
        assert engine.get_all_active()[0].remaining_hours == 9

    def test_format_for_prompt(self):
        engine = PressureEngine(
            [_countdown_config(name="GDPR", hours=72, roles=["legal"])],
            hours_per_round=1,
        )
        output = engine.format_for_prompt("legal")
        assert "GDPR" in output
        assert "normal" in output
        assert "72h remaining" in output

    def test_format_empty_for_unaffected_role(self):
        engine = PressureEngine(
            [_countdown_config(name="GDPR", hours=72, roles=["legal"])],
        )
        output = engine.format_for_prompt("engineer")
        assert output == ""
