"""Tests for the dynamic action method factory."""

import asyncio
import inspect
from unittest.mock import AsyncMock, MagicMock

import pytest

from crucible.config.platform_config import ActionConfig, ParamConfig
from crucible.actions.action_factory import build_action_method


@pytest.fixture
def send_message_config():
    return ActionConfig(
        name="send_message",
        description="Send a message to a channel",
        parameters=[
            ParamConfig(name="channel", type="string", description="Target channel"),
            ParamConfig(name="content", type="string", description="Message body"),
        ],
        category="communication",
    )


@pytest.fixture
def do_nothing_config():
    return ActionConfig(
        name="do_nothing",
        description="Take no action this round",
        parameters=[],
        category="meta",
    )


class TestActionFactory:
    def test_generates_callable(self, send_message_config):
        method = build_action_method(send_message_config)
        assert callable(method)
        assert asyncio.iscoroutinefunction(method)

    def test_correct_docstring(self, send_message_config):
        method = build_action_method(send_message_config)
        assert method.__doc__ == "Send a message to a channel"
        assert method.__name__ == "send_message"

    def test_correct_params(self, send_message_config):
        method = build_action_method(send_message_config)
        sig = inspect.signature(method)
        param_names = list(sig.parameters.keys())
        # 'self' + action params
        assert "self" in param_names
        assert "channel" in param_names
        assert "content" in param_names

    def test_no_params_action(self, do_nothing_config):
        method = build_action_method(do_nothing_config)
        sig = inspect.signature(method)
        param_names = list(sig.parameters.keys())
        assert param_names == ["self"]
        assert method.__name__ == "do_nothing"
