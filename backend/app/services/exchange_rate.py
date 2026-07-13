from __future__ import annotations

import logging
import time
from decimal import Decimal, ROUND_HALF_UP

import httpx

from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)

CACHE_KEY = "exchange:usdt_vnd"
CACHE_TTL = 300
BINANCE_P2P_URL = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/portal/search"
DEFAULT_RATE = 25_500

_memory_rate: int = DEFAULT_RATE
_memory_at: float = 0.0


async def fetch_usdt_vnd_from_binance() -> int | None:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                BINANCE_P2P_URL,
                json={
                    "fiat": "VND",
                    "page": 1,
                    "rows": 10,
                    "tradeType": "BUY",
                    "asset": "USDT",
                    "payTypes": [],
                },
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        logger.warning("Binance P2P rate fetch failed: %s", exc)
        return None

    ads = payload.get("data") or []
    prices: list[int] = []
    for ad in ads[:5]:
        raw = (ad.get("adv") or {}).get("price")
        if raw is None:
            continue
        try:
            prices.append(int(float(str(raw).replace(",", ""))))
        except (TypeError, ValueError):
            continue
    if not prices:
        return None
    return sum(prices) // len(prices)


async def refresh_usdt_vnd_rate(*, manual_rate: int | None = None) -> int:
    global _memory_rate, _memory_at

    rate = manual_rate or await fetch_usdt_vnd_from_binance() or _memory_rate or DEFAULT_RATE
    rate = max(1, int(rate))
    _memory_rate = rate
    _memory_at = time.time()
    try:
        redis = await get_redis()
        await redis.set(CACHE_KEY, str(rate), ex=CACHE_TTL)
    except Exception as exc:
        logger.warning("Redis rate cache failed: %s", exc)
    return rate


async def get_usdt_vnd_rate(*, manual_rate: int | None = None) -> int:
    if manual_rate and manual_rate > 0:
        return manual_rate

    try:
        redis = await get_redis()
        cached = await redis.get(CACHE_KEY)
        if cached:
            return max(1, int(cached))
    except Exception:
        pass

    if _memory_rate > 0 and (time.time() - _memory_at) < CACHE_TTL:
        return _memory_rate

    return await refresh_usdt_vnd_rate(manual_rate=manual_rate)


def vnd_to_usdt_amount(vnd_amount: int, rate: int, *, discount_percent: int = 0) -> Decimal:
    if rate <= 0 or vnd_amount <= 0:
        return Decimal("0")
    discounted = vnd_amount * max(0, 100 - discount_percent) // 100
    raw = Decimal(discounted) / Decimal(rate)
    return raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def format_usdt_price(usdt: Decimal, lang: str = "vi") -> str:
    text = f"{usdt:.2f}"
    if lang == "en":
        return f"${text}"
    return f"{text} USDT"
