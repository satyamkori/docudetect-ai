"""Evaluate a saved DocuDetect AI image classifier on held-out or unseen generator folders."""

import argparse
import json
from pathlib import Path

import joblib
import torch
from torch.utils.data import DataLoader
from torchvision import datasets

from ml.train_image_detector import build_backbone, get_transforms, predict_loader
from ml.train_text_detector import evaluate_predictions


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate saved image detector.")
    parser.add_argument("--model-dir", type=str, default="models/image_detector")
    parser.add_argument("--data-dir", type=str, required=True, help="Directory with real/ and synthetic/ subfolders")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    model_dir = Path(args.model_dir)
    ckpt = torch.load(model_dir / "model.pt", map_location="cpu", weights_only=True)
    calibrator = joblib.load(model_dir / "calibrator.joblib")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_backbone(ckpt["arch"], pretrained=False)
    model.load_state_dict(ckpt["state_dict"])
    model.to(device)

    _, eval_tf = get_transforms(224)
    ds = datasets.ImageFolder(args.data_dir, transform=eval_tf)
    loader = DataLoader(ds, batch_size=args.batch_size, shuffle=False, num_workers=0)
    syn_idx = ds.class_to_idx.get("synthetic", ckpt["synthetic_idx"])

    y_true, p_raw = predict_loader(model, loader, device, syn_idx)
    p_cal = calibrator.predict(p_raw)
    print(json.dumps(evaluate_predictions(y_true, p_cal), indent=2))


if __name__ == "__main__":
    main()
