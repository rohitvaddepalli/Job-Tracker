import { useDraggable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { Mail } from "lucide-react";
import type { JobApplication } from "../types";
import { companyInitials, formatRelativeTime } from "./StatusBadge";

interface JobCardProps {
  job: JobApplication;
  onSelect: (id: string) => void;
}

export function JobCard({ job, onSelect }: JobCardProps) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: job.id,
    data: { status: job.status },
  });

  const style = transform
    ? { transform: CSS.Translate.toString(transform) }
    : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      onClick={() => onSelect(job.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(job.id);
        }
      }}
      className={`bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-3.5 shadow-sm hover:border-blue-300 dark:hover:border-blue-700 hover:shadow transition cursor-pointer select-none ${
        isDragging ? "opacity-50 scale-[0.98] ring-2 ring-blue-400" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold flex items-center justify-center shrink-0">
            {companyInitials(job.company_name)}
          </div>
          <div className="min-w-0">
            <h4 className="text-sm font-semibold text-slate-900 dark:text-white truncate">
              {job.company_name}
            </h4>
            <p className="text-[13px] text-slate-600 dark:text-slate-400 truncate">{job.role_title}</p>
          </div>
        </div>
        <span className="text-[11px] font-mono text-slate-400 shrink-0">
          {formatRelativeTime(job.last_activity_at)}
        </span>
      </div>

      {job.latest_summary && (
        <p className="mt-2.5 text-xs text-slate-500 dark:text-slate-400 line-clamp-2 leading-relaxed">
          {job.latest_summary}
        </p>
      )}

      <div className="mt-3 pt-2.5 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1.5">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 text-[11px] font-medium">
            <Mail className="w-3 h-3" />
            {job.email_count} {job.email_count === 1 ? "email" : "emails"}
          </span>
          {job.source_platform && (
            <span className="px-2 py-0.5 rounded-md bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 text-[11px] font-medium">
              {job.source_platform}
            </span>
          )}
        </div>

        {job.action_required && (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-amber-700 dark:text-amber-300 text-[11px] font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
            Action Needed
          </span>
        )}
      </div>
    </div>
  );
}
