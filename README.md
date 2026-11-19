# Avigilon RTSP & Access Control Simulator

A deterministic, self-healing multi-stream RTSP video server synchronized with presentation-timestamp (PTS) triggered Wiegand and OSDP card reads for **Avigilon Unity Video**, **Avigilon Alta Video**, **HID Mercury MP1501**, and **Avigilon OP-CR-SDC** controllers.

## System Components
1. **MediaMTX RTSP/WebRTC Broker (`bin\mediamtx.exe`)**: Serves constant-frame-rate H.264 RTSP streams to Avigilon Unity Video and Alta Cloud Connectors across seamless video loops.
2. **Python Orchestrator & PTS Event Scheduler (`AvigilonSimOrchestrator.exe`)**: Normalizes uploaded videos to VMS-compliant H.264 MPEG-TS, supervises isolated GStreamer loop workers, tracks monotonic PTS clocks, and exposes the Web UI and REST/WebSocket API.
3. **RP2040 Hardware Card Bridge (`bin\avigilon_card_bridge_pico.uf2`)**: Raspberry Pi Pico H microcontroller driving optocoupler-isolated 5V Wiegand (`D0/D1`) outputs and RS-485 OSDP v2.2 frames to physical access control panels.
4. **Operator Web UI**: Browser dashboard for video scrubbing, millisecond trigger programming, live telemetry, and JSON scenario import/export.

## Top Status Bar Controls & Indicators
- **`MediaMTX: ONLINE / OFFLINE`**: Shows whether the local RTSP/WebRTC broker is running and reachable. The orchestrator automatically launches and supervises MediaMTX on startup.
- **`Bridge: CONNECTED / DISCONNECTED / DRY-RUN MODE`**: Shows USB serial connection state to the Raspberry Pi Pico H card bridge. Click **Enable Dry-Run** to test and log scheduled or manual badge reads without physical hardware connected.
- **`Program Pico` & `Auto-Flash: ON/OFF`**: Automatically detects a brand-new or `BOOTSEL` Raspberry Pi Pico H when plugged into USB and pushes `bin\avigilon_card_bridge_pico.uf2`, or reboots an active Pico into `BOOTSEL` mode over USB for one-click firmware updates.
- **`Export JSON` & `Import JSON`**: Exports all configured camera streams, access panel targets, and PTS-scheduled card read triggers to `avigilon-simulator-scenario.json` (and restores them on any simulator instance).

## Documentation Index
- **[Operator User Guide](docs/USER_GUIDE.md)**: Step-by-step guide to uploading videos, scrubbing timelines, programming card reads, calibrating VMS latency offsets, and exporting/importing JSON scenarios.
- **[Hardware Bridge & Panel Wiring Guide](docs/HARDWARE_SETUP.md)**: Automated and one-click RP2040 firmware flashing plus Wiegand/OSDP wiring for **Mercury MP1501** and **Avigilon OP-CR-SDC** panels.
- **[Avigilon Unity & Alta VMS Integration Guide](docs/VMS_INTEGRATION.md)**: Registering simulated cameras (ONVIF & manual RTSP), linking doors in Unity/ACM, and configuring NTP time synchronization.
## Developer & Architecture Documentation
- **[Developer Onboarding & Cold-Start Guide](CONTRIBUTING.md)**: Clean-host prerequisites, step-by-step local setup, repository layout, and engineering standards.
- **[System Architecture & Internals Reference](docs/DEVELOPER_ARCHITECTURE.md)**: Container diagram, FFmpeg/GStreamer & PTS data flows, SQLite WAL schema, and self-recovery matrix.
- **[API Reference, Serial Wire Protocol & Extension Guide](docs/EXTENSION_AND_API_GUIDE.md)**: REST/WebSocket contracts, RP2040 wire protocol, firmware build steps, and extension playbooks.
## Operations, Diagnostics & Service Management
- **System Settings & Live Diagnostics Modal**: Click **System Settings** in the Web UI top bar to tail live console logs (`orchestrator.log`), download a `.zip` diagnostic bundle, monitor host RAM/disk and per-process memory, configure ports/ONVIF/COM settings, restart services, or purge the normalized video cache.
- **Windows System Tray Controller (`AvigilonSimTray.exe`)**: Native tray icon and control window to Start, Stop, or Restart `AvigilonSimMediaMTX` and `AvigilonSimOrchestrator` and open the Web UI or `logs\` folder.
- **Clean Upgrade & Uninstallation**: `AvigilonSimulator-Setup.exe` automatically stops running services, tray instances, and media workers during upgrades and cleanly removes all binaries, firewall rules, scheduled tasks, and runtime folders on uninstall.