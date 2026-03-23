"""CrucibleEnv - multi-world orchestrator for Crucible simulations."""

from __future__ import annotations

import asyncio
import os
from typing import Any

from crucible.config.platform_config import PlatformConfig
from crucible.config.pressure_config import PressureConfig
from crucible.environment.env_action import ManualAction, LLMAction
from crucible.platform.channel import Channel
from crucible.platform.configurable_platform import ConfigurablePlatform
from crucible.pressure.engine import PressureEngine


class CrucibleEnv:
    """Multi-world simulation orchestrator.

    Creates a PressureEngine and a ConfigurablePlatform + Channel per world
    config.  Provides async start/step/stop lifecycle and pressure text
    formatting.
    """

    def __init__(
        self,
        world_configs: list[PlatformConfig],
        pressure_configs: list[PressureConfig],
        db_dir: str,
        hours_per_round: float = 1.0,
        world_participants: dict[str, list[str]] | None = None,
    ) -> None:
        self.pressure_engine = PressureEngine(pressure_configs, hours_per_round)
        self._hours_per_round = hours_per_round

        self.worlds: dict[str, dict[str, Any]] = {}
        self._tasks: list[asyncio.Task] = []
        _participants = world_participants or {}

        for cfg in world_configs:
            channel = Channel()
            db_path = os.path.join(db_dir, f"{cfg.name}.db")
            platform = ConfigurablePlatform(
                platform_config=cfg,
                db_path=db_path,
                channel=channel,
            )
            self.worlds[cfg.name] = {
                "platform": platform,
                "channel": channel,
                "db_path": db_path,
                "participants": _participants.get(cfg.name, []),
            }

    async def start(self) -> None:
        """Start platform dispatch loops as background tasks."""
        for name, world in self.worlds.items():
            task = asyncio.create_task(world["platform"].running())
            self._tasks.append(task)

    async def step(self, actions: dict[str, ManualAction | LLMAction]) -> dict[str, Any]:
        """Execute one step: tick pressure, execute actions, return results."""
        self.pressure_engine.tick()

        results: dict[str, Any] = {}
        for world_name, action in actions.items():
            if world_name not in self.worlds:
                results[world_name] = {"success": False, "error": f"Unknown world: {world_name}"}
                continue

            channel = self.worlds[world_name]["channel"]

            if isinstance(action, ManualAction):
                action_info = {
                    "action": action.action_type,
                    **action.action_args,
                }
                msg_id = await channel.write_to_receive_queue(action_info)
                response = await channel.read_from_send_queue(msg_id)
                # response is (message_id, result_dict)
                results[world_name] = response[1]
            elif isinstance(action, LLMAction):
                # LLMAction is a placeholder - the harness handles LLM calls
                results[world_name] = {"success": True, "action": "llm_pending"}
            else:
                results[world_name] = {"success": False, "error": "Unknown action type"}

        return results

    async def stop(self) -> None:
        """Send exit to all platform channels and wait for tasks to complete."""
        for world in self.worlds.values():
            channel = world["channel"]
            msg_id = await channel.write_to_receive_queue({"action": "exit"})
            await channel.read_from_send_queue(msg_id)

        # Wait for all platform tasks to finish
        for task in self._tasks:
            try:
                await asyncio.wait_for(task, timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.cancel()
        self._tasks.clear()

    def close(self) -> None:
        """Close all DB connections (no-op since we use per-request connections)."""
        pass

    def get_pressure_text(self, role: str) -> str:
        """Return formatted pressure text for a given role."""
        return self.pressure_engine.format_for_prompt(role)

    def get_worlds_for_role(self, role: str) -> list[str]:
        """Return world names this role participates in.

        If a world has no participants list, all roles participate (backward compat).
        """
        return [
            name for name, world in self.worlds.items()
            if not world.get("participants") or role in world["participants"]
        ]
