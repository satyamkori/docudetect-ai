import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { api } from "../api/client";
import type { DocumentStatus } from "../types";

const STAGES = [
  { key: "queued", label: "File Validation & Queueing" },
  { key: "extracting_text_and_images", label: "Document Parsing, Image Extraction & OCR" },
  { key: "analyzing_metadata_forensics", label: "Container Metadata & Structure Forensics" },
  { key: "running_text_detection", label: "Paragraph Stylometrics & Calibrated Text Detection" },
  { key: "running_image_detection", label: "CV Signal Forensics (ELA/FFT) & Image Classifier" },
  { key: "retrieving_rag_evidence", label: "RAG Retrieval & Grounded Explanation Synthesis" },
  { key: "generating_pdf_report", label: "Generating Downloadable Forensic PDF Report" },
  { key: "completed", label: "Completed" },
];

export function ProcessingPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [status, setStatus] = useState<DocumentStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    const poll = async () => {
      try {
        const res = await api.getDocumentStatus(id);
        if (!active) return;
        setStatus(res);
        if (res.status === "completed") {
          setTimeout(() => navigate(`/report/${id}`), 500);
          return;
        }
        if (res.status !== "failed") {
          setTimeout(poll, 1200);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to poll status.");
        }
      }
    };
    void poll();
    return () => {
      active = false;
    };
  }, [id, navigate]);

  const currentIdx = STAGES.findIndex((s) => s.key === status?.current_stage);

  return (
    <div className="max-w-2xl mx-auto rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-7 space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">
          Running Document Forensic Pipeline
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Progress: {status?.progress_percent ?? 0}% • Stage: {status?.current_stage || "initializing"}
        </p>
      </div>

      <div className="h-2.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
        <div
          className="h-full bg-indigo-600 transition-all duration-300"
          style={{ width: `${status?.progress_percent ?? 5}%` }}
        />
      </div>

      {(error || status?.status === "failed") && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
          <XCircle className="h-4 w-4 shrink-0" />
          <span>{error || status?.error_message || "Analysis pipeline failed."}</span>
        </div>
      )}

      <div className="space-y-2.5">
        {STAGES.map((stage, idx) => {
          const isDone = status?.status === "completed" || (currentIdx >= 0 && idx < currentIdx);
          const isCurrent = status?.status !== "failed" && idx === currentIdx && status?.status !== "completed";
          return (
            <div
              key={stage.key}
              className="flex items-center gap-3 rounded-xl border border-slate-100 dark:border-slate-800 px-3.5 py-2.5 text-xs"
            >
              {isDone ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
              ) : isCurrent ? (
                <Loader2 className="h-4 w-4 text-indigo-500 animate-spin shrink-0" />
              ) : (
                <div className="h-4 w-4 rounded-full border border-slate-300 dark:border-slate-700 shrink-0" />
              )}
              <span
                className={
                  isDone || isCurrent
                    ? "font-medium text-slate-900 dark:text-white"
                    : "text-slate-400"
                }
              >
                {stage.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
