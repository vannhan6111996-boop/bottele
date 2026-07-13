from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class SetupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)


class SetupStatusResponse(BaseModel):
    setup_required: bool


class ProductCreate(BaseModel):
    name: str
    description: str = ""
    price: int = Field(gt=0)
    warranty_type: str = "1d"
    warranty_custom: str = ""
    usage_guide: str = ""
    requires_admin_contact: bool = False
    delivery_format: Literal["text", "json_file"] = "text"
    is_active: bool = True
    sort_order: int = 0
    sale_price: int | None = Field(default=None, gt=0)
    sale_starts_at: datetime | None = None
    sale_ends_at: datetime | None = None
    sale_quantity_limit: int | None = Field(default=None, gt=0)


class ProductUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    price: int | None = Field(default=None, gt=0)
    warranty_type: str | None = None
    warranty_custom: str | None = None
    usage_guide: str | None = None
    requires_admin_contact: bool | None = None
    delivery_format: Literal["text", "json_file"] | None = None
    is_active: bool | None = None
    sort_order: int | None = None
    sale_price: int | None = Field(default=None, gt=0)
    sale_starts_at: datetime | None = None
    sale_ends_at: datetime | None = None
    sale_quantity_limit: int | None = Field(default=None, gt=0)


class ProductPreviewRequest(BaseModel):
    name: str = "Tên sản phẩm"
    description: str = ""
    price: int = Field(default=100000, gt=0)
    warranty_type: str = "1d"
    warranty_custom: str = ""
    usage_guide: str = ""
    requires_admin_contact: bool = False
    preview_stock: int = Field(default=7, ge=0)
    preview_sold: int = Field(default=0, ge=0)
    sale_price: int | None = Field(default=None, gt=0)
    sale_starts_at: datetime | None = None
    sale_ends_at: datetime | None = None
    sale_quantity_limit: int | None = Field(default=None, gt=0)
    lang: str = "vi"


class ProductPreviewResponse(BaseModel):
    detail_html: str
    quantity_prompt: str
    list_label: str


class ProductReorderRequest(BaseModel):
    product_ids: list[int] = Field(min_length=1)


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    price: int
    warranty_type: str
    warranty_custom: str
    usage_guide: str = ""
    requires_admin_contact: bool
    delivery_format: str = "text"
    is_active: bool
    sort_order: int
    sale_price: int | None = None
    sale_starts_at: datetime | None = None
    sale_ends_at: datetime | None = None
    sale_quantity_limit: int | None = None
    sale_quantity_sold: int = 0
    flash_slots_remaining: int | None = None
    flash_sale_active: bool = False
    effective_price: int = 0
    stock: int = 0
    sold: int = 0

    model_config = {"from_attributes": True}


class InventoryUpload(BaseModel):
    product_id: int
    items: list[str] = Field(default_factory=list)
    content: str | None = None


class InventoryWithdraw(BaseModel):
    product_id: int
    quantity: int = Field(default=1, ge=1, le=10000)
    item_ids: list[int] | None = None


class InventoryWithdrawItemOut(BaseModel):
    id: int
    payload: str


class InventoryWithdrawResponse(BaseModel):
    removed: int
    product_id: int
    product_name: str
    delivery_format: str = "text"
    export_content: str = ""
    export_filename: str | None = None
    items: list[InventoryWithdrawItemOut]


class InventoryItemOut(BaseModel):
    id: int
    product_id: int
    product_name: str | None = None
    payload: str
    status: str
    order_id: int | None
    sold_at: datetime | None

    model_config = {"from_attributes": True}


class PaginatedInventoryItems(BaseModel):
    items: list[InventoryItemOut]
    total: int
    page: int
    limit: int


class CouponCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    discount_type: str = Field(pattern="^(percent|fixed)$")
    discount_value: int = Field(gt=0)
    min_order_amount: int = Field(default=0, ge=0)
    max_discount: int | None = Field(default=None, gt=0)
    usage_limit: int | None = Field(default=None, gt=0)
    per_user_limit: int | None = Field(default=None, gt=0)
    product_id: int | None = None
    is_active: bool = True
    valid_from: datetime | None = None
    valid_until: datetime | None = None


class CouponUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=32)
    discount_type: str | None = Field(default=None, pattern="^(percent|fixed)$")
    discount_value: int | None = Field(default=None, gt=0)
    min_order_amount: int | None = Field(default=None, ge=0)
    max_discount: int | None = None
    usage_limit: int | None = None
    per_user_limit: int | None = None
    product_id: int | None = None
    is_active: bool | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None


