from datetime import datetime

from pydantic import BaseModel


class AbuseLogOut(BaseModel):
    id: int
    telegram_id: int
    username: str | None
    action: str
    detail: str
    violation_level: int
    ban_seconds: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedAbuseLogs(BaseModel):
    items: list[AbuseLogOut]
    total: int
    page: int
    limit: int
