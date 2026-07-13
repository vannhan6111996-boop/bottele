import logging

from fastapi import APIRouter, Header, HTTPException, Request

from app.core.db import async_session
from app.services.sepay_webhook import process_sepay_webhook, verify_sepay_auth
from app.services.telegram_delivery import notify_user_delivery

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sepay"])


@router.get("/sepay/webhook")
async def sepay_webhook_ping() -> dict:
    from app.core.config import settings
    from app.services.sepay_webhook import sepay_key_looks_like_url

    return {
        "ok": True,
        "message": "SePay webhook endpoint. SePay must POST JSON here.",
        "auth_configured": bool((settings.sepay_api_key or "").strip()),
        "misconfigured_url_as_key": sepay_key_looks_like_url(),
    }


@router.post("/sepay/webhook")
async def sepay_webhook(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict:
    if not verify_sepay_auth(authorization):
        logger.warning("SePay webhook rejected: invalid authorization header")
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        payload = await request.json()
    except Exception as exc:
        logger.exception("SePay webhook invalid JSON: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc

    logger.info("SePay webhook received: keys=%s", list(payload.keys()) if isinstance(payload, dict) else type(payload))

    try:
        async with async_session() as session:
            result = await process_sepay_webhook(session, payload)
            order = result.get("order")
            if order is not None:
                await notify_user_delivery(order)
            if result.get("reason") not in ("delivered", "duplicate", "already_delivered"):
                logger.info("SePay webhook result: %s", result.get("reason"))
    except Exception as exc:
        logger.exception("SePay webhook processing error: %s", exc)
        raise HTTPException(status_code=500, detail="Processing error") from exc

    return {"success": True}
