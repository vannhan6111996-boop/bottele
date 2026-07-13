import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Minimize2, Smartphone } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  InteractiveTelegramPhone,
  PHONE_HEIGHT,
  PHONE_WIDTH,
  type CatalogProduct,
} from "@/components/InteractiveTelegramPhone";
import type { SimulatorContext } from "@/lib/botSimulator";
import type { PreviewInput } from "@/lib/telegramPreview";

const STORAGE_KEY = "telegram-preview-position";
const MINIMIZED_KEY = "telegram-preview-minimized";
const MINI_SIZE = 52;
const DRAG_THRESHOLD = 8;

type Position = { x: number; y: number };

function loadPosition(): Position {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const p = JSON.parse(raw) as Position;
      if (typeof p.x === "number" && typeof p.y === "number") return p;
    }
  } catch {
    /* ignore */
  }
  return {
    x: Math.max(16, window.innerWidth - PHONE_WIDTH - 24),
    y: 80,
  };
}

function loadMinimized(): boolean {
  try {
    return localStorage.getItem(MINIMIZED_KEY) === "1";
  } catch {
    return false;
  }
}

function clampPosition(x: number, y: number, minimized: boolean): Position {
  const w = minimized ? MINI_SIZE : PHONE_WIDTH;
  const h = minimized ? MINI_SIZE : PHONE_HEIGHT;
  const maxX = Math.max(8, window.innerWidth - w - 8);
  const maxY = Math.max(8, window.innerHeight - h - 8);
  return {
    x: Math.min(maxX, Math.max(8, x)),
    y: Math.min(maxY, Math.max(8, y)),
  };
}

function isInteractiveTarget(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false;
  return Boolean(el.closest("button, input, textarea, a, label, [data-no-drag]"));
}

type Props = {
  draft: PreviewInput;
  draftId: number | null;
  catalog: CatalogProduct[];
  simulator: SimulatorContext | null;
  onRefreshCatalog?: () => void;
};

export function FloatingTelegramPreview({ draft, draftId, catalog, simulator, onRefreshCatalog }: Props) {
  const [minimized, setMinimized] = useState(() =>
    typeof window !== "undefined" ? loadMinimized() : false,
  );
  const [pos, setPos] = useState<Position>(() =>
    typeof window !== "undefined" ? loadPosition() : { x: 100, y: 80 },
  );
  const posRef = useRef(pos);
  posRef.current = pos;
  const minimizedRef = useRef(minimized);
  minimizedRef.current = minimized;

  const pointerRef = useRef<{
    id: number;
    startX: number;
    startY: number;
    ox: number;
    oy: number;
    dragging: boolean;
  } | null>(null);

  useEffect(() => {
    const onResize = () => setPos((p) => clampPosition(p.x, p.y, minimizedRef.current));
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  useEffect(() => {
    setPos((p) => clampPosition(p.x, p.y, minimized));
    localStorage.setItem(MINIMIZED_KEY, minimized ? "1" : "0");
  }, [minimized]);

  const persist = useCallback((p: Position) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(p));
  }, []);

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!minimizedRef.current && isInteractiveTarget(e.target)) return;
    pointerRef.current = {
      id: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      ox: posRef.current.x,
      oy: posRef.current.y,
      dragging: false,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const ptr = pointerRef.current;
    if (!ptr || ptr.id !== e.pointerId) return;
    const dx = e.clientX - ptr.startX;
    const dy = e.clientY - ptr.startY;
    if (!ptr.dragging) {
      if (Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
      ptr.dragging = true;
    }
    e.preventDefault();
    setPos(clampPosition(ptr.ox + dx, ptr.oy + dy, minimizedRef.current));
  };

  const endPointer = (e: React.PointerEvent<HTMLDivElement>) => {
    const ptr = pointerRef.current;
    if (!ptr || ptr.id !== e.pointerId) return;
    if (ptr.dragging) {
      persist(posRef.current);
    } else if (minimizedRef.current) {
      setMinimized(false);
    }
    pointerRef.current = null;
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
  };

  const node = (
    <div
      className="fixed z-[200] touch-none select-none"
      style={{ left: pos.x, top: pos.y }}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endPointer}
      onPointerCancel={endPointer}
    >
      {minimized ? (
        <div
          className="flex h-[52px] w-[52px] cursor-grab items-center justify-center rounded-full border border-border/80 bg-card shadow-lg active:cursor-grabbing"
          title="Kéo để di chuyển · Nhấn để mở"
        >
          <Smartphone className="h-5 w-5 text-primary pointer-events-none" />
        </div>
      ) : (
        <div className="relative cursor-grab active:cursor-grabbing">
          <Button
            type="button"
            variant="secondary"
            size="icon"
            data-no-drag
            className="absolute -left-2 -top-2 z-10 h-7 w-7 rounded-full shadow-md"
            title="Thu nhỏ"
            onClick={() => setMinimized(true)}
          >
            <Minimize2 className="h-3.5 w-3.5" />
          </Button>
          <InteractiveTelegramPhone
            draft={draft}
            draftId={draftId}
            catalog={catalog}
            simulator={simulator}
            onRefreshCatalog={onRefreshCatalog}
          />
        </div>
      )}
    </div>
  );

  return createPortal(node, document.body);
}
