# app/routers/jobs.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from app.database import get_db
from app.models import AAPJob
from app.schemas import JobCreate, JobUpdate, JobApproval, JobResponse, StatsResponse
from app.dependencies import get_current_tenant, TenantContext

router = APIRouter(prefix="/approvals", tags=["jobs"])

@router.get("/", response_model=List[JobResponse])
async def list_jobs(
    status_filter: Optional[str] = Query(None, alias="status"),
    approval_status: Optional[str] = Query(None),
    context_id: Optional[str] = None,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Lista jobs do tenant"""
    query = db.query(AAPJob).filter(AAPJob.tenant_id == tenant.tenant_id)
    
    if status_filter:
        query = query.filter(AAPJob.status == status_filter)
    
    if approval_status:
        query = query.filter(AAPJob.approval_status == approval_status)
    
    if context_id:
        query = query.filter(AAPJob.context_id == context_id)
    
    jobs = query.order_by(AAPJob.created_at.desc()).all()
    return jobs

@router.post("/", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job: JobCreate,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Cria novo job"""
    db_job = AAPJob(
        tenant_id=tenant.tenant_id,
        **job.model_dump()
    )
    
    if job.approval_required:
        db_job.status = "AWAITING_APPROVAL"
        db_job.approval_status = "PENDING"
    
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    
    return db_job

@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Estatísticas do tenant"""
    base_query = db.query(AAPJob).filter(AAPJob.tenant_id == tenant.tenant_id)
    
    total = base_query.count()
    
    # Por status
    by_status = {}
    status_counts = db.query(
        AAPJob.status,
        func.count(AAPJob.id)
    ).filter(
        AAPJob.tenant_id == tenant.tenant_id
    ).group_by(AAPJob.status).all()
    
    for status_val, count in status_counts:
        by_status[status_val] = count
    
    # Por approval status
    by_approval = {}
    approval_counts = db.query(
        AAPJob.approval_status,
        func.count(AAPJob.id)
    ).filter(
        AAPJob.tenant_id == tenant.tenant_id
    ).group_by(AAPJob.approval_status).all()
    
    for approval_val, count in approval_counts:
        by_approval[approval_val] = count
    
    pending = base_query.filter(AAPJob.status == "AWAITING_APPROVAL").count()
    
    return StatsResponse(
        tenant_id=tenant.tenant_id,
        total_jobs=total,
        by_status=by_status,
        by_approval_status=by_approval,
        pending_approval=pending
    )

@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Detalhes do job"""
    job = db.query(AAPJob).filter(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado"
        )
    
    return job

@router.put("/{job_id}/edit", response_model=JobResponse)
async def edit_job(
    job_id: UUID,
    updates: JobUpdate,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Edita job antes da aprovação"""
    job = db.query(AAPJob).filter(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado"
        )
    
    if job.status != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job não está aguardando aprovação"
        )
    
    # Salva dados originais
    if "original_data" not in job.metadata:
        job.metadata["original_data"] = {
            "metadata": job.metadata.copy(),
            "artifacts": job.artifacts.copy()
        }
        job.metadata["edited"] = True
        job.metadata["edited_at"] = datetime.utcnow().isoformat()
    
    if updates.metadata is not None:
        job.metadata.update(updates.metadata)
    
    if updates.artifacts is not None:
        job.artifacts.update(updates.artifacts)
    
    job.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(job)
    
    return job

@router.post("/{job_id}/approval")
async def approval_action(
    job_id: UUID,
    approval: JobApproval,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Aprova ou rejeita job"""
    job = db.query(AAPJob).filter(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado"
        )
    
    if job.status != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job não está aguardando aprovação"
        )
    
    if approval.action == "approve":
        job.status = "APPROVED"
        job.approval_status = "APPROVED"
        job.approved_by = tenant.username
        job.approved_at = datetime.utcnow()
        
        # TODO: Integração com AAP aqui
        # aap_response = await run_aap_workflow(...)
        # job.status = "RUNNING"
        # job.metadata["aap_job_id"] = aap_response["id"]
        
        db.commit()
        
        return {
            "message": "Job aprovado",
            "job_id": str(job.id),
            "status": job.status
        }
    
    else:  # reject
        job.status = "REJECTED"
        job.approval_status = "REJECTED"
        job.approved_by = tenant.username
        job.approved_at = datetime.utcnow()
        
        if approval.reason:
            job.metadata["rejection_reason"] = approval.reason
        
        db.commit()
        
        return {
            "message": "Job rejeitado",
            "job_id": str(job.id),
            "status": job.status
        }

@router.get("/{job_id}/status")
async def get_job_status(
    job_id: UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    """Status do job no AAP"""
    job = db.query(AAPJob).filter(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado"
        )
    
    aap_job_id = job.metadata.get("aap_job_id")
    
    if not aap_job_id:
        return {
            "job_id": str(job.id),
            "status": job.status,
            "message": "Job ainda não foi executado no AAP"
        }
    
    # TODO: Consultar AAP
    # aap_status = await get_aap_job_status(aap_job_id)
    
    return {
        "job_id": str(job.id),
        "status": job.status,
        "aap_job_id": aap_job_id
    }