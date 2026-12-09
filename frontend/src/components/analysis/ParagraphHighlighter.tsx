import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { ParagraphResult } from "../../types";
import { StatusBadge } from "../common/StatusBadge";

const BORDER_MAP: Record<string, string> = {
  human_associated: "border-l-4 border-l-emerald-500 bg-emerald-500/5",
  mixed_or_uncertain: "border-l-4 border-l-amber-500 bg-amber-500/5",
  ai_associated: "border-l-4 border-l-rose-500 bg-rose-500/5",
  unscored_model_unavailable: "border-l-4 border-l-slate-400 bg-slate-500/5",
};

export function ParagraphHighlighter({ paragraphs }: { paragraphs: ParagraphResult[] }) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [filter, setFilter] = useState<string>("all");

  const filtered = filter === "all" ? paragraphs : paragraphs.filter((p) => p.classification === filter);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2 text-xs">
          {[
            ["all", "All Paragraphs"],
            ["ai_associated", "AI-Associated"],
            ["mixed_or_uncertain", "Mixed / Uncertain"],
            ["human_associated", "Human-Associated"],
            ["unscored_model_unavailable", "Unscored"],
          ].map(([key, label]) => (
            <button
              key={key}
              onClick={() => setFilter(key)}
              className={`rounded-lg px-3 py-1.5 font-medium transition-colors ${
                filter === key
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          Showing {filtered.length} of {paragraphs.length} paragraphs
        </span>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-6 text-center text-sm text-slate-500">
          No paragraphs match this filter.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((p) => {
            const isOpen = !!expanded[p.id];
            return (
              <div
                key={p.id}
                className={`rounded-xl border border-slate-200 dark:border-slate-800 p-4 ${
                  BORDER_MAP[p.classification] || ""
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-mono font-semibold text-slate-500 dark:text-slate-400">
                      P{p.paragraph_index + 1}
                      {p.page_number ? ` • Page ${p.page_number}` : ""}
                    </span>
                    <StatusBadge value={p.classification} />
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      {p.word_count} words • {p.sentence_count} sentences
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    {p.ai_probability !== null && p.ai_probability !== undefined ? (
                      <span className="text-xs font-mono font-semibold text-slate-800 dark:text-slate-200">
                        Calibrated Signal: {(p.ai_probability * 100).toFixed(1)}%
                        {p.confidence_interval &&
                          ` [${(p.confidence_interval.lower * 100).toFixed(0)}–${(p.confidence_interval.upper * 100).toFixed(0)}%]`}
                      </span>
                    ) : (
                      <span className="text-xs font-mono text-slate-500">Score: N/A (Unscored)</span>
                    )}
                    <button
                      onClick={() => setExpanded((prev) => ({ ...prev, [p.id]: !isOpen }))}
                      className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      {isOpen ? (
                        <>
                          Hide details <ChevronUp className="h-3.5 w-3.5" />
                        </>
                      ) : (
                        <>
                          Stylometrics <ChevronDown className="h-3.5 w-3.5" />
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <p className="mt-2.5 text-sm leading-relaxed text-slate-800 dark:text-slate-200 whitespace-pre-wrap">
                  {p.text_excerpt}
                </p>
                <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">{p.explanation}</p>

                {isOpen && (
                  <div className="mt-3 pt-3 border-t border-slate-200/80 dark:border-slate-800 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div>
                      <p className="font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                        Observable Stylometrics
                      </p>
                      <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px]">
                        {Object.entries(p.stylometrics_json).map(([k, v]) => (
                          <div
                            key={k}
                            className="flex justify-between rounded bg-slate-100 dark:bg-slate-800/80 px-2 py-1"
                          >
                            <span className="text-slate-500">{k}</span>
                            <span className="text-slate-900 dark:text-slate-100">{String(v)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div>
                      <p className="font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                        Feature Signals
                      </p>
                      <ul className="space-y-1.5">
                        {p.feature_contributions.map((fc, idx) => (
                          <li
                            key={idx}
                            className="rounded bg-slate-100 dark:bg-slate-800/80 px-2.5 py-1.5 text-slate-700 dark:text-slate-300"
                          >
                            <span className="font-mono font-semibold">{fc.feature}</span>:{" "}
                            <span className="font-mono">{fc.value}</span> — {fc.interpretation}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
