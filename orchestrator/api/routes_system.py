from __future__ import annotations

import asyncio
from dataclasses import asdict
from fastapi import APIRouter, Depends, HTTPException, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from orchestrator.api.state import AppContainer, get_container
from orchestrator.supervisor.diagnostics import (
    SimulatorSettings, build_diagnostic_zip, collect_host_metrics, get_recent_logs,
    load_simulator_settings, purge_normalized_cache, save_simulator_settings,
)
from orchestrator.supervisor.service_control import control_simulator, get_runtime_status

router = APIRouter(tags=["system"])


class BoolToggle(BaseModel):
    enabled: bool


class SettingsUpdatePayload(BaseModel):
    http_port: int = Field(default=8080, ge=1024, le=65535)
    rtsp_port: int = Field(default=8554, ge=554, le=65535)
    webrtc_port: int = Field(default=8889, ge=1024, le=65535)
    mediamtx_api_port: int = Field(default=9997, ge=1024, le=65535)
    onvif_enabled: bool = True
    preferred_lan_ip: str = ""
    preferred_com_port: str = ""


@router.get("/healthz")
async def healthz(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    db_ok = await container.db.integrity_check()
    wd = container.watchdog.status()
    return {
        "status": "ok" if db_ok == "ok" else "degraded",
        "db_integrity": db_ok,
        "mediamtx_reachable": wd.mediamtx_reachable,
        "active_streams": len(container.stream_manager.get_all_snapshots()),
        "ports": asdict(container.ports),
    }


@router.get("/api/ports")
async def get_ports(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    return asdict(container.ports)


@router.get("/api/telemetry")
async def get_telemetry(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    return container.build_telemetry_payload()


@router.post("/api/bridge/dry-run")
async def set_bridge_dry_run(payload: BoolToggle, container: AppContainer = Depends(get_container)) -> dict[str, bool]:
    container.bridge.set_dry_run(payload.enabled)
    return {"dry_run": container.bridge.dry_run}


@router.post("/api/bridge/flash")
async def flash_pico_bridge(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    try:
        tel = await container.flasher.flash_pico(allow_serial_reboot=True)
        return asdict(tel)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/bridge/auto-flash")
async def set_pico_auto_flash(payload: BoolToggle, container: AppContainer = Depends(get_container)) -> dict[str, bool]:
    container.flasher.set_auto_flash(payload.enabled)
    return {"auto_flash_enabled": container.flasher.auto_flash_enabled}


@router.get("/api/system/metrics")
async def system_metrics(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    metrics = await asyncio.to_thread(collect_host_metrics, container.runtime)
    svc = await asyncio.to_thread(get_runtime_status, container.runtime.app_root)
    return {**metrics, "services": asdict(svc), "active_ports": asdict(container.ports)}


@router.get("/api/system/logs")
async def system_logs(limit: int = 200, level: str = "ALL", container: AppContainer = Depends(get_container)) -> dict[str, object]:
    lines = await asyncio.to_thread(get_recent_logs, container.runtime.logs_dir, limit, level)
    return {"lines": lines}


@router.get("/api/system/diagnostic-bundle")
async def download_diagnostic_bundle(container: AppContainer = Depends(get_container)) -> Response:
    payload = container.build_telemetry_payload()
    blob = await asyncio.to_thread(build_diagnostic_zip, container.runtime, payload)
    return Response(content=blob, media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="avigilon-sim-diagnostics.zip"'})


@router.get("/api/system/settings")
async def get_settings(container: AppContainer = Depends(get_container)) -> dict[str, object]:
    saved = load_simulator_settings(container.runtime.data_dir)
    return {"saved": asdict(saved), "active_ports": asdict(container.ports)}


@router.post("/api/system/settings")
async def update_settings(payload: SettingsUpdatePayload, container: AppContainer = Depends(get_container)) -> dict[str, object]:
    cfg = SimulatorSettings(**payload.model_dump())
    save_simulator_settings(container.runtime.data_dir, cfg)
    return {"saved": asdict(cfg), "restart_required": True}


@router.post("/api/system/cache/purge")
async def purge_cache(container: AppContainer = Depends(get_container)) -> dict[str, int]:
    removed = await asyncio.to_thread(purge_normalized_cache, container.runtime.normalized_cache_dir)
    return {"removed_files": removed}


@router.post("/api/system/services/{action}")
async def run_service_action(action: str, container: AppContainer = Depends(get_container)) -> dict[str, str]:
    if action not in ("start", "stop", "restart"):
        raise HTTPException(status_code=400, detail="Unsupported service action")
    asyncio.create_task(asyncio.to_thread(control_simulator, container.runtime.app_root, action))
    return {"status": "dispatched", "action": action}


@router.websocket("/ws/telemetry")
async def ws_telemetry(ws: WebSocket) -> None:
    container: AppContainer = ws.app.state.container
    await container.hub.connect(ws)
    try:
        while True:
            await ws.send_json(container.build_telemetry_payload())
            await asyncio.sleep(0.25)
    except (WebSocketDisconnect, Exception):
        await container.hub.disconnect(ws)