"""
DocuDetect AI — Image Authenticity Classifier Training & Calibration Pipeline.

Supports transfer learning with EfficientNet-B0, Vision Transformer (ViT-B/16),
or ResNet-18 CNN, using robustness augmentations (JPEG recompression, resize, crop)
and isotonic probability calibration. Evaluates held-out test split and optional
unseen-generator split.
"""

import argparse
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import random
from typing import Dict, List, Optional, Tuple

import joblib
import numpy as np
from PIL import Image
from sklearn.isotonic import IsotonicRegression
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, models, transforms

from ml.train_text_detector import evaluate_predictions


class RandomJpegCompression:
    """Simulates social/web recompression to reduce brittle format-shortcut learning."""

    def __init__(self, quality_range: Tuple[int, int] = (55, 95), p: float = 0.5) -> None:
        self.quality_range = quality_range
        self.p = p

    def __call__(self, img: Image.Image) -> Image.Image:
        if random.random() > self.p:
            return img
        buf = io.BytesIO()
        q = random.randint(*self.quality_range)
        img.convert("RGB").save(buf, format="JPEG", quality=q)
        buf.seek(0)
        return Image.open(buf).convert("RGB")


def build_backbone(arch: str, pretrained: bool = True) -> nn.Module:
    if arch == "efficientnet_b0":
        weights = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
        net = models.efficientnet_b0(weights=weights)
        in_features = net.classifier[1].in_features
        net.classifier[1] = nn.Linear(in_features, 2)
        return net
    if arch == "vit_b_16":
        weights = models.ViT_B_16_Weights.DEFAULT if pretrained else None
        net = models.vit_b_16(weights=weights)
        in_features = net.heads.head.in_features
        net.heads.head = nn.Linear(in_features, 2)
        return net
    if arch == "resnet18":
        weights = models.ResNet18_Weights.DEFAULT if pretrained else None
        net = models.resnet18(weights=weights)
        in_features = net.fc.in_features
        net.fc = nn.Linear(in_features, 2)
        return net
    raise ValueError(f"Unsupported architecture: {arch}")


def get_transforms(image_size: int = 224) -> Tuple[transforms.Compose, transforms.Compose]:
    train_tf = transforms.Compose(
        [
            RandomJpegCompression(p=0.5),
            transforms.RandomResizedCrop(image_size, scale=(0.75, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize((image_size, image_size)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    return train_tf, eval_tf


@torch.no_grad()
def predict_loader(model: nn.Module, loader: DataLoader, device: str, synthetic_idx: int) -> Tuple[np.ndarray, np.ndarray]:
    model.eval()
    probs: List[float] = []
    labels: List[int] = []
    for imgs, y in loader:
        imgs = imgs.to(device)
        logits = model(imgs)
        p = torch.softmax(logits, dim=-1)[:, synthetic_idx].cpu().numpy()
        probs.extend(p.tolist())
        binary_y = (y.numpy() == synthetic_idx).astype(int)
        labels.extend(binary_y.tolist())
    return np.array(labels, dtype=int), np.array(probs, dtype=np.float32)


def train_image_pipeline(args: argparse.Namespace) -> None:
    data_dir = Path(args.data_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train_tf, eval_tf = get_transforms(224)
    train_ds = datasets.ImageFolder(data_dir / "train", transform=train_tf)
    val_ds = datasets.ImageFolder(data_dir / "val", transform=eval_tf)
    test_ds = datasets.ImageFolder(data_dir / "test", transform=eval_tf)

    if "synthetic" not in train_ds.class_to_idx or "real" not in train_ds.class_to_idx:
        raise ValueError("Expected subfolders named 'real' and 'synthetic' inside train/val/test.")

    synthetic_idx = train_ds.class_to_idx["synthetic"]
    device = "cuda" if torch.cuda.is_available() else "cpu"

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    model = build_backbone(args.arch, pretrained=True).to(device)
    if args.freeze_backbone:
        for name, param in model.named_parameters():
            if not any(k in name for k in ("classifier", "fc", "heads")):
                param.requires_grad = False
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=1e-4
    )
    criterion = nn.CrossEntropyLoss()

    best_val_loss = float("inf")
    best_state = None
    for epoch in range(args.epochs):
        model.train()
        for imgs, y in train_loader:
            imgs, y = imgs.to(device), y.to(device)
            optimizer.zero_grad()
            loss = criterion(model(imgs), y)
            loss.backward()
            optimizer.step()

        # Validation loss
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for imgs, y in val_loader:
                imgs, y = imgs.to(device), y.to(device)
                val_loss += float(criterion(model(imgs), y).item())
        val_loss /= max(1, len(val_loader))
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_state = {k: v.cpu() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    # Fit isotonic probability calibrator on validation split
    y_val, p_val = predict_loader(model, val_loader, device, synthetic_idx)
    calibrator = IsotonicRegression(out_of_bounds="clip")
    calibrator.fit(p_val, y_val)

    y_test, p_test_raw = predict_loader(model, test_loader, device, synthetic_idx)
    p_test_cal = calibrator.predict(p_test_raw)
    heldout_metrics = evaluate_predictions(y_test, p_test_cal)

    unseen_metrics = None
    unseen_dir = data_dir / "unseen_generator"
    if unseen_dir.exists():
        unseen_ds = datasets.ImageFolder(unseen_dir, transform=eval_tf)
        unseen_loader = DataLoader(unseen_ds, batch_size=args.batch_size, shuffle=False, num_workers=2)
        u_syn_idx = unseen_ds.class_to_idx.get("synthetic", synthetic_idx)
        y_u, p_u_raw = predict_loader(model, unseen_loader, device, u_syn_idx)
        p_u_cal = calibrator.predict(p_u_raw)
        unseen_metrics = evaluate_predictions(y_u, p_u_cal)

    torch.save({"arch": args.arch, "state_dict": model.state_dict(), "synthetic_idx": synthetic_idx}, out_dir / "model.pt")
    joblib.dump(calibrator, out_dir / "calibrator.joblib")

    manifest = {
        "model_name": f"{args.arch}-calibrated",
        "arch": args.arch,
        "synthetic_idx": synthetic_idx,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "train_samples": len(train_ds),
        "val_samples": len(val_ds),
        "test_samples": len(test_ds),
    }
    report = {
        "manifest": manifest,
        "heldout_test_metrics": heldout_metrics,
        "unseen_generator_metrics": unseen_metrics,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out_dir / "evaluation_metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DocuDetect AI image authenticity classifier.")
    parser.add_argument("--data-dir", type=str, required=True, help="Root dir containing train/, val/, test/ with real/ and synthetic/ subdirs")
    parser.add_argument("--arch", choices=["efficientnet_b0", "vit_b_16", "resnet18"], default="efficientnet_b0")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--freeze-backbone", action="store_true")
    parser.add_argument("--output-dir", type=str, default="models/image_detector")
    args = parser.parse_args()
    train_image_pipeline(args)


if __name__ == "__main__":
    main()
