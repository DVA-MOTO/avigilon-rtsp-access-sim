from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

import aiosqlite

from orchestrator.storage.database import DatabaseManager
from orchestrator.storage.models import (
    CredentialFormat,
    PanelModel,
    PanelTargetConfig,
    PanelTargetCreate,
    PanelTargetUpdate,
    ReaderProtocol,
    ScenarioBundle,
    ScheduledEventConfig,
    ScheduledEventCreate,
    ScheduledEventUpdate,
    StreamConfig,
    StreamCreate,
    StreamUpdate,
    TriggerAuditRecord,
)

ChangeCallback = Callable[[], Awaitable[None]]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SimulatorRepository:
    """Unified transactional data-access layer with hot-reload callback notification."""

    def __init__(self, db: DatabaseManager, on_config_changed: ChangeCallback | None = None) -> None:
        self._db = db
        self._on_config_changed = on_config_changed

    def set_change_callback(self, callback: ChangeCallback | None) -> None:
        self._on_config_changed = callback

    async def _notify_changed(self) -> None:
        if self._on_config_changed is not None:
            await self._on_config_changed()

    @staticmethod
    def _row_to_stream(row: aiosqlite.Row) -> StreamConfig:
        return StreamConfig(
            id=str(row["id"]),
            slug=str(row["slug"]),
            name=str(row["name"]),
            video_path=str(row["video_path"]),
            duration_ms=int(row["duration_ms"]),
            target_fps=int(row["target_fps"]),
            gop_seconds=float(row["gop_seconds"]),
            enabled=bool(row["enabled"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    async def list_streams(self) -> list[StreamConfig]:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute("SELECT * FROM streams ORDER BY created_at ASC;")
            rows = await cursor.fetchall()
            return [self._row_to_stream(r) for r in rows]

    async def get_stream(self, stream_id: str) -> StreamConfig | None:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute("SELECT * FROM streams WHERE id = ?;", (stream_id,))
            row = await cursor.fetchone()
            return self._row_to_stream(row) if row is not None else None

    async def create_stream(self, payload: StreamCreate, duration_ms: int = 0) -> StreamConfig:
        stream = StreamConfig(**payload.model_dump(), duration_ms=duration_ms)
        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                INSERT INTO streams (
                    id, slug, name, video_path, duration_ms, target_fps,
                    gop_seconds, enabled, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    stream.id,
                    stream.slug,
                    stream.name,
                    stream.video_path,
                    stream.duration_ms,
                    stream.target_fps,
                    stream.gop_seconds,
                    int(stream.enabled),
                    stream.created_at,
                    stream.updated_at,
                ),
            )
        await self._notify_changed()
        return stream

    async def update_stream(
        self,
        stream_id: str,
        payload: StreamUpdate,
        duration_ms: int | None = None,
    ) -> StreamConfig | None:
        existing = await self.get_stream(stream_id)
        if existing is None:
            return None

        updates = payload.model_dump(exclude_unset=True)
        if duration_ms is not None:
            updates["duration_ms"] = duration_ms
        updates["updated_at"] = _utc_now()
        updated = existing.model_copy(update=updates)

        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                UPDATE streams
                SET name = ?, video_path = ?, duration_ms = ?, target_fps = ?,
                    gop_seconds = ?, enabled = ?, updated_at = ?
                WHERE id = ?;
                """,
                (
                    updated.name,
                    updated.video_path,
                    updated.duration_ms,
                    updated.target_fps,
                    updated.gop_seconds,
                    int(updated.enabled),
                    updated.updated_at,
                    stream_id,
                ),
            )
        await self._notify_changed()
        return updated

    async def delete_stream(self, stream_id: str) -> bool:
        async with self._db.write_transaction() as conn:
            cursor = await conn.execute("DELETE FROM streams WHERE id = ?;", (stream_id,))
            deleted = cursor.rowcount > 0
        if deleted:
            await self._notify_changed()
        return deleted

    @staticmethod
    def _row_to_target(row: aiosqlite.Row) -> PanelTargetConfig:
        return PanelTargetConfig(
            id=str(row["id"]),
            name=str(row["name"]),
            panel_model=PanelModel(str(row["panel_model"])),
            reader_port=int(row["reader_port"]),
            protocol=ReaderProtocol(str(row["protocol"])),
            hardware_channel=int(row["hardware_channel"]),
            osdp_address=int(row["osdp_address"]),
            pulse_width_us=int(row["pulse_width_us"]),
            pulse_interval_us=int(row["pulse_interval_us"]),
            created_at=str(row["created_at"]),
        )

    async def list_panel_targets(self) -> list[PanelTargetConfig]:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute("SELECT * FROM panel_targets ORDER BY created_at ASC;")
            rows = await cursor.fetchall()
            return [self._row_to_target(r) for r in rows]

    async def get_panel_target(self, target_id: str) -> PanelTargetConfig | None:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute("SELECT * FROM panel_targets WHERE id = ?;", (target_id,))
            row = await cursor.fetchone()
            return self._row_to_target(row) if row is not None else None

    async def create_panel_target(self, payload: PanelTargetCreate) -> PanelTargetConfig:
        target = PanelTargetConfig(**payload.model_dump())
        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                INSERT INTO panel_targets (
                    id, name, panel_model, reader_port, protocol,
                    hardware_channel, osdp_address, pulse_width_us, pulse_interval_us, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    target.id,
                    target.name,
                    target.panel_model.value,
                    target.reader_port,
                    target.protocol.value,
                    target.hardware_channel,
                    target.osdp_address,
                    target.pulse_width_us,
                    target.pulse_interval_us,
                    target.created_at,
                ),
            )
        await self._notify_changed()
        return target

    async def update_panel_target(
        self,
        target_id: str,
        payload: PanelTargetUpdate,
    ) -> PanelTargetConfig | None:
        existing = await self.get_panel_target(target_id)
        if existing is None:
            return None
        updated = existing.model_copy(update=payload.model_dump(exclude_unset=True))
        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                UPDATE panel_targets
                SET name = ?, panel_model = ?, reader_port = ?, protocol = ?,
                    hardware_channel = ?, osdp_address = ?, pulse_width_us = ?, pulse_interval_us = ?
                WHERE id = ?;
                """,
                (
                    updated.name,
                    updated.panel_model.value,
                    updated.reader_port,
                    updated.protocol.value,
                    updated.hardware_channel,
                    updated.osdp_address,
                    updated.pulse_width_us,
                    updated.pulse_interval_us,
                    target_id,
                ),
            )
        await self._notify_changed()
        return updated

    @staticmethod
    def _row_to_event(row: aiosqlite.Row) -> ScheduledEventConfig:
        return ScheduledEventConfig(
            id=str(row["id"]),
            stream_id=str(row["stream_id"]),
            panel_target_id=str(row["panel_target_id"]),
            label=str(row["label"]),
            trigger_pts_ms=int(row["trigger_pts_ms"]),
            latency_offset_ms=int(row["latency_offset_ms"]),
            credential_format=CredentialFormat(str(row["credential_format"])),
            facility_code=int(row["facility_code"]),
            card_number=int(row["card_number"]),
            raw_hex=str(row["raw_hex"]) if row["raw_hex"] is not None else None,
            loop_interval=int(row["loop_interval"]),
            enabled=bool(row["enabled"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    async def list_events(self, stream_id: str | None = None) -> list[ScheduledEventConfig]:
        async with self._db.read_connection() as conn:
            if stream_id is not None:
                cursor = await conn.execute(
                    "SELECT * FROM scheduled_events WHERE stream_id = ? ORDER BY trigger_pts_ms ASC;",
                    (stream_id,),
                )
            else:
                cursor = await conn.execute(
                    "SELECT * FROM scheduled_events ORDER BY stream_id ASC, trigger_pts_ms ASC;"
                )
            rows = await cursor.fetchall()
            return [self._row_to_event(r) for r in rows]

    async def create_event(self, payload: ScheduledEventCreate) -> ScheduledEventConfig:
        event = ScheduledEventConfig(**payload.model_dump())
        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                INSERT INTO scheduled_events (
                    id, stream_id, panel_target_id, label, trigger_pts_ms, latency_offset_ms,
                    credential_format, facility_code, card_number, raw_hex,
                    loop_interval, enabled, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    event.id,
                    event.stream_id,
                    event.panel_target_id,
                    event.label,
                    event.trigger_pts_ms,
                    event.latency_offset_ms,
                    event.credential_format.value,
                    event.facility_code,
                    event.card_number,
                    event.raw_hex,
                    event.loop_interval,
                    int(event.enabled),
                    event.created_at,
                    event.updated_at,
                ),
            )
        await self._notify_changed()
        return event

    async def update_event(
        self,
        event_id: str,
        payload: ScheduledEventUpdate,
    ) -> ScheduledEventConfig | None:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute("SELECT * FROM scheduled_events WHERE id = ?;", (event_id,))
            row = await cursor.fetchone()
        if row is None:
            return None

        existing = self._row_to_event(row)
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = _utc_now()
        updated = existing.model_copy(update=updates)

        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                UPDATE scheduled_events
                SET panel_target_id = ?, label = ?, trigger_pts_ms = ?, latency_offset_ms = ?,
                    credential_format = ?, facility_code = ?, card_number = ?, raw_hex = ?,
                    loop_interval = ?, enabled = ?, updated_at = ?
                WHERE id = ?;
                """,
                (
                    updated.panel_target_id,
                    updated.label,
                    updated.trigger_pts_ms,
                    updated.latency_offset_ms,
                    updated.credential_format.value,
                    updated.facility_code,
                    updated.card_number,
                    updated.raw_hex,
                    updated.loop_interval,
                    int(updated.enabled),
                    updated.updated_at,
                    event_id,
                ),
            )
        await self._notify_changed()
        return updated

    async def delete_event(self, event_id: str) -> bool:
        async with self._db.write_transaction() as conn:
            cursor = await conn.execute("DELETE FROM scheduled_events WHERE id = ?;", (event_id,))
            deleted = cursor.rowcount > 0
        if deleted:
            await self._notify_changed()
        return deleted

    async def append_audit(self, record: TriggerAuditRecord) -> None:
        async with self._db.write_transaction() as conn:
            await conn.execute(
                """
                INSERT INTO trigger_audit_log (
                    event_id, stream_slug, panel_target_name, protocol,
                    credential_summary, pts_ms, loop_index, status, detail, fired_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    record.event_id,
                    record.stream_slug,
                    record.panel_target_name,
                    record.protocol.value,
                    record.credential_summary,
                    record.pts_ms,
                    record.loop_index,
                    record.status,
                    record.detail,
                    record.fired_at,
                ),
            )
            await conn.execute(
                """
                DELETE FROM trigger_audit_log
                WHERE id NOT IN (
                    SELECT id FROM trigger_audit_log ORDER BY id DESC LIMIT 5000
                );
                """
            )

    async def list_audit(self, limit: int = 100) -> list[TriggerAuditRecord]:
        async with self._db.read_connection() as conn:
            cursor = await conn.execute(
                "SELECT * FROM trigger_audit_log ORDER BY id DESC LIMIT ?;",
                (max(1, min(1000, limit)),),
            )
            rows = await cursor.fetchall()
            return [
                TriggerAuditRecord(
                    id=int(r["id"]),
                    event_id=str(r["event_id"]) if r["event_id"] is not None else None,
                    stream_slug=str(r["stream_slug"]),
                    panel_target_name=str(r["panel_target_name"]),
                    protocol=ReaderProtocol(str(r["protocol"])),
                    credential_summary=str(r["credential_summary"]),
                    pts_ms=int(r["pts_ms"]),
                    loop_index=int(r["loop_index"]),
                    status=str(r["status"]),  # type: ignore[arg-type]
                    detail=str(r["detail"]),
                    fired_at=str(r["fired_at"]),
                )
                for r in rows
            ]

    async def export_scenario(self) -> ScenarioBundle:
        streams = await self.list_streams()
        targets = await self.list_panel_targets()
        events = await self.list_events()
        return ScenarioBundle(streams=streams, panel_targets=targets, events=events)

    async def import_scenario(self, bundle: ScenarioBundle, replace_existing: bool = True) -> None:
        async with self._db.write_transaction() as conn:
            if replace_existing:
                await conn.execute("DELETE FROM scheduled_events;")
                await conn.execute("DELETE FROM streams;")
                await conn.execute("DELETE FROM panel_targets;")

            for t in bundle.panel_targets:
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO panel_targets (
                        id, name, panel_model, reader_port, protocol,
                        hardware_channel, osdp_address, pulse_width_us, pulse_interval_us, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        t.id,
                        t.name,
                        t.panel_model.value,
                        t.reader_port,
                        t.protocol.value,
                        t.hardware_channel,
                        t.osdp_address,
                        t.pulse_width_us,
                        t.pulse_interval_us,
                        t.created_at,
                    ),
                )

            for s in bundle.streams:
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO streams (
                        id, slug, name, video_path, duration_ms, target_fps,
                        gop_seconds, enabled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        s.id,
                        s.slug,
                        s.name,
                        s.video_path,
                        s.duration_ms,
                        s.target_fps,
                        s.gop_seconds,
                        int(s.enabled),
                        s.created_at,
                        s.updated_at,
                    ),
                )

            for e in bundle.events:
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO scheduled_events (
                        id, stream_id, panel_target_id, label, trigger_pts_ms, latency_offset_ms,
                        credential_format, facility_code, card_number, raw_hex,
                        loop_interval, enabled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        e.id,
                        e.stream_id,
                        e.panel_target_id,
                        e.label,
                        e.trigger_pts_ms,
                        e.latency_offset_ms,
                        e.credential_format.value,
                        e.facility_code,
                        e.card_number,
                        e.raw_hex,
                        e.loop_interval,
                        int(e.enabled),
                        e.created_at,
                        e.updated_at,
                    ),
                )
        await self._notify_changed()
