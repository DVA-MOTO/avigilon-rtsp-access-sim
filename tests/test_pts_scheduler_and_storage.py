import pytest
from httpx import ASGITransport, AsyncClient
from orchestrator.api.app import create_app
from orchestrator.scheduler.pts_clock import compute_effective_pts_ms, evaluate_loop_crossing

def test_pts_circular_wrap_and_crossing():
    assert compute_effective_pts_ms(100, -400, 10000) == 9700
    assert compute_effective_pts_ms(9800, 500, 10000) == 300
    assert evaluate_loop_crossing(4950, 0, 5020, 0, 5000) == 0
    assert evaluate_loop_crossing(9990, 0, 20, 1, 9995) == 0
    assert evaluate_loop_crossing(9990, 0, 20, 1, 10) == 1

@pytest.mark.asyncio
async def test_api_end_to_end_dry_run_trigger(tmp_path):
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin" / "mediamtx.exe").write_bytes(b"MZ")

    app = create_app(app_root=tmp_path)
    container = app.state.container
    await container.db.initialize()
    container.bridge.set_dry_run(True)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        hz = await client.get("/healthz")
        assert hz.status_code == 200
        assert hz.json()["db_integrity"] == "ok"

        targets = (await client.get("/api/targets")).json()
        assert len(targets) >= 3

        trig = await client.post(
            "/api/trigger/manual",
            json={
                "panel_target_id": targets[0]["id"],
                "credential_format": "WIEGAND_26",
                "facility_code": 120,
                "card_number": 54321,
            },
        )
        assert trig.status_code == 200
        assert trig.json()["status"] == "DRY_RUN"