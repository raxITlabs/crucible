"""CrucibleEnv - multi-world orchestrator for Crucible simulations."""

from __future__ import annotations

import asyncio
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from crucible.config.platform_config import PlatformConfig
from crucible.config.pressure_config import PressureConfig
from crucible.environment.env_action import LLMAction, ManualAction
from crucible.events import ActionEvent, PressureEvent, Role
from crucible.platform.channel import Channel
from crucible.platform.configurable_platform import ConfigurablePlatform
from crucible.pressure.engine import PressureEngine


class CrucibleEnv:
    """Multi-world simulation orchestrator.

    Creates a PressureEngine and a ConfigurablePlatform + Channel per world
    config.  Provides async start/step/stop lifecycle and pressure text
    formatting.

    External-driver hooks (``tick_pressure`` / ``apply_action`` /
    ``snapshot_world``) let an outside orchestrator drive a round in
    phase-by-phase.  ``step()`` continues to drive a complete round in one
    call for legacy callers and is now implemented on top of those hooks.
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
        self._step_round_counter = 0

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

    async def step(
        self, actions: dict[str, ManualAction | LLMAction]
    ) -> dict[str, Any]:
        """Execute one step: tick pressure, execute actions, return results.

        Internally this is now a thin orchestration over
        :meth:`tick_pressure` and the same dispatch loop
        :meth:`apply_action` uses.  The return shape matches the legacy
        contract: ``{world_name: handler_result_dict}``.
        """
        self._step_round_counter += 1
        await self.tick_pressure(round_num=self._step_round_counter)

        results: dict[str, Any] = {}
        for world_name, action in actions.items():
            if world_name not in self.worlds:
                results[world_name] = {
                    "success": False,
                    "error": f"Unknown world: {world_name}",
                }
                continue

            if isinstance(action, ManualAction):
                results[world_name] = await self._dispatch_to_world(
                    world_name=world_name,
                    action_name=action.action_type,
                    args=action.action_args,
                )
            elif isinstance(action, LLMAction):
                # LLMAction is a placeholder - the harness handles LLM calls
                results[world_name] = {"success": True, "action": "llm_pending"}
            else:
                results[world_name] = {
                    "success": False,
                    "error": "Unknown action type",
                }

        return results

    async def tick_pressure(self, round_num: int) -> list[PressureEvent]:
        """Advance pressure for one round and return any transition events.

        Stateless with respect to world dispatch - this advances only the
        :class:`PressureEngine`, not any world's clock or queue.
        """
        return self.pressure_engine.tick_events(round_num=round_num)

    async def apply_action(
        self,
        actor: str,
        role: Role,
        world: str,
        action: str,
        args: dict[str, Any],
        simulation_id: str,
        round_num: int,
    ) -> ActionEvent:
        """Apply one persona's action to one world and return an
        :class:`ActionEvent` containing the handler result.

        Does not advance pressure or any round counter - the caller drives
        phase ordering.
        """
        if world not in self.worlds:
            raise KeyError(f"Unknown world: {world}")

        result = await self._dispatch_to_world(
            world_name=world,
            action_name=action,
            args=args,
            actor=actor,
        )
        return ActionEvent(
            round=round_num,
            timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            simulation_id=simulation_id,
            agent=actor,
            role=role,
            world=world,
            action=action,
            args=dict(args),
            result=result,
        )

    def snapshot_world(self, world: str) -> dict[str, list[dict[str, Any]]]:
        """Return a read-only copy of the observable state of *world*.

        The result maps each table name to a list of row-dicts.  Mutating
        the returned structure does not affect the underlying SQLite store.
        """
        if world not in self.worlds:
            raise KeyError(f"Unknown world: {world}")

        platform: ConfigurablePlatform = self.worlds[world]["platform"]
        db_path: str = self.worlds[world]["db_path"]

        snapshot: dict[str, list[dict[str, Any]]] = {}
        if not platform._tables:
            return snapshot

        conn = sqlite3.connect(db_path)
        try:
            conn.row_factory = sqlite3.Row
            for table in platform._tables:
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                snapshot[table] = [dict(row) for row in rows]
        finally:
            conn.close()
        return snapshot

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
            name
            for name, world in self.worlds.items()
            if not world.get("participants") or role in world["participants"]
        ]

    async def _dispatch_to_world(
        self,
        world_name: str,
        action_name: str,
        args: dict[str, Any],
        actor: str | None = None,
    ) -> dict[str, Any]:
        """Push an action through the world's channel and await its result."""
        channel = self.worlds[world_name]["channel"]
        action_info: dict[str, Any] = {"action": action_name, **args}
        if actor is not None:
            # Thread the acting persona through so write handlers persist it and
            # observations can attribute each message to its author.
            action_info["agent_id"] = actor
        msg_id = await channel.write_to_receive_queue(action_info)
        response = await channel.read_from_send_queue(msg_id)
        return response[1]
