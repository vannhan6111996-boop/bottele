from sqlalchemy import text

from app.core.db import engine


async def run_migrations() -> None:
    statements = [
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS warranty_type VARCHAR(32) DEFAULT '1d'",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS warranty_custom VARCHAR(255) DEFAULT ''",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS requires_admin_contact BOOLEAN DEFAULT FALSE",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS usage_guide TEXT DEFAULT ''",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ",
        "ALTER TABLE posted_group_messages ALTER COLUMN campaign_id DROP NOT NULL",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_chat_id BIGINT",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_info_message_id INTEGER",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS qr_message_id INTEGER",
        """
        CREATE TABLE IF NOT EXISTS group_post_campaigns (
            id SERIAL PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            message_text TEXT DEFAULT '',
            image_path VARCHAR(512),
            group_ids TEXT DEFAULT '[]',
            interval_minutes INTEGER DEFAULT 60,
            daily_limit INTEGER DEFAULT 10,
            delete_after_hours INTEGER DEFAULT 24,
            status VARCHAR(20) DEFAULT 'draft',
            posts_today INTEGER DEFAULT 0,
            posts_today_date VARCHAR(10),
            last_post_at TIMESTAMPTZ,
            next_post_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS posted_group_messages (
            id SERIAL PRIMARY KEY,
            campaign_id INTEGER REFERENCES group_post_campaigns(id) ON DELETE CASCADE,
            chat_id BIGINT NOT NULL,
            message_id INTEGER NOT NULL,
            posted_at TIMESTAMPTZ DEFAULT NOW(),
            delete_at TIMESTAMPTZ,
            deleted_at TIMESTAMPTZ,
            pending_delete BOOLEAN DEFAULT FALSE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_audit_logs (
            id SERIAL PRIMARY KEY,
            admin_username VARCHAR(100) NOT NULL,
            action VARCHAR(100) NOT NULL,
            detail TEXT DEFAULT '',
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_admin_audit_logs_username ON admin_audit_logs(admin_username)",
        "CREATE INDEX IF NOT EXISTS idx_admin_audit_logs_action ON admin_audit_logs(action)",
        """
        CREATE TABLE IF NOT EXISTS coupons (
            id SERIAL PRIMARY KEY,
            code VARCHAR(32) NOT NULL UNIQUE,
            discount_type VARCHAR(16) DEFAULT 'percent',
            discount_value INTEGER NOT NULL,
            min_order_amount INTEGER DEFAULT 0,
            max_discount INTEGER,
            usage_limit INTEGER,
            used_count INTEGER DEFAULT 0,
            per_user_limit INTEGER,
            product_id INTEGER REFERENCES products(id),
            is_active BOOLEAN DEFAULT TRUE,
            valid_from TIMESTAMPTZ,
            valid_until TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_coupons_code ON coupons(code)",
        "CREATE INDEX IF NOT EXISTS idx_coupons_product_id ON coupons(product_id)",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS subtotal_amount INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_amount INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS coupon_id INTEGER REFERENCES coupons(id)",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(32)",
        "CREATE INDEX IF NOT EXISTS idx_orders_coupon_id ON orders(coupon_id)",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS sale_price INTEGER",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS sale_starts_at TIMESTAMPTZ",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS sale_ends_at TIMESTAMPTZ",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS flash_discount_amount INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS flash_sale_applied BOOLEAN DEFAULT FALSE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS language_confirmed BOOLEAN DEFAULT FALSE",
        "UPDATE users SET language_confirmed = TRUE WHERE language_confirmed = FALSE",
        "UPDATE users SET language = 'vi', language_confirmed = TRUE WHERE language IS DISTINCT FROM 'vi' OR language_confirmed IS NOT TRUE",
        "UPDATE orders SET delivered_at = paid_at WHERE status = 'delivered' AND delivered_at IS NULL AND paid_at IS NOT NULL",
        "ALTER TABLE group_post_campaigns ADD COLUMN IF NOT EXISTS schedule_mode VARCHAR(16) DEFAULT 'interval'",
        "ALTER TABLE group_post_campaigns ADD COLUMN IF NOT EXISTS schedule_slots TEXT DEFAULT '[]'",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS delivery_format VARCHAR(16) DEFAULT 'text'",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS sale_quantity_limit INTEGER",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS sale_quantity_sold INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS flash_sale_units INTEGER DEFAULT 0",
        "ALTER TABLE broadcasts ADD COLUMN IF NOT EXISTS media_paths TEXT DEFAULT '[]'",
        "ALTER TABLE group_post_campaigns ADD COLUMN IF NOT EXISTS media_paths TEXT DEFAULT '[]'",
        """
        CREATE TABLE IF NOT EXISTS telegram_accounts (
            id SERIAL PRIMARY KEY,
            label VARCHAR(255) DEFAULT '',
            session_string TEXT DEFAULT '',
            tg_user_id BIGINT,
            username VARCHAR(255),
            first_name VARCHAR(255),
            phone VARCHAR(32),
            status VARCHAR(20) DEFAULT 'disconnected',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            last_checked_at TIMESTAMPTZ
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_telegram_accounts_status ON telegram_accounts(status)",
        """
        CREATE TABLE IF NOT EXISTS group_post_blocks (
            id SERIAL PRIMARY KEY,
            campaign_id INTEGER REFERENCES group_post_campaigns(id) ON DELETE CASCADE,
            account_id INTEGER REFERENCES telegram_accounts(id) ON DELETE SET NULL,
            enabled BOOLEAN DEFAULT TRUE,
            message_text TEXT DEFAULT '',
            media_paths TEXT DEFAULT '[]',
            group_ids TEXT DEFAULT '[]',
            interval_minutes INTEGER DEFAULT 60,
            schedule_mode VARCHAR(16) DEFAULT 'interval',
            schedule_slots TEXT DEFAULT '[]',
            daily_limit INTEGER DEFAULT 10,
            delete_after_hours INTEGER DEFAULT 24,
            posts_today INTEGER DEFAULT 0,
            posts_today_date VARCHAR(10),
            last_post_at TIMESTAMPTZ,
            next_post_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_group_post_blocks_campaign ON group_post_blocks(campaign_id)",
        "CREATE INDEX IF NOT EXISTS idx_group_post_blocks_account ON group_post_blocks(account_id)",
        "ALTER TABLE posted_group_messages ADD COLUMN IF NOT EXISTS block_id INTEGER REFERENCES group_post_blocks(id) ON DELETE SET NULL",
        "ALTER TABLE posted_group_messages ADD COLUMN IF NOT EXISTS account_id INTEGER REFERENCES telegram_accounts(id) ON DELETE SET NULL",
        "CREATE INDEX IF NOT EXISTS idx_posted_group_messages_block ON posted_group_messages(block_id)",
        "CREATE INDEX IF NOT EXISTS idx_posted_group_messages_account ON posted_group_messages(account_id)",
        # Migrate legacy single Telethon session (settings.telethon_session) -> first telegram_accounts row
        """
        INSERT INTO telegram_accounts (label, session_string, status)
        SELECT 'Tài khoản 1', s.value, 'connected'
        FROM settings s
        WHERE s.key = 'telethon_session'
          AND COALESCE(s.value, '') <> ''
          AND NOT EXISTS (SELECT 1 FROM telegram_accounts)
        """,
        # Migrate each legacy campaign into one block bound to the first account
        """
        INSERT INTO group_post_blocks (
            campaign_id, account_id, enabled, message_text, media_paths, group_ids,
            interval_minutes, schedule_mode, schedule_slots, daily_limit, delete_after_hours,
            posts_today, posts_today_date, last_post_at, next_post_at
        )
        SELECT
            c.id,
            (SELECT id FROM telegram_accounts ORDER BY id ASC LIMIT 1),
            TRUE,
            COALESCE(c.message_text, ''),
            COALESCE(c.media_paths, '[]'),
            COALESCE(c.group_ids, '[]'),
            COALESCE(c.interval_minutes, 60),
            COALESCE(c.schedule_mode, 'interval'),
            COALESCE(c.schedule_slots, '[]'),
            COALESCE(c.daily_limit, 10),
            COALESCE(c.delete_after_hours, 24),
            COALESCE(c.posts_today, 0),
            c.posts_today_date,
            c.last_post_at,
            c.next_post_at
        FROM group_post_campaigns c
        WHERE NOT EXISTS (
            SELECT 1 FROM group_post_blocks b WHERE b.campaign_id = c.id
        )
        """,
        # Backfill account_id on existing posted messages so deletion uses the right session
        """
        UPDATE posted_group_messages pm
        SET account_id = (SELECT id FROM telegram_accounts ORDER BY id ASC LIMIT 1)
        WHERE pm.account_id IS NULL
          AND EXISTS (SELECT 1 FROM telegram_accounts)
        """,
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_method VARCHAR(16)",
        "ALTER TABLE orders ADD COLUMN IF NOT EXISTS gmpay_trade_id VARCHAR(64)",
        "CREATE INDEX IF NOT EXISTS idx_orders_gmpay_trade_id ON orders(gmpay_trade_id)",
        """
        CREATE TABLE IF NOT EXISTS gmpay_transactions (
            id SERIAL PRIMARY KEY,
            trade_id VARCHAR(64) NOT NULL UNIQUE,
            order_id INTEGER REFERENCES orders(id),
            network VARCHAR(32) DEFAULT '',
            token VARCHAR(16) DEFAULT '',
            amount_vnd INTEGER DEFAULT 0,
            crypto_amount VARCHAR(64) DEFAULT '',
            content TEXT DEFAULT '',
            raw_json TEXT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_gmpay_transactions_order_id ON gmpay_transactions(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_gmpay_transactions_trade_id ON gmpay_transactions(trade_id)",
        """
        SELECT setval(
            pg_get_serial_sequence('settings', 'id'),
            GREATEST(COALESCE((SELECT MAX(id) FROM settings), 0), 1)
        )
        """,
    ]
    async with engine.begin() as conn:
        for stmt in statements:
            await conn.execute(text(stmt))
