import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import type { DashboardStats, InstitutionalPolicy } from "../types";

export function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const [retentionHours, setRetentionHours] = useState(user?.retention_hours ?? 72);
  const [autoDelete, setAutoDelete] = useState(user?.auto_delete_raw_files ?? false);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const [policies, setPolicies] = useState<InstitutionalPolicy[]>([]);
  const [title, setTitle] = useState("");
  const [org, setOrg] = useState("");
  const [content, setContent] = useState("");
  const [modelStatus, setModelStatus] = useState<DashboardStats["models_status"] | null>(null);

  useEffect(() => {
    api.listPolicies().then(setPolicies).catch(() => {});
    api.getModelsStatus().then(setModelStatus).catch(() => {});
  }, []);

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    try {
      await api.updateSettings({
        retention_hours: retentionHours,
        preferred_theme: theme,
        auto_delete_raw_files: autoDelete,
      });
      await refreshUser();
      setSavedMsg("Privacy and workspace settings saved.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    const created = await api.createPolicy({
      title,
      organization: org || "My Institution",
      content,
    });
    setPolicies((prev) => [created, ...prev]);
    setTitle("");
    setOrg("");
    setContent("");
  };

  const handleDeletePolicy = async (id: string) => {
    await api.deletePolicy(id);
    setPolicies((prev) => prev.filter((p) => p.id !== id));
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Settings, Privacy Retention &amp; Institutional Policies
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure appearance, document retention lifecycle, and custom AI usage policies for RAG
        </p>
      </div>

      {/* Workspace & Privacy Settings */}
      <form
        onSubmit={handleSavePrefs}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-4"
      >
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
          Privacy &amp; Interface Preferences
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
              Document Retention Window (Hours)
            </label>
            <input
              type="number"
              min={1}
              max={8760}
              value={retentionHours}
              onChange={(e) => setRetentionHours(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
          </div>

          <div>
            <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
              Interface Theme
            </label>
            <select
              value={theme}
              onChange={(e) => setTheme(e.target.value as "light" | "dark")}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            >
              <option value="light">Clean White Mode (Default)</option>
              <option value="dark">Dark Mode</option>
            </select>
          </div>
        </div>

        <label className="flex items-center gap-2.5 text-xs text-slate-700 dark:text-slate-300">
          <input
            type="checkbox"
            checked={autoDelete}
            onChange={(e) => setAutoDelete(e.target.checked)}
            className="rounded border-slate-300"
          />
          Immediately delete raw uploaded file bytes after analysis completes (keep only report)
        </label>

        {savedMsg && <p className="text-xs text-emerald-500">{savedMsg}</p>}

        <button
          type="submit"
          disabled={saving}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          {saving ? "Saving..." : "Save Preferences"}
        </button>
      </form>

      {/* Institutional AI Policy Upload */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
          Institutional AI Usage Policies (Indexed by RAG)
        </h2>

        <form onSubmit={handleAddPolicy} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              type="text"
              required
              minLength={3}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Policy Title (e.g., Editorial AI Disclosure Standard)"
              className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
            <input
              type="text"
              value={org}
              onChange={(e) => setOrg(e.target.value)}
              placeholder="Organization Name"
              className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
          </div>
          <textarea
            required
            minLength={20}
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Paste institutional AI disclosure, review, and escalation rules..."
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 dark:bg-slate-100 px-4 py-2 font-semibold text-white dark:text-slate-900"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Policy to RAG Index
          </button>
        </form>

        <div className="space-y-2">
          {policies.map((p) => (
            <div
              key={p.id}
              className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs"
            >
              <div>
                <p className="font-semibold text-slate-900 dark:text-white">
                  {p.title} ({p.organization})
                </p>
                <p className="text-slate-500 dark:text-slate-400 mt-1 line-clamp-2">{p.content}</p>
              </div>
              <button
                onClick={() => void handleDeletePolicy(p.id)}
                className="text-rose-500 hover:text-rose-400 p-1"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Live System Diagnostics */}
      {modelStatus && (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-2 text-xs">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Backend Model &amp; Service Diagnostics
          </h2>
          <pre className="rounded-xl bg-slate-100 dark:bg-slate-950 p-3 font-mono overflow-x-auto">
            {JSON.stringify(modelStatus, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
