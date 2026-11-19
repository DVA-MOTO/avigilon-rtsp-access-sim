import asyncio
import io
import zipfile
from dataclasses import asdict

import httpx
import pytest

from orchestrator.api.app import create_app
from orchestrator.media.media_prober import MediaProber
from orchestrator.media.pipeline_builder import GStreamerPipelineBuilder
from orchestrator.media.runtime_paths import resolve_runtime_environment
from orchestrator.media.stream_manager import StreamManager
from orchestrator.serial_bridge.bridge_driver import HardwareBridgeDriver
from orchestrator.supervisor.diagnostics import (
    SimulatorSettings,
    build_diagnostic_zip,
    collect_host_metrics,
    load_simulator_settings,
    purge_normalized_cache,
    save_simulator_settings,
)
from orchestrator.supervisor.health_watchdog import HealthWatchdog


@pytest.mark.asyncio
async def test_diagnostics_settings_and_system_endpoints(tmp_path):
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin" / "mediamtx.exe").write_bytes(b"")

    rt = resolve_runtime_environment(app_root=tmp_path)
    dummy_ts = rt.normalized_cache_dir / "sample.ts"
    dummy_ts.write_bytes(b"0" * 2048)

    metrics = collect_host_metrics(rt)
    assert metrics["cpu_count"] >= 1
    assert metrics["cache_size_mb"] >= 0.0

    saved = save_simulator_settings(rt.data_dir, SimulatorSettings(http_port=8095, rtsp_port=8559, onvif_enabled=False))
    assert load_simulator_settings(rt.data_dir).http_port == 8095

    zbytes = build_diagnostic_zip(rt, {"ok": True})
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        assert "telemetry_snapshot.json" in zf.namelist()
        assert "simulator_settings.json" in zf.namelist()

    assert purge_normalized_cache(rt.normalized_cache_dir) == 1

    app = create_app(app_root=tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r_m = await client.get("/api/system/metrics")
        assert r_m.status_code == 200
        r_l = await client.get("/api/system/logs?limit=50&level=ALL")
        assert r_l.status_code == 200 and "lines" in r_l.json()
        r_z = await client.get("/api/system/diagnostic-bundle")
        assert r_z.status_code == 200 and r_z.headers["content-type"] == "application/zip"
        r_s = await client.post("/api/system/settings", json=asdict(saved))
        assert r_s.status_code == 200 and r_s.json()["restart_required"] is True


@pytest.mark.asyncio
async def test_watchdog_triggers_mediamtx_recovery_after_three_failures(tmp_path):
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin" / "mediamtx.exe").write_bytes(b"")
    rt = resolve_runtime_environment(app_root=tmp_path)
    mgr = StreamManager(runtime=rt, prober=MediaProber(rt), builder=GStreamerPipelineBuilder(rt))
    bridge = HardwareBridgeDriver(dry_run=True)

    recovered = 0

    async def _on_down() -> None:
        nonlocal recovered
        recovered += 1

    wd = HealthWatchdog(
        stream_manager=mgr,
        bridge=bridge,
        mediamtx_api_url="http://127.0.0.1:59999",
        poll_interval_sec=0.05,
        probe_timeout_sec=0.1,
        on_mediamtx_down=_on_down,
    )
    await wd.start()
    try:
        for _ in range(60):
            if recovered >= 1:
                break
            await asyncio.sleep(0.05)
    finally:
        await wd.stop()

    assert recovered >= 1
    assert wd.status().mediamtx_recoveries >= 1