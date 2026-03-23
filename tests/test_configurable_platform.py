"""Tests for ConfigurablePlatform."""

import asyncio
import sqlite3

import pytest

from crucible.config.platform_config import (
    ActionConfig,
    ParamConfig,
    PlatformConfig,
    SchemaColumnConfig,
    SchemaConfig,
    SchemaTableConfig,
)
from crucible.platform.channel import Channel
from crucible.platform.configurable_platform import ConfigurablePlatform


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
                category="communication",
            ),
            ActionConfig(
                name="do_nothing",
                description="Take no action",
                parameters=[],
                category="meta",
            ),
        ],
        schema=SchemaConfig(
            tables=[
                SchemaTableConfig(
                    name="messages",
                    columns=[
                        SchemaColumnConfig(
                            name="id",
                            type="INTEGER",
                            primary_key=True,
                            autoincrement=True,
                            nullable=False,
                        ),
                        SchemaColumnConfig(name="agent_id", type="TEXT"),
                        SchemaColumnConfig(name="channel", type="TEXT"),
                        SchemaColumnConfig(name="content", type="TEXT"),
                        SchemaColumnConfig(name="created_at", type="TEXT"),
                    ],
                ),
                SchemaTableConfig(
                    name="trace",
                    columns=[
                        SchemaColumnConfig(
                            name="id",
                            type="INTEGER",
                            primary_key=True,
                            autoincrement=True,
                            nullable=False,
                        ),
                        SchemaColumnConfig(name="agent_id", type="TEXT"),
                        SchemaColumnConfig(name="action", type="TEXT"),
                        SchemaColumnConfig(name="payload", type="TEXT"),
                        SchemaColumnConfig(name="created_at", type="TEXT"),
                    ],
                ),
            ]
        ),
    )


class TestConfigurablePlatform:
    def test_creates_db(self, tmp_path, platform_config):
        db_path = str(tmp_path / "platform.db")
        channel = Channel()
        platform = ConfigurablePlatform(platform_config, db_path, channel)

        conn = sqlite3.connect(db_path)
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()

        assert "messages" in tables
        assert "trace" in tables

    def test_has_handlers(self, tmp_path, platform_config):
        db_path = str(tmp_path / "platform.db")
        channel = Channel()
        platform = ConfigurablePlatform(platform_config, db_path, channel)

        assert hasattr(platform, "send_message")
        assert hasattr(platform, "do_nothing")

    @pytest.mark.asyncio
    async def test_handle_send_message_inserts(self, tmp_path, platform_config):
        db_path = str(tmp_path / "platform.db")
        channel = Channel()
        platform = ConfigurablePlatform(platform_config, db_path, channel)

        result = await platform.send_message(
            agent_id="agent_1",
            channel="#general",
            content="hello world",
        )

        assert result["success"] is True

        conn = sqlite3.connect(db_path)
        cursor = conn.execute("SELECT agent_id, content FROM messages")
        row = cursor.fetchone()
        conn.close()

        assert row[0] == "agent_1"
        assert row[1] == "hello world"

    @pytest.mark.asyncio
    async def test_do_nothing_works(self, tmp_path, platform_config):
        db_path = str(tmp_path / "platform.db")
        channel = Channel()
        platform = ConfigurablePlatform(platform_config, db_path, channel)

        result = await platform.do_nothing(agent_id="agent_1")

        assert result["success"] is True
        assert result["action"] == "do_nothing"

        # Verify trace was recorded
        conn = sqlite3.connect(db_path)
        cursor = conn.execute("SELECT action FROM trace WHERE agent_id = ?", ("agent_1",))
        row = cursor.fetchone()
        conn.close()

        assert row[0] == "do_nothing"


class TestConfigurablePlatformIntegration:
    """Full roundtrip: start platform running(), send actions via channel, get responses."""

    @pytest.mark.asyncio
    async def test_full_action_roundtrip(self, tmp_path, platform_config):
        db_path = str(tmp_path / "integration.db")
        channel = Channel()
        platform = ConfigurablePlatform(platform_config, db_path, channel)

        # Start platform dispatch loop in background
        platform_task = asyncio.create_task(platform.running())

        # Send a send_message action
        msg_id_1 = await channel.write_to_receive_queue(
            {
                "agent_id": "agent_1",
                "action": "send_message",
                "channel": "#incident",
                "content": "We have a breach!",
            }
        )
        response_1 = await channel.read_from_send_queue(msg_id_1)
        assert response_1[1]["success"] is True
        assert response_1[1]["action"] == "send_message"

        # Send a do_nothing action
        msg_id_2 = await channel.write_to_receive_queue(
            {
                "agent_id": "agent_2",
                "action": "do_nothing",
            }
        )
        response_2 = await channel.read_from_send_queue(msg_id_2)
        assert response_2[1]["success"] is True
        assert response_2[1]["action"] == "do_nothing"

        # Send exit to stop the loop
        msg_id_exit = await channel.write_to_receive_queue(
            {
                "agent_id": "agent_1",
                "action": "exit",
            }
        )
        response_exit = await channel.read_from_send_queue(msg_id_exit)
        assert response_exit[1]["success"] is True
        assert response_exit[1]["action"] == "exit"

        # Wait for the platform task to complete
        await platform_task

        # Verify data persisted in DB
        conn = sqlite3.connect(db_path)
        cursor = conn.execute("SELECT agent_id, content FROM messages")
        row = cursor.fetchone()
        assert row[0] == "agent_1"
        assert row[1] == "We have a breach!"

        cursor = conn.execute("SELECT COUNT(*) FROM trace")
        trace_count = cursor.fetchone()[0]
        conn.close()

        # Two actions (send_message + do_nothing) should have traces
        assert trace_count == 2
