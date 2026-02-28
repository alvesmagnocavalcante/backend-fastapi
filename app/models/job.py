from sqlalchemy import Column, String, Boolean, DateTime, Index, JSON, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone
import uuid
from app.database import Base

class AAPJob(Base):
    __tablename__ = "aap_jobs"
    
    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Multitenancy
    tenant_id = Column(String(100), nullable=False, index=True)
    
    # Job Info
    cluster_name = Column(String(30), nullable=False, default="aap")
    job_id = Column(String(50), nullable=False, index=True)
    initiator = Column(String(100), nullable=False)
    context_id = Column(String(100), nullable=True, index=True)
    
    # Status
    status = Column(String(30), nullable=False, default="CREATED", index=True)
    
    # Approval
    approval_required = Column(Boolean, default=False)
    approval_status = Column(String(30), default="NOT_REQUIRED")
    approved_by = Column(String(100), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    
    # Timestamps (Ajustado para Python 3.12 usando timezone.utc)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # JSON Fields
    # Renomeado de 'metadata' para 'job_metadata' para evitar conflito com SQLAlchemy
    job_metadata = Column("metadata", JSON, default=dict)
    artifacts = Column(JSON, default=dict)
    
    # Indexes
    __table_args__ = (
        Index('idx_tenant_status', 'tenant_id', 'status'),
        Index('idx_tenant_created', 'tenant_id', 'created_at'),
        UniqueConstraint('tenant_id', 'job_id', name='uq_tenant_job_id'),
    )