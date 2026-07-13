import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import api from "@/api/client";
import { FloatingTelegramPreview } from "@/components/FloatingTelegramPreview";
import type { CatalogProduct } from "@/components/InteractiveTelegramPhone";
import type { PreviewInput } from "@/lib/telegramPreview";
import type { SimulatorContext } from "@/lib/botSimulator";

const defaultDraft: PreviewInput = {
  name: "",
  description: "",
  price: 0,
  warranty_type: "1d",
  warranty_custom: "",
  usage_guide: "",
  stock: 0,
  sold: 0,
  requires_admin_contact: false,
};

function mapCatalog(
  list: Array<{
    id: number;
    name: string;
    description: string;
    price: number;
    stock: number;
    sold: number;
    warranty_type: string;
    warranty_custom: string;
    is_active: boolean;
    requires_admin_contact: boolean;
    sale_price?: number | null;
    sale_starts_at?: string | null;
    sale_ends_at?: string | null;
    sale_quantity_limit?: number | null;
    sale_quantity_sold?: number;
  }>,
): CatalogProduct[] {
  return list.map((p) => ({
    id: p.id,
    name: p.name,
    description: p.description,
    price: p.price,
    stock: p.stock,
    sold: p.sold,
    warranty_type: p.warranty_type || "1d",
    warranty_custom: p.warranty_custom || "",
    is_active: p.is_active,
    requires_admin_contact: p.requires_admin_contact,
    sale_price: p.sale_price ?? null,
    sale_starts_at: p.sale_starts_at ?? null,
    sale_ends_at: p.sale_ends_at ?? null,
    sale_quantity_limit: p.sale_quantity_limit ?? null,
    sale_quantity_sold: p.sale_quantity_sold ?? 0,
  }));
}

type TelegramPreviewContextValue = {
  draft: PreviewInput;
  draftId: number | null;
  catalog: CatalogProduct[];
  simulator: SimulatorContext | null;
  setProductDraft: (product: Partial<PreviewInput> & { id?: number | null }) => void;
  refresh: () => void;
};

const TelegramPreviewContext = createContext<TelegramPreviewContextValue | null>(null);

export function useTelegramPreview() {
  const ctx = useContext(TelegramPreviewContext);
  if (!ctx) throw new Error("useTelegramPreview must be used within TelegramPreviewProvider");
  return ctx;
}

export function TelegramPreviewProvider({ children }: { children: ReactNode }) {
  const location = useLocation();
  const [draft, setDraft] = useState<PreviewInput>(defaultDraft);
  const [draftId, setDraftId] = useState<number | null>(null);
  const [catalog, setCatalog] = useState<CatalogProduct[]>([]);
  const [simulator, setSimulator] = useState<SimulatorContext | null>(null);

  const load = useCallback(() => {
    api
      .get("/products", { params: { page: 1, limit: 200 } })
      .then((r) => setCatalog(mapCatalog(r.data.items ?? r.data)))
      .catch(() => setCatalog([]));

    api
      .get("/bot-simulator/context")
      .then((r) => setSimulator(r.data as SimulatorContext))
      .catch(() => setSimulator(null));

    api
      .get("/system/usdt-rate")
      .then((r) => {
        setDraft((d) => ({
          ...d,
          usdt_rate: r.data.rate,
          usdt_discount_percent: r.data.discount_percent,
          usdt_display_enabled: r.data.display_enabled,
        }));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    load();
  }, [location.pathname, load]);

  useEffect(() => {
    const onFocus = () => load();
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [load]);

  const setProductDraft = useCallback(
    (product: Partial<PreviewInput> & { id?: number | null }) => {
      const { id, ...rest } = product;
      if (id !== undefined) setDraftId(id);
      setDraft((d) => ({ ...d, ...rest }));
    },
    [],
  );

  const value = useMemo(
    () => ({ draft, draftId, catalog, simulator, setProductDraft, refresh: load }),
    [draft, draftId, catalog, simulator, setProductDraft, load],
  );

  return (
    <TelegramPreviewContext.Provider value={value}>
      {children}
      <FloatingTelegramPreview
        draft={draft}
        draftId={draftId}
        catalog={catalog}
        simulator={simulator}
        onRefreshCatalog={load}
      />
    </TelegramPreviewContext.Provider>
  );
}
