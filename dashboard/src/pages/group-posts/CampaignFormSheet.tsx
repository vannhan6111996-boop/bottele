import { Loader2, Plus, Save } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import api from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { BlockEditor } from "./BlockEditor";
import {
  blockFromCampaign,
  emptyBlock,
  type BlockForm,
  type Campaign,
  type CampaignForm,
  type DeleteOption,
  type PendingImage,
  type SchedulePreset,
  type TelegramAccount,
} from "./types";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editing: Campaign | null;
  accounts: TelegramAccount[];
  deleteOptions: DeleteOption[];
  onSaved: () => void;
};

const MAX_IMAGES = 10;

function errDetail(e: unknown, fallback: string) {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

export function CampaignFormSheet({ open, onOpenChange, editing, accounts, deleteOptions, onSaved }: Props) {
  const [form, setForm] = useState<CampaignForm>({ title: "", blocks: [] });
  const [blockImages, setBlockImages] = useState<Record<string, PendingImage[]>>({});
  const [schedulePresets, setSchedulePresets] = useState<SchedulePreset[]>([]);
  const [testingKey, setTestingKey] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const imageIdRef = useRef(0);

  const defaultAccountId = accounts.find((a) => a.connected)?.id ?? accounts[0]?.id ?? null;

  const revokeAll = (map: Record<string, PendingImage[]>) => {
    Object.values(map).forEach((imgs) => imgs.forEach((img) => URL.revokeObjectURL(img.preview)));
  };

  useEffect(() => {
    if (!open) return;
    setBlockImages((prev) => {
      revokeAll(prev);
      return {};
    });
    api.get("/group-posts/schedule-presets").then((r) => setSchedulePresets(r.data));
    if (editing) {
      const blocks = editing.blocks?.length ? editing.blocks.map(blockFromCampaign) : [emptyBlock(defaultAccountId)];
      setForm({ title: editing.title, blocks });
    } else {
      setForm({ title: "", blocks: [emptyBlock(defaultAccountId)] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, editing]);

  useEffect(() => {
    return () => {
      setBlockImages((prev) => {
        revokeAll(prev);
        return prev;
      });
    };
  }, []);

  const updateBlock = (key: string, patch: Partial<BlockForm>) => {
    setForm((f) => ({
      ...f,
      blocks: f.blocks.map((b) => (b.key === key ? { ...b, ...patch } : b)),
    }));
  };

  const addBlock = () => {
    setForm((f) => ({ ...f, blocks: [...f.blocks, emptyBlock(defaultAccountId)] }));
  };

  const removeBlock = (key: string) => {
    setBlockImages((prev) => {
      (prev[key] ?? []).forEach((img) => URL.revokeObjectURL(img.preview));
      const next = { ...prev };
      delete next[key];
      return next;
    });
    setForm((f) => ({ ...f, blocks: f.blocks.filter((b) => b.key !== key) }));
  };

  const addBlockImages = (key: string, files: File[]) => {
    if (!files.length) {
      toast.error("Chỉ chấp nhận file ảnh");
      return;
    }
    setBlockImages((prev) => {
      const current = prev[key] ?? [];
      const room = MAX_IMAGES - current.length;
      if (room <= 0) {
        toast.error(`Tối đa ${MAX_IMAGES} ảnh mỗi khối`);
        return prev;
      }
      const picked = files.slice(0, room);
      if (picked.length < files.length) {
        toast.error(`Chỉ thêm được ${picked.length} ảnh (tối đa ${MAX_IMAGES})`);
      }
      const added = picked.map((file) => {
        imageIdRef.current += 1;
        return { id: `img-${imageIdRef.current}`, file, preview: URL.createObjectURL(file) };
      });
      return { ...prev, [key]: [...current, ...added] };
    });
  };

  const removeBlockImage = (key: string, id: string) => {
    setBlockImages((prev) => {
      const current = prev[key] ?? [];
      const target = current.find((img) => img.id === id);
      if (target) URL.revokeObjectURL(target.preview);
      return { ...prev, [key]: current.filter((img) => img.id !== id) };
    });
  };

  const clearBlockImages = (key: string) => {
    setBlockImages((prev) => {
      (prev[key] ?? []).forEach((img) => URL.revokeObjectURL(img.preview));
      return { ...prev, [key]: [] };
    });
  };

  const clearExistingImages = async (block: BlockForm) => {
    if (!block.id) return;
    try {
      await api.delete(`/group-posts/blocks/${block.id}/image`);
      updateBlock(block.key, { image_count: 0 });
      toast.success("Đã xóa ảnh hiện có của khối");
    } catch (e) {
      toast.error(errDetail(e, "Không xóa được ảnh"));
    }
  };

  const testBlock = async (block: BlockForm) => {
    const text = block.message_text.trim();
    const imgs = blockImages[block.key] ?? [];
    if (!block.account_id) {
      toast.error("Chọn tài khoản cho khối trước");
      return;
    }
    if (!text && imgs.length === 0) {
      toast.error("Cần nội dung hoặc ảnh bài đăng");
      return;
    }
    if (block.group_ids.length === 0) {
      toast.error("Chọn ít nhất một nơi đăng");
      return;
    }
    setTestingKey(block.key);
    try {
      const fd = new FormData();
      fd.append("message_text", text);
      fd.append("group_ids_json", JSON.stringify(block.group_ids));
      fd.append("delete_after_minutes", "1");
      fd.append("account_id", String(block.account_id));
      if (block.id) fd.append("block_id", String(block.id));
      imgs.forEach((img) => fd.append("images", img.file));
      const r = await api.post("/group-posts/test-post", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(r.data.message || "Đã đăng thử — xóa sau 1 phút");
    } catch (e) {
      toast.error(errDetail(e, "Đăng thử thất bại"));
    } finally {
      setTestingKey(null);
    }
  };

  const buildPayload = () => ({
    title: form.title,
    blocks: form.blocks.map((b) => ({
      id: b.id,
      account_id: b.account_id,
      enabled: b.enabled,
      message_text: b.message_text,
      group_ids: b.group_ids,
      interval_minutes: b.interval_minutes,
      schedule_mode: b.schedule_mode,
      schedule_slots: b.schedule_slots,
      daily_limit: b.daily_limit,
      delete_after_hours: b.delete_after_hours,
    })),
  });

  const uploadBlockImages = async (saved: Campaign) => {
    const prevIds = new Set((editing?.blocks ?? []).map((b) => b.id));
    const newServerBlocks = saved.blocks.filter((b) => !prevIds.has(b.id)).sort((a, b) => a.id - b.id);
    let newIdx = 0;
    for (const block of form.blocks) {
      let serverId = block.id;
      if (!serverId) {
        serverId = newServerBlocks[newIdx]?.id ?? null;
        newIdx += 1;
      }
      const imgs = blockImages[block.key] ?? [];
      if (imgs.length && serverId) {
        const fd = new FormData();
        imgs.forEach((img) => fd.append("images", img.file));
        await api.post(`/group-posts/blocks/${serverId}/image`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        });
      }
    }
  };

  const save = async () => {
    if (!form.title.trim()) {
      toast.error("Nhập tên chiến dịch");
      return;
    }
    if (form.blocks.length === 0) {
      toast.error("Thêm ít nhất một khối tài khoản");
      return;
    }
    for (let i = 0; i < form.blocks.length; i += 1) {
      const b = form.blocks[i];
      if (b.schedule_mode === "slots" && b.schedule_slots.length === 0) {
        toast.error(`Khối ${i + 1}: chọn ít nhất một khung giờ đăng`);
        return;
      }
    }
    setSaving(true);
    try {
      const payload = buildPayload();
      const { data } = editing
        ? await api.put(`/group-posts/campaigns/${editing.id}`, payload)
        : await api.post("/group-posts/campaigns", payload);
      await uploadBlockImages(data as Campaign);
      toast.success(editing ? "Đã cập nhật chiến dịch" : "Đã tạo chiến dịch");
      onOpenChange(false);
      onSaved();
    } catch (e) {
      toast.error(errDetail(e, "Lỗi lưu chiến dịch"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle>{editing ? "Sửa chiến dịch" : "Chiến dịch mới"}</SheetTitle>
          <SheetDescription>
            Mỗi khối là một tài khoản Telegram với nội dung, nhóm và lịch riêng — chạy song song.
          </SheetDescription>
        </SheetHeader>

        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-6">
          <div className="space-y-2">
            <Label>Tên chiến dịch</Label>
            <Input
              value={form.title}
              onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
              placeholder="VD: Khuyến mãi cuối tuần"
            />
          </div>

          {accounts.length === 0 ? (
            <p className="rounded-lg border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
              Chưa có tài khoản Telegram nào. Thêm tài khoản tại Cài đặt → Telegram cá nhân trước.
            </p>
          ) : null}

          {form.blocks.map((block, index) => (
            <BlockEditor
              key={block.key}
              index={index}
              block={block}
              accounts={accounts}
              deleteOptions={deleteOptions}
              schedulePresets={schedulePresets}
              images={blockImages[block.key] ?? []}
              testing={testingKey === block.key}
              canRemove={form.blocks.length > 1}
              onPatch={(patch) => updateBlock(block.key, patch)}
              onAddImages={(files) => addBlockImages(block.key, files)}
              onRemoveImage={(id) => removeBlockImage(block.key, id)}
              onClearImages={() => clearBlockImages(block.key)}
              onClearExistingImages={() => clearExistingImages(block)}
              onRemove={() => removeBlock(block.key)}
              onTest={() => testBlock(block)}
            />
          ))}

          <Button type="button" variant="outline" className="w-full" onClick={addBlock}>
            <Plus className="h-4 w-4" />
            Thêm khối tài khoản
          </Button>
        </div>

        <SheetFooter>
          <Button onClick={save} disabled={saving}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Lưu chiến dịch
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}
