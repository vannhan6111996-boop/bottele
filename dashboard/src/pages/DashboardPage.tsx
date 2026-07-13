import { BarChart3, DollarSign, Package, ShoppingCart, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { formatVndFull } from "@/api/client";
import { useTheme } from "@/context/ThemeContext";
import { VpsResourcesCard } from "@/components/VpsResourcesCard";
import { PageShell, SectionCard, StatCard, EmptyState } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type Stats = {
  revenue_today: number;
  revenue_month: number;
  total_orders: number;
  total_users: number;
  revenue_chart?: { date: string; revenue: number }[];
  top_products?: { name: string; orders: number; revenue: number }[];
};

function useChartColors() {
  const { resolvedTheme } = useTheme();
  return useMemo(() => {
    if (typeof window === "undefined") return { primary: "221 76% 60%", border: "222 16% 18%", muted: "220 12% 62%", card: "222 22% 11%", foreground: "210 20% 96%" };
    const s = getComputedStyle(document.documentElement);
    const v = (n: string) => s.getPropertyValue(n).trim();
    return {
      primary: v("--primary"),
      border: v("--border"),
      muted: v("--muted-foreground"),
      card: v("--card"),
      foreground: v("--foreground"),
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resolvedTheme]);
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const c = useChartColors();

  const load = useCallback(() => {
    api
      .get("/stats")
      .then((r) => setStats(r.data))
      .catch(() => setStats(null))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["stats", "orders"], load);

  const chartData = useMemo(
    () => (stats?.revenue_chart?.length ? stats.revenue_chart : []),
    [stats?.revenue_chart],
  );

  return (
    <PageShell title="Tổng quan">
      <VpsResourcesCard />

      {loading && !stats ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-[104px] rounded-xl" />
          ))}
        </div>
      ) : stats ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            title="Doanh thu hôm nay"
            value={formatVndFull(stats.revenue_today)}
            icon={DollarSign}
          />
          <StatCard
            title="Doanh thu tháng"
            value={formatVndFull(stats.revenue_month)}
            icon={BarChart3}
          />
          <StatCard title="Tổng đơn" value={String(stats.total_orders)} icon={ShoppingCart} />
          <StatCard title="Khách hàng" value={String(stats.total_users)} icon={Users} />
        </div>
      ) : (
        <SectionCard>
          <p className="text-sm text-muted-foreground">Không tải được thống kê. Thử tải lại trang.</p>
        </SectionCard>
      )}

      <SectionCard title="Doanh thu 30 ngày">
        <div className="h-[300px] w-full">
          {loading && !stats ? (
            <Skeleton className="h-full w-full" />
          ) : chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={`hsl(${c.border})`} vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fill: `hsl(${c.muted})`, fontSize: 11 }}
                  tickLine={false}
                  axisLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fill: `hsl(${c.muted})`, fontSize: 11 }}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(v) =>
                    v >= 1_000_000
                      ? `${Math.round(v / 1_000_000)} tr`
                      : v >= 1_000
                        ? `${Math.round(v / 1_000)} k`
                        : String(v)
                  }
                  width={52}
                />
                <Tooltip
                  cursor={{ fill: `hsl(${c.primary} / 0.08)` }}
                  contentStyle={{
                    background: `hsl(${c.card})`,
                    border: `1px solid hsl(${c.border})`,
                    borderRadius: "10px",
                    color: `hsl(${c.foreground})`,
                    fontSize: "12px",
                  }}
                  formatter={(v: number) => [formatVndFull(v), "Doanh thu"]}
                  labelFormatter={(l) => `Ngày ${l}`}
                />
                <Bar dataKey="revenue" fill={`hsl(${c.primary})`} radius={[6, 6, 0, 0]} maxBarSize={32} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
              Chưa có dữ liệu doanh thu
            </div>
          )}
        </div>
      </SectionCard>

      <SectionCard title="Top sản phẩm" contentPadding={false}>
        {loading && !stats ? (
          <div className="p-5">
            <Skeleton className="h-32 w-full" />
          </div>
        ) : stats?.top_products?.length ? (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Sản phẩm</TableHead>
                <TableHead className="text-right">Đơn</TableHead>
                <TableHead className="text-right">Doanh thu</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {stats.top_products.map((p) => (
                <TableRow key={p.name}>
                  <TableCell className="font-medium">{p.name}</TableCell>
                  <TableCell className="text-right tnum">{p.orders}</TableCell>
                  <TableCell className="text-right tnum">{formatVndFull(p.revenue)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <EmptyState icon={Package} title="Chưa có dữ liệu" description="Top sản phẩm sẽ xuất hiện sau khi có đơn đã giao." />
        )}
      </SectionCard>
    </PageShell>
  );
}
