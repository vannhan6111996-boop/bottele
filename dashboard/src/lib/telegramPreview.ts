/** Mirrors backend app/services/product_preview.py + warranty.py + i18n format_price */

const WARRANTY_PRESETS: Record<string, { vi: string; en: string }> = {
  "1d": { vi: "1 ngày", en: "1 day" },
  "3d": { vi: "3 ngày", en: "3 days" },
  "1w": { vi: "1 tuần", en: "1 week" },
  "2w": { vi: "2 tuần", en: "2 weeks" },
  "1m": { vi: "1 tháng", en: "1 month" },
  refund: { vi: "Bảo hành hoàn tiền", en: "Money-back warranty" },
  unused_days: { vi: "Bảo hành theo số ngày chưa sử dụng", en: "Warranty by unused days" },
  custom: { vi: "Tùy chỉnh", en: "Custom" },
  none: { vi: "Không bảo hành", en: "No warranty" },
};

export function formatTelegramPrice(amount: number): string {
  if (amount >= 1_000_000) {
    return `${(amount / 1_000_000).toFixed(1).replace(/\.0$/, "")}tr`;
  }
  if (amount >= 1_000) {
    return `${(amount / 1_000).toFixed(1).replace(/\.0$/, "")}k`;
  }
  return `${amount.toLocaleString("vi-VN")}đ`;
}

export function formatWarrantyLabel(
  warrantyType: string,
  warrantyCustom: string,
  lang: "vi" | "en" = "vi",
): string {
  if (warrantyType === "none") {
    return WARRANTY_PRESETS.none[lang];
  }
  if (warrantyType === "custom" && warrantyCustom.trim()) {
    return warrantyCustom.trim();
  }
  const preset = WARRANTY_PRESETS[warrantyType || "1d"] ?? WARRANTY_PRESETS["1d"];
  return preset[lang];
}

const WARRANTY_SHORT_VI: Record<string, string> = {
  "Không bảo hành": "Không BH",
  "Bảo hành hoàn tiền": "Hoàn tiền",
  "Bảo hành theo số ngày chưa sử dụng": "Theo ngày",
};

const WARRANTY_SHORT_EN: Record<string, string> = {
  "No warranty": "No warranty",
  "Money-back warranty": "Refund",
  "Warranty by unused days": "By days",
};

export function formatWarrantyShort(
  warrantyType: string,
  warrantyCustom: string,
  lang: "vi" | "en" = "vi",
  maxLen = 14,
): string {
  let label = formatWarrantyLabel(warrantyType, warrantyCustom, lang);
  const shortcuts = lang === "en" ? WARRANTY_SHORT_EN : WARRANTY_SHORT_VI;
  label = shortcuts[label] ?? label;
  if (label.length <= maxLen) return label;
  return `${label.slice(0, maxLen - 1).trimEnd()}…`;
}

function isFlashSaleWindowActive(input: PreviewInput, now = Date.now()): boolean {
  const sale = input.sale_price;
  if (sale == null || sale <= 0 || sale >= input.price) return false;
  if (input.sale_starts_at) {
    const start = new Date(input.sale_starts_at).getTime();
    if (!Number.isNaN(start) && now < start) return false;
  }
  if (input.sale_ends_at) {
    const end = new Date(input.sale_ends_at).getTime();
    if (!Number.isNaN(end) && now > end) return false;
  }
  return true;
}

function flashSlotsRemaining(input: PreviewInput): number | null {
  const limit = input.sale_quantity_limit;
  if (limit == null || limit <= 0) return null;
  const sold = Math.max(0, input.sale_quantity_sold ?? 0);
  return Math.max(0, limit - sold);
}

function isFlashSaleActive(input: PreviewInput, now = Date.now()): boolean {
  if (!isFlashSaleWindowActive(input, now)) return false;
  const remaining = flashSlotsRemaining(input);
  if (remaining != null && remaining <= 0) return false;
  return true;
}

function effectiveUnitPrice(input: PreviewInput): number {
  return isFlashSaleActive(input) ? (input.sale_price as number) : input.price;
}

const PRODUCT_DETAIL_VI = (
  priceLine: string,
  slotsLine: string,
  warranty: string,
  stock: number,
  sold: number,
  description: string,
) =>
  `${priceLine}\n` +
  slotsLine +
  `🛡️ <b>Bảo hành:</b> ${warranty}\n` +
  `📦 <b>Còn hàng:</b> <b>${stock}</b>\n` +
  `📊 <b>Đã bán:</b> ${sold}\n\n` +
  `❞ <b>Mô tả</b>\n` +
  `<blockquote>${description}</blockquote>`;

const USAGE_GUIDE_VI = (guide: string) =>
  `\n\n📖 <b>Hướng dẫn sử dụng</b>\n<blockquote>${guide}</blockquote>`;

export type PreviewInput = {
  name: string;
  description: string;
  price: number;
  warranty_type: string;
  warranty_custom: string;
  usage_guide?: string;
  stock: number;
  sold: number;
  requires_admin_contact?: boolean;
  sale_price?: number | null;
  sale_starts_at?: string | null;
  sale_ends_at?: string | null;
  sale_quantity_limit?: number | null;
  sale_quantity_sold?: number;
  usdt_rate?: number;
  usdt_discount_percent?: number;
  usdt_display_enabled?: boolean;
  preview_lang?: "vi" | "en";
};

