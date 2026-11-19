# Developer Onboarding & Cold-Start Guide

This guide enables an engineer with zero prior context to stand up a working local development environment from a clean Windows host, navigate the codebase, run tests, and build release installers.

## 1. Clean-Host Prerequisites

| Tool | Version | Purpose & Verification Command |
| :--- | :--- | :--- |
| **Python** | `3.12.x` (64-bit) | Backend orchestrator, FastAPI, asyncio scheduler (`python --version`) |
| **Node.js & npm** | `20.x LTS+` | React + TypeScript + Vite operator SPA (`node -v && npm -v`) |
| **GStreamer Runtime** | `1.24+` (MSVC x64) | Seamless RTSP loop pipelines (`gst-launch-1.0 --version`) |
| **FFmpeg & FFprobe** | `6.x` or `7.x` | Media probing & H.264 MPEG-TS normalization (`ffmpeg -version`) |
| **Git** | `2.40+` | Source control (`git --version`) |
| **Inno Setup** *(Release)* | `6.x` | Compiles `AvigilonSimulator-Setup.exe` (`ISCC.exe`) |
| **PlatformIO** *(Firmware)* | `6.x` | Compiles RP2040 C++ firmware into `.uf2` (`pio --version`) |

> **GStreamer Discovery:** `orchestrator/media/runtime_paths.py` automatically finds GStreamer in `runtime\gstreamer\bin`, `GSTREAMER_1_0_ROOT_MSVC_X86_64`, or system `PATH`.

## 2. Cold-Start Environment Setup

    git clone <REPOSITORY_URL> C:\dev\avigilon-rtsp-access-sim
    Set-Location "C:\dev\avigilon-rtsp-access-sim"

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt

    Push-Location "web-ui"
    npm install
    npm run build
    Pop-Location

    pytest -v
    .\Run-DevSimulator.ps1

## 3. Repository Structure

    avigilon-rtsp-access-sim/
    â”œâ”€â”€ bin/                  # mediamtx.exe, WinSW-x64.exe, avigilon_card_bridge_pico.uf2
    â”œâ”€â”€ build/                # PyInstaller + Inno Setup packager (package-release.ps1, installer.iss)
    â”œâ”€â”€ data/                 # Runtime SQLite WAL DB (simulator.db), normalized_cache/, active_ports.json
    â”œâ”€â”€ deploy/windows/       # WinSW XML service manifests, mediamtx.yml, watchdog & firewall scripts
    â”œâ”€â”€ docs/                 # Developer architecture, API/extension, user, hardware, and VMS guides
    â”œâ”€â”€ firmware/card_bridge/ # PlatformIO RP2040 (Raspberry Pi Pico H) C++ Wiegand + OSDP firmware
    â”œâ”€â”€ logs/                 # Rotating logs (orchestrator.log, service logs)
    â”œâ”€â”€ media_library/        # Uploaded MP4/MKV source clips
    â”œâ”€â”€ orchestrator/         # Python 3.12 asyncio backend (api, media, scheduler, serial_bridge, storage, supervisor)
    â”œâ”€â”€ tests/                # Pytest unit, API integration, and chaos-recovery suites
    â”œâ”€â”€ web-ui/               # React 19 + TypeScript + Vite SPA
    â””â”€â”€ Run-DevSimulator.ps1  # Local development launcher with port conflict resolution

## 4. Engineering Standards & Pre-Commit Checklist

1. **Strict Layer Boundaries:** Never import `fastapi` inside `scheduler/`, `serial_bridge/`, or `media/`. Keep protocol encoders and PTS clock math pure and unit-testable.
2. **No Global Mutable State:** All singletons live inside `AppContainer` (`orchestrator/api/state.py`) instantiated per `create_app()` call.
3. **Atomic Persistence:** SQLite runs in `WAL` + `synchronous=FULL` mode; config files (`active_ports.json`, `mediamtx.runtime.yml`) use temp-file + `os.replace()`.
4. **Frontend Sync:** FastAPI serves `web-ui/dist`. Always run `npm run build` in `web-ui/` after editing React/TypeScript files.
5. **Pre-Commit Gate:** Run `pytest -v` and `npm run build` (in `web-ui/`) before committing.