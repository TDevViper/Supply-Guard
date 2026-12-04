from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from app.services.ingestion_service import subscribe_updates, unsubscribe_updates

router = APIRouter()


@router.get("/stream")
async def stream_updates(
    request: Request,
    once: bool = Query(default=False, description="Emit initial event and close (useful for tests)"),
):
    """Server-Sent Events stream pushing live ingestion updates to the dashboard."""
    loop = asyncio.get_running_loop()
    queue = subscribe_updates(loop)

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'ok'})}\n\n"
            if once:
                return
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: update\ndata: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_updates(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
