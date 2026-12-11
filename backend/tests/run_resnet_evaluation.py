import io
import json
import os
import sys
import time
from pathlib import Path
from typing import List, Dict, Any

# Ensure backend root is in sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.services.vector_store import vector_store
from app.services.pdf_service import pdf_service
from app.services.rag_service import rag_service


BENCHMARK_QUESTIONS = [
    {
        "id": 1,
        "question": "What top-5 error rate did the residual network ensemble achieve on ImageNet?",
        "expected_pages": [1, 2, 8],
        "expected_keywords": ["3.57", "error", "imagenet"],
        "is_negative": False,
    },
    {
        "id": 2,
        "question": "What problem does ResNet aim to solve?",
        "expected_pages": [1, 2],
        "expected_keywords": ["degradation", "accuracy", "training error"],
        "is_negative": False,
    },
    {
        "id": 3,
        "question": "What is the degradation problem?",
        "expected_pages": [1, 2, 7],
        "expected_keywords": ["degradation", "accuracy", "depth", "higher training error", "overfitting"],
        "is_negative": False,
    },
    {
        "id": 4,
        "question": "How do identity shortcut connections help deeper networks train?",
        "expected_pages": [2, 3, 4],
        "expected_keywords": ["identity", "shortcut", "residual", "mapping", "optimize"],
        "is_negative": False,
    },
    {
        "id": 5,
        "question": "What is the difference between a plain network and a residual network?",
        "expected_pages": [2, 3, 4, 6],
        "expected_keywords": ["plain", "residual", "shortcut", "vgg"],
        "is_negative": False,
    },
    {
        "id": 6,
        "question": "Why do deeper plain networks sometimes have higher training error?",
        "expected_pages": [1, 2, 6, 7],
        "expected_keywords": ["optimization", "difficulty", "degradation", "plain", "training error"],
        "is_negative": False,
    },
    {
        "id": 7,
        "question": "What happens when input and output dimensions differ in shortcut connections?",
        "expected_pages": [3, 4],
        "expected_keywords": ["dimension", "zero-padding", "projection", "w_s"],
        "is_negative": False,
    },
    {
        "id": 8,
        "question": "How do residual networks compare with plain networks in the paper's experiments?",
        "expected_pages": [1, 6, 7],
        "expected_keywords": ["34-layer", "18-layer", "error", "plain", "residual"],
        "is_negative": False,
    },
    {
        "id": 9,
        "question": "What is the purpose of zero-padding shortcuts?",
        "expected_pages": [3, 4],
        "expected_keywords": ["zero-padding", "dimension", "parameter-free"],
        "is_negative": False,
    },
    {
        "id": 10,
        "question": "What is the difference between identity shortcuts and projection shortcuts?",
        "expected_pages": [3, 4],
        "expected_keywords": ["identity", "projection", "parameter", "w_s", "dimension"],
        "is_negative": False,
    },
    {
        "id": 11,
        "question": "What is the recipe for chocolate chip cookies?",
        "expected_pages": [],
        "expected_keywords": ["insufficient evidence"],
        "is_negative": True,
    },
]


