import { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BookOpen,
  Cpu,
  FileSearch,
  FileUp,
  Image as ImageIcon,
  Layers,
  ShieldAlert,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { usePendingUpload } from "../context/PendingUploadContext";
import { PublicNav } from "../components/layout/PublicNav";

const ALLOWED_EXTS = [".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png"];

const MODULES = [
  {
    icon: FileSearch,
    title: "Multi-Format Ingestion & OCR",
    desc: "Magic-byte validated PDF, DOCX, TXT, and image ingestion with automatic scanned-page detection and Tesseract/PaddleOCR extraction.",
    tag: "PyMuPDF • DOCX • OCR",
  },
  {
    icon: Layers,
    title: "Mixed-Content Paragraph Analysis",
    desc: "Paragraph-by-paragraph segmentation using calibrated Transformer + XGBoost + stylometric signals instead of naive unweighted averages.",
    tag: "NLP • Calibration",
  },
  {
    icon: ImageIcon,
    title: "Image Signal Forensics & CV",
    desc: "Extracts Error Level Analysis (ELA), 2D FFT spectral energy, and noise residuals alongside EfficientNet/ViT classification when trained weights are loaded.",
    tag: "ELA • FFT • ViT",
  },
  {
    icon: Cpu,
    title: "Container & Metadata Auditing",
    desc: "Inspects PDF producer tags, timestamps, font diversity, and DOCX revision history while separating observable facts from inferences.",
    tag: "Metadata Forensics",
  },
  {
    icon: BookOpen,
    title: "Grounded RAG Explanations",
    desc: "Retrieves peer-reviewed limitations, calibration guides, and your institutional AI usage policies to explain every finding without inventing citations.",
    tag: "FAISS • Gemini RAG",
  },
  {
    icon: ShieldAlert,
    title: "Epistemic Integrity Guarantee",
    desc: "Never fabricates random AI percentages. Untrained modules report Unavailable status clearly, and probabilities always include uncertainty.",
    tag: "Non-Proof Standard",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const { pendingFile, setPendingFile } = usePendingUpload();
  const navigate = useNavigate();

  const [selectedFile, setSelectedFile] = useState<File | null>(pendingFile);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const acceptFile = (file: File) => {
    setError(null);
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTS.some((ext) => lower.endsWith(ext))) {
      setError(`Unsupported format. Accepted: ${ALLOWED_EXTS.join(", ")}`);
      return;
    }
    if (file.size > 25 * 1024 * 1024) {
      setError("File exceeds the 25 MB upload limit.");
      return;
    }
    setSelectedFile(file);
    setPendingFile(file);
  };

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files?.[0]) {
      acceptFile(e.dataTransfer.files[0]);
    }
  }, []);

  const handleAnalyze = async () => {
    if (!selectedFile) return;
    setError(null);

    if (!user) {
      setPendingFile(selectedFile);
      navigate("/auth?mode=register");
      return;
    }

    setUploading(true);
    try {
      const doc = await api.uploadDocument(selectedFile);
      setPendingFile(null);
      navigate(`/processing/${doc.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-white via-slate-50 to-slate-100/80 dark:from-slate-950 dark:via-slate-950 dark:to-slate-900">
      <PublicNav />

      <section className="mx-auto max-w-7xl px-4 sm:px-6 pt-12 pb-20">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35 }}
            className="lg:col-span-6"
          >
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-semibold text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              Forensic Document Authenticity &amp; AI Signal Analysis
            </span>
            <h1 className="mt-5 text-4xl sm:text-5xl font-bold tracking-tight text-slate-900 dark:text-white leading-[1.12]">
              Explainable AI Forensics for Documents, Text &amp; Embedded Imagery.
            </h1>
            <p className="mt-5 text-base sm:text-lg text-slate-600 dark:text-slate-300 leading-relaxed max-w-2xl">
              DocuDetect AI combines calibrated NLP detection, computer vision signal forensics,
              container metadata auditing, and Retrieval-Augmented Generation (RAG) to surface
              human-associated, mixed, and AI-associated patterns—with honest uncertainty and zero fabricated scores.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                to={user ? "/dashboard" : "/auth?mode=register"}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 hover:bg-indigo-700 transition-colors"
              >
                {user ? "Open Dashboard" : "Launch Forensic Workspace"}
                <ArrowRight className="h-4 w-4" />
              </Link>
              {!user && (
                <Link
                  to="/auth"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3 text-sm font-semibold text-slate-800 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  Analyst Sign In
                </Link>
              )}
            </div>
          </motion.div>

          {/* Front-Page Drag & Drop Upload System */}
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.08 }}
            className="lg:col-span-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-200/60 dark:border-slate-800 dark:bg-slate-900 dark:shadow-none space-y-4"
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                  Instant Document Scanner
                </p>
                <h2 className="text-base font-bold text-slate-900 dark:text-white mt-0.5">
                  Upload &amp; Analyze Document
                </h2>
              </div>
              <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-500/10 dark:border-emerald-500/30 dark:text-emerald-300">
                PDF • DOCX • TXT • PNG • JPG
              </span>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={onDrop}
              className={`rounded-2xl border-2 border-dashed p-7 text-center transition-colors ${
                dragActive
                  ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-500/10"
                  : "border-slate-300 bg-slate-50/70 dark:border-slate-700 dark:bg-slate-950/60"
              }`}
            >
              <UploadCloud className="h-10 w-10 text-indigo-600 dark:text-indigo-400 mx-auto mb-2.5" />
              <p className="text-sm font-semibold text-slate-900 dark:text-white">
                Drag and drop a file here, or browse
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Magic-byte validated • Automatic OCR for scanned PDFs &amp; images • Max 25 MB
              </p>

              <label className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-200">
                <FileUp className="h-4 w-4" />
                Choose File
                <input
                  type="file"
                  className="hidden"
                  accept={ALLOWED_EXTS.join(",")}
                  onChange={(e) => e.target.files?.[0] && acceptFile(e.target.files[0])}
                />
              </label>

              {selectedFile && (
                <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50/60 dark:border-indigo-500/30 dark:bg-indigo-500/10 px-3.5 py-2.5 text-xs flex items-center justify-between">
                  <span className="font-medium text-slate-900 dark:text-white truncate">
                    {selectedFile.name}
                  </span>
                  <span className="font-mono text-slate-500 ml-3 shrink-0">
                    {(selectedFile.size / 1024).toFixed(1)} KB
                  </span>
                </div>
              )}
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
                {error}
              </div>
            )}

            <button
              type="button"
              onClick={handleAnalyze}
              disabled={!selectedFile || uploading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50 transition-colors"
            >
              {uploading
                ? "Uploading & Starting Pipeline..."
                : user
                ? "Analyze Document Now"
                : selectedFile
                ? "Sign In / Register & Analyze File"
                : "Select a Document Above to Analyze"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </motion.div>
        </div>

        <div className="mt-16 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {MODULES.map((m, i) => (
            <motion.div
              key={m.title}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
              className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm hover:shadow-md hover:border-indigo-200 transition-all dark:border-slate-800 dark:bg-slate-900/70"
            >
              <div className="flex items-center justify-between">
                <div className="inline-flex rounded-xl bg-indigo-50 p-2.5 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400">
                  <m.icon className="h-5 w-5" />
                </div>
                <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400 bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 rounded-full">
                  {m.tag}
                </span>
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">
                {m.title}
              </h3>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
                {m.desc}
              </p>
            </motion.div>
          ))}
        </div>
      </section>
    </div>
  );
}
