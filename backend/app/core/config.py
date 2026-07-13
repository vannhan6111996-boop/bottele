from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = ""
    database_url: str = "postgresql+asyncpg://bottele:bottele_secret@localhost:5432/bottele"
    redis_url: str = "redis://localhost:6379/0"

    sepay_api_key: str = ""
    bank_account: str = ""
    bank_code: str = "MBBank"
    bank_account_name: str = ""

    order_expire_minutes: int = 10
    order_code_prefix: str = "DH"

    jwt_secret: str = "change_me"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    api_host: str = "0.0.0.0"
    api_port: int = 3113

    products_per_page: int = 8

    # Anti-flood: max actions per window before escalation
    flood_max_events: int = 10
    flood_window_seconds: int = 10
    # Ban ladder (seconds): 30s -> 1m -> 3m -> 5m -> permanent
    flood_ban_30s: int = 30
    flood_ban_1m: int = 60
    flood_ban_3m: int = 180
    flood_ban_5m: int = 300
    flood_violation_reset_hours: int = 24

    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    group_posts_upload_dir: str = "/app/uploads/group_posts"
    broadcast_upload_dir: str = "/app/uploads/broadcasts"

    gmpay_base_url: str = ""
    gmpay_pid: str = ""
    gmpay_secret: str = ""
    gmpay_notify_url: str = ""
    gmpay_currency: str = "usd"
    gmpay_redirect_url: str = ""


settings = Settings()
