from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class PanelModel(StrEnum):
    MERCURY_MP1501 = "MERCURY_MP1501"
    AVIGILON_OP_CR_SDC = "AVIGILON_OP_CR_SDC"


class ReaderProtocol(StrEnum):
    WIEGAND = "WIEGAND"
    OSDP = "OSDP"


class CredentialFormat(StrEnum):
    WIEGAND_26 = "WIEGAND_26"
    WIEGAND_34 = "WIEGAND_34"
    WIEGAND_35_CORP1000 = "WIEGAND_35_CORP1000"
    WIEGAND_37_H10302 = "WIEGAND_37_H10302"
    WIEGAND_37_H10304 = "WIEGAND_37_H10304"
    RAW_HEX = "RAW_HEX"


class StreamCreate(BaseModel):
    slug: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    name: str = Field(..., min_length=1, max_length=120)
    video_path: str = Field(..., min_length=1)
    target_fps: int = Field(default=30, ge=5, le=60)
    gop_seconds: float = Field(default=1.0, ge=0.5, le=5.0)
    enabled: bool = True


class StreamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    video_path: str | None = Field(default=None, min_length=1)
    target_fps: int | None = Field(default=None, ge=5, le=60)
    gop_seconds: float | None = Field(default=None, ge=0.5, le=5.0)
    enabled: bool | None = None


class StreamConfig(StreamCreate):
    id: str = Field(default_factory=lambda: str(uuid4()))
    duration_ms: int = Field(default=0, ge=0)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class PanelTargetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    panel_model: PanelModel
    reader_port: int = Field(default=1, ge=1, le=2)
    protocol: ReaderProtocol = ReaderProtocol.WIEGAND
    hardware_channel: int = Field(default=1, ge=1, le=4)
    osdp_address: int = Field(default=0, ge=0, le=126)
    pulse_width_us: int = Field(default=50, ge=20, le=500)
    pulse_interval_us: int = Field(default=1000, ge=200, le=10000)


class PanelTargetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    panel_model: PanelModel | None = None
    reader_port: int | None = Field(default=None, ge=1, le=2)
    protocol: ReaderProtocol | None = None
    hardware_channel: int | None = Field(default=None, ge=1, le=4)
    osdp_address: int | None = Field(default=None, ge=0, le=126)
    pulse_width_us: int | None = Field(default=None, ge=20, le=500)
    pulse_interval_us: int | None = Field(default=None, ge=200, le=10000)


class PanelTargetConfig(PanelTargetCreate):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ScheduledEventCreate(BaseModel):
    stream_id: str = Field(..., min_length=1)
    panel_target_id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=120)
    trigger_pts_ms: int = Field(..., ge=0)
    latency_offset_ms: int = Field(default=0, ge=-10000, le=10000)
    credential_format: CredentialFormat = CredentialFormat.WIEGAND_26
    facility_code: int = Field(default=100, ge=0, le=1048575)
    card_number: int = Field(default=12345, ge=0, le=1099511627775)
    raw_hex: str | None = Field(default=None, max_length=128)
    loop_interval: int = Field(default=1, ge=1, le=1000)
    enabled: bool = True

    @field_validator("raw_hex")
    @classmethod
    def _validate_raw_hex(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        cleaned = value.strip().removeprefix("0x").removeprefix("0X")
        int(cleaned, 16)
        return cleaned.upper()


class ScheduledEventUpdate(BaseModel):
    panel_target_id: str | None = None
    label: str | None = Field(default=None, min_length=1, max_length=120)
    trigger_pts_ms: int | None = Field(default=None, ge=0)
    latency_offset_ms: int | None = Field(default=None, ge=-10000, le=10000)
    credential_format: CredentialFormat | None = None
    facility_code: int | None = Field(default=None, ge=0, le=1048575)
    card_number: int | None = Field(default=None, ge=0, le=1099511627775)
    raw_hex: str | None = Field(default=None, max_length=128)
    loop_interval: int | None = Field(default=None, ge=1, le=1000)
    enabled: bool | None = None


class ScheduledEventConfig(ScheduledEventCreate):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TriggerAuditRecord(BaseModel):
    id: int | None = None
    event_id: str | None = None
    stream_slug: str
    panel_target_name: str
    protocol: ReaderProtocol
    credential_summary: str
    pts_ms: int
    loop_index: int
    status: Literal["SENT", "DRY_RUN", "ERROR"]
    detail: str = ""
    fired_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ScenarioBundle(BaseModel):
    """Portable JSON representation of streams, panel targets, and scheduled events."""

    version: str = "1.0"
    exported_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    streams: list[StreamConfig]
    panel_targets: list[PanelTargetConfig]
    events: list[ScheduledEventConfig]
