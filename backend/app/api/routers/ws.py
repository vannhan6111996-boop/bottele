from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketException, status

from app.core.security import decode_access_token
from app.services.ws_hub import hub

router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def admin_realtime_ws(websocket: WebSocket, token: str = Query(..., min_length=10)) -> None:
    username = decode_access_token(token)
    if not username:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
    await hub.connect(websocket)
    try:
        await hub.run_client_loop(websocket)
    finally:
        await hub.disconnect(websocket)
