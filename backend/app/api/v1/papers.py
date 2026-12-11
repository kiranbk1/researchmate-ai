from fastapi import APIRouter, File, UploadFile, HTTPException, status
from app.schemas.paper import (
    PaperMetadata,
    PaperUploadResponse,
    PaperListResponse,
    PaperDeleteResponse,
)
from app.schemas.rag import (
    IndexPaperResponse,
    IndexStatusResponse,
    ChatRequest,
    ChatResponse,
)
from app.services.pdf_service import pdf_service
from app.services.rag_service import rag_service

router = APIRouter(prefix="/papers", tags=["Papers"])


@router.post(
    "/upload",
    response_model=PaperUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a research paper PDF",
)
async def upload_paper(file: UploadFile = File(..., description="PDF document file")):
    """
    Upload a scientific research paper PDF.
    Validates file extension, size limit, PDF magic bytes header, and extracts basic metadata.
    """
    metadata = await pdf_service.validate_and_process_upload(file)
    return PaperUploadResponse(
        success=True,
        message=f"Paper '{metadata.original_name}' uploaded and verified successfully.",
        paper=metadata,
    )


@router.get(
    "",
    response_model=PaperListResponse,
    summary="List all uploaded research papers",
)
async def list_papers():
    """Returns a list of all currently uploaded and registered research papers."""
    papers = pdf_service.get_all_papers()
    return PaperListResponse(count=len(papers), papers=papers)


@router.get(
    "/{paper_id}",
    response_model=PaperMetadata,
    summary="Get paper details by ID",
)
async def get_paper(paper_id: str):
    """Retrieve metadata for a specific uploaded paper."""
    paper = pdf_service.get_paper_by_id(paper_id)
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper with ID '{paper_id}' not found.",
        )
    return paper


@router.delete(
    "/{paper_id}",
    response_model=PaperDeleteResponse,
    summary="Delete a paper by ID",
)
async def delete_paper(paper_id: str):
    """Delete a paper from the library and remove its file from disk."""
    success = pdf_service.delete_paper(paper_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper with ID '{paper_id}' not found.",
        )
    return PaperDeleteResponse(
        success=True,
        message="Paper deleted successfully.",
        id=paper_id,
    )


@router.post(
    "/{paper_id}/index",
    response_model=IndexPaperResponse,
    summary="Index paper text into isolated FAISS vector store",
)
async def index_paper(paper_id: str):
    """
    Extracts page-by-page text, creates overlapping chunks with page numbers,
    generates Sentence Transformer embeddings, and creates an isolated FAISS index for the paper.
    """
    return await rag_service.index_paper(paper_id)


@router.get(
    "/{paper_id}/index-status",
    response_model=IndexStatusResponse,
    summary="Get paper vector indexing status",
)
async def get_index_status(paper_id: str):
    """Checks whether the paper has been indexed and returns chunk count."""
    return await rag_service.get_index_status(paper_id)


@router.post(
    "/{paper_id}/chat",
    response_model=ChatResponse,
    summary="Ask research questions grounded in the paper",
)
async def chat_with_paper(paper_id: str, request: ChatRequest):
    """
    Retrieves most relevant chunks from the paper's vector index and synthesizes
    a factual answer using Ollama qwen2.5:3b with verifiable page citations.
    """
    return await rag_service.chat(paper_id=paper_id, question=request.message)

