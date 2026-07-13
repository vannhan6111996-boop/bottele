import {
  BarChart3,
  Bot,
  ChevronRight,
  CreditCard,
  Database,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  MessageSquare,
  Package,
  Settings,
  Shield,
  ShoppingCart,
  Ticket,
  Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { ThemeToggle } from "@/components/ThemeToggle";
import { ConfirmProvider } from "@/components/shared";
import { TelegramPreviewProvider } from "@/context/TelegramPreviewContext";
import { RealtimeProvider, useRealtime } from "@/context/RealtimeContext";
import { cn } from "@/lib/utils";
import { useAuth } from "@/context/AuthContext";

type NavItem = { to: string; label: string; icon: React.ElementType };
type NavGroup = { label: string; items: NavItem[] };

const navGroups: NavGroup[] = [
  {
    label: "Cửa hàng",
    items: [
      { to: "/", label: "Tổng quan", icon: LayoutDashboard },
      { to: "/products", label: "Sản phẩm", icon: Package },
      { to: "/inventory", label: "Kho hàng", icon: Database },
      { to: "/orders", label: "Đơn hàng", icon: ShoppingCart },
      { to: "/sepay", label: "SePay", icon: CreditCard },
      { to: "/customers", label: "Khách hàng", icon: Users },
    ],
  },
  {
    label: "Marketing",
    items: [
      { to: "/broadcast", label: "Broadcast", icon: MessageSquare },
      { to: "/coupons", label: "Mã giảm giá", icon: Ticket },
      { to: "/group-posts", label: "Đăng group", icon: Megaphone },
    ],
  },
  {
    label: "Hệ thống",
    items: [
      { to: "/abuse-logs", label: "Chống spam", icon: Shield },
      { to: "/settings", label: "Cài đặt", icon: Settings },
    ],
  },
];

const flatNav = navGroups.flatMap((g) => g.items.map((item) => ({ ...item, group: g.label })));

function RealtimeStatusDot() {
  const { connected } = useRealtime();
  return (
    <span
      className={cn(
        "inline-block h-2 w-2 rounded-full transition-colors",
        connected ? "bg-success shadow-[0_0_0_3px_hsl(var(--success)/0.18)]" : "bg-warning animate-pulse",
      )}
      title={connected ? "Realtime đã kết nối" : "Đang kết nối realtime…"}
    />
  );
}

function BrandMark() {
  const { admin } = useAuth();
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/15 ring-1 ring-primary/25">
        <Bot className="h-5 w-5 text-primary" strokeWidth={1.75} />
      </div>
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-tight">BotTele</p>
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
          Shop Admin
          {admin?.role === "viewer" ? (
            <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">Chỉ xem</span>
          ) : null}{" "}
          <RealtimeStatusDot />
        </p>
      </div>
    </div>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { admin } = useAuth();
  const groups =
    admin?.role === "viewer"
      ? navGroups
          .map((g) => ({
            ...g,
            items: g.items.filter((item) => item.to === "/" || item.to === "/orders"),
          }))
          .filter((g) => g.items.length > 0)
      : navGroups;

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center border-b border-sidebar-border px-5">
        <BrandMark />
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {groups.map((group) => (
          <div key={group.label} className="space-y-1">
            <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-sidebar-foreground/40">
              {group.label}
            </p>
            {group.items.map(({ to, label, icon: Icon }) => {
              const active = location.pathname === to;
              return (
                <Link
                  key={to}
                  to={to}
                  onClick={onNavigate}
                  className={cn(
                    "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-200",
                    active
                      ? "bg-sidebar-accent text-sidebar-accent-foreground"
                      : "text-sidebar-foreground/70 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
                  )}
                >
                  {active ? (
                    <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-primary" />
                  ) : null}
                  <Icon
                    className={cn("h-[18px] w-[18px] shrink-0", active ? "text-primary" : "")}
                    strokeWidth={1.75}
                  />
                  {label}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>
      <div className="border-t border-sidebar-border p-3">
        <Button
          variant="ghost"
          className="w-full justify-start gap-3 text-sidebar-foreground/70 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground"
          onClick={() => {
            localStorage.removeItem("token");
            navigate("/login");
          }}
        >
          <LogOut className="h-[18px] w-[18px]" strokeWidth={1.75} />
          Đăng xuất
        </Button>
      </div>
    </div>
  );
}

function Breadcrumb() {
  const location = useLocation();
  const current = useMemo(
    () => flatNav.find((item) => item.to === location.pathname),
    [location.pathname],
  );
  if (!current) return <span className="text-sm font-medium">Bảng điều khiển</span>;
  return (
    <nav className="flex items-center gap-1.5 text-sm" aria-label="Breadcrumb">
      <span className="hidden text-muted-foreground sm:inline">{current.group}</span>
      <ChevronRight className="hidden h-3.5 w-3.5 text-muted-foreground/60 sm:inline" />
      <span className="font-medium text-foreground">{current.label}</span>
    </nav>
  );
}

export default function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <RealtimeProvider>
      <TelegramPreviewProvider>
        <ConfirmProvider>
          <div className="flex min-h-screen bg-background">
            <aside className="hidden w-64 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground lg:flex">
              <SidebarContent />
            </aside>

            <div className="flex min-w-0 flex-1 flex-col">
              <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border/70 bg-background/80 px-4 backdrop-blur-md lg:px-8">
                <div className="flex items-center gap-2">
                  <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
                    <SheetTrigger asChild>
                      <Button variant="ghost" size="icon-sm" className="lg:hidden" aria-label="Mở menu">
                        <Menu className="h-5 w-5" />
                      </Button>
                    </SheetTrigger>
                    <SheetContent side="left" className="w-72 bg-sidebar p-0 text-sidebar-foreground">
                      <SidebarContent onNavigate={() => setMobileOpen(false)} />
                    </SheetContent>
                  </Sheet>
                  <BarChart3 className="hidden h-4 w-4 text-muted-foreground sm:inline lg:hidden" />
                  <Breadcrumb />
                </div>
                <div className="flex items-center gap-1">
                  <span className="mr-1 lg:hidden">
                    <RealtimeStatusDot />
                  </span>
                  <ThemeToggle />
                </div>
              </header>

              <main className="flex-1 overflow-auto">
                <div className="mx-auto w-full max-w-7xl p-4 sm:p-6 lg:p-8">
                  <Outlet />
                </div>
              </main>
            </div>
          </div>
        </ConfirmProvider>
      </TelegramPreviewProvider>
    </RealtimeProvider>
  );
}
