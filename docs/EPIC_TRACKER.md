# EPIC_TRACKER.md — Itemized Epics, Tasks & Acceptance Criteria

**Project:** Avigilon RTSP & Access Control Simulator (Windows Portable + Installer)
**Rule:** Zero AI Drift — All code changes must reference an active Task ID below.

## Active Task Queue
- **E1-T1**: MediaMTX Production Configuration & Stream Path Provisioning (`deploy/windows/mediamtx.yml`) — `COMPLETED`
- **E1-T2**: Relocatable Media Runtime Resolver & Seamless Loop GStreamer Pipeline Builder (`orchestrator/media/runtime_paths.py`, `orchestrator/media/pipeline_builder.py`, `orchestrator/media/media_prober.py`) — `COMPLETED`
- **E1-T3**: Isolated Per-Stream Worker Process Manager (`orchestrator/media/stream_worker.py`, `orchestrator/media/stream_manager.py`) — `COMPLETED`
- **E1-T4**: Lightweight ONVIF Profile S Discovery Responder (`orchestrator/media/onvif_responder.py`) — `COMPLETED`
- **E2-T1**: Atomic SQLite WAL Storage & Domain Models (`orchestrator/storage/*`) — `COMPLETED`
- **E2-T2**: PTS-Anchored Trigger Engine with Latency Calibration (`orchestrator/scheduler/*`) — `COMPLETED`
- **E2-T3**: Self-Recovery Health Supervisor & Win32 Power Keep-Alive (`orchestrator/supervisor/*`) — `COMPLETED`
- **E3-T1**: Credential Bit-Packer & Wiegand/OSDP Protocol Codecs (`orchestrator/serial_bridge/codecs.py`) — `COMPLETED`
- **E3-T2**: RP2040 Embedded Bridge Firmware (`firmware/card_bridge/*`) — `COMPLETED`
- **E3-T3**: USB VID:PID + Serial Auto-Discovering Windows Serial Driver (`orchestrator/serial_bridge/bridge_driver.py`) — `COMPLETED`
- **E4-T1**: FastAPI Control Plane, Hot-Reload Bus & WebSocket Telemetry (`orchestrator/api/*`) — `COMPLETED`
- **E4-T2**: Operator Web UI — Timeline Scrubber, Credential Editor & Health Dashboard (`web-ui/src/*`) — `COMPLETED`
- **E5-T1**: WinSW Service Manifests, Watchdog Script & PowerShell Hardening (`deploy/windows/*`) — `COMPLETED`
- **E5-T2**: PyInstaller Portable Packager & Inno Setup `.exe` Installer Builder (`build/package-release.ps1`, `build/installer.iss`) — `COMPLETED`
- **E5-T3**: Automated Unit, Protocol Framing, and Chaos Recovery Test Suite (`tests/*`) — `COMPLETED`

---

## EPIC-6: UI Responsiveness, Upload/Transcode Progress & Continuous Video Looping
- **E6-T1** | XHR file upload progress bar (`0-100%`), hard button disable locks (preventing duplicate submissions), and `409 Conflict` duplicate-slug validation | **COMPLETED**
- **E6-T2** | Non-blocking background FFmpeg normalization with live transcode percentage & status telemetry over `/ws/telemetry` | **COMPLETED**
- **E6-T3** | Continuous seamless video looping in browser preview (`<video loop>`) and monotonic PTS continuity across GStreamer RTSP loop boundaries | **COMPLETED**

## EPIC-7: Native Windows System Tray & Service Control Manager (`AvigilonSimTray.exe`)
- **E7-T1** | Build native Windows System Tray & Service Controller (`orchestrator/tray_app.py`) to Start, Stop, and Restart `AvigilonSimMediaMTX` & `AvigilonSimOrchestrator` services, view active ports, and launch the Web UI | **COMPLETED**
- **E7-T2** | Package `AvigilonSimTray.exe` into `build/package-release.ps1` and `build/installer.iss`, add automated tests, and synchronize developer & user documentation | **COMPLETED**

---

## EPIC-8: System Settings Modal, Live Log Console & Host Performance Telemetry
- **E8-T1** | Backend diagnostics & settings API (`GET /api/system/metrics`, `GET /api/system/logs`, `GET /api/system/diagnostic-bundle`, `GET/POST /api/system/settings`, `POST /api/system/cache/purge`, `POST /api/system/services/{action}`) | **IN PROGRESS**
- **E8-T2** | Frontend `SystemSettingsModal.tsx` with 4 tabs (Live Console Logs, Performance Monitor, Ports & Network, Services & Maintenance) wired to top bar **System Settings** button | **NOT STARTED**

## EPIC-9: UI/UX Audit Cleanup & MediaMTX Watchdog Auto-Recovery Hardening
- **E9-T1** | Harden `HealthWatchdog` & `MediaMTXSupervisor` so consecutive MediaMTX probe failures automatically respawn `mediamtx.exe` / restart `AvigilonSimMediaMTX` | **NOT STARTED**
- **E9-T2** | Remove `Dry-Run` toggle from UI, replace `backoff` with `RETRYING` + inline failure reason, fix dropdown clipping & action tooltips, update tests, and sync developer/user docs | **NOT STARTED**
