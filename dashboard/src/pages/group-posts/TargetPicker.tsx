import { ChevronDown, ChevronRight, Hash, Loader2, RefreshCw, Users2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Link } from "react-router-dom";
import api from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { ScrollArea } from "@/components/ui/scroll-area";
import { SearchInput } from "@/components/shared";
import { cn } from "@/lib/utils";
import { targetKey, type ForumTopic, type PostTarget, type TgGroup } from "./types";

type Props = {
  accountId: number | null;
  value: PostTarget[];
  onChange: (next: PostTarget[]) => void;
};

function kindTone(kind: string): "default" | "secondary" | "outline" {
  if (kind === "channel") return "default";
  if (kind === "supergroup") return "secondary";
  return "outline";
}

export function TargetPicker({ accountId, value, onChange }: Props) {
  const [search, setSearch] = useState("");
  const [groups, setGroups] = useState<TgGroup[]>([]);
  const [loadingGroups, setLoadingGroups] = useState(false);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [topics, setTopics] = useState<Record<number, ForumTopic[]>>({});
  const [loadingTopics, setLoadingTopics] = useState<Set<number>>(new Set());

  const loadGroups = useCallback(() => {
    if (!accountId) {
      setGroups([]);
      return;
    }
    setLoadingGroups(true);
    api
      .get("/group-posts/groups", { params: { account_id: accountId } })
      .then((r) => setGroups(r.data))
      .catch((e: unknown) => {
        setGroups([]);
        const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
        if (detail) toast.error(detail);
      })
      .finally(() => setLoadingGroups(false));
  }, [accountId]);

  useEffect(() => {
    setTopics({});
    setExpanded(new Set());
    loadGroups();
  }, [loadGroups]);

  const loadTopics = async (chatId: number) => {
    if (!accountId || topics[chatId] || loadingTopics.has(chatId)) return;
    setLoadingTopics((prev) => new Set(prev).add(chatId));
    try {
      const r = await api.get(`/group-posts/groups/${chatId}/topics`, { params: { account_id: accountId } });
      setTopics((prev) => ({ ...prev, [chatId]: r.data }));
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof detail === "string" ? detail : "Không tải được chủ đề");
    } finally {
      setLoadingTopics((prev) => {
        const next = new Set(prev);
        next.delete(chatId);
        return next;
      });
    }
  };

  const isSelected = (target: PostTarget) => value.some((t) => targetKey(t) === targetKey(target));

  const toggle = (target: PostTarget) => {
    const key = targetKey(target);
    onChange(isSelected(target) ? value.filter((t) => targetKey(t) !== key) : [...value, target]);
  };

  const toggleExpand = (g: TgGroup) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(g.id)) next.delete(g.id);
      else {
        next.add(g.id);
        void loadTopics(g.id);
      }
      return next;
    });
  };

  const filtered = groups.filter((g) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      g.title.toLowerCase().includes(q) ||
      (g.username || "").toLowerCase().includes(q) ||
      g.kind_label.toLowerCase().includes(q) ||
      String(g.id).includes(q) ||
      (g.link || "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <SearchInput value={search} onChange={setSearch} placeholder="Tìm nhóm, @username, ID…" className="flex-1" />
        <Button
          type="button"
          size="icon-sm"
          variant="ghost"
          onClick={loadGroups}
          disabled={!accountId || loadingGroups}
          aria-label="Tải lại nhóm"
        >
          <RefreshCw className={cn("h-4 w-4", loadingGroups && "animate-spin")} />
        </Button>
        <Badge variant={value.length > 0 ? "default" : "outline"} className="shrink-0">
          {value.length} đã chọn
        </Badge>
      </div>

      <div className="overflow-hidden rounded-lg border">
        <ScrollArea className="h-64">
          {!accountId ? (
            <p className="p-4 text-xs text-muted-foreground">Chọn tài khoản Telegram cho khối này trước.</p>
          ) : loadingGroups ? (
            <p className="flex items-center gap-2 p-4 text-xs text-muted-foreground">
              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Đang tải nhóm…
            </p>
          ) : groups.length === 0 ? (
            <p className="p-4 text-xs text-muted-foreground">
              Chưa tải được nhóm cho tài khoản này. Kiểm tra đăng nhập tại{" "}
              <Link to="/settings" className="text-primary underline">
                Cài đặt
              </Link>
              .
            </p>
          ) : filtered.length === 0 ? (
            <p className="p-4 text-xs text-muted-foreground">Không khớp kết quả tìm kiếm.</p>
          ) : (
            <div className="divide-y divide-border/60">
              {filtered.map((g) => {
                const isForum = Boolean(g.is_forum);
                const open = expanded.has(g.id);
                const list = topics[g.id] || [];
                const isLoading = loadingTopics.has(g.id);
                const groupSelected = isSelected({ chat_id: g.id, topic_id: null });

                return (
                  <div key={g.id}>
                    <div
                      className={cn(
                        "flex items-start gap-2.5 px-3 py-2.5 transition-colors",
                        !isForum && "cursor-pointer hover:bg-muted/50",
                      )}
                      onClick={!isForum ? () => toggle({ chat_id: g.id, topic_id: null, label: g.title }) : undefined}
                    >
                      {isForum ? (
                        <button
                          type="button"
                          className="mt-0.5 shrink-0 rounded p-0.5 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                          onClick={() => toggleExpand(g)}
                          aria-label={open ? "Thu gọn chủ đề" : "Mở chủ đề"}
                        >
                          {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                        </button>
                      ) : (
                        <Checkbox className="mt-0.5 shrink-0" checked={groupSelected} />
                      )}
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Users2 className="h-3.5 w-3.5 shrink-0 text-muted-foreground" strokeWidth={1.75} />
                          <span className="text-sm font-medium">{g.title}</span>
                          <Badge variant={kindTone(g.kind)} className="text-[10px] font-normal">
                            {g.kind_label}
                          </Badge>
                          {isForum ? (
                            <Badge variant="outline" className="text-[10px] font-normal">
                              Có chủ đề
                            </Badge>
                          ) : null}
                        </div>
                        <p className="truncate text-xs text-muted-foreground">
                          {g.username ? `@${g.username}` : `ID: ${g.id}`}
                          {isForum ? " · bấm mũi tên để chọn chủ đề" : ""}
                        </p>
                      </div>
                    </div>

                    {isForum && open ? (
                      <div className="space-y-0.5 bg-muted/20 px-3 pb-2 pl-9">
                        {isLoading ? (
                          <p className="flex items-center gap-1.5 py-1.5 text-xs text-muted-foreground">
                            <Loader2 className="h-3 w-3 animate-spin" />
                            Đang tải chủ đề…
                          </p>
                        ) : list.length === 0 ? (
                          <p className="py-1.5 text-xs text-muted-foreground">Không có chủ đề hoặc không có quyền xem.</p>
                        ) : (
                          list.map((topic) => {
                            const checked = isSelected({ chat_id: g.id, topic_id: topic.id });
                            return (
                              <label
                                key={topic.id}
                                className={cn(
                                  "flex cursor-pointer items-center gap-2.5 rounded-md px-2 py-1.5 text-sm transition-colors hover:bg-muted/60",
                                  topic.closed && "opacity-50",
                                )}
                              >
                                <Checkbox
                                  checked={checked}
                                  disabled={topic.closed}
                                  onCheckedChange={() =>
                                    toggle({ chat_id: g.id, topic_id: topic.id, label: `${g.title} › ${topic.title}` })
                                  }
                                />
                                <Hash className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                                <span className="min-w-0 flex-1 truncate">
                                  {topic.title}
                                  {topic.closed ? <span className="ml-1 text-xs text-muted-foreground">(đã đóng)</span> : null}
                                </span>
                              </label>
                            );
                          })
                        )}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </ScrollArea>
      </div>

      {value.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {value.map((t) => (
            <Badge key={targetKey(t)} variant="secondary" className="gap-1 font-normal">
              {t.label || String(t.chat_id)}
              <button
                type="button"
                className="text-muted-foreground transition-colors hover:text-foreground"
                onClick={() => toggle(t)}
                aria-label="Bỏ chọn"
              >
                ×
              </button>
            </Badge>
          ))}
        </div>
      ) : null}
    </div>
  );
}
