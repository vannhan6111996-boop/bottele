import { Receipt, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import api, { formatVnd } from "@/api/client";
import {
  PageShell,
  SectionCard,
  EmptyState,
  PaginationBar,
  StatusBadge,
  TableSkeleton,
} from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type Txn = {
  id: number;
  sepay_id: number;
  order_id: number | null;
  order_code: string | null;
  expected_amount: number | null;
  amount: number;
  amount_mismatch: boolean;
  gateway: string | null;
  content: string;
  created_at: string;
};

const PAGE_SIZE = 50;

export default function SepayTransactionsPage() {
  const [items, setItems] = useState<Txn[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [unmatchedOnly, setUnmatchedOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    const params: Record<string, string | number | boolean> = { page, limit: PAGE_SIZE };
    if (unmatchedOnly) params.unmatched = true;
    setLoading(true);
    api
      .get("/sepay-transactions", { params })
      .then((r) => {
        setItems(r.data.items);
        setTotal(r.data.total);
      })
      .finally(() => setLoading(false));
  }, [page, unmatchedOnly]);

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["sepay"], load);

  return (
    <PageShell
      title="Giao dịch SePay"
      actions={
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <Switch
              id="unmatched"
              checked={unmatchedOnly}
              onCheckedChange={(v) => {
                setUnmatchedOnly(v);
                setPage(1);
              }}
            />
            <Label htmlFor="unmatched" className="cursor-pointer">
              Chỉ chưa khớp
            </Label>
          </div>
          <Button variant="outline" size="icon-sm" onClick={load} aria-label="Tải lại">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      }
    >
      <SectionCard contentPadding={false}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>SePay ID</TableHead>
              <TableHead>Đơn</TableHead>
              <TableHead className="text-right">Số tiền</TableHead>
              <TableHead>Kênh</TableHead>
              <TableHead>Nội dung</TableHead>
              <TableHead>Thời gian</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={6} />
            ) : items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={6} className="p-0">
                  <EmptyState
                    icon={Receipt}
                    title="Không có giao dịch"
                    description={
                      unmatchedOnly
                        ? "Tất cả giao dịch đều đã khớp đơn — không có gì cần đối soát."
                        : "Giao dịch SePay sẽ hiển thị tại đây sau khi webhook nhận được thanh toán."
                    }
                  />
                </TableCell>
              </TableRow>
            ) : (
              items.map((t) => (
                <TableRow key={t.id}>
                  <TableCell className="font-mono text-xs">{t.sepay_id}</TableCell>
                  <TableCell>
                    <div className="flex flex-wrap items-center gap-1">
                      {t.order_code ? (
                        <span className="font-mono text-sm">{t.order_code}</span>
                      ) : (
                        <StatusBadge tone="warning">Chưa khớp</StatusBadge>
                      )}
                      {t.amount_mismatch ? <StatusBadge tone="destructive">Sai tiền</StatusBadge> : null}
                    </div>
                  </TableCell>
                  <TableCell className="text-right text-sm">
                    <span className="tnum">{formatVnd(t.amount)}</span>
                    {t.expected_amount != null && t.amount_mismatch ? (
                      <span className="block text-xs text-muted-foreground tnum">
                        Cần: {formatVnd(t.expected_amount)}
                      </span>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-sm">{t.gateway || "—"}</TableCell>
                  <TableCell className="max-w-[220px] truncate text-xs text-muted-foreground">{t.content}</TableCell>
                  <TableCell className="whitespace-nowrap text-xs text-muted-foreground">
                    {new Date(t.created_at).toLocaleString("vi-VN")}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </SectionCard>

      {!loading && items.length > 0 ? (
        <PaginationBar total={total} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} unit="giao dịch" />
      ) : null}
    </PageShell>
  );
}
