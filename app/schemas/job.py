# app/schemas/job.py
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class JobBase(BaseModel):
    cluster_name: str = "aap"
    job_id: str
    initiator: str
    context_id: Optional[str] = None
    approval_required: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)
    artifacts: Dict[str, Any] = Field(default_factory=dict)


class JobCreate(JobBase):
    pass


class JobEdit(BaseModel):
    metadata: Optional[Dict[str, Any]] = None
    artifacts: Optional[Dict[str, Any]] = None


class JobApproval(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")
    reason: Optional[str] = None
    template_id: Optional[str] = None


class JobResponse(JobBase):
    id: UUID
    tenant_id: str
    status: str
    approval_status: str
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class JobStats(BaseModel):
    tenant_id: str
    total_jobs: int
    by_status: Dict[str, int]
    by_approval_status: Dict[str, int]
    pending_approval: int