from __future__ import annotations

import asyncio
import contextlib
import ctypes
import logging
import shutil
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import serial

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PicoFlashTelemetry:
    """Live state of the automated RP2040 UF2 firmware flasher."""

    state: str
    bootsel_drive: str | None
    auto_flash_enabled: bool
    firmware_available: bool
    last_message: str | None
    last_flashed_at: str | None


def find_rp2040_bootsel_drive(search_roots: list[Path] | None = None) -> Path | None:
    """
    Locate a mounted RP2040 BOOTSEL USB mass-storage drive (identified by INFO_UF2.TXT).
    Uses GetLogicalDrives() on Windows to probe only active drive letters D:..Z:.
    """
    if search_roots is not None:
        for root in search_roots:
            if (root / "INFO_UF2.TXT").is_file():
                return root
        return None

    if sys.platform != "win32":
        return None

    bitmask = int(ctypes.windll.kernel32.GetLogicalDrives())  # type: ignore[attr-defined]
    for idx in range(3, 26):  # D: (bit 3) through Z: (bit 25)
        if not (bitmask & (1 << idx)):
            continue
        letter = chr(ord("A") + idx)
        root = Path(f"{letter}:\\")
        with contextlib.suppress(OSError):
            if (root / "INFO_UF2.TXT").is_file():
                return root
    return None


def trigger_1200bps_bootsel(com_port: str) -> None:
    """
    Open the RP2040 USB CDC port at 1200 baud and drop DTR to enter BOOTSEL mode.
    On Windows (usbser.sys), the RP2040 detaches USB CDC immediately upon DTR drop,
    which commonly raises PermissionError / WinError 31 (ERROR_GEN_FAILURE) as the
    device resets into RPI-RP2 mass-storage mode.
    """
    ser: serial.Serial | None = None
    try:
        ser = serial.Serial()
        ser.port = com_port
        ser.baudrate = 1200
        ser.timeout = 0.5
        ser.write_timeout = 0.5
        ser.dtr = False
        ser.open()
        time.sleep(0.05)
        with contextlib.suppress(OSError, serial.SerialException):
            ser.dtr = True
            time.sleep(0.05)
            ser.dtr = False
        time.sleep(0.05)
    except (PermissionError, OSError, serial.SerialException) as exc:
        winerr = getattr(exc, "winerror", None)
        if winerr == 31 or "not functioning" in str(exc).lower():
            logger.info("RP2040 on %s detached USB CDC during 1200-baud BOOTSEL reset (WinError 31)", com_port)
            return
        raise
    finally:
        if ser is not None:
            with contextlib.suppress(Exception):
                ser.close()


class PicoFlasher:
    """Pushes bin/avigilon_card_bridge_pico.uf2 to an RP2040 automatically or on demand."""

    def __init__(
        self,
        uf2_path: Path,
        get_connected_port: Callable[[], str | None],
        disconnect_bridge: Callable[[], Awaitable[None]],
        resume_bridge: Callable[[], None] | None = None,
        auto_flash_enabled: bool = True,
        search_roots: list[Path] | None = None,
    ) -> None:
        self._uf2_path = uf2_path
        self._get_connected_port = get_connected_port
        self._disconnect_bridge = disconnect_bridge
        self._resume_bridge = resume_bridge
        self._auto_flash_enabled = auto_flash_enabled
        self._search_roots = search_roots

        self._state: str = "idle"
        self._last_message: str | None = None
        self._last_flashed_at: str | None = None
        self._flash_lock = asyncio.Lock()
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    @property
    def auto_flash_enabled(self) -> bool:
        return self._auto_flash_enabled

    def set_auto_flash(self, enabled: bool) -> None:
        self._auto_flash_enabled = enabled

    def telemetry(self) -> PicoFlashTelemetry:
        bootsel = find_rp2040_bootsel_drive(self._search_roots)
        return PicoFlashTelemetry(
            state=self._state,
            bootsel_drive=str(bootsel) if bootsel is not None else None,
            auto_flash_enabled=self._auto_flash_enabled,
            firmware_available=self._uf2_path.is_file(),
            last_message=self._last_message,
            last_flashed_at=self._last_flashed_at,
        )

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._auto_flash_loop(), name="pico-auto-flasher")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _auto_flash_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                if self._auto_flash_enabled and not self._flash_lock.locked():
                    drive = await asyncio.to_thread(find_rp2040_bootsel_drive, self._search_roots)
                    if drive is not None and self._uf2_path.is_file():
                        logger.info("Auto-detected RP2040 BOOTSEL drive at %s; flashing firmware...", drive)
                        await self.flash_pico(allow_serial_reboot=False)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Auto-flash check error: %s", exc)

            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stop_event.wait(), timeout=1.5)

    async def flash_pico(self, allow_serial_reboot: bool = True) -> PicoFlashTelemetry:
        """Push the compiled .uf2 firmware image onto the Raspberry Pi Pico."""
        if not self._uf2_path.is_file():
            self._state = "error"
            self._last_message = f"Firmware image missing: {self._uf2_path}"
            raise FileNotFoundError(self._last_message)

        async with self._flash_lock:
            try:
                drive = await asyncio.to_thread(find_rp2040_bootsel_drive, self._search_roots)
                active_port = self._get_connected_port()

                if drive is None and allow_serial_reboot and active_port:
                    self._state = "rebooting_to_bootsel"
                    self._last_message = f"Rebooting Pico on {active_port} into BOOTSEL mode..."
                    await self._disconnect_bridge()
                    await asyncio.to_thread(trigger_1200bps_bootsel, active_port)

                    for _ in range(28):
                        await asyncio.sleep(0.25)
                        drive = await asyncio.to_thread(find_rp2040_bootsel_drive, self._search_roots)
                        if drive is not None:
                            break

                if drive is None:
                    self._state = "error"
                    self._last_message = (
                        "No Pico detected in BOOTSEL mode. Hold the white BOOTSEL button on the Pico while "
                        "plugging in USB until RPI-RP2 appears, then click Program Pico."
                    )
                    raise RuntimeError(self._last_message)

                self._state = "flashing"
                self._last_message = f"Writing {self._uf2_path.name} to {drive}..."
                dest_file = drive / self._uf2_path.name

                def _copy_uf2() -> None:
                    try:
                        shutil.copyfile(self._uf2_path, dest_file)
                    except OSError:
                        if find_rp2040_bootsel_drive(self._search_roots) is not None:
                            raise

                await asyncio.to_thread(_copy_uf2)

                self._state = "rebooting_to_app"
                self._last_message = "Firmware written; waiting for Pico to reboot into USB Serial bridge..."
                for _ in range(16):
                    await asyncio.sleep(0.25)
                    if await asyncio.to_thread(find_rp2040_bootsel_drive, self._search_roots) is None:
                        break

                self._state = "success"
                self._last_flashed_at = datetime.now(timezone.utc).isoformat()
                self._last_message = "Pico programmed successfully! USB Serial bridge connecting..."
                logger.info("Successfully flashed %s to RP2040", self._uf2_path.name)
                return self.telemetry()
            except Exception as exc:
                self._state = "error"
                self._last_message = str(exc)
                raise
            finally:
                if self._resume_bridge is not None:
                    self._resume_bridge()