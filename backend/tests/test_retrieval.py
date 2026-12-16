from app.models.models import Collection, Document, DocumentPage
from app.services.retrieval.hybrid_search import hybrid_search_service


def test_keyword_semantic_and_hybrid_retrieval(db_session):
    col = Collection(name="Retrieval Test Collection", description="test")
    db_session.add(col)
    db_session.flush()

    doc = Document(
        collection_id=col.id,
        filename="policy.pdf",
        original_filename="policy.pdf",
        file_type=".pdf",
        file_size_bytes=500,
        file_hash="hash_ret_1",
        storage_path="mem",
        status="Completed",
        page_count=2,
    )
    db_session.add(doc)
    db_session.flush()

    p1 = DocumentPage(
        document_id=doc.id,
        page_number=1,
        section_title="Budget",
        text_content="Smart Grid Pilot Project Phase-I has a capital budget allocation of ₹50 lakh under Code SGP-2025.",
        entities_json={"dates": [], "amounts": ["₹50 lakh"]},
    )
    p2 = DocumentPage(
        document_id=doc.id,
        page_number=2,
        section_title="Exceptions",
        text_content="Emergency disaster restoration grants are exempted from competitive tender procedures.",
        entities_json={"dates": [], "amounts": []},
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    hybrid_search_service.build_collection_index(db_session, col.id)

    kw_hits, _ = hybrid_search_service.search(db_session, "SGP-2025", collection_id=col.id, mode="keyword")
    assert len(kw_hits) >= 1
    assert kw_hits[0]["page_number"] == 1

    sem_hits, _ = hybrid_search_service.search(db_session, "disaster waiver competitive bidding", collection_id=col.id, mode="semantic")
    assert len(sem_hits) >= 1
    assert sem_hits[0]["page_number"] == 2

    hyb_hits, ms = hybrid_search_service.search(db_session, "Smart Grid Pilot ₹50 lakh", collection_id=col.id, mode="hybrid")
    assert len(hyb_hits) >= 1
    assert hyb_hits[0]["page_number"] == 1
    assert hyb_hits[0]["document_name"] == "policy.pdf"
    assert ms >= 0
