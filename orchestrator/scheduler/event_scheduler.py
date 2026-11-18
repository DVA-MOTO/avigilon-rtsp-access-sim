from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from orchestrator.media.stream_manager import StreamManager
from orchestrator.media.stream_worker import WorkerState
from orchestrator.scheduler.pts_clock import compute_effective_pts_ms, evaluate_loop_crossing
from orchestrator.serial_bridge.bridge_driver import HardwareBridgeDriver
from orchestrator.serial_bridge.codecs import encode_credential, encode_event_credential
from orchestrator.storage.models import (
    CredentialFormat,
    PanelTargetConfig,
    ScheduledEventConfig,
    StreamConfig,
    TriggerAuditRecord,
)
from orchestrator.storage.repositories import SimulatorRepository

logger = logging.getLogger(__name__)
AuditCallback = Callable[[TriggerAuditRecord], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class _CompiledTrigger:
    event: ScheduledEventConfig
    stream: StreamConfig
    target: PanelTargetConfig
    effective_pts_ms: int


class EventScheduler:
    """
    High-resolution (5ms poll) PTS-anchored trigger dispatcher.
    Supports instant hot-reloading from SQLite without interrupting active RTSP streams.
    """

    def __init__(
        self,
        repo: SimulatorRepository,
        stream_manager: StreamManager,
        bridge: HardwareBridgeDriver,
        on_trigger_fired: AuditCallback | None = None,
    ) -> None:
        self._repo = repo
        self._stream_manager = stream_manager
        self._bridge = bridge
        self._on_trigger_fired = on_trigger_fired

        self._triggers_by_slug: dict[str, list[_CompiledTrigger]] = {}
        self._last_cursor: dict[str, tuple[int, int]] = {}
        self._fired_dedup: set[tuple[str, int]] = set()
        self._reload_lock = asyncio.Lock()
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def reload_from_repo(self) -> None:
        """Hot-reload streams, targets, and events into memory atomically."""
        streams = await self._repo.list_streams()
        targets = await self._repo.list_panel_targets()
        events = await self._repo.list_events()

        stream_map = {s.id: s for s in streams if s.enabled and s.duration_ms > 0}
        target_map = {t.id: t for t in targets}

        compiled: dict[str, list[_CompiledTrigger]] = {}
        for ev in events:
            if not ev.enabled:
                continue
            stream = stream_map.get(ev.stream_id)
            target = target_map.get(ev.panel_target_id)
            if stream is None or target is None:
                continue
            eff_pts = compute_effective_pts_ms(
                trigger_pts_ms=ev.trigger_pts_ms,
                latency_offset_ms=ev.latency_offset_ms,
                duration_ms=stream.duration_ms,
            )
            compiled.setdefault(stream.slug, []).append(
                _CompiledTrigger(
                    event=ev,
                    stream=stream,
                    target=target,
                    effective_pts_ms=eff_pts,
                )
            )

        async with self._reload_lock:
            self._triggers_by_slug = compiled
            # Prune cursors for removed streams
            active_slugs = set(compiled.keys())
            for stale_slug in list(self._last_cursor.keys()):
                if stale_slug not in active_slugs:
                    del self._last_cursor[stale_slug]

        logger.info("Hot-reloaded %d active PTS triggers across %d streams", sum(len(v) for v in compiled.values()), len(compiled))

    async def start(self) -> None:
        await self.reload_from_repo()
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop(), name="pts-event-scheduler")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                now_ns = time.perf_counter_ns()
                async with self._reload_lock:
                    schedule_snapshot = list(self._triggers_by_slug.items())

                for slug, triggers in schedule_snapshot:
                    worker = self._stream_manager.get_worker(slug)
                    if worker is None or worker.state != WorkerState.RUNNING:
                        self._last_cursor.pop(slug, None)
                        continue

                    curr_pts_ms, curr_loop = worker.get_pts_and_loop(now_ns)
                    prev = self._last_cursor.get(slug)
                    self._last_cursor[slug] = (curr_pts_ms, curr_loop)
                    if prev is None:
                        continue

                    prev_pts_ms, prev_loop = prev
                    for item in triggers:
                        fired_loop = evaluate_loop_crossing(
                            prev_pts_ms=prev_pts_ms,
                            prev_loop=prev_loop,
                            curr_pts_ms=curr_pts_ms,
                            curr_loop=curr_loop,
                            target_pts_ms=item.effective_pts_ms,
                        )
                        if fired_loop is None:
                            continue
                        if (fired_loop % item.event.loop_interval) != 0:
                            continue

                        dedup_key = (item.event.id, fired_loop)
                        if dedup_key in self._fired_dedup:
                            continue
                        self._fired_dedup.add(dedup_key)
                        if len(self._fired_dedup) > 10_000:
                            self._fired_dedup.clear()

                        asyncio.create_task(
                            self._dispatch_scheduled(item, fired_loop),
                            name=f"dispatch-{item.event.id}-{fired_loop}",
                        )

                await asyncio.sleep(0.005)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("EventScheduler tick error: %s", exc)
                await asyncio.sleep(0.05)

    async def _dispatch_scheduled(self, item: _CompiledTrigger, loop_index: int) -> None:
        encoded = encode_event_credential(item.event)
        try:
            status, detail = await self._bridge.transmit_credential(item.target, encoded)
        except Exception as exc:
            status = "ERROR"
            detail = str(exc)
            logger.error("Scheduled trigger '%s' failed: %s", item.event.label, exc)

        record = TriggerAuditRecord(
            event_id=item.event.id,
            stream_slug=item.stream.slug,
            panel_target_name=item.target.name,
            protocol=item.target.protocol,
            credential_summary=encoded.summary,
            pts_ms=item.effective_pts_ms,
            loop_index=loop_index,
            status=status,  # type: ignore[arg-type]
            detail=detail,
        )
        await self._repo.append_audit(record)
        if self._on_trigger_fired is not None:
            await self._on_trigger_fired(record)

    async def fire_manual(
        self,
        target: PanelTargetConfig,
        credential_format: CredentialFormat,
        facility_code: int = 0,
        card_number: int = 0,
        raw_hex: str | None = None,
        stream_slug: str = "manual",
    ) -> TriggerAuditRecord:
        """Immediately encode and transmit a credential outside the PTS loop timeline."""
        encoded = encode_credential(
            credential_format=credential_format,
            facility_code=facility_code,
            card_number=card_number,
            raw_hex=raw_hex,
        )
        try:
            status, detail = await self._bridge.transmit_credential(target, encoded)
        except Exception as exc:
            status = "ERROR"
            detail = str(exc)

        record = TriggerAuditRecord(
            event_id=None,
            stream_slug=stream_slug,
            panel_target_name=target.name,
            protocol=target.protocol,
            credential_summary=encoded.summary,
            pts_ms=0,
            loop_index=0,
            status=status,  # type: ignore[arg-type]
            detail=detail,
        )
        await self._repo.append_audit(record)
        if self._on_trigger_fired is not None:
            await self._on_trigger_fired(record)
        return record
