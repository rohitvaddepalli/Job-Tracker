import { AlertTriangle, X } from "lucide-react";
import { useState } from "react";
import type { EmailEvent, JobApplication } from "../types";

interface NeedsReviewModalProps {
  open: boolean;
  events: EmailEvent[];
  applications: JobApplication[];
  onClose: () => void;
  onReassign: (eventId: string, applicationId: string) => void;
}

export function NeedsReviewModal({
  open,
  events,
  applications,
  onClose,
  onReassign,
}: NeedsReviewModalProps) {
  const [selectedApps, setSelectedApps] = useState<Record<string, string>>({});

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 dark:bg-black/60 p-4">
      <div className="w-full max-w-xl bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Needs Review ({events.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-[70vh] overflow-y-auto p-5 space-y-3">
          {events.map((ev) => (
            <div
              key={ev.id}
              className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-900 dark:text-white">{ev.subject}</span>
                <span className="text-[11px] font-mono text-slate-400">
                  {new Date(ev.received_at).toLocaleDateString()}
                </span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400">{ev.ai_summary}</p>
              <div className="flex items-center gap-2 pt-1">
                <select
                  value={selectedApps[ev.id] ?? ""}
                  onChange={(e) =>
                    setSelectedApps((prev) => ({ ...prev, [ev.id]: e.target.value }))
                  }
                  className="flex-1 px-2.5 py-1.5 text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-slate-100"
                >
                  <option value="">Select target application...</option>
                  {applications.map((app) => (
                    <option key={app.id} value={app.id}>
                      {app.company_name} — {app.role_title}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={!selectedApps[ev.id]}
                  onClick={() => {
                    const targetId = selectedApps[ev.id];
                    if (targetId) onReassign(ev.id, targetId);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white text-xs font-medium"
                >
                  Link Email
                </button>
              </div>
            </div>
          ))}
          {events.length === 0 && (
            <p className="text-center text-xs text-slate-400 py-8">
              All follow-up emails are matched cleanly!
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
