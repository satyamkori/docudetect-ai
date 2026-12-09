import io
import json
from typing import Any, Dict, List
import cv2
import joblib
import numpy as np
from PIL import Image

from app.core.config import settings
from app.core.logging_config import logger
from app.services.document_processor import ExtractedImage

IMAGE_LIMITATIONS = [
    "AI image detectors can degrade sharply after JPEG recompression, social media resizing, screenshots, or heavy cropping.",
    "Generalization to unseen diffusion/GAN generators not represented in training data is not guaranteed.",
    "Frequency-domain and Error Level Analysis (ELA) metrics are observable signal properties, not standalone proof of synthetic generation.",
]


class ImageDetectorService:
    """
    Analyzes embedded or standalone images:
    - Always computes deterministic CV signal forensics (ELA, 2D FFT, Laplacian noise, channel correlation).
    - Runs trained EfficientNet/ViT/ResNet classifier ONLY when artifacts exist in `models/image_detector/`.
    """

    def __init__(self) -> None:
        self.model_dir = settings.MODEL_DIR / "image_detector"
        self._loaded = False
        self._available = False
        self.manifest: Dict[str, Any] = {}
        self.eval_metrics: Dict[str, Any] = {}
        self.model = None
        self.calibrator = None
        self.synthetic_idx = 1
        self.eval_tf = None

    def _ensure_loaded(self) -> None:
        if self._loaded and self._available:
            return
        self._loaded = True
        ckpt_path = self.model_dir / "model.pt"
        cal_path = self.model_dir / "calibrator.joblib"
        manifest_path = self.model_dir / "manifest.json"
        if not (ckpt_path.exists() and cal_path.exists() and manifest_path.exists()):
            self._available = False
            logger.info("Image detector model bundle not found at %s; running in unavailable/signal-forensics mode.", self.model_dir)
            return

        try:
            import torch
            from ml.train_image_detector import build_backbone, get_transforms

            self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            eval_path = self.model_dir / "evaluation_metrics.json"
            if eval_path.exists():
                self.eval_metrics = json.loads(eval_path.read_text(encoding="utf-8"))
            ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
            self.model = build_backbone(ckpt["arch"], pretrained=False)
            self.model.load_state_dict(ckpt["state_dict"])
            self.model.eval()
            self.synthetic_idx = int(ckpt.get("synthetic_idx", 1))
            self.calibrator = joblib.load(cal_path)
            _, self.eval_tf = get_transforms(224)
            self._available = True
            logger.info("Loaded calibrated image detector: %s", self.manifest.get("model_name"))
        except Exception as exc:
            logger.warning("Failed to load image detector bundle: %s", exc)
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

    def _compute_signal_forensics(self, image_bytes: bytes) -> Dict[str, Any]:
        with Image.open(io.BytesIO(image_bytes)) as pil_img:
            rgb_pil = pil_img.convert("RGB")
            rgb = np.array(rgb_pil)

            # Error Level Analysis (ELA) at JPEG Q=90
            buf = io.BytesIO()
            rgb_pil.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            with Image.open(buf) as recomp_pil:
                recomp = np.array(recomp_pil.convert("RGB"))

        diff = np.abs(rgb.astype(np.float32) - recomp.astype(np.float32))
        ela_mean = float(np.mean(diff))
        ela_std = float(np.std(diff))
        ela_p95 = float(np.percentile(diff, 95))

        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        # 2D FFT high-frequency radial energy ratio
        f = np.fft.fft2(gray.astype(np.float32))
        fshift = np.fft.fftshift(f)
        mag = np.abs(fshift)
        h, w = gray.shape
        cy, cx = h // 2, w // 2
        yy, xx = np.ogrid[:h, :w]
        dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
        max_r = max(1.0, min(cy, cx))
        high_mask = dist >= (0.45 * max_r)
        fft_high_ratio = float(np.sum(mag[high_mask]) / max(1e-6, np.sum(mag)))

        # Inter-channel correlation
        r_flat = rgb[:, :, 0].ravel().astype(np.float32)
        g_flat = rgb[:, :, 1].ravel().astype(np.float32)
        b_flat = rgb[:, :, 2].ravel().astype(np.float32)
        rg_corr = float(np.corrcoef(r_flat, g_flat)[0, 1]) if np.std(r_flat) > 0 and np.std(g_flat) > 0 else 0.0
        gb_corr = float(np.corrcoef(g_flat, b_flat)[0, 1]) if np.std(g_flat) > 0 and np.std(b_flat) > 0 else 0.0

        return {
            "ela_residual_mean": round(ela_mean, 4),
            "ela_residual_std": round(ela_std, 4),
            "ela_residual_p95": round(ela_p95, 4),
            "laplacian_sharpness_var": round(lap_var, 4),
            "fft_high_freq_energy_ratio": round(fft_high_ratio, 4),
            "rgb_rg_correlation": round(rg_corr, 4),
            "rgb_gb_correlation": round(gb_corr, 4),
        }

    def analyze_images(self, images: List[ExtractedImage]) -> Dict[str, Any]:
        self._ensure_loaded()
        if not images:
            return {
                "model_status": "no_images",
                "model_name": None,
                "summary": {
                    "total_images": 0,
                    "counts": {},
                    "note": "No embedded or standalone images found in document.",
                },
                "images": [],
            }

        results: List[Dict[str, Any]] = []
        counts = {
            "real_associated": 0,
            "uncertain": 0,
            "synthetic_associated": 0,
            "unscored_model_unavailable": 0,
        }

        for img in images:
            signals = self._compute_signal_forensics(img.image_bytes)
            if not self._available:
                classification = "unscored_model_unavailable"
                syn_prob = None
                status = "unavailable"
            else:
                import torch

                with Image.open(io.BytesIO(img.image_bytes)) as pil_img:
                    tensor = self.eval_tf(pil_img.convert("RGB")).unsqueeze(0)
                with torch.no_grad():
                    logits = self.model(tensor)
                    raw_p = float(torch.softmax(logits, dim=-1)[0, self.synthetic_idx].item())
                syn_prob = round(float(self.calibrator.predict([raw_p])[0]), 4)
                status = "calibrated_model_ready"
                if syn_prob >= 0.70:
                    classification = "synthetic_associated"
                elif syn_prob <= 0.30:
                    classification = "real_associated"
                else:
                    classification = "uncertain"

            counts[classification] += 1
            results.append(
                {
                    "image_index": img.index,
                    "source_location": img.source_location,
                    "image_format": img.image_format,
                    "width": img.width,
                    "height": img.height,
                    "model_status": status,
                    "classification": classification,
                    "synthetic_probability": syn_prob,
                    "observable_signals_json": signals,
                    "limitations_notes": IMAGE_LIMITATIONS,
                }
            )

        return {
            "model_status": "calibrated_model_ready" if self._available else "unavailable",
            "model_name": self.manifest.get("model_name") if self._available else None,
            "summary": {
                "total_images": len(results),
                "counts": counts,
                "note": (
                    "Trained image classifier applied alongside CV signal forensics."
                    if self._available
                    else "Image classifier weights are not installed under models/image_detector/. Observable CV signal forensics (ELA, FFT, Laplacian, RGB correlations) were computed without fabricating synthetic probabilities."
                ),
            },
            "images": results,
        }


image_detector_service = ImageDetectorService()
