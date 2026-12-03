from pathlib import Path
import json
from orchestrator.supervisor.service_control import get_runtime_status, read_active_ports


def test_read_active_ports_and_status(tmp_path):
    assert read_active_ports(tmp_path) == (8080, 8554)
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "active_ports.json").write_text(
        json.dumps({"http_port": 8088, "rtsp_port": 8555}), encoding="utf-8"
    )
    assert read_active_ports(tmp_path) == (8088, 8555)
    status = get_runtime_status(tmp_path)
    assert status.http_port == 8088
    assert status.rtsp_port == 8555
    assert status.overall in ("running", "degraded", "stopped")

def test_service_control_script_and_encoding(tmp_path: Path) -> None:
    import base64
    from orchestrator.supervisor.service_control import build_service_control_script, encode_powershell_script

    spaced_root = tmp_path / "Program Files" / "AvigilonSimulator"
    stop_ps = build_service_control_script(spaced_root, "stop")
    assert "manual_stop.lock" in stop_ps
    assert "Stop-Service -Name 'AvigilonSimOrchestrator' -Force" in stop_ps
    assert "Stop-Service -Name 'AvigilonSimMediaMTX' -Force" in stop_ps

    encoded = encode_powershell_script(stop_ps)
    decoded = base64.b64decode(encoded.encode("ascii")).decode("utf-16le")
    assert decoded == stop_ps

    start_ps = build_service_control_script(spaced_root, "start")
    assert "Remove-Item -Path (Join-Path $Root 'data\\manual_stop.lock') -Force" in start_ps