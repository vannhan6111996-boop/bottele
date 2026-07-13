import { Copy, GripVertical, MoreHorizontal, Package, Pencil, Plus, RefreshCw, Trash2, Zap } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { toast } from "sonner";
import api, { formatVnd } from "@/api/client";
import { useTelegramPreview } from "@/context/TelegramPreviewContext";
import {
  PageShell,
  SectionCard,
  SearchInput,
  EmptyState,
  PaginationBar,
  StatusBadge,
  TableSkeleton,
  useConfirm,
} from "@/components/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";

type WarrantyOption = { value: string; label_vi: string; label_en: string };

type Product = {
  id: number;
  name: string;
  description: string;
  price: number;
  warranty_type: string;
  warranty_custom: string;
  usage_guide: string;
  requires_admin_contact: boolean;
  delivery_format: "text" | "json_file";
  is_active: boolean;
  sort_order: number;
  sale_price: number | null;
  sale_starts_at: string | null;
  sale_ends_at: string | null;
  sale_quantity_limit: number | null;
  sale_quantity_sold: number;
  flash_slots_remaining: number | null;
  flash_sale_active: boolean;
  effective_price: number;
  stock: number;
  sold: number;
};

type ProductForm = {
  name: string;
  description: string;
  price: number;
  warranty_type: string;
  warranty_custom: string;
  usage_guide: string;
  requires_admin_contact: boolean;
  delivery_format: "text" | "json_file";
  sort_order: number;
  is_active: boolean;
  sale_enabled: boolean;
  sale_price: number;
  sale_starts_at: string;
  sale_ends_at: string;
  sale_quantity_limit: number | null;
};

const defaultForm: ProductForm = {
  name: "",
  description: "",
  price: 10000,
  warranty_type: "1d",
  warranty_custom: "",
  usage_guide: "",
  requires_admin_contact: false,
  delivery_format: "text",
  sort_order: 0,
  is_active: true,
  sale_enabled: false,
  sale_price: 9000,
  sale_starts_at: "",
  sale_ends_at: "",
  sale_quantity_limit: null,
};

