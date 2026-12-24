# EPIC_TRACKER.md Ã¢â‚¬â€ Itemized Epics, Tasks & Acceptance Criteria

**Project:** Avigilon RTSP & Access Control Simulator (Windows Portable + Installer)
**Rule:** Zero AI Drift Ã¢â‚¬â€ All code changes must reference an active Task ID below.

## Active Task Queue
- **E1-T1**: MediaMTX Production Configuration & Stream Path Provisioning (`deploy/windows/mediamtx.yml`) Ã¢â‚¬â€ `COMPLETED`
- **E1-T2**: Relocatable Media Runtime Resolver & Seamless Loop GStreamer Pipeline Builder (`orchestrator/media/runtime_paths.py`, `orchestrator/media/pipeline_builder.py`, `orchestrator/media/media_prober.py`) Ã¢â‚¬â€ `COMPLETED`
- **E1-T3**: Isolated Per-Stream Worker Process Manager (`orchestrator/media/stream_worker.py`, `orchestrator/media/stream_manager.py`) Ã¢â‚¬â€ `COMPLETED`
- **E1-T4**: Lightweight ONVIF Profile S Discovery Responder (`orchestrator/media/onvif_responder.py`) Ã¢â‚¬â€ `COMPLETED`
- **E2-T1**: Atomic SQLite WAL Storage & Domain Models (`orchestrator/storage/*`) Ã¢â‚¬â€ `COMPLETED`
- **E2-T2**: PTS-Anchored Trigger Engine with Latency Calibration (`orchestrator/scheduler/*`) Ã¢â‚¬â€ `COMPLETED`
- **E2-T3**: Self-Recovery Health Supervisor & Win32 Power Keep-Alive (`orchestrator/supervisor/*`) Ã¢â‚¬â€ `COMPLETED`
- **E3-T1**: Credential Bit-Packer & Wiegand/OSDP Protocol Codecs (`orchestrator/serial_bridge/codecs.py`) Ã¢â‚¬â€ `COMPLETED`
- **E3-T2**: RP2040 Embedded Bridge Firmware (`firmware/card_bridge/*`) Ã¢â‚¬â€ `COMPLETED`
- **E3-T3**: USB VID:PID + Serial Auto-Discovering Windows Serial Driver (`orchestrator/serial_bridge/bridge_driver.py`) Ã¢â‚¬â€ `COMPLETED`
- **E4-T1**: FastAPI Control Plane, Hot-Reload Bus & WebSocket Telemetry (`orchestrator/api/*`) Ã¢â‚¬â€ `COMPLETED`
- **E4-T2**: Operator Web UI Ã¢â‚¬â€ Timeline Scrubber, Credential Editor & Health Dashboard (`web-ui/src/*`) Ã¢â‚¬â€ `COMPLETED`
- **E5-T1**: WinSW Service Manifests, Watchdog Script & PowerShell Hardening (`deploy/windows/*`) Ã¢â‚¬â€ `COMPLETED`
- **E5-T2**: PyInstaller Portable Packager & Inno Setup `.exe` Installer Builder (`build/package-release.ps1`, `build/installer.iss`) Ã¢â‚¬â€ `COMPLETED`
- **E5-T3**: Automated Unit, Protocol Framing, and Chaos Recovery Test Suite (`tests/*`) Ã¢â‚¬â€ `COMPLETED`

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
- **E8-T1** | Backend diagnostics & settings API (`GET /api/system/metrics`, `GET /api/system/logs`, `GET /api/system/diagnostic-bundle`, `GET/POST /api/system/settings`, `POST /api/system/cache/purge`, `POST /api/system/services/{action}`) | **COMPLETED**
- **E8-T2** | Frontend `SystemSettingsModal.tsx` with 4 tabs (Live Console Logs, Performance Monitor, Ports & Network, Services & Maintenance) wired to top bar **System Settings** button | **COMPLETED**

## EPIC-9: UI/UX Audit Cleanup & MediaMTX Watchdog Auto-Recovery Hardening
- **E9-T1** | Harden `HealthWatchdog` & `MediaMTXSupervisor` so consecutive MediaMTX probe failures automatically respawn `mediamtx.exe` / restart `AvigilonSimMediaMTX` | **COMPLETED**
- **E9-T2** | Remove `Dry-Run` toggle from UI, replace `backoff` with `RETRYING` + inline failure reason, fix dropdown clipping & action tooltips, update tests, and sync developer/user docs | **COMPLETED**

---

