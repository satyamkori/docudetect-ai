import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Cpu,
  FileCheck2,
  FileText,
  Image as ImageIcon,
  UploadCloud,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import type { DashboardStats } from "../types";
import { MetricCard } from "../components/common/MetricCard";
import { StatusBadge } from "../components/common/StatusBadge";

const PIE_COLORS = ["#10b981", "#f59e0b", "#f43f5e", "#64748b", "#8b5cf6"];

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getDashboardSummary()
      .then(setStats)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard."));
  }, []);

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-sm text-rose-500">
        {error}
      </div>
    );
  }

  if (!stats) {
    return <div className="text-sm text-slate-500">Loading forensic workspace metrics...</div>;
  }

  const textChartData = Object.entries(stats.text_breakdown)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name: name.replace(/_/g, " "), value }));

  const imageChartData = Object.entries(stats.image_breakdown)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name: name.replace(/_/g, " "), value }));

  const totalImagesAnalyzed = Object.values(stats.image_breakdown).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Forensic Overview
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Document authenticity activity, model readiness, and calibrated signal distributions
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500"
        >
          <UploadCloud className="h-4 w-4" />
          Analyze New Document
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Documents"
          value={stats.total_documents}
          subtitle={`${stats.completed_documents} completed reports`}
          icon={FileText}
        />
        <MetricCard
          title="Text Pipeline"
          value={stats.models_status.text_detector.available ? "Ready" : "Unavailable"}
          subtitle={
            stats.models_status.text_detector.model_name || "No trained weights in models/text_detector"
          }
          icon={Cpu}
          accent={stats.models_status.text_detector.available ? "text-emerald-500" : "text-amber-500"}
        />
        <MetricCard
          title="Images Inspected"
          value={totalImagesAnalyzed}
          subtitle={
            stats.models_status.image_detector.available
              ? "Calibrated CV classifier active"
              : "Signal forensics active (ELA/FFT)"
          }
          icon={ImageIcon}
          accent="text-indigo-500"
        />
        <MetricCard
          title="RAG & LLM Engine"
          value={stats.models_status.rag_llm.configured ? stats.models_status.rag_llm.provider.toUpperCase() : "Fallback"}
          subtitle={
            stats.models_status.rag_llm.configured
              ? "Live LLM explanations enabled"
              : "Grounded deterministic fallback"
          }
          icon={Activity}
          accent="text-violet-500"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Detection &amp; Submission Trends (Last 14 Active Days)
          </h2>
          {stats.trends.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-500">
              Upload and analyze documents to populate trend analytics.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="human_associated" name="Human-associated" stackId="a" fill="#10b981" />
                  <Bar dataKey="mixed_or_uncertain" name="Mixed/Uncertain" stackId="a" fill="#f59e0b" />
                  <Bar dataKey="ai_associated" name="AI-associated" stackId="a" fill="#f43f5e" />
                  <Bar dataKey="unscored" name="Unscored" stackId="a" fill="#64748b" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-6">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">
              Text Signal Breakdown
            </h2>
            {textChartData.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">No completed text analyses yet.</p>
            ) : (
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={textChartData} dataKey="value" nameKey="name" innerRadius={35} outerRadius={60}>
                      {textChartData.map((_, i) => (
                        <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-2">
              Image Signal Breakdown
            </h2>
            {imageChartData.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">No images analyzed yet.</p>
            ) : (
              <div className="space-y-1.5 text-xs">
                {imageChartData.map((item) => (
                  <div key={item.name} className="flex justify-between rounded bg-slate-100 dark:bg-slate-800 px-2.5 py-1.5">
                    <span className="capitalize">{item.name}</span>
                    <span className="font-mono font-semibold">{item.value}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Documents */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Recent Documents
          </h2>
          <Link to="/history" className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
            View full history →
          </Link>
        </div>

        {stats.recent_documents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-8 text-center">
            <FileCheck2 className="h-8 w-8 text-slate-400 mx-auto mb-2" />
            <p className="text-sm text-slate-600 dark:text-slate-300">No documents analyzed yet.</p>
            <Link to="/upload" className="mt-2 inline-block text-xs font-semibold text-indigo-600 dark:text-indigo-400">
              Upload your first PDF, DOCX, TXT, or Image →
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2.5 pr-4">Document</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Text Signal</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {stats.recent_documents.map((doc) => (
                  <tr key={doc.id}>
                    <td className="py-3 pr-4 font-medium text-slate-900 dark:text-white">
                      {doc.original_filename}
                    </td>
                    <td className="py-3 pr-4 font-mono uppercase">{doc.file_type}</td>
                    <td className="py-3 pr-4">
                      <StatusBadge value={doc.status} />
                    </td>
                    <td className="py-3 pr-4">
                      {doc.text_overall_label ? <StatusBadge value={doc.text_overall_label} /> : "—"}
                    </td>
                    <td className="py-3 text-right">
                      <Link
                        to={doc.status === "completed" ? `/report/${doc.id}` : `/processing/${doc.id}`}
                        className="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {doc.status === "completed" ? "Open Report" : "View Progress"}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
