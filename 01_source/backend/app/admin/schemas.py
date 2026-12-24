"""Admin API schemas for audit logs and user role governance."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str | None
    user_email: str | None
    user_role: str | None
    action: str
    resource_type: str
    resource_id: str | None
    status: str
    details: dict[str, Any]
    ip_address: str | None
    created_at: datetime


class UserRoleUpdateRequest(BaseModel):
    role: Literal["admin", "analyst", "viewer"]
    is_active: bool | None = None


class RuntimeLLMUpdateRequest(BaseModel):
    provider: Literal["deterministic_offline", "gemini", "openai_compatible", "local_ollama"]
    model: str | None = None


class RuntimeLLMUpdateResponse(BaseModel):
    llm_provider: str
    llm_model: str
