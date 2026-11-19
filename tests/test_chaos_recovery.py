import asyncio
from unittest.mock import AsyncMock, MagicMock
import pytest
from orchestrator.media.stream_worker import StreamWorker, WorkerState
from orchestrator.supervisor.health_watchdog import HealthWatchdog

@pytest.mark.asyncio
async def test_watchdog_detects_stalled_stream_and_restarts_in_isolation():
    manager = MagicMock()
    snap = MagicMock()
    snap.stream_slug = "cam1"
    snap.state = WorkerState.RUNNING
    snap.uptime_seconds = 12.0
    manager.get_all_snapshots.return_value = [snap]
    manager.restart_stream = AsyncMock(return_value=True)

    wd = HealthWatchdog(stream_manager=manager, bridge=MagicMock(), stall_threshold_polls=2)

    class FakeResp:
        def raise_for_status(self): pass
        def json(self): return {"items": [{"name": "cam1", "bytesReceived": 50000}]}

    class FakeClient:
        async def get(self, url): return FakeResp()

    client = FakeClient()
    await wd._inspect_once(client)
    await wd._inspect_once(client)
    await wd._inspect_once(client)
    manager.restart_stream.assert_awaited_once()