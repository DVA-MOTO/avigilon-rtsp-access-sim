from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

import uvicorn

from orchestrator.api.app import create_app
from orchestrator.media.runtime_paths import resolve_runtime_environment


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

    host = os.environ.get("AVIGILON_SIM_HTTP_HOST", "0.0.0.0")
    port = int(os.environ.get("AVIGILON_SIM_HTTP_PORT", "8080"))
    app = create_app(app_root=runtime.app_root)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()