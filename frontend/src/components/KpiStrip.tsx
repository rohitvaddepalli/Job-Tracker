import { AlertCircle, Briefcase, GitBranch, TrendingUp } from "lucide-react";
import type { ApplicationStats } from "../types";

interface KpiStripProps {
  stats?: ApplicationStats;
  actionFilterActive: boolean;
  onToggleActionFilter: () => void;
}

export function KpiStrip({ stats, actionFilterActive, onToggleActionFilter }: KpiStripProps) {
  return (
    <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Total Applied</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {stats?.total_applications ?? 0}
          </p>
        </div>
        <div className="w-10 h-10 rounded-lg bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 flex items-center justify-center">
          <Briefcase className="w-5 h-5" />
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Active Pipelines</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {stats?.active_pipelines ?? 0}
          </p>
        </div>
        <div className="w-10 h-10 rounded-lg bg-violet-50 dark:bg-violet-950/60 text-violet-600 dark:text-violet-400 flex items-center justify-center">
          <GitBranch className="w-5 h-5" />
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Response Rate</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {stats?.response_rate_pct ?? 0}%
          </p>
        </div>
        <div className="w-10 h-10 rounded-lg bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
          <TrendingUp className="w-5 h-5" />
        </div>
      </div>

      <button
        type="button"
        onClick={onToggleActionFilter}
        className={`text-left border rounded-xl p-4 flex items-center justify-between transition ${
          actionFilterActive
            ? "bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-700 ring-2 ring-amber-200 dark:ring-amber-900"
            : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-amber-300 dark:hover:border-amber-700"
        }`}
      >
        <div>
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Action Required</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {stats?.action_required_count ?? 0}
          </p>
        </div>
        <div className="w-10 h-10 rounded-lg bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400 flex items-center justify-center">
          <AlertCircle className="w-5 h-5" />
        </div>
      </button>
    </section>
  );
}