## EPIC-10: Clean Uninstallation, Process Termination & Zero-Leftover Cleanup
- **E10-T1** | Harden `deploy/windows/uninstall-services.ps1` and `orchestrator/tray_app.py` (single-instance mutex + clean exit) so services, scheduled tasks, firewall rules, `AvigilonSimTray.exe`, `AvigilonSimOrchestrator.exe`, `mediamtx.exe`, and `gst-launch-1.0.exe` terminate cleanly | **COMPLETED**
- **E10-T2** | Update `build/installer.iss` with pre-install/pre-uninstall process termination hooks (`PrepareToInstall` / `InitializeUninstall`) and `[UninstallDelete]` cleanup so `C:\Program Files\AvigilonSimulator` is 100% removed, rebuild `AvigilonSimulator-Setup.exe`, and sync docs | **COMPLETED**
- **E10-T3** | Separate WinSW wrapper executables (AvigilonSimOrchestratorService.exe & AvigilonSimMediaMTXService.exe) from AvigilonSimOrchestrator.exe and strip UTF-8 BOM from mediamtx.yml | **COMPLETED**
- **E10-T4** | Bundle gstmultifile.dll (multifilesrc) in release GStreamer runtime, cap diagnostic .zip log tails at 512 KB, and add Blob download + loading fallback in SystemSettingsModal | **COMPLETED**
- **E10-T5** | Gate stream startup on MediaMTX RTSP TCP socket readiness (tsp_port) in EmbeddedMediaMTXSupervisor to prevent cold-boot c=1 retries | **COMPLETED**
- **E10-T6** | Read MediaMTX v1.21.4 inboundBytes in HealthWatchdog, enforce stream-format=avc (packetization-mode=1) in GStreamerPipelineBuilder, and fix transcode completion badge transition in App.tsx | **COMPLETED**
- **E10-T7** | Switch RTSP publisher pipeline to real-time paced FFmpeg stream-copy (-re -stream_loop -1 -c:v copy) for reliable UDP/TCP RTP delivery to Avigilon Unity Video and repair all UTF-8 text encoding anomalies | **COMPLETED**

---

## EPIC-11: Pico 1200-Baud Flash Handshake, Tray Title Encoding & Maintenance Stop Mode
- **E11-T1** | Update orchestrator/serial_bridge/pico_flasher.py & ridge_driver.py to release active COM handles before flashing and handle Windows USB CDC disconnect (PermissionError / WinError 31) during 1200-baud BOOTSEL reboot | **COMPLETED**
- **E11-T2** | Fix window title encoding in orchestrator/tray_app.py and rebuild AvigilonSimTray.exe | **COMPLETED**
- **E11-T3** | Add intentional maintenance-stop sentinel (data/manual_stop.lock) in service_control.py & watchdog-check.ps1 so manual "Stop All Services" stays stopped until started or system reboot | **COMPLETED**
- **E11-T4** | Use UTF-16LE Base64 -EncodedCommand in orchestrator/supervisor/service_control.py so Start-Process -Verb RunAs cleanly writes data/manual_stop.lock and stops AvigilonSimOrchestrator and AvigilonSimMediaMTX without quote-escaping failures | **COMPLETED**
---

## EPIC-12: RP2040 Wiegand Bit-Bang Watchdog & USB CDC Stability Hardening
- **E12-T1** | Inspect and harden irmware/card_bridge/src/wiegand_tx.cpp and ridge_pins.h so wiegand_transmit() validates channels, resets p2040.wdt_reset() on every bit, services USB CDC safely, and never triggers an RP2040 reset during card read bursts | **COMPLETED**
- **E12-T2** | Recompile in/avigilon_card_bridge_pico.uf2 via PlatformIO, run test suite, and rebuild AvigilonSimulator-Setup.exe | **COMPLETED**

---

## EPIC-14: Public GitHub Repository, Docusaurus v3 Documentation Portal & Interactive Architecture Diagrams
- **E14-T1** | Harden .gitignore, stage bench wiring asset, and scaffold Docusaurus v3 TypeScript + Mermaid workspace (website/) via CLI | **COMPLETED**
- **E14-T2** | Implement modular interactive React block-diagram components (InteractiveArchitectureExplorer.tsx, ZoomableDiagram.tsx) and Docusaurus site configuration | **COMPLETED**
- **E14-T3** | Generate modular End-User (BOM, dual-panel wiring, VMS setup, known issues) and Developer architecture MDX guides inside website/docs/ and verify static build | **COMPLETED**
- **E14-T4** | Add GitHub Pages workflow (.github/workflows/deploy-docs.yml), push public repo via gh, activate Pages hosting, and publish 1.0.0 installer release | **COMPLETED**

---

## EPIC-15: GitHub Pages Audit Remediation — Mermaid v10 Runtime Fix & Exhaustive Engineering Doc Sync
- **E15-T1** | Pin mermaid@10.9.3 for @docusaurus/theme-mermaid@3.7.0 CJS/ESM compatibility, quote Mermaid node labels, and purge unused scaffold assets | **COMPLETED**
- **E15-T2** | Sync full repository docs/*.md specifications into website/docs/, normalize clickable README.md links, verify build, and redeploy Pages | **COMPLETED**

---

## EPIC-16: Repository Hygiene & Deprecated File Cleanup
- **E16-T1** | Remove one-off Docusaurus migration scripts (sync_docusaurus_docs.py, udit_fix_portal.py), stock website/README.md, and empty scaffold directories | **COMPLETED**
- **E16-T2** | Purge unreferenced Vite starter assets in web-ui/, align orchestrator/serial_bridge/ module paths in Docusaurus portal, and verify full test/build suite | **COMPLETED**
- **E16-T3** | Verify active call-sites (mediamtx_supervisor.py, win32_power.py), wire branded avicon.ico + title in web-ui/index.html, remove stock avicon.svg, and add pytest.ini | **COMPLETED**
- **E16-T4** | Rebuild offline installer & portable ZIP (package-release.ps1) with cleaned WebUI assets and upload via gh release upload v1.0.0 --clobber | **COMPLETED**
