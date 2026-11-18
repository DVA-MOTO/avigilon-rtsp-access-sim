# EPIC_TRACKER.md — Itemized Epics, Tasks & Acceptance Criteria

**Project:** Avigilon RTSP & Access Control Simulator (Windows Portable + Installer)
**Rule:** Zero AI Drift — All code changes must reference an active Task ID below.

## Active Task Queue
- **E1-T1**: MediaMTX Production Configuration & Stream Path Provisioning (`deploy/windows/mediamtx.yml`) — `NOT STARTED`
- **E1-T2**: Relocatable Media Runtime Resolver & Seamless Loop GStreamer Pipeline Builder (`orchestrator/media/runtime_paths.py`, `orchestrator/media/pipeline_builder.py`, `orchestrator/media/media_prober.py`) — `NOT STARTED`
- **E1-T3**: Isolated Per-Stream Worker Process Manager (`orchestrator/media/stream_worker.py`, `orchestrator/media/stream_manager.py`) — `NOT STARTED`
- **E1-T4**: Lightweight ONVIF Profile S Discovery Responder (`orchestrator/media/onvif_responder.py`) — `NOT STARTED`
- **E2-T1**: Atomic SQLite WAL Storage & Domain Models (`orchestrator/storage/*`) — `NOT STARTED`
- **E2-T2**: PTS-Anchored Trigger Engine with Latency Calibration (`orchestrator/scheduler/*`) — `NOT STARTED`
- **E2-T3**: Self-Recovery Health Supervisor & Win32 Power Keep-Alive (`orchestrator/supervisor/*`) — `NOT STARTED`
- **E3-T1**: Credential Bit-Packer & Wiegand/OSDP Protocol Codecs (`orchestrator/serial_bridge/codecs.py`) — `NOT STARTED`
- **E3-T2**: RP2040 Embedded Bridge Firmware (`firmware/card_bridge/*`) — `NOT STARTED`
- **E3-T3**: USB VID:PID + Serial Auto-Discovering Windows Serial Driver (`orchestrator/serial_bridge/bridge_driver.py`) — `NOT STARTED`
- **E4-T1**: FastAPI Control Plane, Hot-Reload Bus & WebSocket Telemetry (`orchestrator/api/*`) — `NOT STARTED`
- **E4-T2**: Operator Web UI — Timeline Scrubber, Credential Editor & Health Dashboard (`web-ui/src/*`) — `NOT STARTED`
- **E5-T1**: WinSW Service Manifests, Watchdog Script & PowerShell Hardening (`deploy/windows/*`) — `NOT STARTED`
- **E5-T2**: PyInstaller Portable Packager & Inno Setup `.exe` Installer Builder (`build/package-release.ps1`, `build/installer.iss`) — `NOT STARTED`
- **E5-T3**: Automated Unit, Protocol Framing, and Chaos Recovery Test Suite (`tests/*`) — `NOT STARTED`
