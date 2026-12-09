import io
import fitz


def test_full_upload_report_pdf_and_user_isolation(client):
    # Register two users
    r1 = client.post(
        "/api/auth/register",
        json={"email": "owner@example.com", "full_name": "Owner", "password": "Password123!"},
    )
    r2 = client.post(
        "/api/auth/register",
        json={"email": "other@example.com", "full_name": "Other", "password": "Password123!"},
    )
    t1 = r1.json()["access_token"]
    t2 = r2.json()["access_token"]

    # Create real PDF
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text(
        (72, 72),
        "Human authors vary sentence length naturally. Sometimes short. Other times much longer clauses emerge during technical explanation.\n\n"
        "Furthermore, automated pipelines often exhibit uniform cadence across consecutive sentences and elevated transition density.",
    )
    pdf_bytes = pdf.tobytes()

    up = client.post(
        "/api/documents/upload?sync=true",
        headers={"Authorization": f"Bearer {t1}"},
        files={"file": ("sample_forensic.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    assert up.json()["status"] == "completed"

    # Owner can fetch detailed report and PDF
    rep = client.get(f"/api/documents/{doc_id}/report", headers={"Authorization": f"Bearer {t1}"})
    assert rep.status_code == 200
    body = rep.json()
    assert body["text_model_status"] == "unavailable"  # no trained model weights in test env
    assert body["text_calibrated_ai_prob"] is None  # never fabricates fake percentages
    assert len(body["paragraphs"]) >= 1
    assert body["pdf_available"] is True

    pdf_dl = client.get(f"/api/documents/{doc_id}/report.pdf", headers={"Authorization": f"Bearer {t1}"})
    assert pdf_dl.status_code == 200
    assert pdf_dl.content.startswith(b"%PDF-")

    # Other user cannot access owner's document
    forbidden = client.get(f"/api/documents/{doc_id}/report", headers={"Authorization": f"Bearer {t2}"})
    assert forbidden.status_code == 404
