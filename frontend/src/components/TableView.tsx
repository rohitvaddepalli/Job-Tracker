import { ArrowUpDown, ExternalLink } from "lucide-react";
import { useState } from "react";
import type { JobApplication } from "../types";
import { StatusBadge, companyInitials, formatRelativeTime } from "./StatusBadge";

interface TableViewProps {
  applications: JobApplication[];
  onSelectJob: (id: string) => void;
}

export function TableView({ applications, onSelectJob }: TableViewProps) {
  const [sortField, setSortField] = useState<"last_activity_at" | "applied_at">(
    "last_activity_at"
  );
  const [sortAsc, setSortAsc] = useState(false);

  const sorted = [...applications].sort((a, b) => {
    const diff = new Date(a[sortField]).getTime() - new Date(b[sortField]).getTime();
    return sortAsc ? diff : -diff;
  });

  const toggleSort = (field: "last_activity_at" | "applied_at") => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(false);
    }
  };

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <th className="py-3 px-4">Company & Role</th>
              <th className="py-3 px-4">Status</th>
              <th className="py-3 px-4">Latest Update (AI Summary)</th>
              <th className="py-3 px-4">Emails</th>
              <th className="py-3 px-4">
                <button
                  type="button"
                  onClick={() => toggleSort("applied_at")}
                  className="inline-flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-200"
                >
                  Applied <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-4">
                <button
                  type="button"
                  onClick={() => toggleSort("last_activity_at")}
                  className="inline-flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-200"
                >
                  Last Activity <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
            {sorted.map((job) => (
              <tr
                key={job.id}
                onClick={() => onSelectJob(job.id)}
                className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 cursor-pointer transition"
              >
                <td className="py-3 px-4">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold flex items-center justify-center shrink-0">
                      {companyInitials(job.company_name)}
                    </div>
                    <div>
                      <div className="font-semibold text-slate-900 dark:text-white">{job.company_name}</div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">{job.role_title}</div>
                    </div>
                  </div>
                </td>
                <td className="py-3 px-4">
                  <StatusBadge status={job.status} />
                </td>
                <td className="py-3 px-4 max-w-xs">
                  <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                    {job.latest_summary || "No emails linked yet"}
                  </p>
                </td>
                <td className="py-3 px-4 text-xs font-mono text-slate-600 dark:text-slate-400">
                  {job.email_count}
                </td>
                <td className="py-3 px-4 text-xs text-slate-500 dark:text-slate-400">
                  {new Date(job.applied_at).toLocaleDateString()}
                </td>
                <td className="py-3 px-4 text-xs font-mono text-slate-500 dark:text-slate-400">
                  {formatRelativeTime(job.last_activity_at)}
                </td>
                <td className="py-3 px-4 text-right" onClick={(e) => e.stopPropagation()}>
                  {job.gmail_thread_url && (
                    <a
                      href={job.gmail_thread_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
                    >
                      Gmail <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </td>
              </tr>
            ))}
            {sorted.length === 0 && (
              <tr>
                <td colSpan={7} className="py-12 text-center text-sm text-slate-400">
                  No matching job applications found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
