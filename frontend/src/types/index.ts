export type ApplicationStatus =
  | "applied"
  | "assessment"
  | "interview"
  | "offer"
  | "rejected"
  | "ghosted";

export type EmailEventType =
  | "applied"
  | "assessment"
  | "interview"
  | "offer"
  | "rejected"
  | "recruiter_reply"
  | "other";

export interface EmailEvent {
  id: string;
  application_id: string | null;
  gmail_message_id: string;
  gmail_thread_id: string;
  gmail_thread_url: string;
  sender_name: string;
  sender_email: string;
  subject: string;
  event_type: EmailEventType;
  ai_summary: string;
  ai_confidence: number;
  action_required: boolean;
  extracted_deadline: string | null;
  needs_review: boolean;
  received_at: string;
  created_at: string;
}

export interface JobApplication {
  id: string;
  company_name: string;
  role_title: string;
  status: ApplicationStatus;
  is_status_locked: boolean;
  source_platform: string | null;
  job_url: string | null;
  salary_range: string | null;
  location: string | null;
  notes: string;
  action_required: boolean;
  next_deadline: string | null;
  email_count: number;
  latest_summary: string | null;
  gmail_thread_url: string | null;
  applied_at: string;
  last_activity_at: string;
  events?: EmailEvent[];
}

export interface ApplicationStats {
  total_applications: number;
  active_pipelines: number;
  response_rate_pct: number;
  action_required_count: number;
  by_status: Record<string, number>;
}

export interface NotificationItem {
  id: string;
  application_id: string | null;
  email_event_id: string | null;
  company_name: string | null;
  title: string;
  body: string;
  event_type: EmailEventType;
  is_read: boolean;
  delivered_push: boolean;
  created_at: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  gmail_connected: boolean;
  imap_connected: boolean;
  sync_mode: string;
  last_synced_at: string | null;
  notification_preferences: {
    web_push_enabled: boolean;
    telegram_chat_id: string | null;
    notify_on_applied: boolean;
    notify_on_rejected: boolean;
    muted_companies: string[];
  };
}

export interface SyncStatus {
  is_syncing: boolean;
  last_synced_at: string | null;
  last_run_emails_scanned: number;
  last_run_jobs_updated: number;
}

export interface WebSocketNotificationPayload {
  type: "notification_new";
  payload: {
    notification_id: string;
    application_id: string | null;
    company_name: string;
    new_status: string;
    event_type: EmailEventType;
    title: string;
    body: string;
    created_at: string;
  };
}

export interface IntegrationSettings {
  gemini_api_key_set: boolean;
  groq_api_key_set: boolean;
  openrouter_api_key_set: boolean;
  opencode_api_key_set: boolean;
  ollama_base_url: string;
  ollama_model: string;
  google_client_id: string;
  google_client_secret_set: boolean;
  google_redirect_uri: string;
  default_backfill_days: number;
  gmail_connected: boolean;
  imap_connected: boolean;
  imap_email: string;
  imap_host: string;
  imap_port: number;
  notification_preferences: UserProfile["notification_preferences"];
}
