import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { toast } from "sonner";
import { formatVnd } from "@/api/client";
import { wsPath } from "@/lib/appPath";

type SaleEvent = {
  type: "sale";
  order_id: number;
  code: string;
  product_name: string;
  amount: number;
  quantity: number;
  customer: string;
};

type RealtimeMessage =
  | { type: "connected" | "pong" }
  | SaleEvent
  | { type: "invalidate"; scope: string };

type Listener = () => void;

type RealtimeContextValue = {
  connected: boolean;
  subscribe: (scopes: string[], listener: Listener) => () => void;
};

const RealtimeContext = createContext<RealtimeContextValue | null>(null);

function wsUrl(token: string): string {
  return wsPath(token);
}

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false);
  const listenersRef = useRef<Map<string, Set<Listener>>>(new Map());
  const saleSeenRef = useRef<Set<number>>(new Set());
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptRef = useRef(0);

  const notifyScope = useCallback((scope: string) => {
    const run = (key: string) => {
      listenersRef.current.get(key)?.forEach((fn) => fn());
    };
    run(scope);
    run("all");
  }, []);

  const subscribe = useCallback((scopes: string[], listener: Listener) => {
    for (const scope of scopes) {
      if (!listenersRef.current.has(scope)) {
        listenersRef.current.set(scope, new Set());
      }
      listenersRef.current.get(scope)!.add(listener);
    }
    return () => {
      for (const scope of scopes) {
        listenersRef.current.get(scope)?.delete(listener);
      }
    };
  }, []);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;

    const connect = () => {
      const token = localStorage.getItem("token");
      if (!token || closed) return;

      ws = new WebSocket(wsUrl(token));

      ws.onopen = () => {
        attemptRef.current = 0;
        setConnected(true);
      };

      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data) as RealtimeMessage;
          if (data.type === "connected" || data.type === "pong") return;

          if (data.type === "sale" && "order_id" in data) {
            if (saleSeenRef.current.has(data.order_id)) return;
            saleSeenRef.current.add(data.order_id);
            if (saleSeenRef.current.size > 200) {
              const first = saleSeenRef.current.values().next().value;
              if (first !== undefined) saleSeenRef.current.delete(first);
            }
            toast.success(`Đơn mới ${data.code}`, {
              description: `${data.product_name} ×${data.quantity} · ${formatVnd(data.amount)} · ${data.customer}`,
              duration: 8000,
            });
            notifyScope("orders");
            notifyScope("stats");
            notifyScope("sepay");
            return;
          }

          if (data.type === "invalidate" && data.scope) {
            notifyScope(data.scope);
          }
        } catch {
          /* ignore */
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (closed) return;
        const delay = Math.min(30000, 1000 * 2 ** attemptRef.current);
        attemptRef.current += 1;
        reconnectRef.current = setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    const ping = setInterval(() => {
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send("ping");
      }
    }, 25000);

    return () => {
      closed = true;
      clearInterval(ping);
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      ws?.close();
    };
  }, [notifyScope]);

  const value = useMemo(() => ({ connected, subscribe }), [connected, subscribe]);

  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

export function useRealtime() {
  const ctx = useContext(RealtimeContext);
  if (!ctx) throw new Error("useRealtime must be used within RealtimeProvider");
  return ctx;
}
