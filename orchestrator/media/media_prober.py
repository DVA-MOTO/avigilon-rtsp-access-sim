from __future__ import annotations

import asyncio
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from orchestrator.media.runtime_paths import RuntimeEnvironment


class MediaProbeError(RuntimeError):
    """Raised when a video asset cannot be probed or normalized."""


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    """Probed media properties used for pipeline building and PTS event scheduling."""

    source_path: Path
    normalized_ts_path: Path
    sha256: str
    duration_ms: int
    fps: float
    width: int
    height: int
    codec_name: str


def compute_file_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute a deterministic SHA-256 digest of a media file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _parse_rational_fps(rate_str: str) -> float:
    """Parse an FFprobe fractional frame rate string such as '30000/1001' or '30/1'."""
    if not rate_str or rate_str == "0/0":
        return 30.0
    if "/" in rate_str:
        num_str, den_str = rate_str.split("/", 1)
        num = float(num_str)
        den = float(den_str)
        if den <= 0.0:
            return 30.0
        fps = num / den
    else:
        fps = float(rate_str)
    # Clamp unreasonable metadata values to standard surveillance bounds
    return max(1.0, min(120.0, round(fps, 3)))


class MediaProber:
    """Probes video assets via ffprobe and prepares VMS-compliant MPEG-TS loop files."""

    def __init__(self, runtime: RuntimeEnvironment) -> None:
        self._runtime = runtime
        self._env = runtime.build_subprocess_env()

    async def probe_video(self, video_path: Path) -> tuple[int, float, int, int, str]:
        """Run ffprobe on a video file and return (duration_ms, fps, width, height, codec)."""
        resolved = video_path.resolve()
        if not resolved.is_file():
            raise MediaProbeError(f"Video file does not exist: {resolved}")

        cmd = [
            str(self._runtime.ffprobe_exe),
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,duration:format=duration",
            "-of",
            "json",
            str(resolved),
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._env,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode("utf-8", errors="replace").strip()
            raise MediaProbeError(f"ffprobe failed for '{resolved.name}': {err_msg}")

        try:
            payload = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise MediaProbeError(f"Invalid ffprobe JSON output for '{resolved.name}': {exc}") from exc

        streams = payload.get("streams") or []
        if not streams:
            raise MediaProbeError(f"No video stream found in '{resolved.name}'")

        v_stream = streams[0]
        codec_name = str(v_stream.get("codec_name") or "unknown")
        width = int(v_stream.get("width") or 0)
        height = int(v_stream.get("height") or 0)

        rate_raw = v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "30/1"
        if rate_raw == "0/0":
            rate_raw = v_stream.get("r_frame_rate") or "30/1"
        fps = _parse_rational_fps(str(rate_raw))

        duration_sec_raw = v_stream.get("duration") or (payload.get("format") or {}).get("duration")
        if duration_sec_raw is None:
            raise MediaProbeError(f"Unable to determine duration for '{resolved.name}'")

        duration_ms = int(round(float(duration_sec_raw) * 1000.0))
        if duration_ms <= 0:
            raise MediaProbeError(f"Non-positive video duration ({duration_ms} ms) for '{resolved.name}'")

        return duration_ms, fps, width, height, codec_name

    async def prepare_vms_loop_asset(
        self,
        source_video: Path,
        target_fps: int = 30,
        gop_seconds: float = 1.0,
    ) -> VideoMetadata:
        """
        Normalize a source video into an atomic, cached MPEG-TS file with:
        - Constant frame rate (CFR)
        - H.264 High profile, Level 4.1, yuv420p
        - Zero B-frames (-bf 0) for strict monotonic DTS/PTS
        - Fixed closed GOP interval (1.0s) for Avigilon Unity & Alta compatibility
        """
        resolved_src = source_video.resolve()
        if not resolved_src.is_file():
            raise MediaProbeError(f"Source video not found: {resolved_src}")

        file_hash = await asyncio.to_thread(compute_file_sha256, resolved_src)
        gop_frames = max(1, int(round(target_fps * gop_seconds)))
        cache_name = f"{file_hash[:24]}_fps{target_fps}_gop{gop_frames}.ts"
        final_ts_path = self._runtime.normalized_cache_dir / cache_name

        if not final_ts_path.is_file():
            tmp_ts_path = self._runtime.normalized_cache_dir / f".tmp_{os.getpid()}_{cache_name}"
            try:
                cmd = [
                    str(self._runtime.ffmpeg_exe),
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(resolved_src),
                    "-an",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-profile:v",
                    "high",
                    "-level:v",
                    "4.1",
                    "-pix_fmt",
                    "yuv420p",
                    "-bf",
                    "0",
                    "-r",
                    str(target_fps),
                    "-g",
                    str(gop_frames),
                    "-keyint_min",
                    str(gop_frames),
                    "-sc_threshold",
                    "0",
                    "-f",
                    "mpegts",
                    str(tmp_ts_path),
                ]
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=self._env,
                )
                _, stderr = await proc.communicate()
                if proc.returncode != 0:
                    err_msg = stderr.decode("utf-8", errors="replace").strip()
                    raise MediaProbeError(
                        f"FFmpeg normalization failed for '{resolved_src.name}': {err_msg}"
                    )

                # Atomic rename prevents half-written cache files after sudden power loss
                os.replace(tmp_ts_path, final_ts_path)
            finally:
                if tmp_ts_path.exists():
                    try:
                        tmp_ts_path.unlink()
                    except OSError:
                        pass

        duration_ms, fps, width, height, codec_name = await self.probe_video(final_ts_path)
        return VideoMetadata(
            source_path=resolved_src,
            normalized_ts_path=final_ts_path,
            sha256=file_hash,
            duration_ms=duration_ms,
            fps=fps,
            width=width,
            height=height,
            codec_name=codec_name,
        )
