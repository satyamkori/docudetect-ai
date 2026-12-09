import type { ImageResult } from "../../types";
import { StatusBadge } from "../common/StatusBadge";

export function ImageForensicsCard({ images }: { images: ImageResult[] }) {
  if (images.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-6 text-sm text-slate-500 text-center">
        No embedded or standalone images were found in this document.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {images.map((img) => (
        <div
          key={img.id}
          className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-3"
        >
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-sm font-semibold text-slate-900 dark:text-white">
                Image #{img.image_index + 1} ({img.image_format})
              </p>
              <p className="text-xs font-mono text-slate-500">
                {img.source_location} • {img.width}×{img.height}px
              </p>
            </div>
            <StatusBadge value={img.classification} />
          </div>

          <div className="rounded-xl bg-slate-100 dark:bg-slate-800/80 p-3 text-xs space-y-1.5">
            <div className="flex justify-between">
              <span className="text-slate-500">Classifier Status</span>
              <span className="font-mono font-medium">{img.model_status}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Calibrated Synthetic Prob.</span>
              <span className="font-mono font-semibold">
                {img.synthetic_probability !== null && img.synthetic_probability !== undefined
                  ? `${(img.synthetic_probability * 100).toFixed(1)}%`
                  : "Unavailable (no trained weights)"}
              </span>
            </div>
          </div>

          <div>
            <p className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
              Observable CV Signal Forensics (ELA / FFT / Noise)
            </p>
            <div className="grid grid-cols-2 gap-1.5 text-[11px] font-mono">
              {Object.entries(img.observable_signals_json).map(([k, v]) => (
                <div
                  key={k}
                  className="flex justify-between rounded bg-slate-50 dark:bg-slate-800 px-2 py-1"
                >
                  <span className="text-slate-500 truncate mr-2">{k}</span>
                  <span className="text-slate-900 dark:text-slate-100">{String(v)}</span>
                </div>
              ))}
            </div>
          </div>

          <ul className="text-[11px] text-slate-500 dark:text-slate-400 list-disc pl-4 space-y-0.5">
            {img.limitations_notes.map((lim, i) => (
              <li key={i}>{lim}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
