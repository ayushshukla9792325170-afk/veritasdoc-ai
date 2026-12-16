from typing import Tuple
import shutil
import numpy as np
from PIL import Image
from app.core.config import settings
from app.core.logging import logger


class OCRService:
    """
    Page-level OCR service supporting RapidOCR (ONNX, zero external binary needed)
    and Tesseract (when installed), with graceful degradation.
    """

    def __init__(self):
        self._rapid_ocr = None
        self._rapid_init_failed = False

    def _get_rapid_ocr(self):
        if self._rapid_ocr is None and not self._rapid_init_failed:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self._rapid_ocr = RapidOCR()
            except Exception as exc:
                logger.warning("RapidOCR unavailable: %s", exc)
                self._rapid_init_failed = True
        return self._rapid_ocr

    def is_available(self) -> bool:
        if settings.OCR_ENGINE == "off":
            return False
        if self._get_rapid_ocr() is not None:
            return True
        return shutil.which("tesseract") is not None

    def ocr_image(self, image: Image.Image) -> Tuple[str, float, str]:
        """Run OCR on a PIL Image and return (extracted_text, avg_confidence, engine_used)."""
        if settings.OCR_ENGINE == "off":
            return "", 0.0, "off"

        engine_pref = settings.OCR_ENGINE.lower()

        if engine_pref in ("auto", "rapidocr"):
            rapid = self._get_rapid_ocr()
            if rapid is not None:
                try:
                    img_arr = np.array(image.convert("RGB"))
                    result, _ = rapid(img_arr)
                    if not result:
                        return "", 0.0, "rapidocr"
                    lines = []
                    confs = []
                    for item in result:
                        if len(item) >= 3:
                            lines.append(str(item[1]))
                            try:
                                confs.append(float(item[2]))
                            except (TypeError, ValueError):
                                pass
                    avg_conf = sum(confs) / len(confs) if confs else 0.85
                    return "\n".join(lines).strip(), round(avg_conf, 4), "rapidocr"
                except Exception as exc:
                    logger.warning("RapidOCR execution failed on page image: %s", exc)

        if engine_pref in ("auto", "tesseract") and shutil.which("tesseract"):
            try:
                import pytesseract
                text = pytesseract.image_to_string(image)
                return text.strip(), 0.80 if text.strip() else 0.0, "tesseract"
            except Exception as exc:
                logger.warning("Tesseract execution failed: %s", exc)

        return "", 0.0, "unavailable"


ocr_service = OCRService()
