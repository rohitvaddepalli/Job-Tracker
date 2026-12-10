import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Columns3,
  LogOut,
  MailCheck,
  Moon,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Sun,
  Table2,
  X,
} from "lucide-react";
import { useState } from "react";
import { api } from "./api/client";
import { AddJobModal } from "./components/AddJobModal";
import { KanbanBoard } from "./components/KanbanBoard";
import { KpiStrip } from "./components/KpiStrip";
import { LoginPage } from "./components/LoginPage";
import { NeedsReviewModal } from "./components/NeedsReviewModal";
import { NotificationCenter } from "./components/NotificationCenter";
import { OnboardingChecklist } from "./components/OnboardingChecklist";
import { SettingsPage } from "./components/SettingsPage";
import { formatRelativeTime } from "./components/StatusBadge";
import { TableView } from "./components/TableView";
import { TimelineDrawer } from "./components/TimelineDrawer";
import { useTheme } from "./hooks/useTheme";
import { useWebSocketAlerts } from "./hooks/useWebSocketAlerts";
import type { ApplicationStatus, JobApplication } from "./types";

export function Dashboard() {
  const queryClient = useQueryClient();
  const { isDark, toggleTheme } = useTheme();
  const [activePage, setActivePage] = useState<"board" | "settings">("board");
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [search, setSearch] = useState("");
  const [actionOnly, setActionOnly] = useState(false);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [onboardingDismissed, setOnboardingDismissed] = useState(() => {
    try {
      return window.localStorage.getItem("jobtracker_onboarding_dismissed") === "1";
    } catch {
      return false;
    }
  });

  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: api.getMe,
    retry: false,
  });

  const isAuthenticated = meQuery.isSuccess;
  const { toast, dismissToast } = useWebSocketAlerts(isAuthenticated);

  const appsQueryKey = ["applications", { search, actionOnly }];
  const appsQuery = useQuery({
    queryKey: appsQueryKey,
    queryFn: () =>
      api.getApplications({
        search: search || undefined,
        action_required: actionOnly ? true : undefined,
      }),
    enabled: isAuthenticated,
  });

  const statsQuery = useQuery({
    queryKey: ["stats"],
    queryFn: api.getStats,
    enabled: isAuthenticated,
  });

  const notificationsQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: api.getNotifications,
    enabled: isAuthenticated,
  });

  const needsReviewQuery = useQuery({
    queryKey: ["needs-review"],
    queryFn: api.getNeedsReviewEvents,
    enabled: isAuthenticated,
  });

  const syncStatusQuery = useQuery({
    queryKey: ["sync-status"],
    queryFn: api.getSyncStatus,
    enabled: isAuthenticated,
    refetchInterval: 30000,
  });

  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
    enabled: isAuthenticated && !onboardingDismissed,
  });

  const selectedJobQuery = useQuery({
    queryKey: ["application", selectedJobId],
    queryFn: () => api.getApplicationDetail(selectedJobId!),
    enabled: isAuthenticated && Boolean(selectedJobId),
  });

  const updateStatusMutation = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: Partial<
        Pick<JobApplication, "status" | "is_status_locked" | "notes" | "action_required">
      >;
    }) => api.updateApplication(id, payload),
    onMutate: async ({ id, payload }) => {
      await queryClient.cancelQueries({ queryKey: ["applications"] });
      const previous = queryClient.getQueryData<{ count: number; results: JobApplication[] }>(
        appsQueryKey
      );
      if (previous) {
        queryClient.setQueryData(appsQueryKey, {
          ...previous,
          results: previous.results.map((app) =>
            app.id === id ? { ...app, ...payload } : app
          ),
        });
      }
      return { previous };
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(appsQueryKey, context.previous);
      }
    },
    onSettled: (_data, _err, vars) => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
      queryClient.invalidateQueries({ queryKey: ["application", vars.id] });
    },
  });

  const createMutation = useMutation({
    mutationFn: api.createApplication,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteApplication,
    onSuccess: () => {
      setSelectedJobId(null);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  const syncMutation = useMutation({
    mutationFn: (fullBackfill: boolean = false) => api.triggerSync(fullBackfill, 60),
    onSuccess: () => {
      setSyncError(null);
      queryClient.invalidateQueries({ queryKey: ["sync-status"] });
    },
    onError: (err) => {
      setSyncError(err instanceof Error ? err.message : "Sync failed");
    },
  });

  const markReadMutation = useMutation({
    mutationFn: api.markNotificationRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllReadMutation = useMutation({
    mutationFn: api.markAllNotificationsRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const reassignMutation = useMutation({
    mutationFn: ({ eventId, applicationId }: { eventId: string; applicationId: string }) =>
      api.reassignEvent(eventId, applicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["needs-review"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  if (meQuery.isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] dark:bg-slate-950 text-sm text-slate-500 dark:text-slate-400">
        Loading Job Tracker...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LoginPage onSuccess={() => queryClient.invalidateQueries({ queryKey: ["me"] })} />;
  }

  const user = meQuery.data;
  const applications = appsQuery.data?.results ?? [];
  const needsReviewEvents = needsReviewQuery.data?.results ?? [];

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] dark:bg-slate-950">
      <header className="sticky top-0 z-30 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setActivePage("board")}
              className="flex items-center gap-2 shrink-0 text-left"
            >
              <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-sm">
                <MailCheck className="w-4 h-4" />
              </div>
              <span className="font-bold text-slate-900 dark:text-white text-base tracking-tight">
                Job Tracker
              </span>
            </button>

            {user.gmail_connected || user.imap_connected ? (
              <div className="hidden md:inline-flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => syncMutation.mutate(false)}
                  disabled={syncMutation.isPending}
                  className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs font-medium hover:bg-emerald-100 dark:hover:bg-emerald-900/60 transition"
                  title="Click to trigger manual inbox sync"
                >
                  <span className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
                  </span>
                  <span>
                    {user.gmail_connected && user.imap_connected
                      ? "Gmail & IMAP Connected"
                      : user.imap_connected
                        ? "IMAP Connected"
                        : "Gmail Connected"}{" "}
                    ·{" "}
                    {syncStatusQuery.data?.is_syncing
                      ? "Syncing..."
                      : `Synced ${formatRelativeTime(syncStatusQuery.data?.last_synced_at ?? user.last_synced_at)}`}
                  </span>
                  <RefreshCw
                    className={`w-3 h-3 ${syncMutation.isPending ? "animate-spin" : ""}`}
                  />
                </button>
                <button
                  type="button"
                  onClick={() => syncMutation.mutate(true)}
                  disabled={syncMutation.isPending}
                  className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 text-xs font-medium hover:bg-slate-200 dark:hover:bg-slate-700 transition"
                  title="Scan your Gmail inbox for the past 60 days (2 months)"
                >
                  Backfill 60d
                </button>
              </div>
            ) : (
              <a
                href="/api/auth/google/login/"
                className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-50 dark:bg-blue-950/60 border border-blue-200 dark:border-blue-800 text-blue-700 dark:text-blue-300 text-xs font-medium hover:bg-blue-100"
              >
                Connect Gmail
              </a>
            )}
          </div>

          <div className="flex-1 max-w-md hidden sm:block">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search company, role, or email update..."
                className="w-full pl-9 pr-3 py-1.5 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:bg-white dark:focus:bg-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-100 dark:focus:ring-blue-900 transition"
              />
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {needsReviewEvents.length > 0 && (
              <button
                type="button"
                onClick={() => setReviewModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 text-xs font-medium hover:bg-amber-100"
              >
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Review ({needsReviewEvents.length})</span>
              </button>
            )}

            <div className="inline-flex rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 border border-slate-200 dark:border-slate-700">
              <button
                type="button"
                onClick={() => {
                  setActivePage("board");
                  setViewMode("kanban");
                }}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition ${
                  activePage === "board" && viewMode === "kanban"
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                }`}
              >
                <Columns3 className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Kanban</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setActivePage("board");
                  setViewMode("table");
                }}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition ${
                  activePage === "board" && viewMode === "table"
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                }`}
              >
                <Table2 className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Table</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => setAddModalOpen(true)}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs sm:text-sm font-medium shadow-sm transition"
            >
              <Plus className="w-4 h-4" />
              <span className="hidden lg:inline">Add Job</span>
            </button>

            <NotificationCenter
              unreadCount={notificationsQuery.data?.unread_count ?? 0}
              notifications={notificationsQuery.data?.results ?? []}
              onMarkRead={(id) => markReadMutation.mutate(id)}
              onMarkAllRead={() => markAllReadMutation.mutate()}
              onOpenApplication={(appId) => {
                setActivePage("board");
                setSelectedJobId(appId);
              }}
            />

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle dark mode"
              title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
              className="p-2 rounded-lg text-slate-500 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {isDark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>

            <button
              type="button"
              onClick={() =>
                setActivePage((prev) => (prev === "settings" ? "board" : "settings"))
              }
              aria-label="Settings"
              title="Settings & API Keys"
              className={`p-2 rounded-lg transition ${
                activePage === "settings"
                  ? "bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400"
                  : "text-slate-500 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              <Settings className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={async () => {
                await api.logout();
                queryClient.clear();
              }}
              title={`Sign out (${user.email})`}
              className="p-2 rounded-lg text-slate-500 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {activePage === "settings" ? (
        <SettingsPage
          isDark={isDark}
          onToggleTheme={toggleTheme}
          onBack={() => setActivePage("board")}
        />
      ) : (
        <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
          {syncError && (
            <div className="px-4 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300 flex items-center justify-between">
              <span>{syncError}</span>
              <button type="button" onClick={() => setSyncError(null)}>
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {!onboardingDismissed && settingsQuery.data && (
            <OnboardingChecklist
              settings={settingsQuery.data}
              onOpenSettings={() => setActivePage("settings")}
              onDismiss={() => {
                setOnboardingDismissed(true);
                try {
                  window.localStorage.setItem("jobtracker_onboarding_dismissed", "1");
                } catch {
                  // Ignore storage errors
                }
              }}
            />
          )}

          <KpiStrip
            stats={statsQuery.data}
            actionFilterActive={actionOnly}
            onToggleActionFilter={() => setActionOnly((v) => !v)}
          />

          {viewMode === "kanban" ? (
            <KanbanBoard
              applications={applications}
              onSelectJob={(id) => setSelectedJobId(id)}
              onStatusChange={(id: string, newStatus: ApplicationStatus) =>
                updateStatusMutation.mutate({
                  id,
                  payload: { status: newStatus, is_status_locked: true },
                })
              }
            />
          ) : (
            <TableView
              applications={applications}
              onSelectJob={(id) => setSelectedJobId(id)}
            />
          )}
        </main>
      )}

      <TimelineDrawer
        job={selectedJobQuery.data ?? null}
        onClose={() => setSelectedJobId(null)}
        onUpdate={(id, payload) => updateStatusMutation.mutate({ id, payload })}
        onDelete={(id) => deleteMutation.mutate(id)}
      />

      <AddJobModal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        onCreate={(payload) => createMutation.mutate(payload)}
      />

      <NeedsReviewModal
        open={reviewModalOpen}
        events={needsReviewEvents}
        applications={applications}
        onClose={() => setReviewModalOpen(false)}
        onReassign={(eventId, applicationId) =>
          reassignMutation.mutate({ eventId, applicationId })
        }
      />

      {toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-50 max-w-sm bg-slate-900 text-white rounded-xl shadow-2xl p-4 toast-enter border border-slate-700"
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-blue-300">{toast.title}</p>
              <p className="text-xs text-slate-200 mt-1">{toast.body}</p>
            </div>
            <button
              type="button"
              onClick={dismissToast}
              className="text-slate-400 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          {toast.application_id && (
            <button
              type="button"
              onClick={() => {
                setSelectedJobId(toast.application_id);
                dismissToast();
              }}
              className="mt-2.5 text-xs font-medium text-blue-400 hover:underline"
            >
              View Job →
            </button>
          )}
        </div>
      )}
    </div>
  );
}
