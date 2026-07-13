import { Cpu, HardDrive, MemoryStick, RefreshCw, Server } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import api from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

const POLL_MS = 30_000;
const DEFER_MS = 300;

type ContainerStat = {
  name: string;
  cpu_percent: number;
  memory_usage: string;
  memory_percent: number;
};

type SystemResources = {
  available: boolean;
  host_metrics: boolean;
  hostname: string;
  cpu_count: number;
  cpu_percent: number;
  load_avg: number[];
  memory_total_bytes: number;
  memory_used_bytes: number;
  memory_percent: number;
  disk_total_bytes: number;
  disk_used_bytes: number;
  disk_percent: number;
  containers: ContainerStat[];
  updated_at: string;
};

function formatBytes(bytes: number): string {
  if (bytes >= 1_073_741_824) return `${(bytes / 1_073_741_824).toFixed(1)} GB`;
  if (bytes >= 1_048_576) return `${(bytes / 1_048_576).toFixed(0)} MB`;
  return `${(bytes / 1024).toFixed(0)} KB`;
}

function barColor(percent: number): string {
  if (percent >= 85) return "bg-destructive";
  if (percent >= 70) return "bg-amber-500";
  return "bg-primary";
}

function UsageBar({
  label,
  used,
  total,
  percent,
  icon: Icon,
}: {
  label: string;
  used: number;
  total: number;
  percent: number;
  icon: React.ElementType;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="flex items-center gap-2 font-medium">
          <Icon className="h-4 w-4 text-muted-foreground" />
          {label}
        </span>
        <span className="text-muted-foreground">
          {formatBytes(used)} / {formatBytes(total)} ({percent}%)
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor(percent)}`}
          style={{ width: `${Math.min(100, percent)}%` }}
        />
      </div>
    </div>
  );
}

export function VpsResourcesCard() {
  const [data, setData] = useState<SystemResources | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    api
      .get("/system/resources")
      .then((r) => setData(r.data))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const defer = window.setTimeout(load, DEFER_MS);
    const id = window.setInterval(load, POLL_MS);
    return () => {
      window.clearTimeout(defer);
      window.clearInterval(id);
    };
  }, [load]);

  if (loading && !data) {
    return <Skeleton className="h-40 w-full" />;
  }

  if (!data?.available) {
    return (
      <Card className="border-border/60 shadow-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Server className="h-5 w-5" />
            Tài nguyên VPS
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">Chưa đọc được số liệu máy chủ.</p>
        </CardContent>
      </Card>
    );
  }

  const updated = new Date(data.updated_at).toLocaleTimeString("vi-VN");

  return (
    <Card className="border-border/60 shadow-sm">
      <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
        <div className="space-y-2">
          <CardTitle className="flex flex-wrap items-center gap-2 text-lg">
            <Server className="h-5 w-5" />
            Tài nguyên VPS
            <Badge variant="outline" className="font-normal text-xs">
              Tự làm mới · 30s
            </Badge>
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            {data.hostname} · cập nhật {updated}
          </p>
        </div>
        <Button variant="outline" size="icon" onClick={() => { setLoading(true); load(); }} disabled={loading}>
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          <UsageBar
            label="RAM đang dùng"
            used={data.memory_used_bytes}
            total={data.memory_total_bytes}
            percent={data.memory_percent}
            icon={MemoryStick}
          />
          <UsageBar
            label="Ổ đĩa đang dùng"
            used={data.disk_used_bytes}
            total={data.disk_total_bytes}
            percent={data.disk_percent}
            icon={HardDrive}
          />
          <div className="space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2 font-medium">
                <Cpu className="h-4 w-4 text-muted-foreground" />
                CPU đang dùng
              </span>
              <span className="text-muted-foreground">
                {data.cpu_percent}% · load {data.load_avg.map((v) => v.toFixed(2)).join(" / ")}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-muted">
              <div
                className={`h-full rounded-full transition-all duration-500 ${barColor(data.cpu_percent)}`}
                style={{ width: `${Math.min(100, data.cpu_percent)}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              {data.cpu_count} lõi · load 1m / 5m / 15m
            </p>
          </div>
        </div>

        {data.containers.length > 0 ? (
          <div className="space-y-2">
            <p className="text-sm font-medium">Container Docker</p>
            <div className="flex flex-wrap gap-2">
              {data.containers.map((c) => (
                <Badge key={c.name} variant="outline" className="font-normal">
                  {c.name}: CPU {c.cpu_percent}% · RAM {c.memory_usage} ({c.memory_percent}%)
                </Badge>
              ))}
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
