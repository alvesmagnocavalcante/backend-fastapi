# app/routers/jobs.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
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
    approval_status: Optional[str] = None,
    context_id: Optional[str] = None,
    tenant: TenantContext = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    """Lista jobs do tenant"""
    query = select(AAPJob).where(AAPJob.tenant_id == tenant.tenant_id)
    
    if status_filter:
        query = query.where(AAPJob.status == status_filter)
    
    if approval_status:
        query = query.where(AAPJob.approval_status == approval_status)
    
    if context_id:
        query = query.where(AAPJob.context_id == context_id)
    
    query = query.order_by(AAPJob.created_at.desc())
    
    result = await db.execute(query)
    jobs = result.scalars().all()
    
    return jobs

@router.post("/", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job: JobCreate,
    tenant: TenantContext = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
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
    await db.commit()
    await db.refresh(db_job)
    
    return db_job

@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    tenant: TenantContext = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    """Estatísticas do tenant"""
    # Total
    total_query = select(func.count(AAPJob.id)).where(
        AAPJob.tenant_id == tenant.tenant_id
    )
    result = await db.execute(total_query)
    total = result.scalar() or 0
    
    # Por status
    status_query = select(
        AAPJob.status,
        func.count(AAPJob.id)
    ).where(
        AAPJob.tenant_id == tenant.tenant_id
    ).group_by(AAPJob.status)
    
    result = await db.execute(status_query)
    by_status = {status_val: count for status_val, count in result.all()}
    
    # Por approval status
    approval_query = select(
        AAPJob.approval_status,
        func.count(AAPJob.id)
    ).where(
        AAPJob.tenant_id == tenant.tenant_id
    ).group_by(AAPJob.approval_status)
    
    result = await db.execute(approval_query)
    by_approval = {approval_val: count for approval_val, count in result.all()}
    
    # Pending
    pending_query = select(func.count(AAPJob.id)).where(
        AAPJob.tenant_id == tenant.tenant_id,
        AAPJob.status == "AWAITING_APPROVAL"
    )
    result = await db.execute(pending_query)
    pending = result.scalar() or 0
    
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
    db: AsyncSession = Depends(get_db)
):
    """Detalhes do job"""
    query = select(AAPJob).where(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    )
    
    result = await db.execute(query)
    job = result.scalar_one_or_none()
    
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
    db: AsyncSession = Depends(get_db)
):
    """Edita job antes da aprovação"""
    query = select(AAPJob).where(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    )
    
    result = await db.execute(query)
    job = result.scalar_one_or_none()
    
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
    if "original_data" not in job.meta_data:  # ← MUDANÇA
        job.meta_data["original_data"] = {
            "meta_data": job.meta_data.copy(),
            "artifacts": job.artifacts.copy()
        }
        job.meta_data["edited"] = True
        job.meta_data["edited_at"] = datetime.utcnow().isoformat()
    
    if updates.meta_data is not None:  # ← MUDANÇA
        job.meta_data.update(updates.meta_data)
    
    if updates.artifacts is not None:
        job.artifacts.update(updates.artifacts)
    
    job.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(job)
    
    return job

@router.post("/{job_id}/approval")
async def approval_action(
    job_id: UUID,
    approval: JobApproval,
    tenant: TenantContext = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    """Aprova ou rejeita job"""
    query = select(AAPJob).where(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    )
    
    result = await db.execute(query)
    job = result.scalar_one_or_none()
    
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
        
        await db.commit()
        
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
            job.meta_data["rejection_reason"] = approval.reason  # ← MUDANÇA
        
        await db.commit()
        
        return {
            "message": "Job rejeitado",
            "job_id": str(job.id),
            "status": job.status
        }

@router.get("/{job_id}/status")
async def get_job_status(
    job_id: UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    """Status do job no AAP"""
    query = select(AAPJob).where(
        AAPJob.id == job_id,
        AAPJob.tenant_id == tenant.tenant_id
    )
    
    result = await db.execute(query)
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado"
        )
    
    aap_job_id = job.meta_data.get("aap_job_id")  # ← MUDANÇA
    
    if not aap_job_id:
        return {
            "job_id": str(job.id),
            "status": job.status,
            "message": "Job ainda não foi executado no AAP"
        }
    
    return {
        "job_id": str(job.id),
        "status": job.status,
        "aap_job_id": aap_job_id
    }