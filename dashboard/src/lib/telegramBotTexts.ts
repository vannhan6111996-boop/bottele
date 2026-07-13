import { formatTelegramPrice } from "@/lib/telegramPreview";

export const WELCOME_TAGLINE_VI = "Giao hàng tự động · Thanh toán QR";
export const WELCOME_TAGLINE_EN = "Auto delivery · QR payment";

export const WELCOME_GUIDE_VI =
  "📌 <b>Hướng dẫn mua hàng</b>\n" +
  "1. Chọn <b>🛒 Mua hàng</b> bên dưới\n" +
  "2. Chọn sản phẩm và số lượng\n" +
  "3. Quét mã QR để thanh toán\n" +
  "4. Nhận hàng ngay sau khi thanh toán\n\n" +
  "📌 Chọn mục để tiếp tục:";

export const WELCOME_GUIDE_EN =
  "📌 <b>How to buy</b>\n" +
  "1. Tap <b>🛒 Shop</b> below\n" +
  "2. Pick a product and quantity\n" +
  "3. Scan the QR code to pay\n" +
  "4. Receive your order automatically\n\n" +
  "📌 Choose an option to continue:";

export function shopCatalogHtml(
  shop: string,
  total: number,
  page = 1,
  pages = 1,
  lang: "vi" | "en" = "vi",
): string {
  if (lang === "en") {
    return `🛍️ <b>${shop}</b>\n📦 Select a product · ${total} items · Page ${page}/${pages}`;
  }
  return `🛍️ <b>${shop}</b>\n📦 Chọn sản phẩm · ${total} mục · Trang ${page}/${pages}`;
}

export function orderConfirmHtml(
  product: string,
  qty: number,
  listUnitPrice: number,
  effectiveUnitPrice = listUnitPrice,
  couponDiscount = 0,
  couponCode = "",
): string {
  const subtotal = listUnitPrice * qty;
  const flashDiscount = Math.max(0, subtotal - effectiveUnitPrice * qty);
  const total = Math.max(0, subtotal - flashDiscount - couponDiscount);
  const flashLine =
    flashDiscount > 0 ? `⚡ <b>Flash sale:</b> -${formatTelegramPrice(flashDiscount)}\n` : "";
  const couponLine =
    couponDiscount > 0 && couponCode
      ? `🎟️ <b>Giảm giá:</b> -${formatTelegramPrice(couponDiscount)} (<code>${couponCode}</code>)\n`
      : "";
  return (
    "📋 <b>Xác nhận đơn hàng</b>\n\n" +
    `📦 <b>Sản phẩm:</b> ${product}\n` +
    `✏️ <b>Số lượng:</b> ${qty}\n` +
    `💵 <b>Tạm tính:</b> ${formatTelegramPrice(subtotal)}\n` +
    flashLine +
    couponLine +
    `💳 <b>Tổng thanh toán:</b> <b>${formatTelegramPrice(total)}</b>\n\n` +
    "Nhấn <b>💳 Thanh toán QR</b> để tiếp tục."
  );
}

export function paymentInfoHtml(code: string, amount: number, minutes = 15): string {
  return (
    "💳 <b>Thanh toán</b>\n\n" +
    `🧾 <b>Mã đơn:</b> <code>${code}</code>\n` +
    `💵 <b>Số tiền:</b> <b>${formatTelegramPrice(amount)}</b>\n` +
    `📝 <b>Nội dung CK:</b> <code>${code}</code>\n` +
    `⏰ <b>Hết hạn sau:</b> ${minutes} phút\n\n` +
    "Quét mã QR bên dưới để hoàn tất."
  );
}
