"""Tests for config-driven SQLite schema loader."""

import sqlite3

import pytest

from crucible.config.platform_config import SchemaColumnConfig, SchemaConfig, SchemaTableConfig
from crucible.platform.schema_loader import create_db_from_config


@pytest.fixture
def sample_schema():
    return SchemaConfig(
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
                    SchemaColumnConfig(name="author", type="TEXT", nullable=False),
                    SchemaColumnConfig(name="content", type="TEXT"),
                    SchemaColumnConfig(name="channel", type="TEXT"),
                    SchemaColumnConfig(name="created_at", type="TEXT"),
                ],
            ),
            SchemaTableConfig(
                name="reactions",
                columns=[
                    SchemaColumnConfig(
                        name="id",
                        type="INTEGER",
                        primary_key=True,
                        autoincrement=True,
                        nullable=False,
                    ),
                    SchemaColumnConfig(name="message_id", type="INTEGER"),
                    SchemaColumnConfig(name="emoji", type="TEXT"),
                    SchemaColumnConfig(name="user_id", type="TEXT"),
                ],
            ),
        ]
    )


class TestSchemaLoader:
    def test_creates_tables(self, tmp_path, sample_schema):
        db_path = str(tmp_path / "test.db")
        create_db_from_config(db_path, sample_schema)

        conn = sqlite3.connect(db_path)
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()

        assert "messages" in tables
        assert "reactions" in tables

    def test_correct_columns(self, tmp_path, sample_schema):
        db_path = str(tmp_path / "test.db")
        create_db_from_config(db_path, sample_schema)

        conn = sqlite3.connect(db_path)
        cursor = conn.execute("PRAGMA table_info(messages)")
        columns = {row[1]: row[2] for row in cursor.fetchall()}
        conn.close()

        assert "id" in columns
        assert "author" in columns
        assert "content" in columns
        assert columns["id"] == "INTEGER"
        assert columns["author"] == "TEXT"

    def test_insert_and_query(self, tmp_path, sample_schema):
        db_path = str(tmp_path / "test.db")
        create_db_from_config(db_path, sample_schema)

        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO messages (author, content, channel) VALUES (?, ?, ?)",
            ("alice", "hello world", "#general"),
        )
        conn.commit()

        cursor = conn.execute("SELECT author, content FROM messages WHERE id = 1")
        row = cursor.fetchone()
        conn.close()

        assert row == ("alice", "hello world")
