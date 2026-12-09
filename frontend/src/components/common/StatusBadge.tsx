interface StatusBadgeProps {
  value: string;
}

const STYLES: Record<string, string> = {
  human_associated: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
  real_associated: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
  completed: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
  calibrated_model_ready: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",

  mixed_or_uncertain: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30",
  uncertain: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30",
  processing: "bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/30",
  queued: "bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30",

  ai_associated: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30",
  synthetic_associated: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30",
  failed: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30",

  unavailable: "bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30",
  unscored_model_unavailable: "bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30",
  no_images: "bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30",
  no_text_extracted: "bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30",
};

const LABELS: Record<string, string> = {
  human_associated: "Human-associated signals",
  mixed_or_uncertain: "Mixed / Uncertain signals",
  ai_associated: "AI-associated signals",
  unscored_model_unavailable: "Unscored (Model Unavailable)",
  real_associated: "Real-associated signals",
  synthetic_associated: "Synthetic-associated signals",
  calibrated_model_ready: "Calibrated Model Ready",
  unavailable: "Model Unavailable",
  no_images: "No Images",
  no_text_extracted: "No Text Extracted",
};

export function StatusBadge({ value }: StatusBadgeProps) {
  const cls = STYLES[value] || "bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30";
  const label = LABELS[value] || value.replace(/_/g, " ");
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {label}
    </span>
  );
}
