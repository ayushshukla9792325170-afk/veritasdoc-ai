"""
Generate a clearly labelled 1,050+ page synthetic multi-format demo dataset
for PS3 Document Intelligence testing and demonstration.

Includes:
- Multiple large PDFs totaling 1,050+ pages with tables, dates, financial values,
  legal obligations, exceptions, conditions, and overlapping topics.
- A scanned image-only PDF (zero embedded text layer) to verify OCR extraction.
- Deliberately constructed cross-document contradictions (budget, deadline, policy).
- Different reporting periods (FY2024 vs FY2025) to verify false-positive avoidance.
- DOCX, CSV, and TXT files.
"""

import csv
import io
import os
import sys
from pathlib import Path

from docx import Document as DocxDocument
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "sample_dataset"


def _draw_wrapped_lines(c: canvas.Canvas, lines: list[str], x: int, y: int, leading: int = 15) -> int:
    for line in lines:
        c.drawString(x, y, line[:105])
        y -= leading
    return y


def _build_large_pdf(
    path: Path,
    title: str,
    num_pages: int,
    special_pages: dict[int, list[str]],
    table_pages: dict[int, list[list[str]]],
    doc_tag: str,
) -> None:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    width, height = LETTER

    topics = [
        ("Financial Governance & Capital Allocation", "Department of Public Infrastructure"),
        ("Procurement Compliance & Vendor Audits", "Central Vigilance Committee"),
        ("Environmental & Grid Modernization Standards", "National Energy Regulatory Authority"),
        ("Quarterly Disbursement & Milestone Tracking", "Ministry of Finance Audit Division"),
        ("Risk Mitigation & Exception Protocols", "Infrastructure Oversight Board"),
    ]

    for p in range(1, num_pages + 1):
        sec_title, org = topics[(p - 1) % len(topics)]
        c.setFont("Helvetica-Bold", 13)
        c.drawString(54, height - 54, f"{title}")
        c.setFont("Helvetica", 9)
        c.drawString(54, height - 70, f"Synthetic Test Dataset ({doc_tag}) | Section {((p - 1) % 5) + 1}.{p}: {sec_title}")
        c.line(54, height - 76, width - 54, height - 76)

        y = height - 102
        c.setFont("Helvetica", 10.5)

        if p in special_pages:
            y = _draw_wrapped_lines(c, special_pages[p], 54, y, leading=16)
            y -= 8

        # Realistic varied domain content per page so all 1,000+ pages carry authentic signal
        district_num = ((p * 7) % 48) + 1
        batch_val = 12 + (p % 35)
        pct_val = 8 + (p % 17)
        quarter = f"Q{((p - 1) % 4) + 1} 2025"
        body = [
            f"1. Operational Review — Zone {district_num} ({quarter}):",
            f"The {org} reviewed expenditure batch #{1000 + p} totaling INR {batch_val}.5 lakh for Zone {district_num}.",
            f"Contractors must maintain an operational uptime threshold of at least {85 + (p % 14)}% across all substations.",
            f"Capital reserve utilization reached {pct_val}.4% during {quarter}, verified under Audit Reference AUD-{2025}-{p:04d}.",
            "All disbursements are subject to quarterly reconciliation certificates signed by the Chief Accounts Officer.",
            f"Exception Clause {p}.2: Minor maintenance outlays below INR 1.5 lakh are exempted from prior tender notice,",
            "provided that an itemized voucher is uploaded within 15 days of settlement.",
        ]
        y = _draw_wrapped_lines(c, body, 54, y, leading=15)

        if p in table_pages:
            y -= 14
            tbl_data = table_pages[p]
            tbl = Table(tbl_data, colWidths=[165, 110, 110, 110])
            tbl.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ])
            )
            w, h = tbl.wrapOn(c, width - 108, y)
            tbl.drawOn(c, 54, y - h)

        c.setFont("Helvetica", 8.5)
        c.drawRightString(width - 54, 36, f"Page {p} of {num_pages}")
        c.showPage()

    c.save()


