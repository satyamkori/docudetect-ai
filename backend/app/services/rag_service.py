from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.core.logging_config import logger


@dataclass
class CorpusChunk:
    chunk_id: str
    source_id: str
    source_title: str
    source_type: str  # research_corpus | institutional_policy
    content: str


class RagService:
    """
    Retrieval-Augmented Generation retriever over curated forensic literature
    and user-supplied institutional AI policies.
    Uses SentenceTransformers + FAISS when available, with TF-IDF cosine fallback.
    """

    def __init__(self) -> None:
        self.splitter = RecursiveCharacterTextSplitter(chunk_size=750, chunk_overlap=100)
        self._base_chunks: List[CorpusChunk] = []
        self._embedder = None
        self._embedder_checked = False
        self._faiss_available = self._check_faiss()

    def _check_faiss(self) -> bool:
        try:
            import faiss  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_embedder(self):
        if self._embedder_checked:
            return self._embedder
        self._embedder_checked = True
        try:
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(settings.EMBEDDING_MODEL, local_files_only=False)
        except Exception as exc:
            logger.info("SentenceTransformer embedding model unavailable (%s); using TF-IDF retrieval fallback.", exc)
            self._embedder = None
        return self._embedder

    def _load_base_corpus(self) -> List[CorpusChunk]:
        if self._base_chunks:
            return self._base_chunks
        corpus_dir = Path(settings.RAG_CORPUS_DIR)
        chunks: List[CorpusChunk] = []
        if not corpus_dir.exists():
            return chunks

        for md_path in sorted(corpus_dir.glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            first_line = raw.splitlines()[0].lstrip("# ").strip() if raw.splitlines() else md_path.stem
            m = re.search(r"Source ID:\s*([A-Za-z0-9_-]+)", raw)
            source_id = m.group(1) if m else md_path.stem.upper()
            splits = self.splitter.split_text(raw)
            for idx, txt in enumerate(splits):
                chunks.append(
                    CorpusChunk(
                        chunk_id=f"{source_id}#c{idx + 1}",
                        source_id=source_id,
                        source_title=first_line,
                        source_type="research_corpus",
                        content=txt.strip(),
                    )
                )
        self._base_chunks = chunks
        return self._base_chunks

    def list_sources(self, policies: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        seen: Dict[str, Dict[str, str]] = {}
        for c in self._load_base_corpus():
            if c.source_id not in seen:
                seen[c.source_id] = {
                    "source_id": c.source_id,
                    "title": c.source_title,
                    "type": c.source_type,
                }
        for p in policies or []:
            sid = f"POLICY-{p['id'][:8].upper()}"
            seen[sid] = {
                "source_id": sid,
                "title": f"{p['title']} ({p['organization']})",
                "type": "institutional_policy",
            }
        return list(seen.values())

    def _build_all_chunks(self, policies: Optional[List[Dict[str, str]]] = None) -> List[CorpusChunk]:
        all_chunks = list(self._load_base_corpus())
        for p in policies or []:
            sid = f"POLICY-{p['id'][:8].upper()}"
            splits = self.splitter.split_text(p["content"])
            for idx, txt in enumerate(splits):
                all_chunks.append(
                    CorpusChunk(
                        chunk_id=f"{sid}#c{idx + 1}",
                        source_id=sid,
                        source_title=f"{p['title']} ({p['organization']})",
                        source_type="institutional_policy",
                        content=txt.strip(),
                    )
                )
        return all_chunks

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        policies: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        chunks = self._build_all_chunks(policies)
        if not chunks:
            return {"retrieval_backend": "empty_corpus", "chunks": []}

        embedder = self._get_embedder()
        if embedder is not None and self._faiss_available:
            try:
                import faiss

                texts = [c.content for c in chunks]
                doc_embs = embedder.encode(texts, show_progress_bar=False, normalize_embeddings=True)
                doc_embs = np.asarray(doc_embs, dtype=np.float32)
                q_emb = embedder.encode([query], show_progress_bar=False, normalize_embeddings=True)
                q_emb = np.asarray(q_emb, dtype=np.float32)

                index = faiss.IndexFlatIP(doc_embs.shape[1])
                index.add(doc_embs)
                k = min(top_k, len(chunks))
                scores, indices = index.search(q_emb, k)
                hits = []
                for rank, idx in enumerate(indices[0]):
                    if idx < 0:
                        continue
                    c = chunks[int(idx)]
                    hits.append(
                        {
                            "chunk_id": c.chunk_id,
                            "source_id": c.source_id,
                            "source_title": c.source_title,
                            "source_type": c.source_type,
                            "score": round(float(scores[0][rank]), 4),
                            "content": c.content,
                        }
                    )
                return {"retrieval_backend": "sentence_transformers_faiss", "chunks": hits}
            except Exception as exc:
                logger.warning("FAISS retrieval failed (%s); falling back to TF-IDF.", exc)

        # Deterministic TF-IDF cosine similarity fallback
        corpus_texts = [c.content for c in chunks]
        vec = TfidfVectorizer(stop_words="english")
        mat = vec.fit_transform(corpus_texts + [query])
        sims = cosine_similarity(mat[-1], mat[:-1]).flatten()
        top_indices = np.argsort(-sims)[: min(top_k, len(chunks))]
        hits = []
        for idx in top_indices:
            c = chunks[int(idx)]
            hits.append(
                {
                    "chunk_id": c.chunk_id,
                    "source_id": c.source_id,
                    "source_title": c.source_title,
                    "source_type": c.source_type,
                    "score": round(float(sims[int(idx)]), 4),
                    "content": c.content,
                }
            )
        return {"retrieval_backend": "tfidf_cosine_fallback", "chunks": hits}


rag_service = RagService()