function vndToUsdt(vnd: number, rate: number, discountPercent: number): number {
  if (rate <= 0) return 0;
  const discounted = Math.floor(vnd * Math.max(0, 100 - discountPercent) / 100);
  return Math.round((discounted / rate) * 100) / 100;
}

function formatUsdt(amount: number, lang: "vi" | "en"): string {
  const text = amount.toFixed(2);
  return lang === "en" ? `$${text}` : `${text} USDT`;
}

const ADMIN_NOTICE_VI =
  "\n\n📩 <b>Liên hệ admin</b>\n" +
  "Sản phẩm này cần đặt hàng qua admin. Nhấn nút bên dưới để nhắn tin.";

export type PreviewOutput = {
  detail_html: string;
  quantity_prompt: string;
  list_label: string;
};

export function buildTelegramPreview(input: PreviewInput): PreviewOutput {
  const lang = input.preview_lang ?? "vi";
  const name = input.name.trim() || (lang === "en" ? "Product" : "Tên sản phẩm");
  const listPrice = Math.max(0, input.price || 0);
  const effective = effectiveUnitPrice({ ...input, price: listPrice });
  const flash = isFlashSaleActive({ ...input, price: listPrice });
  const stock = Math.max(0, input.stock);
  const sold = Math.max(0, input.sold);
  const warranty = formatWarrantyLabel(input.warranty_type, input.warranty_custom, lang);
  const desc = input.description.trim() || "-";
  const usdtOn = input.usdt_display_enabled !== false && (input.usdt_rate ?? 0) > 0;
  const rate = input.usdt_rate ?? 25_500;
  const discount = input.usdt_discount_percent ?? 10;

  let priceLine: string;
  if (usdtOn) {
    const usdt = formatUsdt(vndToUsdt(effective, rate, discount), lang);
    if (lang === "en") {
      priceLine = flash
        ? `💵 <b>Price:</b> <s>${formatUsdt(vndToUsdt(listPrice, rate, discount), lang)}</s> <b>${usdt}</b> ⚡`
        : `💵 <b>Price:</b> ${usdt}`;
    } else {
      const vndTxt = formatTelegramPrice(effective);
      priceLine = flash
        ? `💵 <b>Giá:</b> <s>${formatTelegramPrice(listPrice)}</s> <b>${vndTxt}</b> / <b>${usdt}</b> ⚡`
        : `💵 <b>Giá:</b> ${vndTxt} / ${usdt}`;
      priceLine += `\n💡 Mua qua <b>USDT</b> tiết kiệm thêm <b>${discount}%</b>`;
    }
  } else {
    priceLine = flash
      ? `💵 <b>${lang === "en" ? "Price" : "Giá"}:</b> <s>${formatTelegramPrice(listPrice)}</s> <b>${formatTelegramPrice(effective)}</b> ⚡`
      : `💵 <b>${lang === "en" ? "Price" : "Giá"}:</b> ${formatTelegramPrice(effective)}`;
  }

  const slotsRemaining = flashSlotsRemaining(input);
  const slotsLine =
    isFlashSaleWindowActive(input) && slotsRemaining != null
      ? `🎯 <b>Lượt flash sale:</b> còn <b>${slotsRemaining}</b>/${input.sale_quantity_limit}\n`
      : "";

  const guide = (input.usage_guide || "").trim();
  const body = PRODUCT_DETAIL_VI(priceLine, slotsLine, warranty, stock, sold, desc) + (guide ? USAGE_GUIDE_VI(guide) : "");
  const detail_html =
    `<b>${name}</b>\n\n${body}` + (input.requires_admin_contact ? ADMIN_NOTICE_VI : "");

  const priceTxt =
    usdtOn && lang === "en"
      ? (flash ? `⚡` : "") + formatUsdt(vndToUsdt(effective, rate, discount), lang)
      : (flash ? `⚡` : "") + formatTelegramPrice(effective);
  const fitLabel = (productName: string, meta: string) => {
    const full = `${productName} · ${meta}`;
    if (full.length <= 64) return full;
    for (let max = productName.length; max >= 10; max -= 1) {
      const short = max < productName.length ? `${productName.slice(0, max - 1).trimEnd()}…` : productName.slice(0, max);
      const candidate = `${short} · ${meta}`;
      if (candidate.length <= 64) return candidate;
    }
    return meta.slice(0, 64);
  };
  const meta = input.requires_admin_contact
    ? `💵 ${priceTxt} · 📩 admin`
    : stock === 0
      ? `💵 ${priceTxt} · ❌ hết`
      : `💵 ${priceTxt} · 📦 ${stock}`;
  const list_label = fitLabel(name, meta);

  const maxQty = stock > 0 ? Math.max(1, stock) : 1;
  const quantity_prompt =
    input.requires_admin_contact || stock <= 0
      ? ""
      : `\n\n✏️ Chọn số lượng (1–${maxQty}) hoặc nhập số.`;

  return { detail_html, quantity_prompt, list_label };
}

export function previewEffectivePrice(input: PreviewInput): number {
  return effectiveUnitPrice(input);
}
