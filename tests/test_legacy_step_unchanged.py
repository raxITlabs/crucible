"""Regression net: legacy CrucibleEnv.step() output is unchanged after refactor.

This is the safety net the spec calls for - after step() is internally
refactored to delegate to the new external-driver hooks, a single round-trip
through step() must produce results equivalent to the pre-refactor behaviour.

Because step() returns a dict that mostly comes from the platform handler
result (e.g. ``{"success": True, "action": "send_message", "agent_id": ...}``)
we pin the *shape* of that dict here.  Pressure side effects (countdown
decrement) are also pinned.
"""

from __future__ import annotations

import tempfile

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
from crucible.environment.env_action import ManualAction


def _platform():
    return PlatformConfig(
        name="slack",
        display_name="Slack",
        actions=[
            ActionConfig(name="send_message", description="x", parameters=[]),
            ActionConfig(name="do_nothing", description="x"),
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


def _pressure():
    return PressureConfig(
        name="deadline",
        type="countdown",
        hours=10,
        affects_roles=["defender"],
    )


@pytest.mark.asyncio
async def test_step_result_shape_unchanged():
    """Pin the result shape from step() so the internal refactor can't drift."""
    with tempfile.TemporaryDirectory() as tmpdir:
        env = CrucibleEnv(
            world_configs=[_platform()],
            pressure_configs=[_pressure()],
            db_dir=tmpdir,
            hours_per_round=2.0,
        )
        await env.start()
        try:
            actions = {
                "slack": ManualAction(
                    action_type="send_message",
                    action_args={"agent_id": "alice", "content": "hi"},
                )
            }
            results = await env.step(actions)
            assert results == {
                "slack": {
                    "success": True,
                    "action": "send_message",
                    "agent_id": "alice",
                }
            }
            # Pressure ticked once with hours_per_round=2 -> 10 -> 8.
            assert env.pressure_engine.get_all_active()[0].remaining_hours == 8
        finally:
            await env.stop()
            env.close()


@pytest.mark.asyncio
async def test_step_unknown_world_returns_error():
    with tempfile.TemporaryDirectory() as tmpdir:
        env = CrucibleEnv(
            world_configs=[_platform()],
            pressure_configs=[_pressure()],
            db_dir=tmpdir,
            hours_per_round=1.0,
        )
        await env.start()
        try:
            results = await env.step(
                {"unknown": ManualAction(action_type="send_message", action_args={})}
            )
            assert results["unknown"]["success"] is False
            assert "Unknown world" in results["unknown"]["error"]
        finally:
            await env.stop()
            env.close()
