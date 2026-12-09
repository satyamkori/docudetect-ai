"""
Evaluate a saved DocuDetect AI text detector bundle on any JSONL/HF test dataset.
Reports Precision, Recall, F1, ROC-AUC, FPR, Brier score, ECE, and per-generator breakdown.
"""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np

from ml.train_text_detector import (
    build_feature_matrix,
    evaluate_predictions,
    load_records,
    score_transformer_probs,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate saved text detector bundle.")
    parser.add_argument("--model-dir", type=str, default="models/text_detector")
    parser.add_argument("--dataset-source", choices=["hf_hc3", "hf_raid", "hf_pile", "jsonl"], default="jsonl")
    parser.add_argument("--data-path", type=str, required=True)
    parser.add_argument("--max-samples", type=int, default=2000)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()

    model_dir = Path(args.model_dir)
    manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
    calibrated_clf = joblib.load(model_dir / "xgb_calibrated.joblib")
    tfidf_bundle = joblib.load(model_dir / "tfidf_svd.joblib")

    embedder = None
    if manifest.get("uses_sentence_embeddings") and manifest.get("embedding_model"):
        from sentence_transformers import SentenceTransformer

        embedder = SentenceTransformer(manifest["embedding_model"])

    records = load_records(args.dataset_source, args.data_path, args.max_samples)
    texts = [r["text"] for r in records]
    labels = np.array([r["label"] for r in records], dtype=int)

    transformer_dir = model_dir / "transformer"
    tprobs = (
        score_transformer_probs(texts, transformer_dir)
        if manifest.get("uses_transformer") and transformer_dir.exists()
        else None
    )

    X = build_feature_matrix(
        texts, tfidf_bundle["vectorizer"], tfidf_bundle["svd"], tprobs, embedder
    )
    probs = calibrated_clf.predict_proba(X)[:, 1]
    overall = evaluate_predictions(labels, probs, threshold=args.threshold)

    by_generator: Dict[str, Any] = {}
    gens = sorted({r["generator"] for r in records})
    for gen in gens:
        idx = [i for i, r in enumerate(records) if r["generator"] == gen]
        if len(idx) >= 10:
            by_generator[gen] = evaluate_predictions(labels[idx], probs[idx], threshold=args.threshold)

    report = {"overall": overall, "by_generator": by_generator}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
