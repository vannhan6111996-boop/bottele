import axios from "axios";
import { API_BASE, loginPath } from "@/lib/appPath";

const api = axios.create({ baseURL: API_BASE });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes("/auth/login")) {
      localStorage.removeItem("token");
      if (window.location.pathname !== loginPath()) {
        window.location.href = loginPath();
      }
    }
    return Promise.reject(error);
  },
);

export default api;

export const formatVnd = (amount: number) => {
  if (amount >= 1_000_000) return `${(amount / 1_000_000).toFixed(1).replace(/\.0$/, "")}tr`;
  if (amount >= 1_000) return `${(amount / 1_000).toFixed(1).replace(/\.0$/, "")}k`;
  return `${amount.toLocaleString("vi-VN")}đ`;
};

/** Số tiền đầy đủ — dùng cho doanh thu, báo cáo */
export const formatVndFull = (amount: number) =>
  new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 }).format(amount);
