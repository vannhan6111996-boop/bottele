import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import AppLayout from "./components/AppLayout";
import { AuthProvider, canAccessPath, useAuth } from "./context/AuthContext";
import BroadcastPage from "./pages/BroadcastPage";
import CustomersPage from "./pages/CustomersPage";
import DashboardPage from "./pages/DashboardPage";
import InventoryPage from "./pages/InventoryPage";
import LoginPage from "./pages/LoginPage";
import OrdersPage from "./pages/OrdersPage";
import ProductsPage from "./pages/ProductsPage";
import SettingsPage from "./pages/SettingsPage";
import AbuseLogsPage from "./pages/AbuseLogsPage";
import GroupPostsPage from "./pages/GroupPostsPage";
import SepayTransactionsPage from "./pages/SepayTransactionsPage";
import CouponsPage from "./pages/CouponsPage";
import { Loader2 } from "lucide-react";

function RequireAuth({ children }: { children: JSX.Element }) {
  const token = localStorage.getItem("token");
  const { admin, loading } = useAuth();
  const location = useLocation();

  if (!token) return <Navigate to="/login" replace />;
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }
  if (admin && !canAccessPath(admin.role, location.pathname)) {
    return <Navigate to="/" replace />;
  }
  return children;
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="products" element={<ProductsPage />} />
        <Route path="inventory" element={<InventoryPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="sepay" element={<SepayTransactionsPage />} />
        <Route path="customers" element={<CustomersPage />} />
        <Route path="abuse-logs" element={<AbuseLogsPage />} />
        <Route path="broadcast" element={<BroadcastPage />} />
        <Route path="coupons" element={<CouponsPage />} />
        <Route path="group-posts" element={<GroupPostsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  );
}