def _build_scanned_pdf(path: Path, num_pages: int = 4) -> None:
    """Render text onto raster PNG images and embed inside a PDF with NO text layer."""
    c = canvas.Canvas(str(path), pagesize=LETTER)
    width, height = LETTER

    scanned_contents = [
        [
            "SCANNED FIELD INSPECTION CERTIFICATE - REF: OCR-SCAN-2025-01",
            "Authority: National Energy Regulatory Authority",
            "Inspection Date: February 18, 2025",
            "Finding: Substation Phase-I equipment serial NERA-8842 passed thermal load testing.",
            "Verified Contingency Reserve: ₹18.5 lakh held in escrow account.",
            "Deadline for Final Commissioning Report: March 31, 2025.",
        ],
        [
            "SCANNED COMPLIANCE ADDENDUM - PAGE 2",
            "Auditor Note: Physical ledger vouchers #441 to #468 matched bank statements.",
            "Exception Noted: Remote hill stations are exempt from fiber-telemetry until June 30, 2025,",
            "provided that daily GSM telemetry logs are archived locally.",
        ],
        [
            "SCANNED HARDWARE INVENTORY TABLE - PAGE 3",
            "Item A: Smart Transformer 500kVA | Quantity: 14 units | Cost: ₹12.0 lakh",
            "Item B: Protection Relay Bank | Quantity: 28 units | Cost: ₹6.5 lakh",
            "Total Scanned Inventory Value: ₹18.5 lakh.",
        ],
        [
            "SCANNED SIGN-OFF RECORD - PAGE 4",
            "All field engineers shall complete safety recertification before May 10, 2025.",
            "Certified by Chief Inspecting Officer, Zone 4.",
        ],
    ]

    for idx in range(num_pages):
        img = Image.new("RGB", (1240, 1600), color=(252, 252, 250))
        draw = ImageDraw.Draw(img)
        try:
            font_lg = ImageFont.truetype("arial.ttf", 30)
            font_md = ImageFont.truetype("arial.ttf", 24)
        except Exception:
            font_lg = ImageFont.load_default()
            font_md = ImageFont.load_default()

        lines = scanned_contents[idx % len(scanned_contents)]
        draw.rectangle([50, 50, 1190, 1520], outline=(80, 80, 90), width=3)
        y = 110
        for i, line in enumerate(lines):
            draw.text((90, y), line, fill=(20, 25, 35), font=font_lg if i == 0 else font_md)
            y += 75

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        c.drawImage(ImageReader(buf), 20, 20, width=width - 40, height=height - 40)
        c.showPage()

    c.save()


