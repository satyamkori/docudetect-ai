import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np

from app.core.config import settings
from app.core.logging_config import logger
from app.services.document_processor import ExtractedParagraph
from ml.text_features import (
    PerplexityEstimator,
    extract_stylometric_features,
    feature_dict_to_vector,
    split_sentences,
)


class TextDetectorService:
    """
    Loads calibrated ML text detection artifacts when present in `models/text_detector/`.
    Never fabricates scores when no trained model exists: marks status as `unavailable`
    while still reporting real observable stylometric diagnostics.
    """

    def __init__(self) -> None:
        self.model_dir = settings.MODEL_DIR / "text_detector"
        self._loaded = False
        self._available = False
        self.manifest: Dict[str, Any] = {}
        self.eval_metrics: Dict[str, Any] = {}
        self.calibrated_clf = None
        self.tfidf_bundle = None
        self.embedder = None
        self.transformer_tokenizer = None
        self.transformer_model = None
        self.perplexity_estimator = PerplexityEstimator()

    def _ensure_loaded(self) -> None:
        if self._loaded and self._available:
            return
        self._loaded = True
        manifest_path = self.model_dir / "manifest.json"
        clf_path = self.model_dir / "xgb_calibrated.joblib"
        tfidf_path = self.model_dir / "tfidf_svd.joblib"

        if not (manifest_path.exists() and clf_path.exists() and tfidf_path.exists()):
            self._available = False
            logger.info("Text detector model bundle not found at %s; running in unavailable/stylometrics-only mode.", self.model_dir)
            return

        try:
            self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            eval_path = self.model_dir / "evaluation_metrics.json"
            if eval_path.exists():
                self.eval_metrics = json.loads(eval_path.read_text(encoding="utf-8"))
            self.calibrated_clf = joblib.load(clf_path)
            self.tfidf_bundle = joblib.load(tfidf_path)

            if self.manifest.get("uses_sentence_embeddings") and self.manifest.get("embedding_model"):
                from sentence_transformers import SentenceTransformer

                self.embedder = SentenceTransformer(self.manifest["embedding_model"])

            transformer_dir = self.model_dir / "transformer"
            if self.manifest.get("uses_transformer") and transformer_dir.exists():
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                self.transformer_tokenizer = AutoTokenizer.from_pretrained(transformer_dir)
                self.transformer_model = AutoModelForSequenceClassification.from_pretrained(transformer_dir)
                self.transformer_model.eval()

            self._available = True
            logger.info("Loaded calibrated text detector: %s", self.manifest.get("model_name"))
        except Exception as exc:
            logger.warning("Failed to load text detector bundle: %s", exc)
            self._available = False

    def get_status(self) -> Dict[str, Any]:
        self._ensure_loaded()
        return {
            "available": self._available,
            "status": "calibrated_model_ready" if self._available else "unavailable",
            "model_name": self.manifest.get("model_name") if self._available else None,
            "manifest": self.manifest if self._available else None,
            "evaluation_metrics": self.eval_metrics if self._available else None,
            "expected_artifact_dir": str(self.model_dir),
        }

    def _predict_transformer(self, texts: List[str]) -> Optional[np.ndarray]:
        if self.transformer_model is None or self.transformer_tokenizer is None:
            return None
        import torch

        probs: List[float] = []
        for txt in texts:
            enc = self.transformer_tokenizer(txt, truncation=True, padding=True, max_length=384, return_tensors="pt")
            with torch.no_grad():
                logits = self.transformer_model(**enc).logits
                p_ai = float(torch.softmax(logits, dim=-1)[0, 1].item())
                probs.append(p_ai)
        return np.array(probs, dtype=np.float32)

    def _build_features(self, texts: List[str]) -> np.ndarray:
        vec = self.tfidf_bundle["vectorizer"]
        svd = self.tfidf_bundle["svd"]
        tfidf_mat = vec.transform(texts)
        svd_feats = svd.transform(tfidf_mat)
        stylo_feats = np.array(
            [feature_dict_to_vector(extract_stylometric_features(t)) for t in texts],
            dtype=np.float32,
        )
        blocks = [stylo_feats, svd_feats.astype(np.float32)]
        t_probs = self._predict_transformer(texts)
        if t_probs is not None:
            blocks.append(t_probs.reshape(-1, 1).astype(np.float32))
        if self.embedder is not None:
            emb = self.embedder.encode(texts, show_progress_bar=False, normalize_embeddings=True)
            blocks.append(np.asarray(emb, dtype=np.float32))
        return np.hstack(blocks)

    def _describe_stylometrics(self, stylo: Dict[str, float], perplexity: Optional[float]) -> List[Dict[str, Any]]:
        signals: List[Dict[str, Any]] = []
        cv = stylo["sentence_len_cv"]
        if stylo["sentence_count"] >= 2:
            signals.append(
                {
                    "feature": "sentence_burstiness_cv",
                    "value": cv,
                    "interpretation": (
                        "Low sentence-length variability (uniform pacing)"
                        if cv < 0.30
                        else "High sentence-length variability (bursty pacing)"
                    ),
                }
            )
        signals.append(
            {
                "feature": "type_token_ratio",
                "value": stylo["type_token_ratio"],
                "interpretation": "Ratio of unique vocabulary tokens to total words in paragraph.",
            }
        )
        if stylo["discourse_marker_rate"] > 0:
            signals.append(
                {
                    "feature": "discourse_marker_rate_per_100w",
                    "value": stylo["discourse_marker_rate"],
                    "interpretation": "Frequency of formal transition markers (e.g., 'moreover', 'furthermore').",
                }
            )
        if perplexity is not None:
            signals.append(
                {
                    "feature": "distilgpt2_perplexity",
                    "value": perplexity,
                    "interpretation": "Causal language-model perplexity (lower values indicate more predictable token sequences).",
                }
            )
        return signals

    def analyze_paragraphs(self, paragraphs: List[ExtractedParagraph]) -> Dict[str, Any]:
        self._ensure_loaded()

        if not paragraphs:
            return {
                "model_status": "calibrated_model_ready" if self._available else "unavailable",
                "model_name": self.manifest.get("model_name") if self._available else None,
                "overall_label": "no_text_extracted",
                "calibrated_ai_prob": None,
                "uncertainty_band": None,
                "summary": {
                    "total_paragraphs": 0,
                    "total_words": 0,
                    "paragraph_counts": {},
                    "word_weighted_proportions": {},
                    "mixed_content_detected": False,
                    "note": "No analyzable text paragraphs were extracted from this document.",
                },
                "paragraphs": [],
            }

        texts = [p.text for p in paragraphs]
        probs: Optional[np.ndarray] = None
        if self._available:
            X = self._build_features(texts)
            probs = self.calibrated_clf.predict_proba(X)[:, 1]

        analyzed_paragraphs: List[Dict[str, Any]] = []
        counts = {
            "human_associated": 0,
            "mixed_or_uncertain": 0,
            "ai_associated": 0,
            "unscored_model_unavailable": 0,
        }
        word_counts_by_class = {k: 0 for k in counts}
        total_words = 0

        for idx, p in enumerate(paragraphs):
            stylo = extract_stylometric_features(p.text)
            ppl = self.perplexity_estimator.score(p.text)
            if ppl is not None:
                stylo["perplexity"] = ppl
            word_cnt = int(stylo["word_count"])
            sent_cnt = len(split_sentences(p.text))
            total_words += word_cnt
            contributions = self._describe_stylometrics(stylo, ppl)

            if probs is None:
                classification = "unscored_model_unavailable"
                p_ai = None
                conf_interval = None
                explanation = (
                    "Calibrated text detector model artifacts are not installed/trained in this environment. "
                    f"Extracted observable stylometrics ({word_cnt} words, {sent_cnt} sentences, "
                    f"sentence-length CV={stylo['sentence_len_cv']:.2f}, TTR={stylo['type_token_ratio']:.2f})."
                )
            else:
                p_ai = round(float(probs[idx]), 4)
                # Uncertainty widens on short paragraphs (< 45 words)
                length_penalty = 0.18 if word_cnt < 25 else (0.11 if word_cnt < 45 else 0.06)
                lower = round(max(0.0, p_ai - length_penalty), 4)
                upper = round(min(1.0, p_ai + length_penalty), 4)
                conf_interval = {"lower": lower, "upper": upper, "half_width": length_penalty}

                if word_cnt < 25:
                    classification = "mixed_or_uncertain"
                    explanation = (
                        f"Paragraph is short ({word_cnt} words < 25-word reliability floor); "
                        f"raw calibrated score {p_ai:.2f} carries wide uncertainty [{lower:.2f}, {upper:.2f}]."
                    )
                elif p_ai >= 0.70:
                    classification = "ai_associated"
                    explanation = (
                        f"Calibrated ensemble assigned elevated AI-associated signal ({p_ai:.2f}, "
                        f"95% heuristic band [{lower:.2f}, {upper:.2f}]). Check stylometrics and RAG caveats."
                    )
                elif p_ai <= 0.30:
                    classification = "human_associated"
                    explanation = (
                        f"Calibrated ensemble assigned low AI-associated signal ({p_ai:.2f}, "
                        f"band [{lower:.2f}, {upper:.2f}]), consistent with human-associated variance."
                    )
                else:
                    classification = "mixed_or_uncertain"
                    explanation = (
                        f"Paragraph falls in the ambiguous intermediate band ({p_ai:.2f}, "
                        f"[{lower:.2f}, {upper:.2f}]), consistent with edited, mixed, or indeterminate text."
                    )

            counts[classification] += 1
            word_counts_by_class[classification] += word_cnt
            analyzed_paragraphs.append(
                {
                    "paragraph_index": p.index,
                    "page_number": p.page_number,
                    "text_excerpt": p.text,
                    "word_count": word_cnt,
                    "sentence_count": sent_cnt,
                    "classification": classification,
                    "ai_probability": p_ai,
                    "confidence_interval": conf_interval,
                    "stylometrics_json": stylo,
                    "feature_contributions": contributions,
                    "explanation": explanation,
                }
            )

        word_props = {
            k: round(v / max(1, total_words), 4) for k, v in word_counts_by_class.items()
        }

        if probs is None:
            return {
                "model_status": "unavailable",
                "model_name": None,
                "overall_label": "unscored_model_unavailable",
                "calibrated_ai_prob": None,
                "uncertainty_band": None,
                "summary": {
                    "total_paragraphs": len(analyzed_paragraphs),
                    "total_words": total_words,
                    "paragraph_counts": counts,
                    "word_weighted_proportions": word_props,
                    "mixed_content_detected": False,
                    "note": (
                        "No trained text detection model is currently loaded under models/text_detector/. "
                        "Observable stylometrics were extracted, and no fabricated AI probability was generated."
                    ),
                },
                "paragraphs": analyzed_paragraphs,
            }

        # Non-naive document-level aggregation: length-weighted log-odds + cross-paragraph variance
        weights = np.array([max(1, ap["word_count"]) for ap in analyzed_paragraphs], dtype=np.float64)
        p_arr = np.clip(probs.astype(np.float64), 1e-4, 1.0 - 1e-4)
        logits = np.log(p_arr / (1.0 - p_arr))
        weighted_logit = float(np.sum(weights * logits) / np.sum(weights))
        doc_score = round(1.0 / (1.0 + math.exp(-weighted_logit)), 4)

        weighted_mean = float(np.sum(weights * p_arr) / np.sum(weights))
        weighted_std = float(math.sqrt(np.sum(weights * ((p_arr - weighted_mean) ** 2)) / np.sum(weights)))

        mixed_detected = (
            (word_props["ai_associated"] >= 0.15 and word_props["human_associated"] >= 0.15)
            or weighted_std >= 0.22
        )

        if mixed_detected:
            overall_label = "mixed_or_uncertain"
        elif doc_score >= 0.70 and word_props["ai_associated"] >= 0.50:
            overall_label = "ai_associated"
        elif doc_score <= 0.30 and word_props["human_associated"] >= 0.50:
            overall_label = "human_associated"
        else:
            overall_label = "mixed_or_uncertain"

        doc_margin = round(max(0.06, min(0.25, 0.06 + weighted_std * 0.5)), 4)
        uncertainty_band = {
            "lower": round(max(0.0, doc_score - doc_margin), 4),
            "upper": round(min(1.0, doc_score + doc_margin), 4),
            "cross_paragraph_std": round(weighted_std, 4),
        }

        return {
            "model_status": "calibrated_model_ready",
            "model_name": self.manifest.get("model_name"),
            "overall_label": overall_label,
            "calibrated_ai_prob": doc_score,
            "uncertainty_band": uncertainty_band,
            "summary": {
                "total_paragraphs": len(analyzed_paragraphs),
                "total_words": total_words,
                "paragraph_counts": counts,
                "word_weighted_proportions": word_props,
                "mixed_content_detected": mixed_detected,
                "cross_paragraph_std": round(weighted_std, 4),
                "aggregation_method": "length_weighted_log_odds_with_mixed_content_variance",
                "note": (
                    "Document-level label reflects length-weighted paragraph signal prevalence and cross-paragraph variance, "
                    "not a naive mean or proof of authorship."
                ),
            },
            "paragraphs": analyzed_paragraphs,
        }


text_detector_service = TextDetectorService()
