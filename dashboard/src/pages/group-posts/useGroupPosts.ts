import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import api from "@/api/client";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import type { Campaign, DeleteOption, TelegramAccount } from "./types";

function errDetail(e: unknown, fallback: string) {
  const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}

const PAGE_SIZE = 50;

export function useGroupPosts() {
  const [accounts, setAccounts] = useState<TelegramAccount[]>([]);
  const [accountsConfigured, setAccountsConfigured] = useState(true);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [deleteOptions, setDeleteOptions] = useState<DeleteOption[]>([]);
  const [loading, setLoading] = useState(true);

  const loadAccounts = useCallback(
    () =>
      api
        .get("/group-posts/accounts")
        .then((r) => {
          setAccounts(r.data.accounts ?? []);
          setAccountsConfigured(Boolean(r.data.configured));
        })
        .catch(() => setAccounts([])),
    [],
  );
  const loadCampaigns = useCallback(
    () =>
      api
        .get("/group-posts/campaigns", { params: { page, limit: PAGE_SIZE } })
        .then((r) => {
          setCampaigns(r.data.items);
          setTotal(r.data.total);
        })
        .finally(() => setLoading(false)),
    [page],
  );

  useEffect(() => {
    loadAccounts();
    loadCampaigns();
    api.get("/group-posts/delete-after-options").then((r) => setDeleteOptions(r.data));
  }, [loadAccounts, loadCampaigns]);

  const hasConnectedAccount = useMemo(() => accounts.some((a) => a.connected), [accounts]);

  // Realtime ticks only refresh campaigns (cheap); account live-checks happen on mount / Settings.
  useRealtimeInvalidation(["group_posts"], loadCampaigns);

  const deleteLabel = useCallback(
    (hours: number) => {
      const found = deleteOptions.find((o) => o.hours === hours);
      if (found) return found.label_vi;
      if (hours < 0) return `${Math.abs(hours)} phút`;
      if (hours === 0) return "Không tự xóa";
      return `${hours} giờ`;
    },
    [deleteOptions],
  );

  const action = useCallback(
    async (id: number, path: string, success: string, fallback: string) => {
      try {
        await api.post(`/group-posts/campaigns/${id}/${path}`);
        toast.success(success);
        loadCampaigns();
      } catch (e) {
        toast.error(errDetail(e, fallback));
      }
    },
    [loadCampaigns],
  );

  const startCampaign = (id: number) =>
    action(id, "start", "Đã bắt đầu — đăng lần đầu sau 20s (hoặc theo lịch nếu đã test)", "Không thể chạy");
  const pauseCampaign = (id: number) => action(id, "pause", "Đã tạm dừng — bộ đếm giữ nguyên", "Không tạm dừng được");
  const resumeCampaign = (id: number) => action(id, "resume", "Đã tiếp tục chiến dịch", "Không tiếp tục được");
  const stopCampaign = (id: number) => action(id, "stop", "Đã dừng — tin đã đăng sẽ được xóa dần", "Lỗi dừng");

  const deleteCampaignMessages = async (id: number) => {
    try {
      const { data } = await api.post(`/group-posts/campaigns/${id}/delete-messages`);
      toast.success(data.message || "Đã xếp hàng xóa tin");
      loadCampaigns();
    } catch (e) {
      toast.error(errDetail(e, "Không xóa được tin"));
    }
  };

  const deleteCampaign = async (id: number) => {
    await api.delete(`/group-posts/campaigns/${id}`);
    toast.success("Đã xóa chiến dịch");
    loadCampaigns();
  };

  return {
    accounts,
    accountsConfigured,
    hasConnectedAccount,
    campaigns,
    total,
    page,
    setPage,
    pageSize: PAGE_SIZE,
    deleteOptions,
    deleteLabel,
    loading,
    loadAccounts,
    loadCampaigns,
    startCampaign,
    pauseCampaign,
    resumeCampaign,
    stopCampaign,
    deleteCampaignMessages,
    deleteCampaign,
  };
}
