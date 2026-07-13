import { CheckCircle2, Download, MoreHorizontal, PackageCheck, RefreshCw, ShoppingCart, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { useAuth } from "@/context/AuthContext";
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
  orderStatus,
  ORDER_STATUS,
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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type Order = {
  id: number;
  code: string;
  telegram_id: number | null;
  username: string | null;
  product_name: string | null;
  product_description: string | null;
  quantity: number;
  subtotal_amount?: number;
  flash_discount_amount?: number;
  discount_amount?: number;
  flash_sale_applied?: boolean;
  coupon_code?: string | null;
  total_amount: number;
  delivery_details: string | null;
  product_warranty?: string | null;
  paid_at?: string | null;
  delivered_at?: string | null;
  status: string;
  created_at: string;
};

type Paginated = { items: Order[]; total: number; page: number; limit: number };

const PAGE_SIZE = 50;

function fmtDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function deliveryLabel(o: Order): string {
  if (o.delivered_at) return fmtDateTime(o.delivered_at);
  if (o.status === "delivered" && o.paid_at) return fmtDateTime(o.paid_at);
  if (o.status === "paid") return "Chưa giao";
  return "—";
}

export default function OrdersPage() {
  const confirm = useConfirm();
  const { canWrite } = useAuth();
  const [data, setData] = useState<Paginated>({ items: [], total: 0, page: 1, limit: PAGE_SIZE });
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState<Order | null>(null);

  const load = useCallback(() => {
    const params: Record<string, string | number> = { page, limit: PAGE_SIZE };
    if (status !== "all") params.status = status;
    if (q.trim()) params.q = q.trim();
    setLoading(true);
    api
      .get("/orders", { params })
      .then((r) => setData(r.data))
      .finally(() => setLoading(false));
  }, [page, status, q]);

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["orders"], load);

  const markPaid = async (o: Order) => {
    const ok = await confirm({
      title: "Xác nhận đã thanh toán?",
      description: `Đơn ${o.code} sẽ được đánh dấu đã thanh toán và giao hàng tự động cho khách.`,
      confirmLabel: "Xác nhận & giao",
    });
    if (!ok) return;
    try {
      await api.post(`/orders/${o.id}/mark-paid`);
      toast.success("Đã xác nhận thanh toán và giao hàng");
      load();
    } catch {
      toast.error("Không thể xác nhận đơn");
    }
  };

  const redeliver = async (o: Order) => {
    const ok = await confirm({
      title: "Giao lại đơn?",
      description: `Gửi lại nội dung giao hàng của đơn ${o.code} cho khách qua Telegram.`,
      confirmLabel: "Giao lại",
    });
    if (!ok) return;
    await api.post(`/orders/${o.id}/redeliver`);
    toast.success("Đã giao lại");
    load();
  };

  const cancel = async (o: Order) => {
    const ok = await confirm({
      title: "Hủy đơn hàng?",
      description: `Đơn ${o.code} sẽ bị hủy và khách được thông báo qua Telegram. Hành động này không thể hoàn tác.`,
      confirmLabel: "Hủy đơn",
      destructive: true,
    });
    if (!ok) return;
    await api.post(`/orders/${o.id}/cancel`);
    toast.success("Đã hủy — khách được thông báo qua Telegram");
    load();
  };

  const exportCsv = async () => {
    const params: Record<string, string> = {};
    if (status !== "all") params.status = status;
    const r = await api.get("/orders/export.csv", { params, responseType: "blob" });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "orders.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const hasActions = (o: Order) =>
    ["pending", "expired", "paid", "delivered"].includes(o.status);

  return (
    <PageShell
      title="Đơn hàng"
      actions={
        <>
          <Button variant="outline" onClick={exportCsv}>
            <Download className="h-4 w-4" />
            CSV
          </Button>
          <Button variant="outline" size="icon" onClick={load} aria-label="Tải lại">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput
          value={q}
          onChange={setQ}
          onSubmit={() => {
            setPage(1);
            load();
          }}
          placeholder="Mã đơn, ID hoặc @username"
          className="w-full sm:w-72"
        />
        <Select
          value={status}
          onValueChange={(v) => {
            setStatus(v);
            setPage(1);
          }}
        >
          <SelectTrigger className="h-9 w-full sm:w-[160px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Tất cả trạng thái</SelectItem>
            {Object.entries(ORDER_STATUS).map(([k, v]) => (
              <SelectItem key={k} value={k}>
                {v.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <SectionCard contentPadding={false}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Mã đơn</TableHead>
              <TableHead>Khách</TableHead>
              <TableHead>Sản phẩm</TableHead>
              <TableHead className="text-center">SL</TableHead>
              <TableHead className="text-right">Số tiền</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead>Đặt lúc</TableHead>
              <TableHead>Giao lúc</TableHead>
              <TableHead className="w-12" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={9} />
            ) : data.items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={9} className="p-0">
                  <EmptyState
                    icon={ShoppingCart}
                    title="Chưa có đơn hàng"
                    description="Đơn hàng từ bot sẽ xuất hiện ở đây. Thử đổi bộ lọc nếu bạn đang tìm đơn cũ."
                  />
                </TableCell>
              </TableRow>
            ) : (
              data.items.map((o) => {
                const meta = orderStatus(o.status);
                return (
                  <TableRow key={o.id} className="cursor-pointer" onClick={() => setDetail(o)}>
                    <TableCell className="font-mono text-sm">{o.code}</TableCell>
                    <TableCell className="text-sm">
                      <span className="tnum">{o.telegram_id}</span>
                      {o.username ? (
                        <span className="block text-xs text-muted-foreground">@{o.username}</span>
                      ) : null}
                    </TableCell>
                    <TableCell className="max-w-[180px] truncate">{o.product_name}</TableCell>
                    <TableCell className="text-center tnum">{o.quantity}</TableCell>
                    <TableCell className="text-right tnum">
                      {o.status === "pending" ? "—" : formatVnd(o.total_amount)}
                    </TableCell>
                    <TableCell>
                      <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-xs text-muted-foreground tnum">
                      {fmtDateTime(o.created_at)}
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-xs tnum">
                      {o.delivered_at || o.status === "delivered" ? (
                        <span className="text-foreground">{deliveryLabel(o)}</span>
                      ) : o.status === "paid" ? (
                        <span className="text-muted-foreground">Chưa giao</span>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell onClick={(e) => e.stopPropagation()}>
                      {canWrite && hasActions(o) ? (
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" size="icon-sm" aria-label="Thao tác">
                              <MoreHorizontal className="h-4 w-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end">
                            {(o.status === "pending" || o.status === "expired") && (
                              <DropdownMenuItem onClick={() => markPaid(o)}>
                                <CheckCircle2 className="text-success" />
                                Xác nhận thanh toán
                              </DropdownMenuItem>
                            )}
                            {(o.status === "paid" || o.status === "delivered") && (
                              <DropdownMenuItem onClick={() => redeliver(o)}>
                                <PackageCheck />
                                Giao lại
                              </DropdownMenuItem>
                            )}
                            {o.status === "pending" && (
                              <>
                                <DropdownMenuSeparator />
                                <DropdownMenuItem
                                  onClick={() => cancel(o)}
                                  className="text-destructive focus:text-destructive"
                                >
                                  <XCircle />
                                  Hủy đơn
                                </DropdownMenuItem>
                              </>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      ) : null}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </SectionCard>

      {!loading && data.items.length > 0 ? (
        <PaginationBar total={data.total} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} unit="đơn" />
      ) : null}

      <Sheet open={!!detail} onOpenChange={(open) => !open && setDetail(null)}>
        <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-md">
          <SheetHeader>
            <SheetTitle className="font-mono">{detail?.code}</SheetTitle>
            <SheetDescription>Chi tiết đơn hàng</SheetDescription>
          </SheetHeader>
          {detail ? (
            <div className="flex-1 space-y-4 overflow-y-auto p-6 text-sm">
              <div className="flex items-center justify-between">
                <StatusBadge tone={orderStatus(detail.status).tone}>
                  {orderStatus(detail.status).label}
                </StatusBadge>
                <span className="text-base font-semibold tnum">{formatVnd(detail.total_amount)}</span>
              </div>

              <div className="space-y-2 rounded-lg border bg-muted/30 p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Thời gian</p>
                <dl className="space-y-1.5 text-sm">
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Đặt lúc</dt>
                    <dd className="tnum text-right">{fmtDateTime(detail.created_at)}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Thanh toán</dt>
                    <dd className="tnum text-right">{fmtDateTime(detail.paid_at)}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="font-medium text-foreground">Giao hàng</dt>
                    <dd className="tnum text-right font-medium">
                      {detail.delivered_at
                        ? fmtDateTime(detail.delivered_at)
                        : detail.status === "delivered" && detail.paid_at
                          ? fmtDateTime(detail.paid_at)
                          : detail.status === "paid"
                            ? "Chưa giao"
                            : "—"}
                    </dd>
                  </div>
                </dl>
              </div>

              <dl className="space-y-2">
                <div className="flex justify-between gap-4">
                  <dt className="text-muted-foreground">Khách</dt>
                  <dd className="text-right">
                    <span className="font-mono tnum">{detail.telegram_id}</span>
                    {detail.username ? ` · @${detail.username}` : ""}
                  </dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-muted-foreground">Sản phẩm</dt>
                  <dd className="text-right">
                    {detail.product_name} × {detail.quantity}
                  </dd>
                </div>
                {detail.product_warranty ? (
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Bảo hành SP</dt>
                    <dd className="text-right">{detail.product_warranty}</dd>
                  </div>
                ) : null}
                {(detail.subtotal_amount ?? 0) > detail.total_amount ||
                (detail.flash_discount_amount ?? 0) > 0 ||
                (detail.discount_amount ?? 0) > 0 ? (
                  <>
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Tạm tính</dt>
                      <dd className="tnum">{formatVnd(detail.subtotal_amount ?? detail.total_amount)}</dd>
                    </div>
                    {(detail.flash_discount_amount ?? 0) > 0 ? (
                      <div className="flex justify-between gap-4">
                        <dt className="text-muted-foreground">Flash sale</dt>
                        <dd className="tnum text-amber-600 dark:text-amber-400">
                          -{formatVnd(detail.flash_discount_amount ?? 0)}
                        </dd>
                      </div>
                    ) : null}
                    {(detail.discount_amount ?? 0) > 0 ? (
                      <div className="flex justify-between gap-4">
                        <dt className="text-muted-foreground">Mã giảm giá</dt>
                        <dd className="text-right font-mono">
                          {detail.coupon_code} · -{formatVnd(detail.discount_amount ?? 0)}
                        </dd>
                      </div>
                    ) : null}
                  </>
                ) : null}
              </dl>
              <div className="space-y-1.5">
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Nội dung giao hàng
                </p>
                <pre className="max-h-60 overflow-auto whitespace-pre-wrap rounded-lg border bg-muted/40 p-3 font-mono text-xs">
                  {detail.delivery_details || "Chưa có chi tiết giao hàng"}
                </pre>
              </div>
            </div>
          ) : null}
        </SheetContent>
      </Sheet>
    </PageShell>
  );
}
