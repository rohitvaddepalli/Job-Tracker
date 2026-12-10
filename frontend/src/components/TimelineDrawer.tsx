import { CalendarClock, ExternalLink, Lock, Mail, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { ApplicationStatus, JobApplication } from "../types";
import { EVENT_LABEL, STATUS_CONFIG, companyInitials } from "./StatusBadge";

interface TimelineDrawerProps {
  job: JobApplication | null;
  onClose: () => void;
  onUpdate: (
    id: string,
    payload: Partial<Pick<JobApplication, "status" | "is_status_locked" | "notes" | "action_required">>
  ) => void;
  onDelete: (id: string) => void;
}

export function TimelineDrawer({ job, onClose, onUpdate, onDelete }: TimelineDrawerProps) {
  const [notes, setNotes] = useState("");

  useEffect(() => {
    setNotes(job?.notes ?? "");
  }, [job?.id, job?.notes]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    if (job) {
      window.addEventListener("keydown", onKeyDown);
      return () => window.removeEventListener("keydown", onKeyDown);
    }
  }, [job, onClose]);

  if (!job) return null;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 dark:bg-black/60 backdrop-blur-[1px]">
      <div className="w-full sm:w-[480px] bg-white dark:bg-slate-900 h-full shadow-2xl border-l border-slate-200 dark:border-slate-800 flex flex-col">
        <div className="p-5 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-xl bg-slate-900 dark:bg-slate-800 text-white font-semibold flex items-center justify-center shrink-0">
              {companyInitials(job.company_name)}
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white truncate">
                {job.company_name}
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-400 truncate">{job.role_title}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="timeline-status" className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1">
                Status
              </label>
              <select
                id="timeline-status"
                value={job.status}
                onChange={(e) =>
                  onUpdate(job.id, {
                    status: e.target.value as ApplicationStatus,
                    is_status_locked: true,
                  })
                }
                className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:border-blue-500"
              >
                {Object.entries(STATUS_CONFIG).map(([key, cfg]) => (
                  <option key={key} value={key}>
                    {cfg.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col justify-end gap-2">
              {job.gmail_thread_url && (
                <a
                  href={job.gmail_thread_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition"
                >
                  Open in Gmail <ExternalLink className="w-4 h-4" />
                </a>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-slate-950 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800">
            <span className="inline-flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" />
              {job.is_status_locked
                ? "Stage locked (auto-updates paused)"
                : "Auto-updating from Gmail"}
            </span>
            <button
              type="button"
              onClick={() =>
                onUpdate(job.id, { is_status_locked: !job.is_status_locked })
              }
              className="text-blue-600 dark:text-blue-400 font-medium hover:underline"
            >
              {job.is_status_locked ? "Unlock" : "Lock"}
            </button>
          </div>

          <div>
            <label htmlFor="timeline-notes" className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1">
              Notes
            </label>
            <textarea
              id="timeline-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              onBlur={() => {
                if (notes !== job.notes) {
                  onUpdate(job.id, { notes });
                }
              }}
              placeholder="Add recruiter contacts, prep notes, or compensation details..."
              className="w-full px-3 py-2 text-sm bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-lg text-slate-900 dark:text-slate-100 focus:outline-none focus:bg-white dark:focus:bg-slate-900 focus:border-blue-500"
            />
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-3">
              Chronological Email Timeline ({job.events?.length ?? job.email_count})
            </h3>

            <div className="space-y-4 border-l-2 border-slate-200 dark:border-slate-800 ml-2 pl-4">
              {(job.events ?? []).map((ev) => (
                <div
                  key={ev.id}
                  className="relative bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-3.5"
                >
                  <span className="w-2.5 h-2.5 rounded-full bg-blue-600 ring-4 ring-white dark:ring-slate-900 absolute -left-[22px] top-4" />
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px] font-semibold text-slate-700 dark:text-slate-200">
                      {EVENT_LABEL[ev.event_type] ?? ev.event_type}
                    </span>
                    <span className="text-[11px] font-mono text-slate-400">
                      {new Date(ev.received_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-xs font-medium text-slate-900 dark:text-white mt-1">{ev.subject}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1 mt-0.5">
                    <Mail className="w-3 h-3" />
                    {ev.sender_name ? `${ev.sender_name} <${ev.sender_email}>` : ev.sender_email}
                  </p>
                  <p className="text-xs text-slate-700 dark:text-slate-300 mt-2 leading-relaxed">{ev.ai_summary}</p>

                  {ev.extracted_deadline && (
                    <div className="mt-2.5 flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 text-xs font-medium">
                      <CalendarClock className="w-3.5 h-3.5 shrink-0" />
                      Deadline: {new Date(ev.extracted_deadline).toLocaleString()}
                    </div>
                  )}
                </div>
              ))}
              {(!job.events || job.events.length === 0) && (
                <p className="text-xs text-slate-400">
                  No email events linked to this application yet.
                </p>
              )}
            </div>
          </div>
        </div>

        <div className="p-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-950">
          <button
            type="button"
            onClick={() => onDelete(job.id)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/50 transition"
          >
            <Trash2 className="w-3.5 h-3.5" /> Delete Application
          </button>
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
