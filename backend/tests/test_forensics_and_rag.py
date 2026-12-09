import fitz
from app.services.forensics_service import forensics_service
from app.services.rag_service import rag_service


def test_forensics_separates_observable_and_inferred():
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "Metadata verification document.")
    pdf.set_metadata({"author": "Test Author", "creator": "DocuDetect Test"})
    res = forensics_service.analyze(pdf.tobytes(), "pdf")

    assert "observable_metadata" in res
    assert "inferred_observations" in res
    assert res["observable_metadata"]["author"] == "Test Author"
    assert "NOT whether text or images were authored by AI" in res["epistemic_note"]


def test_rag_retrieves_grounded_chunks_and_custom_policy():
    res = rag_service.retrieve(
        "Why can AI text detectors show false positives on non-native English writing?",
        top_k=3,
        policies=[
            {
                "id": "pol-12345678",
                "title": "University Integrity Policy",
                "organization": "State Univ",
                "content": "Detectors must never be used as sole proof in disciplinary hearings.",
            }
        ],
    )
    assert len(res["chunks"]) > 0
    assert all("chunk_id" in c and "content" in c for c in res["chunks"])
