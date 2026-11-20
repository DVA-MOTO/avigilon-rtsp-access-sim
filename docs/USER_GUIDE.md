# Operator User Guide

## 1. Launching the Simulator
- **Windows Service Installation (`AvigilonSimulator-Setup.exe`)**: Runs automatically in the background at Windows startup (`AvigilonSimMediaMTX` and `AvigilonSimOrchestrator` services). Open the **Open Avigilon Simulator Web UI** Start Menu shortcut.
- **Portable Bundle (`AvigilonSimulator-Portable-win64.zip`)**: Extract the ZIP to any folder and run `Start-PortableSimulator.ps1` in PowerShell.
- **Source / Development Checkout**: Run `.\Run-DevSimulator.ps1` from `C:\dev\avigilon-rtsp-access-sim`.

### Automatic Port Conflict Resolution
At startup, the simulator probes its required ports (`8080` Web UI, `8554` RTSP, `8000-8001` RTP/RTCP, `8889` WebRTC, `9997` MediaMTX API). If another service on the PC (such as Avigilon `MediaGatewayService` on TCP `8554`) already holds a port, the simulator automatically assigns the next free port (e.g., `8555`), updates Windows Firewall rules, and displays the exact active `rtsp://<HOST_IP>:<PORT>/<slug>` URL on each stream card.

## 2. Adding & Starting an RTSP Camera Stream
1. In the left **RTSP Video Streams** panel, click **Choose MP4 / MKV File** to upload a local surveillance clip into `media_library\`.
2. Enter an **RTSP Slug** (letters, numbers, hyphens, underscores â€” e.g., `lobby-door`) and a **Camera Name** (e.g., `Main Lobby Door`).
3. Select the uploaded file from **Media File** and click **Add & Start RTSP Stream**.
4. The backend automatically normalizes the clip into a cached constant-frame-rate H.264 MPEG-TS loop (`data\normalized_cache\`) with zero B-frames and a fixed 1.0-second GOP so Avigilon Unity and Alta Cloud Connectors never drop offline across loop boundaries.
5. Click **Copy URL** on the stream card to copy its live `rtsp://` address.

## 3. Programming Timestamp-Triggered Card Reads
1. Click a stream card on the left to load it into the **Timeline Scrubber & Event Programmer**.
2. Scrub the video or use the fine-step buttons (**`-100ms`**, **`-1f`**, **`+1f`**, **`+100ms`**) to locate the exact frame where a person presents a badge to the reader.
3. Click **Capture Frame** to lock that exact millisecond Presentation Timestamp (`Trigger PTS`).
4. Configure the event parameters:
   - **Event Label**: Descriptive name (e.g., `Valid Badge - Employee 12345`).
   - **Target Access Panel / Reader**: Select the physical reader port (`Mercury MP1501 Port 1`, `Mercury MP1501 Port 2`, or `Avigilon OP-CR-SDC Reader 1`).
   - **VMS Offset (ms)**: Positive or negative millisecond calibration offset (e.g., `-250` fires the badge read 250 ms earlier to compensate for VMS RTSP ingest buffering).
   - **Credential Format**: Choose `26-Bit H10301`, `34-Bit Standard`, `35-Bit Corporate 1000`, `37-Bit H10302`, `37-Bit H10304`, or `Raw Hex Bitstream`.
   - **Facility Code & Card Number**: Enter numeric values (validated automatically against format bit limits).
   - **Every N Loops**: Set to `1` to fire on every video loop, or `N` to fire every Nth loop.
5. Click **Add Trigger**. Gold pins appear on the timeline bar; the green bar tracks live RTSP playback PTS in real time.

## 4. Hardware Bridge Programming & Bench Testing
- **`Program Pico` & `Auto-Flash: ON`**: Plugging in a brand-new Raspberry Pi Pico H (or holding `BOOTSEL` while plugging in USB) automatically flashes `bin\avigilon_card_bridge_pico.uf2` when `Auto-Flash: ON` is enabled; click **`Program Pico`** anytime to push a firmware update over USB without pressing physical buttons.
- **Fire Card Now (Bench Test)**: Immediately transmits the configured credential to the selected panel without waiting for the video timeline.
- **Enable Dry-Run**: Logs simulated badge reads in the **Live Simulated Card Read Audit Log** (`DRY_RUN` status) when testing without a Raspberry Pi Pico connected.

## 5. Scenario Portability: Export JSON & Import JSON

