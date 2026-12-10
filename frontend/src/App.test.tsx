import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Dashboard } from "./App";
import { api } from "./api/client";
import type { JobApplication } from "./types";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onmessage: ((event: MessageEvent) => void) | null = null;
  close = vi.fn();

  constructor() {
    MockWebSocket.instances.push(this);
  }
}

describe("Dashboard integration", () => {
  it("invalidates applications and increments unread bell on WebSocket notification_new", async () => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);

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

    vi.spyOn(api, "getMe").mockResolvedValue({
      id: "user-1",
      email: "dev@example.com",
      full_name: "Dev",
      gmail_connected: true,
      sync_mode: "polling",
      last_synced_at: null,
      notification_preferences: {
        web_push_enabled: true,
        telegram_chat_id: null,
        notify_on_applied: false,
        notify_on_rejected: false,
        muted_companies: [],
      },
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
