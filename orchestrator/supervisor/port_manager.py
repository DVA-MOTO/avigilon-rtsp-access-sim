from __future__ import annotations

import json
import logging
import os
import re
import socket
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PortAllocation:
    """Validated, conflict-free TCP/UDP port assignments for the simulator."""

    http_port: int
    rtsp_port: int
    rtp_udp_port: int
    rtcp_udp_port: int
    webrtc_port: int
    webrtc_udp_port: int
    mediamtx_api_port: int
    reassigned: dict[str, dict[str, object]] = field(default_factory=dict)


def can_bind_tcp(host: str, port: int) -> bool:
    """Verify OS-level TCP bind availability (catches active listeners and WinNAT exclusions)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def can_bind_udp(host: str, port: int) -> bool:
    """Verify OS-level UDP bind availability."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def identify_port_owner(port: int, protocol: str = "TCP") -> str:
    """Best-effort lookup of the Windows PID and process name holding a conflicted port."""
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", protocol.upper()],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2.0,
        )
        pattern = re.compile(rf"^\s*{protocol.upper()}\s+\S+:{port}\s+", re.IGNORECASE)
        for line in out.splitlines():
            if pattern.match(line):
                parts = line.split()
                pid = parts[-1]
                if pid.isdigit():
                    task_out = subprocess.check_output(
                        ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                        text=True,
                        stderr=subprocess.DEVNULL,
                        timeout=2.0,
                    ).strip()
                    proc_name = task_out.split(",")[0].strip('"') if task_out else "unknown"
                    return f"PID {pid} ({proc_name})"
    except Exception:
        pass
    return "OS reserved / excluded port range"


def _pick_tcp_port(name: str, preferred: int, fallbacks: list[int], host: str, reassigned: dict[str, dict[str, object]]) -> int:
    if can_bind_tcp(host, preferred):
        return preferred
    owner = identify_port_owner(preferred, "TCP")
    for candidate in fallbacks:
        if can_bind_tcp(host, candidate):
            reassigned[name] = {"requested": preferred, "assigned": candidate, "conflict_owner": owner}
            logger.warning("Port conflict on TCP %d (%s); reassigned %s -> %d", preferred, owner, name, candidate)
            return candidate
    raise RuntimeError(f"No free TCP port available for {name} (tried {preferred} and {fallbacks})")


def _pick_udp_port(name: str, preferred: int, fallbacks: list[int], host: str, reassigned: dict[str, dict[str, object]]) -> int:
    if can_bind_udp(host, preferred):
        return preferred
    owner = identify_port_owner(preferred, "UDP")
    for candidate in fallbacks:
        if can_bind_udp(host, candidate):
            reassigned[name] = {"requested": preferred, "assigned": candidate, "conflict_owner": owner}
            logger.warning("Port conflict on UDP %d (%s); reassigned %s -> %d", preferred, owner, name, candidate)
            return candidate
    raise RuntimeError(f"No free UDP port available for {name} (tried {preferred} and {fallbacks})")


def _pick_rtp_rtcp_pair(preferred_rtp: int, host: str, reassigned: dict[str, dict[str, object]]) -> tuple[int, int]:
    candidates = [preferred_rtp, 18000, 18010, 18020, 18030, 18040, 18050]
    for rtp in candidates:
        rtcp = rtp + 1
        if can_bind_udp(host, rtp) and can_bind_udp(host, rtcp):
            if rtp != preferred_rtp:
                owner = identify_port_owner(preferred_rtp, "UDP")
                reassigned["rtp_rtcp_udp"] = {
                    "requested": f"{preferred_rtp}-{preferred_rtp + 1}",
                    "assigned": f"{rtp}-{rtcp}",
                    "conflict_owner": owner,
                }
                logger.warning("Port conflict on UDP %d-%d (%s); reassigned RTP/RTCP -> %d-%d", preferred_rtp, preferred_rtp + 1, owner, rtp, rtcp)
            return rtp, rtcp
    raise RuntimeError("No free adjacent UDP port pair available for RTP/RTCP")


