import re
import unicodedata
from pathlib import Path
from typing import List, Tuple, Optional
from fastapi import HTTPException, status
import pymupdf

from app.core.config import settings
from app.schemas.rag import ChunkMetadata


# Common section headers in scientific papers
SECTION_HEADER_REGEX = re.compile(
    r"^(?:(?:\d+\.)*\d+\s+[A-Z][\w\s\-]+|Abstract|Introduction|Related Work|Method(?:ology)?|Experiments|Results|Discussion|Conclusion|References)",
    re.MULTILINE,
)

PROTECTED_ABBREVIATIONS = [
    "e.g.", "i.e.", "et al.", "Fig.", "Figs.", "Tab.", "Tabs.", "Ref.", "Refs.",
    "eq.", "Eq.", "no.", "No.", "vs.", "approx.", "vol.", "sec.", "Sec.", "Dr.", "Prof."
]


class DocumentProcessor:
    """
    Advanced PDF document processor that preserves:
    - 1-indexed page boundaries for accurate citations
    - Paragraph and section structural boundaries
    - Full sentence integrity (no splitting mid-sentence or mid-formula)
    - Section headings associated with text chunks
    - Deduplication of overlapping text
    """

    def __init__(self, chunk_size: Optional[int] = None, chunk_overlap: Optional[int] = None):
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

    def _validate_file_path(self, file_path: Path) -> Path:
        """Ensure the target file is strictly within the allowed uploads directory."""
        resolved = file_path.resolve()
        upload_dir = settings.upload_path.resolve()
        if not str(resolved).startswith(str(upload_dir)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Security violation: File path outside authorized uploads directory.",
            )
        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target document file '{resolved.name}' was not found on disk.",
            )
        return resolved

    def extract_pages(self, file_path: Path) -> List[Tuple[int, str]]:
        """
        Extracts raw text page by page from a PDF.
        Returns a list of tuples: (page_number_1_indexed, page_text).
        """
        valid_path = self._validate_file_path(file_path)
        pages_content = []

        try:
            doc = pymupdf.open(valid_path)
            for page_idx in range(len(doc)):
                page = doc[page_idx]
                raw_text = page.get_text("text")
                # Normalize Unicode ligatures (e.g. fi, fl, ffi) and clean whitespace
                normalized = unicodedata.normalize("NFKD", raw_text)
                cleaned_text = re.sub(r"[ \t]+", " ", normalized).strip()
                pages_content.append((page_idx + 1, cleaned_text))
            doc.close()
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to extract text from PDF: {str(e)}",
            )

        return pages_content

    def _split_into_sentences(self, text: str) -> List[str]:
        """Splits a block of text into complete sentences without breaking on abbreviations."""
        if not text:
            return []

        # Protect known abbreviations by replacing their period with a placeholder
        protected = text
        for abbr in PROTECTED_ABBREVIATIONS:
            replacement = abbr.replace(".", "@@DOT@@")
            # Replace case-insensitively or exact match
            protected = re.sub(re.escape(abbr), replacement, protected, flags=re.IGNORECASE)

        # Also protect decimal numbers like 3.57% or 0.25
        protected = re.sub(r"(\d+)\.(\d+)", r"\1@@DOT@@\2", protected)

        # Normalize whitespace
        protected = re.sub(r"\s+", " ", protected).strip()

        # Split on sentence terminals followed by space or end of string
        parts = re.split(r"(?<=[.!?])\s+", protected)

        # Restore dots
        sentences = [p.replace("@@DOT@@", ".").strip() for p in parts if p and len(p.strip()) > 0]
        return sentences if sentences else [text.strip()]

    def _detect_section_heading(self, line: str) -> Optional[str]:
        """Detects whether a short line looks like an academic section heading."""
        cleaned = line.strip()
        if len(cleaned) < 4 or len(cleaned) > 80:
            return None
        if SECTION_HEADER_REGEX.match(cleaned):
            return cleaned
        return None

    def chunk_document(self, paper_id: str, file_path: Path) -> List[ChunkMetadata]:
        """
        Extracts pages and divides page text into structure-aware, overlapping chunks.
        Preserves original 1-indexed page numbers, paragraph context, complete sentences,
        and section headers.
        """
        valid_path = self._validate_file_path(file_path)
        chunks: List[ChunkMetadata] = []
        chunk_counter = 0
        total_extracted_chars = 0

        try:
            doc = pymupdf.open(valid_path)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to open PDF document: {str(e)}",
            )

        current_section: Optional[str] = None

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_num = page_idx + 1

            # Extract text blocks (blocks preserve paragraphs and structural layout)
            blocks = page.get_text("blocks")
            page_paragraphs: List[str] = []

            for b in blocks:
                # b = (x0, y0, x1, y1, text, block_no, block_type)
                if len(b) >= 5 and b[6] == 0:  # block_type 0 is text
                    raw_block = unicodedata.normalize("NFKD", b[4])
                    clean_block = re.sub(r"[ \t]+", " ", raw_block).strip()
                    if clean_block:
                        page_paragraphs.append(clean_block)

            # Fallback to plain text if blocks returned nothing
            if not page_paragraphs:
                raw_text = unicodedata.normalize("NFKD", page.get_text("text"))
                cleaned_text = re.sub(r"[ \t]+", " ", raw_text).strip()
                if cleaned_text:
                    page_paragraphs = [p.strip() for p in cleaned_text.split("\n\n") if p.strip()]

            if not page_paragraphs:
                continue

            page_full_text = " ".join(page_paragraphs)
            total_extracted_chars += len(page_full_text)

            # Process paragraphs into sentence-aware chunks
            for para in page_paragraphs:
                # Check if paragraph is actually a section heading
                detected_header = self._detect_section_heading(para)
                if detected_header:
                    current_section = detected_header
                    # If it's purely a short header line, don't chunk it alone; let it attach to following content
                    if len(para.split()) <= 8:
                        continue

                sentences = self._split_into_sentences(para)
                if not sentences:
                    continue

                accumulated_sentences: List[str] = []
                current_length = 0

                idx = 0
                while idx < len(sentences):
                    sentence = sentences[idx]
                    sentence_len = len(sentence)

                    # If a single sentence exceeds chunk_size, split it into word clauses
                    if sentence_len > self.chunk_size:
                        words = sentence.split()
                        w_idx = 0
                        while w_idx < len(words):
                            clause = []
                            c_len = 0
                            while w_idx < len(words) and (c_len + len(words[w_idx]) + 1) <= self.chunk_size:
                                clause.append(words[w_idx])
                                c_len += len(words[w_idx]) + 1
                                w_idx += 1
                            if not clause and w_idx < len(words):
                                clause.append(words[w_idx])
                                w_idx += 1
                            clause_str = " ".join(clause)
                            chunk_counter += 1
                            chunks.append(
                                ChunkMetadata(
                                    chunk_id=f"{paper_id}_c{chunk_counter}",
                                    paper_id=paper_id,
                                    page_number=page_num,
                                    text=clause_str,
                                    section_heading=current_section,
                                    parent_context=para[:400],
                                )
                            )
                        idx += 1
                        continue

                    if current_length + sentence_len + 1 <= self.chunk_size:
                        accumulated_sentences.append(sentence)
                        current_length += sentence_len + 1
                        idx += 1
                    else:
                        # Emit chunk with complete sentences
                        chunk_text = " ".join(accumulated_sentences).strip()
                        if chunk_text:
                            chunk_counter += 1
                            chunks.append(
                                ChunkMetadata(
                                    chunk_id=f"{paper_id}_c{chunk_counter}",
                                    paper_id=paper_id,
                                    page_number=page_num,
                                    text=chunk_text,
                                    section_heading=current_section,
                                    parent_context=para[:400],
                                )
                            )

                        # Overlap: keep trailing complete sentences that fit within chunk_overlap
                        overlap_sentences = []
                        overlap_len = 0
                        for rev_s in reversed(accumulated_sentences):
                            if overlap_len + len(rev_s) + 1 <= self.chunk_overlap:
                                overlap_sentences.insert(0, rev_s)
                                overlap_len += len(rev_s) + 1
                            else:
                                break

                        # Reset accumulated with the overlap
                        accumulated_sentences = list(overlap_sentences)
                        current_length = overlap_len

                        # Avoid infinite loop if overlap prevented advancing
                        if not accumulated_sentences:
                            accumulated_sentences.append(sentence)
                            current_length = sentence_len + 1
                            idx += 1

                # Emit final accumulated sentences in this paragraph
                if accumulated_sentences:
                    chunk_text = " ".join(accumulated_sentences).strip()
                    if chunk_text:
                        chunk_counter += 1
                        chunks.append(
                            ChunkMetadata(
                                chunk_id=f"{paper_id}_c{chunk_counter}",
                                paper_id=paper_id,
                                page_number=page_num,
                                text=chunk_text,
                                section_heading=current_section,
                                parent_context=para[:400],
                            )
                        )

        doc.close()

        if total_extracted_chars == 0 or len(chunks) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The document contains no extractable text. It may be an image-only, scanned, or empty PDF.",
            )

        # Deduplication: remove adjacent chunks that have >90% lexical duplicate overlap
        deduplicated_chunks: List[ChunkMetadata] = []
        for c in chunks:
            if not deduplicated_chunks:
                deduplicated_chunks.append(c)
                continue
            prev_words = set(deduplicated_chunks[-1].text.lower().split())
            curr_words = set(c.text.lower().split())
            if prev_words and curr_words:
                overlap_ratio = len(prev_words & curr_words) / float(min(len(prev_words), len(curr_words)))
                if overlap_ratio >= 0.95 and deduplicated_chunks[-1].page_number == c.page_number:
                    # Chunks are near duplicates on same page; retain the longer one
                    if len(c.text) > len(deduplicated_chunks[-1].text):
                        deduplicated_chunks[-1] = c
                    continue
            deduplicated_chunks.append(c)

        return deduplicated_chunks


document_processor = DocumentProcessor()
