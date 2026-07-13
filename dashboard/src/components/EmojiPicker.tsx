import { useState } from "react";
import { Button } from "@/components/ui/button";

const EMOJI_GROUPS: { label: string; items: string[] }[] = [
  {
    label: "Phổ biến",
    items: ["✅", "❌", "⚠️", "📌", "🔔", "💬", "📩", "⏰", "🎁", "📋", "⌨️", "⬅️", "🔄"],
  },
  {
    label: "Mua hàng",
    items: ["🛒", "💳", "💵", "📦", "📊", "🛡️", "📖", "✏️", "❞"],
  },
  {
    label: "Menu",
    items: ["👤", "🧿", "🌐", "🇻🇳", "🇬🇧", "⛔", "📖"],
  },
];

type Props = {
  onPick: (emoji: string) => void;
};

export function EmojiPicker({ onPick }: Props) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <Button type="button" variant="outline" size="sm" onClick={() => setOpen((v) => !v)}>
        😀 Chèn icon
      </Button>
      {open ? (
        <div className="absolute right-0 z-20 mt-1 w-64 rounded-lg border bg-popover p-2 shadow-md">
          {EMOJI_GROUPS.map((g) => (
            <div key={g.label} className="mb-2 last:mb-0">
              <p className="mb-1 text-xs text-muted-foreground">{g.label}</p>
              <div className="flex flex-wrap gap-1">
                {g.items.map((emoji) => (
                  <button
                    key={emoji}
                    type="button"
                    className="rounded px-1.5 py-0.5 text-lg hover:bg-muted"
                    onClick={() => {
                      onPick(emoji);
                      setOpen(false);
                    }}
                  >
                    {emoji}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
