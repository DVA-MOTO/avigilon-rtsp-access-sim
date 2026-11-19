from __future__ import annotations

import asyncio
import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from orchestrator.media.runtime_paths import RuntimeEnvironment


class MediaProbeError(RuntimeError):
    """Raised when a video asset cannot be probed or normalized."""


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    source_path: Path
    normalized_ts_path: Path
    sha256: str
    duration_ms: int
    fps: float
    width: int
    height: int
    codec_name: str


def compute_file_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while block := handle.read(chunk_size):
            digest.update(block)
    return digest.hexdigest()


def _parse_rational_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 30.0
    if "/" in rate_str:
        num_str, den_str = rate_str.split("/", 1)
        den = float(den_str)
        fps = float(num_str) / den if den > 0.0 else 30.0
    else:
        fps = float(rate_str)
    return max(1.0, min(120.0, round(fps, 3)))


class MediaProber:
    def __init__(self, runtime: RuntimeEnvironment) -> None:
        self._runtime = runtime
        self._env = runtime.build_subprocess_env()

    async def probe_video(self, video_path: Path) -> tuple[int, float, int, int, str]:
        resolved = video_path.resolve()
        if not resolved.is_file():
            raise MediaProbeError(f"Video file does not exist: {resolved}")
        cmd = [
            str(self._runtime.ffprobe_exe), "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,duration:format=duration",
            "-of", "json", str(resolved),
        ]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=self._env)
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise MediaProbeError(f"ffprobe failed for '{resolved.name}': {stderr.decode('utf-8', errors='replace').strip()}")
        payload = json.loads(stdout.decode("utf-8"))
        streams = payload.get("streams") or []
        if not streams:
            raise MediaProbeError(f"No video stream found in '{resolved.name}'")
        v = streams[0]
        rate_raw = v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1"
        if rate_raw == "0/0":
            rate_raw = v.get("r_frame_rate") or "30/1"
        dur_raw = v.get("duration") or (payload.get("format") or {}).get("duration")
        if dur_raw is None:
            raise MediaProbeError(f"Unable to determine duration for '{resolved.name}'")
        duration_ms = int(round(float(dur_raw) * 1000.0))
        if duration_ms <= 0:
            raise MediaProbeError(f"Non-positive video duration ({duration_ms} ms)")
        return duration_ms, _parse_rational_fps(str(rate_raw)), int(v.get("width") or 0), int(v.get("height") or 0), str(v.get("codec_name") or "unknown")

    async def prepare_vms_loop_asset(
        self,
        source_video: Path,
        target_fps: int = 30,
        gop_seconds: float = 1.0,
        progress_callback: Callable[[int], None] | None = None,
    ) -> VideoMetadata:
        resolved_src = source_video.resolve()
        if not resolved_src.is_file():
            raise MediaProbeError(f"Source video not found: {resolved_src}")
        src_dur_ms, _, _, _, _ = await self.probe_video(resolved_src)
        file_hash = await asyncio.to_thread(compute_file_sha256, resolved_src)
        gop_frames = max(1, int(round(target_fps * gop_seconds)))
        cache_name = f"{file_hash[:24]}_fps{target_fps}_gop{gop_frames}.ts"
        final_ts_path = self._runtime.normalized_cache_dir / cache_name

        if not final_ts_path.is_file():
            if progress_callback:
                progress_callback(1)
            tmp_ts_path = self._runtime.normalized_cache_dir / f".tmp_{os.getpid()}_{cache_name}"
            try:
                cmd = [
                    str(self._runtime.ffmpeg_exe), "-y", "-hide_banner", "-loglevel", "error",
                    "-progress", "pipe:1", "-nostats", "-i", str(resolved_src), "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-level:v", "4.1",
                    "-pix_fmt", "yuv420p", "-bf", "0", "-r", str(target_fps), "-g", str(gop_frames),
                    "-keyint_min", str(gop_frames), "-sc_threshold", "0", "-f", "mpegts", str(tmp_ts_path),
                ]
                proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=self._env)
                total_us = max(1, src_dur_ms * 1000)
                if proc.stdout is not None:
                    while raw := await proc.stdout.readline():
                        line = raw.decode("utf-8", errors="replace").strip()
                        if line.startswith("out_time_us=") and progress_callback:
                            try:
                                pct = min(99, max(1, int((int(line.split("=", 1)[1]) * 100) // total_us)))
                                progress_callback(pct)
                            except ValueError:
                                pass
                _, stderr = await proc.communicate()
                if proc.returncode != 0:
                    raise MediaProbeError(f"FFmpeg normalization failed for '{resolved_src.name}': {stderr.decode('utf-8', errors='replace').strip()}")
                os.replace(tmp_ts_path, final_ts_path)
            finally:
                if tmp_ts_path.exists():
                    tmp_ts_path.unlink(missing_ok=True)
        if progress_callback:
            progress_callback(100)
        duration_ms, fps, width, height, codec_name = await self.probe_video(final_ts_path)
        return VideoMetadata(resolved_src, final_ts_path, file_hash, duration_ms, fps, width, height, codec_name)