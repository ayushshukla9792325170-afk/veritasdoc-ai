from app.models.models import Collection, Document, DocumentPage, ExtractedFact
from app.services.fact_extraction.extractor import fact_extractor
from app.services.summarization.summarizer import hierarchical_summarizer


def test_fact_preservation_and_hierarchical_summaries(db_session):
    col = Collection(name="Summary Test Collection", description="test")
    db_session.add(col)
    db_session.flush()

    doc = Document(
        collection_id=col.id,
        filename="contract.pdf",
        original_filename="contract.pdf",
        file_type=".pdf",
        file_size_bytes=400,
        file_hash="hash_sum_1",
        storage_path="mem",
        status="Completed",
        page_count=2,
    )
    db_session.add(doc)
    db_session.flush()

    txt1 = (
        "The organization allocated ₹50 lakh for the Smart Grid Pilot Project. "
        "All vendors shall submit compliance filings on or before March 31, 2025."
    )
    txt2 = (
        "Except for certified rural micro-grids under 50 kW, all installations must include SCADA relays. "
        "Liquidated damages are capped at 5% of total contract value."
    )
    db_session.add_all([
        DocumentPage(document_id=doc.id, page_number=1, text_content=txt1),
        DocumentPage(document_id=doc.id, page_number=2, text_content=txt2),
    ])

    for pnum, txt in [(1, txt1), (2, txt2)]:
        for f in fact_extractor.extract_from_page(txt, pnum):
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

    res = hierarchical_summarizer.generate_collection_summaries(db_session, col.id, force_regenerate=True)
    views = res["views"]
    for required_view in (
        "executive",
        "detailed",
        "document_wise",
        "key_facts",
        "dates_deadlines",
        "exceptions_conditions",
        "risks_obligations",
        "conflicting_info",
        "unanswered_questions",
    ):
        assert required_view in views

    assert len(views["key_facts"]["claims"]) >= 1
    assert len(views["dates_deadlines"]["claims"]) >= 1
    assert len(views["exceptions_conditions"]["claims"]) >= 1
    # Every fact claim must have a citation with page number
    for cl in views["key_facts"]["claims"]:
        assert len(cl["citations"]) >= 1
        assert cl["citations"][0]["page_number"] in (1, 2)
