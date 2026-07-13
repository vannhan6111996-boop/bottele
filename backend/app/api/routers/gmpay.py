import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.core.db import async_session
from app.services.gmpay import is_configured
from app.services.gmpay_webhook import process_gmpay_webhook
from app.services.telegram_delivery import notify_user_delivery

logger = logging.getLogger(__name__)

router = APIRouter(tags=["gmpay"])


@router.get("/gmpay/webhook")
async def gmpay_webhook_ping() -> dict:
    return {
        "ok": True,
        "message": "GM Pay webhook endpoint. GM Pay must POST JSON here and expect plain text 'ok'.",
        "configured": is_configured(),
    }


@router.post("/gmpay/webhook", response_class=PlainTextResponse)
async def gmpay_webhook(request: Request) -> PlainTextResponse:
    if not is_configured():
        raise HTTPException(status_code=503, detail="GM Pay not configured")

    try:
        payload = await request.json()
    except Exception as exc:
        logger.exception("GMPay webhook invalid JSON: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid payload")

    logger.info("GMPay webhook received: trade_id=%s order_id=%s", payload.get("trade_id"), payload.get("order_id"))

    try:
        async with async_session() as session:
            result = await process_gmpay_webhook(session, payload)
            order = result.get("order")
            if order is not None:
                await notify_user_delivery(order)
            if result.get("reason") not in ("delivered", "duplicate", "already_delivered"):
                logger.info("GMPay webhook result: %s", result.get("reason"))
    except ValueError as exc:
        logger.warning("GMPay webhook rejected: %s", exc)
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("GMPay webhook processing error: %s", exc)
        raise HTTPException(status_code=500, detail="Processing error") from exc

    return PlainTextResponse("ok")
