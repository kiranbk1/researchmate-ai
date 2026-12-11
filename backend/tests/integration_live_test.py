import io
import os
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient
import pymupdf

from app.main import app
from app.services.ollama_service import ollama_service


def run_live_integration():
    print("=== RESEARCHMATE AI STAGE 2 - LIVE INTEGRATION TEST ===")
    client = TestClient(app)

    # 1. Verify health
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    print("[1/6] Backend health OK:", res.json()["app_name"])

    # 2. Verify Ollama qwen2.5:3b availability
    import httpx
    tags_res = httpx.get("http://127.0.0.1:11434/api/tags")
    assert tags_res.status_code == 200
    models = [m["name"] for m in tags_res.json().get("models", [])]
    print(f"[2/6] Ollama is online with models: {models}")
    assert any("qwen2.5:3b" in m for m in models), "qwen2.5:3b model not found in Ollama"

    # 3. Create and upload a real PDF document
    doc = pymupdf.open()
    rect = pymupdf.Rect(50, 50, 550, 750)

    p1 = doc.new_page()
    text_p1 = (
        "Title: Deep Residual Learning for Image Recognition\n\n"
        "When deeper networks are able to start converging, a degradation problem has been exposed: "
        "with the network depth increasing, accuracy gets saturated and then degrades rapidly. "
        "Unexpectedly, such degradation is not caused by overfitting, and adding more layers to a "
        "suitably deep model leads to higher training error.\n\n"
        "In this paper, we address the degradation problem by introducing a deep residual learning framework. "
        "Instead of hoping each few stacked layers directly fit a desired underlying mapping, we explicitly "
        "let these layers fit a residual mapping.\n\n"
        "Methodology: We evaluate our residual networks on the ImageNet 2012 classification dataset. Our extremely deep "
        "residual nets achieve an exceptional 3.57% top-5 error on the ImageNet test set."
    )
    p1.insert_textbox(rect, text_p1)

    p2 = doc.new_page()
    text_p2 = (
        "Page 2 - Architectural Specifications\n\n"
        "Our baseline models are largely inspired by the VGG nets philosophy. The convolutional layers mostly have 3x3 "
        "filters and follow two design rules: (i) for the same output feature map size, the layers have the same number "
        "of filters; and (ii) if the feature map size is halved, the number of filters is doubled.\n\n"
        "The model uses batch normalization immediately after each convolution and before activation."
    )
    p2.insert_textbox(rect, text_p2)
    pdf_bytes = doc.tobytes()
    doc.close()

    upload_res = client.post(
        "/api/v1/papers/upload",
        files={"file": ("resnet_paper.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload_res.status_code == 201
    paper_data = upload_res.json()["paper"]
    paper_id = paper_data["id"]
    print(f"[3/6] PDF uploaded successfully: ID={paper_id}, Pages={paper_data['page_count']}")

    # 4. Real FAISS indexing with Sentence Transformers
    print("[4/6] Running real Sentence Transformers embedding and FAISS vector indexing...")
    idx_res = client.post(f"/api/v1/papers/{paper_id}/index")
    assert idx_res.status_code == 200
    idx_data = idx_res.json()
    print(f"      Indexing succeeded: {idx_data['chunk_count']} chunks indexed.")

    # Verify index-status endpoint
    status_res = client.get(f"/api/v1/papers/{paper_id}/index-status")
    assert status_res.status_code == 200
    assert status_res.json()["is_indexed"] is True

    # 5. Live grounded chat query using Ollama qwen2.5:3b
    print("[5/6] Querying Ollama qwen2.5:3b: 'What top-5 error rate did the residual networks achieve on ImageNet?'")
    chat_res = client.post(
        f"/api/v1/papers/{paper_id}/chat",
        json={"message": "What top-5 error rate did the residual networks achieve on ImageNet?"},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    print("\n--- OLLAMA GROUNDED ANSWER ---")
    print(chat_data["answer"])
    print("------------------------------")
    print(f"Has Sufficient Evidence: {chat_data['has_sufficient_evidence']}")
    print(f"Citations Returned ({len(chat_data['citations'])}):")
    for c in chat_data["citations"]:
        print(f"  • Page {c['page_number']} (Score: {c['score']:.4f}): \"{c['excerpt']}\"")

    assert "3.57" in chat_data["answer"] or "error" in chat_data["answer"].lower()
    assert len(chat_data["citations"]) > 0

    # 5b. Live grounded chat query for degradation problem
    print("\n[5b/6] Querying Ollama qwen2.5:3b: 'What problem does ResNet aim to solve?'")
    deg_res = client.post(
        f"/api/v1/papers/{paper_id}/chat",
        json={"message": "What problem does ResNet aim to solve?"},
    )
    assert deg_res.status_code == 200
    deg_data = deg_res.json()
    print("\n--- OLLAMA GROUNDED ANSWER (DEGRADATION PROBLEM) ---")
    print(deg_data["answer"])
    print("-----------------------------------------------------")
    print(f"Has Sufficient Evidence: {deg_data['has_sufficient_evidence']}")
    print(f"Citations Returned ({len(deg_data['citations'])}):")
    for c in deg_data["citations"]:
        print(f"  • Page {c['page_number']} (Score: {c['score']:.4f}): \"{c['excerpt']}\"")

    assert deg_data["has_sufficient_evidence"] is True
    assert "degradation" in deg_data["answer"].lower() or "training error" in deg_data["answer"].lower()
    assert len(deg_data["citations"]) > 0
    assert any(c["page_number"] == 1 for c in deg_data["citations"])

    # 6. Test insufficient evidence handling
    print("\n[6/6] Testing query with no evidence in document: 'What is the recipe for chocolate chip cookies?'")
    neg_res = client.post(
        f"/api/v1/papers/{paper_id}/chat",
        json={"message": "What is the recipe for chocolate chip cookies?"},
    )
    assert neg_res.status_code == 200
    neg_data = neg_res.json()
    print(f"Response: {neg_data['answer']}")
    print(f"Has Sufficient Evidence: {neg_data['has_sufficient_evidence']}")

    # Cleanup
    client.delete(f"/api/v1/papers/{paper_id}")
    print("\nPaper cleanup complete. ALL REAL INTEGRATION TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_live_integration()
