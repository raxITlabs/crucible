"""DynamicAction - runtime action interface for agents."""

from __future__ import annotations

from typing import Any

from crucible.actions.action_factory import build_action_method
from crucible.config.platform_config import PlatformConfig
from crucible.platform.channel import Channel


class DynamicAction:
    """Provides dynamically-generated action methods for an agent.

    Each action defined in *platform_config* is attached as a bound async
    method.  Calling the method writes the action to the *channel* and waits
    for the platform's response.
    """

    def __init__(
        self,
        agent_id: str,
        channel: Channel,
        platform_config: PlatformConfig,
    ) -> None:
        self.agent_id = agent_id
        self.channel = channel
        self.platform_config = platform_config
        self._action_names: list[str] = []

        for action_cfg in platform_config.actions:
            method = build_action_method(action_cfg)
            # Bind the method to this instance
            import types

            setattr(self, action_cfg.name, types.MethodType(method, self))
            self._action_names.append(action_cfg.name)

    def get_action_names(self) -> list[str]:
        """Return the list of available action names."""
        return list(self._action_names)

    async def perform_action(self, message: dict[str, Any], action_name: str) -> Any:
        """Write *message* to the channel and wait for the platform response."""
        action_info = {
            "agent_id": self.agent_id,
            **message,
        }
        message_id = await self.channel.write_to_receive_queue(action_info)
        response = await self.channel.read_from_send_queue(message_id)
        return response
