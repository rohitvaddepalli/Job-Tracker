import { CheckCircle2, Circle, Sparkles, X } from "lucide-react";
import type { IntegrationSettings } from "../types";

interface OnboardingChecklistProps {
  settings: IntegrationSettings;
  onOpenSettings: () => void;
  onDismiss: () => void;
}

export function OnboardingChecklist({
  settings,
  onOpenSettings,
  onDismiss,
}: OnboardingChecklistProps) {
  const inboxDone = settings.gmail_connected || settings.imap_connected;
  const llmDone =
    settings.gemini_api_key_set ||
    settings.groq_api_key_set ||
    settings.openrouter_api_key_set ||
    settings.opencode_api_key_set ||
    Boolean(settings.ollama_base_url);

  if (inboxDone && llmDone) return null;

  const steps = [
    {
      label: "Create your Job Tracker account",
      done: true,
    },
    {
      label: "Connect an email inbox (Gmail OAuth or generic IMAP)",
      done: inboxDone,
    },
    {
      label: "Configure at least one free AI provider (Gemini, Groq, OpenRouter, or Ollama)",
      done: llmDone,
    },
  ];

  const completedCount = steps.filter((s) => s.done).length;

  return (
    <section
      data-testid="onboarding-checklist"
      className="bg-gradient-to-r from-blue-50 to-indigo-50 dark:from-blue-950/40 dark:to-indigo-950/30 border border-blue-200 dark:border-blue-800 rounded-xl p-4"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Finish First-Run Setup ({completedCount}/{steps.length})
            </h2>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Complete these steps in Settings to start tracking job emails automatically.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={onOpenSettings}
            className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition"
          >
            Open Settings
          </button>
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss setup checklist"
            className="p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <ul className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-2">
        {steps.map((step) => (
          <li
            key={step.label}
            className="flex items-center gap-2 px-3 py-2 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-blue-100 dark:border-slate-800 text-xs"
          >
            {step.done ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
            ) : (
              <Circle className="w-4 h-4 text-slate-400 shrink-0" />
            )}
            <span
              className={
                step.done
                  ? "text-slate-500 dark:text-slate-400 line-through"
                  : "text-slate-800 dark:text-slate-200 font-medium"
              }
            >
              {step.label}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
