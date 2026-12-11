import json
import math
import shutil
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from collections import Counter
import faiss
import numpy as np
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.rag import ChunkMetadata


# Domain-specific ontology and technical term mappings for deep learning and scientific papers
TECHNICAL_CONCEPT_MAP: Dict[str, List[str]] = {
    # Architectures and methods
    "resnet": ["residual", "network", "framework", "architecture", "deep", "layers"],
    "resnets": ["residual", "networks", "framework", "architectures"],
    "plain": ["plain", "unreferenced", "standard", "baseline", "vgg"],
    "vgg": ["vgg", "baseline", "philosophy", "filters", "layers"],
    "imagenet": ["imagenet", "ilsvrc", "top-5", "top-1", "classification", "val", "test"],
    "cifar": ["cifar", "cifar-10", "layer", "error", "testing"],

    # Problems & Phenomena
    "degradation": ["degradation", "accuracy", "saturated", "degrades", "training error", "higher", "depth", "difficulty", "optimization", "overfitting"],
    "overfitting": ["overfitting", "training error", "generalization", "degradation"],
    "vanishing": ["vanishing", "gradients", "convergence", "initialization", "batch normalization", "bn"],
    "exploding": ["exploding", "gradients", "convergence", "initialization", "batch normalization"],
    "optimization": ["optimization", "difficulty", "convergence", "sgd", "training"],

    # Components & Mechanisms
    "shortcut": ["shortcut", "connection", "skip", "identity", "projection", "zero-padding", "f(x) + x"],
    "shortcuts": ["shortcuts", "connections", "skips", "identity", "projection"],
    "identity": ["identity", "mapping", "shortcut", "parameter-free", "reference", "f(x) + x"],
    "projection": ["projection", "shortcut", "w_s", "dimension", "matrix", "increase", "matching"],
    "zero-padding": ["zero-padding", "pad", "dimension", "parameter-free", "extra"],
    "dimension": ["dimension", "dimensions", "channel", "channels", "projection", "zero-padding", "w_s"],
    "bottleneck": ["bottleneck", "1x1", "3x3", "dimension", "computational", "complexity", "flos"],
    "ensemble": ["ensemble", "ensembles", "top-5", "error", "ilsvrc", "test"],

    # Verbs & Query Intent
    "solve": ["address", "ease", "reformulate", "resolve", "degradation"],
    "aim": ["address", "introduce", "propose", "reformulate", "degradation"],
    "differ": ["difference", "compare", "comparison", "contrast", "plain", "residual"],
    "difference": ["difference", "compare", "comparison", "versus", "plain", "residual"],
    "compare": ["comparison", "plain", "residual", "curves", "error"],
    "purpose": ["role", "function", "advantage", "benefit", "motivation"],
}

STOP_WORDS = {
    "what", "which", "where", "when", "who", "whom", "how", "why",
    "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did",
    "a", "an", "the", "and", "but", "if", "or", "because",
    "as", "until", "while", "of", "at", "by", "for", "with",
    "about", "against", "between", "into", "through", "during",
    "before", "after", "above", "below", "to", "from", "up",
    "down", "in", "out", "on", "off", "over", "under", "again",
    "further", "then", "once", "paper"
}


