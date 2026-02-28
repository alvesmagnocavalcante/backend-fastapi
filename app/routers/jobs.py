# app/routers/jobs.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from uuid import UUID
from app.database import get_db
from app.models.job import AAPJob
from app.models.audit import AuditLog
from app.schemas.job import (
    JobCreate,
    JobResponse,
    JobEdit,
    JobApproval,
    JobStats
)
from app.dependencies import get_current_user, get_tenant_id
from app.schemas.auth import TenantInfo
from app.services.aap import AAPService
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/approvals", tags=["Jobs"])


@router.get("", response_model=List[JobResponse])
async def list_jobs(
    status_filter: Optional[str] = Query(None, alias="status"),
    approval_status: Optional[str] = Query(None),
    context_id: Optional[str] = None,
    tenant_id: str = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db)
):
    """Lista jobs do tenant com filtros"""
    
    query = select(AAPJob).where(AAPJob.tenant_id == tenant_id)
    
    if status_filter:
        query = query.where(AAPJob.status == status_filter)
    
    if approval_status:
        query = query.where(AAPJob.approval_status == approval_status)
    
    if context_id:
        query = query.where(AAPJob.context_id == context_id)
    
    query = query.order_by(AAPJob.created_at.desc())
    
    result = await db.execute(query)
    jobs = result.scalars().all()
    
    logger.info(f"Tenant {tenant_id}: listou {len(jobs)} jobs")
    
    return jobs


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job: JobCreate,
    current_user: TenantInfo = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Cria um novo job para o tenant"""
    
    # Cria job com tenant_id do usuário autenticado
    db_job = AAPJob(
        tenant_id=current_user.tenant_id,
        **job.model_dump()
    )
    
    # Define status inicial
    if job.approval_required:
        db_job.status = "AWAITING_APPROVAL"
        db_job.approval_status = "PENDING"
    
    db.add(db_job)
    await db.commit()
    await db.refresh(db_job)
    
    # Audit log
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user=current_user.username,
        action="create",
        resource_type="aap_job",
        resource_id=str(db_job.id),
        details=f"Job criado: {db_job.job_id}"
    )
    db.add(audit)
    await db.commit()
    
    logger.info(f"Tenant {current_user.tenant_id}: job criado {db_job.id}")
    
    return db_job


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    tenant_id: str = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db)
):
    """Obtém detalhes de um job"""
    
    result = await db.execute(
        select(AAPJob).where(
            AAPJob.id == job_id,
            AAPJob.tenant_id == tenant_id
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado ou sem permissão"
        )
    
    return job


@router.put("/{job_id}/edit", response_model=JobResponse)
async def edit_job(
    job_id: UUID,
    job_edit: JobEdit,
    current_user: TenantInfo = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Edita metadata/artifacts do job (antes da aprovação)"""
    
    result = await db.execute(
        select(AAPJob).where(
            AAPJob.id == job_id,
            AAPJob.tenant_id == current_user.tenant_id
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado ou sem permissão"
        )
    
    if job.status != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job não está aguardando aprovação"
        )
    
    # Salva dados originais
    if 'original_data' not in job.metadata:
        job.metadata['original_data'] = {
            'metadata': job.metadata.copy(),
            'artifacts': job.artifacts.copy()
        }
        job.metadata['edited'] = True
        job.metadata['edited_at'] = datetime.utcnow().isoformat()
    
    # Atualiza campos
    if job_edit.metadata is not None:
        job.metadata.update(job_edit.metadata)
    
    if job_edit.artifacts is not None:
        job.artifacts.update(job_edit.artifacts)
    
    job.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(job)
    
    # Audit log
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user=current_user.username,
        action="edit",
        resource_type="aap_job",
        resource_id=str(job.id),
        details=f"Job editado: {job.job_id}"
    )
    db.add(audit)
    await db.commit()
    
    return job


