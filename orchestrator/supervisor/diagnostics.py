from __future__ import annotations

import ctypes
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import zipfile
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from orchestrator.media.runtime_paths import RuntimeEnvironment


class LogRingBufferHandler(logging.Handler):
    """Captures formatted application logs in a bounded ring buffer for the Web UI console."""

    def __init__(self, capacity: int = 500) -> None:
        super().__init__()
        self._lines: deque[str] = deque(maxlen=capacity)
        self.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._lines.append(self.format(record))
        except Exception:
            pass

    def tail(self, limit: int = 200, level_filter: str = "ALL") -> list[str]:
        items = list(self._lines)
        if level_filter == "WARN_ERR":
            items = [l for l in items if "[WARNING]" in l or "[ERROR]" in l]
        elif level_filter == "STREAMS":
            items = [l for l in items if "stream_worker" in l or "health_watchdog" in l or "media_prober" in l]
        elif level_filter == "BRIDGE":
            items = [l for l in items if "serial_bridge" in l or "pico_flasher" in l or "event_scheduler" in l]
        return items[-max(1, min(500, limit)):]


_RING_HANDLER = LogRingBufferHandler(capacity=500)


def install_log_ring_handler() -> LogRingBufferHandler:
    root = logging.getLogger()
    if _RING_HANDLER not in root.handlers:
        root.addHandler(_RING_HANDLER)
    return _RING_HANDLER


def get_recent_logs(log_dir: Path, limit: int = 200, level_filter: str = "ALL") -> list[str]:
    in_mem = _RING_HANDLER.tail(limit=limit, level_filter=level_filter)
    if len(in_mem) >= 25:
        return in_mem
    log_file = log_dir / "orchestrator.log"
    if not log_file.is_file():
        return in_mem
    try:
        lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]
        if level_filter == "WARN_ERR":
            lines = [l for l in lines if "[WARNING]" in l or "[ERROR]" in l]
        elif level_filter == "STREAMS":
            lines = [l for l in lines if "stream_worker" in l or "health_watchdog" in l]
        elif level_filter == "BRIDGE":
            lines = [l for l in lines if "serial_bridge" in l or "pico_flasher" in l]
        return lines[-limit:]
    except Exception:
        return in_mem


@dataclass(slots=True)
class SimulatorSettings:
    http_port: int = 8080
    rtsp_port: int = 8554
    webrtc_port: int = 8889
    mediamtx_api_port: int = 9997
    onvif_enabled: bool = True
    preferred_lan_ip: str = ""
    preferred_com_port: str = ""


def load_simulator_settings(data_dir: Path) -> SimulatorSettings:
    cfg_path = data_dir / "simulator_settings.json"
    if not cfg_path.is_file():
        return SimulatorSettings()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        return SimulatorSettings(
            http_port=int(raw.get("http_port", 8080)),
            rtsp_port=int(raw.get("rtsp_port", 8554)),
            webrtc_port=int(raw.get("webrtc_port", 8889)),
            mediamtx_api_port=int(raw.get("mediamtx_api_port", 9997)),
            onvif_enabled=bool(raw.get("onvif_enabled", True)),
            preferred_lan_ip=str(raw.get("preferred_lan_ip", "")).strip(),
            preferred_com_port=str(raw.get("preferred_com_port", "")).strip(),
        )
    except Exception:
        return SimulatorSettings()


def save_simulator_settings(data_dir: Path, settings: SimulatorSettings) -> SimulatorSettings:
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / "simulator_settings.json"
    tmp = data_dir / f".tmp_settings_{os.getpid()}.json"
    tmp.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    os.replace(tmp, target)
    return settings


def _win32_memory_stats() -> tuple[int, int, float]:
    if sys.platform != "win32":
        return 0, 0, 0.0

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))  # type: ignore[attr-defined]
    total_mb = int(stat.ullTotalPhys // (1024 * 1024))
    used_mb = int((stat.ullTotalPhys - stat.ullAvailPhys) // (1024 * 1024))
    return used_mb, total_mb, float(stat.dwMemoryLoad)


def _list_simulator_processes() -> list[dict[str, object]]:
    if sys.platform != "win32":
        return []
    targets = {"avigilonsimorchestrator.exe", "mediamtx.exe", "gst-launch-1.0.exe", "ffmpeg.exe", "python.exe"}
    procs: list[dict[str, object]] = []
    try:
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"], text=True, stderr=subprocess.DEVNULL,
            timeout=2.0, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        for line in out.splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 5 and parts[0].lower() in targets:
                mem_digits = "".join(ch for ch in parts[4] if ch.isdigit())
                mem_mb = round(int(mem_digits) / 1024.0, 1) if mem_digits else 0.0
                procs.append({"name": parts[0], "pid": int(parts[1]), "memory_mb": mem_mb})
    except Exception:
        pass
    return procs


def collect_host_metrics(runtime: RuntimeEnvironment) -> dict[str, object]:
    ram_used_mb, ram_total_mb, ram_pct = _win32_memory_stats()
    disk = shutil.disk_usage(runtime.app_root)
    cache_bytes = sum(f.stat().st_size for f in runtime.normalized_cache_dir.glob("*") if f.is_file())
    media_bytes = sum(f.stat().st_size for f in runtime.media_library_dir.glob("*") if f.is_file())
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "cpu_count": os.cpu_count() or 1,
        "ram_used_mb": ram_used_mb,
        "ram_total_mb": ram_total_mb,
        "ram_percent": ram_pct,
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "cache_size_mb": round(cache_bytes / (1024**2), 2),
        "media_size_mb": round(media_bytes / (1024**2), 2),
        "processes": _list_simulator_processes(),
    }


def purge_normalized_cache(cache_dir: Path) -> int:
    removed = 0
    for item in cache_dir.glob("*"):
        if item.is_file():
            try:
                item.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def build_diagnostic_zip(runtime: RuntimeEnvironment, telemetry_snapshot: dict[str, object]) -> bytes:
    buf = io.BytesIO()
    max_log_bytes = 512 * 1024
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("telemetry_snapshot.json", json.dumps(telemetry_snapshot, indent=2, default=str))
        zf.writestr("recent_logs.txt", "\n".join(get_recent_logs(runtime.logs_dir, limit=500)))
        for name in ("active_ports.json", "simulator_settings.json", "mediamtx.runtime.yml"):
            p = runtime.data_dir / name
            if p.is_file():
                try:
                    zf.writestr(name, p.read_bytes())
                except OSError:
                    pass
        for log_file in runtime.logs_dir.glob("*.log"):
            if log_file.is_file():
                try:
                    size = log_file.stat().st_size
                    with log_file.open("rb") as fh:
                        if size > max_log_bytes:
                            fh.seek(size - max_log_bytes)
                        zf.writestr(f"logs/{log_file.name}", fh.read())
                except OSError:
                    pass
    return buf.getvalue()