class CouponOut(BaseModel):
    id: int
    code: str
    discount_type: str
    discount_value: int
    min_order_amount: int
    max_discount: int | None
    usage_limit: int | None
    used_count: int
    per_user_limit: int | None
    product_id: int | None
    product_name: str | None = None
    is_active: bool
    valid_from: datetime | None
    valid_until: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedCoupons(BaseModel):
    items: list[CouponOut]
    total: int
    page: int
    limit: int


class OrderOut(BaseModel):
    id: int
    code: str
    user_id: int
    telegram_id: int | None = None
    username: str | None = None
    product_id: int
    product_name: str | None = None
    product_description: str | None = None
    product_warranty: str | None = None
    quantity: int
    subtotal_amount: int = 0
    flash_discount_amount: int = 0
    discount_amount: int = 0
    flash_sale_applied: bool = False
    coupon_code: str | None = None
    total_amount: int
    delivery_details: str | None = None
    status: str
    expires_at: datetime | None
    paid_at: datetime | None
    delivered_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerOut(BaseModel):
    id: int
    telegram_id: int
    username: str | None
    first_name: str | None
    language: str
    is_blocked: bool
    total_spent: int
    created_at: datetime
    last_seen: datetime

    model_config = {"from_attributes": True}


class BroadcastCreate(BaseModel):
    message: str = ""
    target: str = "all"


class BroadcastOut(BaseModel):
    id: int
    message: str
    target: str
    status: str
    sent_count: int
    image_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedBroadcasts(BaseModel):
    items: list[BroadcastOut]
    total: int
    page: int
    limit: int


class SettingsUpdate(BaseModel):
    settings: dict[str, str]


class StatsOut(BaseModel):
    revenue_today: int
    revenue_week: int
    revenue_month: int
    total_revenue: int
    total_orders: int
    delivered_orders: int
    pending_orders: int
    total_users: int
    top_products: list[dict[str, Any]]
    revenue_chart: list[dict[str, Any]]


class ContainerStatOut(BaseModel):
    name: str
    cpu_percent: float
    memory_usage: str
    memory_percent: float


class SystemResourcesOut(BaseModel):
    available: bool
    host_metrics: bool
    hostname: str
    cpu_count: int
    cpu_percent: float
    load_avg: list[float]
    memory_total_bytes: int
    memory_used_bytes: int
    memory_percent: float
    disk_total_bytes: int
    disk_used_bytes: int
    disk_percent: float
    containers: list[ContainerStatOut]
    updated_at: str


class SepayWebhookPayload(BaseModel):
    id: int
    gateway: str | None = None
    transactionDate: str | None = None
    accountNumber: str | None = None
    subAccount: str | None = None
    code: str | None = None
    content: str
    transferType: str | None = None
    description: str | None = None
    transferAmount: int
    accumulated: int | None = None
    referenceCode: str | None = None


class PaginatedOrders(BaseModel):
    items: list[OrderOut]
    total: int
    page: int
    limit: int


class SepayTransactionOut(BaseModel):
    id: int
    sepay_id: int
    order_id: int | None
    order_code: str | None
    expected_amount: int | None
    amount: int
    amount_mismatch: bool
    gateway: str | None
    content: str
    created_at: datetime


class PaginatedSepayTransactions(BaseModel):
    items: list[SepayTransactionOut]
    total: int
    page: int
    limit: int


class PaginatedCustomers(BaseModel):
    items: list[CustomerOut]
    total: int
    page: int
    limit: int


class PaginatedProducts(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    limit: int


class BotTextItemOut(BaseModel):
    key: str
    label: str
    group: str
    placeholders: str
    default_vi: str
    default_en: str
    custom_vi: str
    custom_en: str


class BotTextsOut(BaseModel):
    groups: list[dict[str, str]]
    items: list[BotTextItemOut]


class BotTextsUpdate(BaseModel):
    overrides: dict[str, dict[str, str]]


class CustomerDetailOut(CustomerOut):
    orders: list[OrderOut] = []


class AdminOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)
    role: str = "admin"


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class AuditLogOut(BaseModel):
    id: int
    admin_username: str
    action: str
    detail: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RuntimeConfigOut(BaseModel):
    bank_account: str
    bank_code: str
    bank_account_name: str
    sepay_configured: bool
    order_code_prefix: str
    note: str = "Bank/SePay secrets are configured via .env on the server."
