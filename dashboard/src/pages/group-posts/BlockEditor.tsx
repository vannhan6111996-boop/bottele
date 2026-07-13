import { FlaskConical, ImagePlus, Loader2, Trash2, X } from "lucide-react";
import { useRef, useState, type ClipboardEvent, type DragEvent } from "react";
import { toast } from "sonner";
import api from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { TargetPicker } from "./TargetPicker";
import {
  formatSlotsList,
  type BlockForm,
  type DeleteOption,
  type PendingImage,
  type PostTarget,
  type SavedMessage,
  type SchedulePreset,
  type TelegramAccount,
} from "./types";

const HOUR_OPTIONS = Array.from({ length: 24 }, (_, i) => i);
const MAX_IMAGES = 10;

function errDetail(e: unknown, fallback: string) {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

function collectImageFiles(list: FileList | File[]): File[] {
  return Array.from(list).filter(
    (f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp|gif)$/i.test(f.name),
  );
}

function slotFromHour(h: number) {
  return `${String(h).padStart(2, "0")}:00`;
}

type Props = {
  index: number;
  block: BlockForm;
  accounts: TelegramAccount[];
  deleteOptions: DeleteOption[];
  schedulePresets: SchedulePreset[];
  images: PendingImage[];
  testing: boolean;
  canRemove: boolean;
  onPatch: (patch: Partial<BlockForm>) => void;
  onAddImages: (files: File[]) => void;
  onRemoveImage: (id: string) => void;
  onClearImages: () => void;
  onClearExistingImages: () => void;
  onRemove: () => void;
  onTest: () => void;
};

export function BlockEditor({
  index,
  block,
  accounts,
  deleteOptions,
  schedulePresets,
  images,
  testing,
  canRemove,
  onPatch,
  onAddImages,
  onRemoveImage,
  onClearImages,
  onClearExistingImages,
  onRemove,
  onTest,
}: Props) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [messageRef, setMessageRef] = useState("");
  const [importing, setImporting] = useState(false);
  const [savedMessages, setSavedMessages] = useState<SavedMessage[]>([]);
  const [savedLoading, setSavedLoading] = useState(false);
  const [selectedSavedId, setSelectedSavedId] = useState("");

  const setScheduleMode = (mode: "interval" | "slots") =>
    onPatch({
      schedule_mode: mode,
      daily_limit: mode === "slots" ? block.schedule_slots.length || 6 : block.daily_limit,
    });

  const toggleHour = (h: number) => {
    const slot = slotFromHour(h);
    const has = block.schedule_slots.includes(slot);
    const next = has
      ? block.schedule_slots.filter((s) => s !== slot)
      : [...block.schedule_slots, slot].sort();
    onPatch({ schedule_mode: "slots", schedule_slots: next, daily_limit: next.length });
  };

  const applyPreset = (preset: SchedulePreset) => {
    onPatch({ schedule_mode: "slots", schedule_slots: preset.slots, daily_limit: preset.daily_limit });
    toast.success(`Đã áp dụng: ${preset.label_vi}`);
  };

  const setTargets = (next: PostTarget[]) => onPatch({ group_ids: next });

  const onPasteImages = (e: ClipboardEvent) => {
    const pasted: File[] = [];
    for (const item of e.clipboardData.items) {
      if (item.type.startsWith("image/")) {
        const file = item.getAsFile();
        if (file) pasted.push(file);
      }
    }
    if (!pasted.length) return;
    e.preventDefault();
    onAddImages(pasted);
  };

  const onDropImages = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    onAddImages(collectImageFiles(e.dataTransfer.files));
  };

  const importMessage = async (ref: string) => {
    const trimmed = ref.trim();
    if (!trimmed) return;
    if (!block.account_id) {
      toast.error("Chọn tài khoản cho khối trước");
      return;
    }
    setImporting(true);
    try {
      const r = await api.post("/group-posts/import-message", { ref: trimmed, account_id: block.account_id });
      onPatch({ message_text: r.data.html });
      toast.success("Đã nhập nội dung tin (giữ icon Premium nếu có)");
    } catch (e) {
      toast.error(errDetail(e, "Không lấy được tin nhắn"));
    } finally {
      setImporting(false);
    }
  };

  const loadSavedMessages = async () => {
    if (!block.account_id) {
      toast.error("Chọn tài khoản cho khối trước");
      return;
    }
    setSavedLoading(true);
    try {
      const r = await api.get("/group-posts/saved-messages", { params: { account_id: block.account_id } });
      setSavedMessages(r.data);
    } catch {
      setSavedMessages([]);
      toast.error("Không tải được Saved Messages — kiểm tra đăng nhập Telegram ở Cài đặt");
    } finally {
      setSavedLoading(false);
    }
  };

  const accountValue = block.account_id ? String(block.account_id) : undefined;
  const canTest = Boolean(block.account_id) && (block.message_text.trim() !== "" || images.length > 0) && block.group_ids.length > 0;

  return (
    <div className="rounded-xl border bg-card shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-3">
          <span className="shrink-0 rounded-md bg-primary/10 px-2 py-1 text-xs font-semibold text-primary">
            Khối {index + 1}
          </span>
          <Select value={accountValue} onValueChange={(v) => onPatch({ account_id: Number(v) })}>
            <SelectTrigger className="h-9 w-[min(100%,240px)]">
              <SelectValue placeholder="Chọn tài khoản Telegram" />
            </SelectTrigger>
            <SelectContent>
              {accounts.map((acc) => (
                <SelectItem key={acc.id} value={String(acc.id)} disabled={!acc.connected}>
                  {acc.label || acc.first_name || acc.phone || `#${acc.id}`}
                  {acc.connected ? "" : " (chưa kết nối)"}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            <Switch checked={block.enabled} onCheckedChange={(v) => onPatch({ enabled: v })} />
            {block.enabled ? "Bật" : "Tắt"}
          </label>
          {canRemove ? (
            <Button type="button" size="icon-sm" variant="ghost" onClick={onRemove} aria-label="Xóa khối">
              <Trash2 className="h-4 w-4 text-destructive" />
            </Button>
          ) : null}
        </div>
      </div>

      <Tabs defaultValue="content" className="flex flex-col">
        <div className="px-4 pt-3">
          <TabsList className="w-full">
            <TabsTrigger value="content" className="flex-1">
              Nội dung
            </TabsTrigger>
            <TabsTrigger value="schedule" className="flex-1">
              Lịch &amp; xóa
            </TabsTrigger>
            <TabsTrigger value="targets" className="flex-1">
              Nơi đăng
              {block.group_ids.length > 0 ? (
                <span className="ml-1 rounded bg-primary/15 px-1.5 text-[10px] text-primary tnum">
                  {block.group_ids.length}
                </span>
              ) : null}
            </TabsTrigger>
          </TabsList>
        </div>

        <div className="p-4">
          <TabsContent value="content" className="mt-0 space-y-4" onPaste={onPasteImages}>
            <div className="space-y-2 rounded-lg border bg-muted/20 p-3">
              <Label className="text-xs">Nhập tin từ Telegram</Label>
              <p className="text-xs text-muted-foreground">
                Soạn tin trong Telegram (có icon Premium) rồi dán link tin hoặc ID Saved Messages.
              </p>
              <div className="flex flex-wrap gap-2">
                <Input
                  className="min-w-[180px] flex-1 font-mono text-xs"
                  placeholder="https://t.me/c/123/456 hoặc 789"
                  value={messageRef}
                  onChange={(e) => setMessageRef(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      void importMessage(messageRef);
                    }
                  }}
                />
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => importMessage(messageRef)}
                  disabled={importing || !messageRef.trim()}
                >
                  {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                  Nhập tin
                </Button>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button type="button" variant="outline" size="sm" onClick={loadSavedMessages} disabled={savedLoading}>
                  {savedLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                  Saved Messages
                </Button>
                {savedMessages.length > 0 ? (
                  <>
                    <Select value={selectedSavedId} onValueChange={setSelectedSavedId}>
                      <SelectTrigger className="h-9 w-[min(100%,240px)]">
                        <SelectValue placeholder="Chọn tin mẫu" />
                      </SelectTrigger>
                      <SelectContent>
                        {savedMessages.map((m) => (
                          <SelectItem key={m.id} value={String(m.id)}>
                            {m.has_custom_emoji ? "✨ " : ""}
                            {m.preview || `(tin #${m.id})`}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => selectedSavedId && importMessage(selectedSavedId)}
                      disabled={!selectedSavedId || importing}
                    >
                      Dùng mẫu
                    </Button>
                  </>
                ) : null}
              </div>
            </div>

            <div className="space-y-2">
              <Label>Nội dung bài đăng</Label>
              <Textarea
                rows={7}
                className="font-mono text-xs"
                value={block.message_text}
                onChange={(e) => onPatch({ message_text: e.target.value })}
                placeholder="HTML + tg-emoji, hoặc nhập từ Telegram phía trên"
              />
            </div>

            <div className="space-y-2">
              <Label>
                Ảnh kèm theo ({images.length}/{MAX_IMAGES})
              </Label>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                multiple
                className="hidden"
                onChange={(e) => {
                  const picked = collectImageFiles(e.target.files ?? []);
                  if (picked.length) onAddImages(picked);
                  e.target.value = "";
                }}
              />
              <div
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
                }}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={onDropImages}
                onClick={() => fileInputRef.current?.click()}
                className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-5 text-center transition-colors ${
                  dragOver
                    ? "border-primary bg-primary/5"
                    : "border-muted-foreground/25 hover:border-primary/50 hover:bg-muted/40"
                }`}
              >
                <ImagePlus className="h-6 w-6 text-muted-foreground" />
                <p className="text-sm font-medium">Dán ảnh (Ctrl+V) · kéo thả · hoặc chọn file</p>
                <p className="text-xs text-muted-foreground">Nhiều ảnh → album Telegram · chữ HTML là caption ảnh đầu</p>
              </div>
              {block.id && block.image_count > 0 && images.length === 0 ? (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/20 px-3 py-2">
                  <p className="text-xs text-muted-foreground">
                    Khối đang có {block.image_count} ảnh — dán ảnh mới để thay khi lưu.
                  </p>
                  <Button type="button" variant="ghost" size="sm" onClick={onClearExistingImages}>
                    Xóa ảnh hiện có
                  </Button>
                </div>
              ) : null}
              {images.length > 0 ? (
                <div className="rounded-lg border bg-muted/30 p-3">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <p className="text-sm font-medium">{images.length} ảnh sẵn sàng</p>
                    <Button type="button" variant="ghost" size="sm" onClick={onClearImages}>
                      Xóa tất cả
                    </Button>
                  </div>
                  <div className="grid grid-cols-4 gap-2">
                    {images.map((img) => (
                      <div key={img.id} className="group relative overflow-hidden rounded-md border bg-background">
                        <img src={img.preview} alt="" className="aspect-square w-full object-cover" />
                        <button
                          type="button"
                          className="absolute right-1 top-1 rounded-full bg-background/90 p-0.5 shadow"
                          onClick={() => onRemoveImage(img.id)}
                          aria-label="Xóa ảnh"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
          </TabsContent>

          <TabsContent value="schedule" className="mt-0 space-y-4">
            <div className="space-y-2">
              <Label>Kiểu lịch đăng</Label>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant={block.schedule_mode === "interval" ? "default" : "outline"}
                  onClick={() => setScheduleMode("interval")}
                >
                  Cách nhau (phút)
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={block.schedule_mode === "slots" ? "default" : "outline"}
                  onClick={() => setScheduleMode("slots")}
                >
                  Khung giờ cố định
                </Button>
              </div>
            </div>

            {block.schedule_mode === "interval" ? (
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <Label>Cách nhau (phút)</Label>
                  <Input
                    type="number"
                    min={1}
                    value={block.interval_minutes}
                    onChange={(e) => onPatch({ interval_minutes: Number(e.target.value) })}
                  />
                </div>
                <div className="space-y-2">
                  <Label>Giới hạn / ngày</Label>
                  <Input
                    type="number"
                    min={1}
                    value={block.daily_limit}
                    onChange={(e) => onPatch({ daily_limit: Number(e.target.value) })}
                  />
                </div>
              </div>
            ) : (
              <div className="space-y-3 rounded-lg border bg-muted/20 p-3">
                <div className="space-y-1">
                  <Label>Giờ đăng (múi giờ Việt Nam)</Label>
                  <p className="text-xs text-muted-foreground">
                    Chọn các giờ trong ngày — mỗi khung đăng 1 lần. Đã chọn:{" "}
                    <span className="font-medium text-foreground">
                      {block.schedule_slots.length ? formatSlotsList(block.schedule_slots) : "chưa chọn"}
                    </span>{" "}
                    ({block.schedule_slots.length} lần/ngày)
                  </p>
                </div>
                {schedulePresets.map((preset) => (
                  <div key={preset.id} className="rounded-md border bg-background p-2.5">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <p className="text-sm font-medium">{preset.label_vi}</p>
                        <p className="text-xs text-muted-foreground">{preset.description_vi}</p>
                        <p className="text-xs text-primary">{formatSlotsList(preset.slots)}</p>
                      </div>
                      <Button type="button" size="sm" variant="secondary" onClick={() => applyPreset(preset)}>
                        Dùng gợi ý
                      </Button>
                    </div>
                  </div>
                ))}
                <div className="grid grid-cols-6 gap-1.5 sm:grid-cols-8">
                  {HOUR_OPTIONS.map((h) => {
                    const slot = slotFromHour(h);
                    const active = block.schedule_slots.includes(slot);
                    return (
                      <Button
                        key={h}
                        type="button"
                        size="sm"
                        variant={active ? "default" : "outline"}
                        className="h-8 px-0 text-xs"
                        onClick={() => toggleHour(h)}
                      >
                        {h}h
                      </Button>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="space-y-2">
              <Label>Tự xóa tin sau</Label>
              <Select
                value={String(block.delete_after_hours)}
                onValueChange={(v) => onPatch({ delete_after_hours: Number(v) })}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {deleteOptions.map((o) => (
                    <SelectItem key={o.hours} value={String(o.hours)}>
                      {o.label_vi}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </TabsContent>

          <TabsContent value="targets" className="mt-0">
            <TargetPicker accountId={block.account_id} value={block.group_ids} onChange={setTargets} />
          </TabsContent>
        </div>

        <div className="flex justify-end border-t px-4 py-3">
          <Button type="button" variant="outline" size="sm" onClick={onTest} disabled={testing || !canTest}>
            {testing ? <Loader2 className="h-4 w-4 animate-spin" /> : <FlaskConical className="h-4 w-4" />}
            Đăng thử (xóa sau 1p)
          </Button>
        </div>
      </Tabs>
    </div>
  );
}
