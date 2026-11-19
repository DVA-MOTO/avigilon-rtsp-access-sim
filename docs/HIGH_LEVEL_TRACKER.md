# HIGH_LEVEL_TRACKER.md — Avigilon RTSP & Access Control Simulator (Windows Portable + Installer)

**Document Version:** 1.1.0
**Target Platform:** Windows 10/11 Pro (x64) & Windows Server 2019/2022/2025
**Packaging Targets:** Self-Contained Portable Bundle (`AvigilonSimulator-Portable-win64.zip`) + Inno Setup Service Installer (`AvigilonSimulator-Setup.exe`)
**Target VMS Platforms:** Avigilon Unity Video (On-Prem) & Avigilon Alta Video (via Alta Cloud Connector)
**Target Access Panels:** HID Mercury MP1501 & Avigilon OP-CR-SDC
**Current Phase:** Phase 2 — All Epics Completed & Release Packaged

## High-Level Epic Status

| Epic ID | Epic Title | Priority | Status |
| :--- | :--- | :--- | :--- |
| **EPIC-1** | Bulletproof Multi-Stream RTSP Engine and Seamless Loop Pipeline | P0 (Critical) | COMPLETED |
| **EPIC-2** | PTS-Synchronized Event Scheduler and Self-Recovery Supervisor | P0 (Critical) | COMPLETED |
| **EPIC-3** | Wiegand and OSDP Hardware Bridge Firmware and USB Serial Driver | P0 (Critical) | COMPLETED |
| **EPIC-4** | Web Timeline Operator UI and Hot-Reloadable Event API | P1 (High) | COMPLETED |
| **EPIC-5** | Portable Bundle Packager, Inno Setup Installer & Watchdog Verification | P0 (Critical) | COMPLETED |

### Phase 2B — Operator UX Polish & Native Service Controller (`EPIC-6` & `EPIC-7`)
- **EPIC-6 (Upload/Transcode Progress & Continuous Looping):** IN PROGRESS
- **EPIC-7 (Native Windows System Tray Service Controller):** NOT STARTED
