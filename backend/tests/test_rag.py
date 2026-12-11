import re
import io
from unittest.mock import AsyncMock, MagicMock, patch
import numpy as np
import pytest
import pymupdf
from fastapi import HTTPException

from app.core.config import settings
from app.services.document_processor import document_processor
from app.services.vector_store import vector_store
from app.services.pdf_service import pdf_service
from app.schemas.rag import ChunkMetadata


def create_sample_pdf_with_text(pages_text: list) -> bytes:
    """Generate in-memory PDF with specific page text."""
    doc = pymupdf.open()
    rect = pymupdf.Rect(50, 50, 550, 750)
    for text in pages_text:
        page = doc.new_page()
        page.insert_textbox(rect, text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture
def mock_embedding_model():
    """Mock the SentenceTransformer model to generate deterministic bag-of-words 384-dim embeddings."""
    mock_model = MagicMock()

    def fake_encode(sentences, **kwargs):
        count = len(sentences)
        vectors = np.zeros((count, 384), dtype=np.float32)
        for i, s in enumerate(sentences):
            tokens = re.findall(r"\w+", s.lower())
            for word in tokens:
                if len(word) > 2:
                    dim = sum(ord(c) for c in word) % 384
                    vectors[i, dim] += 1.0
            norm = np.linalg.norm(vectors[i])
            if norm > 0:
                vectors[i] /= norm
            else:
                vectors[i, 0] = 1.0
        return vectors

    mock_model.encode.side_effect = fake_encode
    with patch.object(vector_store, "get_model", return_value=mock_model):
        yield mock_model


def test_page_extraction_and_chunking(client):
    """Test extracting pages 1-by-1 and producing overlapping chunks with 1-indexed page numbers."""
    pages = [
        "Page 1: Attention mechanisms have become an integral part of compelling sequence modeling.",
        "Page 2: The Transformer allows for significantly more parallelization and can reach a new state of the art.",
    ]
    pdf_bytes = create_sample_pdf_with_text(pages)
    files = {"file": ("attention.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    upload_res = client.post("/api/v1/papers/upload", files=files)
    assert upload_res.status_code == 201
    paper_id = upload_res.json()["paper"]["id"]
    stored_name = upload_res.json()["paper"]["stored_filename"]
    file_path = settings.upload_path / stored_name

    # Extract pages directly
    extracted_pages = document_processor.extract_pages(file_path)
    assert len(extracted_pages) == 2
    assert extracted_pages[0][0] == 1
    assert "Attention mechanisms" in extracted_pages[0][1]
    assert extracted_pages[1][0] == 2
    assert "Transformer allows" in extracted_pages[1][1]

    # Chunk document
    chunks = document_processor.chunk_document(paper_id, file_path)
    assert len(chunks) >= 2
    page_numbers = {c.page_number for c in chunks}
    assert 1 in page_numbers
    assert 2 in page_numbers
    for c in chunks:
        assert c.paper_id == paper_id
        assert len(c.text) > 0


def test_reject_image_only_pdf_during_chunking():
    """PDFs with no extractable text should raise an HTTPException."""
    doc = pymupdf.open()
    doc.new_page()
    pdf_path = settings.upload_path / "empty_image_test.pdf"
    doc.save(str(pdf_path))
    doc.close()

    try:
        with pytest.raises(HTTPException) as exc_info:
            document_processor.chunk_document("test_id", pdf_path)
        assert exc_info.value.status_code == 400
        assert "no extractable text" in exc_info.value.detail
    finally:
        if pdf_path.exists():
            pdf_path.unlink()


def test_index_persistence_isolation_and_deletion(mock_embedding_model, client):
    """Test index creation, per-paper disk persistence, retrieval isolation, and cleanup on delete."""
    pdf_a = create_sample_pdf_with_text(["Quantum computing algorithms use qubits and superposition."])
    res_a = client.post("/api/v1/papers/upload", files={"file": ("quantum.pdf", io.BytesIO(pdf_a), "application/pdf")})
    id_a = res_a.json()["paper"]["id"]

    pdf_b = create_sample_pdf_with_text(["CRISPR Cas9 gene editing in molecular biology organisms."])
    res_b = client.post("/api/v1/papers/upload", files={"file": ("crispr.pdf", io.BytesIO(pdf_b), "application/pdf")})
    id_b = res_b.json()["paper"]["id"]

    # Check initial status (unindexed)
    status_res = client.get(f"/api/v1/papers/{id_a}/index-status")
    assert status_res.status_code == 200
    assert status_res.json()["is_indexed"] is False

    # Index Paper A and B
    idx_res_a = client.post(f"/api/v1/papers/{id_a}/index")
    assert idx_res_a.status_code == 200
    assert idx_res_a.json()["success"] is True

    idx_res_b = client.post(f"/api/v1/papers/{id_b}/index")
    assert idx_res_b.status_code == 200

    # Verify persistence on disk
    index_file_a = settings.index_path / id_a / "index.faiss"
    chunks_file_a = settings.index_path / id_a / "chunks.json"
    assert index_file_a.exists()
    assert chunks_file_a.exists()

    # Verify retrieval isolation
    retrieved_a = vector_store.retrieve(id_a, "qubits and superposition")
    assert len(retrieved_a) > 0
    assert any("qubit" in chunk.text.lower() or "superposition" in chunk.text.lower() for chunk, _ in retrieved_a)
    for chunk, _ in retrieved_a:
        assert chunk.paper_id == id_a
        assert "crispr" not in chunk.text.lower()

    # Clean up / Delete Paper A
    del_res = client.delete(f"/api/v1/papers/{id_a}")
    assert del_res.status_code == 200
    assert not (settings.index_path / id_a).exists()

    # Clean up Paper B
    client.delete(f"/api/v1/papers/{id_b}")
    assert not (settings.index_path / id_b).exists()


def test_chat_unindexed_paper_returns_400(client):
    """Attempting to chat with an unindexed paper must return HTTP 400 with a clear error."""
    pdf = create_sample_pdf_with_text(["Some test content"])
    res = client.post("/api/v1/papers/upload", files={"file": ("unindexed.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]

    chat_res = client.post(f"/api/v1/papers/{paper_id}/chat", json={"message": "What is this paper about?"})
    assert chat_res.status_code == 400
    assert "not been indexed" in chat_res.json()["error"]

    client.delete(f"/api/v1/papers/{paper_id}")


def test_chat_nonexistent_paper_returns_404(client):
    """Querying a nonexistent paper ID returns 404."""
    chat_res = client.post("/api/v1/papers/non-existent-id/chat", json={"message": "Hello"})
    assert chat_res.status_code == 404


def test_chat_insufficient_evidence(mock_embedding_model, client):
    """When retrieved similarity is below threshold, return standard insufficient evidence response."""
    pdf = create_sample_pdf_with_text(["Specific topic on Astrophysics and black hole event horizons."])
    res = client.post("/api/v1/papers/upload", files={"file": ("astro.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    with patch.object(vector_store, "retrieve", return_value=[]):
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": "What recipe for chocolate cake is mentioned?"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        assert data["has_sufficient_evidence"] is False
        assert "insufficient evidence" in data["answer"].lower()
        assert len(data["citations"]) == 0

    client.delete(f"/api/v1/papers/{paper_id}")


def test_chat_ollama_unavailable(mock_embedding_model, client):
    """When Ollama is unavailable, chat endpoint returns HTTP 503."""
    pdf = create_sample_pdf_with_text(["Important findings on machine learning optimization."])
    res = client.post("/api/v1/papers/upload", files={"file": ("opt.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    with patch("app.services.rag_service.ollama_service.generate_response", side_effect=HTTPException(status_code=503, detail="Ollama unavailable")):
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": "What are the optimization findings?"},
        )
        assert chat_res.status_code == 503
        assert "Ollama unavailable" in chat_res.json()["error"]

    client.delete(f"/api/v1/papers/{paper_id}")


def test_chat_successful_with_citations(mock_embedding_model, client):
    """Successful chat query returns grounded answer with page numbers and excerpts."""
    pdf = create_sample_pdf_with_text(["The proposed learning rate is 0.001 with Adam optimizer on page 1."])
    res = client.post("/api/v1/papers/upload", files={"file": ("lr.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    mock_answer = "The learning rate used is 0.001 with Adam optimizer as stated on [Page 1]."
    with patch("app.services.rag_service.ollama_service.generate_response", return_value=mock_answer):
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": "What is the learning rate?"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        assert data["success"] is True
        assert data["has_sufficient_evidence"] is True
        assert "0.001" in data["answer"]
        assert len(data["citations"]) > 0
        citation = data["citations"][0]
        assert citation["page_number"] == 1
        assert "learning rate" in citation["excerpt"].lower()
        assert citation["score"] > 0

    client.delete(f"/api/v1/papers/{paper_id}")


def test_regression_resnet_degradation_problem(mock_embedding_model, client):
    """Regression Test: 'What problem does ResNet aim to solve?' retrieves degradation chunks and answers correctly."""
    pages = [
        "When deeper networks are able to start converging, a degradation problem has been exposed: with the network depth increasing, accuracy gets saturated and then degrades rapidly. Unexpectedly, such degradation is not caused by overfitting, and adding more layers to a suitably deep model leads to higher training error.",
        "In this paper, we address the degradation problem by introducing a deep residual learning framework. Instead of hoping each few stacked layers directly fit a desired underlying mapping, we explicitly let these layers fit a residual mapping.",
    ]
    pdf = create_sample_pdf_with_text(pages)
    res = client.post("/api/v1/papers/upload", files={"file": ("resnet_deg.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    mock_answer = "ResNet aims to solve the degradation problem, where deeper networks exhibit higher training error and saturated accuracy as depth increases. [Page 1, Page 2]"
    with patch("app.services.rag_service.ollama_service.generate_response", return_value=mock_answer):
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": "What problem does ResNet aim to solve?"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        assert data["success"] is True
        assert data["has_sufficient_evidence"] is True
        assert "degradation" in data["answer"].lower()
        assert len(data["citations"]) > 0
        cited_pages = {c["page_number"] for c in data["citations"]}
        assert (1 in cited_pages) or (2 in cited_pages)

    client.delete(f"/api/v1/papers/{paper_id}")


def test_regression_resnet_imagenet_error_rate(mock_embedding_model, client):
    """Regression Test: 'What top-5 error rate did the residual network ensemble achieve on ImageNet?' retrieves results correctly."""
    pages = [
        "Deep Residual Learning for Image Recognition introduction and architectural design overview.",
        "Error rates of ensembles on ImageNet. The top-5 error is on the test set of ImageNet. Our ensemble of 6 residual nets achieves 3.57% top-5 error rate, winning 1st place in the ILSVRC 2015 challenge.",
    ]
    pdf = create_sample_pdf_with_text(pages)
    res = client.post("/api/v1/papers/upload", files={"file": ("resnet_err.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    mock_answer = "The residual network ensemble achieved a top-5 error rate of 3.57% on the ImageNet test set. [Page 2]"
    with patch("app.services.rag_service.ollama_service.generate_response", return_value=mock_answer):
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": "What top-5 error rate did the residual network ensemble achieve on ImageNet?"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        assert data["success"] is True
        assert data["has_sufficient_evidence"] is True
        assert "3.57" in data["answer"]
        assert len(data["citations"]) > 0
        assert data["citations"][0]["page_number"] == 2

    client.delete(f"/api/v1/papers/{paper_id}")


def test_regression_unrelated_question_insufficient_evidence(mock_embedding_model, client):
    """Regression Test: Unrelated query with zero supporting evidence returns insufficient evidence."""
    pages = [
        "Deep Residual Learning for Image Recognition methodology and experiments on ImageNet and CIFAR-10.",
    ]
    pdf = create_sample_pdf_with_text(pages)
    res = client.post("/api/v1/papers/upload", files={"file": ("resnet_unrelated.pdf", io.BytesIO(pdf), "application/pdf")})
    paper_id = res.json()["paper"]["id"]
    client.post(f"/api/v1/papers/{paper_id}/index")

    chat_res = client.post(
        f"/api/v1/papers/{paper_id}/chat",
        json={"message": "What is the recipe for chocolate chip cookies?"},
    )
    assert chat_res.status_code == 200
    data = chat_res.json()
    assert data["has_sufficient_evidence"] is False
    assert "insufficient evidence" in data["answer"].lower()
    assert len(data["citations"]) == 0

    client.delete(f"/api/v1/papers/{paper_id}")
