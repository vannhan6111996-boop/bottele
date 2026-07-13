import { useEffect } from "react";
import { useRealtime } from "@/context/RealtimeContext";

/** Refetch when backend publishes invalidate for any of the given scopes. */
export function useRealtimeInvalidation(scopes: string[], onInvalidate: () => void) {
  const { subscribe } = useRealtime();
  const key = scopes.join(",");

  useEffect(() => {
    return subscribe(scopes, onInvalidate);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- scopes joined as stable key
  }, [key, subscribe, onInvalidate]);
}