### What is Included in an Exported JSON Scenario?
Clicking **`Export JSON`** in the top status bar downloads `avigilon-simulator-scenario.json`, a portable snapshot containing:
- **`streams`**: Every configured RTSP camera stream (`id`, `slug`, `name`, `video_path` filename, `duration_ms`, `target_fps`, `gop_seconds`, `enabled`).
- **`panel_targets`**: All configured access control reader endpoints (`MERCURY_MP1501` / `AVIGILON_OP_CR_SDC`, `WIEGAND` / `OSDP`, hardware channel, OSDP address, and microsecond pulse timings).
- **`events`**: All PTS-synchronized card read triggers (`trigger_pts_ms`, `latency_offset_ms`, `credential_format`, `facility_code`, `card_number`, `raw_hex`, `loop_interval`, `enabled`).

> **Note on Video Files:** The JSON file stores the relative video filename (`video_path`, e.g. `lobby_badge_swipe.mp4`), not the raw multi-megabyte `.mp4`/`.mkv` video binary. When sharing a scenario with another engineer or workstation, bundle `avigilon-simulator-scenario.json` together with the referenced `.mp4`/`.mkv` video files.

### Exporting a Scenario
1. Configure your RTSP streams, access panel targets, and timeline card read triggers in the Web UI.
2. Click **`Export JSON`** in the top status bar and save `avigilon-simulator-scenario.json`.

### Importing a Scenario
1. Upload the referenced `.mp4`/`.mkv` video files into the target simulator using **Choose MP4 / MKV File** (or copy them directly into the target machine's `media_library\` folder).
2. Click **`Import JSON`** in the top status bar and select your `.json` scenario file.
3. The simulator atomically upserts all `panel_targets`, `streams`, and `events` into SQLite (`data\simulator.db`), hot-reloads the PTS event scheduler without dropping active RTSP sessions, and automatically starts any enabled stream whose video file exists in `media_library\`.

### REST API Automation
- **Export:** `curl http://127.0.0.1:8080/api/scenario/export -o scenario.json`
- **Import:** `curl -X POST http://127.0.0.1:8080/api/scenario/import -H "Content-Type: application/json" --data-binary @scenario.json`
## 6. Windows System Tray & Service Control Manager (`AvigilonSimTray.exe`)
- Launch **Avigilon Simulator Service Tray** from the Start Menu (or run `AvigilonSimTray.exe` from the portable folder).
- The system tray icon reflects live service health and provides right-click actions to **Start All Services**, **Restart All Services**, **Stop All Services**, **Open Simulator Web UI**, and **Open Logs Folder**.
- Video uploads display a live `0–100%` transfer progress bar, and newly added streams display real-time `transcoding 0–100%` normalization progress while buttons lock automatically to prevent duplicate submissions.
## 7. System Settings & Live Diagnostics Modal
- Click **System Settings** in the top bar to view live console logs, download a .zip diagnostic bundle, monitor host RAM/disk and per-process memory, configure ports/ONVIF/COM settings, or restart services and purge the transcode cache.


## 8. Clean Uninstallation
- Uninstalling via **Windows Settings → Installed Apps** (or Start Menu **Uninstall**) automatically stops both Windows Services, terminates AvigilonSimTray.exe and media workers, removes scheduled tasks and firewall rules, and deletes C:\Program Files\AvigilonSimulator completely.


---

## Hardware Connection Quick-Start

1. **Mounting:** Press the Raspberry Pi Pico into the GeeekPi Screw Terminal board. **Ensure the Pico's Micro-USB port faces the same edge as the GeeekPi USB silkscreen.**
2. **Optocoupler Mode:** If using an 8-channel optocoupler for Wiegand isolation, move its output jumper to **PNP (High-Level)**. 
3. **USB Connection:** Plug the Pico into the Host PC using a data-capable Micro-USB cable. The bridge driver will automatically discover and lock onto its COM port.

## Maintenance Stop Mode

The simulator features a bulletproof self-recovery watchdog that automatically restarts services if they crash. 

If you need to intentionally halt the simulator (e.g., for updates or manual debugging):
1. Click **Stop All Services** in the Service Control Manager or the Web UI System Settings.
2. This writes a data/manual_stop.lock sentinel file. 
3. The background watchdog will pause its recovery loops while this file exists.
4. To resume normal 24/7 operation, click **Start All Services**, **Restart All**, or reboot the Windows host PC.