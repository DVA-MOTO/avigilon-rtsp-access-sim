from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from orchestrator.media.media_prober import MediaProber, VideoMetadata
from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder, StreamPipelineSpec
from orchestrator.media.runtime_paths import RuntimeEnvironment
from orchestrator.media.stream_worker import StreamWorker, StreamWorkerSnapshot

logger = logging.getLogger(__name__)


class StreamManager:
    def __init__(
        self,
        runtime: RuntimeEnvironment,
        prober: MediaProber,
        builder: GStreamerPipelineBuilder,
        rtsp_host: str = "127.0.0.1",
        rtsp_port: int = 8554,
    ) -> None:
        self._runtime = runtime
        self._prober = prober
        self._builder = builder
        self._rtsp_host = rtsp_host
        self._rtsp_port = rtsp_port
        self._workers: dict[str, StreamWorker] = {}
        self._transcoding: dict[str, int] = {}
        self._bg_tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = asyncio.Lock()

    def get_transcoding_status(self) -> dict[str, int]:
        return dict(self._transcoding)

    async def start_stream(
        self,
        stream_slug: str,
        source_video_path: Path,
        target_fps: int = 30,
        gop_seconds: float = 1.0,
        progress_callback: Callable[[int], None] | None = None,
    ) -> tuple[StreamWorkerSnapshot, VideoMetadata]:
        self._transcoding[stream_slug] = 1
        try:
            def _on_prog(pct: int) -> None:
                self._transcoding[stream_slug] = pct
                if progress_callback:
                    progress_callback(pct)

            metadata = await self._prober.prepare_vms_loop_asset(
                source_video=source_video_path,
                target_fps=target_fps,
                gop_seconds=gop_seconds,
                progress_callback=_on_prog,
            )
            spec = StreamPipelineSpec(
                stream_slug=stream_slug,
                normalized_ts_path=metadata.normalized_ts_path,
                rtsp_host=self._rtsp_host,
                rtsp_port=self._rtsp_port,
            )
            async with self._lock:
                existing = self._workers.pop(stream_slug, None)
                if existing is not None:
                    await existing.stop()
                worker = StreamWorker(spec=spec, duration_ms=metadata.duration_ms, runtime=self._runtime, builder=self._builder)
                self._workers[stream_slug] = worker
                await worker.start()
                return worker.snapshot(), metadata
        finally:
            self._transcoding.pop(stream_slug, None)

    def start_stream_background(
        self,
        stream_slug: str,
        source_video_path: Path,
        target_fps: int = 30,
        gop_seconds: float = 1.0,
        on_ready: Callable[[VideoMetadata], Awaitable[None]] | None = None,
    ) -> None:
        self._transcoding[stream_slug] = 1
        prev = self._bg_tasks.pop(stream_slug, None)
        if prev is not None and not prev.done():
            prev.cancel()

        async def _runner() -> None:
            try:
                _, meta = await self.start_stream(stream_slug, source_video_path, target_fps, gop_seconds)
                if on_ready is not None:
                    await on_ready(meta)
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                logger.error("Background stream start failed for '%s': %s", stream_slug, exc)
            finally:
                self._transcoding.pop(stream_slug, None)
                self._bg_tasks.pop(stream_slug, None)

        self._bg_tasks[stream_slug] = asyncio.create_task(_runner(), name=f"bg-transcode-{stream_slug}")

    async def stop_stream(self, stream_slug: str) -> bool:
        bg = self._bg_tasks.pop(stream_slug, None)
        if bg is not None and not bg.done():
            bg.cancel()
        self._transcoding.pop(stream_slug, None)
        async with self._lock:
            worker = self._workers.pop(stream_slug, None)
        if worker is None:
            return False
        await worker.stop()
        return True

    async def restart_stream(self, stream_slug: str, reason: str = "Watchdog recovery") -> bool:
        async with self._lock:
            worker = self._workers.get(stream_slug)
        if worker is None:
            return False
        await worker.restart(reason=reason)
        return True

    def get_worker(self, stream_slug: str) -> StreamWorker | None:
        return self._workers.get(stream_slug)

    def get_snapshot(self, stream_slug: str) -> StreamWorkerSnapshot | None:
        w = self._workers.get(stream_slug)
        return w.snapshot() if w is not None else None

    def get_all_snapshots(self) -> list[StreamWorkerSnapshot]:
        return [w.snapshot() for w in self._workers.values()]

    async def stop_all(self) -> None:
        for bg in list(self._bg_tasks.values()):
            bg.cancel()
        self._bg_tasks.clear()
        self._transcoding.clear()
        async with self._lock:
            workers = list(self._workers.values())
            self._workers.clear()
        await asyncio.gather(*(w.stop() for w in workers), return_exceptions=True)