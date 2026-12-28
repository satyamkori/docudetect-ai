"""
DocuDetect AI — Hybrid Text Detector Training & Calibration Pipeline.

Architecture:
1. Optional fine-tuned Transformer sequence classifier (DistilBERT / RoBERTa / DeBERTa).
2. TF-IDF + TruncatedSVD lexical features + Sentence-Transformer dense embeddings (optional)
   + deterministic stylometric & burstiness features (`ml/text_features.py`).
3. XGBoost meta-classifier trained on combined features.
4. Isotonic / Sigmoid probability calibration on a dedicated calibration split.
5. Evaluation on held-out in-distribution test set AND unseen-generator test set:
   Precision, Recall, F1, ROC-AUC, FPR, Brier score, Expected Calibration Error (ECE).
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from ml.text_features import extract_stylometric_features, feature_dict_to_vector


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (y_prob >= bins[i]) & (y_prob < bins[i + 1] if i < n_bins - 1 else y_prob <= bins[i + 1])
        if np.any(mask):
            bin_acc = float(np.mean(y_true[mask]))
            bin_conf = float(np.mean(y_prob[mask]))
            ece += (np.sum(mask) / len(y_true)) * abs(bin_acc - bin_conf)
    return round(float(ece), 5)


def evaluate_predictions(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> Dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / max(1, fp + tn))
    roc_auc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else None
    return {
        "threshold": threshold,
        "samples": int(len(y_true)),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "false_positive_rate": round(fpr, 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "ece": compute_ece(y_true, y_prob),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def load_records(dataset_source: str, data_path: Optional[str], max_samples: int) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    if dataset_source == "jsonl":
        if not data_path:
            raise ValueError("--data-path is required when --dataset-source=jsonl")
        with open(data_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                if "text" in row and "label" in row:
                    records.append(
                        {
                            "text": str(row["text"]),
                            "label": int(row["label"]),
                            "generator": str(row.get("generator", "unknown")),
                        }
                    )
                if len(records) >= max_samples:
                    break
        return records

    if dataset_source == "hf_hc3":
        from datasets import load_dataset

        ds = load_dataset("Hello-SimpleAI/HC3", "all", split="train")
        for row in ds:
            for h in row.get("human_answers", []) or []:
                if len(h.split()) >= 25:
                    records.append({"text": h, "label": 0, "generator": "human"})
            for a in row.get("chatgpt_answers", []) or []:
                if len(a.split()) >= 25:
                    records.append({"text": a, "label": 1, "generator": "chatgpt"})
            if len(records) >= max_samples:
                break
        return records[:max_samples]

    if dataset_source == "hf_pile":
        from datasets import load_dataset

        ds = load_dataset("artem9k/ai-text-detection-pile", split="train", streaming=True)
        human_cnt = 0
        ai_cnt = 0
        half = max_samples // 2
        for row in ds:
            txt = str(row.get("text", "")).strip()
            src = str(row.get("source", "unknown")).lower()
            if len(txt.split()) < 25:
                continue
            label = 0 if src == "human" else 1
            if label == 0 and human_cnt >= half:
                continue
            if label == 1 and ai_cnt >= half:
                continue
            records.append({"text": txt[:4000], "label": label, "generator": src})
            if label == 0:
                human_cnt += 1
            else:
                ai_cnt += 1
            if len(records) >= max_samples:
                break
        return records

    if dataset_source == "hf_raid":
        from datasets import load_dataset

        ds = load_dataset("liamdugan/raid", split="train", streaming=True)
        human_cnt = 0
        ai_cnt = 0
        half = max_samples // 2
        for row in ds:
            txt = str(row.get("generation", "")).strip()
            model_name = str(row.get("model", "unknown"))
            if len(txt.split()) < 25:
                continue
            label = 0 if model_name.lower() == "human" else 1
            if label == 0 and human_cnt >= half:
                continue
            if label == 1 and ai_cnt >= half:
                continue
            records.append({"text": txt[:4000], "label": label, "generator": model_name})
            if label == 0:
                human_cnt += 1
            else:
                ai_cnt += 1
            if len(records) >= max_samples:
                break
        return records

    raise ValueError(f"Unsupported dataset_source: {dataset_source}")


def fine_tune_transformer(
    train_texts: List[str],
    train_labels: List[int],
    val_texts: List[str],
    val_labels: List[int],
    backbone: str,
    out_dir: Path,
    epochs: int = 2,
    batch_size: int = 16,
) -> Path:
    import torch
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    class TextClsDataset(Dataset):
        def __init__(self, texts: List[str], labels: List[int], tokenizer):
            self.encodings = tokenizer(texts, truncation=True, padding=True, max_length=384)
            self.labels = labels

        def __len__(self) -> int:
            return len(self.labels)

        def __getitem__(self, idx: int):
            item = {k: torch.tensor(v[idx]) for k, v in self.encodings.items()}
            item["labels"] = torch.tensor(self.labels[idx], dtype=torch.long)
            return item

    tokenizer = AutoTokenizer.from_pretrained(backbone)
    model = AutoModelForSequenceClassification.from_pretrained(backbone, num_labels=2)
    train_ds = TextClsDataset(train_texts, train_labels, tokenizer)
    val_ds = TextClsDataset(val_texts, val_labels, tokenizer)

    transformer_dir = out_dir / "transformer"
    args = TrainingArguments(
        output_dir=str(out_dir / "transformer_ckpts"),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        logging_steps=50,
        report_to="none",
        fp16=torch.cuda.is_available(),
    )
    trainer = Trainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds)
    trainer.train()
    model.save_pretrained(transformer_dir)
    tokenizer.save_pretrained(transformer_dir)
    return transformer_dir


def score_transformer_probs(texts: List[str], transformer_dir: Path, batch_size: int = 32) -> np.ndarray:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(transformer_dir)
    model = AutoModelForSequenceClassification.from_pretrained(transformer_dir).to(device)
    model.eval()
    probs: List[float] = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        enc = tokenizer(batch, truncation=True, padding=True, max_length=384, return_tensors="pt").to(device)
        with torch.no_grad():
            logits = model(**enc).logits
            p_ai = torch.softmax(logits, dim=-1)[:, 1].cpu().numpy()
            probs.extend(p_ai.tolist())
    return np.array(probs, dtype=np.float32)


def build_feature_matrix(
    texts: List[str],
    vectorizer: TfidfVectorizer,
    svd: TruncatedSVD,
    transformer_probs: Optional[np.ndarray] = None,
    embedder=None,
) -> np.ndarray:
    tfidf_mat = vectorizer.transform(texts)
    svd_feats = svd.transform(tfidf_mat)
    stylo_feats = np.array(
        [feature_dict_to_vector(extract_stylometric_features(t)) for t in texts],
        dtype=np.float32,
    )
    blocks = [stylo_feats, svd_feats.astype(np.float32)]
    if transformer_probs is not None:
        blocks.append(transformer_probs.reshape(-1, 1).astype(np.float32))
    if embedder is not None:
        emb = embedder.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        blocks.append(np.asarray(emb, dtype=np.float32))
    return np.hstack(blocks)


def train_pipeline(args: argparse.Namespace) -> None:
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records = load_records(args.dataset_source, args.data_path, args.max_samples)
    if len(records) < 100:
        raise RuntimeError(f"Need at least 100 labeled samples to train & calibrate; got {len(records)}.")

    # Separate unseen generator holdout if requested and present
    unseen_records: List[Dict[str, Any]] = []
    in_dist_records: List[Dict[str, Any]] = []
    if args.unseen_generator:
        for r in records:
            if r["generator"].lower() == args.unseen_generator.lower():
                unseen_records.append(r)
            else:
                in_dist_records.append(r)
        # Ensure unseen test set also contains human samples for ROC-AUC/FPR
        if unseen_records:
            human_pool = [r for r in in_dist_records if r["label"] == 0]
            take_n = min(len(unseen_records), len(human_pool) // 3)
            unseen_records.extend(human_pool[:take_n])
            in_dist_records = [r for r in in_dist_records if r not in human_pool[:take_n]]
    else:
        in_dist_records = records

    texts = [r["text"] for r in in_dist_records]
    labels = np.array([r["label"] for r in in_dist_records], dtype=int)

    # Split: 60% train, 20% calibration, 20% held-out test
    x_tr, x_tmp, y_tr, y_tmp = train_test_split(texts, labels, test_size=0.40, stratify=labels, random_state=42)
    x_cal, x_te, y_cal, y_te = train_test_split(x_tmp, y_tmp, test_size=0.50, stratify=y_tmp, random_state=42)

    transformer_dir: Optional[Path] = None
    if getattr(args, "pretrained_detector", None):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        transformer_dir = out_dir / "transformer"
        tok = AutoTokenizer.from_pretrained(args.pretrained_detector)
        mdl = AutoModelForSequenceClassification.from_pretrained(args.pretrained_detector)
        mdl.save_pretrained(transformer_dir)
        tok.save_pretrained(transformer_dir)
    elif not args.skip_transformer:
        transformer_dir = fine_tune_transformer(
            x_tr, y_tr.tolist(), x_cal, y_cal.tolist(), args.backbone, out_dir, epochs=args.epochs
        )

    embedder = None
    if not args.skip_embeddings:
        from sentence_transformers import SentenceTransformer

        embedder = SentenceTransformer(args.embedding_model)

    vectorizer = TfidfVectorizer(max_features=12000, ngram_range=(1, 2), sublinear_tf=True)
    tfidf_tr = vectorizer.fit_transform(x_tr)
    n_comp = min(64, max(2, tfidf_tr.shape[1] - 1))
    svd = TruncatedSVD(n_components=n_comp, random_state=42)
    svd.fit(tfidf_tr)

    tr_tprobs = score_transformer_probs(x_tr, transformer_dir) if transformer_dir else None
    cal_tprobs = score_transformer_probs(x_cal, transformer_dir) if transformer_dir else None
    te_tprobs = score_transformer_probs(x_te, transformer_dir) if transformer_dir else None

    X_tr = build_feature_matrix(x_tr, vectorizer, svd, tr_tprobs, embedder)
    X_cal = build_feature_matrix(x_cal, vectorizer, svd, cal_tprobs, embedder)
    X_te = build_feature_matrix(x_te, vectorizer, svd, te_tprobs, embedder)

    base_xgb = XGBClassifier(
        n_estimators=250,
        max_depth=5,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
    )
    base_xgb.fit(X_tr, y_tr)

    try:
        from sklearn.frozen import FrozenEstimator

        calibrated_clf = CalibratedClassifierCV(FrozenEstimator(base_xgb), method=args.calibration_method)
    except ImportError:
        calibrated_clf = CalibratedClassifierCV(base_xgb, method=args.calibration_method, cv="prefit")
    calibrated_clf.fit(X_cal, y_cal)

    te_probs = calibrated_clf.predict_proba(X_te)[:, 1]
    heldout_metrics = evaluate_predictions(y_te, te_probs)

    unseen_metrics = None
    if unseen_records:
        u_texts = [r["text"] for r in unseen_records]
        u_labels = np.array([r["label"] for r in unseen_records], dtype=int)
        u_tprobs = score_transformer_probs(u_texts, transformer_dir) if transformer_dir else None
        X_unseen = build_feature_matrix(u_texts, vectorizer, svd, u_tprobs, embedder)
        u_probs = calibrated_clf.predict_proba(X_unseen)[:, 1]
        unseen_metrics = evaluate_predictions(u_labels, u_probs)

    joblib.dump(calibrated_clf, out_dir / "xgb_calibrated.joblib")
    joblib.dump({"vectorizer": vectorizer, "svd": svd}, out_dir / "tfidf_svd.joblib")

    backbone_label = args.pretrained_detector or (args.backbone if transformer_dir else ("MiniLM+Stylometric+TFIDF" if embedder is not None else "Stylometric+TFIDF"))
    manifest = {
        "model_name": f"Hybrid-{backbone_label}+XGBoost-{args.calibration_method}",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_source": args.dataset_source,
        "uses_transformer": transformer_dir is not None,
        "transformer_backbone": (args.pretrained_detector or args.backbone) if transformer_dir else None,
        "uses_sentence_embeddings": embedder is not None,
        "embedding_model": args.embedding_model if embedder is not None else None,
        "calibration_method": args.calibration_method,
        "train_samples": len(x_tr),
        "calibration_samples": len(x_cal),
        "heldout_test_samples": len(x_te),
    }
    eval_report = {
        "manifest": manifest,
        "heldout_test_metrics": heldout_metrics,
        "unseen_generator_name": args.unseen_generator,
        "unseen_generator_metrics": unseen_metrics,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out_dir / "evaluation_metrics.json").write_text(json.dumps(eval_report, indent=2), encoding="utf-8")
    print(json.dumps(eval_report, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & calibrate DocuDetect AI text detector.")
    parser.add_argument("--dataset-source", choices=["hf_hc3", "hf_raid", "hf_pile", "jsonl"], default="hf_raid")
    parser.add_argument("--data-path", type=str, default=None)
    parser.add_argument("--max-samples", type=int, default=4000)
    parser.add_argument("--backbone", type=str, default="distilbert-base-uncased")
    parser.add_argument("--pretrained-detector", type=str, default=None)
    parser.add_argument("--embedding-model", type=str, default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--calibration-method", choices=["isotonic", "sigmoid"], default="isotonic")
    parser.add_argument("--unseen-generator", type=str, default=None)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--skip-transformer", action="store_true")
    parser.add_argument("--skip-embeddings", action="store_true")
    parser.add_argument("--output-dir", type=str, default="models/text_detector")
    args = parser.parse_args()
    train_pipeline(args)


if __name__ == "__main__":
    main()
