# API Reference, Serial Wire Protocol & Extension Guide

## 1. REST & WebSocket Endpoints

### System, Ports & Pico Flasher (`orchestrator/api/routes_system.py`)
- `GET /healthz`: Returns `{ status, db_integrity, mediamtx_reachable, active_streams, ports }`.
- `GET /api/ports`: Returns active `PortAllocation` (`http_port`, `rtsp_port`, `rtp_udp_port`, `webrtc_port`, `mediamtx_api_port`, `reassigned`).
- `GET /api/telemetry`: Returns live snapshot of `ports`, `bridge`, `flasher`, `watchdog`, and `streams`.
- `POST /api/bridge/dry-run` (`{"enabled": bool}`): Toggles software-only `DRY_RUN` card read simulation.
- `POST /api/bridge/flash`: Triggers 1200-bps DTR `BOOTSEL` reset (if connected) and copies `avigilon_card_bridge_pico.uf2` to `RPI-RP2`.
- `POST /api/bridge/auto-flash` (`{"enabled": bool}`): Enables/disables background `1.5s` auto-flashing of blank/BOOTSEL RP2040 drives.
- `WS /ws/telemetry`: Pushes `{"type": "telemetry", ...}` every `250ms` and `{"type": "trigger_audit", "record": ...}` immediately on card read.

### Streams & Scenario Portability (`orchestrator/api/routes_streams.py`)
- `GET /api/media-files` & `POST /api/media-files/upload`: Lists or uploads sanitized `.mp4`/`.mkv` clips into `media_library/`.
- `GET /api/streams`, `POST /api/streams`, `PATCH /api/streams/{id}`, `DELETE /api/streams/{id}`, `POST /api/streams/{id}/restart`: Manages RTSP stream lifecycle.
- `GET /api/streams/{id}/preview.mp4`: Serves browser-playable MP4 for HTML5 `<video>` timeline scrubbing.
- `GET /api/scenario/export` & `POST /api/scenario/import`: Exports or atomically imports complete JSON scenarios (`panel_targets`, `streams`, `events`).

### Targets, Events & Audit (`orchestrator/api/routes_events.py`)
- `GET /api/targets` & `POST /api/targets`: Lists or creates Mercury MP1501 / Avigilon OP-CR-SDC reader targets.
- `GET /api/events`, `POST /api/events`, `DELETE /api/events/{id}`, `POST /api/events/{id}/fire`: Manages PTS triggers and hot-reloads `EventScheduler`.
- `POST /api/trigger/manual`: Immediately fires a credential bench test.
- `GET /api/audit?limit=50`: Queries persisted records from `trigger_audit_log`.

## 2. RP2040 USB CDC Wire Protocol (`115200 bps`, `\n`-terminated)

- `PING` -> `PONG avigilon-bridge-1.0.0` (resets `500ms` hardware watchdog).
- `WIEGAND <ch> <pw_us> <pi_us> <bits>` -> `OK WIEGAND` (pulses optocoupler `D0`/`D1` on channel `1..4`, `GP2..GP9`).
- `OSDP_RAW <addr> <hex>` -> `OK OSDP` (asserts RS-485 `DE` on `GP14` and transmits on UART1 `GP12`/`GP13` at `9600 bps`).
- `WDT <ms>` -> `OK WDT` (updates RP2040 watchdog timeout).

### Building Firmware (`firmware/card_bridge/`)
    Set-Location "C:\dev\avigilon-rtsp-access-sim\firmware\card_bridge"
    pio run
    Copy-Item ".pio\build\pico\firmware.uf2" "..\..\bin\avigilon_card_bridge_pico.uf2" -Force

## 3. Feature Extension Playbooks

### Adding a New Wiegand Format
1. Add encoder & bounds validation in `orchestrator/serial_bridge/codecs.py` (`encode_credential()`).
2. Add format literal to `CredentialFormat` in `orchestrator/storage/models.py` and `web-ui/src/types.ts`.
3. Add `<option>` in `web-ui/src/components/TimelineEditor.tsx` and run `npm run build` in `web-ui/`.
4. Add unit tests in `tests/test_codecs_and_osdp.py` and run `pytest -v`.

### Debugging Playbook
- **Runtime Logs:** Tail `logs\orchestrator.log` for FFmpeg stderr, port reassignments, and serial reconnects.
- **GStreamer Verbosity:** Set `$env:GST_DEBUG = "3,rtspclientsink:5"` before running `.\Run-DevSimulator.ps1`.
- **Resolved Ports:** Inspect `data\active_ports.json` or `GET http://127.0.0.1:8080/api/ports`.
## 4. Transcode Telemetry & Native Service Control Contracts (`EPIC-6` & `EPIC-7`)
- `WS /ws/telemetry` includes `"transcoding": {"<slug>": <0..100>}` while FFmpeg normalization runs in the background.
- `GET /api/streams` and `POST /api/streams` return `"transcoding_pct"` (`1..100` or `null`) and reject duplicate slugs immediately with HTTP `409 Conflict`.
- `orchestrator/tray_app.py` is compiled via PyInstaller (`--onefile --windowed`) into `AvigilonSimTray.exe` by `build/package-release.ps1` and registered in Start Menu + Common Startup by `build/installer.iss`.
## 5. System Diagnostics & Settings Endpoints (EPIC-8)
- GET /api/system/metrics, GET /api/system/logs?limit=250&level=ALL|WARN_ERR|STREAMS|BRIDGE, GET /api/system/diagnostic-bundle, GET/POST /api/system/settings, POST /api/system/cache/purge, POST /api/system/services/{start|stop|restart}.