def resolve_simulator_ports(
    http_port: int | None = None,
    rtsp_port: int | None = None,
    webrtc_port: int | None = None,
    mediamtx_api_port: int | None = None,
) -> PortAllocation:
    """Probe and allocate guaranteed-bindable TCP/UDP ports with automatic fallback."""
    req_http = http_port or int(os.environ.get("AVIGILON_SIM_HTTP_PORT", "8080"))
    req_rtsp = rtsp_port or int(os.environ.get("AVIGILON_SIM_RTSP_PORT", "8554"))
    req_webrtc = webrtc_port or int(os.environ.get("AVIGILON_SIM_WEBRTC_PORT", "8889"))
    req_api = mediamtx_api_port or int(os.environ.get("AVIGILON_SIM_MEDIAMTX_API_PORT", "9997"))

    reassigned: dict[str, dict[str, object]] = {}
    chosen_http = _pick_tcp_port("http_port", req_http, [8088, 8090, 8180, 18080, 18081, 18082], "0.0.0.0", reassigned)
    chosen_rtsp = _pick_tcp_port("rtsp_port", req_rtsp, [8555, 8556, 18554, 18555, 18556], "0.0.0.0", reassigned)
    chosen_rtp, chosen_rtcp = _pick_rtp_rtcp_pair(8000, "0.0.0.0", reassigned)
    chosen_webrtc = _pick_tcp_port("webrtc_port", req_webrtc, [8890, 18889, 18890, 18891], "0.0.0.0", reassigned)
    chosen_webrtc_udp = _pick_udp_port("webrtc_udp_port", 8189, [8190, 18189, 18190, 18191], "0.0.0.0", reassigned)
    chosen_api = _pick_tcp_port("mediamtx_api_port", req_api, [9998, 19997, 19998, 19999], "127.0.0.1", reassigned)

    return PortAllocation(
        http_port=chosen_http,
        rtsp_port=chosen_rtsp,
        rtp_udp_port=chosen_rtp,
        rtcp_udp_port=chosen_rtcp,
        webrtc_port=chosen_webrtc,
        webrtc_udp_port=chosen_webrtc_udp,
        mediamtx_api_port=chosen_api,
        reassigned=reassigned,
    )


def render_runtime_mediamtx_config(template_path: Path, output_path: Path, ports: PortAllocation) -> Path:
    """Render a runtime mediamtx.yml bound to the verified conflict-free ports."""
    raw = template_path.read_text(encoding="utf-8-sig").lstrip("\ufeff")
    replacements = {
        r"^apiAddress:.*$": f"apiAddress: 127.0.0.1:{ports.mediamtx_api_port}",
        r"^rtspAddress:.*$": f"rtspAddress: :{ports.rtsp_port}",
        r"^rtpAddress:.*$": f"rtpAddress: :{ports.rtp_udp_port}",
        r"^rtcpAddress:.*$": f"rtcpAddress: :{ports.rtcp_udp_port}",
        r"^webrtcAddress:.*$": f"webrtcAddress: :{ports.webrtc_port}",
        r"^webrtcLocalUDPAddress:.*$": f"webrtcLocalUDPAddress: :{ports.webrtc_udp_port}",
    }
    rendered = raw
    for pattern, repl in replacements.items():
        rendered = re.sub(pattern, repl, rendered, flags=re.MULTILINE)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    return output_path


def write_active_ports_file(data_dir: Path, ports: PortAllocation) -> Path:
    """Persist resolved runtime ports atomically so launchers and watchdogs read exact endpoints."""
    target = data_dir / "active_ports.json"
    tmp = data_dir / f".tmp_ports_{os.getpid()}.json"
    tmp.write_text(json.dumps(asdict(ports), indent=2), encoding="utf-8")
    os.replace(tmp, target)
    return target