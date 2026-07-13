import {
  CreditCard,
  Database,
  Download,
  Loader2,
  MessageSquare,
  Save,
  ScrollText,
  Shield,
  Smartphone,
  Upload,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import api from "@/api/client";
import { useTelegramPreview } from "@/context/TelegramPreviewContext";
import { BotTextsEditor } from "@/components/BotTextsEditor";
import { TelegramAccountCard } from "@/components/TelegramAccountCard";
import { PasswordInput } from "@/components/PasswordInput";
import { PageShell, SectionCard } from "@/components/shared";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

const tabs = [
  { id: "bot", label: "Nội dung shop", icon: MessageSquare },
  { id: "bot-texts", label: "Tin nhắn bot", icon: ScrollText },
  { id: "system", label: "Vận hành", icon: CreditCard },
  { id: "telegram", label: "Telegram cá nhân", icon: Smartphone },
  { id: "flood", label: "Chống spam", icon: Shield },
  { id: "security", label: "Bảo mật", icon: Users },
] as const;

type TabId = (typeof tabs)[number]["id"];

type Runtime = {
  bank_account: string;
  bank_code: string;
  bank_account_name: string;
  sepay_configured: boolean;
  order_code_prefix: string;
  note: string;
};

export default function SettingsPage() {
  const { refresh } = useTelegramPreview();
  const [tab, setTab] = useState<TabId>("bot");
  const [loading, setLoading] = useState(false);
  const [runtime, setRuntime] = useState<Runtime | null>(null);
  const [admins, setAdmins] = useState<Array<{ id: number; username: string; role: string }>>([]);
  const [auditLogs, setAuditLogs] = useState<Array<{ admin_username: string; action: string; detail: string; created_at: string }>>([]);
  const [newAdmin, setNewAdmin] = useState({ username: "", password: "", role: "admin" });
  const [passwordForm, setPasswordForm] = useState({ current: "", next: "" });
  const [backupBusy, setBackupBusy] = useState(false);
  const [importConfirm, setImportConfirm] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);
  const [form, setForm] = useState({
    support_content: "",
    welcome_extra: "",
    admin_telegram: "",
    shop_display_name: "Catt Shop",
    order_expire_minutes: 10,
    products_per_page: 8,
    flood_max_events: 10,
    flood_window_seconds: 10,
    flood_ban_30s: 30,
    flood_ban_1m: 60,
    flood_ban_3m: 180,
    flood_ban_5m: 300,
    flood_violation_reset_hours: 24,
    usdt_display_enabled: "true",
    usdt_discount_percent: 10,
    usdt_vnd_rate_manual: "",
  });
  const [usdtRate, setUsdtRate] = useState<number | null>(null);

  useEffect(() => {
    api.get("/settings").then((r) => {
      const d = r.data;
      setForm({
        support_content: d.support_content || "",
        welcome_extra: d.welcome_extra || "",
        admin_telegram: d.admin_telegram || "",
        shop_display_name: d.shop_display_name || "Catt Shop",
        order_expire_minutes: Number(d.order_expire_minutes ?? 10),
        products_per_page: Number(d.products_per_page ?? 8),
        flood_max_events: Number(d.flood_max_events ?? 10),
        flood_window_seconds: Number(d.flood_window_seconds ?? 10),
        flood_ban_30s: Number(d.flood_ban_30s ?? 30),
        flood_ban_1m: Number(d.flood_ban_1m ?? 60),
        flood_ban_3m: Number(d.flood_ban_3m ?? 180),
        flood_ban_5m: Number(d.flood_ban_5m ?? 300),
        flood_violation_reset_hours: Number(d.flood_violation_reset_hours ?? 24),
        usdt_display_enabled: d.usdt_display_enabled ?? "true",
        usdt_discount_percent: Number(d.usdt_discount_percent ?? 10),
        usdt_vnd_rate_manual: d.usdt_vnd_rate_manual ?? "",
      });
    });
    api.get("/settings/runtime").then((r) => setRuntime(r.data));
    api.get("/system/usdt-rate").then((r) => setUsdtRate(r.data.rate)).catch(() => setUsdtRate(null));
  }, []);

  useEffect(() => {
    if (tab !== "security") return;
    api.get("/auth/admins").then((r) => setAdmins(r.data));
    api.get("/auth/audit-logs").then((r) => setAuditLogs(r.data));
  }, [tab]);

  const onSave = async () => {
    setLoading(true);
    try {
      const settings: Record<string, string> = {};
      for (const [k, v] of Object.entries(form)) {
        settings[k] = String(v ?? "");
      }
      await api.put("/settings", { settings });
      refresh();
      toast.success("Đã lưu cấu hình");
    } finally {
      setLoading(false);
    }
  };

  const createAdmin = async () => {
    await api.post("/auth/admins", newAdmin);
    toast.success("Đã tạo admin");
    setNewAdmin({ username: "", password: "", role: "admin" });
    api.get("/auth/admins").then((r) => setAdmins(r.data));
  };

  const changePassword = async () => {
    await api.post("/auth/change-password", {
      current_password: passwordForm.current,
      new_password: passwordForm.next,
    });
    toast.success("Đã đổi mật khẩu");
    setPasswordForm({ current: "", next: "" });
  };

  const exportBackup = async () => {
    setBackupBusy(true);
    try {
      const r = await api.get("/backup/export", { responseType: "blob" });
      const disp = r.headers["content-disposition"] as string | undefined;
      const match = disp?.match(/filename="([^"]+)"/);
      const filename = match?.[1] ?? `bottele-backup-${Date.now()}.json`;
      const url = URL.createObjectURL(new Blob([r.data], { type: "application/json" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Đã tải file backup");
    } catch {
      toast.error("Export thất bại");
    } finally {
      setBackupBusy(false);
    }
  };

  const importBackup = async () => {
    if (!importFile) {
      toast.error("Chọn file backup (.json)");
      return;
    }
    if (importConfirm !== "REPLACE_ALL_DATA") {
      toast.error("Gõ chính xác REPLACE_ALL_DATA để xác nhận");
      return;
    }
    setBackupBusy(true);
    try {
      const text = await importFile.text();
      const data = JSON.parse(text) as Record<string, unknown>;
      const r = await api.post("/backup/import", { ...data, confirm: "REPLACE_ALL_DATA" });
      toast.success(`Import xong (${Object.values(r.data.imported as Record<string, number>).reduce((a, b) => a + b, 0)} bản ghi)`);
      setImportFile(null);
      setImportConfirm("");
      api.get("/auth/admins").then((res) => setAdmins(res.data));
      api.get("/auth/audit-logs").then((res) => setAuditLogs(res.data));
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof msg === "string" ? msg : "Import thất bại");
    } finally {
      setBackupBusy(false);
    }
  };

  const num = (key: keyof typeof form) => (v: string) => setForm({ ...form, [key]: Number(v) });

  const saveButton = (
    <Button onClick={onSave} disabled={loading}>
      {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
      Lưu cấu hình
    </Button>
  );

  return (
    <PageShell title="Cài đặt">
      <Tabs
        value={tab}
        onValueChange={(v) => setTab(v as TabId)}
        orientation="vertical"
        className="flex flex-col gap-6 lg:flex-row lg:items-start"
      >
        <TabsList className="flex h-auto w-full shrink-0 flex-row items-stretch justify-start gap-1 overflow-x-auto rounded-lg border border-border/60 bg-muted/40 p-1 lg:w-[220px] lg:flex-col lg:overflow-visible lg:border-0 lg:bg-transparent lg:p-0">
          {tabs.map(({ id, label, icon: Icon }) => (
            <TabsTrigger
              key={id}
              value={id}
              className="shrink-0 justify-start gap-2 rounded-md px-3 py-2 lg:w-full data-[state=active]:bg-primary/10 data-[state=active]:text-primary data-[state=active]:shadow-none"
            >
              <Icon className="h-4 w-4" strokeWidth={1.75} />
              {label}
            </TabsTrigger>
          ))}
        </TabsList>

        <div className="min-w-0 flex-1 space-y-6">
          <TabsContent value="bot" className="mt-0 space-y-6">
            <SectionCard title="Nội dung shop" icon={MessageSquare}>
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label>Tên hiển thị shop</Label>
                  <Input value={form.shop_display_name} onChange={(e) => setForm({ ...form, shop_display_name: e.target.value })} />
                </div>
                <div className="space-y-2">
                  <Label>Telegram admin (username, không @)</Label>
                  <Input
                    value={form.admin_telegram}
                    onChange={(e) => setForm({ ...form, admin_telegram: e.target.value.replace(/^@/, "") })}
                  />
                </div>
                <div className="space-y-2">
                  <Label>Nội dung hỗ trợ</Label>
                  <Textarea rows={4} value={form.support_content} onChange={(e) => setForm({ ...form, support_content: e.target.value })} />
                </div>
                <div className="space-y-2">
                  <Label>Welcome bổ sung (HTML)</Label>
                  <Textarea rows={3} value={form.welcome_extra} onChange={(e) => setForm({ ...form, welcome_extra: e.target.value })} />
                </div>
              </div>
            </SectionCard>

            {saveButton}
          </TabsContent>

          <TabsContent value="bot-texts" className="mt-0 space-y-6">
            <SectionCard title="Tin nhắn bot">
              <BotTextsEditor onSaved={refresh} />
            </SectionCard>
          </TabsContent>

          <TabsContent value="system" className="mt-0 space-y-6">
            <SectionCard title="USDT / Binance Pay" description="Hiển thị giá USDT trên bot — tỷ giá lấy realtime từ Binance P2P">
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Giảm giá khi mua USDT (%)</Label>
                    <Input
                      type="number"
                      min={0}
                      max={50}
                      value={form.usdt_discount_percent}
                      onChange={(e) => num("usdt_discount_percent")(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Tỷ giá cố định (VND/USDT)</Label>
                    <Input
                      type="number"
                      min={0}
                      placeholder="Để trống = auto Binance P2P"
                      value={form.usdt_vnd_rate_manual}
                      onChange={(e) => setForm({ ...form, usdt_vnd_rate_manual: e.target.value })}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>Hiển thị giá USDT trên bot</Label>
                  <select
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                    value={form.usdt_display_enabled}
                    onChange={(e) => setForm({ ...form, usdt_display_enabled: e.target.value })}
                  >
                    <option value="true">Bật</option>
                    <option value="false">Tắt</option>
                  </select>
                </div>
                {usdtRate ? (
                  <p className="text-sm text-muted-foreground">
                    Tỷ giá hiện tại: <span className="font-mono font-medium">{usdtRate.toLocaleString("vi-VN")}đ/USDT</span>
                  </p>
                ) : null}
              </div>
            </SectionCard>

            <SectionCard title="Vận hành đơn hàng" description="Cấu hình DB — ngân hàng/SePay đọc từ .env (chỉ xem)" icon={CreditCard}>
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Hết hạn đơn (phút)</Label>
                    <Input type="number" min={5} value={form.order_expire_minutes} onChange={(e) => num("order_expire_minutes")(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>Sản phẩm / trang trong bot</Label>
                    <Input type="number" min={4} value={form.products_per_page} onChange={(e) => num("products_per_page")(e.target.value)} />
                  </div>
                </div>
                {runtime ? (
                  <div className="space-y-1 rounded-lg border border-dashed bg-muted/20 p-3 text-sm">
                    <p>
                      <span className="font-medium">Ngân hàng (.env):</span> {runtime.bank_code} · {runtime.bank_account} ·{" "}
                      {runtime.bank_account_name || "—"}
                    </p>
                    <p>
                      <span className="font-medium">SePay:</span>{" "}
                      {runtime.sepay_configured ? "Đã cấu hình API key" : "Chưa có SEPAY_API_KEY"}
                    </p>
                    <p>
                      <span className="font-medium">Tiền tố mã đơn:</span> {runtime.order_code_prefix}
                    </p>
                    <p className="text-xs text-muted-foreground">{runtime.note}</p>
                  </div>
                ) : null}
              </div>
            </SectionCard>
            {saveButton}
          </TabsContent>

          <TabsContent value="telegram" className="mt-0 space-y-4">
            <TelegramAccountCard />
            <p className="text-sm text-muted-foreground">
              Quản lý chiến dịch đăng bài:{" "}
              <Link to="/group-posts" className="font-medium text-primary hover:underline">
                Đăng group
              </Link>
            </p>
          </TabsContent>

          <TabsContent value="flood" className="mt-0 space-y-6">
            <SectionCard title="Ngưỡng chống spam" description="Giới hạn thao tác và thời gian ban lũy tiến" icon={Shield}>
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Số thao tác tối đa</Label>
                    <Input type="number" value={form.flood_max_events} onChange={(e) => num("flood_max_events")(e.target.value)} />
                  </div>
                  <div className="space-y-2">
                    <Label>Cửa sổ (giây)</Label>
                    <Input type="number" value={form.flood_window_seconds} onChange={(e) => num("flood_window_seconds")(e.target.value)} />
                  </div>
                </div>
                <Separator />
                <div className="grid gap-4 sm:grid-cols-2">
                  {([["flood_ban_30s", "Vi phạm lần 1 (giây)"], ["flood_ban_1m", "Lần 2 (giây)"], ["flood_ban_3m", "Lần 3 (giây)"], ["flood_ban_5m", "Lần 4 (giây)"]] as const).map(
                    ([key, label]) => (
                      <div key={key} className="space-y-2">
                        <Label>{label}</Label>
                        <Input type="number" value={form[key]} onChange={(e) => num(key)(e.target.value)} />
                      </div>
                    ),
                  )}
                </div>
                <div className="space-y-2">
                  <Label>Reset vi phạm sau (giờ)</Label>
                  <Input type="number" value={form.flood_violation_reset_hours} onChange={(e) => num("flood_violation_reset_hours")(e.target.value)} />
                </div>
              </div>
            </SectionCard>
            {saveButton}
          </TabsContent>

          <TabsContent value="security" className="mt-0 space-y-6">
            <SectionCard title="Sao lưu & khôi phục" description="Export/import toàn bộ DB (không gồm .env)" icon={Database}>
              <div className="space-y-4">
                <Button variant="outline" onClick={exportBackup} disabled={backupBusy}>
                  <Download className="h-4 w-4" />
                  Export JSON
                </Button>
                <Separator />
                <Alert variant="warning">
                  <Upload className="h-4 w-4" />
                  <AlertDescription>
                    Import sẽ <strong>xóa toàn bộ</strong> dữ liệu hiện tại và thay bằng file backup. Nên export trước khi import.
                  </AlertDescription>
                </Alert>
                <div className="space-y-2">
                  <Label>File backup</Label>
                  <Input type="file" accept=".json,application/json" onChange={(e) => setImportFile(e.target.files?.[0] ?? null)} />
                </div>
                <div className="space-y-2">
                  <Label>Gõ REPLACE_ALL_DATA để xác nhận</Label>
                  <Input
                    value={importConfirm}
                    onChange={(e) => setImportConfirm(e.target.value)}
                    placeholder="REPLACE_ALL_DATA"
                    className="max-w-md font-mono"
                  />
                </div>
                <Button variant="destructive" onClick={importBackup} disabled={backupBusy}>
                  {backupBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                  Import (ghi đè)
                </Button>
              </div>
            </SectionCard>

            <SectionCard title="Đổi mật khẩu">
              <div className="max-w-md space-y-3">
                <PasswordInput
                  placeholder="Mật khẩu hiện tại"
                  value={passwordForm.current}
                  onChange={(e) => setPasswordForm({ ...passwordForm, current: e.target.value })}
                />
                <PasswordInput
                  placeholder="Mật khẩu mới"
                  value={passwordForm.next}
                  onChange={(e) => setPasswordForm({ ...passwordForm, next: e.target.value })}
                />
                <Button onClick={changePassword}>Cập nhật mật khẩu</Button>
              </div>
            </SectionCard>

            <SectionCard title="Thêm admin">
              <div className="flex flex-wrap items-center gap-2">
                <Input
                  placeholder="Username"
                  className="w-44"
                  value={newAdmin.username}
                  onChange={(e) => setNewAdmin({ ...newAdmin, username: e.target.value })}
                />
                <PasswordInput
                  placeholder="Mật khẩu"
                  className="w-44"
                  value={newAdmin.password}
                  onChange={(e) => setNewAdmin({ ...newAdmin, password: e.target.value })}
                />
                <Select
                  value={newAdmin.role}
                  onValueChange={(role) => setNewAdmin({ ...newAdmin, role })}
                >
                  <SelectTrigger className="h-9 w-40">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="admin">Admin đầy đủ</SelectItem>
                    <SelectItem value="viewer">Chỉ xem (Tổng quan + Đơn)</SelectItem>
                  </SelectContent>
                </Select>
                <Button onClick={createAdmin}>Tạo admin</Button>
              </div>
            </SectionCard>

            <SectionCard title={`Danh sách admin (${admins.length})`}>
              <div className="space-y-1 text-sm">
                {admins.length === 0 ? (
                  <p className="text-muted-foreground">Chưa có admin nào.</p>
                ) : (
                  admins.map((a) => (
                    <p key={a.id}>
                      @{a.username} · <span className="text-muted-foreground">{a.role}</span>
                    </p>
                  ))
                )}
              </div>
            </SectionCard>

            <SectionCard title="Nhật ký thao tác">
              <div className="max-h-64 space-y-2 overflow-auto text-xs">
                {auditLogs.length === 0 ? (
                  <p className="text-muted-foreground">Chưa có hoạt động nào.</p>
                ) : (
                  auditLogs.map((l, i) => (
                    <p key={i}>
                      <span className="text-muted-foreground">{new Date(l.created_at).toLocaleString("vi-VN")}</span>
                      {" · "}
                      {l.admin_username} · <b>{l.action}</b> {l.detail}
                    </p>
                  ))
                )}
              </div>
            </SectionCard>
          </TabsContent>
        </div>
      </Tabs>
    </PageShell>
  );
}
