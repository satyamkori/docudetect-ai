import { useEffect, useState } from "react";
import { BookOpen, Search } from "lucide-react";
import { api } from "../api/client";
import type { RagChunk } from "../types";

export function MethodologyPage() {
  const [sources, setSources] = useState<Array<{ source_id: string; title: string; type: string }>>([]);
  const [query, setQuery] = useState("Why do AI text detectors fail on short or non-native text?");
  const [backend, setBackend] = useState("");
  const [chunks, setChunks] = useState<RagChunk[]>([]);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    api.getRagSources().then((res) => setSources(res.sources)).catch(() => {});
  }, []);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setSearching(true);
    try {
      const res = await api.queryRag(query, 4);
      setBackend(res.retrieval_backend);
      setChunks(res.chunks);
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          AI Detection Methodology, Calibration &amp; RAG Knowledge Base
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Transparent scientific principles behind DocuDetect AI and live semantic/lexical retrieval
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-2">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Text &amp; Mixed-Content Architecture
          </h2>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            DocuDetect AI segments documents into paragraphs and extracts burstiness (sentence-length CV),
            type-token lexical diversity, discourse-marker frequency, TF-IDF + SVD, Sentence-Transformer
            embeddings, and optional RoBERTa/DeBERTa/DistilBERT encoder scores. An isotonic-calibrated XGBoost
            meta-classifier scores paragraphs when trained artifacts are loaded, and aggregates them via
            length-weighted log-odds and cross-paragraph variance instead of a naive unweighted mean.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-2">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Image Forensics &amp; Generalization Limits
          </h2>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Embedded and standalone images undergo Error Level Analysis (ELA), 2D FFT high-frequency radial energy
            profiling, Laplacian noise variance, and RGB channel correlation alongside EfficientNet/ViT/CNN
            classification when trained weights exist. Because JPEG recompression and unseen generators degrade
            visual classifiers, results always include explicit limitation notices.
          </p>
        </div>
      </div>

      {/* Live RAG Search */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-5 space-y-4">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-500" />
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Query Forensic &amp; Policy RAG Index
          </h2>
        </div>

        <form onSubmit={runSearch} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 min-w-[260px] rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3.5 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={searching}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Search className="h-3.5 w-3.5" />
            {searching ? "Retrieving..." : "Retrieve Evidence"}
          </button>
        </form>

        {backend && (
          <p className="text-[11px] font-mono text-slate-500">Retrieval backend: {backend}</p>
        )}

        <div className="space-y-2.5">
          {chunks.map((c) => (
            <div
              key={c.chunk_id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 p-3 text-xs"
            >
              <div className="flex justify-between gap-2 font-semibold text-indigo-600 dark:text-indigo-400 mb-1">
                <span>
                  [{c.chunk_id}] {c.source_title}
                </span>
                <span className="font-mono text-slate-500">sim={c.score}</span>
              </div>
              <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{c.content}</p>
            </div>
          ))}
        </div>

        <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
          <p className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-2">
            Indexed Sources ({sources.length})
          </p>
          <div className="flex flex-wrap gap-2">
            {sources.map((s) => (
              <span
                key={s.source_id}
                className="rounded-lg bg-slate-100 dark:bg-slate-800 px-2.5 py-1 text-[11px] font-mono"
              >
                {s.source_id}: {s.title}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
