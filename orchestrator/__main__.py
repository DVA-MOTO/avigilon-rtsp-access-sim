from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

import uvicorn

from orchestrator.api.app import create_app
from orchestrator.media.runtime_paths import resolve_runtime_environment
from orchestrator.supervisor.port_manager import resolve_simulator_ports, write_active_ports_file


def main() -> None:
    runtime = resolve_runtime_environment()
    log_file = runtime.logs_dir / "orchestrator.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"),
        ],
    )

    ports = resolve_simulator_ports()
    write_active_ports_file(runtime.data_dir, ports)

    host = os.environ.get("AVIGILON_SIM_HTTP_HOST", "0.0.0.0")
    logging.getLogger("orchestrator").info(
        "Starting Operator Web UI on http://127.0.0.1:%d | RTSP Base rtsp://127.0.0.1:%d",
        ports.http_port,
        ports.rtsp_port,
    )
    app = create_app(app_root=runtime.app_root, ports=ports)
    uvicorn.run(app, host=host, port=ports.http_port, log_level="info")


if __name__ == "__main__":
    main()