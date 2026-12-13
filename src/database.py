"""Transactional player storage for SQLite and pooled PostgreSQL connections."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg_pool import ConnectionPool

_TABLES = (
    "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS team_sessions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS active_checkins (user_id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS buddy_connections (
        user_id TEXT NOT NULL, buddy_id TEXT NOT NULL, PRIMARY KEY (user_id, buddy_id)
    )""",
)

_PG_SCOPE = """CREATE TABLE IF NOT EXISTS app_scope (
    id INTEGER PRIMARY KEY, scope TEXT NOT NULL, revision BIGINT DEFAULT 0
)"""


def _initialize_postgres(connection: psycopg.Connection) -> None:
    # Even CREATE ... IF NOT EXISTS checks CREATE privileges on PostgreSQL.
    # A runtime role can use tables provisioned separately by the owner.
    exists, can_create = connection.execute(
        "SELECT to_regnamespace('rally_rep') IS NOT NULL, "
        "has_schema_privilege(to_regnamespace('rally_rep'), 'CREATE')"
    ).fetchone()
    if not exists:
        connection.execute("CREATE SCHEMA IF NOT EXISTS rally_rep")
    elif not can_create:
        return
    for statement in (_PG_SCOPE, *_TABLES):
        connection.execute(statement)


def postgres_pool(url: str) -> ConnectionPool:
    """Release idle connections so that Neon can suspend its compute."""
    if not url.startswith(("postgresql://", "postgres://")):
        raise ValueError("DATABASE_URL must be a PostgreSQL connection string.")
    try:
        options = conninfo_to_dict(url)
    except psycopg.ProgrammingError:
        raise ValueError("Invalid PostgreSQL connection string.") from None
    host = options.get("host", "")
    if not host:
        raise ValueError("DATABASE_URL requires a host.")
    if not host.startswith("/") and host not in {"localhost", "127.0.0.1", "::1"}:
        if options.get("sslmode", "require") not in {"require", "verify-ca", "verify-full"}:
            raise ValueError("Remote PostgreSQL connections require TLS.")
        options.setdefault("sslmode", "require")
    return ConnectionPool(
        kwargs={**options, "prepare_threshold": None, "connect_timeout": 10},
        open=True, min_size=0, max_size=1, max_idle=60, timeout=15,
        check=ConnectionPool.check_connection,
    )


class PlayerDatabase:
    """SQL shared across the two backends. The store lock serializes this connection."""

    def __init__(self, path: str | Path | None, url: str | None, scope: str):
        self.pool = postgres_pool(url) if url is not None else None
        self._sqlite = None if self.pool else sqlite3.connect(
            str(path) if path is not None else ":memory:", check_same_thread=False,
        )
        self._pg: psycopg.Connection | None = None
        try:
            with self.transaction():
                if self._pg:
                    _initialize_postgres(self._pg)
                else:
                    # Unmarked SQLite files from the first release only held demo data.
                    legacy = self.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'")
                    self.execute("CREATE TABLE IF NOT EXISTS app_scope (id INTEGER PRIMARY KEY, scope TEXT NOT NULL)")
                    if legacy.fetchone():
                        self.execute("INSERT INTO app_scope VALUES (1, 'demo') ON CONFLICT DO NOTHING")
                self.execute("INSERT INTO app_scope (id, scope) VALUES (1, ?) ON CONFLICT DO NOTHING", (scope,))
                if self.execute("SELECT scope FROM app_scope WHERE id=1").fetchone()[0] != scope:
                    raise RuntimeError("This database belongs to a different app mode or Firebase project.")
                if self._sqlite is not None:
                    for statement in _TABLES:
                        self.execute(statement)
        except BaseException:
            self.close()
            raise

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self.changed = False
        if self._sqlite is not None:
            with self._sqlite:
                yield
            return
        assert self.pool is not None
        with self.pool.connection() as connection:
            try:
                self._pg = connection
                # Transaction-local settings are compatible with Neon's pooled endpoint.
                connection.execute("SET LOCAL search_path TO rally_rep")
                yield
            finally:
                self._pg = None

    def execute(self, statement: str, values: tuple = ()):
        # Statements are constants in the store. All player values stay bound parameters.
        if self._sqlite is not None:
            return self._sqlite.execute(statement, values)
        assert self._pg is not None
        result = self._pg.execute(statement.replace("?", "%s"), values)
        if result.description is None and result.rowcount > 0:
            self.changed = True
        return result

    def executemany(self, statement: str, rows) -> None:
        if self._sqlite is not None:
            self._sqlite.executemany(statement, rows)
            return
        assert self._pg is not None
        with self._pg.cursor() as cursor:
            cursor.executemany(statement.replace("?", "%s"), rows)
            self.changed |= cursor.rowcount > 0

    def close(self) -> None:
        if self._sqlite is not None:
            self._sqlite.close()
        if self.pool is not None:
            self.pool.close()
