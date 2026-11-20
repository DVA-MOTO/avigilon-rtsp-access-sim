from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from dataclasses import dataclass

import serial
import serial.tools.list_ports
import serial_asyncio

from orchestrator.serial_bridge.codecs import EncodedCredential
from orchestrator.storage.models import PanelTargetConfig, ReaderProtocol

logger = logging.getLogger(__name__)

# Raspberry Pi Pico (RP2040) standard USB CDC VID:PID pairs
DEFAULT_KNOWN_VID_PIDS: tuple[tuple[int, int], ...] = (
    (0x2E8A, 0x000A),  # Raspberry Pi Pico SDK CDC
    (0x2E8A, 0x0005),  # Raspberry Pi Pico MicroPython/Arduino CDC
    (0x2E8A, 0x000F),  # Raspberry Pi Pico W / RP2040
)


@dataclass(frozen=True, slots=True)
class BridgeTelemetry:
    """Live connection and health state of the USB hardware card bridge."""

    connected: bool
    dry_run: bool
    port: str | None
    usb_serial_number: str | None
    firmware_version: str | None
    tx_count: int
    error_count: int
    last_error: str | None
    last_heartbeat_age_sec: float | None


class HardwareBridgeDriver:
    """
    Self-healing Windows USB CDC serial driver for the RP2040 Wiegand/OSDP card bridge.
    Discovers the device by USB VID:PID and hardware Serial Number so Windows COM port
    reassignments never break connectivity.
    """

    def __init__(
        self,
        baudrate: int = 115200,
        preferred_port: str | None = None,
        preferred_serial_number: str | None = None,
        known_vid_pids: tuple[tuple[int, int], ...] = DEFAULT_KNOWN_VID_PIDS,
        dry_run: bool = False,
    ) -> None:
        self._baudrate = baudrate
        self._preferred_port = preferred_port.strip() if preferred_port else None
        self._locked_serial = preferred_serial_number.strip() if preferred_serial_number else None
        self._known_vid_pids = known_vid_pids
        self._dry_run = dry_run

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._active_port: str | None = None
        self._firmware_version: str | None = None
        self._last_heartbeat_ns: int | None = None
        self._last_error: str | None = None
        self._tx_count: int = 0
        self._error_count: int = 0

        self._io_lock = asyncio.Lock()
        self._paused = False
        self._stop_event = asyncio.Event()
        self._supervisor_task: asyncio.Task[None] | None = None

    @property
    def dry_run(self) -> bool:
        return self._dry_run

    def set_dry_run(self, enabled: bool) -> None:
        self._dry_run = enabled

    def telemetry(self) -> BridgeTelemetry:
        age = (
            round((time.perf_counter_ns() - self._last_heartbeat_ns) / 1_000_000_000.0, 2)
            if self._last_heartbeat_ns is not None
            else None
        )
        return BridgeTelemetry(
            connected=self._writer is not None and not self._writer.is_closing(),
            dry_run=self._dry_run,
            port=self._active_port,
            usb_serial_number=self._locked_serial,
            firmware_version=self._firmware_version,
            tx_count=self._tx_count,
            error_count=self._error_count,
            last_error=self._last_error,
            last_heartbeat_age_sec=age,
        )

    def discover_com_port(self) -> tuple[str, str | None] | None:
        """Scan Windows COM ports matching locked serial number, preferred port, or VID:PID."""
        ports = list(serial.tools.list_ports.comports())

        if self._locked_serial:
            for p in ports:
                if (p.serial_number or "").strip() == self._locked_serial:
                    return p.device, p.serial_number

        if self._preferred_port:
            for p in ports:
                if p.device.upper() == self._preferred_port.upper():
                    return p.device, p.serial_number

        for p in ports:
            if p.vid is not None and p.pid is not None and (p.vid, p.pid) in self._known_vid_pids:
                return p.device, p.serial_number

        return None

    async def start(self) -> None:
        if self._supervisor_task is not None and not self._supervisor_task.done():
            return
        self._stop_event.clear()
        self._supervisor_task = asyncio.create_task(
            self._supervise_connection(),
            name="usb-bridge-supervisor",
        )

    async def pause_for_flash(self) -> None:
        self._paused = True
        await self._disconnect()
        await asyncio.sleep(0.25)

    def resume_after_flash(self) -> None:
        self._paused = False

    async def stop(self) -> None:
        self._stop_event.set()
        if self._supervisor_task is not None:
            self._supervisor_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._supervisor_task
            self._supervisor_task = None
        await self._disconnect()

    async def _disconnect(self) -> None:
        writer = self._writer
        self._writer = None
        self._reader = None
        self._active_port = None
        if writer is not None:
            with contextlib.suppress(Exception):
                writer.close()
                await writer.wait_closed()

    async def _send_command_locked(self, payload: dict[str, object], timeout: float = 1.5) -> dict[str, object]:
        if self._writer is None or self._reader is None or self._writer.is_closing():
            raise ConnectionError("USB hardware card bridge is not connected.")

        wire_line = (json.dumps(payload, separators=(",", ":")) + "\n").encode("ascii")
        self._writer.write(wire_line)
        await asyncio.wait_for(self._writer.drain(), timeout=timeout)

        raw_reply = await asyncio.wait_for(self._reader.readline(), timeout=timeout)
        if not raw_reply:
            raise ConnectionError("EOF received from USB hardware card bridge.")

        decoded = raw_reply.decode("utf-8", errors="replace").strip()
        parsed = json.loads(decoded)
        if not isinstance(parsed, dict) or not parsed.get("ok", False):
            raise RuntimeError(f"Bridge firmware rejected command: {decoded}")
        return parsed

    async def _supervise_connection(self) -> None:
        while not self._stop_event.is_set():
            try:
                if self._paused:
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self._stop_event.wait(), timeout=0.5)
                    continue
                if self._writer is None or self._writer.is_closing():
                    discovered = await asyncio.to_thread(self.discover_com_port)
                    if discovered is None:
                        self._last_error = "Hardware card bridge USB device not detected"
                        with contextlib.suppress(TimeoutError):
                            await asyncio.wait_for(self._stop_event.wait(), timeout=1.5)
                        continue

                    com_port, usb_serial = discovered
                    reader, writer = await serial_asyncio.open_serial_connection(
                        url=com_port,
                        baudrate=self._baudrate,
                    )
                    self._reader = reader
                    self._writer = writer
                    self._active_port = com_port
                    if usb_serial:
                        self._locked_serial = usb_serial.strip()

                    async with self._io_lock:
                        ack = await self._send_command_locked({"cmd": "PING"}, timeout=2.0)
                    self._firmware_version = str(ack.get("fw", "unknown"))
                    self._last_heartbeat_ns = time.perf_counter_ns()
                    self._last_error = None
                    logger.info(
                        "Connected to Hardware Card Bridge on %s (SN=%s, FW=%s)",
                        com_port,
                        self._locked_serial,
                        self._firmware_version,
                    )
                else:
                    async with self._io_lock:
                        await self._send_command_locked({"cmd": "PING"}, timeout=1.5)
                    self._last_heartbeat_ns = time.perf_counter_ns()

                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop_event.wait(), timeout=1.0)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._last_error = str(exc)
                logger.warning("Hardware bridge connection lost (%s); reconnecting...", exc)
                await self._disconnect()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop_event.wait(), timeout=1.0)

    async def transmit_credential(
        self,
        target: PanelTargetConfig,
        credential: EncodedCredential,
    ) -> tuple[str, str]:
        """
        Dispatch an encoded credential to the target access panel via Wiegand or OSDP.
        Returns (status, detail) where status is 'SENT' or 'DRY_RUN'.
        """
        if self._dry_run:
            self._tx_count += 1
            return (
                "DRY_RUN",
                f"[DRY-RUN] {target.protocol.value} ch={target.hardware_channel} {credential.summary}",
            )

        if target.protocol == ReaderProtocol.WIEGAND:
            command: dict[str, object] = {
                "cmd": "WIEGAND",
                "ch": target.hardware_channel,
                "bits": credential.bitstring,
                "pw": target.pulse_width_us,
                "pi": target.pulse_interval_us,
            }
        else:
            command = {
                "cmd": "OSDP_RAW",
                "ch": target.hardware_channel,
                "addr": target.osdp_address,
                "bits": credential.bit_length,
                "hex": credential.hex_payload,
            }

        try:
            async with self._io_lock:
                ack = await self._send_command_locked(command, timeout=2.0)
            self._tx_count += 1
            return "SENT", f"ACK {ack}"
        except Exception as exc:
            self._error_count += 1
            self._last_error = str(exc)
            await self._disconnect()
            raise
