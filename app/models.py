# app/models.py
from sqlalchemy import Column, String, Boolean, DateTime, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid
from app.database import Base

class AAPJob(Base):
    __tablename__ = "aap_jobs"
    
    # Primary
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String(100), nullable=False, index=True)
    
    # Job info
    cluster_name = Column(String(30), nullable=False, default="aap")
    job_id = Column(String(50), nullable=False, index=True)
    initiator = Column(String(100), nullable=False)
    context_id = Column(String(100), index=True)
    
    # Status
    status = Column(String(30), nullable=False, default="CREATED", index=True)
    approval_required = Column(Boolean, default=False)
    approval_status = Column(String(30), default="NOT_REQUIRED")
    approved_by = Column(String(100))
    approved_at = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # JSON data (RENOMEADO de metadata para meta_data)
    meta_data = Column(JSON, default={}, name="metadata")  # ← MUDANÇA AQUI
    artifacts = Column(JSON, default={})
    
    __table_args__ = (
        Index('idx_tenant_status', 'tenant_id', 'status'),
        Index('idx_tenant_created', 'tenant_id', 'created_at'),
        {'extend_existing': True}
    )