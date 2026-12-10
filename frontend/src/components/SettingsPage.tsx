import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bell,
  CheckCircle2,
  Cpu,
  Download,
  KeyRound,
  Mail,
  Moon,
  Save,
  Server,
  Sun,
  Unplug,
  Upload,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";

interface SettingsPageProps {
  isDark: boolean;
  onToggleTheme: () => void;
  onBack: () => void;
}

export function SettingsPage({ isDark, onToggleTheme, onBack }: SettingsPageProps) {
  const queryClient = useQueryClient();
  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
  });

  const [googleClientId, setGoogleClientId] = useState("");
  const [googleClientSecret, setGoogleClientSecret] = useState("");
  const [geminiKey, setGeminiKey] = useState("");
  const [groqKey, setGroqKey] = useState("");
  const [openrouterKey, setOpenrouterKey] = useState("");
  const [opencodeKey, setOpencodeKey] = useState("");
  const [ollamaUrl, setOllamaUrl] = useState("");
  const [ollamaModel, setOllamaModel] = useState("qwen3.5:2b");
  const [backfillDays, setBackfillDays] = useState(60);
  const [telegramChatId, setTelegramChatId] = useState("");
  const [notifyApplied, setNotifyApplied] = useState(false);
  const [notifyRejected, setNotifyRejected] = useState(false);
  const [webPushEnabled, setWebPushEnabled] = useState(true);
  const [mutedCompanies, setMutedCompanies] = useState("");
  const [savedBanner, setSavedBanner] = useState(false);

  const [imapEmail, setImapEmail] = useState("");
  const [imapHost, setImapHost] = useState("");
  const [imapPort, setImapPort] = useState(993);
  const [imapPassword, setImapPassword] = useState("");
  const [imapMsg, setImapMsg] = useState<string | null>(null);
  const [importStatus, setImportStatus] = useState<string | null>(null);

  useEffect(() => {
    const s = settingsQuery.data;
    if (!s) return;
    setGoogleClientId(s.google_client_id || "");
    setOllamaUrl(s.ollama_base_url || "");
    setOllamaModel(s.ollama_model || "qwen3.5:2b");
    setBackfillDays(s.default_backfill_days || 60);
    setTelegramChatId(s.notification_preferences.telegram_chat_id || "");
    setNotifyApplied(s.notification_preferences.notify_on_applied);
    setNotifyRejected(s.notification_preferences.notify_on_rejected);
    setWebPushEnabled(s.notification_preferences.web_push_enabled);
    setMutedCompanies((s.notification_preferences.muted_companies || []).join(", "));
    setImapEmail(s.imap_email || "");
    setImapHost(s.imap_host || "");
    setImapPort(s.imap_port || 993);
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.updateSettings(payload),
    onSuccess: () => {
      setGoogleClientSecret("");
      setGeminiKey("");
      setGroqKey("");
      setOpenrouterKey("");
      setOpencodeKey("");
      setSavedBanner(true);
      setTimeout(() => setSavedBanner(false), 3000);
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: api.disconnectGmail,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });

  const imapConnectMutation = useMutation({
    mutationFn: api.connectImap,
    onSuccess: (res) => {
      setImapPassword("");
      setImapMsg(res.detail);
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
    onError: (err) => {
      setImapMsg(err instanceof Error ? err.message : "IMAP connection failed");
    },
  });

  const imapDisconnectMutation = useMutation({
    mutationFn: api.disconnectImap,
    onSuccess: () => {
      setImapMsg("IMAP inbox disconnected.");
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });

  const importMutation = useMutation({
    mutationFn: api.importApplications,
    onSuccess: (res) => {
      setImportStatus(`Imported ${res.imported} applications (${res.skipped} skipped).`);
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
    onError: (err) => {
      setImportStatus(err instanceof Error ? err.message : "Import failed.");
    },
  });

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, unknown> = {
      google_client_id: googleClientId.trim(),
      ollama_base_url: ollamaUrl.trim(),
      ollama_model: ollamaModel.trim() || "qwen3.5:2b",
      default_backfill_days: backfillDays,
      telegram_chat_id: telegramChatId.trim() || null,
      notify_on_applied: notifyApplied,
      notify_on_rejected: notifyRejected,
      web_push_enabled: webPushEnabled,
      muted_companies: mutedCompanies
        .split(",")
        .map((c) => c.trim())
        .filter(Boolean),
    };
    if (googleClientSecret.trim()) payload.google_client_secret = googleClientSecret.trim();
    if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
    if (groqKey.trim()) payload.groq_api_key = groqKey.trim();
    if (openrouterKey.trim()) payload.openrouter_api_key = openrouterKey.trim();
    if (opencodeKey.trim()) payload.opencode_api_key = opencodeKey.trim();
    saveMutation.mutate(payload);
  };

  const data = settingsQuery.data;

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Board
          </button>
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              Settings & Integrations
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Configure API keys (Fernet-encrypted at rest), Gmail sync, and alerts.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onToggleTheme}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
        >
          {isDark ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5" />}
          <span>{isDark ? "Light Mode" : "Dark Mode"}</span>
        </button>
      </div>

      {savedBanner && (
        <div className="px-4 py-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          Settings saved and encrypted securely.
        </div>
      )}

      {saveMutation.isError && (
        <div className="px-4 py-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-300">
          {saveMutation.error instanceof Error ? saveMutation.error.message : "Failed to save settings."}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        {/* Google OAuth & Gmail */}
        <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Mail className="w-4 h-4 text-blue-600 dark:text-blue-400" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Google OAuth & Gmail Sync
              </h2>
            </div>
            {data?.gmail_connected ? (
              <button
                type="button"
                onClick={() => disconnectMutation.mutate()}
                disabled={disconnectMutation.isPending}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs font-medium hover:bg-rose-100"
              >
                <Unplug className="w-3.5 h-3.5" /> Disconnect Gmail
              </button>
            ) : (
              <a
                href="/api/auth/google/login/"
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
              >
                Connect Gmail
              </a>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="settings-google-client-id" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Google OAuth Client ID
              </label>
              <input
                id="settings-google-client-id"
                value={googleClientId}
                onChange={(e) => setGoogleClientId(e.target.value)}
                placeholder="123456.apps.googleusercontent.com"
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="settings-google-client-secret" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Google Client Secret
                </label>
                {data?.google_client_secret_set && (
                  <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    Configured
                  </span>
                )}
              </div>
              <input
                id="settings-google-client-secret"
                type="password"
                value={googleClientSecret}
                onChange={(e) => setGoogleClientSecret(e.target.value)}
                placeholder={data?.google_client_secret_set ? "•••••••• (leave blank to keep)" : "GOCSPX-..."}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="settings-redirect-uri" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Authorized Redirect URI
              </label>
              <input
                id="settings-redirect-uri"
                readOnly
                value={data?.google_redirect_uri || "http://localhost:8000/api/auth/google/callback/"}
                className="w-full px-3 py-2 text-xs font-mono bg-slate-100 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-600 dark:text-slate-400"
              />
            </div>
            <div>
              <label htmlFor="settings-backfill-days" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Default Backfill Window (Days)
              </label>
              <input
                id="settings-backfill-days"
                type="number"
                min={1}
                max={180}
                value={backfillDays}
                onChange={(e) => setBackfillDays(Number(e.target.value) || 60)}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>
        </section>

        {/* AI Email Parser Keys */}
        <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-violet-600 dark:text-violet-400" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              AI Email Parser ($0 Free-Tier Stack)
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="settings-gemini-key" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Google AI Studio Key (gemma-4-31b-it)
                </label>
                {data?.gemini_api_key_set && (
                  <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    Configured
                  </span>
                )}
              </div>
              <input
                id="settings-gemini-key"
                type="password"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder={data?.gemini_api_key_set ? "•••••••• (leave blank to keep)" : "AIzaSy..."}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="settings-groq-key" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Groq API Key (Fallback)
                </label>
                {data?.groq_api_key_set && (
                  <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    Configured
                  </span>
                )}
              </div>
              <input
                id="settings-groq-key"
                type="password"
                value={groqKey}
                onChange={(e) => setGroqKey(e.target.value)}
                placeholder={data?.groq_api_key_set ? "•••••••• (leave blank to keep)" : "gsk_..."}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="settings-openrouter-key" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  OpenRouter API Key (Fallback)
                </label>
                {data?.openrouter_api_key_set && (
                  <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    Configured
                  </span>
                )}
              </div>
              <input
                id="settings-openrouter-key"
                type="password"
                value={openrouterKey}
                onChange={(e) => setOpenrouterKey(e.target.value)}
                placeholder={data?.openrouter_api_key_set ? "•••••••• (leave blank to keep)" : "sk-or-v1-..."}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="settings-opencode-key" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  OpenCode API Key (Fallback)
                </label>
                {data?.opencode_api_key_set && (
                  <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    Configured
                  </span>
                )}
              </div>
              <input
                id="settings-opencode-key"
                type="password"
                value={opencodeKey}
                onChange={(e) => setOpencodeKey(e.target.value)}
                placeholder={data?.opencode_api_key_set ? "•••••••• (leave blank to keep)" : "sk-..."}
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100 dark:border-slate-800">
            <div>
              <label htmlFor="settings-ollama-url" className="flex items-center gap-1.5 text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                <Cpu className="w-3.5 h-3.5 text-slate-400" /> Local Ollama Base URL
              </label>
              <input
                id="settings-ollama-url"
                value={ollamaUrl}
                onChange={(e) => setOllamaUrl(e.target.value)}
                placeholder="http://host.docker.internal:11434"
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label htmlFor="settings-ollama-model" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Ollama Model
              </label>
              <input
                id="settings-ollama-model"
                value={ollamaModel}
                onChange={(e) => setOllamaModel(e.target.value)}
                placeholder="qwen3.5:2b"
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>
        </section>

        {/* Notifications */}
        <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-amber-600 dark:text-amber-400" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Notification Preferences
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-slate-700 dark:text-slate-300">
            <label className="flex items-center gap-2 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={webPushEnabled}
                onChange={(e) => setWebPushEnabled(e.target.checked)}
                className="rounded text-blue-600"
              />
              Enable Web Push alerts
            </label>
            <label className="flex items-center gap-2 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={notifyApplied}
                onChange={(e) => setNotifyApplied(e.target.checked)}
                className="rounded text-blue-600"
              />
              Notify on Applied confirmations
            </label>
            <label className="flex items-center gap-2 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={notifyRejected}
                onChange={(e) => setNotifyRejected(e.target.checked)}
                className="rounded text-blue-600"
              />
              Notify on Rejections
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="settings-telegram-chat-id" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Telegram Chat ID (Optional)
              </label>
              <input
                id="settings-telegram-chat-id"
                value={telegramChatId}
                onChange={(e) => setTelegramChatId(e.target.value)}
                placeholder="e.g. 123456789"
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>

            <div>
              <label htmlFor="settings-muted-companies" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Muted Companies (comma-separated)
              </label>
              <input
                id="settings-muted-companies"
                value={mutedCompanies}
                onChange={(e) => setMutedCompanies(e.target.value)}
                placeholder="e.g. SpamCorp, Recruiting Agency"
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>
        </section>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saveMutation.isPending}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium shadow-sm transition"
          >
            <Save className="w-4 h-4" />
            {saveMutation.isPending ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>

      {/* Generic IMAP Inbox */}
      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Server className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Generic IMAP Inbox (Outlook, iCloud, Fastmail, Yahoo, Proton Bridge)
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Use an app-specific password. Credentials are Fernet-encrypted at rest.
              </p>
            </div>
          </div>
          {data?.imap_connected && (
            <button
              type="button"
              onClick={() => imapDisconnectMutation.mutate()}
              disabled={imapDisconnectMutation.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs font-medium hover:bg-rose-100"
            >
              <Unplug className="w-3.5 h-3.5" /> Disconnect IMAP
            </button>
          )}
        </div>

        {imapMsg && (
          <div className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-300">
            {imapMsg}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="settings-imap-email" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
              Email Address
            </label>
            <input
              id="settings-imap-email"
              type="email"
              value={imapEmail}
              onChange={(e) => setImapEmail(e.target.value)}
              placeholder="you@fastmail.com"
              className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label htmlFor="settings-imap-host" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
              IMAP Host
            </label>
            <input
              id="settings-imap-host"
              value={imapHost}
              onChange={(e) => setImapHost(e.target.value)}
              placeholder="imap.fastmail.com"
              className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label htmlFor="settings-imap-port" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
              IMAP Port (SSL)
            </label>
            <input
              id="settings-imap-port"
              type="number"
              value={imapPort}
              onChange={(e) => setImapPort(Number(e.target.value) || 993)}
              className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label htmlFor="settings-imap-password" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
              App Password
            </label>
            <input
              id="settings-imap-password"
              type="password"
              value={imapPassword}
              onChange={(e) => setImapPassword(e.target.value)}
              placeholder={data?.imap_connected ? "•••••••• (connected)" : "App-specific password"}
              className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="button"
            disabled={
              imapConnectMutation.isPending || !imapEmail.trim() || !imapHost.trim() || !imapPassword
            }
            onClick={() =>
              imapConnectMutation.mutate({
                email_address: imapEmail.trim(),
                imap_host: imapHost.trim(),
                imap_port: imapPort,
                use_ssl: true,
                username: imapEmail.trim(),
                password: imapPassword,
              })
            }
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-xs font-medium transition"
          >
            {imapConnectMutation.isPending ? "Testing & Connecting..." : "Test & Connect IMAP"}
          </button>
        </div>
      </section>

      {/* Import & Export Data */}
      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Import & Export Applications (CSV / JSON)
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Migrate spreadsheets from Notion, Excel, or Huntr, or export your data anytime.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <a
              href={api.exportApplicationsUrl("csv")}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            >
              <Download className="w-3.5 h-3.5" /> Export CSV
            </a>
            <a
              href={api.exportApplicationsUrl("json")}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            >
              <Download className="w-3.5 h-3.5" /> Export JSON
            </a>
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium cursor-pointer transition">
              <Upload className="w-3.5 h-3.5" />
              <span>{importMutation.isPending ? "Importing..." : "Import CSV / JSON"}</span>
              <input
                type="file"
                accept=".csv,.json,text/csv,application/json"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) importMutation.mutate(file);
                  e.target.value = "";
                }}
              />
            </label>
          </div>
        </div>
        {importStatus && (
          <div className="px-3 py-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-700 dark:text-emerald-300">
            {importStatus}
          </div>
        )}
      </section>
    </div>
  );
}
