"""Tests for CrucibleEnv external-driver hooks.

The hooks are async because the underlying platform pipeline runs on
``asyncio.Queue`` between the harness and ``ConfigurablePlatform.running``.
A truly synchronous facade would need to stand up an event loop on every call
or fork a thread; instead we expose the natural async surface and let the
caller (an ADK Root Orchestrator) handle the boundary - it already runs in an
event loop.
"""

from __future__ import annotations

import sqlite3
import tempfile
from datetime import datetime, timezone

import pytest

from crucible.config.platform_config import (
    ActionConfig,
    PlatformConfig,
    SchemaColumnConfig,
    SchemaConfig,
    SchemaTableConfig,
)
from crucible.config.pressure_config import PressureConfig
from crucible.environment.env import CrucibleEnv
from crucible.events import ActionEvent, PressureEvent


def _make_platform_config(name="slack"):
    return PlatformConfig(
        name=name,
        display_name=name.title(),
        actions=[
            ActionConfig(
                name="send_message",
                description="Send a message",
                parameters=[],
            ),
            ActionConfig(name="do_nothing", description="Do nothing"),
        ],
        schema=SchemaConfig(
            tables=[
                SchemaTableConfig(
                    name="messages",
                    columns=[
                        SchemaColumnConfig(name="id", type="INTEGER", primary_key=True, autoincrement=True),
                        SchemaColumnConfig(name="agent_id", type="TEXT"),
                        SchemaColumnConfig(name="content", type="TEXT"),
                        SchemaColumnConfig(name="created_at", type="TEXT"),
                    ],
                ),
                SchemaTableConfig(
                    name="trace",
                    columns=[
                        SchemaColumnConfig(name="id", type="INTEGER", primary_key=True, autoincrement=True),
                        SchemaColumnConfig(name="agent_id", type="TEXT"),
                        SchemaColumnConfig(name="action", type="TEXT"),
                        SchemaColumnConfig(name="payload", type="TEXT"),
                        SchemaColumnConfig(name="created_at", type="TEXT"),
                    ],
                ),
            ]
        ),
    )


def _make_pressure_config(name="deadline", hours=2):
    return PressureConfig(
        name=name,
        type="countdown",
        hours=hours,
        affects_roles=["defender"],
    )


class TestTickPressure:
    @pytest.mark.asyncio
    async def test_returns_pressure_events_and_advances_timer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config(hours=2)],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            try:
                events_round_1 = await env.tick_pressure(round_num=1)
                assert all(isinstance(e, PressureEvent) for e in events_round_1)
                assert env.pressure_engine.get_all_active()[0].remaining_hours == 1

                events_round_2 = await env.tick_pressure(round_num=2)
                breaches = [e for e in events_round_2 if e.kind == "countdown_breach"]
                assert len(breaches) == 1
                assert breaches[0].round == 2
            finally:
                env.close()


class TestApplyAction:
    @pytest.mark.asyncio
    async def test_returns_action_event_with_result(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            await env.start()
            try:
                ev = await env.apply_action(
                    actor="alice",
                    role="defender",
                    world="slack",
                    action="send_message",
                    args={"agent_id": "alice", "content": "hello"},
                    simulation_id="sim-test",
                    round_num=1,
                )
                assert isinstance(ev, ActionEvent)
                assert ev.agent == "alice"
                assert ev.role == "defender"
                assert ev.world == "slack"
                assert ev.action == "send_message"
                assert ev.simulation_id == "sim-test"
                assert ev.round == 1
                assert ev.result is not None
                assert ev.result["success"] is True
                # Timestamp parses as ISO-8601.
                datetime.fromisoformat(ev.timestamp.replace("Z", "+00:00"))
            finally:
                await env.stop()
                env.close()

    @pytest.mark.asyncio
    async def test_apply_action_does_not_advance_pressure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config(hours=10)],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            await env.start()
            try:
                before = env.pressure_engine.get_all_active()[0].remaining_hours
                await env.apply_action(
                    actor="alice",
                    role="defender",
                    world="slack",
                    action="send_message",
                    args={"agent_id": "alice", "content": "x"},
                    simulation_id="sim",
                    round_num=1,
                )
                after = env.pressure_engine.get_all_active()[0].remaining_hours
                assert before == after
            finally:
                await env.stop()
                env.close()


class TestSnapshotWorld:
    @pytest.mark.asyncio
    async def test_snapshot_returns_table_contents(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            await env.start()
            try:
                await env.apply_action(
                    actor="alice",
                    role="defender",
                    world="slack",
                    action="send_message",
                    args={"agent_id": "alice", "content": "hello world"},
                    simulation_id="sim",
                    round_num=1,
                )
                snap = env.snapshot_world("slack")
                assert "messages" in snap
                assert any(
                    row.get("content") == "hello world" for row in snap["messages"]
                )
            finally:
                await env.stop()
                env.close()

    def test_snapshot_unknown_world_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            try:
                with pytest.raises(KeyError):
                    env.snapshot_world("nonexistent")
            finally:
                env.close()

    @pytest.mark.asyncio
    async def test_snapshot_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            await env.start()
            try:
                await env.apply_action(
                    actor="alice",
                    role="defender",
                    world="slack",
                    action="send_message",
                    args={"agent_id": "alice", "content": "x"},
                    simulation_id="sim",
                    round_num=1,
                )
                snap_before = env.snapshot_world("slack")
                # Mutate the snapshot.  The world DB must be unaffected.
                snap_before["messages"].clear()
                snap_after = env.snapshot_world("slack")
                assert len(snap_after["messages"]) >= 1

                # And the underlying SQLite is untouched.
                db_path = env.worlds["slack"]["db_path"]
                conn = sqlite3.connect(db_path)
                try:
                    rows = conn.execute("SELECT COUNT(*) FROM messages").fetchone()
                    assert rows[0] >= 1
                finally:
                    conn.close()
            finally:
                await env.stop()
                env.close()


class TestThreePhaseRoundTrip:
    """A consumer can drive a full round by calling tick_pressure -> apply_action ->
    snapshot_world without ever calling step()."""

    @pytest.mark.asyncio
    async def test_three_phase_cycle(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config(hours=5)],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            await env.start()
            try:
                for r in range(1, 4):
                    pressure_events = await env.tick_pressure(round_num=r)
                    for ev in pressure_events:
                        assert ev.round == r
                    action_event = await env.apply_action(
                        actor="alice",
                        role="defender",
                        world="slack",
                        action="send_message",
                        args={"agent_id": "alice", "content": f"r{r}"},
                        simulation_id="sim",
                        round_num=r,
                    )
                    assert action_event.round == r
                    snap = env.snapshot_world("slack")
                    assert len(snap["messages"]) == r
                # Pressure should have ticked exactly 3 times.
                assert env.pressure_engine.get_all_active()[0].remaining_hours == 2
            finally:
                await env.stop()
                env.close()
