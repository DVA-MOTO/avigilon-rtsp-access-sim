import zipfile, io
import httpx
import pytest
from orchestrator.api.app import create_app
from orchestrator.media.runtime_paths import resolve_runtime_environment
from orchestrator.supervisor.diagnostics import (
    SimulatorSettings, build_diagnostic_zip, collect_host_metrics,
    load_simulator_settings, purge_normalized_cache, save_simulator_settings,
)

@pytest.mark.asyncio
async def test_diagnostics_settings_and_system_endpoints(tmp_path):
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
        r_s = await client.post("/api/system/settings", json=saved.__dict__)
        assert r_s.status_code == 200 and r_s.json()["restart_required"] is True