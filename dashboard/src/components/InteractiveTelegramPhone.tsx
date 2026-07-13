import { useEffect, useMemo, useRef, useState } from "react";
import api from "@/api/client";
import {
  buildHistoryHtml,
  buildProfileHtml,
  buildWelcomeHtml,
  type SimulatorContext,
} from "@/lib/botSimulator";
import { orderConfirmHtml, paymentInfoHtml, shopCatalogHtml } from "@/lib/telegramBotTexts";
import { buildTelegramPreview, previewEffectivePrice, type PreviewInput } from "@/lib/telegramPreview";
import { SHOP_DISPLAY_NAME } from "@/lib/shopBrand";

export const PHONE_WIDTH = 280;
export const PHONE_HEIGHT = 520;

export type CatalogProduct = {
  id: number;
  name: string;
  price: number;
  stock: number;
  sold: number;
  warranty_type: string;
  warranty_custom: string;
  description: string;
  is_active: boolean;
  requires_admin_contact: boolean;
  sale_price?: number | null;
  sale_starts_at?: string | null;
  sale_ends_at?: string | null;
};

type InlineBtn = { id: string; label: string };

type ChatMessage = {
  id: string;
  role: "bot" | "user";
  html?: string;
  text?: string;
};

type Props = {
  draft: PreviewInput;
  draftId: number | null;
  catalog: CatalogProduct[];
  simulator: SimulatorContext | null;
  onRefreshCatalog?: () => void;
};

let msgSeq = 0;
const nextId = () => `m-${++msgSeq}`;

function BotBubble({ html }: { html: string }) {
  return (
    <div
      className="max-w-[92%] rounded-2xl rounded-bl-md bg-[#182533] px-3 py-2 text-[13px] leading-relaxed text-[#e4ecf2] [&_b]:font-semibold [&_b]:text-white [&_blockquote]:my-1 [&_blockquote]:border-l-2 [&_blockquote]:border-[#2b5278] [&_blockquote]:pl-2 [&_blockquote]:text-[#b8c5d0] [&_code]:rounded [&_code]:bg-[#0e1621] [&_code]:px-1 [&_img]:mt-2 [&_img]:max-w-full [&_img]:rounded-lg"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="max-w-[85%] rounded-2xl rounded-br-md bg-[#2b5278] px-3 py-2 text-sm text-white">
      {text}
    </div>
  );
}

