import {
  WELCOME_GUIDE_EN,
  WELCOME_GUIDE_VI,
  WELCOME_TAGLINE_EN,
  WELCOME_TAGLINE_VI,
} from "@/lib/telegramBotTexts";

export type SimulatorProfile = {
  telegram_id: number;
  username: string;
  first_name: string;
  language: string;
  total_spent: number;
  joined: string;
};

export type SimulatorOrder = {
  code: string;
  telegram_id: number | null;
  product_name: string;
  quantity: number;
  total_amount: number;
  status: string;
  status_label: string;
  date: string;
  delivery_details: string;
  product_description: string;
};

export type SimulatorContext = {
  support_content: string;
  welcome_extra: string;
  admin_telegram: string;
  shop_display_name: string;
  order_expire_minutes: number;
  profile: SimulatorProfile;
  preview_orders: SimulatorOrder[];
  products: import("@/components/InteractiveTelegramPhone").CatalogProduct[];
};

export function buildWelcomeHtml(
  extra: string,
  lang: "vi" | "en",
  shopName = "",
): string {
  const parts: string[] = [];
  if (extra.trim()) parts.push(extra.trim());

  const shop = shopName.trim();
  if (shop) {
    const tagline = lang === "en" ? WELCOME_TAGLINE_EN : WELCOME_TAGLINE_VI;
    parts.push(`<b>${shop}</b>\n<i>${tagline}</i>`);
  }

  parts.push(lang === "en" ? WELCOME_GUIDE_EN : WELCOME_GUIDE_VI);
  return parts.join("\n\n");
}

export function buildProfileHtml(p: SimulatorProfile, lang: "vi" | "en"): string {
  const spent =
    p.total_spent >= 1_000_000
      ? `${(p.total_spent / 1_000_000).toFixed(1).replace(/\.0$/, "")}tr`
      : p.total_spent >= 1_000
        ? `${(p.total_spent / 1_000).toFixed(1).replace(/\.0$/, "")}k`
        : `${p.total_spent.toLocaleString("vi-VN")}đ`;
  if (lang === "en") {
    return (
      `👤 <b>Profile</b>\n\n` +
      `🆔 <b>Telegram ID:</b> <code>${p.telegram_id}</code>\n` +
      `👤 <b>Username:</b> @${p.username}\n` +
      `🌐 <b>Language:</b> ${p.language}\n` +
      `💵 <b>Total spent:</b> <b>${spent}</b>\n` +
      `📅 <b>Joined:</b> ${p.joined}`
    );
  }
  return (
    `👤 <b>Hồ sơ</b>\n\n` +
    `🆔 <b>ID Telegram:</b> <code>${p.telegram_id}</code>\n` +
    `👤 <b>Username:</b> @${p.username}\n` +
    `🌐 <b>Ngôn ngữ:</b> ${p.language}\n` +
    `💵 <b>Tổng chi tiêu:</b> <b>${spent}</b>\n` +
    `📅 <b>Tham gia:</b> ${p.joined}`
  );
}

export function formatPreviewAmount(amount: number): string {
  if (amount >= 1_000_000) {
    return `${(amount / 1_000_000).toFixed(1).replace(/\.0$/, "")}tr`;
  }
  if (amount >= 1_000) {
    return `${(amount / 1_000).toFixed(1).replace(/\.0$/, "")}k`;
  }
  return `${amount.toLocaleString("vi-VN")}đ`;
}

export function buildHistoryHtml(orders: SimulatorOrder[], lang: "vi" | "en"): string {
  if (!orders.length) {
    return lang === "en" ? "📭 You have no orders yet." : "📭 Bạn chưa có đơn hàng nào.";
  }
  const title = lang === "en" ? "🧿 <b>Your orders</b>" : "🧿 <b>Đơn hàng của bạn</b>";
  const blocks = orders.map((o) => {
    const amount =
      o.status === "pending" ? "-" : formatPreviewAmount(o.total_amount);
    const details =
      o.delivery_details && (o.status === "delivered" || o.status === "paid")
        ? `\n🎁 <b>Chi tiết giao hàng</b>\n${o.delivery_details}`
        : o.product_description
          ? `\n🎁 <b>Chi tiết giao hàng</b>\n${o.product_description.slice(0, 200)}`
          : "";
    return (
      `<b>${o.code}</b> · ${o.status_label}\n` +
      `${o.product_name} × ${o.quantity} · ${amount}\n` +
      `${o.date}${details}`
    );
  });
  return `${title}\n\n${blocks.join("\n\n")}`;
}
