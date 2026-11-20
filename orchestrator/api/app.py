from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from orchestrator.api.routes_events import router as events_router
from orchestrator.api.routes_streams import router as streams_router
from orchestrator.api.routes_system import router as system_router
from orchestrator.api.state import AppContainer
from orchestrator.media.media_prober import MediaProber
from orchestrator.media.mediamtx_supervisor import EmbeddedMediaMTXSupervisor
from orchestrator.media.onvif_responder import OnvifProfileSService
from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder
from orchestrator.media.runtime_paths import resolve_runtime_environment
from orchestrator.media.stream_manager import StreamManager
from orchestrator.scheduler.event_scheduler import EventScheduler
from orchestrator.serial_bridge.bridge_driver import HardwareBridgeDriver
from orchestrator.serial_bridge.pico_flasher import PicoFlasher
from orchestrator.storage.database import DatabaseManager
from orchestrator.storage.repositories import SimulatorRepository
from orchestrator.supervisor.diagnostics import install_log_ring_handler, load_simulator_settings
from orchestrator.supervisor.health_watchdog import HealthWatchdog
from orchestrator.supervisor.port_manager import (
    PortAllocation, render_runtime_mediamtx_config, resolve_simulator_ports, write_active_ports_file,
)
from orchestrator.supervisor.service_control import control_simulator, get_runtime_status

logger = logging.getLogger(__name__)


def create_app(app_root: Path | None = None, ports: PortAllocation | None = None) -> FastAPI:
    install_log_ring_handler()
    runtime = resolve_runtime_environment(app_root=app_root)
    saved = load_simulator_settings(runtime.data_dir)
    active_ports = ports or resolve_simulator_ports(
        http_port=saved.http_port, rtsp_port=saved.rtsp_port,
        webrtc_port=saved.webrtc_port, mediamtx_api_port=saved.mediamtx_api_port,
    )
    dry_run = os.environ.get("AVIGILON_SIM_DRY_RUN", "false").lower() in ("1", "true", "yes")
    preferred_com = os.environ.get("AVIGILON_SIM_COM_PORT") or saved.preferred_com_port or None

    db = DatabaseManager(runtime.data_dir / "simulator.db")
    repo = SimulatorRepository(db)
    prober = MediaProber(runtime)
    builder = GStreamerPipelineBuilder(runtime)
    stream_manager = StreamManager(runtime=runtime, prober=prober, builder=builder, rtsp_port=active_ports.rtsp_port)
    bridge = HardwareBridgeDriver(preferred_port=preferred_com, dry_run=dry_run)
    flasher = PicoFlasher(
        uf2_path=runtime.bin_dir / "avigilon_card_bridge_pico.uf2",
        get_connected_port=lambda: bridge.telemetry().port, disconnect_bridge=bridge._disconnect,
    )
    scheduler = EventScheduler(repo=repo, stream_manager=stream_manager, bridge=bridge)

    write_active_ports_file(runtime.data_dir, active_ports)
    runtime_mtx_cfg = runtime.data_dir / "mediamtx.runtime.yml"
    template_mtx_cfg = runtime.app_root / "deploy" / "windows" / "mediamtx.yml"
    if template_mtx_cfg.is_file():
        render_runtime_mediamtx_config(template_mtx_cfg, runtime_mtx_cfg, active_ports)
    mtx_supervisor = EmbeddedMediaMTXSupervisor(runtime.mediamtx_exe, runtime_mtx_cfg, active_ports.mediamtx_api_port, rtsp_port=active_ports.rtsp_port)

    async def _recover_mediamtx() -> None:
        st = get_runtime_status(runtime.app_root)
        if st.mode == "service" and st.mediamtx_state != "RUNNING":
            await asyncio.to_thread(control_simulator, runtime.app_root, "start")
        await mtx_supervisor.ensure_running()

    watchdog = HealthWatchdog(
        stream_manager=stream_manager, bridge=bridge,
        mediamtx_api_url=f"http://127.0.0.1:{active_ports.mediamtx_api_port}",
        on_mediamtx_down=_recover_mediamtx,
    )
    onvif = OnvifProfileSService(repo=repo, http_port=active_ports.http_port, rtsp_port=active_ports.rtsp_port)
    container = AppContainer(
        runtime=runtime, db=db, repo=repo, prober=prober, builder=builder, stream_manager=stream_manager,
        bridge=bridge, flasher=flasher, scheduler=scheduler, watchdog=watchdog, onvif=onvif,
        ports=active_ports, http_port=active_ports.http_port, rtsp_port=active_ports.rtsp_port,
    )
    repo.set_change_callback(scheduler.reload_from_repo)
    scheduler._on_trigger_fired = container.on_trigger_fired

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        await db.initialize()
        await mtx_supervisor.ensure_running()
        await bridge.start()
        await flasher.start()
        for stream in await repo.list_streams():
            if not stream.enabled:
                continue
            vid_path = Path(stream.video_path) if Path(stream.video_path).is_absolute() else runtime.media_library_dir / stream.video_path
            if vid_path.is_file():
                try:
                    _, meta = await stream_manager.start_stream(stream.slug, vid_path, stream.target_fps, stream.gop_seconds)
                    if meta.duration_ms != stream.duration_ms:
                        await repo.update_stream(stream.id, payload=type("_U", (), {"model_dump": lambda self, **kw: {}})(), duration_ms=meta.duration_ms)  # type: ignore[arg-type]
                except Exception as exc:
                    logger.error("Failed to auto-start stream '%s': %s", stream.slug, exc)
        await scheduler.start()
        await watchdog.start()
        if saved.onvif_enabled:
            await onvif.start_discovery()
        yield
        await onvif.stop_discovery()
        await watchdog.stop()
        await scheduler.stop()
        await stream_manager.stop_all()
        await flasher.stop()
        await bridge.stop()
        await mtx_supervisor.stop()

    app = FastAPI(title="Avigilon RTSP & Access Control Simulator", version="1.0.0", lifespan=lifespan)
    app.state.container = container
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(streams_router)
    app.include_router(events_router)
    app.include_router(system_router)
    app.include_router(onvif.router)
    if (runtime.web_dist_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=runtime.web_dist_dir / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith(("api/", "ws/", "onvif/", "healthz")):
            raise HTTPException(status_code=404, detail="Not found")
        index_html = runtime.web_dist_dir / "index.html"
        if index_html.is_file():
            return FileResponse(index_html)
        raise HTTPException(status_code=404, detail="Web UI bundle not built yet.")

    return app