from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TelethonSendCodeRequest(BaseModel):
    phone: str
    label: str = ""


class TelethonVerifyCodeRequest(BaseModel):
    phone: str
    code: str


class TelethonVerifyPasswordRequest(BaseModel):
    phone: str
    password: str


class AccountLabelUpdate(BaseModel):
    label: str = ""


class TelegramAccountOut(BaseModel):
    id: int
    label: str = ""
    username: str | None = None
    first_name: str | None = None
    phone: str | None = None
    tg_user_id: int | None = None
    status: str = "disconnected"
    connected: bool = False
    last_checked_at: str | None = None
    error: str | None = None


class AccountsOverviewOut(BaseModel):
    configured: bool
    accounts: list[TelegramAccountOut] = Field(default_factory=list)


class TelegramGroupOut(BaseModel):
    id: int
    title: str
    username: str | None = None
    is_channel: bool = False
    is_group: bool = True
    is_forum: bool = False
    kind: str = "group"
    kind_label: str = "Nhóm"
    link: str | None = None


class ForumTopicOut(BaseModel):
    id: int
    title: str
    closed: bool = False


class PostTargetIn(BaseModel):
    chat_id: int
    topic_id: int | None = None
    label: str | None = None


class PostTargetOut(BaseModel):
    chat_id: int
    topic_id: int | None = None
    label: str | None = None


class ImportMessageRequest(BaseModel):
    ref: str = Field(..., min_length=1, description="Link t.me/... hoặc ID tin Saved Messages")
    account_id: int | None = None


class SavedMessageOut(BaseModel):
    id: int
    date: str | None = None
    preview: str
    has_custom_emoji: bool = False


class SavedMessageHtmlOut(BaseModel):
    html: str
    plain: str


class SchedulePresetOut(BaseModel):
    id: str
    label_vi: str
    description_vi: str
    slots: list[str]
    daily_limit: int


class GroupPostBlockIn(BaseModel):
    id: int | None = None
    account_id: int | None = None
    enabled: bool = True
    message_text: str = ""
    group_ids: list[PostTargetIn] = Field(default_factory=list)
    interval_minutes: int = Field(default=60, ge=1)
    schedule_mode: Literal["interval", "slots"] = "interval"
    schedule_slots: list[str] = Field(default_factory=list)
    daily_limit: int = Field(default=10, ge=1, le=500)
    delete_after_hours: int = Field(default=24, description="Âm = phút test, dương = giờ, 0 = không xóa")


class GroupPostBlockOut(BaseModel):
    id: int
    account_id: int | None = None
    account_label: str | None = None
    account_username: str | None = None
    account_connected: bool = False
    enabled: bool = True
    message_text: str = ""
    image_count: int = 0
    group_ids: list[PostTargetOut] = Field(default_factory=list)
    interval_minutes: int = 60
    schedule_mode: str = "interval"
    schedule_slots: list[str] = Field(default_factory=list)
    daily_limit: int = 10
    delete_after_hours: int = 24
    posts_today: int = 0
    posts_today_date: str | None = None
    last_post_at: datetime | None = None
    next_post_at: datetime | None = None
    pending_messages: int = 0


class GroupPostCampaignCreate(BaseModel):
    title: str
    blocks: list[GroupPostBlockIn] = Field(default_factory=list)


class GroupPostCampaignUpdate(BaseModel):
    title: str | None = None
    blocks: list[GroupPostBlockIn] | None = None


class GroupPostCampaignOut(BaseModel):
    id: int
    title: str
    status: str
    created_at: datetime
    blocks: list[GroupPostBlockOut] = Field(default_factory=list)
    total_targets: int = 0
    pending_messages: int = 0

    model_config = {"from_attributes": True}


class PaginatedGroupPostCampaigns(BaseModel):
    items: list[GroupPostCampaignOut]
    total: int
    page: int
    limit: int
