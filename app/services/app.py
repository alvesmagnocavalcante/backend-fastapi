# app/services/aap.py
import httpx
from typing import Dict, Optional
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class AAPService:
    
    @staticmethod
    async def run_workflow(template_id: str, extra_vars: Optional[Dict] = None) -> Dict:
        """Executa workflow no AAP"""
        
        if settings.AAP_MOCK_MODE:
            # Mock para desenvolvimento
            return {
                'id': f'mock_{template_id}_12345',
                'status': 'running',
                'url': f'https://aap.example.com/jobs/12345'
            }
        
        url = f"{settings.AAP_URL}/api/v2/workflow_job_templates/{template_id}/launch/"
        
        payload = {}
        if extra_vars:
            payload['extra_vars'] = extra_vars
        
        try:
            async with httpx.AsyncClient(
                auth=(settings.AAP_USER, settings.AAP_PASSWORD),
                verify=settings.AAP_VERIFY_SSL
            ) as client:
                response = await client.post(url, json=payload, timeout=30)
                response.raise_for_status()
                return response.json()
                
        except Exception as e:
            logger.error(f"Erro ao executar workflow AAP: {str(e)}")
            raise
    
    @staticmethod
    async def get_job_status(job_id: str) -> Dict:
        """Consulta status de um job no AAP"""
        
        if settings.AAP_MOCK_MODE:
            # Mock para desenvolvimento
            return {
                'id': job_id,
                'status': 'successful',
                'started': '2026-02-12T16:30:00Z',
                'finished': '2026-02-12T16:35:00Z',
                'url': f'https://aap.example.com/jobs/{job_id}'
            }
        
        url = f"{settings.AAP_URL}/api/v2/workflow_jobs/{job_id}/"
        
        try:
            async with httpx.AsyncClient(
                auth=(settings.AAP_USER, settings.AAP_PASSWORD),
                verify=settings.AAP_VERIFY_SSL
            ) as client:
                response = await client.get(url, timeout=10)
                response.raise_for_status()
                return response.json()
                
        except Exception as e:
            logger.error(f"Erro ao consultar status AAP: {str(e)}")
            raise