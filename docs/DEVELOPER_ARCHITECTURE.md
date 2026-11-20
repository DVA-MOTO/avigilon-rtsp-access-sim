# System Architecture & Internals Reference

## 1. Container & Subsystem Architecture

    +-----------------------------------------------------------------------------------+
    | Windows Host (WinSW Background Services or Portable Mode)                         |
    |                                                                                   |
    |  +-------------------------+   HTTP/WS (8080*)   +-----------------------------+  |
    |  | Operator Browser (React)| <-----------------> | FastAPI Control Plane       |  |
    |  +-------------------------+                     | (orchestrator/api/*)        |  |
    |                                                  +------+--------+-------+-----+  |
    |                                                         |        |       |        |
    |  +-------------------------+   15ms PTS Loop     +------v---+ +--v----+ +v-----+  |
    |  | GStreamer Loop Workers  | ------------------> | Event    | |SQLite | |ONVIF |  |
    |  | (Win32 Job Objects)     |                     | Scheduler| |WAL DB | |Svc   |  |
    |  +------------+------------+                     +----+-----+ +-------+ +------+  |
    |               | RTSP/TCP Push                         |                           |
    |               v                                       v                           |
    |  +-------------------------+   REST API          +-----------------------------+  |
    |  | MediaMTX RTSP/WebRTC    | <------------------ | HardwareBridgeDriver +      |  |
    |  | Broker (8554/8555*)     |  HealthWatchdog     | PicoFlasher (USB / UF2)     |  |
    |  +------------+------------+                     +--------------+--------------+  |
    +---------------|-------------------------------------------------|-----------------+
                    | RTSP/RTP (H.264, Fixed GOP)                     v
                    v                                  +-----------------------------+
      +---------------------------+                    | Raspberry Pi Pico H (RP2040)|
      | Avigilon Unity Video /    |                    +------+---------------+------+
      | Alta Cloud Connector      |           Wiegand D0/D1   |               | OSDP RS-485
      +---------------------------+                           v               v
                                                       +-----------------------------+
                                                       | Mercury MP1501 / OP-CR-SDC  |
                                                       +-----------------------------+

## 2. Core Runtime Pipelines

### Media Normalization & Seamless RTSP Looping (`orchestrator/media/`)
1. `media_prober.py` inspects uploaded clips with `ffprobe` and transcodes them via `ffmpeg` into `data/normalized_cache/<slug>_<hash>.ts` (`libx264 -preset veryfast -tune zerolatency -profile:v high -level 4.1 -pix_fmt yuv420p -bf 0 -g <fps> -keyint_min <fps> -sc_threshold 0`).
2. `pipeline_builder.py` and `stream_worker.py` run `gst-launch-1.0` with `multifilesrc loop=true ! tsdemux ! h264parse config-interval=-1 ! rtspclientsink protocols=tcp`. Looping occurs inside the pipeline so Avigilon Unity/Alta never see an RTSP `TEARDOWN`.

### Circular PTS Clock & Event Scheduler (`orchestrator/scheduler/`)
1. Each `StreamWorker` computes monotonic elapsed time from `loop_epoch_monotonic`: `loop_index = int(elapsed_ms // duration_ms)` and `current_pts_ms = elapsed_ms % duration_ms`.
2. `pts_clock.py` wraps negative/positive latency offsets modulo `duration_ms` (`(trigger_pts_ms + latency_offset_ms) % duration_ms`) and `EventScheduler` evaluates crossings every `15ms`, deduplicating `(event_id, fired_loop)`.

## 3. SQLite WAL Schema (`orchestrator/storage/database.py`)

File: `data/simulator.db` (`PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON;`).
- **`streams`**: `id PK`, `slug UNIQUE`, `name`, `video_path`, `duration_ms`, `target_fps`, `gop_seconds`, `enabled`
- **`panel_targets`**: `id PK`, `name`, `panel_model`, `reader_port`, `protocol`, `hardware_channel`, `osdp_address`, `pulse_width_us`, `pulse_interval_us`
- **`scheduled_events`**: `id PK`, `stream_id FK`, `panel_target_id FK`, `label`, `trigger_pts_ms`, `latency_offset_ms`, `credential_format`, `facility_code`, `card_number`, `raw_hex`, `loop_interval`, `enabled`
- **`trigger_audit_log`**: `id AUTOINCREMENT PK`, `event_id`, `stream_slug`, `panel_target_name`, `protocol`, `credential_summary`, `pts_ms`, `loop_index`, `status`, `detail`, `fired_at`

## 4. Fault-Tolerance & Self-Recovery Matrix

| Layer | Failure Mode | Recovery Mechanism | Module |
| :--- | :--- | :--- | :--- |
| **Services** | Orchestrator / MediaMTX crash or hang | WinSW restarts in `2-3s`; `AvigilonSimWatchdog` probes `/healthz` & `/v3/paths/list` every `60s` | `deploy/windows/*.xml`, `watchdog-check.ps1` |
| **Children** | Orphaned `gst-launch-1.0` / `mediamtx.exe` | Win32 Kernel Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) | `stream_worker.py`, `mediamtx_supervisor.py` |
| **Worker** | Single pipeline exit or `0` RTP bytes (`6s`) | Isolated worker restart with exponential backoff (`1s..30s`) | `stream_worker.py`, `health_watchdog.py` |
| **Serial** | USB unplugged or COM port renumbered | `1.0s` `PING` heartbeat + USB VID:PID & `serial_number` auto-reconnect | `bridge_driver.py` |
| **Firmware** | RP2040 lockup | `rp2040.wdt_begin(500)` hardware watchdog; boot pins `LOW` (High-Z idle) | `firmware/card_bridge/src/main.cpp` |
| **Ports** | Host service holds `8080`/`8554`/`8000` | Pre-bind socket probe + dynamic fallback (`data/active_ports.json`) | `port_manager.py` |
## 5. Non-Blocking Transcoding & Native Service Tray (`EPIC-6` & `EPIC-7`)
- **Non-Blocking FFmpeg Normalization (`media_prober.py` & `stream_manager.py`)**: `POST /api/streams` validates slug uniqueness (`409 Conflict` on duplicates), probes duration via `ffprobe`, persists the stream record, and launches `start_stream_background()`. FFmpeg emits `-progress pipe:1` (`out_time_us`), which `StreamManager` exposes as `transcoding: {slug: pct}` over `/ws/telemetry`.
- **Continuous Loop Framing (`pipeline_builder.py`)**: `multifilesrc loop=true do-timestamp=true ! tsdemux ! h264parse config-interval=-1 ! video/x-h264,stream-format=byte-stream,alignment=au` maintains monotonic running timestamps across infinite loop wraps while `<video loop>` loops browser previews continuously.
- **Native Service Tray (`orchestrator/tray_app.py` & `supervisor/service_control.py`)**: `AvigilonSimTray.exe` renders a Win32 `Shell_NotifyIconW` tray icon and `tkinter` control window to Start, Stop, and Restart `AvigilonSimMediaMTX` and `AvigilonSimOrchestrator` (supporting both WinSW Windows Services with UAC elevation and Portable processes).
## 6. System Settings, Live Console & MediaMTX Auto-Recovery (EPIC-8 & EPIC-9)
- orchestrator/supervisor/diagnostics.py captures a 500-line LogRingBufferHandler, Win32 memory/process metrics, persistent data/simulator_settings.json, cache purge, and .zip diagnostic bundle export.
- HealthWatchdog triggers on_mediamtx_down after 3 consecutive probe failures to automatically respawn mediamtx.exe or restart AvigilonSimMediaMTX.


## 7. Installer Lifecycle & Single-Instance Tray Guard (`EPIC-10`)
- **Single-Instance Tray Mutex (`orchestrator/tray_app.py`)**: Acquires `Local\AvigilonSimTraySingleInstanceMutex` via `CreateMutexW` on startup (`ERROR_ALREADY_EXISTS` exits immediately) so duplicate tray icons cannot spawn.
- **Pre-Install / Pre-Uninstall Process Termination (`build/installer.iss` & `deploy/windows/uninstall-services.ps1`)**: Inno Setup's `PrepareToInstall` and `InitializeUninstall` `[Code]` hooks stop `AvigilonSimOrchestrator` and `AvigilonSimMediaMTX` services and terminate `AvigilonSimTray.exe`, `AvigilonSimOrchestrator.exe`, `gst-launch-1.0.exe`, and `mediamtx.exe` prior to file operations, while `[UninstallDelete]` removes runtime `data\`, `logs\`, `media_library\`, and `runtime\` directories.
---

## Phase 2 Architecture Refinements

### 1. Real-Time Paced RTSP Publisher (UDP/TCP Compatibility)
MediaMTX requires active inboundBytes and in-band SPS/PPS headers to successfully negotiate UDP RTP with VMS clients like Avigilon Unity Video. The publisher pipeline was migrated from GStreamer multifilesrc to a real-time FFmpeg stream copy (fmpeg -re -stream_loop -1 -c:v copy -bsf:v h264_mp4toannexb) to guarantee 1.0x frame pacing and prevent packetization-mode=0 rejection errors.

### 2. Base64 -EncodedCommand for UAC Service Control
Elevating PowerShell commands via Start-Process -Verb RunAs introduces severe quoting and tokenization hazards when paths contain spaces (e.g., C:\Program Files\AvigilonSimulator). All Service Control Manager actions (start, stop, estart) are now serialized to UTF-16LE Base64 strings and executed via powershell.exe -EncodedCommand for bulletproof execution.

### 3. USB CDC BOOTSEL Disconnect Handling (WinError 31)
When sending a 1200-baud DTR reset to trigger the RP2040 BOOTSEL mode on Windows (usbser.sys), the microcontroller immediately detaches from the USB bus. This raises a PermissionError (ERROR_GEN_FAILURE / WinError 31). The PicoFlasher explicitly catches this specific Win32 error as an expected success state and yields to the RPI-RP2 mass-storage mounting routine.

### 4. MediaMTX v1.21.4 Telemetry Adaptation
MediaMTX v1.21+ reports incoming stream traffic under the inboundBytes JSON key rather than ytesReceived. The HealthWatchdog falls back across both keys to prevent false-positive stall detections that would otherwise continuously restart healthy streams.