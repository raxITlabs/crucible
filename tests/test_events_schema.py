"""Schema tests for crucible.events public types.

These pin the wire-shape that DirePhish's ADK Root Orchestrator and the new
MCP world servers will emit, and that crucible's external-driver hooks will
return.  The shape is deliberately frozen here so changes show up as test
failures.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from crucible.events import ActionEvent, PressureEvent


class TestActionEventStrict:
    def test_roundtrip_via_model_dump_json(self):
        ev = ActionEvent(
            round=3,
            timestamp="2026-05-05T12:00:00Z",
            simulation_id="sim-abc",
            agent="alice",
            role="defender",
            world="slack",
            action="send_message",
            args={"channel": "general", "content": "hi"},
            result={"success": True},
        )
        # Round-trip through JSON.
        reparsed = ActionEvent.model_validate_json(ev.model_dump_json())
        assert reparsed == ev

    def test_unknown_field_rejected(self):
        with pytest.raises(ValidationError):
            ActionEvent.model_validate(
                {
                    "round": 1,
                    "timestamp": "2026-05-05T12:00:00Z",
                    "simulation_id": "sim-1",
                    "agent": "a",
                    "role": "attacker",
                    "world": "email",
                    "action": "send",
                    "args": {},
                    "definitely_unknown_field": True,
                }
            )

    def test_role_constrained_to_known_values(self):
        for role in ("attacker", "defender", "arbiter", "inject"):
            ActionEvent(
                round=0,
                timestamp="2026-05-05T12:00:00Z",
                simulation_id="s",
                agent="a",
                role=role,
                world="slack",
                action="x",
                args={},
            )
        with pytest.raises(ValidationError):
            ActionEvent(
                round=0,
                timestamp="2026-05-05T12:00:00Z",
                simulation_id="s",
                agent="a",
                role="not-a-role",
                world="slack",
                action="x",
                args={},
            )

    def test_result_optional(self):
        ev = ActionEvent(
            round=0,
            timestamp="2026-05-05T12:00:00Z",
            simulation_id="s",
            agent="a",
            role="defender",
            world="slack",
            action="x",
            args={},
        )
        assert ev.result is None


class TestPressureEventStrict:
    def test_basic_construction(self):
        ev = PressureEvent(
            kind="countdown_breach",
            target="GDPR",
            payload={"remaining_hours": 0},
            round=7,
        )
        assert ev.kind == "countdown_breach"
        assert ev.round == 7

    def test_unknown_field_rejected(self):
        with pytest.raises(ValidationError):
            PressureEvent.model_validate(
                {
                    "kind": "countdown_breach",
                    "target": "x",
                    "payload": {},
                    "round": 0,
                    "extra": 1,
                }
            )

    def test_kind_constrained(self):
        for k in ("countdown_breach", "sla_breach", "scripted", "severity_changed"):
            PressureEvent(kind=k, target="x", payload={}, round=0)
        with pytest.raises(ValidationError):
            PressureEvent(kind="explode", target="x", payload={}, round=0)


@pytest.mark.skip(
    reason="Awaiting legacy_actions.jsonl fixture from DirePhish maintainer "
    "(spec §8 open question)."
)
class TestLegacyJSONLRoundTrip:
    """Once DirePhish supplies tests/fixtures/legacy_actions.jsonl, this verifies
    every line round-trips through ActionEvent byte-for-byte (modulo Pydantic
    canonicalisation - see review note in event class)."""

    def test_legacy_jsonl_byte_for_byte(self):
        fixture = Path(__file__).parent / "fixtures" / "legacy_actions.jsonl"
        for line in fixture.read_text().splitlines():
            obj = json.loads(line)
            reparsed = ActionEvent.model_validate(obj)
            assert reparsed.model_dump(exclude_none=True) == obj
