from __future__ import annotations

import asyncio
from dataclasses import asdict
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from orchestrator.api.state import AppContainer, get_container

router = APIRouter(tags=["system"])


class DryRunToggle(BaseModel):
    enabled: bool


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
async def set_bridge_dry_run(
    payload: DryRunToggle,
    container: AppContainer = Depends(get_container),
) -> dict[str, bool]:
    container.bridge.set_dry_run(payload.enabled)
    return {"dry_run": container.bridge.dry_run}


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