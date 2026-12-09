import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Download, FileText, Image as ImageIcon, Layers, Shield, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { DetailedReport } from "../types";
import { CalibrationDisclaimerBanner } from "../components/analysis/CalibrationDisclaimerBanner";
import { ImageForensicsCard } from "../components/analysis/ImageForensicsCard";
import { MetadataForensicsPanel } from "../components/analysis/MetadataForensicsPanel";
import { ParagraphHighlighter } from "../components/analysis/ParagraphHighlighter";
import { RagExplanationPanel } from "../components/analysis/RagExplanationPanel";
import { StatusBadge } from "../components/common/StatusBadge";

type TabKey = "paragraphs" | "images" | "forensics" | "rag" | "raw";

export function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<DetailedReport | null>(null);
  const [tab, setTab] = useState<TabKey>("paragraphs");
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!id) return;
    api
      .getDocumentReport(id)
      .then(setReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load report."));
  }, [id]);

  const handleDownloadPdf = async () => {
    if (!report) return;
    setDownloading(true);
    try {
      await api.downloadPdfReport(report.document.id, report.document.original_filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF download failed.");
    } finally {
      setDownloading(false);
    }
  };

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-sm text-rose-500">
        {error}
      </div>
    );
  }

  if (!report) {
    return <div className="text-sm text-slate-500">Loading forensic report...</div>;
  }

  const wordProps = report.text_summary.word_weighted_proportions || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {report.document.original_filename}
            </h1>
            <StatusBadge value={report.text_overall_label} />
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 font-mono">
            Type: {report.document.file_type.toUpperCase()} • {report.document.page_count} page(s) •{" "}
            {report.text_summary.total_paragraphs} paragraph(s) • {report.images.length} image(s) •{" "}
            {report.ocr_used ? `OCR: ${report.ocr_engine}` : "Native extraction"}
          </p>
        </div>

        {report.pdf_available && (
          <button
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            <Download className="h-4 w-4" />
            {downloading ? "Exporting PDF..." : "Download PDF Report"}
          </button>
        )}
      </div>

      <CalibrationDisclaimerBanner
        textModelStatus={report.text_model_status}
        imageModelStatus={report.image_model_status}
      />

      {/* Executive Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <p className="text-xs font-medium uppercase text-slate-500">Text Detection Summary</p>
          <p className="text-xl font-bold text-slate-900 dark:text-white">
            {report.text_calibrated_ai_prob !== null && report.text_calibrated_ai_prob !== undefined
              ? `${(report.text_calibrated_ai_prob * 100).toFixed(1)}% Weighted Signal`
              : "Unscored (Model Unavailable)"}
          </p>
          {report.text_uncertainty_band && (
            <p className="text-xs font-mono text-slate-500">
              Uncertainty Band: [{(report.text_uncertainty_band.lower * 100).toFixed(1)}% –{" "}
              {(report.text_uncertainty_band.upper * 100).toFixed(1)}%]
            </p>
          )}
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Mixed-content detected:{" "}
            <strong>{report.text_summary.mixed_content_detected ? "Yes" : "No"}</strong>
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <p className="text-xs font-medium uppercase text-slate-500">Word-Weighted Distribution</p>
          <div className="space-y-1.5 text-xs">
            {Object.entries(wordProps).map(([k, val]) => (
              <div key={k} className="flex justify-between">
                <span className="text-slate-600 dark:text-slate-300">{k.replace(/_/g, " ")}</span>
                <span className="font-mono font-semibold">{(val * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
          <p className="text-xs font-medium uppercase text-slate-500">Image &amp; Container Forensics</p>
          <p className="text-sm font-semibold text-slate-900 dark:text-white">
            Image Pipeline: {report.image_model_status.replace(/_/g, " ")}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {report.images.length} image(s) inspected •{" "}
            {report.forensics.inferred_observations?.length || 0} metadata observation(s)
          </p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
        {[
          { key: "paragraphs", label: `Paragraph Analysis (${report.paragraphs.length})`, icon: Layers },
          { key: "images", label: `Image Forensics (${report.images.length})`, icon: ImageIcon },
          { key: "forensics", label: "Metadata Forensics", icon: Shield },
          { key: "rag", label: "RAG Explanation", icon: Sparkles },
          { key: "raw", label: "Extracted Text & Limitations", icon: FileText },
        ].map((item) => (
          <button
            key={item.key}
            onClick={() => setTab(item.key as TabKey)}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
              tab === item.key
                ? "bg-indigo-600 text-white"
                : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <item.icon className="h-3.5 w-3.5" />
            {item.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === "paragraphs" && <ParagraphHighlighter paragraphs={report.paragraphs} />}
      {tab === "images" && <ImageForensicsCard images={report.images} />}
      {tab === "forensics" && <MetadataForensicsPanel forensics={report.forensics} />}
      {tab === "rag" && <RagExplanationPanel rag={report.rag_explanation} />}
      {tab === "raw" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">
              Extracted Document Text
            </h3>
            <pre className="whitespace-pre-wrap text-xs font-mono text-slate-700 dark:text-slate-300 max-h-[500px] overflow-y-auto">
              {report.extracted_text || "(No text extracted)"}
            </pre>
          </div>
          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">
              Methodological &amp; Runtime Limitations
            </h3>
            <ul className="list-disc pl-4 space-y-2 text-xs text-slate-600 dark:text-slate-300">
              {report.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
