"""Tests for the DynamicAction class."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crucible.config.platform_config import (
    ActionConfig,
    ParamConfig,
    PlatformConfig,
)
from crucible.actions.dynamic_action import DynamicAction
from crucible.platform.channel import Channel


@pytest.fixture
def platform_config():
    return PlatformConfig(
        name="test_platform",
        display_name="Test Platform",
        actions=[
            ActionConfig(
                name="send_message",
                description="Send a message",
                parameters=[
                    ParamConfig(name="channel", type="string", description="Channel"),
                    ParamConfig(name="content", type="string", description="Content"),
                ],
            ),
            ActionConfig(
                name="do_nothing",
                description="Take no action",
                parameters=[],
            ),
        ],
    )


class TestDynamicAction:
    def test_has_methods(self, platform_config):
        channel = Channel()
        da = DynamicAction(agent_id="agent_1", channel=channel, platform_config=platform_config)
        assert hasattr(da, "send_message")
        assert hasattr(da, "do_nothing")
        assert callable(da.send_message)
        assert callable(da.do_nothing)

    def test_get_action_names(self, platform_config):
        channel = Channel()
        da = DynamicAction(agent_id="agent_1", channel=channel, platform_config=platform_config)
        names = da.get_action_names()
        assert "send_message" in names
        assert "do_nothing" in names
        assert len(names) == 2

    @pytest.mark.asyncio
    async def test_perform_action_sends_to_channel(self, platform_config):
        channel = Channel()
        da = DynamicAction(agent_id="agent_1", channel=channel, platform_config=platform_config)

        # Simulate platform responding in background
        async def mock_platform():
            msg_id, action_info = await channel.receive_from()
            await channel.send_to((msg_id, {"status": "ok", "action": action_info}))

        task = asyncio.create_task(mock_platform())

        message = {"action": "send_message", "channel": "#general", "content": "hi"}
        result = await da.perform_action(message, "send_message")

        await task
        assert result[1]["status"] == "ok"