def run_evaluation():
    print("=" * 80)
    print("RESEARCHMATE AI — RESNET PAPER ADVANCED RAG EVALUATION BENCHMARK")
    print("=" * 80)

    client = TestClient(app)

    # 1. Locate or upload ResNet PDF (arXiv:1512.03385)
    target_pdf_path = None
    for candidate in settings.upload_path.glob("*151203385*.pdf"):
        if candidate.stat().st_size > 500000:
            target_pdf_path = candidate
            break

    if not target_pdf_path:
        print("ERROR: ResNet paper PDF (151203385.pdf) not found in uploads directory!")
        return

    print(f"Using test document: {target_pdf_path.name} ({target_pdf_path.stat().st_size} bytes)")

    # Ensure paper is registered in pdf_service
    paper_id = target_pdf_path.stem.split("_")[0]
    paper = pdf_service.get_paper_by_id(paper_id)
    if not paper:
        # Re-register if needed
        from app.schemas.paper import PaperMetadata
        from app.services.pdf_service import format_bytes
        import pymupdf
        doc = pymupdf.open(target_pdf_path)
        page_count = len(doc)
        doc.close()
        paper = PaperMetadata(
            id=paper_id,
            original_name="151203385.pdf",
            stored_filename=target_pdf_path.name,
            file_size_bytes=target_pdf_path.stat().st_size,
            file_size_formatted=format_bytes(target_pdf_path.stat().st_size),
            page_count=page_count,
            title="Deep Residual Learning for Image Recognition",
            author="Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun",
        )
        pdf_service._registry[paper_id] = paper

    # Index paper if not indexed
    print(f"Checking index status for paper ID: {paper_id}...")
    if not vector_store.is_paper_indexed(paper_id):
        print("Indexing ResNet paper into isolated vector store...")
        idx_res = client.post(f"/api/v1/papers/{paper_id}/index")
        print(f"Indexed: {idx_res.json()}")
    else:
        chunk_count = vector_store.get_chunk_count(paper_id)
        print(f"Paper is already indexed with {chunk_count} chunks.")

    results: List[Dict[str, Any]] = []

    recalls = []
    precisions = []
    mrrs = []
    retrieval_latencies = []
    generation_latencies = []
    citation_correct_count = 0
    answer_correct_count = 0
    appropriate_refusal_count = 0
    total_eval_queries = len(BENCHMARK_QUESTIONS)

    print("\nExecuting evaluation on benchmark questions...\n")

    for item in BENCHMARK_QUESTIONS:
        qid = item["id"]
        q_text = item["question"]
        expected_pages = set(item["expected_pages"])
        expected_keywords = item["expected_keywords"]
        is_negative = item["is_negative"]

        print(f"[{qid}/{total_eval_queries}] Question: \"{q_text}\"", flush=True)

        t0 = time.perf_counter()
        chat_res = client.post(
            f"/api/v1/papers/{paper_id}/chat",
            json={"message": q_text},
        )
        total_time = round(time.perf_counter() - t0, 3)

        if chat_res.status_code != 200:
            print(f"  FAILED: HTTP {chat_res.status_code}: {chat_res.text}")
            continue

        data = chat_res.json()
        answer = data["answer"]
        has_evidence = data["has_sufficient_evidence"]
        citations = data["citations"]
        retrieval_ms = data.get("retrieval_latency_ms", 0.0)
        gen_ms = data.get("generation_latency_ms", 0.0)

        retrieval_latencies.append(retrieval_ms)
        generation_latencies.append(gen_ms / 1000.0)

        retrieved_pages = [c["page_number"] for c in citations]
        retrieved_unique = list(dict.fromkeys(retrieved_pages))

        if is_negative:
            # For negative query, appropriate refusal means has_sufficient_evidence == False
            is_refusal_appropriate = not has_evidence
            if is_refusal_appropriate:
                appropriate_refusal_count += 1
            is_answer_correct = "insufficient evidence" in answer.lower()
            if is_answer_correct:
                answer_correct_count += 1
            is_citation_correct = len(citations) == 0
            if is_citation_correct:
                citation_correct_count += 1

            print(f"  [Negative Test] Refusal Appropriate: {is_refusal_appropriate} (Citations: {len(citations)})")
            results.append({
                "id": qid,
                "question": q_text,
                "is_negative": True,
                "answer": answer,
                "refusal_appropriate": is_refusal_appropriate,
                "citations_count": len(citations),
                "retrieval_latency_ms": retrieval_ms,
                "generation_latency_s": round(gen_ms / 1000.0, 2),
            })
            continue

        # Recall@K and Precision@K
        hits = [p for p in retrieved_unique if p in expected_pages]
        recall = len(hits) / len(expected_pages) if expected_pages else 1.0
        precision = len(hits) / len(retrieved_unique) if retrieved_unique else 0.0
        recalls.append(recall)
        precisions.append(precision)

        # MRR (Mean Reciprocal Rank)
        mrr = 0.0
        for rank, p in enumerate(retrieved_pages, start=1):
            if p in expected_pages:
                mrr = 1.0 / rank
                break
        mrrs.append(mrr)

        # Answer correctness
        ans_lower = answer.lower()
        keyword_hits = sum(1 for kw in expected_keywords if kw.lower() in ans_lower)
        is_answer_correct = (keyword_hits >= max(1, len(expected_keywords) // 2)) and has_evidence
        if is_answer_correct:
            answer_correct_count += 1

        # Citation correctness: citations match expected pages and match answer
        is_citation_correct = bool(hits) and all(c["score"] > 0 for c in citations)
        if is_citation_correct:
            citation_correct_count += 1

        print(f"  Retrieved Pages: {retrieved_unique} (Expected: {sorted(list(expected_pages))})", flush=True)
        print(f"  Recall@K: {recall:.2f} | Precision@K: {precision:.2f} | MRR: {mrr:.2f}", flush=True)
        print(f"  Answer Correct: {is_answer_correct} | Citations Correct: {is_citation_correct}", flush=True)
        print(f"  Latency: Retrieval={retrieval_ms:.1f}ms | Generation={gen_ms/1000.0:.2f}s (Total: {total_time}s)", flush=True)
        print(f"  Excerpt: {answer[:130]}...\n", flush=True)

        results.append({
            "id": qid,
            "question": q_text,
            "expected_pages": sorted(list(expected_pages)),
            "retrieved_pages": retrieved_unique,
            "recall": recall,
            "precision": precision,
            "mrr": mrr,
            "answer_correct": is_answer_correct,
            "citations_correct": is_citation_correct,
            "evidence_status": data.get("evidence_status"),
            "confidence": data.get("confidence"),
            "retrieval_latency_ms": retrieval_ms,
            "generation_latency_s": round(gen_ms / 1000.0, 2),
            "answer": answer,
        })

    # Summary Metrics
    avg_recall = sum(recalls) / len(recalls) if recalls else 0.0
    avg_precision = sum(precisions) / len(precisions) if precisions else 0.0
    avg_mrr = sum(mrrs) / len(mrrs) if mrrs else 0.0
    avg_retrieval_ms = sum(retrieval_latencies) / len(retrieval_latencies) if retrieval_latencies else 0.0
    avg_generation_s = sum(generation_latencies) / len(generation_latencies) if generation_latencies else 0.0
    citation_accuracy = (citation_correct_count / total_eval_queries) * 100.0
    answer_accuracy = (answer_correct_count / total_eval_queries) * 100.0
    refusal_rate = (appropriate_refusal_count / 1.0) * 100.0

    print("=" * 80)
    print("BENCHMARK SUMMARY RESULTS")
    print("=" * 80)
    print(f"Recall@K:                {avg_recall * 100:.2f}%")
    print(f"Precision@K:             {avg_precision * 100:.2f}%")
    print(f"Mean Reciprocal Rank:    {avg_mrr:.4f}")
    print(f"Average Retrieval Lat:   {avg_retrieval_ms:.2f} ms")
    print(f"Average Generation Lat:  {avg_generation_s:.2f} s")
    print(f"Citation Accuracy:       {citation_accuracy:.2f}%")
    print(f"Answer Faithfulness:     {answer_accuracy:.2f}%")
    print(f"Appropriate Refusal:     {refusal_rate:.2f}%")
    print("=" * 80)

    # Save output to JSON artifact
    output_path = Path(backend_dir) / "tests" / "benchmark_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "metrics": {
                "recall_at_k": round(avg_recall, 4),
                "precision_at_k": round(avg_precision, 4),
                "mrr": round(avg_mrr, 4),
                "avg_retrieval_latency_ms": round(avg_retrieval_ms, 2),
                "avg_generation_latency_s": round(avg_generation_s, 2),
                "citation_accuracy_pct": round(citation_accuracy, 2),
                "answer_faithfulness_pct": round(answer_accuracy, 2),
                "appropriate_refusal_pct": round(refusal_rate, 2),
            },
            "questions": results,
        }, f, indent=2, ensure_ascii=False)
    print(f"Benchmark results saved to: {output_path}")


if __name__ == "__main__":
    run_evaluation()
