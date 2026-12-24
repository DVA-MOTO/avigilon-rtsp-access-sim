# HIGH_LEVEL_TRACKER.md Ã¢â‚¬â€ Avigilon RTSP & Access Control Simulator (Windows Portable + Installer)

**Document Version:** 1.1.0
**Target Platform:** Windows 10/11 Pro (x64) & Windows Server 2019/2022/2025
**Packaging Targets:** Self-Contained Portable Bundle (`AvigilonSimulator-Portable-win64.zip`) + Inno Setup Service Installer (`AvigilonSimulator-Setup.exe`)
**Target VMS Platforms:** Avigilon Unity Video (On-Prem) & Avigilon Alta Video (via Alta Cloud Connector)
**Target Access Panels:** HID Mercury MP1501 & Avigilon OP-CR-SDC
**Current Phase:** Phase 2 Ã¢â‚¬â€ All Epics Completed & Release Packaged

## High-Level Epic Status

| Epic ID | Epic Title | Priority | Status |
| :--- | :--- | :--- | :--- |
| **EPIC-1** | Bulletproof Multi-Stream RTSP Engine and Seamless Loop Pipeline | P0 (Critical) | COMPLETED |
| **EPIC-2** | PTS-Synchronized Event Scheduler and Self-Recovery Supervisor | P0 (Critical) | COMPLETED |
| **EPIC-3** | Wiegand and OSDP Hardware Bridge Firmware and USB Serial Driver | P0 (Critical) | COMPLETED |
| **EPIC-4** | Web Timeline Operator UI and Hot-Reloadable Event API | P1 (High) | COMPLETED |
| **EPIC-5** | Portable Bundle Packager, Inno Setup Installer & Watchdog Verification | P0 (Critical) | COMPLETED |

### Phase 2B Ã¢â‚¬â€ Operator UX Polish & Native Service Controller (`EPIC-6` & `EPIC-7`)
- **EPIC-6 (Upload/Transcode Progress & Continuous Looping):** COMPLETED
- **EPIC-7 (Native Windows System Tray Service Controller):** COMPLETED

### Phase 2C Ã¢â‚¬â€ System Diagnostics Console & UX Audit Hardening (`EPIC-8` & `EPIC-9`)
- **EPIC-8 (System Settings Modal, Live Logs & Performance Monitor):** COMPLETED
- **EPIC-9 (UI/UX Cleanup & MediaMTX Auto-Recovery Hardening):** COMPLETED

### Phase 2D â€” Installer & Uninstaller Lifecycle Hardening (`EPIC-10`)
- **EPIC-10 (Clean Uninstallation & Zero-Leftover Cleanup):** COMPLETED

### Phase 2E - Pico Flasher, Tray Title & Maintenance Stop Mode (EPIC-11)
- **EPIC-11 (Pico Flash Handshake, Tray Title & Maintenance Stop):** COMPLETED
### Phase 2F - RP2040 Wiegand Firmware Watchdog & USB Stability (EPIC-12)
- **EPIC-12 (RP2040 Firmware Watchdog & USB CDC Hardening):** COMPLETED
### Phase 2G - Public GitHub Release & Hosted Docusaurus v3 Portal (EPIC-14)
- **EPIC-14 (Docusaurus v3 Static Site, Interactive Diagrams & GitHub Pages CI/CD):** IN PROGRESS
### Phase 2G - Public GitHub Release & Hosted Docusaurus v3 Portal (EPIC-14)
- **EPIC-14 (Docusaurus v3 Static Site, Interactive Diagrams & GitHub Pages CI/CD):** IN PROGRESS

### Phase 2H - Portal Audit Remediation & Mermaid Runtime Fix (EPIC-15)
- **EPIC-15 (Mermaid 10.9 Runtime Pin, Boilerplate Cleanup & Full Engineering Doc Merge):** COMPLETED

### Phase 2I - Repository Hygiene & Clutter Audit (EPIC-16)
- **EPIC-16 (Deprecated Migration Script & Boilerplate Cleanup):** COMPLETED
