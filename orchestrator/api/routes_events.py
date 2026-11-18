from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from orchestrator.api.state import AppContainer, get_container
from orchestrator.serial_bridge.codecs import CredentialEncodingError
from orchestrator.storage.models import (
    CredentialFormat,
    PanelTargetConfig,
    PanelTargetCreate,
    PanelTargetUpdate,
    ScenarioBundle,
    ScheduledEventConfig,
    ScheduledEventCreate,
    ScheduledEventUpdate,
    TriggerAuditRecord,
)

router = APIRouter(prefix="/api", tags=["events"])


class ManualTriggerRequest(BaseModel):
    panel_target_id: str = Field(..., min_length=1)
    credential_format: CredentialFormat = CredentialFormat.WIEGAND_26
    facility_code: int = Field(default=100, ge=0, le=1048575)
    card_number: int = Field(default=12345, ge=0, le=1099511627775)
    raw_hex: str | None = None


@router.get("/targets", response_model=list[PanelTargetConfig])
async def list_targets(container: AppContainer = Depends(get_container)) -> list[PanelTargetConfig]:
    return await container.repo.list_panel_targets()


@router.post("/targets", response_model=PanelTargetConfig)
async def create_target(
    payload: PanelTargetCreate,
    container: AppContainer = Depends(get_container),
) -> PanelTargetConfig:
    return await container.repo.create_panel_target(payload)


@router.patch("/targets/{target_id}", response_model=PanelTargetConfig)
async def update_target(
    target_id: str,
    payload: PanelTargetUpdate,
    container: AppContainer = Depends(get_container),
) -> PanelTargetConfig:
    updated = await container.repo.update_panel_target(target_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Panel target not found")
    return updated


@router.get("/events", response_model=list[ScheduledEventConfig])
async def list_events(
    stream_id: str | None = None,
    container: AppContainer = Depends(get_container),
) -> list[ScheduledEventConfig]:
    return await container.repo.list_events(stream_id=stream_id)


@router.post("/events", response_model=ScheduledEventConfig)
async def create_event(
    payload: ScheduledEventCreate,
    container: AppContainer = Depends(get_container),
) -> ScheduledEventConfig:
    try:
        return await container.repo.create_event(payload)
    except CredentialEncodingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/events/{event_id}", response_model=ScheduledEventConfig)
async def update_event(
    event_id: str,
    payload: ScheduledEventUpdate,
    container: AppContainer = Depends(get_container),
) -> ScheduledEventConfig:
    updated = await container.repo.update_event(event_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Scheduled event not found")
    return updated


@router.delete("/events/{event_id}")
async def delete_event(event_id: str, container: AppContainer = Depends(get_container)) -> dict[str, bool]:
    deleted = await container.repo.delete_event(event_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Scheduled event not found")
    return {"deleted": True}


@router.post("/events/{event_id}/fire", response_model=TriggerAuditRecord)
async def fire_scheduled_event_now(
    event_id: str,
    container: AppContainer = Depends(get_container),
) -> TriggerAuditRecord:
    events = await container.repo.list_events()
    ev = next((e for e in events if e.id == event_id), None)
    if ev is None:
        raise HTTPException(status_code=404, detail="Scheduled event not found")
    target = await container.repo.get_panel_target(ev.panel_target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Panel target not found")
    stream = await container.repo.get_stream(ev.stream_id)
    slug = stream.slug if stream is not None else "manual"
    return await container.scheduler.fire_manual(
        target=target,
        credential_format=ev.credential_format,
        facility_code=ev.facility_code,
        card_number=ev.card_number,
        raw_hex=ev.raw_hex,
        stream_slug=slug,
    )


@router.post("/trigger/manual", response_model=TriggerAuditRecord)
async def fire_manual_trigger(
    payload: ManualTriggerRequest,
    container: AppContainer = Depends(get_container),
) -> TriggerAuditRecord:
    target = await container.repo.get_panel_target(payload.panel_target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Panel target not found")
    try:
        return await container.scheduler.fire_manual(
            target=target,
            credential_format=payload.credential_format,
            facility_code=payload.facility_code,
            card_number=payload.card_number,
            raw_hex=payload.raw_hex,
        )
    except CredentialEncodingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/audit", response_model=list[TriggerAuditRecord])
async def list_audit(limit: int = 100, container: AppContainer = Depends(get_container)) -> list[TriggerAuditRecord]:
    return await container.repo.list_audit(limit=limit)


@router.get("/scenario/export", response_model=ScenarioBundle)
async def export_scenario(container: AppContainer = Depends(get_container)) -> ScenarioBundle:
    return await container.repo.export_scenario()


@router.post("/scenario/import")
async def import_scenario(
    bundle: ScenarioBundle,
    container: AppContainer = Depends(get_container),
) -> dict[str, bool]:
    await container.repo.import_scenario(bundle, replace_existing=True)
    return {"imported": True}