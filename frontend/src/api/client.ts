import type {
  ApplicationStats,
  ApplicationStatus,
  EmailEvent,
  IntegrationSettings,
  JobApplication,
  NotificationItem,
  SyncStatus,
  UserProfile,
} from "../types";

async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(url, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.error?.message || data?.detail || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data as T;
}

export const api = {
  getMe: () => apiFetch<UserProfile>("/api/auth/me/"),
  getSettings: () => apiFetch<IntegrationSettings>("/api/auth/settings/"),
  updateSettings: (payload: Record<string, unknown>) =>
    apiFetch<IntegrationSettings>("/api/auth/settings/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updatePreferences: (payload: Record<string, unknown>) =>
    apiFetch<UserProfile>("/api/auth/me/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  login: (email: string, password: string) =>
    apiFetch<UserProfile>("/api/auth/login/", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, password: string, full_name: string) =>
    apiFetch<UserProfile>("/api/auth/register/", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  logout: () => apiFetch<void>("/api/auth/logout/", { method: "POST" }),
  disconnectGmail: () => apiFetch<void>("/api/auth/gmail/disconnect/", { method: "POST" }),
  connectImap: (payload: {
    email_address: string;
    imap_host: string;
    imap_port: number;
    use_ssl: boolean;
    username: string;
    password: string;
    mailbox?: string;
  }) =>
    apiFetch<{ detail: string; email_address: string }>("/api/auth/imap/connect/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  disconnectImap: () => apiFetch<void>("/api/auth/imap/disconnect/", { method: "POST" }),

  getApplications: (params: {
    status?: string;
    search?: string;
    action_required?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    if (params.action_required !== undefined) {
      qs.set("action_required", String(params.action_required));
    }
    const query = qs.toString();
    return apiFetch<{ count: number; results: JobApplication[] }>(
      `/api/applications/${query ? `?${query}` : ""}`
    );
  },
  getApplicationDetail: (id: string) =>
    apiFetch<JobApplication>(`/api/applications/${id}/`),
  createApplication: (payload: {
    company_name: string;
    role_title: string;
    status: ApplicationStatus;
    location?: string;
    job_url?: string;
    notes?: string;
  }) =>
    apiFetch<JobApplication>("/api/applications/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateApplication: (
    id: string,
    payload: Partial<Pick<JobApplication, "status" | "is_status_locked" | "notes" | "action_required">>
  ) =>
    apiFetch<JobApplication>(`/api/applications/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteApplication: (id: string) =>
    apiFetch<void>(`/api/applications/${id}/`, { method: "DELETE" }),
  exportApplicationsUrl: (format: "csv" | "json") =>
    `/api/applications/export/?export_format=${format}`,
  importApplications: async (file: File): Promise<{ imported: number; skipped: number }> => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/api/applications/import/", {
      method: "POST",
      credentials: "include",
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || `Import failed (${res.status})`);
    }
    return data as { imported: number; skipped: number };
  },
  getStats: () => apiFetch<ApplicationStats>("/api/applications/stats/"),

  getNeedsReviewEvents: () =>
    apiFetch<{ results: EmailEvent[] }>("/api/events/?needs_review=true"),
  reassignEvent: (eventId: string, applicationId: string) =>
    apiFetch<EmailEvent>(`/api/events/${eventId}/reassign/`, {
      method: "POST",
      body: JSON.stringify({ application_id: applicationId }),
    }),

  getSyncStatus: () => apiFetch<SyncStatus>("/api/sync/status/"),
  triggerSync: (full_backfill = false, backfill_days = 60) =>
    apiFetch<{ task_id: string; status: string; message: string }>("/api/sync/trigger/", {
      method: "POST",
      body: JSON.stringify({ full_backfill, backfill_days }),
    }),

  getNotifications: () =>
    apiFetch<{
      unread_count: number;
      results: NotificationItem[];
      vapid_public_key: string | null;
    }>("/api/notifications/"),
  markNotificationRead: (id: string) =>
    apiFetch<{ id: string; is_read: boolean }>(`/api/notifications/${id}/read/`, {
      method: "POST",
    }),
  markAllNotificationsRead: () =>
    apiFetch<{ marked_read: number }>("/api/notifications/read-all/", { method: "POST" }),
  subscribePush: (sub: PushSubscriptionJSON) =>
    apiFetch<{ id: string }>("/api/notifications/push-subscribe/", {
      method: "POST",
      body: JSON.stringify(sub),
    }),
};
