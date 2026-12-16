from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

from app.services.extraction.extractor import document_extractor


def _make_sample_pdf_with_table(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(54, 730, "SECTION 1.0 — CAPITAL BUDGET OVERVIEW")
    c.setFont("Helvetica", 10)
    c.drawString(54, 705, "The organization allocated INR 50 lakh for the Smart Grid Pilot Project.")
    c.drawString(54, 688, "Submission deadline is March 31, 2025.")
    c.showPage()

    c.setFont("Helvetica-Bold", 12)
    c.drawString(54, 730, "SECTION 2.0 — EXPENDITURE TABLE")
    tbl = Table([
        ["Line Item", "Budget", "Status"],
        ["Smart Grid Phase-I", "INR 50 lakh", "Approved"],
        ["Telemetry Upgrade", "INR 32 lakh", "Pending"],
    ])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    tbl.wrapOn(c, 400, 300)
    tbl.drawOn(c, 54, 620)
    c.showPage()
    c.save()


def test_extract_pdf_pages_and_tables(tmp_path):
    pdf_path = tmp_path / "budget.pdf"
    _make_sample_pdf_with_table(pdf_path)

    res = document_extractor.extract(str(pdf_path), ".pdf")
    assert res.page_count == 2
    assert "INR 50 lakh" in res.pages[0].text_content
    assert res.pages[0].page_number == 1
    assert res.pages[1].page_number == 2
    assert len(res.pages[1].tables_json) >= 1
    assert res.pages[1].tables_json[0]["headers"][0] == "Line Item"


def test_extract_txt_and_csv(tmp_path):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Project milestone deadline is June 30, 2025.\nBudget cap is ₹25 lakh.", encoding="utf-8")
    txt_res = document_extractor.extract(str(txt_file), ".txt")
    assert txt_res.page_count >= 1
    assert "June 30, 2025" in txt_res.pages[0].text_content

    csv_file = tmp_path / "ledger.csv"
    csv_file.write_text("ID,Amount,Date\nTX-1,INR 40 lakh,2025-02-10\n", encoding="utf-8")
    csv_res = document_extractor.extract(str(csv_file), ".csv")
    assert csv_res.page_count == 1
    assert len(csv_res.pages[0].tables_json) == 1
    assert "INR 40 lakh" in csv_res.pages[0].text_content