function toDatetimeLocal(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromDatetimeLocal(value: string): string | null {
  if (!value.trim()) return null;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return null;
  return d.toISOString();
}

type Paginated = { items: Product[]; total: number; page: number; limit: number };

const PAGE_SIZE = 50;

export default function ProductsPage() {
  const confirm = useConfirm();
  const [data, setData] = useState<Paginated>({ items: [], total: 0, page: 1, limit: PAGE_SIZE });
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [orderedItems, setOrderedItems] = useState<Product[]>([]);
  const [dragId, setDragId] = useState<number | null>(null);
  const suppressRowClick = useRef(false);
  const [reordering, setReordering] = useState(false);
  const [warrantyOptions, setWarrantyOptions] = useState<WarrantyOption[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [selected, setSelected] = useState<Product | null>(null);
  const [form, setForm] = useState<ProductForm>(defaultForm);
  const { setProductDraft, refresh } = useTelegramPreview();

  const canReorder = !q.trim() && data.total <= PAGE_SIZE && page === 1;

  const load = useCallback(() => {
    const params: Record<string, string | number> = { page, limit: PAGE_SIZE };
    if (q.trim()) params.q = q.trim();
    setLoading(true);
    return api
      .get("/products", { params })
      .then((r) => {
        setData(r.data);
        setOrderedItems(r.data.items);
        refresh();
      })
      .finally(() => setLoading(false));
  }, [page, q, refresh]);

  useEffect(() => {
    load();
    api.get("/products/warranty-options").then((r) => setWarrantyOptions(r.data));
  }, [load]);

  const handleReorder = async (fromId: number, toId: number) => {
    if (!canReorder || fromId === toId || reordering) return;
    const fromIdx = orderedItems.findIndex((p) => p.id === fromId);
    const toIdx = orderedItems.findIndex((p) => p.id === toId);
    if (fromIdx < 0 || toIdx < 0) return;

    const next = [...orderedItems];
    const [moved] = next.splice(fromIdx, 1);
    next.splice(toIdx, 0, moved);
    setOrderedItems(next);
    setReordering(true);
    try {
      await api.post("/products/reorder", { product_ids: next.map((p) => p.id) });
      toast.success("Đã cập nhật thứ tự hiển thị trên bot");
      await load();
    } catch {
      toast.error("Không thể sắp xếp sản phẩm");
      setOrderedItems(data.items);
    } finally {
      setReordering(false);
      setDragId(null);
    }
  };

  useRealtimeInvalidation(["products", "inventory"], load);

  const previewStock = editing?.stock ?? selected?.stock ?? 1;
  const previewSold = editing?.sold ?? selected?.sold ?? 0;
  const draftId = editing?.id ?? selected?.id ?? null;

  useEffect(() => {
    setProductDraft({
      id: draftId,
      name: form.name,
      description: form.description,
      price: form.price,
      warranty_type: form.warranty_type,
      warranty_custom: form.warranty_custom,
      usage_guide: form.usage_guide,
      stock: previewStock,
      sold: previewSold,
      requires_admin_contact: form.requires_admin_contact,
      sale_price: form.sale_enabled ? form.sale_price : null,
      sale_starts_at: form.sale_enabled ? fromDatetimeLocal(form.sale_starts_at) : null,
      sale_ends_at: form.sale_enabled ? fromDatetimeLocal(form.sale_ends_at) : null,
      sale_quantity_limit: form.sale_enabled ? form.sale_quantity_limit : null,
      sale_quantity_sold: editing?.sale_quantity_sold ?? 0,
    });
  }, [form, draftId, previewStock, previewSold, setProductDraft]);

  const openCreate = () => {
    setEditing(null);
    setSelected(null);
    setForm(defaultForm);
    setOpen(true);
  };

  const fillForm = (p: Product) => ({
    name: p.name,
    description: p.description,
    price: p.price,
    warranty_type: p.warranty_type || "1d",
    warranty_custom: p.warranty_custom || "",
    usage_guide: p.usage_guide || "",
    requires_admin_contact: p.requires_admin_contact,
    delivery_format: p.delivery_format || "text",
    sort_order: p.sort_order,
    is_active: p.is_active,
    sale_enabled: p.sale_price != null && p.sale_price > 0,
    sale_price: p.sale_price ?? Math.max(1000, Math.round(p.price * 0.9)),
    sale_starts_at: toDatetimeLocal(p.sale_starts_at),
    sale_ends_at: toDatetimeLocal(p.sale_ends_at),
    sale_quantity_limit: p.sale_quantity_limit ?? null,
  });

  const openEdit = (p: Product) => {
    setEditing(p);
    setSelected(p);
    setForm(fillForm(p));
    setOpen(true);
  };

  const onSubmit = async () => {
    const { sale_enabled, sale_price, sale_starts_at, sale_ends_at, sale_quantity_limit, ...base } = form;
    const payload = {
      ...base,
      sale_price: sale_enabled ? sale_price : null,
      sale_starts_at: sale_enabled ? fromDatetimeLocal(sale_starts_at) : null,
      sale_ends_at: sale_enabled ? fromDatetimeLocal(sale_ends_at) : null,
      sale_quantity_limit:
        sale_enabled && sale_quantity_limit != null && sale_quantity_limit > 0 ? sale_quantity_limit : null,
    };
    try {
      if (editing) {
        await api.put(`/products/${editing.id}`, payload);
        toast.success("Cập nhật thành công");
      } else {
        await api.post("/products", payload);
        toast.success("Tạo sản phẩm thành công");
      }
      setOpen(false);
      load();
    } catch {
      toast.error("Lỗi lưu sản phẩm");
    }
  };

  const onDuplicate = async (p: Product) => {
    try {
      const { data } = await api.post<Product>(`/products/${p.id}/duplicate`);
      toast.success(`Đã nhân bản — bản sao ở trạng thái ẩn`);
      await load();
      openEdit(data);
    } catch {
      toast.error("Không thể nhân bản sản phẩm");
    }
  };

  const onDelete = async (p: Product) => {
    if (p.stock > 0) {
      toast.error(`Còn ${p.stock} mã chưa bán trong kho — vào Kho hàng rút hoặc xóa mã trước.`);
      return;
    }
    const ok = await confirm({
      title: "Xóa sản phẩm?",
      description:
        p.sold > 0
          ? `Sản phẩm "${p.name}" sẽ được ẩn khỏi bot. ${p.sold} đơn cũ vẫn giữ nguyên trong hệ thống.`
          : `Sản phẩm "${p.name}" sẽ bị xóa vĩnh viễn (chưa có đơn hàng).`,
      confirmLabel: "Xóa",
      destructive: true,
    });
    if (!ok) return;
    try {
      const r = await api.delete(`/products/${p.id}`);
      toast.success(r.data?.message || "Đã xóa");
      load();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "Không thể xóa sản phẩm";
      toast.error(typeof detail === "string" ? detail : "Không thể xóa sản phẩm");
    }
  };

  const warrantyText = (p: Pick<Product, "warranty_type" | "warranty_custom">) =>
    p.warranty_type === "custom" && p.warranty_custom
      ? p.warranty_custom
      : warrantyOptions.find((o) => o.value === p.warranty_type)?.label_vi || p.warranty_type;

  const warrantyLabel =
    warrantyOptions.find((o) => o.value === form.warranty_type)?.label_vi ||
    (form.warranty_type === "custom" ? form.warranty_custom || "Tùy chỉnh" : form.warranty_type);

  const summary = useMemo(() => {
    const items = orderedItems;
    return {
      total: data.total,
      active: items.filter((p) => p.is_active).length,
      stock: items.reduce((sum, p) => sum + p.stock, 0),
      flash: items.filter((p) => p.flash_sale_active).length,
    };
  }, [orderedItems, data.total]);

  return (
    <PageShell
      title="Sản phẩm"
      description="Quản lý catalog hiển thị trên bot — kéo thả để sắp xếp, nhân bản để tạo biến thể nhanh."
      actions={
        <>
          <SearchInput
            value={q}
            onChange={setQ}
            onSubmit={() => {
              setPage(1);
              load();
            }}
            placeholder="Tìm tên hoặc mô tả"
            className="w-full sm:w-60"
          />
          <Button variant="outline" size="icon" onClick={load} aria-label="Tải lại">
            <RefreshCw className="h-4 w-4" />
          </Button>
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" />
            Thêm sản phẩm
          </Button>
        </>
      }
    >
      {!loading && data.total > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Tổng sản phẩm", value: String(summary.total) },
            { label: "Đang hiển thị", value: String(summary.active) },
            { label: "Tồn kho (trang này)", value: String(summary.stock) },
            { label: "Flash sale", value: String(summary.flash) },
          ].map((item) => (
            <div
              key={item.label}
              className="rounded-xl border bg-card px-4 py-3 shadow-sm transition-colors hover:bg-accent/30"
            >
              <p className="text-xs text-muted-foreground">{item.label}</p>
              <p className="tnum mt-1 text-2xl font-semibold tracking-tight">{item.value}</p>
            </div>
          ))}
        </div>
      ) : null}

      <SectionCard
        title="Danh sách sản phẩm"
        description={
          canReorder
            ? "Kéo thả hàng để đổi thứ tự trên bot. Click hàng để sửa."
            : "Dùng tìm kiếm hoặc phân trang — kéo thả chỉ khi xem trang 1 không lọc."
        }
        icon={Package}
        contentPadding={false}
      >
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              {canReorder ? <TableHead className="w-10" /> : null}
              <TableHead>Tên</TableHead>
              <TableHead className="text-right">Giá</TableHead>
              <TableHead>Bảo hành</TableHead>
              <TableHead className="text-center">Tồn</TableHead>
              <TableHead className="text-center">Đã bán</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="w-12" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={canReorder ? 8 : 7} />
            ) : orderedItems.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={canReorder ? 8 : 7} className="p-0">
                  <EmptyState
                    icon={Package}
                    title="Chưa có sản phẩm"
                    description="Tạo sản phẩm đầu tiên để hiển thị trên bot Telegram của bạn."
                    action={
                      <Button onClick={openCreate}>
                        <Plus className="h-4 w-4" />
                        Thêm sản phẩm
                      </Button>
                    }
                  />
                </TableCell>
              </TableRow>
            ) : (
              orderedItems.map((p) => (
                <TableRow
                  key={p.id}
                  data-state={editing?.id === p.id ? "selected" : undefined}
                  draggable={canReorder && !reordering}
                  className={`cursor-pointer ${dragId === p.id ? "opacity-50" : ""} ${canReorder ? "cursor-grab active:cursor-grabbing" : ""}`}
                  onClick={() => {
                    if (suppressRowClick.current) return;
                    openEdit(p);
                  }}
                  onDragStart={() => {
                    setDragId(p.id);
                    suppressRowClick.current = true;
                  }}
                  onDragEnd={() => {
                    setDragId(null);
                    window.setTimeout(() => {
                      suppressRowClick.current = false;
                    }, 0);
                  }}
                  onDragOver={(e) => {
                    if (!canReorder) return;
                    e.preventDefault();
                  }}
                  onDrop={(e) => {
                    if (!canReorder || dragId == null) return;
                    e.preventDefault();
                    void handleReorder(dragId, p.id);
                  }}
                >
                  {canReorder ? (
                    <TableCell className="w-10 px-2 text-muted-foreground">
                      <GripVertical className="h-4 w-4" aria-hidden />
                    </TableCell>
                  ) : null}
                  <TableCell className="font-medium">
                    <div className="flex items-center gap-1.5">
                      {p.name}
                      {p.flash_sale_active ? (
                        <Badge variant="secondary" className="gap-0.5 px-1.5 py-0 text-[10px]">
                          <Zap className="h-3 w-3" />
                          Flash
                        </Badge>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    {p.flash_sale_active ? (
                      <div className="tnum">
                        <div className="text-xs text-muted-foreground line-through">{formatVnd(p.price)}</div>
                        <div className="font-medium text-amber-600 dark:text-amber-400">{formatVnd(p.effective_price)}</div>
                      </div>
                    ) : (
                      <span className="tnum">{formatVnd(p.price)}</span>
                    )}
                  </TableCell>
                  <TableCell className="max-w-[150px] truncate text-sm text-muted-foreground">
                    {warrantyText(p)}
                  </TableCell>
                  <TableCell className="text-center tnum">{p.stock}</TableCell>
                  <TableCell className="text-center tnum">{p.sold}</TableCell>
                  <TableCell>
                    <div className="flex flex-wrap items-center gap-1">
                      <StatusBadge tone={p.is_active ? "success" : "secondary"}>
                        {p.is_active ? "Hiển thị" : "Ẩn"}
                      </StatusBadge>
                      {p.requires_admin_contact ? <Badge variant="outline">IB admin</Badge> : null}
                    </div>
                  </TableCell>
                  <TableCell onClick={(e) => e.stopPropagation()}>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="ghost" size="icon-sm" aria-label="Thao tác">
                          <MoreHorizontal className="h-4 w-4" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-44">
                        <DropdownMenuItem onClick={() => openEdit(p)}>
                          <Pencil />
                          Sửa
                        </DropdownMenuItem>
                        <DropdownMenuItem onClick={() => void onDuplicate(p)}>
                          <Copy />
                          Nhân bản
                        </DropdownMenuItem>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem
                          onClick={() => void onDelete(p)}
                          className="text-destructive focus:text-destructive"
                        >
                          <Trash2 />
                          Xóa
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </SectionCard>

      {!loading && data.total > 0 ? (
        <PaginationBar total={data.total} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} unit="sản phẩm" />
      ) : null}

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-2xl">
          <SheetHeader>
            <SheetTitle>{editing ? "Sửa sản phẩm" : "Thêm sản phẩm"}</SheetTitle>
            <SheetDescription>Nội dung hiển thị trên Telegram — xem trước ở cửa sổ nổi.</SheetDescription>
          </SheetHeader>

          <div className="flex-1 space-y-6 overflow-y-auto p-6">
            <section className="space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Thông tin cơ bản
              </h3>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label>Tên sản phẩm</Label>
                  <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label>Mô tả (HTML Telegram)</Label>
                  <Textarea
                    className="min-h-[120px] font-mono text-sm"
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Giá bán (VND)</Label>
                  <Input
                    type="number"
                    min={1000}
                    value={form.price}
                    onChange={(e) => setForm({ ...form, price: Number(e.target.value) })}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Thứ tự hiển thị</Label>
                  <p className="rounded-md border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
                    Kéo thả trên bảng sản phẩm để quyết định vị trí trên bot.
                  </p>
                </div>
              </div>
            </section>

            <Separator />

            <section className="space-y-3 rounded-lg border border-amber-500/20 bg-amber-500/5 p-4">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <h3 className="flex items-center gap-1.5 text-sm font-semibold">
                    <Zap className="h-4 w-4 text-amber-500" />
                    Flash sale
                  </h3>
                  <p className="text-xs text-muted-foreground">Giá khuyến mãi tự áp dụng trên bot — không cần mã</p>
                </div>
                <Switch
                  checked={form.sale_enabled}
                  onCheckedChange={(v) =>
                    setForm({
                      ...form,
                      sale_enabled: v,
                      sale_price: v && form.sale_price <= 0 ? Math.max(1000, Math.round(form.price * 0.9)) : form.sale_price,
                    })
                  }
                />
              </div>
              {form.sale_enabled ? (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label>Giá flash sale (VND)</Label>
                    <Input
                      type="number"
                      min={1000}
                      max={form.price - 1}
                      value={form.sale_price}
                      onChange={(e) => setForm({ ...form, sale_price: Number(e.target.value) })}
                    />
                    <p className="text-xs text-muted-foreground">
                    Phải nhỏ hơn giá gốc ({formatVnd(form.price)}). Lưu sẽ gửi thông báo flash sale tới tất cả khách trên bot.
                  </p>
                  </div>
                  <div className="space-y-1.5">
                    <Label>Bắt đầu (tùy chọn)</Label>
                    <Input
                      type="datetime-local"
                      value={form.sale_starts_at}
                      onChange={(e) => setForm({ ...form, sale_starts_at: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label>Kết thúc (tùy chọn)</Label>
                    <Input
                      type="datetime-local"
                      value={form.sale_ends_at}
                      onChange={(e) => setForm({ ...form, sale_ends_at: e.target.value })}
                    />
                    <p className="text-xs text-muted-foreground">Để trống = không giới hạn thời gian</p>
                  </div>
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label>Số lượt flash sale (tùy chọn)</Label>
                    <Input
                      type="number"
                      min={1}
                      placeholder="Không giới hạn"
                      value={form.sale_quantity_limit ?? ""}
                      onChange={(e) => {
                        const raw = e.target.value.trim();
                        setForm({
                          ...form,
                          sale_quantity_limit: raw === "" ? null : Math.max(1, Number(raw)),
                        });
                      }}
                    />
                    <p className="text-xs text-muted-foreground">
                      Ví dụ: 5 lượt — sau khi bán hết 5 acc sẽ về giá gốc. Để trống = không giới hạn lượt.
                      {editing && editing.sale_quantity_limit != null ? (
                        <>
                          {" "}
                          Đã bán: {editing.sale_quantity_sold}/{editing.sale_quantity_limit}
                          {editing.flash_slots_remaining != null ? ` · Còn ${editing.flash_slots_remaining}` : ""}
                        </>
                      ) : null}
                    </p>
                  </div>
                </div>
              ) : null}
            </section>

            <Separator />

            <section className="space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Bảo hành</h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Loại bảo hành</Label>
                  <Select value={form.warranty_type} onValueChange={(v) => setForm({ ...form, warranty_type: v })}>
                    <SelectTrigger>
                      <SelectValue placeholder="Chọn" />
                    </SelectTrigger>
                    <SelectContent>
                      {warrantyOptions.map((o) => (
                        <SelectItem key={o.value} value={o.value}>
                          {o.label_vi}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="flex items-end">
                  <p className="w-full truncate rounded-md border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
                    {warrantyLabel}
                  </p>
                </div>
                {form.warranty_type === "custom" ? (
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label>Nội dung tùy chỉnh</Label>
                    <Input
                      placeholder="VD: 45 ngày, đổi mới 1 lần"
                      value={form.warranty_custom}
                      onChange={(e) => setForm({ ...form, warranty_custom: e.target.value })}
                    />
                  </div>
                ) : null}
              </div>
            </section>

            <Separator />

            <section className="space-y-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Sau khi giao hàng
              </h3>
              <div className="space-y-1.5">
                <Label>Hướng dẫn sử dụng (tùy chọn)</Label>
                <Textarea
                  className="min-h-[88px] text-sm"
                  placeholder="Gửi kèm tin giao hàng. Để trống nếu không cần."
                  value={form.usage_guide}
                  onChange={(e) => setForm({ ...form, usage_guide: e.target.value })}
                />
              </div>
            </section>

            <Separator />

            <section className="space-y-3 rounded-lg border bg-muted/20 p-4">
              <h3 className="text-sm font-semibold">Tuỳ chọn bot</h3>
              <div className="space-y-2">
                <Label>Kiểu giao hàng</Label>
                <Select
                  value={form.delivery_format}
                  onValueChange={(v) => setForm({ ...form, delivery_format: v as "text" | "json_file" })}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="text">Text (email:pass, mã dòng)</SelectItem>
                    <SelectItem value="json_file">File JSON (Kiro / AWS accounts)</SelectItem>
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">
                  JSON: giao hàng gộp <code>accounts[]</code>, tên file kiểu <code>6accounts-09-50.json</code>
                </p>
              </div>
              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium">Liên hệ admin (IB)</p>
                  <p className="text-xs text-muted-foreground">Khách không mua tự động qua bot</p>
                </div>
                <Switch
                  checked={form.requires_admin_contact}
                  onCheckedChange={(v) => setForm({ ...form, requires_admin_contact: v })}
                />
              </div>
              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium">Hiển thị trên bot</p>
                  <p className="text-xs text-muted-foreground">Ẩn nếu tắt — vẫn quản lý trong admin</p>
                </div>
                <Switch checked={form.is_active} onCheckedChange={(v) => setForm({ ...form, is_active: v })} />
              </div>
            </section>
          </div>

          <SheetFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Huỷ
            </Button>
            <Button onClick={onSubmit}>{editing ? "Lưu thay đổi" : "Tạo sản phẩm"}</Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </PageShell>
  );
}
