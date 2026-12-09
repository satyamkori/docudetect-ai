import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search, Trash2 } from "lucide-react";
import { api } from "../api/client";
import type { DocumentSummary } from "../types";
import { StatusBadge } from "../components/common/StatusBadge";

export function HistoryPage() {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [query, setQuery] = useState("");
  const [fileType, setFileType] = useState("");
  const [loading, setLoading] = useState(true);

  const fetchDocs = async () => {
    setLoading(true);
    try {
      const list = await api.listDocuments({
        q: query || undefined,
        file_type: fileType || undefined,
      });
      setDocs(list);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchDocs();
  }, [fileType]);

  const handleDelete = async (id: string) => {
    await api.deleteDocument(id);
    setDocs((prev) => prev.filter((d) => d.id !== id));
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Document Analysis History
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Search, review, export, or purge previously analyzed documents
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void fetchDocs()}
            placeholder="Search by filename..."
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
        <select
          value={fileType}
          onChange={(e) => setFileType(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="">All Formats</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
          <option value="txt">TXT</option>
          <option value="image">Image</option>
        </select>
        <button
          onClick={() => void fetchDocs()}
          className="rounded-xl bg-slate-900 dark:bg-slate-100 px-4 py-2 text-xs font-semibold text-white dark:text-slate-900"
        >
          Search
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading history...</div>
        ) : docs.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No documents found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 text-slate-500">
                <tr>
                  <th className="py-3 px-4">Filename</th>
                  <th className="py-3 px-4">Format</th>
                  <th className="py-3 px-4">Pages</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Text Signal</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {docs.map((doc) => (
                  <tr key={doc.id}>
                    <td className="py-3 px-4 font-medium text-slate-900 dark:text-white">
                      {doc.original_filename}
                    </td>
                    <td className="py-3 px-4 font-mono uppercase">{doc.file_type}</td>
                    <td className="py-3 px-4">{doc.page_count}</td>
                    <td className="py-3 px-4">
                      <StatusBadge value={doc.status} />
                    </td>
                    <td className="py-3 px-4">
                      {doc.text_overall_label ? <StatusBadge value={doc.text_overall_label} /> : "—"}
                    </td>
                    <td className="py-3 px-4 text-right space-x-3">
                      <Link
                        to={doc.status === "completed" ? `/report/${doc.id}` : `/processing/${doc.id}`}
                        className="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {doc.status === "completed" ? "Report" : "Progress"}
                      </Link>
                      <button
                        onClick={() => void handleDelete(doc.id)}
                        className="inline-flex items-center text-rose-500 hover:text-rose-400"
                        title="Delete document"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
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