@router.post("/{job_id}/approval")
async def approve_or_reject_job(
    job_id: UUID,
    approval: JobApproval,
    current_user: TenantInfo = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Aprova ou rejeita um job"""
    
    result = await db.execute(
        select(AAPJob).where(
            AAPJob.id == job_id,
            AAPJob.tenant_id == current_user.tenant_id
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado ou sem permissão"
        )
    
    if job.status != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job não está aguardando aprovação"
        )
    
    if approval.action == "approve":
        # Aprova
        job.status = "APPROVED"
        job.approval_status = "APPROVED"
        job.approved_by = current_user.username
        job.approved_at = datetime.utcnow()
        
        await db.commit()
        
        # Audit log
        audit = AuditLog(
            tenant_id=current_user.tenant_id,
            user=current_user.username,
            action="approve",
            resource_type="aap_job",
            resource_id=str(job.id),
            details=f"Job aprovado: {job.job_id}"
        )
        db.add(audit)
        await db.commit()
        
        # Executa no AAP
        try:
            extra_vars = {
                **job.metadata,
                **job.artifacts,
                'tenant_id': current_user.tenant_id,
                'context_id': job.context_id,
                'job_uuid': str(job.id)
            }
            
            aap_response = await AAPService.run_workflow(
                template_id=approval.template_id,
                extra_vars=extra_vars
            )
            
            # Atualiza job
            job.status = "RUNNING"
            job.metadata['aap_execution_id'] = aap_response.get('id')
            job.metadata['aap_response'] = aap_response
            
            await db.commit()
            
            # Audit log execução
            audit = AuditLog(
                tenant_id=current_user.tenant_id,
                user=current_user.username,
                action="execute_aap",
                resource_type="aap_job",
                resource_id=str(job.id),
                details=f"Job executado no AAP: {aap_response.get('id')}"
            )
            db.add(audit)
            await db.commit()
            
            logger.info(f"Tenant {current_user.tenant_id}: job {job.id} aprovado e executado")
            
            return {
                "message": "Job aprovado e executado",
                "job_id": str(job.id),
                "aap_job_id": aap_response.get('id'),
                "status": job.status,
                "tenant_id": current_user.tenant_id
            }
            
        except Exception as e:
            logger.error(f"Erro ao executar no AAP: {str(e)}")
            job.status = "FAILED"
            job.metadata['error'] = str(e)
            await db.commit()
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Erro ao executar no AAP: {str(e)}"
            )
    
    else:  # reject
        job.status = "REJECTED"
        job.approval_status = "REJECTED"
        job.approved_by = current_user.username
        job.approved_at = datetime.utcnow()
        
        if approval.reason:
            job.metadata['rejection_reason'] = approval.reason
        
        await db.commit()
        
        # Audit log
        audit = AuditLog(
            tenant_id=current_user.tenant_id,
            user=current_user.username,
            action="reject",
            resource_type="aap_job",
            resource_id=str(job.id),
            details=f"Job rejeitado: {approval.reason or 'Sem motivo'}"
        )
        db.add(audit)
        await db.commit()
        
        logger.info(f"Tenant {current_user.tenant_id}: job {job.id} rejeitado")
        
        return {
            "message": "Job rejeitado",
            "job_id": str(job.id),
            "status": job.status,
            "tenant_id": current_user.tenant_id
        }


@router.get("/{job_id}/status")
async def get_job_status(
    job_id: UUID,
    current_user: TenantInfo = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Consulta status do job no AAP"""
    
    result = await db.execute(
        select(AAPJob).where(
            AAPJob.id == job_id,
            AAPJob.tenant_id == current_user.tenant_id
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado ou sem permissão"
        )
    
    aap_execution_id = job.metadata.get('aap_execution_id')
    
    if not aap_execution_id:
        return {
            "job_id": str(job.id),
            "status": job.status,
            "tenant_id": current_user.tenant_id,
            "message": "Job ainda não foi executado no AAP"
        }
    
    # Consulta AAP
    try:
        aap_status = await AAPService.get_job_status(aap_execution_id)
        
        # Mapeia status
        status_map = {
            'successful': 'COMPLETED',
            'failed': 'FAILED',
            'running': 'RUNNING',
            'pending': 'RUNNING',
        }
        
        new_status = status_map.get(aap_status.get('status'))
        
        if new_status and new_status != job.status:
            job.status = new_status
            
            if new_status == 'COMPLETED':
                job.artifacts.update(aap_status)
            elif new_status == 'FAILED':
                job.metadata['error'] = aap_status.get('result_traceback')
            
            await db.commit()
        
        return {
            "job_id": str(job.id),
            "tenant_id": current_user.tenant_id,
            "status": job.status,
            "aap_status": aap_status.get('status'),
            "started": aap_status.get('started'),
            "finished": aap_status.get('finished'),
            "url": aap_status.get('url')
        }
        
    except Exception as e:
        logger.error(f"Erro ao consultar AAP: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar status no AAP: {str(e)}"
        )


@router.get("/stats/summary", response_model=JobStats)
async def get_tenant_stats(
    tenant_id: str = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db)
):
    """Estatísticas do tenant"""
    
    # Total de jobs
    total_result = await db.execute(
        select(func.count(AAPJob.id)).where(AAPJob.tenant_id == tenant_id)
    )
    total_jobs = total_result.scalar()
    
    # Por status
    status_result = await db.execute(
        select(AAPJob.status, func.count(AAPJob.id))
        .where(AAPJob.tenant_id == tenant_id)
        .group_by(AAPJob.status)
    )
    by_status = {status: count for status, count in status_result.all()}
    
    # Por approval status
    approval_result = await db.execute(
        select(AAPJob.approval_status, func.count(AAPJob.id))
        .where(AAPJob.tenant_id == tenant_id)
        .group_by(AAPJob.approval_status)
    )
    by_approval_status = {status: count for status, count in approval_result.all()}
    
    # Pendentes
    pending_result = await db.execute(
        select(func.count(AAPJob.id))
        .where(
            AAPJob.tenant_id == tenant_id,
            AAPJob.status == "AWAITING_APPROVAL"
        )
    )
    pending_approval = pending_result.scalar()
    
    return JobStats(
        tenant_id=tenant_id,
        total_jobs=total_jobs,
        by_status=by_status,
        by_approval_status=by_approval_status,
        pending_approval=pending_approval
    )