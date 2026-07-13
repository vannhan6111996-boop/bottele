from __future__ import annotations

MESSAGES: dict[str, dict[str, str]] = {
    "welcome_shop_tagline": {
        "vi": "Giao hàng tự động · Thanh toán QR",
        "en": "Auto delivery · QR payment",
    },
    "welcome_guide": {
        "vi": (
            "📌 <b>Hướng dẫn mua hàng</b>\n"
            "1. Chọn <b>🛒 Mua hàng</b> bên dưới\n"
            "2. Chọn sản phẩm và số lượng\n"
            "3. Quét mã QR để thanh toán\n"
            "4. Nhận hàng ngay sau khi thanh toán\n\n"
            "📌 Chọn mục để tiếp tục:"
        ),
        "en": (
            "📌 <b>How to buy</b>\n"
            "1. Tap <b>🛒 Shop</b> below\n"
            "2. Pick a product and quantity\n"
            "3. Scan the QR code to pay\n"
            "4. Receive your order automatically\n\n"
            "📌 Choose an option to continue:"
        ),
    },
    "start_welcome": {
        "vi": "👋 Chào mừng bạn đến với <b>{shop}</b>",
        "en": "👋 Welcome to <b>{shop}</b>",
    },
    "start_profile": {
        "vi": (
            "🆔 <b>ID Telegram:</b> <code>{telegram_id}</code>\n"
            "👤 <b>Username:</b> @{username}\n"
            "🌐 <b>Ngôn ngữ:</b> {language}\n"
            "💵 <b>Tổng chi tiêu:</b> <b>{total_spent}</b>"
        ),
        "en": (
            "🆔 <b>Telegram ID:</b> <code>{telegram_id}</code>\n"
            "👤 <b>Username:</b> @{username}\n"
            "🌐 <b>Language:</b> {language}\n"
            "💵 <b>Total spent:</b> <b>{total_spent}</b>"
        ),
    },
    "start_coupon_promo": {
        "vi": "🎟️ Đang có mã <code>{code}</code> giảm <b>{discount}</b> — còn <b>{remaining}</b> lượt",
        "en": "🎟️ Code <code>{code}</code> — <b>{discount}</b> off — <b>{remaining}</b> uses left",
    },
    "start_menu_hint": {
        "vi": "📌 Chọn mục bên dưới để tiếp tục",
        "en": "📌 Choose an option below",
    },
    "shop_catalog": {
        "vi": "🛍️ <b>{shop}</b>\n📦 Chọn sản phẩm · {total} mục · Trang {page}/{pages}",
        "en": "🛍️ <b>{shop}</b>\n📦 Select a product · {total} items · Page {page}/{pages}",
    },
    "shop_catalog_all": {
        "vi": "🛍️ <b>{shop}</b>\n📦 Chọn sản phẩm · {total} mục",
        "en": "🛍️ <b>{shop}</b>\n📦 Select a product · {total} items",
    },
    "shop_catalog_usdt_note": {
        "vi": "💡 Thanh toán <b>USDT</b> giảm thêm <b>{discount}%</b> — xem giá trong từng sản phẩm",
        "en": "💡 Pay with <b>USDT</b> — save <b>{discount}%</b>",
    },
    "usdt_promo_note": {
        "vi": "💡 Mua qua <b>USDT</b> tiết kiệm thêm <b>{discount}%</b>",
        "en": "",
    },
    "first_choose_language": {
        "vi": "🌐 <b>Chào bạn!</b>\n\nChọn ngôn ngữ / Choose language:",
        "en": "🌐 <b>Welcome!</b>\n\nChoose your language:",
    },
    "menu_shop": {"vi": "🛒 Mua hàng", "en": "🛒 Shop"},
    "menu_profile": {"vi": "👤 Hồ sơ", "en": "👤 Profile"},
    "menu_history": {"vi": "🧿 Lịch sử mua", "en": "🧿 Orders"},
    "menu_support": {"vi": "💬 Hỗ trợ", "en": "💬 Support"},
    "menu_language": {"vi": "🌐 Ngôn ngữ", "en": "🌐 Language"},
    "quick_keyboard_hint": {
        "vi": "Dùng các nút bên dưới để thao tác nhanh.",
        "en": "Use the buttons below for quick actions.",
    },
    "page_prev": {"vi": "◀️ Trước", "en": "◀️ Prev"},
    "page_next": {"vi": "Tiếp ▶️", "en": "Next ▶️"},
    "product_list_in_stock": {
        "vi": "{name} · 💵 {price} · 📦 {stock}",
        "en": "{name} · 💵 {price} · 📦 {stock}",
    },
    "product_list_out": {
        "vi": "{name} · 💵 {price} · ❌ hết",
        "en": "{name} · 💵 {price} · ❌ out",
    },
    "product_list_admin": {
        "vi": "{name} · 💵 {price} · 📩 admin",
        "en": "{name} · 💵 {price} · 📩 admin",
    },
    "cmd_stop_done": {
        "vi": "Đã ẩn menu nhanh. Gõ /start để mở lại.",
        "en": "Quick menu hidden. Send /start to show it again.",
    },
    "back_products": {"vi": "← Danh sách SP", "en": "← Product list"},
    "refresh_products": {"vi": "🔄 Làm mới", "en": "🔄 Refresh"},
    "no_products": {"vi": "📭 Hiện chưa có sản phẩm nào.", "en": "📭 No products available."},
    "out_of_stock": {"vi": "❌ Hết hàng", "en": "❌ Out of stock"},
    "product_detail_price": {
        "vi": "💵 <b>Giá:</b> {price}",
        "en": "💵 <b>Price:</b> {price}",
    },
    "product_detail_price_flash": {
        "vi": "💵 <b>Giá:</b> <s>{list_price}</s> <b>{sale_price}</b> ⚡",
        "en": "💵 <b>Price:</b> <s>{list_price}</s> <b>{sale_price}</b> ⚡",
    },
    "product_detail_price_dual": {
        "vi": "💵 <b>Chuyển khoản:</b> {vnd}\n⚡ <b>USDT:</b> {usdt}",
        "en": "💵 <b>Price:</b> {vnd} / {usdt}",
    },
    "product_detail_price_usdt": {
        "vi": "💵 <b>Giá:</b> {price}",
        "en": "💵 <b>Price:</b> {price}",
    },
    "product_detail_price_flash_dual": {
        "vi": "💵 <b>Giá:</b> <s>{list_vnd}</s> <b>{sale_vnd}</b> / <s>{list_usdt}</s> <b>{sale_usdt}</b> ⚡",
        "en": "💵 <b>Price:</b> <s>{list_vnd}</s> <b>{sale_vnd}</b> / <s>{list_usdt}</s> <b>{sale_usdt}</b> ⚡",
    },
    "product_detail_price_flash_usdt": {
        "vi": "💵 <b>Giá:</b> <s>{list_price}</s> <b>{sale_price}</b> ⚡",
        "en": "💵 <b>Price:</b> <s>{list_price}</s> <b>{sale_price}</b> ⚡",
    },
    "product_flash_slots": {
        "vi": "🎯 <b>Lượt flash sale:</b> còn <b>{remaining}</b>/{limit}",
        "en": "🎯 <b>Flash sale slots:</b> <b>{remaining}</b>/{limit} left",
    },
    "order_flash_partial": {
        "vi": (
            "⚠️ <b>Chỉ còn {flash_qty} lượt sale</b> — "
            "<b>{flash_qty}</b> acc giá flash + <b>{regular_qty}</b> acc giá gốc "
            "(tổng {qty} acc).\n"
        ),
        "en": (
            "⚠️ <b>Only {flash_qty} sale slots left</b> — "
            "<b>{flash_qty}</b> at sale price + <b>{regular_qty}</b> at list price "
            "({qty} total).\n"
        ),
    },
    "order_flash_exhausted": {
        "vi": "⚠️ <b>Đã hết lượt flash sale</b> — {qty} acc tính giá gốc.\n",
        "en": "⚠️ <b>Flash sale slots sold out</b> — {qty} at list price.\n",
    },
    "product_detail": {
        "vi": (
            "{price_line}\n"
            "{slots_line}"
            "🛡️ <b>Bảo hành:</b> {warranty}\n"
            "📦 <b>Còn hàng:</b> <b>{stock}</b>\n"
            "📊 <b>Đã bán:</b> {sold}\n\n"
            "❞ <b>Mô tả</b>\n"
            "<blockquote>{description}</blockquote>"
        ),
        "en": (
            "{price_line}\n"
            "{slots_line}"
            "🛡️ <b>Warranty:</b> {warranty}\n"
            "📦 <b>In stock:</b> <b>{stock}</b>\n"
            "📊 <b>Sold:</b> {sold}\n\n"
            "❞ <b>Description</b>\n"
            "<blockquote>{description}</blockquote>"
        ),
    },
    "choose_quantity": {
        "vi": "\n\n✏️ Chọn số lượng (1–{max}) hoặc nhập số.",
        "en": "\n\n✏️ Choose quantity (1–{max}) or type a number.",
    },
    "product_admin_notice": {
        "vi": (
            "\n\n📩 <b>Liên hệ admin</b>\n"
            "Sản phẩm này cần đặt hàng qua admin. Nhấn nút bên dưới để nhắn tin."
        ),
        "en": (
            "\n\n📩 <b>Contact admin</b>\n"
            "This product requires admin assistance. Tap the button below to message."
        ),
    },
    "contact_admin_btn": {"vi": "💬 Nhắn admin", "en": "💬 Message admin"},
    "product_admin_no_username": {
        "vi": "Chưa cấu hình @admin trong Cấu hình. Vào menu Hỗ trợ để xem thông tin liên hệ.",
        "en": "Admin @username not configured. Open Support menu for contact info.",
    },
    "enter_quantity": {
        "vi": "✏️ Nhập số lượng muốn mua (1–{max}):",
        "en": "✏️ Enter quantity (1–{max}):",
    },
    "invalid_quantity": {
        "vi": "❌ Số lượng không hợp lệ. Vui lòng nhập số từ 1 đến {max}.",
        "en": "❌ Invalid quantity. Please enter a number from 1 to {max}.",
    },
    "order_confirm": {
        "vi": (
            "📋 <b>Xác nhận đơn hàng</b>\n\n"
            "📦 <b>Sản phẩm:</b> {product}\n"
            "✏️ <b>Số lượng:</b> {qty}\n"
            "💵 <b>Tạm tính:</b> {subtotal}\n"
            "{discount_line}"
            "💳 <b>Tổng thanh toán:</b> <b>{total}</b>\n\n"
            "Nhấn <b>💳 Thanh toán QR</b> để tiếp tục."
        ),
        "en": (
            "📋 <b>Order confirmation</b>\n\n"
            "📦 <b>Product:</b> {product}\n"
            "✏️ <b>Quantity:</b> {qty}\n"
            "💵 <b>Subtotal:</b> {subtotal}\n"
            "{discount_line}"
            "💳 <b>Total:</b> <b>{total}</b>\n\n"
            "Tap <b>💳 Pay via QR</b> to continue."
        ),
    },
    "order_discount_line": {
        "vi": "🎟️ <b>Giảm giá:</b> -{discount} (<code>{coupon_code}</code>)\n",
        "en": "🎟️ <b>Discount:</b> -{discount} (<code>{coupon_code}</code>)\n",
    },
    "order_flash_line": {
        "vi": "⚡ <b>Flash sale:</b> -{discount}\n",
        "en": "⚡ <b>Flash sale:</b> -{discount}\n",
    },
    "coupon_btn": {"vi": "🎟️ Nhập mã giảm giá", "en": "🎟️ Enter coupon"},
    "coupon_clear_btn": {"vi": "✖️ Bỏ mã giảm giá", "en": "✖️ Remove coupon"},
    "coupon_ask": {
        "vi": "🎟️ Nhập mã giảm giá (hoặc gõ /cancel để quay lại):",
        "en": "🎟️ Enter your coupon code (or /cancel to go back):",
    },
    "coupon_applied": {
        "vi": "✅ <b>Đã áp dụng mã giảm giá</b>\n🎟️ Mã <code>{code}</code> — giảm <b>{discount}</b>",
        "en": "✅ <b>Coupon applied</b>\n🎟️ Code <code>{code}</code> — saved <b>{discount}</b>",
    },
    "coupon_invalid": {"vi": "❌ Mã giảm giá không hợp lệ.", "en": "❌ Invalid coupon code."},
    "coupon_expired": {"vi": "❌ Mã giảm giá đã hết hạn.", "en": "❌ Coupon has expired."},
    "coupon_not_started": {"vi": "❌ Mã giảm giá chưa có hiệu lực.", "en": "❌ Coupon is not active yet."},
    "coupon_product": {"vi": "❌ Mã không áp dụng cho sản phẩm này.", "en": "❌ Coupon does not apply to this product."},
    "coupon_min_amount": {
        "vi": "❌ Đơn tối thiểu {min} để dùng mã này.",
        "en": "❌ Minimum order {min} required for this coupon.",
    },
    "coupon_limit": {"vi": "❌ Mã đã hết lượt sử dụng.", "en": "❌ Coupon usage limit reached."},
    "coupon_user_limit": {"vi": "❌ Bạn đã dùng hết lượt với mã này.", "en": "❌ You have used this coupon too many times."},
    "coupon_no_effect": {"vi": "❌ Mã không giảm được giá trị đơn này.", "en": "❌ Coupon does not reduce this order."},
    "pay_qr": {"vi": "💳 Thanh toán QR", "en": "💳 Pay via QR"},
    "payment_info": {
        "vi": (
            "💳 <b>Thanh toán</b>\n\n"
            "🧾 <b>Mã đơn:</b> <code>{code}</code>\n"
            "💵 <b>Số tiền:</b> <b>{amount}</b>\n"
            "📝 <b>Nội dung CK:</b> <code>{code}</code>\n"
            "⏰ <b>Hết hạn sau:</b> {minutes} phút\n\n"
            "Quét mã QR bên dưới để hoàn tất."
        ),
        "en": (
            "💳 <b>Payment</b>\n\n"
            "🧾 <b>Order:</b> <code>{code}</code>\n"
            "💵 <b>Amount:</b> <b>{amount}</b>\n"
            "📝 <b>Transfer ref:</b> <code>{code}</code>\n"
            "⏰ <b>Expires in:</b> {minutes} min\n\n"
            "Scan the QR code below to complete payment."
        ),
    },
    "payment_success": {
        "vi": (
            "✅ <b>Thanh toán thành công</b>\n\n"
            "🧾 <b>Đơn:</b> <code>{code}</code> — hệ thống đang giao hàng tự động."
        ),
        "en": (
            "✅ <b>Payment successful</b>\n\n"
            "🧾 <b>Order:</b> <code>{code}</code> — auto delivery in progress."
        ),
    },
    "delivery": {
        "vi": (
            "🎁 <b>Đã giao hàng</b>\n\n"
            "🧾 <b>Đơn:</b> <code>{code}</code>\n"
            "📦 <b>Sản phẩm:</b> {product} × {qty}\n\n"
            "{accounts}"
        ),
        "en": (
            "🎁 <b>Delivered</b>\n\n"
            "🧾 <b>Order:</b> <code>{code}</code>\n"
            "📦 <b>Product:</b> {product} × {qty}\n\n"
            "{accounts}"
        ),
    },
    "delivery_usage_guide": {
        "vi": "\n\n📖 <b>Hướng dẫn sử dụng</b>\n{guide}",
        "en": "\n\n📖 <b>Usage guide</b>\n{guide}",
    },
    "delivery_json_attached": {
        "vi": "📎 <b>File JSON</b> đính kèm tin bên dưới ({qty} tài khoản)",
        "en": "📎 <b>JSON file</b> attached below ({qty} accounts)",
    },
    "delivery_json_caption": {
        "vi": "Đơn {code} · {qty} tài khoản",
        "en": "Order {code} · {qty} accounts",
    },
    "stock_restock": {
        "vi": (
            "📦 <b>Có hàng mới</b>\n\n"
            "🏷️ <b>Sản phẩm:</b> {product}\n"
            "💵 <b>Giá:</b> {price}\n"
            "➕ <b>Vừa nhập:</b> +{added}\n"
            "📦 <b>Còn lại:</b> <b>{stock}</b> tài khoản"
        ),
        "en": (
            "📦 <b>Back in stock</b>\n\n"
            "🏷️ <b>Product:</b> {product}\n"
            "💵 <b>Price:</b> {price}\n"
            "➕ <b>Added:</b> +{added}\n"
            "📦 <b>Available:</b> <b>{stock}</b> accounts"
        ),
    },
    "flash_sale_notify": {
        "vi": (
            "⚡ <b>FLASH SALE</b>\n\n"
            "🏷️ <b>Sản phẩm:</b> {product}\n"
            "💵 <b>Giá gốc:</b> <s>{list_price}</s>\n"
            "🔥 <b>Giá sale:</b> <b>{sale_price}</b>{slots_line}{schedule}\n\n"
            "⏳ Số lượng có hạn — bấm <b>Mua ngay</b> bên dưới."
        ),
        "en": (
            "⚡ <b>FLASH SALE</b>\n\n"
            "🏷️ <b>Product:</b> {product}\n"
            "💵 <b>Was:</b> <s>{list_price}</s>\n"
            "🔥 <b>Now:</b> <b>{sale_price}</b>{slots_line}{schedule}\n\n"
            "⏳ Limited stock — tap <b>Buy now</b> below."
        ),
    },
    "flash_sale_schedule": {
        "vi": "\n{schedule}",
        "en": "\n{schedule}",
    },
    "flash_sale_starts": {
        "vi": "⏰ Bắt đầu: {dt}",
        "en": "⏰ Starts: {dt}",
    },
    "flash_sale_ends": {
        "vi": "⏰ Kết thúc: {dt}",
        "en": "⏰ Ends: {dt}",
    },
    "buy_now": {"vi": "🛒 Mua ngay", "en": "🛒 Buy now"},
    "product_usage_guide": {
        "vi": "\n\n📖 <b>Hướng dẫn sử dụng</b>\n<blockquote>{guide}</blockquote>",
        "en": "\n\n📖 <b>Usage guide</b>\n<blockquote>{guide}</blockquote>",
    },
    "profile": {
        "vi": (
            "👤 <b>Hồ sơ</b>\n\n"
            "🆔 <b>ID Telegram:</b> <code>{telegram_id}</code>\n"
            "👤 <b>Username:</b> @{username}\n"
            "🌐 <b>Ngôn ngữ:</b> {language}\n"
            "💵 <b>Tổng chi tiêu:</b> <b>{total_spent}</b>\n"
            "📅 <b>Tham gia:</b> {joined}"
        ),
        "en": (
            "👤 <b>Profile</b>\n\n"
            "🆔 <b>Telegram ID:</b> <code>{telegram_id}</code>\n"
            "👤 <b>Username:</b> @{username}\n"
            "🌐 <b>Language:</b> {language}\n"
            "💵 <b>Total spent:</b> <b>{total_spent}</b>\n"
            "📅 <b>Joined:</b> {joined}"
        ),
    },
    "history_empty": {"vi": "📭 Bạn chưa có đơn hàng nào.", "en": "📭 You have no orders yet."},
    "history_title": {"vi": "🧿 <b>Đơn hàng của bạn</b>", "en": "🧿 <b>Your orders</b>"},
    "history_item": {
        "vi": (
            "<b>{code}</b> · {status}\n"
            "{product} × {qty} · {amount}\n"
            "🕐 Đặt: {date}{time_block}{details_block}"
        ),
        "en": (
            "<b>{code}</b> · {status}\n"
            "{product} × {qty} · {amount}\n"
            "🕐 Ordered: {date}{time_block}{details_block}"
        ),
    },
    "history_time_paid": {
        "vi": "\n💳 Thanh toán: {when}",
        "en": "\n💳 Paid: {when}",
    },
    "history_time_delivered": {
        "vi": "\n📦 Giao hàng: {when}",
        "en": "\n📦 Delivered: {when}",
    },
    "history_details": {
        "vi": "\n🎁 <b>Chi tiết giao hàng</b>\n{details}",
        "en": "\n🎁 <b>Delivery details</b>\n{details}",
    },
    "support": {
        "vi": "💬 <b>Hỗ trợ</b>\n\n{content}",
        "en": "💬 <b>Support</b>\n\n{content}",
    },
    "choose_language": {"vi": "🌐 Chọn ngôn ngữ:", "en": "🌐 Choose language:"},
    "language_changed": {"vi": "✅ Đã đổi ngôn ngữ sang Tiếng Việt.", "en": "✅ Language changed to English."},
    "blocked": {"vi": "⛔ Tài khoản của bạn đã bị chặn.", "en": "⛔ Your account has been blocked."},
    "back_menu": {"vi": "⬅️ Menu chính", "en": "⬅️ Main menu"},
    "cancel": {"vi": "❌ Hủy", "en": "❌ Cancel"},
    "order_expired": {
        "vi": "⏰ Đơn hàng <code>{code}</code> đã hết hạn. Vui lòng đặt lại.",
        "en": "⏰ Order <code>{code}</code> has expired. Please order again.",
    },
    "order_canceled": {
        "vi": "❌ Đơn hàng <code>{code}</code> đã được hủy.",
        "en": "❌ Order <code>{code}</code> has been canceled.",
    },
    "order_canceled_by_user": {
        "vi": "✅ Đã hủy đơn <code>{code}</code>.",
        "en": "✅ Order <code>{code}</code> canceled.",
    },
    "cancel_order_btn": {"vi": "❌ Hủy đơn này", "en": "❌ Cancel order"},
    "insufficient_stock": {
        "vi": "❌ Không đủ hàng trong kho. Vui lòng chọn sản phẩm khác.",
        "en": "❌ Insufficient stock. Please choose another product.",
    },
    "status_pending": {"vi": "Chờ thanh toán", "en": "Pending"},
    "status_paid": {"vi": "Đã thanh toán", "en": "Paid"},
    "status_delivered": {"vi": "Đã giao", "en": "Delivered"},
    "status_expired": {"vi": "Hết hạn", "en": "Expired"},
    "status_canceled": {"vi": "Đã hủy", "en": "Canceled"},
    "flood_temp_ban": {
        "vi": "⚠️ Bạn thao tác quá nhanh. Tạm khóa <b>{seconds}</b> giây.",
        "en": "⚠️ Too many requests. Temporarily blocked for <b>{seconds}</b> seconds.",
    },
    "flood_perm_ban": {
        "vi": "⛔ Bạn đã bị chặn vĩnh viễn do spam quá nhiều lần.",
        "en": "⛔ You have been permanently blocked due to repeated spam.",
    },
}


DEFAULT_LANG = "vi"


def normalize_lang(lang: str | None) -> str:
    return DEFAULT_LANG


def t(key: str, lang: str = DEFAULT_LANG, **kwargs: str | int) -> str:
    from app.services.bot_texts import get_overrides_context, resolve_text

    lang = normalize_lang(lang)
    overrides = get_overrides_context()
    if overrides is not None:
        return resolve_text(key, lang, overrides, **kwargs)
    entry = MESSAGES.get(key, {})
    text = entry.get(lang) or entry.get(DEFAULT_LANG) or key
    if kwargs:
        return text.format(**kwargs)
    return text


def _compact_price_unit(amount: int, divisor: int, suffix: str) -> str:
    text = f"{amount / divisor:.1f}".rstrip("0").rstrip(".")
    return f"{text}{suffix}"


def format_price(amount: int) -> str:
    if amount >= 1_000_000:
        return _compact_price_unit(amount, 1_000_000, "tr")
    if amount >= 1_000:
        return _compact_price_unit(amount, 1_000, "k")
    return f"{amount:,}đ"
