import io
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.services.extraction.extractor import document_extractor
from app.services.ocr.ocr_service import ocr_service


def test_ocr_on_scanned_pdf(tmp_path):
    assert ocr_service.is_available(), "OCR engine (RapidOCR or Tesseract) should be available"

    pdf_path = tmp_path / "scanned_certificate.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=LETTER)
    width, height = LETTER

    img = Image.new("RGB", (1200, 900), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font = ImageFont.load_default()
    draw.text((80, 120), "SCANNED AUDIT CERTIFICATE 2025", fill=(10, 10, 10), font=font)
    draw.text((80, 210), "Contingency Reserve: INR 18.5 lakh", fill=(10, 10, 10), font=font)
    draw.text((80, 300), "Deadline: March 31, 2025", fill=(10, 10, 10), font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    c.drawImage(ImageReader(buf), 20, 200, width=width - 40, height=450)
    c.showPage()
    c.save()

    res = document_extractor.extract(str(pdf_path), ".pdf")
    assert res.page_count == 1
    assert res.ocr_pages_count == 1
    assert res.pages[0].used_ocr is True
    combined = res.pages[0].text_content.lower()
    assert "certificate" in combined or "contingency" in combined or "18.5" in combined
