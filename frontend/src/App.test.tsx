import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Dashboard } from "./App";
import { api } from "./api/client";
import { KanbanBoard } from "./components/KanbanBoard";
import { NeedsReviewModal } from "./components/NeedsReviewModal";
import { OnboardingChecklist } from "./components/OnboardingChecklist";
import { SettingsPage } from "./components/SettingsPage";
import type { EmailEvent, IntegrationSettings, JobApplication } from "./types";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onmessage: ((event: MessageEvent) => void) | null = null;
  close = vi.fn();

  constructor() {
    MockWebSocket.instances.push(this);
  }
}

const sampleApp: JobApplication = {
  id: "app-1",
  company_name: "Stripe",
  role_title: "Backend Engineer",
  status: "applied",
  is_status_locked: false,
  source_platform: "Greenhouse",
  job_url: null,
  salary_range: null,
  location: "Remote",
  notes: "",
  action_required: false,
  next_deadline: null,
  email_count: 1,
  latest_summary: "Application confirmed.",
  gmail_thread_url: null,
  applied_at: new Date().toISOString(),
  last_activity_at: new Date().toISOString(),
};

const baseSettings: IntegrationSettings = {
  gemini_api_key_set: false,
  groq_api_key_set: false,
  openrouter_api_key_set: false,
  opencode_api_key_set: false,
  ollama_base_url: "",
  ollama_model: "qwen3.5:2b",
  google_client_id: "",
  google_client_secret_set: false,
  google_redirect_uri: "http://localhost:8000/api/auth/google/callback/",
  default_backfill_days: 60,
  gmail_connected: false,
  imap_connected: false,
  imap_email: "",
  imap_host: "",
  imap_port: 993,
  notification_preferences: {
    web_push_enabled: true,
    telegram_chat_id: null,
    notify_on_applied: false,
    notify_on_rejected: false,
    muted_companies: [],
  },
};

describe("Dashboard integration", () => {
  it("invalidates applications and increments unread bell on WebSocket notification_new", async () => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);

    vi.spyOn(api, "getMe").mockResolvedValue({
      id: "user-1",
      email: "dev@example.com",
      full_name: "Dev",
      gmail_connected: true,
      imap_connected: false,
      sync_mode: "polling",
      last_synced_at: null,
      notification_preferences: baseSettings.notification_preferences,
    });
    vi.spyOn(api, "getSettings").mockResolvedValue({
      ...baseSettings,
      gmail_connected: true,
      gemini_api_key_set: true,
    });
    const getAppsSpy = vi
      .spyOn(api, "getApplications")
      .mockResolvedValue({ count: 1, results: [sampleApp] });
    vi.spyOn(api, "getStats").mockResolvedValue({
      total_applications: 1,
      active_pipelines: 0,
      response_rate_pct: 0,
      action_required_count: 0,
      by_status: { applied: 1 },
    });
    const getNotifsSpy = vi
      .spyOn(api, "getNotifications")
      .mockResolvedValueOnce({ unread_count: 0, results: [], vapid_public_key: null })
      .mockResolvedValueOnce({ unread_count: 1, results: [], vapid_public_key: null });
    vi.spyOn(api, "getNeedsReviewEvents").mockResolvedValue({ results: [] });
    vi.spyOn(api, "getSyncStatus").mockResolvedValue({
      is_syncing: false,
      last_synced_at: null,
      last_run_emails_scanned: 0,
      last_run_jobs_updated: 0,
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <Dashboard />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Stripe")).toBeInTheDocument();
    });

    const ws = MockWebSocket.instances[0];
    expect(ws).toBeDefined();

    ws.onmessage?.(
      new MessageEvent("message", {
        data: JSON.stringify({
          type: "notification_new",
          payload: {
            notification_id: "n-1",
            application_id: "app-1",
            company_name: "Stripe",
            new_status: "interview",
            event_type: "interview",
            title: "Interview Invite · Stripe",
            body: "Technical screen scheduled.",
            created_at: new Date().toISOString(),
          },
        }),
      })
    );

    await waitFor(() => {
      expect(screen.getByTestId("unread-bell-badge")).toHaveTextContent("1");
      expect(getAppsSpy.mock.calls.length).toBeGreaterThanOrEqual(2);
      expect(getNotifsSpy.mock.calls.length).toBeGreaterThanOrEqual(2);
    });
  });
});

describe("KanbanBoard", () => {
  it("renders all stage columns and opens a job when clicked", () => {
    const onSelectJob = vi.fn();
    const onStatusChange = vi.fn();

    render(
      <KanbanBoard
        applications={[sampleApp]}
        onSelectJob={onSelectJob}
        onStatusChange={onStatusChange}
      />
    );

    expect(screen.getByTestId("kanban-col-applied")).toBeInTheDocument();
    expect(screen.getByTestId("kanban-col-interview")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Stripe"));
    expect(onSelectJob).toHaveBeenCalledWith("app-1");
  });
});

describe("NeedsReviewModal", () => {
  it("allows reassigning an ambiguous email event to an application", () => {
    const onReassign = vi.fn();
    const ev: EmailEvent = {
      id: "ev-1",
      application_id: null,
      gmail_message_id: "msg-1",
      gmail_thread_id: "thr-1",
      gmail_thread_url: "",
      sender_name: "Recruiter",
      sender_email: "hr@stripe.com",
      subject: "Next steps for your application",
      event_type: "interview",
      ai_summary: "Invited to technical screen.",
      ai_confidence: 0.55,
      action_required: true,
      extracted_deadline: null,
      needs_review: true,
      received_at: new Date().toISOString(),
      created_at: new Date().toISOString(),
    };

    render(
      <NeedsReviewModal
        open={true}
        events={[ev]}
        applications={[sampleApp]}
        onClose={vi.fn()}
        onReassign={onReassign}
      />
    );

    fireEvent.change(screen.getByRole("combobox"), { target: { value: "app-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Link Email" }));
    expect(onReassign).toHaveBeenCalledWith("ev-1", "app-1");
  });
});

describe("SettingsPage & OnboardingChecklist", () => {
  it("toggles theme and saves settings", async () => {
    vi.spyOn(api, "getSettings").mockResolvedValue(baseSettings);
    const updateSpy = vi.spyOn(api, "updateSettings").mockResolvedValue(baseSettings);
    const onToggleTheme = vi.fn();

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <SettingsPage isDark={false} onToggleTheme={onToggleTheme} onBack={vi.fn()} />
      </QueryClientProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Dark Mode/i }));
    expect(onToggleTheme).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: /Save Settings/i }));
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalled();
    });
  });

  it("shows onboarding checklist when setup is incomplete and hides when complete", () => {
    const { rerender } = render(
      <OnboardingChecklist
        settings={baseSettings}
        onOpenSettings={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByTestId("onboarding-checklist")).toBeInTheDocument();

    rerender(
      <OnboardingChecklist
        settings={{ ...baseSettings, imap_connected: true, groq_api_key_set: true }}
        onOpenSettings={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.queryByTestId("onboarding-checklist")).not.toBeInTheDocument();
  });
});
