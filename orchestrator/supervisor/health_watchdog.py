from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from orchestrator.media.stream_manager import StreamManager
from orchestrator.media.stream_worker import WorkerState
from orchestrator.serial_bridge.bridge_driver import HardwareBridgeDriver
from orchestrator.supervisor.win32_power import set_prevent_sleep

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WatchdogStatus:
    mediamtx_reachable: bool
    active_paths: int
    stall_recoveries: int
    mediamtx_recoveries: int
    last_check_error: str | None


class HealthWatchdog:
    """
    Polls MediaMTX /v3/paths/list every 2s to:
    1. Detect MediaMTX broker outages and trigger automatic service/process respawn.
    2. Detect frozen video frames or stalled publishers and restart isolated workers.
    """

    def __init__(
        self,
        stream_manager: StreamManager,
        bridge: HardwareBridgeDriver,
        mediamtx_api_url: str = "http://127.0.0.1:9997",
        poll_interval_sec: float = 2.0,
        stall_threshold_polls: int = 3,
        probe_timeout_sec: float = 2.0,
        on_mediamtx_down: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._stream_manager = stream_manager
        self._bridge = bridge
        self._api_url = mediamtx_api_url.rstrip("/")
        self._poll_interval_sec = poll_interval_sec
        self._stall_threshold_polls = stall_threshold_polls
        self._probe_timeout_sec = probe_timeout_sec
        self._on_mediamtx_down = on_mediamtx_down

        self._last_bytes: dict[str, int] = {}
        self._stall_counts: dict[str, int] = {}
        self._stall_recoveries: int = 0
        self._mediamtx_recoveries: int = 0
        self._mtx_fail_streak: int = 0
        self._mediamtx_reachable: bool = False
        self._active_paths: int = 0
        self._last_error: str | None = None

        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def status(self) -> WatchdogStatus:
        return WatchdogStatus(
            mediamtx_reachable=self._mediamtx_reachable,
            active_paths=self._active_paths,
            stall_recoveries=self._stall_recoveries,
            mediamtx_recoveries=self._mediamtx_recoveries,
            last_check_error=self._last_error,
        )

    async def start(self) -> None:
        set_prevent_sleep(True)
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._poll_loop(), name="health-watchdog")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        set_prevent_sleep(False)

    async def _poll_loop(self) -> None:
        async with httpx.AsyncClient(timeout=self._probe_timeout_sec) as client:
            while not self._stop_event.is_set():
                try:
                    await self._inspect_once(client)
                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    self._mediamtx_reachable = False
                    self._last_error = str(exc) or "MediaMTX API unreachable"
                    self._mtx_fail_streak += 1
                    logger.warning("HealthWatchdog MediaMTX probe failed (%d): %s", self._mtx_fail_streak, self._last_error)
                    if self._mtx_fail_streak >= 3 and self._on_mediamtx_down is not None:
                        self._mtx_fail_streak = 0
                        self._mediamtx_recoveries += 1
                        logger.warning("HealthWatchdog triggering automatic MediaMTX recovery...")
                        with contextlib.suppress(Exception):
                            await self._on_mediamtx_down()

                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self._poll_interval_sec)

    async def _inspect_once(self, client: httpx.AsyncClient) -> None:
        resp = await client.get(f"{self._api_url}/v3/paths/list")
        resp.raise_for_status()
        data = resp.json()
        items = data.get("items") or []

        self._mediamtx_reachable = True
        self._mtx_fail_streak = 0
        self._active_paths = len(items)
        self._last_error = None

        path_bytes: dict[str, int] = {}
        for item in items:
            name = str(item.get("name") or "")
            if name:
                path_bytes[name] = int(item.get("inboundBytes") or item.get("bytesReceived") or 0)

        for snap in self._stream_manager.get_all_snapshots():
            slug = snap.stream_slug
            if snap.state != WorkerState.RUNNING or snap.uptime_seconds < 6.0:
                self._last_bytes.pop(slug, None)
                self._stall_counts[slug] = 0
                continue

            curr_bytes = path_bytes.get(slug)
            prev_bytes = self._last_bytes.get(slug)

            if curr_bytes is None or (prev_bytes is not None and curr_bytes <= prev_bytes):
                self._stall_counts[slug] = self._stall_counts.get(slug, 0) + 1
            else:
                self._stall_counts[slug] = 0
                self._last_bytes[slug] = curr_bytes

            if self._stall_counts[slug] >= self._stall_threshold_polls:
                self._stall_counts[slug] = 0
                self._last_bytes.pop(slug, None)
                self._stall_recoveries += 1
                await self._stream_manager.restart_stream(slug, reason="Watchdog detected frozen frames / stalled RTSP throughput")