import { Megaphone } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { PageShell, EmptyState, PaginationBar, SectionCard, useConfirm } from "@/components/shared";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CampaignCard } from "./group-posts/CampaignCard";
import { CampaignFormSheet } from "./group-posts/CampaignFormSheet";
import { useGroupPosts } from "./group-posts/useGroupPosts";
import type { Campaign } from "./group-posts/types";

export default function GroupPostsPage() {
  const {
    accounts,
    hasConnectedAccount,
    campaigns,
    total,
    page,
    setPage,
    pageSize,
    deleteOptions,
    deleteLabel,
    loading,
    loadCampaigns,
    startCampaign,
    pauseCampaign,
    resumeCampaign,
    stopCampaign,
    deleteCampaignMessages,
    deleteCampaign,
  } = useGroupPosts();
  const confirm = useConfirm();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Campaign | null>(null);

  const openCreate = () => {
    setEditing(null);
    setOpen(true);
  };

  const openEdit = (c: Campaign) => {
    setEditing(c);
    setOpen(true);
  };

  const handleStop = async (c: Campaign) => {
    const ok = await confirm({
      title: "Dừng chiến dịch?",
      description: `Chiến dịch "${c.title}" sẽ dừng và các tin đã đăng sẽ được xóa dần khỏi nhóm.`,
      confirmLabel: "Dừng & xóa tin",
      destructive: true,
    });
    if (ok) stopCampaign(c.id);
  };

  const handleDeleteMessages = async (c: Campaign) => {
    const ok = await confirm({
      title: "Xóa toàn bộ tin đã đăng?",
      description: `${c.pending_messages} tin của chiến dịch "${c.title}" sẽ được xóa khỏi nhóm/kênh trên Telegram. Chiến dịch vẫn tiếp tục chạy nếu đang bật.`,
      confirmLabel: "Xóa tin",
      destructive: true,
    });
    if (ok) deleteCampaignMessages(c.id);
  };

  const handleDelete = async (c: Campaign) => {
    const ok = await confirm({
      title: "Xóa chiến dịch?",
      description: `Chiến dịch "${c.title}" sẽ bị xóa vĩnh viễn. Hành động này không thể hoàn tác.`,
      confirmLabel: "Xóa",
      destructive: true,
    });
    if (ok) deleteCampaign(c.id);
  };

  return (
    <PageShell
      title="Đăng bài group"
      actions={
        <Button onClick={openCreate} disabled={!hasConnectedAccount}>
          <Megaphone className="h-4 w-4" />
          Chiến dịch mới
        </Button>
      }
    >
      {!loading && !hasConnectedAccount ? (
        <Alert variant="info">
          <Megaphone className="h-4 w-4" />
          <AlertTitle>Chưa kết nối tài khoản Telegram</AlertTitle>
          <AlertDescription>
            Vào{" "}
            <Link to="/settings" className="font-medium text-primary hover:underline">
              Cài đặt → Telegram cá nhân
            </Link>{" "}
            để đăng nhập ít nhất một tài khoản trước khi tạo chiến dịch.
          </AlertDescription>
        </Alert>
      ) : null}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[0, 1].map((i) => (
            <Skeleton key={i} className="h-52 rounded-xl" />
          ))}
        </div>
      ) : total === 0 ? (
        <SectionCard contentPadding={false}>
          <EmptyState
            icon={Megaphone}
            title="Chưa có chiến dịch nào"
            description="Tạo chiến dịch đầu tiên để bắt đầu đăng bài tự động vào nhóm và kênh Telegram."
            action={
              hasConnectedAccount ? (
                <Button onClick={openCreate}>
                  <Megaphone className="h-4 w-4" />
                  Chiến dịch mới
                </Button>
              ) : undefined
            }
          />
        </SectionCard>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            {campaigns.map((c) => (
              <CampaignCard
                key={c.id}
                campaign={c}
                deleteLabel={deleteLabel}
                onEdit={openEdit}
                onStart={startCampaign}
                onPause={pauseCampaign}
                onResume={resumeCampaign}
                onStop={handleStop}
                onDeleteMessages={handleDeleteMessages}
                onDelete={handleDelete}
              />
            ))}
          </div>
          {total > 0 ? (
            <PaginationBar total={total} page={page} pageSize={pageSize} onPageChange={setPage} unit="chiến dịch" />
          ) : null}
        </>
      )}

      <CampaignFormSheet
        open={open}
        onOpenChange={setOpen}
        editing={editing}
        accounts={accounts}
        deleteOptions={deleteOptions}
        onSaved={loadCampaigns}
      />
    </PageShell>
  );
}
