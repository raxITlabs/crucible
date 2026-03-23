"""Config-driven SQLite schema loader."""

from __future__ import annotations

import sqlite3

from crucible.config.platform_config import SchemaConfig, SchemaTableConfig


def _build_create_table_sql(table: SchemaTableConfig) -> str:
    """Generate CREATE TABLE SQL from a SchemaTableConfig."""
    col_defs = []
    for col in table.columns:
        parts = [col.name, col.type]
        if col.primary_key:
            parts.append("PRIMARY KEY")
        if col.autoincrement:
            parts.append("AUTOINCREMENT")
        if not col.nullable and not col.primary_key:
            parts.append("NOT NULL")
        if col.unique:
            parts.append("UNIQUE")
        if col.default is not None:
            parts.append(f"DEFAULT {col.default!r}")
        if col.foreign_key:
            parts.append(f"REFERENCES {col.foreign_key}")
        col_defs.append(" ".join(parts))

    return f"CREATE TABLE IF NOT EXISTS {table.name} ({', '.join(col_defs)})"


def create_db_from_config(db_path: str, schema: SchemaConfig) -> None:
    """Create a SQLite database with tables defined by *schema*."""
    conn = sqlite3.connect(db_path)
    try:
        for table in schema.tables:
            sql = _build_create_table_sql(table)
            conn.execute(sql)
        conn.commit()
    finally:
        conn.close()
