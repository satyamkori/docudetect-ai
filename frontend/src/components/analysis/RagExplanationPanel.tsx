import type { RagExplanation } from "../../types";

export function RagExplanationPanel({ rag }: { rag: RagExplanation }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-lg bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 px-2.5 py-1 font-mono">
          LLM Status: {rag.llm_status}
        </span>
        <span className="rounded-lg bg-slate-100 dark:bg-slate-800 px-2.5 py-1 font-mono">
          Provider: {rag.llm_provider}
        </span>
        {rag.retrieval_backend && (
          <span className="rounded-lg bg-slate-100 dark:bg-slate-800 px-2.5 py-1 font-mono">
            Retriever: {rag.retrieval_backend}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white">Summary &amp; Flagging Rationale</h4>
          <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">{rag.summary}</p>
          <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
            <strong>Why Flagged / Status:</strong> {rag.why_flagged}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white">Why Results Are Not Proof</h4>
          <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">{rag.why_not_proof}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h5 className="font-semibold text-slate-900 dark:text-white mb-2">Influencing Features</h5>
          <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
            {rag.influencing_features.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h5 className="font-semibold text-slate-900 dark:text-white mb-2">Supporting Evidence</h5>
          <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
            {rag.supporting_evidence.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h5 className="font-semibold text-slate-900 dark:text-white mb-2">What Model Cannot Determine</h5>
          <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
            {rag.what_model_cannot_determine.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
        <h4 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
          Retrieved Forensic &amp; Policy Sources ({rag.retrieved_sources.length})
        </h4>
        <div className="space-y-2.5">
          {rag.retrieved_sources.map((src) => (
            <div
              key={src.chunk_id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                  [{src.chunk_id}] {src.source_title}
                </span>
                <span className="font-mono text-[11px] text-slate-500">
                  {src.source_type} • sim={src.score}
                </span>
              </div>
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{src.content}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
