import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import api from "@/api/client";
import { EmojiPicker } from "@/components/EmojiPicker";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

type BotTextItem = {
  key: string;
  label: string;
  group: string;
  placeholders: string;
  default_vi: string;
  default_en: string;
  custom_vi: string;
  custom_en: string;
};

type BotTextsResponse = {
  groups: Array<{ id: string; label: string }>;
  items: BotTextItem[];
};

function insertAtCursor(el: HTMLTextAreaElement | null, text: string, value: string, onChange: (v: string) => void) {
  if (!el) {
    onChange(value + text);
    return;
  }
  const start = el.selectionStart ?? value.length;
  const end = el.selectionEnd ?? value.length;
  const next = value.slice(0, start) + text + value.slice(end);
  onChange(next);
  requestAnimationFrame(() => {
    el.focus();
    const pos = start + text.length;
    el.setSelectionRange(pos, pos);
  });
}

export function BotTextsEditor({ onSaved }: { onSaved?: () => void }) {
  const [groups, setGroups] = useState<BotTextsResponse["groups"]>([]);
  const [items, setItems] = useState<BotTextItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get("/settings/bot-texts")
      .then((r) => {
        const data = r.data as BotTextsResponse;
        setGroups(data.groups);
        setItems(data.items);
        setActiveKey((prev) => prev ?? data.items[0]?.key ?? null);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const updateItem = (key: string, value: string) => {
    setItems((prev) => prev.map((item) => (item.key === key ? { ...item, custom_vi: value } : item)));
  };

  const resetItem = (key: string) => {
    updateItem(key, "");
  };

  const onSave = async () => {
    setSaving(true);
    try {
      const overrides: Record<string, { vi: string; en: string }> = {};
      for (const item of items) {
        if (item.custom_vi.trim()) {
          overrides[item.key] = { vi: item.custom_vi.trim(), en: "" };
        }
      }
      const r = await api.put("/settings/bot-texts", { overrides });
      const data = r.data as BotTextsResponse;
      setItems(data.items);
      toast.success("Đã lưu nội dung bot");
      onSaved?.();
    } catch {
      toast.error("Lưu thất bại");
    } finally {
      setSaving(false);
    }
  };

  const active = items.find((i) => i.key === activeKey) ?? items[0];
  const customValue = active?.custom_vi ?? "";
  const defaultValue = active?.default_vi ?? "";

  if (loading) {
    return <p className="text-sm text-muted-foreground">Đang tải nội dung bot…</p>;
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Tuỳ chỉnh tin nhắn bot (HTML Telegram, chỉ tiếng Việt). Để trống = dùng mặc định.
      </p>

      {groups.map((group) => {
        const groupItems = items.filter((i) => i.group === group.id);
        if (!groupItems.length) return null;
        return (
          <div key={group.id} className="space-y-2">
            <h4 className="text-sm font-semibold">{group.label}</h4>
            <div className="flex flex-wrap gap-2">
              {groupItems.map((item) => (
                <Button
                  key={item.key}
                  type="button"
                  size="sm"
                  variant={activeKey === item.key ? "default" : "outline"}
                  onClick={() => setActiveKey(item.key)}
                >
                  {item.label}
                </Button>
              ))}
            </div>
          </div>
        );
      })}

      {active ? (
        <div className="space-y-3 rounded-lg border p-4">
          <div>
            <p className="font-medium">{active.label}</p>
            {active.placeholders ? (
              <p className="text-xs text-muted-foreground">Biến: {active.placeholders}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label>Nội dung tuỳ chỉnh</Label>
              <div className="flex gap-2">
                <EmojiPicker
                  onPick={(emoji) =>
                    insertAtCursor(textareaRef.current, emoji, customValue, (v) => updateItem(active.key, v))
                  }
                />
                <Button type="button" variant="ghost" size="sm" onClick={() => resetItem(active.key)}>
                  Khôi phục mặc định
                </Button>
              </div>
            </div>
            <Textarea
              ref={textareaRef}
              rows={6}
              className="font-mono text-sm"
              placeholder={defaultValue}
              value={customValue}
              onChange={(e) => updateItem(active.key, e.target.value)}
            />
            <p className="text-xs text-muted-foreground">Mặc định:</p>
            <pre className="max-h-28 overflow-auto rounded border bg-muted/30 p-2 text-xs whitespace-pre-wrap">
              {defaultValue}
            </pre>
          </div>
        </div>
      ) : null}

      <Button onClick={onSave} disabled={saving}>
        {saving ? "Đang lưu…" : "Lưu nội dung bot"}
      </Button>
    </div>
  );
}
