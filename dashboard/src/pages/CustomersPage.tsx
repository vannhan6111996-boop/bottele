import { Ban, ShieldCheck, Users } from "lucide-react";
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
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { orderStatus } from "@/components/shared";

type Customer = {
  id: number;
  telegram_id: number;
  username: string | null;
  language: string;
  is_blocked: boolean;
  total_spent: number;
};

type CustomerDetail = Customer & {
  orders: Array<{ code: string; product_name: string | null; total_amount: number; status: string; created_at: string }>;
};

const PAGE_SIZE = 50;

export default function CustomersPage() {
  const confirm = useConfirm();
  const [items, setItems] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState<CustomerDetail | null>(null);

  const load = useCallback(() => {
    const params: Record<string, string | number> = { page, limit: PAGE_SIZE };
    if (q.trim()) params.q = q.trim();
    setLoading(true);
    api
      .get("/customers", { params })
      .then((r) => {
        setItems(r.data.items);
        setTotal(r.data.total);
      })
      .finally(() => setLoading(false));
  }, [page, q]);

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["customers", "orders"], load);

  const openDetail = async (id: number) => {
    const { data } = await api.get(`/customers/${id}`);
    setDetail(data);
  };

  const toggleBlock = async (c: Customer) => {
    if (!c.is_blocked) {
      const ok = await confirm({
        title: "Chặn khách hàng?",
        description: `Khách ${c.username ? `@${c.username}` : c.telegram_id} sẽ không thể đặt đơn qua bot cho đến khi được bỏ chặn.`,
        confirmLabel: "Chặn",
        destructive: true,
      });
      if (!ok) return;
    }
    await api.post(`/customers/${c.id}/${c.is_blocked ? "unblock" : "block"}`);
    toast.success(c.is_blocked ? "Đã bỏ chặn" : "Đã chặn khách hàng");
    load();
    if (detail?.id === c.id) openDetail(c.id);
  };

  return (
    <PageShell
      title="Khách hàng"
      actions={
        <SearchInput
          value={q}
          onChange={setQ}
          onSubmit={() => setPage(1)}
          placeholder="ID hoặc @username"
          className="w-full sm:w-64"
        />
      }
    >
      <SectionCard contentPadding={false}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Telegram ID</TableHead>
              <TableHead>Username</TableHead>
              <TableHead className="text-right">Chi tiêu</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="w-24" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={5} />
            ) : items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="p-0">
                  <EmptyState
                    icon={Users}
                    title="Không tìm thấy khách hàng"
                    description="Thử từ khóa khác, hoặc khách sẽ xuất hiện sau khi tương tác với bot."
                  />
                </TableCell>
              </TableRow>
            ) : (
              items.map((c) => (
                <TableRow key={c.id} className="cursor-pointer" onClick={() => openDetail(c.id)}>
                  <TableCell className="font-mono text-sm">{c.telegram_id}</TableCell>
                  <TableCell>{c.username ? `@${c.username}` : "—"}</TableCell>
                  <TableCell className="text-right tnum">{formatVnd(c.total_spent)}</TableCell>
                  <TableCell>
                    {c.is_blocked ? (
                      <StatusBadge tone="destructive">Đã chặn</StatusBadge>
                    ) : (
                      <StatusBadge tone="success">Hoạt động</StatusBadge>
                    )}
                  </TableCell>
                  <TableCell onClick={(e) => e.stopPropagation()}>
                    <Button variant="outline" size="sm" onClick={() => toggleBlock(c)}>
                      {c.is_blocked ? (
                        <>
                          <ShieldCheck className="h-4 w-4" />
                          Bỏ chặn
                        </>
                      ) : (
                        <>
                          <Ban className="h-4 w-4" />
                          Chặn
                        </>
                      )}
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </SectionCard>

      {!loading && items.length > 0 ? (
        <PaginationBar total={total} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} unit="khách" />
      ) : null}

      <Sheet open={!!detail} onOpenChange={(open) => !open && setDetail(null)}>
        <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-md">
          <SheetHeader>
            <SheetTitle>Khách {detail?.telegram_id}</SheetTitle>
            <SheetDescription>
              {detail?.username ? `@${detail.username}` : "Không có username"} · Đã chi{" "}
              {detail ? formatVnd(detail.total_spent) : ""}
            </SheetDescription>
          </SheetHeader>
          {detail ? (
            <div className="flex-1 space-y-3 overflow-y-auto p-6">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium">Lịch sử đơn ({detail.orders.length})</p>
                {detail.is_blocked ? <StatusBadge tone="destructive">Đã chặn</StatusBadge> : null}
              </div>
              {detail.orders.length === 0 ? (
                <p className="text-sm text-muted-foreground">Khách chưa có đơn hàng nào.</p>
              ) : (
                <ul className="space-y-2">
                  {detail.orders.map((o) => {
                    const meta = orderStatus(o.status);
                    return (
                      <li key={o.code} className="rounded-lg border p-3 text-sm">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-xs">{o.code}</span>
                          <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                        </div>
                        <p className="mt-1 text-muted-foreground">
                          {o.product_name} · <span className="tnum">{formatVnd(o.total_amount)}</span>
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          ) : null}
        </SheetContent>
      </Sheet>
    </PageShell>
  );
}
