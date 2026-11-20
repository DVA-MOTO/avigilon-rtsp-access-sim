# Hardware Card Bridge & Access Panel Wiring Guide

## 1. Overview
The Hardware Card Bridge uses a **Raspberry Pi Pico H (RP2040)** running `bin\avigilon_card_bridge_pico.uf2` to convert USB Serial commands from the Windows host into electrically isolated **Wiegand TTL** pulses or **OSDP v2.2 RS-485** frames.

## 2. Programming the Raspberry Pi Pico H (Automatic & One-Click)

### Method A: Zero-Touch Auto-Flash (Default — Recommended for Brand-New Picos)
1. Ensure **`Auto-Flash: ON`** is active in the Simulator Web UI top status bar (enabled by default).
2. Plug a brand-new Raspberry Pi Pico H into any USB port on the host PC (or hold the white **`BOOTSEL`** button while plugging in USB if it was previously flashed with other firmware).
3. Windows mounts the **`RPI-RP2`** drive, and the simulator automatically detects `INFO_UF2.TXT`, writes `bin\avigilon_card_bridge_pico.uf2`, and connects the USB Serial bridge within ~2 seconds (`Bridge: COMx (avigilon-bridge-1.0.0)`).

### Method B: One-Click "Program Pico" Button (In-App Firmware Update)
1. Click the green **`Program Pico`** button in the Simulator Web UI top status bar.
2. If the Pico is already connected over USB Serial, the simulator automatically sends a `1200 bps` DTR reset to put it into `BOOTSEL` mode—no physical button press needed—writes the latest `.uf2` firmware, and reconnects automatically.

### Method C: Manual Drag-and-Drop Fallback
1. If **`Auto-Flash: OFF`** is selected, hold **`BOOTSEL`** while plugging in the Pico until **`RPI-RP2`** mounts, then copy `bin\avigilon_card_bridge_pico.uf2` onto **`RPI-RP2`**.

## 3. RP2040 GPIO Pinout & Isolation Circuits
- **Wiegand Isolation (6N137 High-Speed Optocouplers)**:
  - Each channel drives a 6N137 optocoupler LED through a `330 Ω` current-limiting resistor.
  - On the panel side, the 6N137 open-collector output pulls the panel's `D0` or `D1` line to panel `GND` during each `50 µs` active pulse and releases to High-Z (`+5V` pull-up inside the panel) when idle.
  - At boot, all Pico GPIO pins initialize `LOW` (High-Z on panel lines) so host reboots never trigger phantom card reads.
- **OSDP RS-485 Interface (MAX485 / ISO3082 Isolated Transceiver)**:
  - `GP12` -> Transceiver `DI` (UART1 TX)
  - `GP13` <- Transceiver `RO` (UART1 RX)
  - `GP14` -> Transceiver `DE` & `/RE` (Driver Enable)

| Simulator Channel | Pico GPIO (`D0 / D1`) | Default Panel Target | Protocol |
| :--- | :--- | :--- | :--- |
| **Channel 1** | `GP2` (D0) / `GP3` (D1) | HID Mercury MP1501 — Reader Port 1 | Wiegand |
| **Channel 2** | `GP4` (D0) / `GP5` (D1) | HID Mercury MP1501 — Reader Port 2 | Wiegand |
| **Channel 3** | `GP6` (D0) / `GP7` (D1) | Avigilon OP-CR-SDC — Reader 1 | Wiegand |
| **Channel 4** | `GP8` (D0) / `GP9` (D1) | Spare / Auxiliary Reader | Wiegand |
| **OSDP Bus** | `GP12` (TX), `GP13` (RX), `GP14` (DE) | MP1501 Port 1 or OP-CR-SDC RS-485 | OSDP v2.2 (9600 bps) |

## 4. Access Control Panel Terminal Wiring

### HID Mercury MP1501 (TB2 Reader Port 1 & TB3 Reader Port 2)
1. **Wiegand Mode**:
   - Connect Optocoupler Channel 1 Collector (`D0`) -> MP1501 `TB2-3 (DAT0/CLK)`
   - Connect Optocoupler Channel 1 Collector (`D1`) -> MP1501 `TB2-4 (DAT1/DAT)`
   - Connect Optocoupler Channel 1 Emitter (`GND`) -> MP1501 `TB2-2 (GND)`
   - *(Optional)* Repeat using Channel 2 (`GP4/GP5`) for Reader Port 2 (`TB3-3 DAT0`, `TB3-4 DAT1`, `TB3-2 GND`).
2. **OSDP RS-485 Mode (Port 1)**:
   - Connect RS-485 `A` (`TR+`) -> MP1501 `TB2-3`
   - Connect RS-485 `B` (`TR-`) -> MP1501 `TB2-4`
   - Connect RS-485 `GND` -> MP1501 `TB2-2`

### Avigilon OP-CR-SDC Single-Door Controller
1. **Wiegand Mode**:
   - Connect Optocoupler Channel 3 Collector (`D0`) -> OP-CR-SDC Reader `D0`
   - Connect Optocoupler Channel 3 Collector (`D1`) -> OP-CR-SDC Reader `D1`
   - Connect Optocoupler Channel 3 Emitter (`GND`) -> OP-CR-SDC Reader `GND`
2. **OSDP RS-485 Mode**:
   - Connect RS-485 `A` -> OP-CR-SDC `RS485+` (`A`)
   - Connect RS-485 `B` -> OP-CR-SDC `RS485-` (`B`)
   - Connect RS-485 `GND` -> OP-CR-SDC `GND`
---

## GeeekPi Expansion & 8CH Optocoupler Wiring Guide

When using the **GeeekPi Screw Terminal Expansion Board** and an **8CH Optocoupler Isolation Module**, you must configure the optocoupler for **PNP (High-Level)** output. The Pico idles HIGH (3.3V) and pulses LOW (0V); setting the optocoupler to NPN will invert the Wiegand signal and cause panel read failures.

> **⚠️ WARNING:** Never connect the access panel's VO or +12V reader power terminal to either board. Both the Pico and the optocoupler operate at 5V/3.3V logic levels. Supplying 12V will permanently destroy the microcontroller.

### 1. Control Side: GeeekPi to Optocoupler Inputs
*   **Wiegand Port 1 D0:** GeeekPi GP2 ➔ Optocoupler IN1
*   **Wiegand Port 1 D1:** GeeekPi GP3 ➔ Optocoupler IN2
*   **Wiegand Port 2 D0:** GeeekPi GP4 ➔ Optocoupler IN3
*   **Wiegand Port 2 D1:** GeeekPi GP5 ➔ Optocoupler IN4
*   **Logic Ground:** GeeekPi GND ➔ Optocoupler COM

### 2. Field Side: Optocoupler Outputs to Access Panel (MP1501 / OP-CR-SDC)
*   **5V Output Pull-up:** GeeekPi VBUS (or external 5V) ➔ Optocoupler VCC
*   **Common Ground:** Optocoupler Output GND ➔ Panel Reader GND
*   **Port 1 D0:** Optocoupler OUT1 ➔ Panel Reader D0 (Green)
*   **Port 1 D1:** Optocoupler OUT2 ➔ Panel Reader D1 (White)