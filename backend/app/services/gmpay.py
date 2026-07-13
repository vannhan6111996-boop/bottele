from __future__ import annotations

import hashlib
import json
import logging
from decimal import Decimal
from typing import Any

import httpx

from app.core.config import settings
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)

ASSETS_CACHE_KEY = "gmpay:supported_assets"
ASSETS_CACHE_TTL = 300

GMPAY_STATUS_PAID = 2


def is_configured() -> bool:
    return bool(
        (settings.gmpay_base_url or "").strip()
        and (settings.gmpay_pid or "").strip()
        and (settings.gmpay_secret or "").strip()
        and (settings.gmpay_notify_url or "").strip()
    )


def _base_url() -> str:
    return (settings.gmpay_base_url or "").strip().rstrip("/")


def sign_params(params: dict[str, Any], secret: str) -> str:
    pairs: list[str] = []
    for key in sorted(params.keys()):
        if key == "signature":
            continue
        value = params[key]
        if value is None or value == "":
            continue
        pairs.append(f"{key}={value}")
    payload = "&".join(pairs) + secret
    return hashlib.md5(payload.encode("utf-8")).hexdigest().lower()


def verify_signature(params: dict[str, Any], secret: str) -> bool:
    expected = sign_params(params, secret)
    received = str(params.get("signature") or "").lower()
    return bool(received) and received == expected


def _normalize_asset_token(token: str) -> str:
    return (token or "").strip().lower()


def _normalize_network(network: str) -> str:
    return (network or "").strip().lower()


async def fetch_supported_assets(*, force: bool = False) -> list[dict[str, Any]]:
    if not is_configured():
        return []
    if not force:
        try:
            redis = await get_redis()
            cached = await redis.get(ASSETS_CACHE_KEY)
            if cached:
                data = json.loads(cached)
                if isinstance(data, list):
                    return data
        except Exception as exc:
            logger.warning("GMPay assets cache read failed: %s", exc)

    url = f"{_base_url()}/payments/gmpay/v1/config"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        logger.warning("GMPay config fetch failed: %s", exc)
        return []

    assets = (payload.get("data") or {}).get("supported_assets") or []
    normalized: list[dict[str, Any]] = []
    for item in assets:
        network = _normalize_network(item.get("network") or "")
        if not network:
            continue
        tokens = [_normalize_asset_token(t) for t in (item.get("tokens") or []) if t]
        tokens = [t for t in tokens if t]
        if not tokens:
            continue
        normalized.append(
            {
                "network": network,
                "display_name": item.get("display_name") or network.upper(),
                "tokens": tokens,
            }
        )

    try:
        redis = await get_redis()
        await redis.setex(ASSETS_CACHE_KEY, ASSETS_CACHE_TTL, json.dumps(normalized, ensure_ascii=False))
    except Exception as exc:
        logger.warning("GMPay assets cache write failed: %s", exc)
    return normalized


def flatten_asset_options(assets: list[dict[str, Any]]) -> list[dict[str, str]]:
    options: list[dict[str, str]] = []
    for asset in assets:
        network = asset["network"]
        label = asset.get("display_name") or network.upper()
        for token in asset.get("tokens") or []:
            options.append(
                {
                    "network": network,
                    "token": token,
                    "label": f"{label} · {token.upper()}",
                }
            )
    return options


def usd_amount_from_vnd(vnd_amount: int, rate: int, *, discount_percent: int = 0) -> Decimal:
    from app.services.exchange_rate import vnd_to_usdt_amount

    usdt = vnd_to_usdt_amount(vnd_amount, rate, discount_percent=discount_percent)
    return max(Decimal("0.01"), usdt)


async def create_transaction(
    *,
    order_id: str,
    amount_usd: Decimal,
    network: str,
    token: str,
    name: str = "",
) -> dict[str, Any]:
    if not is_configured():
        raise RuntimeError("Chưa cấu hình GM Pay (GMPAY_BASE_URL, GMPAY_PID, GMPAY_SECRET, GMPAY_NOTIFY_URL)")

    params: dict[str, Any] = {
        "pid": settings.gmpay_pid.strip(),
        "order_id": order_id,
        "currency": (settings.gmpay_currency or "usd").strip().lower(),
        "token": _normalize_asset_token(token),
        "network": _normalize_network(network),
        "amount": float(amount_usd),
        "notify_url": settings.gmpay_notify_url.strip(),
    }
    if name:
        params["name"] = name[:128]
    redirect = (settings.gmpay_redirect_url or "").strip()
    if redirect:
        params["redirect_url"] = redirect
    params["signature"] = sign_params(params, settings.gmpay_secret.strip())

    url = f"{_base_url()}/payments/gmpay/v1/order/create-transaction"
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(url, json=params)
        try:
            payload = response.json()
        except Exception as exc:
            raise RuntimeError(f"GM Pay trả về không phải JSON: {response.text[:200]}") from exc

    if response.status_code >= 400 or payload.get("status_code") != 200:
        message = payload.get("message") or response.text[:200]
        raise RuntimeError(f"GM Pay tạo đơn thất bại: {message}")

    data = payload.get("data") or {}
    if not data.get("payment_url"):
        raise RuntimeError("GM Pay không trả về payment_url")
    return data
