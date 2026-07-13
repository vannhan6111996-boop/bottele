const raw = import.meta.env.BASE_URL || "/";

/** Public path prefix, e.g. `/telebot` */
export const APP_BASE = raw.endsWith("/") ? raw.slice(0, -1) : raw;

/** REST API prefix */
export const API_BASE = `${APP_BASE}/api`;

export function loginPath(): string {
  return `${APP_BASE}/login`;
}

export function wsPath(token: string): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${API_BASE}/ws?token=${encodeURIComponent(token)}`;
}
