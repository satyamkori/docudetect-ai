import type { ForensicsReport } from "../../types";

export function MetadataForensicsPanel({ forensics }: { forensics: ForensicsReport }) {
  const observable = forensics.observable_metadata || {};
  const inferred = forensics.inferred_observations || [];

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-3 text-xs text-slate-700 dark:text-slate-300">
        <strong>Epistemic Separation:</strong> {forensics.epistemic_note}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Observable Metadata */}
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
            1. Observable Container Metadata (Facts)
          </h4>
          <div className="space-y-2 text-xs">
            {Object.entries(observable).map(([k, v]) => (
              <div
                key={k}
                className="flex flex-col sm:flex-row sm:justify-between gap-1 border-b border-slate-100 dark:border-slate-800 pb-1.5"
              >
                <span className="font-mono text-slate-500">{k}</span>
                <span className="font-mono text-slate-800 dark:text-slate-200 break-all text-right">
                  {typeof v === "object" ? JSON.stringify(v) : String(v ?? "null")}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Inferred Observations */}
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
            2. Inferred Forensic Observations (With Caveats)
          </h4>
          {inferred.length === 0 ? (
            <p className="text-xs text-slate-500">
              No structural or timestamp anomalies observed in container metadata.
            </p>
          ) : (
            <div className="space-y-3">
              {inferred.map((obs, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 p-3 text-xs space-y-1"
                >
                  <span className="inline-block rounded bg-slate-200 dark:bg-slate-700 px-2 py-0.5 font-mono text-[10px] uppercase">
                    {obs.category}
                  </span>
                  <p className="font-medium text-slate-900 dark:text-slate-100">{obs.observation}</p>
                  <p className="text-slate-500 dark:text-slate-400">
                    <strong>Caveat:</strong> {obs.caveat}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
