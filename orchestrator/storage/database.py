from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite


class DatabaseManager:
    """
    Manages async SQLite connections hardened with Write-Ahead Logging (WAL),
    synchronous=FULL durability, and strict foreign-key integrity.
    """

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path.resolve()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = asyncio.Lock()

    @property
    def db_path(self) -> Path:
        return self._db_path

    async def _configure_connection(self, conn: aiosqlite.Connection) -> None:
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA journal_mode = WAL;")
        await conn.execute("PRAGMA synchronous = FULL;")
        await conn.execute("PRAGMA foreign_keys = ON;")
        await conn.execute("PRAGMA busy_timeout = 5000;")

    @asynccontextmanager
    async def read_connection(self) -> AsyncIterator[aiosqlite.Connection]:
        conn = await aiosqlite.connect(self._db_path)
        try:
            await self._configure_connection(conn)
            yield conn
        finally:
            await conn.close()

    @asynccontextmanager
    async def write_transaction(self) -> AsyncIterator[aiosqlite.Connection]:
        async with self._write_lock:
            conn = await aiosqlite.connect(self._db_path)
            try:
                await self._configure_connection(conn)
                await conn.execute("BEGIN IMMEDIATE;")
                yield conn
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
            finally:
                await conn.close()

    async def initialize(self) -> None:
        """Create schema tables, indexes, and default MP1501 / OP-CR-SDC targets."""
        async with self.write_transaction() as conn:
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS streams (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    video_path TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    target_fps INTEGER NOT NULL DEFAULT 30,
                    gop_seconds REAL NOT NULL DEFAULT 1.0,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS panel_targets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    panel_model TEXT NOT NULL,
                    reader_port INTEGER NOT NULL DEFAULT 1,
                    protocol TEXT NOT NULL DEFAULT 'WIEGAND',
                    hardware_channel INTEGER NOT NULL DEFAULT 1,
                    osdp_address INTEGER NOT NULL DEFAULT 0,
                    pulse_width_us INTEGER NOT NULL DEFAULT 50,
                    pulse_interval_us INTEGER NOT NULL DEFAULT 1000,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scheduled_events (
                    id TEXT PRIMARY KEY,
                    stream_id TEXT NOT NULL,
                    panel_target_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    trigger_pts_ms INTEGER NOT NULL,
                    latency_offset_ms INTEGER NOT NULL DEFAULT 0,
                    credential_format TEXT NOT NULL,
                    facility_code INTEGER NOT NULL DEFAULT 0,
                    card_number INTEGER NOT NULL DEFAULT 0,
                    raw_hex TEXT,
                    loop_interval INTEGER NOT NULL DEFAULT 1,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (stream_id) REFERENCES streams(id) ON DELETE CASCADE,
                    FOREIGN KEY (panel_target_id) REFERENCES panel_targets(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_events_stream_pts
                    ON scheduled_events(stream_id, trigger_pts_ms);

                CREATE TABLE IF NOT EXISTS trigger_audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT,
                    stream_slug TEXT NOT NULL,
                    panel_target_name TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    credential_summary TEXT NOT NULL,
                    pts_ms INTEGER NOT NULL,
                    loop_index INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    fired_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_audit_fired_at
                    ON trigger_audit_log(fired_at DESC);
                """
            )

            cursor = await conn.execute("SELECT COUNT(*) AS cnt FROM panel_targets;")
            row = await cursor.fetchone()
            if row is not None and int(row["cnt"]) == 0:
                await conn.executemany(
                    """
                    INSERT INTO panel_targets (
                        id, name, panel_model, reader_port, protocol,
                        hardware_channel, osdp_address, pulse_width_us, pulse_interval_us, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'));
                    """,
                    [
                        (
                            "target-mp1501-p1",
                            "Mercury MP1501 - Reader Port 1 (Wiegand)",
                            "MERCURY_MP1501",
                            1,
                            "WIEGAND",
                            1,
                            0,
                            50,
                            1000,
                        ),
                        (
                            "target-mp1501-p2",
                            "Mercury MP1501 - Reader Port 2 (Wiegand)",
                            "MERCURY_MP1501",
                            2,
                            "WIEGAND",
                            2,
                            0,
                            50,
                            1000,
                        ),
                        (
                            "target-opcrsdc-r1",
                            "Avigilon OP-CR-SDC - Reader 1 (Wiegand)",
                            "AVIGILON_OP_CR_SDC",
                            1,
                            "WIEGAND",
                            3,
                            0,
                            50,
                            1000,
                        ),
                    ],
                )

    async def integrity_check(self) -> str:
        """Run SQLite PRAGMA integrity_check and return the status string."""
        async with self.read_connection() as conn:
            cursor = await conn.execute("PRAGMA integrity_check;")
            row = await cursor.fetchone()
            return str(row[0]) if row is not None else "error"
