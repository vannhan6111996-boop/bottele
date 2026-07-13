from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.core.redis_client import get_redis
from app.core.security import decode_access_token
from app.services.realtime import CHANNEL

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/stream")
async def admin_events_stream(token: str = Query(..., min_length=10)) -> StreamingResponse:
    """Legacy SSE — prefer WebSocket /api/ws."""
    username = decode_access_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token")

    async def event_generator():
        redis = await get_redis()
        pubsub = redis.pubsub()
        await pubsub.subscribe(CHANNEL)
        yield f"data: {json.dumps({'type': 'connected'})}\n\n"
        try:
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=30.0)
                if message is None:
                    yield ": keepalive\n\n"
                    continue
                if message.get("type") != "message":
                    continue
                data = message.get("data")
                if isinstance(data, bytes):
                    data = data.decode("utf-8")
                yield f"data: {data}\n\n"
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("SSE stream error: %s", exc)
        finally:
            await pubsub.unsubscribe(CHANNEL)
            await pubsub.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
