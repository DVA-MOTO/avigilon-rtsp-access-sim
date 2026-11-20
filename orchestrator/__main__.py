from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict
from logging.handlers import RotatingFileHandler

import uvicorn

from orchestrator.api.app import create_app
from orchestrator.media.runtime_paths import resolve_runtime_environment
from orchestrator.supervisor.port_manager import (
    render_runtime_mediamtx_config,
    resolve_simulator_ports,
    write_active_ports_file,
)


def main() -> None:
    runtime = resolve_runtime_environment()
    if "--resolve-ports" not in sys.argv:
        (runtime.data_dir / "manual_stop.lock").unlink(missing_ok=True)
    ports = resolve_simulator_ports()
    write_active_ports_file(runtime.data_dir, ports)

    template_yml = runtime.app_root / "deploy" / "windows" / "mediamtx.yml"
    if template_yml.is_file():
        render_runtime_mediamtx_config(template_yml, runtime.data_dir / "mediamtx.runtime.yml", ports)

    if "--resolve-ports" in sys.argv:
        print(json.dumps(asdict(ports)))
        return

    log_file = runtime.logs_dir / "orchestrator.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"),
        ],
    )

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