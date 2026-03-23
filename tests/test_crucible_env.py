"""Tests for CrucibleEnv multi-world orchestrator."""

import asyncio
import tempfile
import os

import pytest

from crucible.config.platform_config import ActionConfig, PlatformConfig, SchemaConfig, SchemaTableConfig, SchemaColumnConfig
from crucible.config.pressure_config import PressureConfig
from crucible.environment.env import CrucibleEnv
from crucible.environment.env_action import ManualAction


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
            ActionConfig(
                name="do_nothing",
                description="Do nothing",
            ),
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


def _make_pressure_config():
    return PressureConfig(
        name="deadline",
        type="countdown",
        hours=10,
        affects_roles=["analyst"],
    )


class TestCrucibleEnv:
    def test_env_creates_with_worlds_and_pressure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            assert "slack" in env.worlds
            assert env.pressure_engine is not None
            env.close()

    @pytest.mark.asyncio
    async def test_step_executes_manual_action_and_ticks_pressure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=2.0,
            )
            await env.start()
            try:
                actions = {
                    "slack": ManualAction(
                        action_type="send_message",
                        action_args={"agent_id": "agent1", "content": "hello"},
                    )
                }
                results = await asyncio.wait_for(env.step(actions), timeout=5.0)
                assert "slack" in results
                assert results["slack"]["success"] is True

                # Pressure should have ticked once
                active = env.pressure_engine.get_all_active()
                assert active[0].remaining_hours == 8  # 10 - 2
            finally:
                await env.stop()
                env.close()

    def test_pressure_text_works(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env = CrucibleEnv(
                world_configs=[_make_platform_config("slack")],
                pressure_configs=[_make_pressure_config()],
                db_dir=tmpdir,
                hours_per_round=1.0,
            )
            text = env.get_pressure_text("analyst")
            assert "deadline" in text
            env.close()
