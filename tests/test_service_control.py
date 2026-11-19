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