"""ConfigurablePlatform - config-driven simulation platform."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

from crucible.config.platform_config import ActionConfig, PlatformConfig
from crucible.platform.channel import Channel
from crucible.platform.schema_loader import create_db_from_config

logger = logging.getLogger("crucible.platform")


# Mapping from action name to the table it should insert into.
# Convention: the table name is derived from the action name category.
# For "send_message" -> "messages", "send_email" -> "emails", etc.
_ACTION_TABLE_MAP: dict[str, str] = {
    "send_message": "messages",
    "reply_in_thread": "messages",
    "mention_user": "messages",
    "send_email": "emails",
    "react": "reactions",
    "create_channel": "channels",
}


def _guess_table_for_action(action_name: str, available_tables: list[str]) -> str | None:
    """Try to find a matching table for an action name."""
    # Explicit mapping first
    if action_name in _ACTION_TABLE_MAP:
        table = _ACTION_TABLE_MAP[action_name]
        if table in available_tables:
            return table
    # Convention: pluralise the last word of the action name
    parts = action_name.split("_")
    for candidate in [
        "_".join(parts),
        parts[-1] + "s",
        parts[-1] + "es",
    ]:
        if candidate in available_tables:
            return candidate
    return None


class ConfigurablePlatform:
    """A simulation platform whose behaviour is entirely driven by config.

    The platform:
    - Creates a SQLite DB from the schema in *platform_config*.
    - Dynamically attaches handler methods for every configured action.
    - Runs a dispatch loop (:meth:`running`) that reads from *channel*
      and calls the matching handler via ``getattr``.
    """

    def __init__(
        self,
        platform_config: PlatformConfig,
        db_path: str,
        channel: Channel,
    ) -> None:
        self.config = platform_config
        self.db_path = db_path
        self.channel = channel

        # Build DB from schema if provided
        if platform_config.schema:
            create_db_from_config(db_path, platform_config.schema)
            self._tables = [t.name for t in platform_config.schema.tables]
            self._table_columns: dict[str, list[str]] = {
                t.name: [c.name for c in t.columns] for t in platform_config.schema.tables
            }
        else:
            self._tables = []
            self._table_columns = {}

        # Attach handler methods for each action
        for action_cfg in platform_config.actions:
            if action_cfg.name == "do_nothing":
                # Special handler
                continue
            handler = self._make_handler(action_cfg)
            setattr(self, action_cfg.name, handler)

    def _make_handler(self, action_cfg: ActionConfig):
        """Create an async handler that INSERTs into the appropriate table."""
        table = _guess_table_for_action(action_cfg.name, self._tables)
        param_names = [p.name for p in action_cfg.parameters]

        async def handler(agent_id: str, **kwargs: Any) -> dict[str, Any]:
            now = datetime.now(timezone.utc).isoformat()

            if table and table in self._table_columns:
                # Build INSERT from kwargs + agent_id
                cols_available = self._table_columns[table]
                insert_data: dict[str, Any] = {"agent_id": agent_id}
                for key, val in kwargs.items():
                    if key in cols_available:
                        insert_data[key] = val
                if "created_at" in cols_available:
                    insert_data["created_at"] = now

                col_names = list(insert_data.keys())
                placeholders = ", ".join("?" for _ in col_names)
                sql = f"INSERT INTO {table} ({', '.join(col_names)}) VALUES ({placeholders})"

                conn = sqlite3.connect(self.db_path)
                try:
                    conn.execute(sql, list(insert_data.values()))
                    conn.commit()
                finally:
                    conn.close()

            # Record trace
            await self._record_trace(agent_id, action_cfg.name, kwargs)

            return {
                "success": True,
                "action": action_cfg.name,
                "agent_id": agent_id,
            }

        handler.__name__ = action_cfg.name
        handler.__qualname__ = f"ConfigurablePlatform.{action_cfg.name}"
        return handler

    async def do_nothing(self, agent_id: str, **kwargs: Any) -> dict[str, Any]:
        """Handler for the do_nothing action - just records trace."""
        await self._record_trace(agent_id, "do_nothing", kwargs)
        return {
            "success": True,
            "action": "do_nothing",
            "agent_id": agent_id,
        }

    async def _record_trace(
        self, agent_id: str, action: str, payload: dict[str, Any]
    ) -> None:
        """Write an audit record to the trace table (if it exists)."""
        if "trace" not in self._tables:
            return
        now = datetime.now(timezone.utc).isoformat()
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO trace (agent_id, action, payload, created_at) VALUES (?, ?, ?, ?)",
                (agent_id, action, json.dumps(payload), now),
            )
            conn.commit()
        finally:
            conn.close()

    def available_actions(self) -> list[str]:
        """All action names this platform services — write actions plus
        observation (read) actions. The single source of truth a tool surface
        should validate against."""
        return [a.name for a in self.config.actions] + list(
            self.config.observation_actions or []
        )

    def _observe(self, observation_action: str, *, agent_id: str, **kwargs: Any) -> dict[str, Any]:
        """Serve a read-only observation action from persisted world state.

        Picks the world's feed table (``messages``/``emails``, else the first
        non-trace table), optionally filters by ``channel``, and returns both a
        human-readable ``observation`` string and the raw ``rows``.
        """
        feed: str | None = None
        for candidate in ("messages", "emails"):
            if candidate in self._tables:
                feed = candidate
                break
        if feed is None:
            feed = next((t for t in self._tables if t != "trace"), None)

        rows: list[dict[str, Any]] = []
        if feed:
            cols = self._table_columns.get(feed, [])
            query = f"SELECT * FROM {feed}"
            params: list[Any] = []
            channel = kwargs.get("channel")
            if channel and "channel" in cols:
                query += " WHERE channel = ?"
                params.append(channel)
            query += " ORDER BY rowid DESC LIMIT 50"

            conn = sqlite3.connect(self.db_path)
            try:
                conn.row_factory = sqlite3.Row
                rows = [dict(r) for r in conn.execute(query, params).fetchall()]
            finally:
                conn.close()
            rows.reverse()  # chronological order

        return {
            "success": True,
            "action": observation_action,
            "agent_id": agent_id,
            "observation": self._render_observation(rows, kwargs),
            "rows": rows,
            "count": len(rows),
        }

    @staticmethod
    def _render_observation(rows: list[dict[str, Any]], kwargs: dict[str, Any]) -> str:
        """Render observation rows into a compact, LLM-readable transcript."""
        where = kwargs.get("channel") or "inbox"
        if not rows:
            return f"(no messages in {where} yet)"
        lines = []
        for r in rows:
            who = r.get("agent_id") or r.get("author") or r.get("sender") or "?"
            when = r.get("created_at") or r.get("timestamp") or ""
            text = r.get("content") or r.get("body") or r.get("subject") or ""
            lines.append(f"[{when}] {who}: {text}")
        return "\n".join(lines)

    async def running(self) -> None:
        """Dispatch loop: read actions from channel, call handler, respond.

        Uses the getattr pattern from OASIS.  An action with name ``"exit"``
        (or ``"[exit]"``) stops the loop.
        """
        while True:
            message_id, action_info = await self.channel.receive_from()

            action_name = action_info.get("action", "do_nothing")
            agent_id = action_info.get("agent_id", "unknown")

            # Exit sentinel
            if action_name in ("exit", "[exit]"):
                await self.channel.send_to(
                    (message_id, {"success": True, "action": "exit"})
                )
                break

            # Build kwargs from action_info (exclude meta keys)
            kwargs = {
                k: v
                for k, v in action_info.items()
                if k not in ("action", "agent_id")
            }

            handler = getattr(self, action_name, None)
            if handler is None:
                # Observation actions (e.g. read_channel, check_inbox) are READS,
                # not writes — they have no INSERT handler. Serve them from the
                # persisted world state instead of failing with "Unknown action".
                if action_name in (self.config.observation_actions or []):
                    result = self._observe(action_name, agent_id=agent_id, **kwargs)
                    await self.channel.send_to((message_id, result))
                    continue
                # Genuinely unknown: surface it loudly so contract drift between
                # the tool surface and the engine can't fail silently.
                logger.warning(
                    "Unknown action '%s' on platform '%s' (valid: %s)",
                    action_name,
                    self.config.name,
                    self.available_actions(),
                )
                await self.channel.send_to(
                    (
                        message_id,
                        {
                            "success": False,
                            "error": f"Unknown action: {action_name}",
                            "valid_actions": self.available_actions(),
                        },
                    )
                )
                continue

            result = await handler(agent_id=agent_id, **kwargs)
            await self.channel.send_to((message_id, result))
