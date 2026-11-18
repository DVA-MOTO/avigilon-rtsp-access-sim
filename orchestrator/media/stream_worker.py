from __future__ import annotations

import asyncio
import contextlib
import ctypes
import logging
import subprocess
import sys
import time
from collections import deque
from dataclasses import dataclass
from enum import StrEnum

from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder, StreamPipelineSpec
from orchestrator.media.runtime_paths import RuntimeEnvironment

logger = logging.getLogger(__name__)


class WorkerState(StrEnum):
    """Lifecycle states of an isolated stream worker."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    BACKOFF = "backoff"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class StreamWorkerSnapshot:
    """Point-in-time telemetry and PTS clock state for a single RTSP stream worker."""

    stream_slug: str
    state: WorkerState
    pid: int | None
    duration_ms: int
    current_pts_ms: int
    loop_count: int
    restart_count: int
    uptime_seconds: float
    last_error: str | None
    recent_logs: tuple[str, ...]


class _Win32JobObject:
    """
    Wraps a Windows Kernel Job Object with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.
    Guarantees child gst-launch-1.0.exe processes terminate immediately if the
    parent orchestrator exits unexpectedly.
    """

    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    _PROCESS_SET_QUOTA = 0x0100
    _PROCESS_TERMINATE = 0x0001

    def __init__(self) -> None:
        self._handle: int | None = None
        if sys.platform != "win32":
            return

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return

        class _IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = self._JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

        ok = kernel32.SetInformationJobObject(
            job,
            self._JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if ok:
            self._handle = int(job)
        else:
            kernel32.CloseHandle(job)

    def assign_pid(self, pid: int) -> None:
        if sys.platform != "win32" or self._handle is None:
            return
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        proc_handle = kernel32.OpenProcess(
            self._PROCESS_SET_QUOTA | self._PROCESS_TERMINATE,
            False,
            pid,
        )
        if proc_handle:
            try:
                kernel32.AssignProcessToJobObject(self._handle, proc_handle)
            finally:
                kernel32.CloseHandle(proc_handle)

    def close(self) -> None:
        if sys.platform == "win32" and self._handle is not None:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.CloseHandle(self._handle)
            self._handle = None


class StreamWorker:
    """Supervises one isolated GStreamer RTSP publisher process with auto-restart."""

    def __init__(
        self,
        spec: StreamPipelineSpec,
        duration_ms: int,
        runtime: RuntimeEnvironment,
        builder: GStreamerPipelineBuilder,
        min_backoff_sec: float = 1.0,
        max_backoff_sec: float = 15.0,
    ) -> None:
        if duration_ms <= 0:
            raise ValueError(f"Stream '{spec.stream_slug}' duration_ms must be > 0, got {duration_ms}")

        self._spec = spec
        self._duration_ms = duration_ms
        self._runtime = runtime
        self._builder = builder
        self._min_backoff_sec = min_backoff_sec
        self._max_backoff_sec = max_backoff_sec

        self._state = WorkerState.STOPPED
        self._process: asyncio.subprocess.Process | None = None
        self._job: _Win32JobObject | None = None
        self._supervise_task: asyncio.Task[None] | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

        self._epoch_ns: int | None = None
        self._restart_count: int = 0
        self._last_error: str | None = None
        self._stderr_ring: deque[str] = deque(maxlen=50)

    @property
    def stream_slug(self) -> str:
        return self._spec.stream_slug

    @property
    def duration_ms(self) -> int:
        return self._duration_ms

    @property
    def state(self) -> WorkerState:
        return self._state

    def get_pts_and_loop(self, now_ns: int | None = None) -> tuple[int, int]:
        """Return (current_pts_ms, loop_index) anchored to the worker's monotonic start epoch."""
        if self._state != WorkerState.RUNNING or self._epoch_ns is None:
            return 0, 0
        current_ns = now_ns if now_ns is not None else time.perf_counter_ns()
        elapsed_ms = max(0, (current_ns - self._epoch_ns) // 1_000_000)
        loop_index = elapsed_ms // self._duration_ms
        current_pts_ms = elapsed_ms % self._duration_ms
        return int(current_pts_ms), int(loop_index)

    def snapshot(self) -> StreamWorkerSnapshot:
        """Build an immutable diagnostic and PTS status snapshot."""
        now_ns = time.perf_counter_ns()
        pts_ms, loop_idx = self.get_pts_and_loop(now_ns)
        uptime = (
            max(0.0, (now_ns - self._epoch_ns) / 1_000_000_000.0)
            if (self._state == WorkerState.RUNNING and self._epoch_ns is not None)
            else 0.0
        )
        pid = self._process.pid if (self._process is not None and self._process.returncode is None) else None
        return StreamWorkerSnapshot(
            stream_slug=self._spec.stream_slug,
            state=self._state,
            pid=pid,
            duration_ms=self._duration_ms,
            current_pts_ms=pts_ms,
            loop_count=loop_idx,
            restart_count=self._restart_count,
            uptime_seconds=round(uptime, 2),
            last_error=self._last_error,
            recent_logs=tuple(self._stderr_ring),
        )

    async def start(self) -> None:
        """Start the background supervisor task for this stream worker."""
        if self._supervise_task is not None and not self._supervise_task.done():
            return
        self._stop_event.clear()
        self._state = WorkerState.STARTING
        self._supervise_task = asyncio.create_task(
            self._supervise_loop(),
            name=f"stream-worker-{self._spec.stream_slug}",
        )

    async def stop(self) -> None:
        """Stop the worker cleanly and terminate its isolated GStreamer child process."""
        self._stop_event.set()
        await self._terminate_child()
        if self._supervise_task is not None:
            self._supervise_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._supervise_task
            self._supervise_task = None
        self._epoch_ns = None
        self._state = WorkerState.STOPPED

    async def restart(self, reason: str = "Manual or watchdog restart") -> None:
        """Force-terminate the active child process so the supervisor respawns it immediately."""
        logger.warning("Restarting stream worker '%s': %s", self._spec.stream_slug, reason)
        self._last_error = reason
        self._restart_count += 1
        await self._terminate_child()

    async def _terminate_child(self) -> None:
        if self._stderr_task is not None:
            self._stderr_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._stderr_task
            self._stderr_task = None

        proc = self._process
        self._process = None
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=2.0)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                with contextlib.suppress(Exception):
                    await proc.wait()

        if self._job is not None:
            self._job.close()
            self._job = None

    async def _drain_stderr(self, stream: asyncio.StreamReader | None) -> None:
        if stream is None:
            return
        while True:
            line = await stream.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="replace").strip()
            if text:
                self._stderr_ring.append(text)
                logger.debug("[%s][gst] %s", self._spec.stream_slug, text)

    async def _supervise_loop(self) -> None:
        backoff = self._min_backoff_sec
        env = self._runtime.build_subprocess_env()
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

        while not self._stop_event.is_set():
            try:
                cmd = self._builder.build_command(self._spec)
                self._state = WorkerState.STARTING
                self._job = _Win32JobObject()

                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                    creationflags=creationflags,
                )
                self._process = proc
                if proc.pid is not None:
                    self._job.assign_pid(proc.pid)

                self._epoch_ns = time.perf_counter_ns()
                self._state = WorkerState.RUNNING
                self._stderr_task = asyncio.create_task(
                    self._drain_stderr(proc.stderr),
                    name=f"gst-stderr-{self._spec.stream_slug}",
                )
                logger.info(
                    "Stream '%s' started (PID=%s, duration=%dms) -> %s",
                    self._spec.stream_slug,
                    proc.pid,
                    self._duration_ms,
                    self._spec.publish_rtsp_url,
                )

                start_check_ns = self._epoch_ns
                rc = await proc.wait()

                if (time.perf_counter_ns() - start_check_ns) >= 10_000_000_000:
                    backoff = self._min_backoff_sec

                await self._terminate_child()
                self._epoch_ns = None

                if self._stop_event.is_set():
                    break

                self._restart_count += 1
                tail = self._stderr_ring[-1] if self._stderr_ring else f"exit code {rc}"
                self._last_error = f"Pipeline exited (rc={rc}): {tail}"
                self._state = WorkerState.BACKOFF
                logger.warning(
                    "Stream '%s' exited unexpectedly (rc=%s). Respawning in %.1fs...",
                    self._spec.stream_slug,
                    rc,
                    backoff,
                )

                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                backoff = min(self._max_backoff_sec, backoff * 2.0)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                await self._terminate_child()
                self._epoch_ns = None
                self._restart_count += 1
                self._last_error = str(exc)
                self._state = WorkerState.FAILED
                logger.exception("Stream '%s' supervisor error: %s", self._spec.stream_slug, exc)
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                backoff = min(self._max_backoff_sec, backoff * 2.0)

        self._state = WorkerState.STOPPED
