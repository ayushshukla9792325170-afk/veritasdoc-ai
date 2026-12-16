import time
from pathlib import Path
from reportlab.pdfgen import canvas


def _create_pdf_bytes(tmp_path: Path, name: str, lines: list[str]) -> bytes:
    p = tmp_path / name
    c = canvas.Canvas(str(p))
    y = 740
    for line in lines:
        c.drawString(54, y, line)
        y -= 18
    c.showPage()
    c.save()
    return p.read_bytes()


def test_full_api_workflow(client, tmp_path):
    # 1. Health check
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # 2. Create collection
    col_resp = client.post("/api/collections", json={"name": "API Integration Suite", "description": "E2E"})
    assert col_resp.status_code == 201
    col_id = col_resp.json()["id"]

    # 3. Upload multiple PDFs
    pdf1 = _create_pdf_bytes(tmp_path, "report_a.pdf", [
        "Budget for Clean Energy Hub is INR 50 lakh.",
        "Deadline for Phase-1 audit is March 31, 2025.",
    ])
    pdf2 = _create_pdf_bytes(tmp_path, "report_b.pdf", [
        "Budget for Clean Energy Hub is INR 65 lakh.",
        "Exception: rural micro-installations are exempt from pre-audit.",
    ])
    up = client.post(
        "/api/documents/upload",
        data={"collection_id": col_id, "auto_process": "true"},
        files=[
            ("files", ("report_a.pdf", pdf1, "application/pdf")),
            ("files", ("report_b.pdf", pdf2, "application/pdf")),
        ],
    )
    assert up.status_code == 200
    body = up.json()
    assert len(body["uploaded"]) == 2
    job_ids = [j["job_id"] for j in body["jobs"]]

    # Wait for background parallel workers to finish
    for _ in range(40):
        statuses = [client.get(f"/api/jobs/{jid}").json()["status"] for jid in job_ids]
        if all(s == "completed" for s in statuses):
            break
        time.sleep(0.25)

    docs = client.get(f"/api/documents?collection_id={col_id}").json()
    assert len(docs) == 2
    assert all(d["status"] == "Completed" for d in docs)

    # 4. Search
    s_res = client.post("/api/search", json={"query": "Clean Energy Hub", "collection_id": col_id, "mode": "hybrid"})
    assert s_res.status_code == 200
    assert s_res.json()["total_hits"] >= 1

    # 5. Summaries
    sum_res = client.post("/api/summaries/generate", json={"collection_id": col_id, "force_regenerate": True})
    assert sum_res.status_code == 200
    assert "executive" in sum_res.json()["views"]

    # 6. Contradictions + review status update
    contras = client.get(f"/api/contradictions?collection_id={col_id}").json()
    assert len(contras) >= 1
    cid = contras[0]["id"]
    rev = client.patch(f"/api/contradictions/{cid}/review", json={"review_status": "Confirmed", "review_notes": "Verified"})
    assert rev.status_code == 200
    assert rev.json()["review_status"] == "Confirmed"

    # 7. Ask AI
    ask_res = client.post("/api/chat/ask", json={"collection_id": col_id, "question": "What is the budget for Clean Energy Hub?"})
    assert ask_res.status_code == 200
    assert len(ask_res.json()["citations"]) >= 1

    # 8. Facts & Analytics
    facts = client.get(f"/api/facts?collection_id={col_id}").json()
    assert len(facts) >= 2
    analytics = client.get(f"/api/analytics?collection_id={col_id}").json()
    assert analytics["total_pages"] == 2
    assert analytics["total_contradictions"] >= 1
