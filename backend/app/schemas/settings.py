from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class UserSettingsUpdate(BaseModel):
    retention_hours: Optional[int] = Field(default=None, ge=1, le=8760)
    preferred_theme: Optional[str] = Field(default=None, pattern="^(light|dark)$")
    auto_delete_raw_files: Optional[bool] = None


class InstitutionalPolicyCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    organization: str = Field(default="Default Organization", min_length=2, max_length=160)
    content: str = Field(min_length=20, max_length=50000)


class InstitutionalPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    organization: str
    content: str
    is_active: bool
    created_at: datetime


class RagQueryRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10)


class RagQueryResponse(BaseModel):
    query: str
    retrieval_backend: str
    chunks: List[Dict[str, Any]]
