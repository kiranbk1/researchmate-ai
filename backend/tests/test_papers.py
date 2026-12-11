import io
import pymupdf
from app.core.config import settings


def create_sample_pdf(title="Attention Is All You Need", pages=3) -> bytes:
    """Generate a valid in-memory PDF with metadata and pages using PyMuPDF."""
    doc = pymupdf.open()
    doc.set_metadata({
        "title": title,
        "author": "Vaswani et al.",
        "subject": "Deep Learning / Transformer Architecture",
    })
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((50, 72), f"Research Paper Page {i + 1}\n{title}\nAbstract text...")
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_upload_valid_pdf(client):
    pdf_content = create_sample_pdf(title="Attention Is All You Need", pages=2)
    files = {
        "file": ("attention_paper.pdf", io.BytesIO(pdf_content), "application/pdf")
    }

    response = client.post("/api/v1/papers/upload", files=files)
    assert response.status_code == 201
    data = response.json()
    assert data["success"] is True
    paper = data["paper"]
    assert paper["original_name"] == "attention_paper.pdf"
    assert paper["page_count"] == 2
    assert paper["title"] == "Attention Is All You Need"
    assert paper["author"] == "Vaswani et al."
    assert "file_size_formatted" in paper
    assert paper["id"] is not None


def test_reject_non_pdf_extension(client):
    files = {
        "file": ("notes.txt", io.BytesIO(b"Just plain text"), "text/plain")
    }
    response = client.post("/api/v1/papers/upload", files=files)
    assert response.status_code == 400
    data = response.json()
    assert "Invalid file type" in data["error"]


def test_reject_fake_pdf_header(client):
    # Extension is .pdf but content is not a real PDF (magic bytes check)
    files = {
        "file": ("fake.pdf", io.BytesIO(b"Hello world this is not a pdf"), "application/pdf")
    }
    response = client.post("/api/v1/papers/upload", files=files)
    assert response.status_code == 400
    data = response.json()
    assert "Invalid file signature" in data["error"]


def test_reject_empty_file(client):
    files = {
        "file": ("empty.pdf", io.BytesIO(b""), "application/pdf")
    }
    response = client.post("/api/v1/papers/upload", files=files)
    assert response.status_code == 400
    data = response.json()
    assert "empty" in data["error"].lower()


def test_list_and_delete_papers(client):
    # Upload paper
    pdf_content = create_sample_pdf(title="BERT Pre-training", pages=5)
    files = {
        "file": ("bert.pdf", io.BytesIO(pdf_content), "application/pdf")
    }
    upload_res = client.post("/api/v1/papers/upload", files=files)
    assert upload_res.status_code == 201
    paper_id = upload_res.json()["paper"]["id"]

    # List papers
    list_res = client.get("/api/v1/papers")
    assert list_res.status_code == 200
    papers_data = list_res.json()
    assert papers_data["count"] >= 1
    ids = [p["id"] for p in papers_data["papers"]]
    assert paper_id in ids

    # Get single paper
    single_res = client.get(f"/api/v1/papers/{paper_id}")
    assert single_res.status_code == 200
    assert single_res.json()["id"] == paper_id

    # Delete paper
    del_res = client.delete(f"/api/v1/papers/{paper_id}")
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Confirm deletion
    not_found_res = client.get(f"/api/v1/papers/{paper_id}")
    assert not_found_res.status_code == 404
