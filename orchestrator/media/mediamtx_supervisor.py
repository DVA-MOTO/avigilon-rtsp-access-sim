from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
import subprocess
import sys
from pathlib import Path

import httpx

from orchestrator.media.stream_worker import _Win32JobObject

logger = logging.getLogger(__name__)


class EmbeddedMediaMTXSupervisor:
    """
    Ensures MediaMTX is online. If an external MediaMTX Windows Service is already
    answering on the API and RTSP ports, attaches passively; otherwise spawns and
    supervises bin/mediamtx.exe inside a Win32 Job Object so MediaMTX is always ONLINE.
    """

    def __init__(
        self,
        mediamtx_exe: Path,
        config_path: Path,
        api_port: int,
        rtsp_port: int | None = None,
    ) -> None:
        self._exe = mediamtx_exe
        self._cfg = config_path
        self._api_url = f"http://127.0.0.1:{api_port}/v3/paths/list"
        self._rtsp_port = rtsp_port
        self._proc: asyncio.subprocess.Process | None = None
        self._job: _Win32JobObject | None = None

    def _is_rtsp_listening(self) -> bool:
        if self._rtsp_port is None:
            return True
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.3)
            return sock.connect_ex(("127.0.0.1", self._rtsp_port)) == 0

    async def _is_reachable(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=0.8) as client:
                resp = await client.get(self._api_url)
                if resp.status_code != 200:
                    return False
        except Exception:
            return False
        return await asyncio.to_thread(self._is_rtsp_listening)

    async def ensure_running(self) -> None:
        if await self._is_reachable():
            logger.info("External MediaMTX instance ready on %s", self._api_url)
            return
        if not self._exe.is_file() or not self._cfg.is_file():
            logger.warning("MediaMTX binary or config missing (%s / %s)", self._exe, self._cfg)
            return

        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self._job = _Win32JobObject()
        try:
            self._proc = await asyncio.create_subprocess_exec(
                str(self._exe),
                str(self._cfg),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except OSError as exc:
            logger.warning("Embedded MediaMTX could not start (%s)", exc)
            return

        if self._proc.pid is not None:
            self._job.assign_pid(self._proc.pid)

        for _ in range(30):
            if await self._is_reachable():
                logger.info("Embedded MediaMTX started (PID=%s) on %s", self._proc.pid, self._api_url)
                return
            await asyncio.sleep(0.15)

    async def stop(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(proc.wait(), timeout=2.0)
        if self._job is not None:
            self._job.close()
            self._job = None