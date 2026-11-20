from __future__ import annotations

import ctypes
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

SERVICE_NAMES = ("AvigilonSimMediaMTX", "AvigilonSimOrchestrator")


@dataclass(frozen=True, slots=True)
class SimulatorRuntimeStatus:
    mode: str  # "service" | "portable"
    mediamtx_state: str
    orchestrator_state: str
    overall: str  # "running" | "degraded" | "stopped"
    http_port: int
    rtsp_port: int


def is_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:
        return False


def _query_sc_state(service_name: str) -> str | None:
    res = subprocess.run(
        ["sc.exe", "query", service_name],
        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if res.returncode != 0:
        return None
    for line in res.stdout.splitlines():
        if "STATE" in line:
            if "RUNNING" in line:
                return "RUNNING"
            if "STOPPED" in line:
                return "STOPPED"
            return "PENDING"
    return "UNKNOWN"


def _is_process_running(exe_name: str) -> bool:
    res = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/NH"],
        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return exe_name.lower() in res.stdout.lower()


def read_active_ports(app_root: Path) -> tuple[int, int]:
    ports_file = app_root / "data" / "active_ports.json"
    if ports_file.is_file():
        try:
            data = json.loads(ports_file.read_text(encoding="utf-8"))
            return int(data.get("http_port", 8080)), int(data.get("rtsp_port", 8554))
        except Exception:
            pass
    return 8080, 8554


def get_runtime_status(app_root: Path) -> SimulatorRuntimeStatus:
    http_port, rtsp_port = read_active_ports(app_root)
    mtx_svc = _query_sc_state("AvigilonSimMediaMTX")
    orch_svc = _query_sc_state("AvigilonSimOrchestrator")
    if mtx_svc is not None or orch_svc is not None:
        m_st = mtx_svc or "NOT_INSTALLED"
        o_st = orch_svc or "NOT_INSTALLED"
        overall = "running" if (m_st == "RUNNING" and o_st == "RUNNING") else ("stopped" if (m_st == "STOPPED" and o_st == "STOPPED") else "degraded")
        return SimulatorRuntimeStatus("service", m_st, o_st, overall, http_port, rtsp_port)

    m_run = _is_process_running("mediamtx.exe")
    o_run = _is_process_running("AvigilonSimOrchestrator.exe")
    m_st = "RUNNING" if m_run else "STOPPED"
    o_st = "RUNNING" if o_run else "STOPPED"
    overall = "running" if (m_run and o_run) else ("stopped" if (not m_run and not o_run) else "degraded")
    return SimulatorRuntimeStatus("portable", m_st, o_st, overall, http_port, rtsp_port)


def control_simulator(app_root: Path, action: str) -> None:
    lock_file = app_root / "data" / "manual_stop.lock"
    if action == "stop":
        try:
            lock_file.parent.mkdir(parents=True, exist_ok=True)
            lock_file.write_text("stopped_by_operator\n", encoding="utf-8")
        except OSError:
            pass
    elif action in ("start", "restart"):
        try:
            lock_file.unlink(missing_ok=True)
        except OSError:
            pass

    status = get_runtime_status(app_root)
    lock_ps = str(lock_file).replace("'", "''")
    if status.mode == "service":
        if action == "start":
            ps_cmd = f"Remove-Item -Path '{lock_ps}' -Force -ErrorAction SilentlyContinue; Start-Service AvigilonSimMediaMTX -ErrorAction SilentlyContinue; Start-Service AvigilonSimOrchestrator -ErrorAction SilentlyContinue"
        elif action == "stop":
            ps_cmd = f"New-Item -ItemType Directory -Force -Path (Split-Path '{lock_ps}') | Out-Null; Set-Content -Path '{lock_ps}' -Value 'stopped_by_operator' -Force; Stop-Service AvigilonSimOrchestrator -Force -ErrorAction SilentlyContinue; Stop-Service AvigilonSimMediaMTX -Force -ErrorAction SilentlyContinue"
        else:
            ps_cmd = f"Remove-Item -Path '{lock_ps}' -Force -ErrorAction SilentlyContinue; Restart-Service AvigilonSimMediaMTX -Force -ErrorAction SilentlyContinue; Restart-Service AvigilonSimOrchestrator -Force -ErrorAction SilentlyContinue"
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
             f"Start-Process powershell.exe -WindowStyle Hidden -Wait {'-Verb RunAs' if not is_admin() else ''} -ArgumentList '-NoProfile -Command {ps_cmd}'"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return

    if action in ("stop", "restart"):
        for exe in ("AvigilonSimOrchestrator.exe", "gst-launch-1.0.exe", "mediamtx.exe"):
            subprocess.run(["taskkill", "/F", "/IM", exe], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if action in ("start", "restart"):
        orch_exe = app_root / "AvigilonSimOrchestrator.exe"
        if orch_exe.is_file():
            subprocess.Popen([str(orch_exe)], cwd=str(app_root), creationflags=subprocess.CREATE_NO_WINDOW)