import { Bell, CheckCheck } from "lucide-react";
import { useState } from "react";
import type { NotificationItem } from "../types";
import { formatRelativeTime } from "./StatusBadge";

interface NotificationCenterProps {
  unreadCount: number;
  notifications: NotificationItem[];
  onMarkRead: (id: string) => void;
  onMarkAllRead: () => void;
  onOpenApplication: (applicationId: string) => void;
}

export function NotificationCenter({
  unreadCount,
  notifications,
  onMarkRead,
  onMarkAllRead,
  onOpenApplication,
}: NotificationCenterProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        aria-label="Notifications"
        onClick={() => setOpen((v) => !v)}
        className="relative p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition"
      >
        <Bell className="w-4 h-4" />
        {unreadCount > 0 && (
          <span
            data-testid="unread-bell-badge"
            className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-600 text-white text-[10px] font-bold flex items-center justify-center"
          >
            {unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-xl z-50 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <span className="text-sm font-semibold text-slate-900 dark:text-white">Notifications</span>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={onMarkAllRead}
                className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 dark:text-blue-400 hover:text-blue-800"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Mark all read
              </button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
            {notifications.map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => {
                  if (!n.is_read) onMarkRead(n.id);
                  if (n.application_id) {
                    onOpenApplication(n.application_id);
                    setOpen(false);
                  }
                }}
                className={`w-full text-left px-4 py-3 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition ${
                  n.is_read ? "opacity-70" : "bg-blue-50/30 dark:bg-blue-950/30"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900 dark:text-white truncate">
                    {n.title}
                  </span>
                  <span className="text-[11px] font-mono text-slate-400 shrink-0">
                    {formatRelativeTime(n.created_at)}
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1 line-clamp-2">{n.body}</p>
              </button>
            ))}
            {notifications.length === 0 && (
              <div className="py-8 text-center text-xs text-slate-400">
                No notifications yet.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