def generate_dataset(output_dir: Path = DEFAULT_OUT, total_target_pages: int = 1060) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Distribute >= 1,050 pages across 4 core PDFs + 4-page scanned PDF
    p1 = int(total_target_pages * 0.30)
    p2 = int(total_target_pages * 0.30)
    p3 = int(total_target_pages * 0.26)
    p4 = max(50, total_target_pages - (p1 + p2 + p3 + 4))

    doc1_special = {
        1: [
            "EXECUTIVE BUDGET SUMMARY (FY2025) - VERIFIED OFFICIAL ALLOCATION",
            "The Ministry of Infrastructure allocated INR 50 lakh for the Smart Grid Pilot Project Phase-I.",
            "All participating utilities shall submit final compliance filings on or before March 31, 2025.",
            "Mandatory Rule: Quarterly external financial audits are mandatory for every grant above INR 10 lakh.",
        ],
        42: [
            "SECTION 4.2 - SMART GRID PILOT PROJECT PHASE-I BUDGET BREAKDOWN",
            "The organization allocated INR 50 lakh for the Smart Grid Pilot Project under Budget Code SGP-2025.",
            "Interest penalty cap shall not exceed 12% per annum on delayed vendor settlements.",
            "Exception: Emergency disaster restoration grants are exempted from competitive bidding,",
            "subject to written ratification by the Central Procurement Committee within 30 days.",
        ],
    }
    doc1_tables = {
        42: [
            ["Budget Line Item", "Code", "Allocation", "Deadline"],
            ["Smart Grid Pilot Phase-I", "SGP-2025", "INR 50 lakh", "March 31, 2025"],
            ["Substation Telemetry Upgrade", "STU-2025", "INR 32 lakh", "June 15, 2025"],
            ["Contingency Reserve", "CRV-2025", "INR 18.5 lakh", "December 31, 2025"],
        ]
    }
    _build_large_pdf(
        output_dir / "01_National_Infrastructure_Budget_FY2025.pdf",
        "National Infrastructure Budget & Grant Allocation Report (FY2025)",
        p1,
        doc1_special,
        doc1_tables,
        "SYNTHETIC-DOC-01",
    )

    # Document 2 contains deliberate contradictions + irregular expenditure note
    doc2_special = {
        1: [
            "REGIONAL AUDIT & COMPLIANCE REVIEW REPORT (FY2025)",
            "Prepared by Independent Regional Audit Board for FY2025 infrastructure grants.",
            "Preliminary finding: Irregularities observed in three regional substation tender extensions.",
        ],
        18: [
            "SECTION 2.4 - SMART GRID PILOT PROJECT PHASE-I EXPENDITURE AUDIT",
            "According to regional treasury ledgers, the project budget for Smart Grid Pilot Project is INR 65 lakh.",
            "The final compliance filing deadline is April 15, 2025 per Regional Circular RC-2025-09.",
            "Financial Irregularity Note: Unreconciled vendor advances of INR 8.4 lakh flagged in Zone 12.",
            "Exemption Notice: Grants under INR 15 lakh are not required to undergo quarterly external financial audits.",
        ],
    }
    doc2_tables = {
        18: [
            ["Audit Item", "Code", "Reported Value", "Audit Status"],
            ["Smart Grid Pilot Project", "SGP-2025", "INR 65 lakh", "Discrepancy Flagged"],
            ["Unreconciled Zone 12 Advance", "AUD-Z12", "INR 8.4 lakh", "Irregularity"],
            ["Audit Threshold", "AUD-THR", "INR 15 lakh", "Exempt Below"],
        ]
    }
    _build_large_pdf(
        output_dir / "02_Regional_Audit_Compliance_Report_2025.pdf",
        "Regional Audit & Compliance Review Report (FY2025)",
        p2,
        doc2_special,
        doc2_tables,
        "SYNTHETIC-DOC-02",
    )

    doc3_special = {
        1: [
            "PROCUREMENT CONTRACT MASTER AGREEMENT - CLAUSE COMPENDIUM",
            "All vendors shall maintain performance security equal to 10% of total contract value.",
            "Payment release is contingent upon independent quality certification within 21 days.",
        ],
        15: [
            "CLAUSE 9.4 - LIABILITY CAPS, OBLIGATIONS AND CONTRACT EXCEPTIONS",
            "Vendor liquidated damages are capped at a maximum of 5% of total contract value.",
            "Except for certified rural micro-grids under 50 kW, all installations must include automated SCADA relays.",
            "Vendors must retain complete invoice records for 7 years unless granted written archival waiver.",
        ],
    }
    _build_large_pdf(
        output_dir / "03_Procurement_Contract_Master_Agreement.pdf",
        "Procurement Contract Master Agreement",
        p3,
        doc3_special,
        {},
        "SYNTHETIC-DOC-03",
    )

    # Document 4 tests FY2024 historical context (must NOT trigger false FY2025 contradictions!) + versioned addendum
    doc4_special = {
        1: [
            "POLICY & REGULATORY CIRCULARS COMPENDIUM (HISTORICAL FY2024 & REVISED ADDENDUM)",
            "In FY2024, the initial feasibility budget for Smart Grid Pilot Project was INR 38 lakh.",
            "Version 2.0 Revised Policy: Maximum vendor onboarding window is 45 days effective May 1, 2025.",
        ],
    }
    _build_large_pdf(
        output_dir / "04_Policy_Regulatory_Circulars_Compendium.pdf",
        "Policy & Regulatory Circulars Compendium",
        p4,
        doc4_special,
        {},
        "SYNTHETIC-DOC-04",
    )

    # Document 5: Scanned image-only PDF for OCR verification
    _build_scanned_pdf(output_dir / "05_Scanned_Field_Inspection_Certificate.pdf", num_pages=4)

    # Document 6: CSV ledger
    csv_path = output_dir / "06_Expenditure_Ledger_2025.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Transaction_ID", "Project", "Amount_INR", "Date", "Status"])
        w.writerow(["TXN-2025-001", "Smart Grid Pilot Phase-I", "INR 50 lakh", "2025-01-15", "Approved"])
        w.writerow(["TXN-2025-002", "Zone 12 Vendor Advance", "INR 8.4 lakh", "2025-02-04", "Flagged Irregularity"])
        w.writerow(["TXN-2025-003", "Substation Telemetry Upgrade", "INR 32 lakh", "2025-02-20", "Approved"])

    # Document 7: DOCX Addendum
    docx_doc = DocxDocument()
    docx_doc.add_heading("Vendor Compliance Addendum (2025)", level=1)
    docx_doc.add_paragraph(
        "All Tier-1 vendors shall submit cybersecurity attestation certificates before March 31, 2025, "
        "except for open-source diagnostic tools certified by the Technical Review Board."
    )
    docx_doc.save(str(output_dir / "07_Vendor_Compliance_Addendum.docx"))

    # Document 8: TXT Briefing
    (output_dir / "08_Executive_Briefing_Notes.txt").write_text(
        "SYNTHETIC EXECUTIVE BRIEFING NOTES (FY2025)\n\n"
        "1. Key review focus: Reconcile the Smart Grid Pilot Project Phase-I allocation between "
        "National Infrastructure Budget (₹50 lakh) and Regional Audit Report (₹65 lakh).\n"
        "2. Confirm whether March 31, 2025 or April 15, 2025 governs regional compliance filings.\n"
        "3. Investigate Zone 12 unreconciled vendor advance of ₹8.4 lakh.\n",
        encoding="utf-8",
    )

    total_pages = p1 + p2 + p3 + p4 + 4 + 3  # +3 virtual pages from CSV/DOCX/TXT
    manifest = {
        "output_dir": str(output_dir),
        "synthetic_label": "Clearly labelled synthetic benchmark dataset for PS3 verification",
        "pdf_pages": p1 + p2 + p3 + p4 + 4,
        "scanned_ocr_pages": 4,
        "total_estimated_pages": total_pages,
        "files": sorted([p.name for p in output_dir.iterdir() if p.is_file()]),
    }
    return manifest


if __name__ == "__main__":
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 1060
    info = generate_dataset(DEFAULT_OUT, target)
    print(f"Generated synthetic dataset: {info['pdf_pages']} PDF pages (+CSV/DOCX/TXT) in {info['output_dir']}")
    for fn in info["files"]:
        print(f" - {fn}")
