"""
Pydantic model representing raw document or data processing state.
"""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class IngestedDocument(BaseModel):
    """
    Schema representing a document or raw data chunk ingested into IRIS.
    """
    id: str = Field(..., description="Unique identifier for the ingested document.")
    filename: str = Field(..., description="Original name of the ingested file.")
    file_type: str = Field(..., description="Format type of the file (e.g., pdf, txt, csv).")
    raw_content: str = Field(..., description="Extracted raw text content from the file.")
    processed_content: Optional[str] = Field(default=None, description="Preprocessed/cleaned text content (if applicable).")
    ingested_at: datetime = Field(..., description="Timestamp of when the document was ingested.")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary metadata attributes linked to the document.")
