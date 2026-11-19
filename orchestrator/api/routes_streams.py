from __future__ import annotations

import os
import re
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from orchestrator.api.state import AppContainer, get_container
from orchestrator.media.media_prober import MediaProbeError
from orchestrator.media.onvif_responder import detect_lan_ip
from orchestrator.storage.models import StreamCreate, StreamUpdate

router = APIRouter(prefix="/api", tags=["streams"])


def _resolve_media_file(container: AppContainer, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = container.runtime.media_library_dir / candidate
    resolved = candidate.resolve()
    if not resolved.is_file():
        raise HTTPException(status_code=400, detail=f"Video file not found: {raw_path}")
    return resolved


@router.get("/media-files")
async def list_media_files(container: AppContainer = Depends(get_container)) -> list[dict[str, object]]:
    allowed = {".mp4", ".mkv", ".mov", ".avi", ".ts"}
    return [
        {"filename": entry.name, "size_bytes": entry.stat().st_size}
        for entry in sorted(container.runtime.media_library_dir.iterdir())
        if entry.is_file() and entry.suffix.lower() in allowed
    ]


@router.post("/media-files/upload")
async def upload_media_file(file: UploadFile = File(...), container: AppContainer = Depends(get_container)) -> dict[str, object]:
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(file.filename or "video.mp4").name)
    dest = container.runtime.media_library_dir / safe_name
    tmp = container.runtime.media_library_dir / f".upload_{os.getpid()}_{safe_name}"
    try:
        with tmp.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                out.write(chunk)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    return {"filename": dest.name, "size_bytes": dest.stat().st_size}


@router.get("/streams")
async def list_streams(container: AppContainer = Depends(get_container)) -> list[dict[str, object]]:
    streams = await container.repo.list_streams()
    lan_ip = detect_lan_ip()
    transcoding = container.stream_manager.get_transcoding_status()
    result: list[dict[str, object]] = []
    for s in streams:
        snap = container.stream_manager.get_snapshot(s.slug)
        result.append({
            **s.model_dump(),
            "rtsp_url": f"rtsp://{lan_ip}:{container.rtsp_port}/{s.slug}",
            "webrtc_url": f"http://{lan_ip}:8889/{s.slug}/",
            "worker": asdict(snap) if snap is not None else None,
            "transcoding_pct": transcoding.get(s.slug),
        })
    return result


@router.post("/streams")
async def create_stream(payload: StreamCreate, container: AppContainer = Depends(get_container)) -> dict[str, object]:
    existing = await container.repo.list_streams()
    if any(s.slug == payload.slug for s in existing):
        raise HTTPException(status_code=409, detail=f"Stream slug '{payload.slug}' already exists.")
    resolved_video = _resolve_media_file(container, payload.video_path)
    try:
        duration_ms, _, _, _, _ = await container.prober.probe_video(resolved_video)
    except MediaProbeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    created = await container.repo.create_stream(payload, duration_ms=duration_ms)
    if payload.enabled:
        async def _sync_dur(meta: object) -> None:
            dur = getattr(meta, "duration_ms", duration_ms)
            if dur != duration_ms:
                await container.repo.update_stream(created.id, StreamUpdate(), duration_ms=dur)

        container.stream_manager.start_stream_background(
            stream_slug=created.slug,
            source_video_path=resolved_video,
            target_fps=payload.target_fps,
            gop_seconds=payload.gop_seconds,
            on_ready=_sync_dur,
        )
    return {
        **created.model_dump(),
        "rtsp_url": f"rtsp://{detect_lan_ip()}:{container.rtsp_port}/{created.slug}",
        "worker": None,
        "transcoding_pct": 1 if payload.enabled else None,
    }


@router.patch("/streams/{stream_id}")
async def update_stream(stream_id: str, payload: StreamUpdate, container: AppContainer = Depends(get_container)) -> dict[str, object]:
    existing = await container.repo.get_stream(stream_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Stream not found")
    resolved_video = _resolve_media_file(container, payload.video_path or existing.video_path)
    next_fps = payload.target_fps if payload.target_fps is not None else existing.target_fps
    next_gop = payload.gop_seconds if payload.gop_seconds is not None else existing.gop_seconds
    next_enabled = payload.enabled if payload.enabled is not None else existing.enabled
    if next_enabled:
        container.stream_manager.start_stream_background(existing.slug, resolved_video, next_fps, next_gop)
    else:
        await container.stream_manager.stop_stream(existing.slug)
    updated = await container.repo.update_stream(stream_id, payload, duration_ms=existing.duration_ms)
    assert updated is not None
    return {**updated.model_dump(), "rtsp_url": f"rtsp://{detect_lan_ip()}:{container.rtsp_port}/{updated.slug}", "worker": None}


@router.delete("/streams/{stream_id}")
async def delete_stream(stream_id: str, container: AppContainer = Depends(get_container)) -> dict[str, bool]:
    existing = await container.repo.get_stream(stream_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Stream not found")
    await container.stream_manager.stop_stream(existing.slug)
    await container.repo.delete_stream(stream_id)
    return {"deleted": True}


@router.post("/streams/{stream_id}/restart")
async def restart_stream(stream_id: str, container: AppContainer = Depends(get_container)) -> dict[str, bool]:
    existing = await container.repo.get_stream(stream_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Stream not found")
    return {"restarted": await container.stream_manager.restart_stream(existing.slug, reason="Operator manual restart")}


@router.get("/streams/{stream_id}/preview.mp4")
async def stream_preview_video(stream_id: str, container: AppContainer = Depends(get_container)) -> FileResponse:
    existing = await container.repo.get_stream(stream_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Stream not found")
    resolved = _resolve_media_file(container, existing.video_path)
    return FileResponse(path=resolved, media_type="video/mp4", filename=resolved.name)