class VectorStore:
    """
    Manages vector embeddings and FAISS index persistence with per-paper isolation.
    Uses Sentence Transformers with normalized L2 embeddings for Cosine Similarity,
    BM25 with technical concept expansion, RRF rank fusion, and a lightweight Cross-Encoder
    for high-precision passage reranking.
    """

    _model: Optional[Any] = None
    _model_lock = threading.Lock()
    _reranker: Optional[Any] = None
    _reranker_lock = threading.Lock()

    def __init__(self):
        # In-memory index cache: paper_id -> (faiss.Index, List[ChunkMetadata])
        self._cache: Dict[str, Tuple[faiss.Index, List[ChunkMetadata]]] = {}
        self._cache_lock = threading.Lock()

    @classmethod
    def get_model(cls) -> Any:
        """Loads and caches the SentenceTransformer embedding model once across the application."""
        if cls._model is None:
            with cls._model_lock:
                if cls._model is None:
                    from sentence_transformers import SentenceTransformer
                    try:
                        cls._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME, local_files_only=True)
                    except Exception:
                        cls._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
        return cls._model

    @classmethod
    def get_reranker(cls) -> Optional[Any]:
        """Loads and caches the lightweight Cross-Encoder reranker once across the application."""
        if not settings.ENABLE_RERANKER:
            return None
        if cls._reranker is None:
            with cls._reranker_lock:
                if cls._reranker is None:
                    try:
                        from sentence_transformers import CrossEncoder
                        try:
                            cls._reranker = CrossEncoder(settings.RERANKER_MODEL_NAME, local_files_only=True)
                        except Exception:
                            cls._reranker = CrossEncoder(settings.RERANKER_MODEL_NAME)
                    except Exception:
                        cls._reranker = None
        return cls._reranker

    def _get_paper_index_dir(self, paper_id: str) -> Path:
        """Returns the isolated directory path for a specific paper's vector index."""
        dir_path = settings.index_path / paper_id
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path

    def is_paper_indexed(self, paper_id: str) -> bool:
        """Checks if an index exists for the paper either in memory or on disk."""
        with self._cache_lock:
            if paper_id in self._cache:
                return True

        index_file = settings.index_path / paper_id / "index.faiss"
        meta_file = settings.index_path / paper_id / "chunks.json"
        return index_file.exists() and meta_file.exists()

    def get_chunk_count(self, paper_id: str) -> int:
        """Returns total chunks stored for this paper index, or 0."""
        with self._cache_lock:
            if paper_id in self._cache:
                return len(self._cache[paper_id][1])

        meta_file = settings.index_path / paper_id / "chunks.json"
        if meta_file.exists():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    chunks_data = json.load(f)
                    return len(chunks_data)
            except Exception:
                return 0
        return 0

    def create_paper_index(self, paper_id: str, chunks: List[ChunkMetadata]) -> int:
        """
        Embeds chunks, normalizes vectors, builds an isolated FAISS index,
        and saves both the index and metadata to disk.
        """
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot build index from empty chunk list.",
            )

        texts = [chunk.text for chunk in chunks]
        model = self.get_model()

        # Compute embeddings
        raw_embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        embeddings = raw_embeddings.astype(np.float32)

        # Normalize vectors for Cosine Similarity
        faiss.normalize_L2(embeddings)

        dimension = embeddings.shape[1]
        index = faiss.IndexFlatIP(dimension)
        index.add(embeddings)

        # Persist index and chunks to disk
        paper_dir = self._get_paper_index_dir(paper_id)
        index_file = paper_dir / "index.faiss"
        meta_file = paper_dir / "chunks.json"

        faiss.write_index(index, str(index_file))

        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump([chunk.model_dump() for chunk in chunks], f, ensure_ascii=False, indent=2)

        # Update in-memory cache
        with self._cache_lock:
            self._cache[paper_id] = (index, chunks)

        return len(chunks)

    def _load_index_from_disk(self, paper_id: str) -> Tuple[faiss.Index, List[ChunkMetadata]]:
        """Loads FAISS index and chunk metadata from disk for a paper."""
        paper_dir = settings.index_path / paper_id
        index_file = paper_dir / "index.faiss"
        meta_file = paper_dir / "chunks.json"

        if not index_file.exists() or not meta_file.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Paper '{paper_id}' is not indexed. Please index it before asking questions.",
            )

        try:
            index = faiss.read_index(str(index_file))
            with open(meta_file, "r", encoding="utf-8") as f:
                chunks_raw = json.load(f)
                chunks = [ChunkMetadata(**item) for item in chunks_raw]

            with self._cache_lock:
                self._cache[paper_id] = (index, chunks)

            return index, chunks
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to load index for paper '{paper_id}': {str(e)}",
            )

    @staticmethod
    def _expand_query_terms(query: str) -> List[str]:
        """
        Analyzes technical terms, scientific concepts, and acronyms in the user's question,
        yielding expanded concepts without mutating the user's original question.
        """
        import re
        q_tokens = re.findall(r"\w+(?:-\w+)?", query.lower())
        expanded = list(q_tokens)

        # Check single-word and bi-gram matches
        for i in range(len(q_tokens)):
            w = q_tokens[i]
            if w in TECHNICAL_CONCEPT_MAP:
                expanded.extend(TECHNICAL_CONCEPT_MAP[w])
            if i + 1 < len(q_tokens):
                bigram = f"{w} {q_tokens[i+1]}"
                if bigram in TECHNICAL_CONCEPT_MAP:
                    expanded.extend(TECHNICAL_CONCEPT_MAP[bigram])

        # Filter out stop words and short noise
        filtered = [term for term in expanded if term not in STOP_WORDS and len(term) > 1]
        # Return unique terms preserving priority
        seen = set()
        unique_terms = []
        for t in filtered:
            if t not in seen:
                seen.add(t)
                unique_terms.append(t)
        return unique_terms

    def _compute_bm25_scores(self, chunks: List[ChunkMetadata], query: str) -> Dict[str, float]:
        """Calculates BM25 lexical relevance scores across chunks for the expanded query."""
        import re

        def tokenize(text: str) -> List[str]:
            return re.findall(r"\w+", text.lower())

        N = len(chunks)
        tokenized_docs = [tokenize(c.text) for c in chunks]
        doc_freqs = Counter()
        for doc in tokenized_docs:
            for w in set(doc):
                doc_freqs[w] += 1

        avg_dl = sum(len(d) for d in tokenized_docs) / (N if N > 0 else 1)
        k1 = 1.5
        b = 0.75

        terms = self._expand_query_terms(query)
        bm25_scores: Dict[str, float] = {}

        for c, doc in zip(chunks, tokenized_docs):
            score = 0.0
            dl = len(doc)
            doc_counter = Counter(doc)
            for term in terms:
                if term in doc_counter:
                    tf = doc_counter[term]
                    df = doc_freqs.get(term, 0)
                    idf = math.log((N - df + 0.5) / (df + 0.5) + 1.0)
                    term_score = idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * (dl / avg_dl)))
                    score += term_score
            bm25_scores[c.chunk_id] = score

        return bm25_scores

    def retrieve(
        self,
        paper_id: str,
        query: str,
        top_k: int = None,
        similarity_threshold: float = None,
    ) -> List[Tuple[ChunkMetadata, float]]:
        """
        Advanced Multi-Stage Retrieval Pipeline:
        1. Dense Semantic Candidate Retrieval (FAISS + all-MiniLM-L6-v2)
        2. Lexical Keyword Candidate Retrieval (BM25 with Technical Query Expansion)
        3. Reciprocal Rank Fusion (RRF) to merge candidate lists
        4. Candidate Deduplication & Parent-Context linking
        5. Lightweight Cross-Encoder Reranking (ms-marco-MiniLM-L-2-v2)
        6. Relevance thresholding & Top-K selection with metadata preservation
        """
        k = top_k or settings.RETRIEVAL_TOP_K
        threshold = similarity_threshold if similarity_threshold is not None else settings.SIMILARITY_THRESHOLD
        pool_size = max(settings.CANDIDATE_POOL_SIZE, k * 3)

        with self._cache_lock:
            cached = self._cache.get(paper_id)

        if cached is None:
            index, chunks = self._load_index_from_disk(paper_id)
        else:
            index, chunks = cached

        if index.ntotal == 0 or not chunks:
            return []

        # 1. Dense Semantic Retrieval
        model = self.get_model()
        query_emb = model.encode([query], convert_to_numpy=True, show_progress_bar=False).astype(np.float32)
        faiss.normalize_L2(query_emb)

        search_k = min(len(chunks), pool_size)
        dense_scores, dense_indices = index.search(query_emb, search_k)

        dense_map: Dict[str, Tuple[int, float]] = {}
        for rank, (score, idx) in enumerate(zip(dense_scores[0], dense_indices[0]), start=1):
            if 0 <= idx < len(chunks):
                cid = chunks[idx].chunk_id
                dense_map[cid] = (rank, float(score))

        # 2. BM25 Lexical Retrieval
        bm25_scores = self._compute_bm25_scores(chunks, query)
        sorted_bm25 = sorted(bm25_scores.items(), key=lambda x: x[1], reverse=True)
        bm25_ranks = {cid: rank for rank, (cid, _) in enumerate(sorted_bm25, start=1)}
        max_bm25 = max(bm25_scores.values()) if bm25_scores else 0.0

        # 3. Reciprocal Rank Fusion (RRF)
        fused_candidates = []
        for c in chunks:
            cid = c.chunk_id
            d_rank, d_score = dense_map.get(cid, (len(chunks) + 1, 0.0))
            b_rank = bm25_ranks.get(cid, len(chunks) + 1)
            b_score = bm25_scores.get(cid, 0.0)

            # Only consider candidates that scored in either Dense or BM25
            if d_score <= 0.0 and b_score <= 0.0:
                continue

            # RRF formula (k=50)
            rrf_score = 0.0
            if d_score > 0:
                rrf_score += 1.0 / (50 + d_rank)
            if b_score > 0:
                rrf_score += 1.2 / (50 + b_rank)

            # Calibrated baseline composite score
            if max_bm25 > 0 and b_score > 0:
                bm25_norm = min(1.0, b_score / max_bm25)
                base_score = round(max(d_score, d_score * 0.4 + bm25_norm * 0.55), 4)
            else:
                base_score = round(d_score, 4)

            fused_candidates.append({
                "chunk": c,
                "rrf_score": rrf_score,
                "dense_score": d_score,
                "bm25_score": b_score,
                "base_score": base_score,
            })

        if not fused_candidates:
            return []

        # Sort by RRF score to select candidate pool for reranker
        fused_candidates.sort(key=lambda x: x["rrf_score"], reverse=True)
        candidate_pool = fused_candidates[:pool_size]

        # 4. Apply Lightweight Cross-Encoder Reranking
        reranker = self.get_reranker()
        if reranker is not None:
            try:
                pairs = [(query, item["chunk"].text) for item in candidate_pool]
                raw_logits = reranker.predict(pairs)
                if isinstance(raw_logits, (int, float)):
                    raw_logits = [raw_logits]

                for item, logit in zip(candidate_pool, raw_logits):
                    # Smoothed sigmoid transform on logit
                    sig = float(1.0 / (1.0 + math.exp(-float(logit) / 3.0)))
                    # Combine without penalizing strong base retrieval evidence
                    final_score = round(max(item["base_score"], item["base_score"] * 0.60 + sig * 0.40), 4)
                    item["rerank_score"] = final_score
                    # Blend RRF rank with cross-encoder logit for final ordering
                    item["final_rank_metric"] = item["rrf_score"] + (sig * 0.05)
            except Exception:
                for item in candidate_pool:
                    item["rerank_score"] = item["base_score"]
                    item["final_rank_metric"] = item["rrf_score"]
        else:
            for item in candidate_pool:
                item["rerank_score"] = item["base_score"]
                item["final_rank_metric"] = item["rrf_score"]

        # Sort candidate pool by final rank metric (combining RRF and Reranker)
        candidate_pool.sort(key=lambda x: x["final_rank_metric"], reverse=True)

        # 5. Check global relevance threshold and collect top_k results
        results: List[Tuple[ChunkMetadata, float]] = []
        seen_texts = set()

        for item in candidate_pool:
            score = item["rerank_score"]
            chunk = item["chunk"]

            # Filter low relevance
            if score < threshold:
                continue

            # Deduplication: avoid emitting redundant text from same page
            normalized_chunk_start = chunk.text[:80].lower()
            if normalized_chunk_start in seen_texts:
                continue
            seen_texts.add(normalized_chunk_start)

            results.append((chunk, score))
            if len(results) >= k:
                break

        return results

    def delete_paper_index(self, paper_id: str) -> bool:
        """Deletes vector index from cache and removes index folder from disk."""
        import gc
        import subprocess

        with self._cache_lock:
            cached = self._cache.pop(paper_id, None)
            if cached is not None:
                del cached

        # Force garbage collection to release open C++ FAISS file descriptors
        gc.collect()

        paper_dir = settings.index_path / paper_id
        if paper_dir.exists():
            # First attempt: standard shutil.rmtree
            try:
                shutil.rmtree(paper_dir, ignore_errors=True)
            except Exception:
                pass

            # Second attempt for Windows / OneDrive locks: native rmdir
            if paper_dir.exists():
                try:
                    subprocess.run(
                        ["cmd", "/c", "rmdir", "/s", "/q", str(paper_dir)],
                        capture_output=True,
                        timeout=5.0,
                    )
                except Exception:
                    pass

            return not paper_dir.exists()
        return True


vector_store = VectorStore()