function InlineKeyboard({ rows, onPress }: { rows: InlineBtn[][]; onPress: (id: string, label: string) => void }) {
  return (
    <div className="mt-1 w-full space-y-1">
      {rows.map((row, ri) => (
        <div key={ri} className={row.length > 1 ? "grid grid-cols-2 gap-1" : ""}>
          {row.map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => onPress(btn.id, btn.label)}
              className="w-full rounded-lg border border-[#3d6fa0]/80 bg-[#2b5278]/35 px-2 py-2 text-center text-[11px] leading-tight text-[#8ec8f0] transition hover:bg-[#2b5278]/55 active:scale-[0.98]"
            >
              {btn.label}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}

export function InteractiveTelegramPhone({ draft, draftId, catalog, simulator, onRefreshCatalog }: Props) {
  const lang = "vi" as const;
  const shopName = simulator?.shop_display_name?.trim() || SHOP_DISPLAY_NAME;
  const welcomeHtml = useMemo(
    () => buildWelcomeHtml(simulator?.welcome_extra || "", lang, shopName),
    [simulator?.welcome_extra, lang, shopName],
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [keyboard, setKeyboard] = useState<InlineBtn[][]>([]);
  const [screen, setScreen] = useState<"main" | "shop" | "detail" | "confirm" | "payment" | "admin">("main");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [quantity, setQuantity] = useState("");
  const [alert, setAlert] = useState<string | null>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  const adminTelegram = simulator?.admin_telegram || "";

  const shopItems = useMemo(() => {
    const active = catalog.filter((p) => p.is_active);
    const draftRow: CatalogProduct = {
      id: draftId ?? 0,
      name: draft.name.trim() || "Tên sản phẩm",
      description: draft.description,
      price: draft.price,
      stock: draft.stock,
      sold: draft.sold,
      warranty_type: draft.warranty_type,
      warranty_custom: draft.warranty_custom,
      is_active: true,
      requires_admin_contact: Boolean(draft.requires_admin_contact),
    };
    if (draftId != null) {
      return active.map((p) => (p.id === draftId ? { ...draftRow, id: p.id } : p));
    }
    return active;
  }, [catalog, draft, draftId]);

  const resolveProduct = (id: number): CatalogProduct | null => {
    if (draftId != null && id === draftId) {
      return {
        id: draftId,
        name: draft.name.trim() || "Tên sản phẩm",
        description: draft.description,
        price: draft.price,
        stock: draft.stock,
        sold: draft.sold,
        warranty_type: draft.warranty_type,
        warranty_custom: draft.warranty_custom,
        is_active: true,
        requires_admin_contact: Boolean(draft.requires_admin_contact),
        sale_price: draft.sale_price ?? null,
        sale_starts_at: draft.sale_starts_at ?? null,
        sale_ends_at: draft.sale_ends_at ?? null,
      };
    }
    return shopItems.find((p) => p.id === id) ?? null;
  };

  const productToPreview = (p: CatalogProduct): PreviewInput => ({
    name: p.name,
    description: p.description,
    price: p.price,
    warranty_type: p.warranty_type,
    warranty_custom: p.warranty_custom,
    stock: p.stock,
    sold: p.sold,
    requires_admin_contact: p.requires_admin_contact,
    sale_price: p.sale_price ?? null,
    sale_starts_at: p.sale_starts_at ?? null,
    sale_ends_at: p.sale_ends_at ?? null,
    usdt_rate: draft.usdt_rate,
    usdt_discount_percent: draft.usdt_discount_percent,
    usdt_display_enabled: draft.usdt_display_enabled,
    preview_lang: lang,
  });

  const mainKeyboard = (): InlineBtn[][] => [
    [{ id: "menu:shop", label: "🛒 Mua hàng" }],
    [
      { id: "menu:profile", label: "👤 Hồ sơ" },
      { id: "menu:history", label: "🧿 Lịch sử mua" },
    ],
    [{ id: "menu:support", label: "💬 Hỗ trợ" }],
  ];

  const shopKeyboard = (): InlineBtn[][] => {
    if (!shopItems.length) {
      return [[{ id: "menu:main", label: "⬅️ Menu chính" }]];
    }
    const rows: InlineBtn[][] = shopItems.map((p) => {
      const label = buildTelegramPreview(productToPreview(p)).list_label;
      return [{ id: `product:${p.id}`, label: label.slice(0, 64) }];
    });
    rows.push([{ id: "shop:refresh", label: "🔄 Làm mới" }]);
    rows.push([{ id: "menu:main", label: "⬅️ Menu chính" }]);
    return rows;
  };

  const confirmKeyboard = (productId: number, qty: number): InlineBtn[][] => [
    [{ id: `pay:qr:${productId}:${qty}`, label: "💳 Thanh toán QR" }],
    [{ id: "menu:shop", label: "← Danh sách SP" }],
  ];

  const goMain = () => {
    setScreen("main");
    setSelectedId(null);
    setQuantity("");
    setMessages([{ id: nextId(), role: "bot", html: welcomeHtml }]);
    setKeyboard(mainKeyboard());
  };

  const goShop = (appendUser = true) => {
    setScreen("shop");
    setSelectedId(null);
    setQuantity("");
    const shopLabel = "🛒 Mua hàng";
    setMessages((prev) => {
      const base =
        appendUser && screen !== "shop" ? [...prev, { id: nextId(), role: "user" as const, text: shopLabel }] : prev;
      const botMsg =
        shopItems.length === 0 ? "Hiện chưa có sản phẩm nào." : shopCatalogHtml(shopName, shopItems.length, 1, 1, lang);
      const botPayload =
        shopItems.length === 0
          ? { id: nextId(), role: "bot" as const, text: botMsg }
          : { id: nextId(), role: "bot" as const, html: botMsg };
      return [...base, botPayload];
    });
    setKeyboard(shopKeyboard());
  };

  useEffect(() => {
    goMain();
  }, [welcomeHtml]);

  useEffect(() => {
    if (screen === "main") setKeyboard(mainKeyboard());
    if (screen === "shop") setKeyboard(shopKeyboard());
  }, [draft, shopItems, screen, lang]);

  useEffect(() => {
    if ((screen !== "detail" && screen !== "admin") || selectedId == null) return;
    const p = resolveProduct(selectedId);
    if (!p) return;
    const html = buildTelegramPreview(productToPreview(p)).detail_html;
    setMessages((prev) => {
      const copy = [...prev];
      const idx = copy.findIndex((m) => m.id === "detail-live");
      const detailMsg: ChatMessage = { id: "detail-live", role: "bot", html };
      if (idx < 0) return copy;
      copy[idx] = detailMsg;
      if (screen === "detail") {
        const qtyMsg: ChatMessage = {
          id: "detail-qty",
          role: "bot",
          text: buildTelegramPreview(productToPreview(p)).quantity_prompt,
        };
        const qIdx = copy.findIndex((m) => m.id === "detail-qty");
        if (qIdx >= 0) copy[qIdx] = qtyMsg;
        else copy.push(qtyMsg);
      }
      return copy;
    });
  }, [draft, selectedId, screen]);

  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, keyboard, screen]);

  const pushUser = (text: string) => setMessages((p) => [...p, { id: nextId(), role: "user", text }]);
  const pushBot = (html: string) => setMessages((p) => [...p, { id: nextId(), role: "bot", html }]);

  const onInlinePress = async (id: string, label: string) => {
    setAlert(null);
    if (id === "menu:main") {
      pushUser(label);
      goMain();
      return;
    }
    if (id === "shop:refresh") {
      pushUser(label);
      onRefreshCatalog?.();
      goShop(false);
      return;
    }
    if (id === "menu:shop") {
      pushUser(label);
      goShop(false);
      return;
    }
    if (id === "menu:profile") {
      pushUser(label);
      if (!simulator) {
        pushBot("⏳ Đang tải dữ liệu...");
        return;
      }
      pushBot(buildProfileHtml(simulator.profile, lang));
      setKeyboard([[{ id: "menu:main", label: "⬅️ Menu chính" }]]);
      return;
    }
    if (id === "menu:history") {
      pushUser(label);
      if (!simulator) {
        pushBot("⏳ Đang tải dữ liệu...");
        return;
      }
      pushBot(buildHistoryHtml(simulator.preview_orders, lang));
      setKeyboard([[{ id: "menu:main", label: "⬅️ Menu chính" }]]);
      return;
    }
    if (id === "menu:support") {
      pushUser(label);
      const content = simulator?.support_content || "Liên hệ admin qua Telegram.";
      pushBot(`💬 <b>Hỗ trợ</b>\n\n${content}`);
      setKeyboard([[{ id: "menu:main", label: "⬅️ Menu chính" }]]);
      return;
    }
    if (id.startsWith("product:")) {
      const pid = Number(id.split(":")[1]);
      const p = resolveProduct(pid);
      if (!p) return;
      pushUser(label);
      if (p.requires_admin_contact) {
        setSelectedId(pid);
        setScreen("admin");
        setQuantity("");
        const prev = buildTelegramPreview(productToPreview(p));
        setMessages((m) => [...m, { id: "detail-live", role: "bot", html: prev.detail_html }]);
        const admin = adminTelegram.trim().replace(/^@/, "");
        const rows: InlineBtn[][] = admin ? [[{ id: "contact:admin", label: "💬 Nhắn admin" }]] : [];
        rows.push([{ id: "menu:shop", label: "⬅️ Quay lại cửa hàng" }]);
        setKeyboard(rows);
        if (!admin) setAlert("Cấu hình admin trong Cài đặt");
        return;
      }
      if (p.stock <= 0) {
        setAlert("❌ Hết hàng");
        return;
      }
      setSelectedId(pid);
      setScreen("detail");
      setQuantity("");
      const prev = buildTelegramPreview(productToPreview(p));
      setMessages((m) => [
        ...m,
        { id: "detail-live", role: "bot", html: prev.detail_html },
        { id: "detail-qty", role: "bot", text: prev.quantity_prompt },
      ]);
      setKeyboard([]);
      return;
    }
    if (id === "contact:admin") {
      const admin = adminTelegram.trim().replace(/^@/, "");
      if (admin) window.open(`https://t.me/${admin}`, "_blank", "noopener,noreferrer");
      pushUser(label);
      return;
    }
    if (id.startsWith("pay:qr:")) {
      const parts = id.split(":");
      const pid = Number(parts[2]);
      const qty = Number(parts[3]);
      const p = resolveProduct(pid);
      if (!p) return;
      pushUser(label);
      const code = `DH${Date.now().toString().slice(-8).toUpperCase()}`;
      const amount = p.price * qty;
      setScreen("payment");
      try {
        const { data } = await api.get("/bot-simulator/qr", { params: { amount, code } });
        const minutes = simulator?.order_expire_minutes ?? 10;
        setMessages((m) => [
          ...m,
          { id: nextId(), role: "bot", html: paymentInfoHtml(code, amount, minutes) },
          {
            id: nextId(),
            role: "bot",
            html: `<img src="${data.url}" alt="QR" width="240" />`,
          },
        ]);
      } catch {
        setMessages((m) => [
          ...m,
          { id: nextId(), role: "bot", html: paymentInfoHtml(code, amount) },
          { id: nextId(), role: "bot", text: "⚠️ Không tải được mã QR" },
        ]);
      }
      setKeyboard([[{ id: "menu:shop", label: "⬅️ Quay lại cửa hàng" }]]);
      return;
    }
  };

  const submitQuantity = () => {
    if (screen !== "detail" || selectedId == null) return;
    const p = resolveProduct(selectedId);
    if (!p) return;
    const max = Math.max(1, p.stock);
    const qty = parseInt(quantity.trim(), 10);
    if (!Number.isFinite(qty) || qty < 1 || qty > max) {
      setAlert(`❌ Nhập số từ 1 đến ${max}`);
      return;
    }
    setAlert(null);
    pushUser(String(qty));
    const preview = productToPreview(p);
    pushBot(orderConfirmHtml(p.name, qty, p.price, previewEffectivePrice(preview)));
    setScreen("confirm");
    setKeyboard(confirmKeyboard(selectedId, qty));
    setQuantity("");
  };

  const time = new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });

  return (
    <div className="w-[280px] shrink-0">
      <div className="h-[520px] w-[280px] overflow-hidden rounded-[2rem] border-[3px] border-zinc-800 bg-gradient-to-b from-zinc-800 to-zinc-950 p-2 shadow-xl">
        <div className="relative flex h-full w-full flex-col overflow-hidden rounded-[1.55rem] bg-[#0e1621]">
          <div className="absolute left-1/2 top-0 z-10 h-5 w-24 -translate-x-1/2 rounded-b-2xl bg-zinc-950" />
          <div className="relative flex shrink-0 items-center justify-center bg-[#17212b] px-3 pb-2 pt-7 text-xs text-[#8ba3be]">
            <span className="absolute left-3 top-7">{time}</span>
            <span className="font-semibold text-white">{shopName}</span>
          </div>

          <div ref={chatRef} className="min-h-0 flex-1 overflow-y-auto px-2 py-1">
            <div className="space-y-2">
              {messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                  {m.role === "user" && m.text ? <UserBubble text={m.text} /> : null}
                  {m.role === "bot" && m.html ? <BotBubble html={m.html} /> : null}
                  {m.role === "bot" && !m.html && m.text ? (
                    <div className="max-w-[92%] rounded-2xl rounded-bl-md bg-[#182533] px-3 py-2 text-sm text-[#e4ecf2] whitespace-pre-wrap">
                      {m.text}
                    </div>
                  ) : null}
                </div>
              ))}
              {keyboard.length > 0 ? (
                <div className="flex justify-start pb-1">
                  <div className="w-[92%]">
                    <InlineKeyboard rows={keyboard} onPress={onInlinePress} />
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          {alert ? (
            <div className="shrink-0 bg-[#3d2a2a] px-3 py-1 text-center text-xs text-[#ffb4b4]">{alert}</div>
          ) : null}

          <div className="shrink-0 border-t border-[#17212b] bg-[#17212b] p-2">
            {screen === "detail" ? (
              <form
                className="flex gap-1"
                onSubmit={(e) => {
                  e.preventDefault();
                  submitQuantity();
                }}
              >
                <input
                  type="number"
                  min={1}
                  className="min-w-0 flex-1 rounded-full border-0 bg-[#242f3d] px-3 py-1.5 text-xs text-white outline-none ring-1 ring-[#3d6fa0] focus:ring-2"
                  placeholder="Số lượng..."
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                />
                <button type="submit" className="shrink-0 rounded-full bg-[#2b5278] px-3 py-1.5 text-xs text-white">
                  Gửi
                </button>
              </form>
            ) : (
              <div className="rounded-full bg-[#242f3d] px-3 py-1.5 text-xs text-[#6d7f8f]">
                Nhập tin nhắn...
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
