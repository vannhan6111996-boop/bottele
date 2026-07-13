import { Check, Loader2, Pencil, Plus, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import api from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { StatusBadge, type StatusTone } from "@/components/shared";

type TelegramAccount = {
  id: number;
  label: string;
  username: string | null;
  first_name: string | null;
  phone: string | null;
  status: string;
  connected: boolean;
  error?: string | null;
};

type Overview = {
  configured: boolean;
  accounts: TelegramAccount[];
};

type Props = {
  onChanged?: () => void;
};

function errDetail(e: unknown, fallback: string) {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

function statusMeta(acc: TelegramAccount): { tone: StatusTone; label: string } {
  if (acc.connected) return { tone: "success", label: "Đã kết nối" };
  if (acc.status === "error") return { tone: "destructive", label: "Lỗi phiên" };
  return { tone: "secondary", label: "Chưa kết nối" };
}

export function TelegramAccountCard({ onChanged }: Props) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);

  const [adding, setAdding] = useState(false);
  const [label, setLabel] = useState("");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [need2fa, setNeed2fa] = useState(false);
  const [sending, setSending] = useState(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editLabel, setEditLabel] = useState("");

  const load = () =>
    api
      .get("/group-posts/accounts")
      .then((r) => setOverview(r.data))
      .finally(() => setLoading(false));

  useEffect(() => {
    load();
  }, []);

  const resetAddForm = () => {
    setLabel("");
    setPhone("");
    setCode("");
    setPassword("");
    setNeed2fa(false);
  };

  const sendCode = async () => {
    if (!phone.trim()) {
      toast.error("Nhập số điện thoại");
      return;
    }
    setSending(true);
    try {
      await api.post("/group-posts/accounts/send-code", { phone, label });
      toast.success("Đã gửi mã OTP qua Telegram");
    } catch (e) {
      toast.error(errDetail(e, "Lỗi gửi mã"));
    } finally {
      setSending(false);
    }
  };

  const verifyCode = async () => {
    setSending(true);
    try {
      const { data } = await api.post("/group-posts/accounts/verify-code", { phone, code });
      if (data.need_password) {
        setNeed2fa(true);
        toast.message("Tài khoản bật 2FA — nhập mật khẩu");
        return;
      }
      toast.success("Đã kết nối tài khoản");
      resetAddForm();
      setAdding(false);
      await load();
      onChanged?.();
    } catch (e) {
      toast.error(errDetail(e, "Mã không đúng"));
    } finally {
      setSending(false);
    }
  };

  const verifyPassword = async () => {
    setSending(true);
    try {
      await api.post("/group-posts/accounts/verify-password", { phone, password });
      toast.success("Đã kết nối tài khoản");
      resetAddForm();
      setAdding(false);
      await load();
      onChanged?.();
    } catch (e) {
      toast.error(errDetail(e, "Sai mật khẩu"));
    } finally {
      setSending(false);
    }
  };

  const saveLabel = async (id: number) => {
    try {
      await api.patch(`/group-posts/accounts/${id}`, { label: editLabel });
      setEditingId(null);
      await load();
      onChanged?.();
    } catch (e) {
      toast.error(errDetail(e, "Không đổi được tên"));
    }
  };

  const logout = async (acc: TelegramAccount) => {
    try {
      await api.delete(`/group-posts/accounts/${acc.id}`);
      toast.success("Đã đăng xuất tài khoản");
      await load();
      onChanged?.();
    } catch (e) {
      toast.error(errDetail(e, "Không đăng xuất được"));
    }
  };

  const configured = overview?.configured ?? false;
  const accounts = overview?.accounts ?? [];

  return (
    <>
      {!loading && !configured && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-100">
          Thêm <code className="rounded bg-black/30 px-1">TELEGRAM_API_ID</code> và{" "}
          <code className="rounded bg-black/30 px-1">TELEGRAM_API_HASH</code> vào file .env (lấy tại{" "}
          <a href="https://my.telegram.org" target="_blank" rel="noreferrer" className="underline">
            my.telegram.org
          </a>
          ), rồi restart API.
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Tài khoản Telegram cá nhân</CardTitle>
          <CardDescription>
            Đăng bài group cần tài khoản Telegram thật (SĐT + OTP). Thêm nhiều tài khoản để đăng song song vào
            nhiều nhóm hơn — mỗi chiến dịch chọn tài khoản riêng cho từng khối.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {loading ? (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Đang tải tài khoản…
            </p>
          ) : (
            <>
              {accounts.length === 0 ? (
                <p className="rounded-lg border border-dashed border-border/60 px-4 py-6 text-center text-sm text-muted-foreground">
                  Chưa có tài khoản nào. Thêm tài khoản đầu tiên bên dưới.
                </p>
              ) : (
                <div className="space-y-2">
                  {accounts.map((acc) => {
                    const meta = statusMeta(acc);
                    const handle = acc.username ? `@${acc.username}` : acc.phone || "—";
                    return (
                      <div
                        key={acc.id}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border/60 bg-muted/30 px-4 py-3"
                      >
                        <div className="min-w-0 flex-1 space-y-1">
                          {editingId === acc.id ? (
                            <div className="flex items-center gap-2">
                              <Input
                                className="h-8 max-w-[200px]"
                                value={editLabel}
                                onChange={(e) => setEditLabel(e.target.value)}
                                placeholder="Tên gợi nhớ"
                                autoFocus
                                onKeyDown={(e) => {
                                  if (e.key === "Enter") void saveLabel(acc.id);
                                  if (e.key === "Escape") setEditingId(null);
                                }}
                              />
                              <Button size="icon-sm" variant="ghost" onClick={() => saveLabel(acc.id)} aria-label="Lưu tên">
                                <Check className="h-4 w-4" />
                              </Button>
                              <Button size="icon-sm" variant="ghost" onClick={() => setEditingId(null)} aria-label="Hủy">
                                <X className="h-4 w-4" />
                              </Button>
                            </div>
                          ) : (
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-medium">{acc.label || acc.first_name || handle}</span>
                              <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                              <button
                                type="button"
                                className="text-muted-foreground transition-colors hover:text-foreground"
                                onClick={() => {
                                  setEditingId(acc.id);
                                  setEditLabel(acc.label || "");
                                }}
                                aria-label="Đổi tên"
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          )}
                          <p className="truncate text-xs text-muted-foreground">
                            {acc.first_name ? `${acc.first_name} · ` : ""}
                            {handle}
                            {acc.error ? ` · ${acc.error}` : ""}
                          </p>
                        </div>
                        <Button variant="outline" size="sm" onClick={() => logout(acc)}>
                          <Trash2 className="h-3.5 w-3.5" />
                          Đăng xuất
                        </Button>
                      </div>
                    );
                  })}
                </div>
              )}

              {adding ? (
                <div className="space-y-4 rounded-lg border border-border/60 p-4">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium">Thêm tài khoản mới</p>
                    <Button
                      size="icon-sm"
                      variant="ghost"
                      onClick={() => {
                        setAdding(false);
                        resetAddForm();
                      }}
                      aria-label="Đóng"
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                  <div className="space-y-2">
                    <Label>Tên gợi nhớ (tùy chọn)</Label>
                    <Input
                      className="max-w-xs"
                      placeholder="VD: Acc bán hàng 1"
                      value={label}
                      onChange={(e) => setLabel(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Số điện thoại</Label>
                    <div className="flex flex-wrap gap-2">
                      <Input
                        className="max-w-xs"
                        placeholder="+84901234567"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                      />
                      <Button variant="outline" onClick={sendCode} disabled={!configured || sending}>
                        {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                        Gửi OTP
                      </Button>
                    </div>
                  </div>
                  {!need2fa ? (
                    <div className="space-y-2">
                      <Label>Mã OTP</Label>
                      <div className="flex flex-wrap gap-2">
                        <Input placeholder="12345" value={code} onChange={(e) => setCode(e.target.value)} />
                        <Button onClick={verifyCode} disabled={sending || !code.trim()}>
                          Xác nhận
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      <Label>Mật khẩu 2FA</Label>
                      <div className="flex flex-wrap gap-2">
                        <Input
                          type="password"
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                        />
                        <Button onClick={verifyPassword} disabled={sending || !password}>
                          Xác nhận 2FA
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <Button variant="outline" onClick={() => setAdding(true)} disabled={!configured}>
                  <Plus className="h-4 w-4" />
                  Thêm tài khoản
                </Button>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </>
  );
}
