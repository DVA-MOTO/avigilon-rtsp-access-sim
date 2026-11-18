from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from orchestrator.media.media_prober import MediaProber, VideoMetadata
from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder, StreamPipelineSpec
from orchestrator.media.runtime_paths import RuntimeEnvironment
from orchestrator.media.stream_worker import StreamWorker, StreamWorkerSnapshot

logger = logging.getLogger(__name__)


class StreamManager:
    """Coordinates isolated per-stream RTSP workers across the simulator."""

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
        self._lock = asyncio.Lock()

    async def start_stream(
        self,
        stream_slug: str,
        source_video_path: Path,
        target_fps: int = 30,
        gop_seconds: float = 1.0,
    ) -> tuple[StreamWorkerSnapshot, VideoMetadata]:
        """Normalize the source video if needed and start (or replace) its isolated worker."""
        metadata = await self._prober.prepare_vms_loop_asset(
            source_video=source_video_path,
            target_fps=target_fps,
            gop_seconds=gop_seconds,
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

            worker = StreamWorker(
                spec=spec,
                duration_ms=metadata.duration_ms,
                runtime=self._runtime,
                builder=self._builder,
            )
            self._workers[stream_slug] = worker
            await worker.start()
            return worker.snapshot(), metadata

    async def stop_stream(self, stream_slug: str) -> bool:
        """Stop and remove an active stream worker without disturbing other streams."""
        async with self._lock:
            worker = self._workers.pop(stream_slug, None)
        if worker is None:
            return False
        await worker.stop()
        return True

    async def restart_stream(self, stream_slug: str, reason: str = "Watchdog recovery") -> bool:
        """Force-restart a single stream worker in isolation."""
        async with self._lock:
            worker = self._workers.get(stream_slug)
        if worker is None:
            return False
        await worker.restart(reason=reason)
        return True

    def get_worker(self, stream_slug: str) -> StreamWorker | None:
        return self._workers.get(stream_slug)

    def get_snapshot(self, stream_slug: str) -> StreamWorkerSnapshot | None:
        worker = self._workers.get(stream_slug)
        return worker.snapshot() if worker is not None else None

    def get_all_snapshots(self) -> list[StreamWorkerSnapshot]:
        return [worker.snapshot() for worker in self._workers.values()]

    async def stop_all(self) -> None:
        """Gracefully terminate all active stream workers on service shutdown."""
        async with self._lock:
            workers = list(self._workers.values())
            self._workers.clear()
        await asyncio.gather(*(w.stop() for w in workers), return_exceptions=True)
