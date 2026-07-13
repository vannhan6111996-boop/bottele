import { ImagePlus, Loader2, MessageSquare, Send, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ClipboardEvent, type DragEvent } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { toast } from "sonner";
import api from "@/api/client";
import { PageShell, SectionCard, EmptyState, PaginationBar, StatusBadge, type StatusTone } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";

type Broadcast = {
  id: number;
  message: string;
  status: string;
  sent_count: number;
  image_count?: number;
  created_at: string;
};

type PendingImage = {
  id: string;
  file: File;
  preview: string;
};

const MAX_IMAGES = 10;
const PAGE_SIZE = 50;

const statusMeta: Record<string, { label: string; tone: StatusTone }> = {
  completed: { label: "Hoàn tất", tone: "success" },
  sending: { label: "Đang gửi", tone: "warning" },
  draft: { label: "Chờ gửi", tone: "secondary" },
  failed: { label: "Lỗi", tone: "destructive" },
};

function collectImageFiles(list: FileList | File[]): File[] {
  return Array.from(list).filter(
    (f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp|gif)$/i.test(f.name),
  );
}

export default function BroadcastPage() {
  const [items, setItems] = useState<Broadcast[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [message, setMessage] = useState("");
  const [images, setImages] = useState<PendingImage[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [sending, setSending] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageIdRef = useRef(0);

  const load = useCallback(
    () =>
      api.get("/broadcasts", { params: { page, limit: PAGE_SIZE } }).then((r) => {
        setItems(r.data.items);
        setTotal(r.data.total);
      }),
    [page],
  );

  useEffect(() => {
    load();
  }, [load]);

  useRealtimeInvalidation(["broadcast"], load);

  useEffect(() => {
    return () => {
      images.forEach((img) => URL.revokeObjectURL(img.preview));
    };
  }, [images]);

  const addImages = (files: File[]) => {
    if (!files.length) {
      toast.error("Chỉ chấp nhận file ảnh");
      return;
    }
    setImages((prev) => {
      const room = MAX_IMAGES - prev.length;
      if (room <= 0) {
        toast.error(`Tối đa ${MAX_IMAGES} ảnh mỗi lần gửi`);
        return prev;
      }
      const picked = files.slice(0, room);
      if (picked.length < files.length) {
        toast.error(`Chỉ thêm được ${picked.length} ảnh (tối đa ${MAX_IMAGES})`);
      }
      const next = picked.map((file) => {
        imageIdRef.current += 1;
        return {
          id: `img-${imageIdRef.current}`,
          file,
          preview: URL.createObjectURL(file),
        };
      });
      return [...prev, ...next];
    });
  };

  const removeImage = (id: string) => {
    setImages((prev) => {
      const target = prev.find((img) => img.id === id);
      if (target) URL.revokeObjectURL(target.preview);
      return prev.filter((img) => img.id !== id);
    });
  };

  const clearImages = () => {
    setImages((prev) => {
      prev.forEach((img) => URL.revokeObjectURL(img.preview));
      return [];
    });
  };

  const onPaste = (e: ClipboardEvent) => {
    const pasted: File[] = [];
    for (const item of e.clipboardData.items) {
      if (item.type.startsWith("image/")) {
        const file = item.getAsFile();
        if (file) pasted.push(file);
      }
    }
    if (!pasted.length) return;
    e.preventDefault();
    addImages(pasted);
    toast.success(`Đã dán ${pasted.length} ảnh`);
  };

  const onDropImages = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    addImages(collectImageFiles(e.dataTransfer.files));
  };

  const onSend = async () => {
    const text = message.trim();
    if (!text && images.length === 0) {
      toast.error("Nhập nội dung hoặc dán ít nhất một ảnh");
      return;
    }
    setSending(true);
    try {
      const fd = new FormData();
      fd.append("message", text);
      images.forEach((img) => fd.append("images", img.file));
      await api.post("/broadcasts", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success("Đã xếp lịch gửi broadcast");
      setMessage("");
      clearImages();
      load();
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(detail || "Không gửi được broadcast");
    } finally {
      setSending(false);
    }
  };

  return (
    <PageShell title="Broadcast">
      <div className="grid gap-6 lg:grid-cols-5">
        <SectionCard
          title="Soạn thông báo"
          description="Dán ảnh (Ctrl+V), kéo thả hoặc chọn file · hỗ trợ HTML Telegram"
          icon={MessageSquare}
          className="lg:col-span-2"
        >
          <div className="space-y-3" onPaste={onPaste}>
            <div className="space-y-2">
              <Label htmlFor="broadcast-message">Nội dung</Label>
              <Textarea
                id="broadcast-message"
                rows={6}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Nội dung gửi tới tất cả user… (dán ảnh vào khung bên dưới hoặc Ctrl+V ở đây)"
              />
            </div>

            <div className="space-y-2">
              <Label>Ảnh đính kèm ({images.length}/{MAX_IMAGES})</Label>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                multiple
                className="hidden"
                onChange={(e) => {
                  const picked = collectImageFiles(e.target.files ?? []);
                  if (picked.length) addImages(picked);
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
                className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-6 text-center transition-colors ${
                  dragOver
                    ? "border-primary bg-primary/5"
                    : "border-muted-foreground/25 hover:border-primary/50 hover:bg-muted/40"
                }`}
              >
                <ImagePlus className="h-7 w-7 text-muted-foreground" />
                <p className="text-sm font-medium">Dán ảnh · kéo thả · hoặc bấm chọn</p>
                <p className="text-xs text-muted-foreground">Tối đa {MAX_IMAGES} ảnh · ảnh đầu kèm chữ (caption)</p>
              </div>

              {images.length > 0 ? (
                <div className="rounded-lg border bg-muted/30 p-3">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <p className="text-sm font-medium">{images.length} ảnh sẵn sàng gửi</p>
                    <Button type="button" variant="ghost" size="sm" onClick={clearImages}>
                      Xóa tất cả
                    </Button>
                  </div>
                  <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
                    {images.map((img) => (
                      <div key={img.id} className="group relative overflow-hidden rounded-md border bg-background">
                        <img src={img.preview} alt="" className="aspect-square w-full object-cover" />
                        <button
                          type="button"
                          className="absolute right-1 top-1 rounded-full bg-background/90 p-0.5 opacity-90 shadow hover:opacity-100"
                          onClick={() => removeImage(img.id)}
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

            <Button onClick={onSend} disabled={sending || (!message.trim() && images.length === 0)}>
              {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Gửi cho tất cả user
            </Button>
          </div>
        </SectionCard>

        <SectionCard title="Lịch sử gửi" contentPadding={false} className="lg:col-span-3">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-12">ID</TableHead>
                <TableHead>Nội dung</TableHead>
                <TableHead>Ảnh</TableHead>
                <TableHead>Trạng thái</TableHead>
                <TableHead className="text-right">Đã gửi</TableHead>
                <TableHead>Thời gian</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.length === 0 ? (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={6} className="p-0">
                    <EmptyState
                      icon={Send}
                      title="Chưa có broadcast nào"
                      description="Soạn nội dung bên trái và gửi thông báo đầu tiên tới user của bạn."
                    />
                  </TableCell>
                </TableRow>
              ) : (
                items.map((b) => {
                  const meta = statusMeta[b.status] ?? { label: b.status, tone: "secondary" as StatusTone };
                  const preview = b.message || (b.image_count ? `📷 ${b.image_count} ảnh` : "—");
                  return (
                    <TableRow key={b.id}>
                      <TableCell className="font-mono text-sm text-muted-foreground">{b.id}</TableCell>
                      <TableCell className="max-w-md truncate">{preview}</TableCell>
                      <TableCell className="tnum text-sm text-muted-foreground">{b.image_count ?? 0}</TableCell>
                      <TableCell>
                        <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                      </TableCell>
                      <TableCell className="text-right tnum">{b.sent_count}</TableCell>
                      <TableCell className="whitespace-nowrap text-sm text-muted-foreground">
                        {new Date(b.created_at).toLocaleString("vi-VN")}
                      </TableCell>
                    </TableRow>
                  );
                })
              )}
            </TableBody>
          </Table>
          {total > 0 ? (
            <PaginationBar
              total={total}
              page={page}
              pageSize={PAGE_SIZE}
              onPageChange={setPage}
              unit="broadcast"
              className="border-t px-4 py-3"
            />
          ) : null}
        </SectionCard>
      </div>
    </PageShell>
  );
}
