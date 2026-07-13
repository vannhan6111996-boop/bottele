# Hướng dẫn setup SePay Webhook (A → Z)

## Tổng quan

```
Khách CK → Ngân hàng → SePay → POST https://your-domain.example/sepay/webhook → API → Giao hàng bot Telegram
```

**Production (VPS):** không cần Cloudflare tunnel — dùng `https://your-domain.example/sepay/webhook`.

| Thành phần | Vai trò |
|------------|---------|
| **URL webhook** | Dán trên SePay (URL tunnel + `/sepay/webhook`) |
| **SEPAY_API_KEY** | Chuỗi bạn đặt khi tạo webhook (bước Bảo mật API Key), ghi trong `.env` |
| **BANK_*** | Tạo mã QR (`qr.sepay.vn`) |
| **ORDER_CODE_PREFIX=DH** | Mã đơn `DHxxxxx` trong nội dung CK |

---

## Bước 1 — Docker & API

```powershell
cd path\to\bottele
docker compose up -d --build
```

Kiểm tra:

- http://localhost:3113/health → `"status":"ok"`
- http://localhost:3113/sepay/webhook → `"ok":true`

Nếu lỗi: mở **Docker Desktop**, đợi **Engine running**, chạy lại lệnh trên.

---

## Bước 2 — Tunnel (SePay gọi được máy bạn)

Cài `cloudflared` (một lần):

```powershell
winget install Cloudflare.cloudflared
```

Chạy tunnel (**giữ cửa sổ mở** — tắt là webhook ngắt):

```powershell
cloudflared tunnel --url http://localhost:3113
```

Copy dòng dạng:

`https://something-random.trycloudflare.com`

**Webhook URL đầy đủ cho SePay:**

```
https://something-random.trycloudflare.com/sepay/webhook
```

> Mỗi lần chạy lại `cloudflared` URL có thể đổi → cập nhật lại URL trên SePay.

Hoặc chạy script tự động:

```powershell
.\scripts\setup-sepay-webhook.ps1
```

---

## Bước 3 — File `.env` (máy bạn)

```env
SEPAY_API_KEY=<chuoi-api-key-ban-dat-tren-sepay>
BANK_ACCOUNT=<so-tai-khoan-cua-ban>
BANK_CODE=MBBank
BANK_ACCOUNT_NAME=<TEN CHU TAI KHOAN>
ORDER_CODE_PREFIX=DH
```

- **Không** dán URL webhook vào `SEPAY_API_KEY`.
- Sau khi sửa `.env`: `docker compose up -d api bot`

---

## Bước 4 — Cấu hình trên SePay

1. Đăng nhập [SePay](https://my.sepay.vn) → **Webhooks** → **Tạo webhook**.
2. **Thông tin cơ bản**
   - Sự kiện: **Có tiền vào** (hoặc Cả hai).
   - URL: `https://your-domain.example/sepay/webhook` (production) hoặc tunnel local (dev).
3. **Tài khoản / bộ lọc**
   - Chọn tài khoản ngân hàng đã liên kết (trùng `BANK_ACCOUNT` / MB…).
   - Nếu có **tiền tố mã thanh toán**: `DH`.
4. **Bảo mật**
   - Chọn **API Key**.
   - Nhập **đúng** chuỗi đã lưu trong `.env` → `SEPAY_API_KEY`.
   - Lưu ngay — SePay chỉ hiện 4 ký tự cuối sau khi lưu.
5. **Lưu** webhook.

Tài liệu SePay: [Tích hợp Webhooks](https://docs.sepay.vn/tich-hop-webhooks.html) · [Xác thực](https://developer.sepay.vn/vi/sepay-webhooks/xac-thuc)

---

## Bước 5 — Test end-to-end

1. Bot Telegram → mua hàng → thanh toán QR.
2. Chuyển khoản **đúng số tiền** + nội dung **`DH...`** (mã trên QR).
3. Trong vòng vài giây:
   - Bot xóa QR, gửi “thanh toán thành công”, giao tài khoản.
   - Admin → **SePay** → thấy giao dịch.
4. Nếu không tự giao:

```powershell
docker compose logs api --tail 50
```

| Log / trang SePay | Ý nghĩa |
|------------------|---------|
| `invalid authorization` | API Key SePay ≠ `.env` |
| `no_order_code` | Nội dung CK không có `DH...` |
| `amount_mismatch` | Số tiền ≠ tổng đơn |
| `order_not_found` | Mã đơn sai / đơn đã hủy |
| Không có log POST | Tunnel tắt hoặc URL SePay sai |

---

## Checklist nhanh

- [ ] Docker chạy, `docker compose ps` thấy `api`, `bot` Up
- [ ] http://localhost:3113/sepay/webhook → `ok: true`
- [ ] Production: `https://your-domain.example/sepay/webhook` → `ok: true`, `auth_configured: true`
- [ ] Dev local: `cloudflared` đang chạy (nếu test trên máy)
- [ ] SePay URL = `https://your-domain.example/sepay/webhook` (có `/sepay/webhook`)
- [ ] SePay bảo mật = API Key, trùng `.env`
- [ ] Tiền tố mã `DH` trên SePay (nếu dùng bộ lọc)
- [ ] `docker compose up -d api` sau khi đổi `.env`
