import os
import uuid
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from fastapi import UploadFile, HTTPException, status
import pymupdf

from app.core.config import settings
from app.schemas.paper import PaperMetadata
from app.services.vector_store import vector_store


def format_bytes(size_bytes: int) -> str:
    """Format bytes into a human-readable string (KB, MB, GB)."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


class PDFService:
    """Handles PDF validation, file system storage, and metadata extraction."""

    def __init__(self):
        # In-memory registry for uploaded papers in Stage 1
        # Maps paper_id -> PaperMetadata
        self._registry: Dict[str, PaperMetadata] = {}

    def get_all_papers(self) -> List[PaperMetadata]:
        """Returns all registered papers ordered by upload timestamp descending."""
        return sorted(
            list(self._registry.values()),
            key=lambda p: p.upload_timestamp,
            reverse=True,
        )

    def get_paper_by_id(self, paper_id: str) -> Optional[PaperMetadata]:
        """Retrieve paper metadata by its unique ID."""
        return self._registry.get(paper_id)

    def delete_paper(self, paper_id: str) -> bool:
        """Deletes a paper from the registry, removes its file from disk, and cleans up its vector indexes."""
        paper = self._registry.pop(paper_id, None)
        if not paper:
            return False

        # Clean up isolated vector index and cached chunks
        vector_store.delete_paper_index(paper_id)

        file_path = settings.upload_path / paper.stored_filename
        if file_path.exists():
            try:
                os.remove(file_path)
            except OSError:
                pass
        return True

    async def validate_and_process_upload(self, file: UploadFile) -> PaperMetadata:
        """
        Validates the uploaded file for:
        1. File extension (.pdf)
        2. Maximum file size (enforcing MAX_UPLOAD_SIZE_MB)
        3. Valid PDF magic bytes header (%PDF-)
        4. Valid PDF structure readable by PyMuPDF
        
        Extracts metadata and saves the file to the configured uploads folder.
        """
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file must have a valid filename.",
            )

        original_name = Path(file.filename).name
        ext = Path(original_name).suffix.lower()

        # 1. Extension check
        if ext not in settings.ALLOWED_EXTENSIONS:
            allowed = ", ".join(settings.ALLOWED_EXTENSIONS)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type '{ext}'. Only {allowed} files are supported.",
            )

        # 2. Read content while checking size limit
        content = bytearray()
        max_bytes = settings.max_upload_size_bytes
        chunk_size = 1024 * 1024  # 1MB chunks

        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            content.extend(chunk)
            if len(content) > max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=(
                        f"File size exceeds the limit of {settings.MAX_UPLOAD_SIZE_MB} MB. "
                        f"Received at least {len(content) / (1024 * 1024):.1f} MB."
                    ),
                )

        file_size_bytes = len(content)
        if file_size_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is empty (0 bytes).",
            )

        # 3. Magic bytes validation (%PDF-)
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file signature: Content is not a valid PDF document.",
            )

        # 4. PyMuPDF parsing and validation
        try:
            doc = pymupdf.open(stream=bytes(content), filetype="pdf")
            page_count = len(doc)
            if page_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The PDF document does not contain any readable pages.",
                )

            # Extract basic document metadata
            doc_meta = doc.metadata or {}
            raw_title = doc_meta.get("title", "").strip()
            raw_author = doc_meta.get("author", "").strip()

            # Clean or fallback title
            title = raw_title if raw_title and len(raw_title) > 2 else Path(original_name).stem
            author = raw_author if raw_author else None

            doc.close()
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to parse PDF document structure: {str(e)}",
            )

        # 5. Save file to disk with unique identifier
        paper_id = str(uuid.uuid4())
        safe_stem = "".join(c for c in Path(original_name).stem if c.isalnum() or c in ("-", "_")).strip()
        safe_stem = safe_stem[:50] if safe_stem else "paper"
        stored_filename = f"{paper_id}_{safe_stem}.pdf"
        target_path = settings.upload_path / stored_filename

        with open(target_path, "wb") as f:
            f.write(content)

        # 6. Create PaperMetadata record
        paper_metadata = PaperMetadata(
            id=paper_id,
            original_name=original_name,
            stored_filename=stored_filename,
            file_size_bytes=file_size_bytes,
            file_size_formatted=format_bytes(file_size_bytes),
            page_count=page_count,
            title=title,
            author=author,
        )

        self._registry[paper_id] = paper_metadata
        return paper_metadata


pdf_service = PDFService()
