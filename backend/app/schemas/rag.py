from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class ChunkMetadata(BaseModel):
    """Metadata representing a single text chunk extracted from a PDF page."""
    chunk_id: str = Field(..., description="Unique chunk identifier")
    paper_id: str = Field(..., description="ID of the parent paper")
    page_number: int = Field(..., description="1-indexed original page number where chunk appears")
    text: str = Field(..., description="Text content of the chunk")
    section_heading: Optional[str] = Field(None, description="Enclosing or preceding section heading")
    parent_context: Optional[str] = Field(None, description="Wider surrounding context or parent paragraph")


class IndexStatusResponse(BaseModel):
    """Status indicating whether a paper has been vector-indexed."""
    paper_id: str = Field(..., description="Paper ID")
    is_indexed: bool = Field(..., description="Whether vector index is ready for retrieval")
    chunk_count: int = Field(default=0, description="Total chunks indexed")
    embedding_model: str = Field(..., description="Embedding model name used")
    message: Optional[str] = Field(None, description="Detailed status message")


class IndexPaperResponse(BaseModel):
    """Response returned upon completing paper indexing."""
    success: bool = True
    paper_id: str = Field(..., description="Indexed paper ID")
    chunk_count: int = Field(..., description="Number of text chunks created")
    page_count: int = Field(..., description="Total pages processed")
    message: str = Field(..., description="Status summary")


class Citation(BaseModel):
    """Verifiable page-level citation with supporting excerpt and relevance score."""
    paper_id: str = Field(..., description="Source paper ID")
    page_number: int = Field(..., description="1-indexed page number")
    excerpt: str = Field(..., description="Supporting text passage from the document")
    score: float = Field(..., description="Relevance score (0.0 to 1.0)")
    relevance_label: str = Field(default="Relevant", description="Descriptive relevance level (e.g., High Relevance, Relevant)")
    section_heading: Optional[str] = Field(None, description="Associated section title if available")


class ChatRequest(BaseModel):
    """Request payload for paper chat queries."""
    message: str = Field(..., min_length=1, max_length=4000, description="User question about the paper")


class ChatResponse(BaseModel):
    """Grounded chat response including citations, evidence sufficiency flag, and confidence."""
    success: bool = True
    paper_id: str = Field(..., description="ID of the paper queried")
    question: str = Field(..., description="Original user question")
    answer: str = Field(..., description="Synthesized answer grounded in retrieved evidence")
    citations: List[Citation] = Field(default_factory=list, description="Verifiable citations from document")
    has_sufficient_evidence: bool = Field(default=True, description="False if evidence is insufficient to answer")
    evidence_status: Literal["supported", "partially_supported", "insufficient_evidence"] = Field(
        default="supported",
        description="Factual grounding status of the answer"
    )
    confidence: Literal["high", "medium", "low", "none"] = Field(
        default="high",
        description="Retrieval confidence tier"
    )
    model_used: str = Field(..., description="LLM model identifier used for synthesis")
    retrieval_latency_ms: Optional[float] = Field(None, description="Retrieval and reranking time in milliseconds")
    generation_latency_ms: Optional[float] = Field(None, description="LLM generation time in milliseconds")
