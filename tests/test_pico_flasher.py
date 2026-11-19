import pytest
from httpx import ASGITransport, AsyncClient
from orchestrator.api.app import create_app
from orchestrator.serial_bridge.pico_flasher import PicoFlasher, find_rp2040_bootsel_drive

@pytest.mark.asyncio
async def test_pico_flasher_writes_uf2_to_bootsel_drive(tmp_path):
    uf2 = tmp_path / "avigilon_card_bridge_pico.uf2"
    uf2.write_bytes(b"UF2\n" * 64)
    rpi_drive = tmp_path / "RPI-RP2"
    rpi_drive.mkdir()
    (rpi_drive / "INFO_UF2.TXT").write_text("UF2 Bootloader v3.0\nModel: Raspberry Pi RP2\n")

    assert find_rp2040_bootsel_drive([rpi_drive]) == rpi_drive

    async def noop_disconnect():
        return None

    flasher = PicoFlasher(
        uf2_path=uf2,
        get_connected_port=lambda: None,
        disconnect_bridge=noop_disconnect,
        search_roots=[rpi_drive],
    )
    tel = await flasher.flash_pico(allow_serial_reboot=False)
    assert tel.state == "success"
    assert (rpi_drive / "avigilon_card_bridge_pico.uf2").read_bytes() == uf2.read_bytes()

@pytest.mark.asyncio
async def test_api_auto_flash_toggle(tmp_path):
    (tmp_path / "bin").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin" / "mediamtx.exe").write_bytes(b"MZ")
    app = create_app(app_root=tmp_path)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/bridge/auto-flash", json={"enabled": False})
        assert res.status_code == 200
        assert res.json()["auto_flash_enabled"] is False