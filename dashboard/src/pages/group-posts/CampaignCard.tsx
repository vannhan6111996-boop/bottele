import { MoreHorizontal, MessageSquareOff, Pause, Pencil, Play, Square, Trash2, UserCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Progress } from "@/components/ui/progress";
import { StatusBadge, campaignStatus } from "@/components/shared";
import { cn } from "@/lib/utils";
import {
  formatNextPost,
  formatSlotsList,
  normalizeTargets,
  type Campaign,
  type CampaignBlock,
} from "./types";

type Props = {
  campaign: Campaign;
  deleteLabel: (hours: number) => string;
  onEdit: (c: Campaign) => void;
  onStart: (id: number) => void;
  onPause: (id: number) => void;
  onResume: (id: number) => void;
  onStop: (c: Campaign) => void;
  onDeleteMessages: (c: Campaign) => void;
  onDelete: (c: Campaign) => void;
};

function BlockRow({
  block,
  deleteLabel,
  active,
}: {
  block: CampaignBlock;
  deleteLabel: (hours: number) => string;
  active: boolean;
}) {
  const targets = normalizeTargets(block.group_ids);
  const accountName = block.account_label || block.account_username || (block.account_id ? `#${block.account_id}` : null);
  const pct = block.daily_limit > 0 ? Math.min(100, Math.round((block.posts_today / block.daily_limit) * 100)) : 0;
  const nextLabel = formatNextPost(block.next_post_at);
  const scheduleText =
    block.schedule_mode === "slots"
      ? `khung giờ ${formatSlotsList(block.schedule_slots || [])} (VN)`
      : `mỗi ${block.interval_minutes} phút`;

  return (
    <div className={cn("rounded-lg border bg-muted/20 px-3 py-2.5", !block.enabled && "opacity-60")}>
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <UserCircle2 className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
          <span className="truncate text-sm font-medium">
            {accountName ?? <span className="text-destructive">Chưa chọn tài khoản</span>}
          </span>
          {!block.enabled ? (
            <span className="shrink-0 rounded bg-muted px-1.5 text-[10px] text-muted-foreground">Tắt</span>
          ) : null}
          {block.account_id && !block.account_connected ? (
            <span className="shrink-0 rounded bg-destructive/15 px-1.5 text-[10px] text-destructive">
              chưa kết nối
            </span>
          ) : null}
        </div>
        <span className="shrink-0 text-xs text-muted-foreground tnum">
          {block.posts_today}/{block.daily_limit}
        </span>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {targets.length} nơi đăng · {scheduleText} · xóa sau {deleteLabel(block.delete_after_hours)}
      </p>
      <div className="mt-1.5">
        <Progress value={pct} />
      </div>
      {nextLabel && active && block.enabled ? (
        <p className="mt-1 text-[11px] text-muted-foreground">đăng tiếp {nextLabel}</p>
      ) : null}
    </div>
  );
}

export function CampaignCard({
  campaign: c,
  deleteLabel,
  onEdit,
  onStart,
  onPause,
  onResume,
  onStop,
  onDeleteMessages,
  onDelete,
}: Props) {
  const meta = campaignStatus(c.status);
  const isRunning = c.status === "running";
  const isPaused = c.status === "paused";
  const active = isRunning || isPaused;
  const blocks = [...(c.blocks ?? [])];

  return (
    <div className="flex flex-col rounded-xl border bg-card p-5 shadow-sm transition-shadow duration-200 hover:shadow-md">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate font-medium tracking-tight">{c.title}</h3>
            <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
          </div>
          <p className="text-xs text-muted-foreground">
            {blocks.length} khối · {c.total_targets} nơi đăng ·{" "}
            {c.pending_messages > 0 ? `${c.pending_messages} tin chờ xóa` : "không có tin chờ xóa"}
          </p>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label="Thao tác">
              <MoreHorizontal className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            {!isRunning ? (
              <DropdownMenuItem onClick={() => onEdit(c)}>
                <Pencil />
                Sửa
              </DropdownMenuItem>
            ) : null}
            {isRunning || isPaused ? (
              <DropdownMenuItem onClick={() => onStop(c)}>
                <Square />
                Dừng &amp; xóa tin
              </DropdownMenuItem>
            ) : null}
            {c.pending_messages > 0 ? (
              <DropdownMenuItem onClick={() => onDeleteMessages(c)}>
                <MessageSquareOff />
                Xóa toàn bộ tin ({c.pending_messages})
              </DropdownMenuItem>
            ) : null}
            <DropdownMenuItem onClick={() => onDelete(c)} className="text-destructive focus:text-destructive">
              <Trash2 />
              Xóa chiến dịch
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      <div className="mt-4 space-y-2">
        {blocks.length === 0 ? (
          <p className="rounded-lg border border-dashed px-3 py-4 text-center text-xs text-muted-foreground">
            Chưa có khối nào — bấm Sửa để thêm tài khoản đăng.
          </p>
        ) : (
          blocks.map((block) => (
            <BlockRow key={block.id} block={block} deleteLabel={deleteLabel} active={active} />
          ))
        )}
      </div>

      <div className="mt-4 flex items-center gap-2 border-t border-border/60 pt-4">
        {isRunning ? (
          <Button variant="outline" size="sm" className="flex-1" onClick={() => onPause(c.id)}>
            <Pause className="h-3.5 w-3.5" />
            Tạm dừng
          </Button>
        ) : isPaused ? (
          <Button size="sm" className="flex-1" onClick={() => onResume(c.id)}>
            <Play className="h-3.5 w-3.5" />
            Tiếp tục
          </Button>
        ) : (
          <Button size="sm" className="flex-1" onClick={() => onStart(c.id)}>
            <Play className="h-3.5 w-3.5" />
            Chạy chiến dịch
          </Button>
        )}
      </div>
    </div>
  );
}
