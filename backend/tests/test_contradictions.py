from app.models.models import Collection, Document, ExtractedFact
from app.services.contradiction_detection.detector import contradiction_detector
from app.services.fact_extraction.extractor import fact_extractor


def test_cross_document_contradiction_detection_and_period_guard(db_session):
    col = Collection(name="Contradiction Test Collection", description="test")
    db_session.add(col)
    db_session.flush()

    doc_a = Document(
        collection_id=col.id,
        filename="doc_a.pdf",
        original_filename="Annual_Budget_2025.pdf",
        file_type=".pdf",
        file_size_bytes=200,
        file_hash="ha1",
        storage_path="mem",
        status="Completed",
        page_count=50,
    )
    doc_b = Document(
        collection_id=col.id,
        filename="doc_b.pdf",
        original_filename="Regional_Audit_2025.pdf",
        file_type=".pdf",
        file_size_bytes=200,
        file_hash="hb1",
        storage_path="mem",
        status="Completed",
        page_count=30,
    )
    doc_c = Document(
        collection_id=col.id,
        filename="doc_c.pdf",
        original_filename="Historical_2024.pdf",
        file_type=".pdf",
        file_size_bytes=200,
        file_hash="hc1",
        storage_path="mem",
        status="Completed",
        page_count=10,
    )
    db_session.add_all([doc_a, doc_b, doc_c])
    db_session.flush()

    samples = [
        (doc_a, 42, "The project budget for Smart Grid Pilot Project Phase-I is ₹50 lakh."),
        (doc_b, 18, "The project budget for Smart Grid Pilot Project Phase-I is ₹65 lakh."),
        (doc_a, 10, "The final compliance filing deadline for Smart Grid Pilot is March 31, 2025."),
        (doc_b, 12, "The final compliance filing deadline for Smart Grid Pilot is April 15, 2025."),
        # Different reporting period FY2024 should NOT create a false-positive contradiction against FY2025
        (doc_c, 1, "In FY2024, the initial budget for Smart Grid Pilot Project Phase-I was ₹38 lakh."),
        (doc_a, 2, "In FY2025, the initial budget for Smart Grid Pilot Project Phase-I was ₹50 lakh."),
    ]

    for doc, pnum, text in samples:
        for f in fact_extractor.extract_from_page(text, pnum):
            db_session.add(
                ExtractedFact(
                    collection_id=col.id,
                    document_id=doc.id,
                    document_name=doc.original_filename,
                    page_number=f.page_number,
                    fact_type=f.fact_type,
                    subject=f.subject,
                    metric_key=f.metric_key,
                    value_text=f.value_text,
                    normalized_value=f.normalized_value,
                    unit=f.unit,
                    context_period=f.context_period,
                    version_label=f.version_label,
                    source_passage=f.source_passage,
                    confidence=f.confidence,
                )
            )
    db_session.commit()

    findings = contradiction_detector.detect_for_collection(db_session, col.id)
    categories = {c.category for c in findings}
    assert "Numerical discrepancy" in categories
    assert "Date inconsistency" in categories

    num_c = [c for c in findings if c.category == "Numerical discrepancy"][0]
    assert {num_c.doc_a_page, num_c.doc_b_page} == {42, 18}
    assert {num_c.doc_a_value, num_c.doc_b_value} == {"₹50 lakh", "₹65 lakh"}

    # Ensure FY2024 vs FY2025 did not get falsely flagged
    for c in findings:
        assert "₹38 lakh" not in (c.doc_a_value, c.doc_b_value)
