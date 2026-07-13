import { Loader2, MoreHorizontal, Pencil, Plus, RefreshCw, Ticket, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { toast } from "sonner";
import api, { formatVnd } from "@/api/client";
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

type ProductOption = { id: number; name: string };

type Coupon = {
  id: number;
  code: string;
  discount_type: "percent" | "fixed";
  discount_value: number;
  min_order_amount: number;
  max_discount: number | null;
  usage_limit: number | null;
  used_count: number;
  per_user_limit: number | null;
  product_id: number | null;
  product_name: string | null;
  is_active: boolean;
  valid_from: string | null;
  valid_until: string | null;
};

type CouponForm = {
  code: string;
  discount_type: "percent" | "fixed";
  discount_value: number;
  min_order_amount: number;
  max_discount: string;
  usage_limit: string;
  per_user_limit: string;
  product_id: string;
  is_active: boolean;
  valid_from: string;
  valid_until: string;
};

const defaultForm: CouponForm = {
  code: "",
  discount_type: "percent",
  discount_value: 10,
  min_order_amount: 0,
  max_discount: "",
  usage_limit: "",
  per_user_limit: "",
  product_id: "all",
  is_active: true,
  valid_from: "",
  valid_until: "",
};

const PAGE_SIZE = 50;

function toForm(c: Coupon): CouponForm {
  return {
    code: c.code,
    discount_type: c.discount_type,
    discount_value: c.discount_value,
    min_order_amount: c.min_order_amount,
    max_discount: c.max_discount != null ? String(c.max_discount) : "",
    usage_limit: c.usage_limit != null ? String(c.usage_limit) : "",
    per_user_limit: c.per_user_limit != null ? String(c.per_user_limit) : "",
    product_id: c.product_id != null ? String(c.product_id) : "all",
    is_active: c.is_active,
    valid_from: c.valid_from ? c.valid_from.slice(0, 16) : "",
    valid_until: c.valid_until ? c.valid_until.slice(0, 16) : "",
  };
}

function payloadFromForm(form: CouponForm) {
  return {
    code: form.code.trim(),
    discount_type: form.discount_type,
    discount_value: form.discount_value,
    min_order_amount: form.min_order_amount,
    max_discount: form.max_discount.trim() ? Number(form.max_discount) : null,
    usage_limit: form.usage_limit.trim() ? Number(form.usage_limit) : null,
    per_user_limit: form.per_user_limit.trim() ? Number(form.per_user_limit) : null,
    product_id: form.product_id === "all" ? null : Number(form.product_id),
    is_active: form.is_active,
    valid_from: form.valid_from ? new Date(form.valid_from).toISOString() : null,
    valid_until: form.valid_until ? new Date(form.valid_until).toISOString() : null,
  };
}

export default function CouponsPage() {
  const confirm = useConfirm();
  const [data, setData] = useState<{ items: Coupon[]; total: number; page: number }>({
    items: [],
    total: 0,
    page: 1,
  });
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [products, setProducts] = useState<ProductOption[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Coupon | null>(null);
  const [form, setForm] = useState<CouponForm>(defaultForm);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    const params: Record<string, string | number> = { page, limit: PAGE_SIZE };
    if (q.trim()) params.q = q.trim();
    setLoading(true);
    return api
      .get("/coupons", { params })
      .then((r) => setData(r.data))
      .finally(() => setLoading(false));
  }, [page, q]);

  useEffect(() => {
    load();
    api.get("/products", { params: { page: 1, limit: 200 } }).then((r) => {
      setProducts(r.data.items.map((p: ProductOption) => ({ id: p.id, name: p.name })));
    });
  }, [load]);

  useRealtimeInvalidation(["coupons"], load);

  const openCreate = () => {
    setEditing(null);
    setForm(defaultForm);
    setOpen(true);
  };

  const openEdit = (c: Coupon) => {
    setEditing(c);
    setForm(toForm(c));
    setOpen(true);
  };

  const onSave = async () => {
    if (!form.code.trim()) {
      toast.error("Nhập mã giảm giá");
      return;
    }
    setSaving(true);
    try {
      const body = payloadFromForm(form);
      if (editing) {
        await api.put(`/coupons/${editing.id}`, body);
        toast.success("Đã cập nhật mã giảm giá");
      } else {
        await api.post("/coupons", body);
        toast.success("Đã tạo mã giảm giá");
      }
      setOpen(false);
      load();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof detail === "string" ? detail : "Không lưu được");
    } finally {
      setSaving(false);
    }
  };

  const onDeactivate = async (c: Coupon) => {
    const ok = await confirm({
      title: "Vô hiệu mã giảm giá?",
      description: `Mã ${c.code} sẽ không dùng được trên bot.`,
      confirmLabel: "Vô hiệu",
    });
    if (!ok) return;
    try {
      await api.delete(`/coupons/${c.id}`);
      toast.success("Đã vô hiệu mã");
      load();
    } catch {
      toast.error("Không thể vô hiệu mã");
    }
  };

  const discountLabel = (c: Coupon) =>
    c.discount_type === "percent" ? `${c.discount_value}%` : formatVnd(c.discount_value);

  return (
    <PageShell
      title="Mã giảm giá"
      actions={
        <>
          <SearchInput
            value={q}
            onChange={setQ}
            onSubmit={() => {
              setPage(1);
              load();
            }}
            placeholder="Tìm mã"
            className="w-full sm:w-48"
          />
          <Button variant="outline" size="icon" onClick={load} aria-label="Tải lại">
            <RefreshCw className="h-4 w-4" />
          </Button>
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" />
            Thêm mã
          </Button>
        </>
      }
    >
      <SectionCard contentPadding={false}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Mã</TableHead>
              <TableHead>Giảm</TableHead>
              <TableHead>Đơn tối thiểu</TableHead>
              <TableHead>Sản phẩm</TableHead>
              <TableHead className="text-center">Đã dùng</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="w-12" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={7} />
            ) : data.items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={7} className="p-0">
                  <EmptyState
                    icon={Ticket}
                    title="Chưa có mã giảm giá"
                    description="Tạo mã để khách nhập khi xác nhận đơn trên bot."
                    action={
                      <Button onClick={openCreate}>
                        <Plus className="h-4 w-4" />
                        Thêm mã
                      </Button>
                    }
                  />
                </TableCell>
              </TableRow>
            ) : (
              data.items.map((c) => (
                <TableRow key={c.id}>
                  <TableCell className="font-mono font-semibold">{c.code}</TableCell>
                  <TableCell>{discountLabel(c)}</TableCell>
                  <TableCell className="tnum">{c.min_order_amount ? formatVnd(c.min_order_amount) : "—"}</TableCell>
                  <TableCell className="max-w-[180px] truncate text-sm text-muted-foreground">
                    {c.product_name || "Tất cả"}
                  </TableCell>
                  <TableCell className="text-center tnum">
                    {c.used_count}
                    {c.usage_limit != null ? ` / ${c.usage_limit}` : ""}
                  </TableCell>
                  <TableCell>
                    <StatusBadge tone={c.is_active ? "success" : "secondary"}>
                      {c.is_active ? "Hoạt động" : "Vô hiệu"}
                    </StatusBadge>
                  </TableCell>
                  <TableCell>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="ghost" size="icon-sm" aria-label="Thao tác">
                          <MoreHorizontal className="h-4 w-4" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem onClick={() => openEdit(c)}>
                          <Pencil />
                          Sửa
                        </DropdownMenuItem>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem
                          onClick={() => onDeactivate(c)}
                          className="text-destructive focus:text-destructive"
                        >
                          <Trash2 />
                          Vô hiệu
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

      {!loading && data.items.length > 0 ? (
        <PaginationBar total={data.total} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} unit="mã" />
      ) : null}

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>{editing ? "Sửa mã giảm giá" : "Thêm mã giảm giá"}</SheetTitle>
            <SheetDescription>Khách nhập mã ở bước xác nhận đơn trên bot Telegram.</SheetDescription>
          </SheetHeader>
          <div className="flex-1 space-y-4 overflow-y-auto p-6">
            <div className="space-y-1.5">
              <Label>Mã (viết hoa)</Label>
              <Input
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
                placeholder="SALE10"
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Loại giảm</Label>
                <Select
                  value={form.discount_type}
                  onValueChange={(v) => setForm({ ...form, discount_type: v as "percent" | "fixed" })}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="percent">Phần trăm (%)</SelectItem>
                    <SelectItem value="fixed">Số tiền cố định (VND)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>{form.discount_type === "percent" ? "Giảm (%)" : "Giảm (VND)"}</Label>
                <Input
                  type="number"
                  min={1}
                  max={form.discount_type === "percent" ? 100 : undefined}
                  value={form.discount_value}
                  onChange={(e) => setForm({ ...form, discount_value: Number(e.target.value) })}
                />
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Đơn tối thiểu (VND)</Label>
                <Input
                  type="number"
                  min={0}
                  value={form.min_order_amount}
                  onChange={(e) => setForm({ ...form, min_order_amount: Number(e.target.value) })}
                />
              </div>
              {form.discount_type === "percent" ? (
                <div className="space-y-1.5">
                  <Label>Giảm tối đa (VND)</Label>
                  <Input
                    type="number"
                    min={0}
                    value={form.max_discount}
                    onChange={(e) => setForm({ ...form, max_discount: e.target.value })}
                    placeholder="Không giới hạn"
                  />
                </div>
              ) : null}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Tổng lượt dùng</Label>
                <Input
                  value={form.usage_limit}
                  onChange={(e) => setForm({ ...form, usage_limit: e.target.value })}
                  placeholder="Không giới hạn"
                />
              </div>
              <div className="space-y-1.5">
                <Label>Lượt / khách</Label>
                <Input
                  value={form.per_user_limit}
                  onChange={(e) => setForm({ ...form, per_user_limit: e.target.value })}
                  placeholder="Không giới hạn"
                />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label>Sản phẩm áp dụng</Label>
              <Select value={form.product_id} onValueChange={(v) => setForm({ ...form, product_id: v })}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Tất cả sản phẩm</SelectItem>
                  {products.map((p) => (
                    <SelectItem key={p.id} value={String(p.id)}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Có hiệu lực từ</Label>
                <Input
                  type="datetime-local"
                  value={form.valid_from}
                  onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Hết hạn</Label>
                <Input
                  type="datetime-local"
                  value={form.valid_until}
                  onChange={(e) => setForm({ ...form, valid_until: e.target.value })}
                />
              </div>
            </div>
            <div className="flex items-center justify-between rounded-lg border p-3">
              <Label>Đang hoạt động</Label>
              <Switch checked={form.is_active} onCheckedChange={(v) => setForm({ ...form, is_active: v })} />
            </div>
          </div>
          <SheetFooter className="border-t p-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Hủy
            </Button>
            <Button onClick={onSave} disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Lưu
            </Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </PageShell>
  );
}
