import { ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import api from "@/api/client";
import {
  PageShell,
  SectionCard,
  EmptyState,
  PaginationBar,
  StatusBadge,
  TableSkeleton,
  type StatusTone,
} from "@/components/shared";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type AbuseLog = {
  id: number;
  telegram_id: number;
  username: string | null;
  action: string;
  violation_level: number;
  ban_seconds: number | null;
  detail: string;
  created_at: string;
};

const actionMeta: Record<string, { label: string; tone: StatusTone }> = {
  temp_ban: { label: "Ban tạm", tone: "warning" },
  perm_ban: { label: "Ban vĩnh viễn", tone: "destructive" },
  blocked_attempt: { label: "Chặn truy cập", tone: "destructive" },
  flood: { label: "Flood", tone: "secondary" },
};

const PAGE_SIZE = 50;

export default function AbuseLogsPage() {
  const [logs, setLogs] = useState<AbuseLog[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const load = useCallback(
    () => {
      setLoading(true);
      return api
        .get("/abuse-logs", { params: { page, limit: PAGE_SIZE } })
        .then((r) => {
          setLogs(r.data.items);
          setTotal(r.data.total);
        })
        .finally(() => setLoading(false));
    },
    [page],
  );

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["abuse_logs"], load);

  return (
    <PageShell title="Chống spam">
      <SectionCard contentPadding={false}>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Thời gian</TableHead>
              <TableHead>Telegram ID</TableHead>
              <TableHead>Người dùng</TableHead>
              <TableHead>Hành động</TableHead>
              <TableHead>Mức</TableHead>
              <TableHead>Thời hạn ban</TableHead>
              <TableHead>Chi tiết</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton cols={7} />
            ) : logs.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={7} className="p-0">
                  <EmptyState
                    icon={ShieldCheck}
                    title="Chưa có vi phạm nào"
                    description="Khi có user bị giới hạn hoặc chặn vì spam, nhật ký sẽ xuất hiện ở đây."
                  />
                </TableCell>
              </TableRow>
            ) : (
              logs.map((log) => {
                const meta = actionMeta[log.action] ?? { label: log.action, tone: "secondary" as StatusTone };
                return (
                  <TableRow key={log.id}>
                    <TableCell className="whitespace-nowrap text-sm text-muted-foreground">
                      {new Date(log.created_at).toLocaleString("vi-VN")}
                    </TableCell>
                    <TableCell className="font-mono text-sm">{log.telegram_id}</TableCell>
                    <TableCell>{log.username ? `@${log.username}` : "—"}</TableCell>
                    <TableCell>
                      <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                    </TableCell>
                    <TableCell>{log.violation_level}</TableCell>
                    <TableCell className="text-sm">
                      {log.ban_seconds == null ? "Vĩnh viễn" : `${log.ban_seconds}s`}
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-sm text-muted-foreground">{log.detail}</TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
        {!loading && total > 0 ? (
          <PaginationBar
            total={total}
            page={page}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
            unit="bản ghi"
            className="border-t px-4 py-3"
          />
        ) : null}
      </SectionCard>
    </PageShell>
  );
}
