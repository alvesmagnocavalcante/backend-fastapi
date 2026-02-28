# app/schemas.py
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID

# Auth
class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"
    username: str

class RefreshRequest(BaseModel):
    refresh_token: str

# Jobs
class JobCreate(BaseModel):
    cluster_name: str = "aap"
    job_id: str
    initiator: str
    context_id: Optional[str] = None
    approval_required: bool = False
    meta_data: Dict[str, Any] = {}  # ← RENOMEADO
    artifacts: Dict[str, Any] = {}

class JobUpdate(BaseModel):
    meta_data: Optional[Dict[str, Any]] = None  # ← RENOMEADO
    artifacts: Optional[Dict[str, Any]] = None

class JobApproval(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")
    reason: Optional[str] = None
    template_id: Optional[str] = None

class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    tenant_id: str
    cluster_name: str
    job_id: str
    initiator: str
    context_id: Optional[str]
    status: str
    approval_required: bool
    approval_status: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    meta_data: Dict[str, Any]  # ← RENOMEADO
    artifacts: Dict[str, Any]

class StatsResponse(BaseModel):
    tenant_id: str
    total_jobs: int
    by_status: Dict[str, int]
    by_approval_status: Dict[str, int]
    pending_approval: int