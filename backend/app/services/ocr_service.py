from dataclasses import dataclass
import io
import shutil
from typing import Optional
from PIL import Image

from app.core.config import settings
from app.core.logging_config import logger


@dataclass
class OcrResult:
    text: str
    engine: str
    available: bool
    mean_confidence: Optional[float] = None
    warning: Optional[str] = None


class OcrService:
    """OCR wrapper supporting Tesseract and PaddleOCR with safe availability checks."""

    def __init__(self) -> None:
        self.preferred = settings.OCR_ENGINE.lower()
        self._tesseract_available = self._check_tesseract()
        self._paddle_ocr = None

    def _check_tesseract(self) -> bool:
        if shutil.which("tesseract") is None:
            return False
        try:
            import pytesseract  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_paddle(self):
        if self._paddle_ocr is not None:
            return self._paddle_ocr
        try:
            from paddleocr import PaddleOCR
            self._paddle_ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            return self._paddle_ocr
        except Exception:
            return None

    def get_status(self) -> dict:
        paddle_installed = False
        try:
            import paddleocr  # noqa: F401
            paddle_installed = True
        except ImportError:
            pass
        return {
            "tesseract_available": self._tesseract_available,
            "paddleocr_available": paddle_installed,
            "configured_engine": self.preferred,
        }

    def extract_text_from_image_bytes(self, image_bytes: bytes) -> OcrResult:
        if self.preferred == "none":
            return OcrResult(text="", engine="none", available=False, warning="OCR disabled by configuration.")

        if self.preferred in ("auto", "tesseract") and self._tesseract_available:
            try:
                import pytesseract

                with Image.open(io.BytesIO(image_bytes)) as img:
                    rgb_img = img.convert("RGB")
                    data = pytesseract.image_to_data(rgb_img, output_type=pytesseract.Output.DICT)
                    words = []
                    confs = []
                    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
                        txt_clean = (txt or "").strip()
                        if txt_clean:
                            words.append(txt_clean)
                        try:
                            c_val = float(conf)
                            if c_val >= 0:
                                confs.append(c_val)
                        except (TypeError, ValueError):
                            pass
                    full_text = pytesseract.image_to_string(rgb_img).strip()
                    mean_conf = round(sum(confs) / len(confs), 2) if confs else None
                    return OcrResult(
                        text=full_text,
                        engine="tesseract",
                        available=True,
                        mean_confidence=mean_conf,
                    )
            except Exception as exc:
                logger.warning("Tesseract OCR failed: %s", exc)

        if self.preferred in ("auto", "paddleocr"):
            paddle = self._get_paddle()
            if paddle is not None:
                try:
                    import numpy as np

                    with Image.open(io.BytesIO(image_bytes)) as img:
                        arr = np.array(img.convert("RGB"))
                    res = paddle.ocr(arr, cls=True)
                    lines = []
                    confs = []
                    for block in res or []:
                        for item in block or []:
                            if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                                lines.append(str(item[1][0]))
                                confs.append(float(item[1][1]) * 100.0)
                    return OcrResult(
                        text="\n".join(lines).strip(),
                        engine="paddleocr",
                        available=True,
                        mean_confidence=round(sum(confs) / len(confs), 2) if confs else None,
                    )
                except Exception as exc:
                    logger.warning("PaddleOCR failed: %s", exc)

        return OcrResult(
            text="",
            engine="unavailable",
            available=False,
            warning="No OCR engine (tesseract binary or paddleocr) is available in the current environment.",
        )


ocr_service = OcrService()
