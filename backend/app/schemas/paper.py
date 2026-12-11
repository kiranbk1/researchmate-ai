from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response schema."""
    status: str = Field(default="ok", description="Server status indicator")
    app_name: str = Field(..., description="Application name")
    version: str = Field(..., description="Application version")
    environment: str = Field(..., description="Active environment name")
    max_upload_size_mb: int = Field(..., description="Configured max upload size in MB")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Current server UTC timestamp")


class PaperMetadata(BaseModel):
    """Extracted metadata and storage details for an uploaded research paper."""
    id: str = Field(..., description="Unique paper identifier (UUID)")
    original_name: str = Field(..., description="Original name of the uploaded PDF file")
    stored_filename: str = Field(..., description="Sanitized local file name on disk")
    file_size_bytes: int = Field(..., description="File size in bytes")
    file_size_formatted: str = Field(..., description="Human-readable file size (e.g. 2.4 MB)")
    page_count: int = Field(..., description="Total number of pages extracted from PDF")
    title: Optional[str] = Field(None, description="Paper title extracted from PDF metadata if available")
    author: Optional[str] = Field(None, description="Paper author/creator extracted from PDF metadata if available")
    upload_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp when file was uploaded")


class PaperUploadResponse(BaseModel):
    """Response returned upon successful paper upload."""
    success: bool = True
    message: str = "Paper uploaded and validated successfully"
    paper: PaperMetadata


class PaperListResponse(BaseModel):
    """Response returned when fetching all uploaded papers."""
    count: int
    papers: List[PaperMetadata]


class PaperDeleteResponse(BaseModel):
    """Response returned upon paper deletion."""
    success: bool = True
    message: str
    id: str
