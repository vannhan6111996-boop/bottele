export type DeleteOption = { hours: number; label_vi: string };

export type PostTarget = {
  chat_id: number;
  topic_id: number | null;
  label?: string | null;
};

export type TgGroup = {
  id: number;
  title: string;
  username: string | null;
  is_channel: boolean;
  is_forum?: boolean;
  kind: string;
  kind_label: string;
  link: string | null;
};

export type ForumTopic = {
  id: number;
  title: string;
  closed: boolean;
};

export type SchedulePreset = {
  id: string;
  label_vi: string;
  description_vi: string;
  slots: string[];
  daily_limit: number;
};

export type TelegramAccount = {
  id: number;
  label: string;
  username: string | null;
  first_name: string | null;
  phone: string | null;
  tg_user_id: number | null;
  status: string;
  connected: boolean;
  last_checked_at?: string | null;
  error?: string | null;
};

export type AccountsOverview = {
  configured: boolean;
  accounts: TelegramAccount[];
};

export type CampaignBlock = {
  id: number;
  account_id: number | null;
  account_label: string | null;
  account_username: string | null;
  account_connected: boolean;
  enabled: boolean;
  message_text: string;
  image_count: number;
  group_ids: PostTarget[] | number[];
  interval_minutes: number;
  schedule_mode: "interval" | "slots";
  schedule_slots: string[];
  daily_limit: number;
  delete_after_hours: number;
  posts_today: number;
  posts_today_date?: string | null;
  last_post_at: string | null;
  next_post_at: string | null;
  pending_messages: number;
};

export type Campaign = {
  id: number;
  title: string;
  status: string;
  created_at: string;
  blocks: CampaignBlock[];
  total_targets: number;
  pending_messages: number;
};

export type SavedMessage = {
  id: number;
  date: string | null;
  preview: string;
  has_custom_emoji: boolean;
};

export type PendingImage = {
  id: string;
  file: File;
  preview: string;
};

export type BlockForm = {
  key: string;
  id: number | null;
  account_id: number | null;
  enabled: boolean;
  message_text: string;
  group_ids: PostTarget[];
  interval_minutes: number;
  schedule_mode: "interval" | "slots";
  schedule_slots: string[];
  daily_limit: number;
  delete_after_hours: number;
  image_count: number;
};

export type CampaignForm = {
  title: string;
  blocks: BlockForm[];
};

let blockKeySeq = 0;

export function newBlockKey(): string {
  blockKeySeq += 1;
  return `block-${Date.now()}-${blockKeySeq}`;
}

export function emptyBlock(accountId: number | null = null): BlockForm {
  return {
    key: newBlockKey(),
    id: null,
    account_id: accountId,
    enabled: true,
    message_text: "",
    group_ids: [],
    interval_minutes: 60,
    schedule_mode: "interval",
    schedule_slots: [],
    daily_limit: 10,
    delete_after_hours: 24,
    image_count: 0,
  };
}

export function blockFromCampaign(block: CampaignBlock): BlockForm {
  return {
    key: newBlockKey(),
    id: block.id,
    account_id: block.account_id,
    enabled: block.enabled,
    message_text: block.message_text,
    group_ids: normalizeTargets(block.group_ids),
    interval_minutes: block.interval_minutes,
    schedule_mode: block.schedule_mode || "interval",
    schedule_slots: block.schedule_slots || [],
    daily_limit: block.daily_limit,
    delete_after_hours: block.delete_after_hours,
    image_count: block.image_count ?? 0,
  };
}

export const emptyCampaign: CampaignForm = {
  title: "",
  blocks: [],
};

export function normalizeTargets(raw: PostTarget[] | number[]): PostTarget[] {
  if (!raw.length) return [];
  if (typeof raw[0] === "number") {
    return (raw as number[]).map((id) => ({ chat_id: id, topic_id: null }));
  }
  return raw as PostTarget[];
}

export function targetKey(t: PostTarget) {
  return `${t.chat_id}:${t.topic_id ?? 0}`;
}

export function formatSlotLabel(slot: string) {
  const [h, m] = slot.split(":");
  const hour = Number(h);
  const minute = Number(m || 0);
  if (minute === 0) return `${hour}h`;
  return `${hour}h${String(minute).padStart(2, "0")}`;
}

export function formatSlotsList(slots: string[]) {
  if (!slots.length) return "—";
  return slots.map(formatSlotLabel).join(", ");
}

export function formatNextPost(at: string | null) {
  if (!at) return null;
  const dt = new Date(at);
  const diff = dt.getTime() - Date.now();
  if (diff <= 0) return "Sắp đăng";
  const mins = Math.ceil(diff / 60000);
  if (mins < 60) return `sau ${mins} phút`;
  const hours = Math.floor(mins / 60);
  const vn = dt.toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Ho_Chi_Minh" });
  return `${vn} (sau ${hours}h ${mins % 60}p)`;
}

export function targetLabel(t: PostTarget, groups: TgGroup[]) {
  if (t.label) return t.label;
  const g = groups.find((x) => x.id === t.chat_id);
  if (!g) return String(t.chat_id);
  if (t.topic_id) return `${g.title} › chủ đề ${t.topic_id}`;
  return g.title;
}
