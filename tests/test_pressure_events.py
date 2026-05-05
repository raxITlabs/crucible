"""Tests for the additive event-emitting tick() behaviour of PressureEngine.

The pre-existing ``tick()`` returned ``None`` and mutated active pressures
in place; tests in ``test_pressure_engine.py`` pin that contract.  The new
``tick_events()`` runs the same advance and returns a list of
:class:`crucible.events.PressureEvent` describing what crossed thresholds in
that round, without changing the legacy entry point.
"""

from __future__ import annotations

from crucible.config.pressure_config import PressureConfig
from crucible.events import PressureEvent
from crucible.pressure.engine import PressureEngine


def _countdown(name="deadline", hours=10, roles=None):
    return PressureConfig(
        name=name,
        type="countdown",
        hours=hours,
        affects_roles=roles or [],
    )


class TestTickEventsPurity:
    def test_same_inputs_produce_same_events_across_engines(self):
        # Two independent engines built from the same config tick to the same events.
        e1 = PressureEngine([_countdown(hours=2)], hours_per_round=1)
        e2 = PressureEngine([_countdown(hours=2)], hours_per_round=1)
        events_1 = [e1.tick_events(round_num=r) for r in range(4)]
        events_2 = [e2.tick_events(round_num=r) for r in range(4)]
        assert events_1 == events_2


class TestCountdownBreach:
    def test_breach_emitted_when_countdown_hits_zero(self):
        engine = PressureEngine([_countdown(hours=2)], hours_per_round=1)
        # Tick 1: 2 -> 1, no breach.
        events = engine.tick_events(round_num=1)
        assert all(e.kind != "countdown_breach" for e in events)
        # Tick 2: 1 -> 0, breach.
        events = engine.tick_events(round_num=2)
        breaches = [e for e in events if e.kind == "countdown_breach"]
        assert len(breaches) == 1
        assert breaches[0].target == "deadline"
        assert breaches[0].round == 2

    def test_breach_only_emitted_once(self):
        engine = PressureEngine([_countdown(hours=1)], hours_per_round=1)
        engine.tick_events(round_num=1)  # breach this round
        events = engine.tick_events(round_num=2)
        assert all(e.kind != "countdown_breach" for e in events)


class TestSeverityChanged:
    def test_event_emitted_on_severity_transition(self):
        engine = PressureEngine([_countdown(hours=10)], hours_per_round=1)
        seen_severities = []
        for r in range(1, 11):
            evs = engine.tick_events(round_num=r)
            for e in evs:
                if e.kind == "severity_changed":
                    seen_severities.append(e.payload.get("to"))
        # We expect to pass through "high" (at 50%) and "critical" (at 25%).
        assert "high" in seen_severities
        assert "critical" in seen_severities


class TestScripted:
    def test_trigger_emits_scripted_event_on_next_tick(self):
        cfg = PressureConfig(
            name="alert",
            type="triggered",
            triggered_by="event",
            hours=5,
        )
        engine = PressureEngine([cfg], hours_per_round=1)
        engine.trigger("alert")
        events = engine.tick_events(round_num=1)
        scripted = [e for e in events if e.kind == "scripted"]
        assert len(scripted) == 1
        assert scripted[0].target == "alert"


class TestLegacyTickUnaffected:
    def test_existing_tick_still_returns_none_and_advances(self):
        engine = PressureEngine([_countdown(hours=10)], hours_per_round=2)
        result = engine.tick()
        assert result is None
        active = engine.get_all_active()
        assert active[0].remaining_hours == 8

    def test_event_returned_objects_are_pydantic_pressure_events(self):
        engine = PressureEngine([_countdown(hours=1)], hours_per_round=1)
        events = engine.tick_events(round_num=1)
        for e in events:
            assert isinstance(e, PressureEvent)
