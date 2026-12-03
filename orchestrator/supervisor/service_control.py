from __future__ import annotations

import base64
import ctypes
import json
import subprocess
import sys
from ctypes import wintypes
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


def encode_powershell_script(script: str) -> str:
    """Encode a PowerShell script as UTF-16LE Base64 for -EncodedCommand (zero quote escaping hazards)."""
    return base64.b64encode(script.encode("utf-16le")).decode("ascii")


def build_service_control_script(app_root: Path, action: str) -> str:
    """Build the PowerShell service lifecycle script for start, stop, or restart."""
    escaped_root = str(app_root.resolve()).replace("'", "''")
    if action == "stop":
        return (
            "$ErrorActionPreference = 'SilentlyContinue'\n"
            f"$Root = '{escaped_root}'\n"
            "New-Item -ItemType Directory -Force -Path (Join-Path $Root 'data') | Out-Null\n"
            "Set-Content -Path (Join-Path $Root 'data\\manual_stop.lock') -Value 'stopped_by_operator' -Force\n"
            "Stop-Service -Name 'AvigilonSimOrchestrator' -Force\n"
            "Stop-Service -Name 'AvigilonSimMediaMTX' -Force\n"
            "$orchSvc = Join-Path $Root 'AvigilonSimOrchestratorService.exe'\n"
            "$mtxSvc = Join-Path $Root 'AvigilonSimMediaMTXService.exe'\n"
            "if (Test-Path $orchSvc) { & $orchSvc stop | Out-Null }\n"
            "if (Test-Path $mtxSvc) { & $mtxSvc stop | Out-Null }\n"
            "foreach ($p in @('ffmpeg.exe', 'gst-launch-1.0.exe', 'mediamtx.exe')) {\n"
            "    taskkill.exe /F /T /IM $p 2>$null | Out-Null\n"
            "}\n"
        )
    if action == "start":
        return (
            "$ErrorActionPreference = 'SilentlyContinue'\n"
            f"$Root = '{escaped_root}'\n"
            "Remove-Item -Path (Join-Path $Root 'data\\manual_stop.lock') -Force\n"
            "Start-Service -Name 'AvigilonSimMediaMTX'\n"
            "Start-Service -Name 'AvigilonSimOrchestrator'\n"
        )
    return (
        "$ErrorActionPreference = 'SilentlyContinue'\n"
        f"$Root = '{escaped_root}'\n"
        "Remove-Item -Path (Join-Path $Root 'data\\manual_stop.lock') -Force\n"
        "Restart-Service -Name 'AvigilonSimMediaMTX' -Force\n"
        "Start-Sleep -Seconds 1\n"
        "Restart-Service -Name 'AvigilonSimOrchestrator' -Force\n"
    )


def _run_elevated_tray_action(app_root: Path, action: str) -> bool:
    """Elevate AvigilonSimTray.exe directly via ShellExecuteExW so Windows UAC shows our branded app name & icon."""
    if sys.platform != "win32":
        return False
    tray_exe = app_root / "AvigilonSimTray.exe"
    if getattr(sys, "frozen", False) and Path(sys.executable).name.lower() == "avigilonsimtray.exe":
        target_exe = Path(sys.executable).resolve()
        params = f'--elevated-action {action} --app-root "{app_root.resolve()}"'
    elif tray_exe.is_file():
        target_exe = tray_exe.resolve()
        params = f'--elevated-action {action} --app-root "{app_root.resolve()}"'
    else:
        return False

    SEE_MASK_NOCLOSEPROCESS = 0x00000040

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", wintypes.ULONG),
            ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD),
            ("hIconOrMonitor", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE),
        ]

    sei = SHELLEXECUTEINFOW()
    sei.cbSize = ctypes.sizeof(SHELLEXECUTEINFOW)
    sei.fMask = SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb = "runas"
    sei.lpFile = str(target_exe)
    sei.lpParameters = params
    sei.lpDirectory = str(app_root.resolve())
    sei.nShow = 0  # SW_HIDE

    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):  # type: ignore[attr-defined]
        return True  # User canceled UAC prompt; do not fall back to PowerShell UAC
    if sei.hProcess:
        ctypes.windll.kernel32.WaitForSingleObject(sei.hProcess, 30000)  # type: ignore[attr-defined]
        ctypes.windll.kernel32.CloseHandle(sei.hProcess)  # type: ignore[attr-defined]
    return True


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
    if status.mode == "service":
        if is_admin():
            encoded = encode_powershell_script(build_service_control_script(app_root, action))
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return
        if _run_elevated_tray_action(app_root, action):
            return
        encoded = encode_powershell_script(build_service_control_script(app_root, action))
        launcher = (
            "Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait "
            f"-ArgumentList '-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-EncodedCommand','{encoded}'"
        )
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", launcher],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return

    if action in ("stop", "restart"):
        for exe in ("AvigilonSimOrchestrator.exe", "ffmpeg.exe", "gst-launch-1.0.exe", "mediamtx.exe"):
            subprocess.run(["taskkill", "/F", "/T", "/IM", exe], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if action in ("start", "restart"):
        orch_exe = app_root / "AvigilonSimOrchestrator.exe"
        if orch_exe.is_file():
            subprocess.Popen([str(orch_exe)], cwd=str(app_root), creationflags=subprocess.CREATE_NO_WINDOW)