import { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileUp, ShieldCheck, UploadCloud } from "lucide-react";
import { api } from "../api/client";

const ALLOWED_EXTS = [".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png"];

export function UploadPage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const navigate = useNavigate();

  const acceptFile = (file: File) => {
    setError(null);
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTS.some((ext) => lower.endsWith(ext))) {
      setError(`Unsupported file format. Accepted: ${ALLOWED_EXTS.join(", ")}`);
      return;
    }
    if (file.size > 25 * 1024 * 1024) {
      setError("File exceeds 25 MB upload limit.");
      return;
    }
    setSelectedFile(file);
  };

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files?.[0]) {
      acceptFile(e.dataTransfer.files[0]);
    }
  }, []);

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setError(null);
    try {
      const doc = await api.uploadDocument(selectedFile);
      navigate(`/processing/${doc.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Upload Document for Forensic Analysis
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Supports native &amp; scanned PDF, DOCX, TXT, JPG, JPEG, and PNG files (max 25 MB).
        </p>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        className={`rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
          dragActive
            ? "border-indigo-500 bg-indigo-500/10"
            : "border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900/60"
        }`}
      >
        <UploadCloud className="h-12 w-12 text-indigo-500 mx-auto mb-3" />
        <p className="text-base font-semibold text-slate-900 dark:text-white">
          Drag and drop your document here
        </p>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Magic-byte validated • Automatic OCR for scanned PDFs &amp; images
        </p>

        <label className="mt-5 inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 dark:bg-slate-100 px-4 py-2 text-xs font-semibold text-white dark:text-slate-900 hover:opacity-90">
          <FileUp className="h-4 w-4" />
          Browse Files
          <input
            type="file"
            className="hidden"
            accept={ALLOWED_EXTS.join(",")}
            onChange={(e) => e.target.files?.[0] && acceptFile(e.target.files[0])}
          />
        </label>

        {selectedFile && (
          <div className="mt-5 rounded-xl bg-slate-100 dark:bg-slate-800 px-4 py-3 text-xs flex items-center justify-between max-w-md mx-auto">
            <span className="font-medium truncate">{selectedFile.name}</span>
            <span className="font-mono text-slate-500 ml-3">
              {(selectedFile.size / 1024).toFixed(1)} KB
            </span>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-500">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 text-xs">
        <div className="flex items-center gap-2.5 text-slate-600 dark:text-slate-300">
          <ShieldCheck className="h-4 w-4 text-emerald-500 shrink-0" />
          <span>
            Files are isolated to your account and subject to your configured retention window.
          </span>
        </div>
        <button
          onClick={handleUpload}
          disabled={!selectedFile || uploading}
          className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          {uploading ? "Uploading..." : "Start Forensic Pipeline"}
        </button>
      </div>
    </div>
  );
}
