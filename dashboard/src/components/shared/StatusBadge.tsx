import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type StatusTone = "default" | "secondary" | "destructive" | "success" | "warning" | "outline";

const dotClass: Record<StatusTone, string> = {
  default: "bg-primary",
  secondary: "bg-muted-foreground",
  destructive: "bg-destructive",
  success: "bg-success",
  warning: "bg-warning",
  outline: "bg-muted-foreground",
};

export function StatusBadge({
  tone = "default",
  children,
  dot = true,
  className,
}: {
  tone?: StatusTone;
  children: React.ReactNode;
  dot?: boolean;
  className?: string;
}) {
  return (
    <Badge variant={tone} className={className}>
      {dot ? <span className={cn("h-1.5 w-1.5 rounded-full", dotClass[tone])} /> : null}
      {children}
    </Badge>
  );
}

type StatusMeta = { label: string; tone: StatusTone };

export const ORDER_STATUS: Record<string, StatusMeta> = {
  pending: { label: "Chờ thanh toán", tone: "warning" },
  paid: { label: "Đã thanh toán", tone: "default" },
  delivered: { label: "Đã giao", tone: "success" },
  expired: { label: "Hết hạn", tone: "secondary" },
  canceled: { label: "Đã hủy", tone: "destructive" },
};

export const CAMPAIGN_STATUS: Record<string, StatusMeta> = {
  draft: { label: "Nháp", tone: "outline" },
  running: { label: "Đang chạy", tone: "success" },
  paused: { label: "Tạm dừng", tone: "warning" },
  stopped: { label: "Đã dừng", tone: "secondary" },
};

export function orderStatus(status: string): StatusMeta {
  return ORDER_STATUS[status] ?? { label: status, tone: "secondary" };
}

export function campaignStatus(status: string): StatusMeta {
  return CAMPAIGN_STATUS[status] ?? { label: status, tone: "secondary" };
}
