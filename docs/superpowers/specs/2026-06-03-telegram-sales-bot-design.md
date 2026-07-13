# Telegram Sales Bot + Admin Dashboard — Design Spec

**Date:** 2026-06-03  
**Status:** Approved

## Overview

Bot Telegram bán tài khoản số tự động giao hàng, thanh toán QR SePay theo từng đơn (không có Ví), kèm dashboard admin quản trị đầy đủ, chạy trên Docker Compose.

## Technology Stack

| Layer | Technology |
|-------|------------|
| Bot | aiogram 3.x (async, FSM, i18n vi/en), long-polling |
| API | FastAPI + SQLAlchemy 2.0 async + Alembic |
| Dashboard | React + Vite + Ant Design + Recharts |
| Database | PostgreSQL 16 |
| Cache/FSM/Locks | Redis 7 |
| Deployment | Docker Compose |

## Architecture

```
Telegram <--long polling--> bot (aiogram)
SePay --> webhook --> api:3113/sepay/webhook
Admin browser --> admin:2112 --> proxy /api --> api:3113
bot + api --> PostgreSQL, Redis
```

## Port Mapping

- **2112** — Trang quản trị duy nhất (React + Nginx, proxy `/api` → backend)
- **3113** — API nội bộ + SePay webhook (Cloudflare tunnel trỏ vào đây)
- postgres, redis — internal only

## Data Model

### users
- telegram_id (unique), username, language (vi/en), is_blocked, total_spent, created_at, last_seen

### products
- name, description, price (VND), is_active, sort_order
- Stock/sold counts derived from inventory_items

### inventory_items
- product_id, payload (account credentials text), status (available/reserved/sold), order_id, sold_at
- Stock = count of available items

### orders
- code (unique, <=19 chars, no diacritics), user_id, product_id, quantity, total_amount
- status: pending | paid | delivered | expired | canceled
- qr_content, expires_at (~10 min), paid_at, delivered_at

### sepay_transactions
- sepay_id (unique dedup key), order_id, gateway, amount, content, raw_json

### broadcasts
- message, target, status, sent_count, created_at

### admins
- username, password_hash, role

### settings
- key-value store for welcome text, support info, languages, SePay/bank config

## Bot Flow

1. `/start` → register user → quick guide + inline menu (no Wallet)
2. Shop → paginated product list (name | price | stock) + refresh button
3. Product detail → enter quantity (1..stock) → order confirmation → Pay via QR
4. Create order + reserve N inventory items (Redis lock) → generate VietQR → send QR image
5. SePay webhook → match content+amount → mark paid → deliver accounts → mark delivered
6. Background job releases reserved items on expired orders
7. Profile, Purchase history, Support, Language (vi/en)

## SePay Integration

- QR: `https://qr.sepay.vn/img?acc={account}&bank={bank}&amount={amount}&des={order_code}`
- Webhook `POST /sepay/webhook`:
  - Auth: `Authorization: Apikey {SEPAY_API_KEY}`
  - Dedup by `sepay_id`
  - Match `content` → order code, `transferAmount` → order total
  - Response: `{"success": true}` within 30s

## Dashboard Pages

Trang quản trị tại cổng 2112 (gộp dashboard + admin, không tách riêng):

- Overview (revenue, orders, top products, charts)
- Products (CRUD, hide/show, sort)
- Inventory (bulk upload, view stock/sold)
- Orders (filter, detail, redeliver, refund)
- Customers (block/unblock, history)
- Broadcast (compose, send, track)
- Settings (menu text, support, languages, SePay/bank)

## Security

- All secrets in `.env` (never committed)
- JWT for admin API
- Webhook API key validation
- Idempotent delivery (no double-send on webhook retry)
- Recommend rotating exposed bot token via @BotFather

## Defaults

- Languages: vi + en
- One inventory line = one account
- Order expiry: 10 minutes
- Single admin role
