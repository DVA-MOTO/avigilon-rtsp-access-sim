from __future__ import annotations

import asyncio
import json
from dataclasses import asdict, dataclass, field
from fastapi import Request, WebSocket

from orchestrator.media.media_prober import MediaProber
from orchestrator.media.onvif_responder import OnvifProfileSService
from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder
from orchestrator.media.runtime_paths import RuntimeEnvironment
from orchestrator.media.stream_manager import StreamManager
from orchestrator.scheduler.event_scheduler import EventScheduler
from orchestrator.serial_bridge.bridge_driver import HardwareBridgeDriver
from orchestrator.serial_bridge.pico_flasher import PicoFlasher
from orchestrator.storage.database import DatabaseManager
from orchestrator.storage.models import TriggerAuditRecord
from orchestrator.storage.repositories import SimulatorRepository
from orchestrator.supervisor.health_watchdog import HealthWatchdog
from orchestrator.supervisor.port_manager import PortAllocation


class TelemetryHub:
    """Manages active WebSocket clients for live PTS and trigger audit broadcasts."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast_json(self, message: dict[str, object]) -> None:
        async with self._lock:
            targets = list(self._clients)
        if not targets:
            return
        payload = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._clients.discard(ws)


@dataclass(slots=True)
class AppContainer:
    runtime: RuntimeEnvironment
    db: DatabaseManager
    repo: SimulatorRepository
    prober: MediaProber
    builder: GStreamerPipelineBuilder
    stream_manager: StreamManager
    bridge: HardwareBridgeDriver
    flasher: PicoFlasher
    scheduler: EventScheduler
    watchdog: HealthWatchdog
    onvif: OnvifProfileSService
    ports: PortAllocation
    hub: TelemetryHub = field(default_factory=TelemetryHub)
    http_port: int = 8080
    rtsp_port: int = 8554

    async def on_trigger_fired(self, record: TriggerAuditRecord) -> None:
        await self.hub.broadcast_json({"type": "trigger_audit", "record": record.model_dump()})

    def build_telemetry_payload(self) -> dict[str, object]:
        return {
            "type": "telemetry",
            "ports": asdict(self.ports),
            "bridge": asdict(self.bridge.telemetry()), "flasher": asdict(self.flasher.telemetry()),
            "watchdog": asdict(self.watchdog.status()),
            "streams": [asdict(s) for s in self.stream_manager.get_all_snapshots()], "transcoding": self.stream_manager.get_transcoding_status(),
        }


def get_container(request: Request) -> AppContainer:
    return request.app.state.container  # type: ignore[no-any-return]