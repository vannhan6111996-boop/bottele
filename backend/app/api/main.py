import asyncio
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import require_full_admin
from app.api.routers import abuse_logs, auth, backup, bot_simulator, broadcast, coupons, customers, events, group_posts, inventory, orders, products, sepay, sepay_transactions, stats, system, ws
from app.api.routers import settings as settings_router
from app.core.config import settings
from app.core.db import async_session, init_db
from app.core.redis_client import close_redis
from app.services.exchange_rate import refresh_usdt_vnd_rate
from app.services.inventory import expire_pending_orders
from app.services.db_migrate import run_migrations
from app.services.group_post_worker import group_post_worker_loop
from app.services.ws_hub import hub

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="BotTele API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sepay.router)
app.include_router(auth.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(system.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(ws.router, prefix="/api")
app.include_router(products.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(coupons.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(inventory.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(customers.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(abuse_logs.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(broadcast.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(settings_router.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(group_posts.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(bot_simulator.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(sepay_transactions.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(events.router, prefix="/api", dependencies=[Depends(require_full_admin)])
app.include_router(backup.router, prefix="/api", dependencies=[Depends(require_full_admin)])


async def expiry_loop() -> None:
    while True:
        try:
            async with async_session() as session:
                await expire_pending_orders(session)
        except Exception as exc:
            logger.exception("API expiry loop error: %s", exc)
        await asyncio.sleep(60)


async def exchange_rate_loop() -> None:
    while True:
        try:
            async with async_session() as session:
                from app.services.usdt_pricing import get_manual_usdt_rate

                manual = await get_manual_usdt_rate(session)
                rate = await refresh_usdt_vnd_rate(manual_rate=manual)
                logger.info("USDT/VND rate refreshed: %s", rate)
        except Exception as exc:
            logger.exception("Exchange rate loop error: %s", exc)
        await asyncio.sleep(180)


@app.on_event("startup")
async def startup() -> None:
    await init_db()
    await run_migrations()
    from app.core.config import settings as env_settings
    from app.services.sepay_webhook import sepay_key_looks_like_url

    if sepay_key_looks_like_url():
        logger.error(
            "SEPAY_API_KEY looks like a webhook URL. Put SePay API Key in .env; "
            "configure webhook URL only in SePay dashboard → %s/telebot/sepay/webhook",
            f"http://localhost:{env_settings.api_port}",
        )
    elif not (env_settings.sepay_api_key or "").strip():
        logger.warning("SEPAY_API_KEY is empty — webhooks accept any request (OK for dev, set key in production)")

    asyncio.create_task(expiry_loop())
    asyncio.create_task(exchange_rate_loop())
    asyncio.create_task(group_post_worker_loop())
    try:
        async with async_session() as session:
            from app.services.usdt_pricing import get_manual_usdt_rate

            await refresh_usdt_vnd_rate(manual_rate=await get_manual_usdt_rate(session))
    except Exception as exc:
        logger.warning("Initial USDT rate fetch failed: %s", exc)
    await hub.start()
    logger.info("API started on port %s", settings.api_port)


@app.on_event("shutdown")
async def shutdown() -> None:
    await hub.stop()
    await close_redis()


@app.get("/health")
async def health() -> dict:
    checks: dict[str, str] = {}
    try:
        from sqlalchemy import text
        from app.core.db import async_session

        async with async_session() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error:{exc.__class__.__name__}"

    try:
        from app.core.redis_client import get_redis

        redis = await get_redis()
        await redis.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error:{exc.__class__.__name__}"

    status = "ok" if all(v == "ok" for v in checks.values()) else "degraded"
    return {"status": status, "checks": checks}
