from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from orchestrator.media.runtime_paths import RuntimeEnvironment

_STREAM_SLUG_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


class PipelineConfigError(ValueError):
    """Raised when stream pipeline parameters are invalid or unsafe."""


@dataclass(frozen=True, slots=True)
class StreamPipelineSpec:
    """Configuration contract for a single seamless-loop RTSP publisher pipeline."""

    stream_slug: str
    normalized_ts_path: Path
    rtsp_host: str = "127.0.0.1"
    rtsp_port: int = 8554
    rtsp_transport: str = "tcp"
    latency_ms: int = 0

    def validate(self) -> None:
        if not _STREAM_SLUG_PATTERN.match(self.stream_slug):
            raise PipelineConfigError(
                f"Invalid stream_slug '{self.stream_slug}'. Must match [a-zA-Z0-9_-]{{1,64}}."
            )
        if not self.normalized_ts_path.is_file():
            raise PipelineConfigError(
                f"Normalized transport stream not found: {self.normalized_ts_path}"
            )
        if not (1 <= self.rtsp_port <= 65535):
            raise PipelineConfigError(f"Invalid RTSP port: {self.rtsp_port}")
        if self.rtsp_transport not in ("tcp", "udp"):
            raise PipelineConfigError(
                f"Unsupported RTSP transport '{self.rtsp_transport}'. Expected 'tcp' or 'udp'."
            )

    @property
    def publish_rtsp_url(self) -> str:
        return f"rtsp://{self.rtsp_host}:{self.rtsp_port}/{self.stream_slug}"

    @property
    def public_rtsp_url_template(self) -> str:
        return f"rtsp://<HOST_IP>:{self.rtsp_port}/{self.stream_slug}"

    @property
    def webrtc_preview_path(self) -> str:
        return f"/{self.stream_slug}/whep"


class GStreamerPipelineBuilder:
    """Builds Windows-safe gst-launch-1.0.exe argument vectors for seamless RTSP looping."""

    def __init__(self, runtime: RuntimeEnvironment) -> None:
        self._runtime = runtime

    @staticmethod
    def _format_gst_location(path: Path) -> str:
        """
        Convert a Windows Path into a forward-slash path string so GStreamer's
        property parser never misinterprets backslashes as escape sequences.
        """
        return str(path.resolve()).replace("\\", "/")

    def build_command(self, spec: StreamPipelineSpec) -> list[str]:
        """
        Construct the complete gst-launch-1.0.exe CLI argv list.

        Pipeline anatomy:
        1. multifilesrc loop=true: Re-reads the normalized MPEG-TS asset infinitely without
           closing the downstream RTSP TCP/RTP session.
        2. tsdemux: Demuxes elementary H.264 access units cleanly on keyframe boundaries.
        3. h264parse config-interval=-1: Inserts SPS/PPS parameter sets before every IDR
           keyframe so Avigilon Unity and Alta Cloud Connectors lock onto the stream instantly.
        4. rtspclientsink: Publishes over TCP to MediaMTX with monotonic running-time clock.
        """
        spec.validate()
        gst_location = self._format_gst_location(spec.normalized_ts_path)

        return [
            str(self._runtime.gst_launch_exe),
            "-e",
            "-q",
            "multifilesrc",
            f"location={gst_location}",
            "loop=true",
            "!",
            "tsdemux",
            "!",
            "h264parse",
            "config-interval=-1",
            "!",
            "queue",
            "max-size-buffers=60",
            "max-size-time=2000000000",
            "leaky=downstream",
            "!",
            "rtspclientsink",
            f"location={spec.publish_rtsp_url}",
            f"protocols={spec.rtsp_transport}",
            f"latency={spec.latency_ms}",
        ]
