# app/middleware/audit.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from app.database import AsyncSessionLocal
from app.models.audit import AuditLog
import logging

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    """
    Middleware para auditoria automática de operações críticas
    """
    
    # Métodos e paths que devem ser auditados
    AUDIT_METHODS = ["POST", "PUT", "DELETE", "PATCH"]
    AUDIT_PATHS = [
        "/api/v1/approvals",
    ]
    
    async def dispatch(self, request: Request, call_next):
        # Verifica se deve auditar
        should_audit = (
            request.method in self.AUDIT_METHODS and
            any(request.url.path.startswith(path) for path in self.AUDIT_PATHS)
        )
        
        if not should_audit:
            return await call_next(request)
        
        # Captura informações antes do request
        tenant_id = getattr(request.state, 'tenant_id', 'unknown')
        username = getattr(request.state, 'username', 'unknown')
        
        # Processa request
        response = await call_next(request)
        
        # Audita apenas se foi bem-sucedido (2xx)
        if 200 <= response.status_code < 300:
            try:
                async with AsyncSessionLocal() as db:
                    # Determina ação baseado no método e path
                    action = self._determine_action(request)
                    
                    audit = AuditLog(
                        tenant_id=tenant_id,
                        user=username,
                        action=action,
                        resource_type="api_call",
                        resource_id=request.url.path,
                        details=f"{request.method} {request.url.path}",
                        ip_address=request.client.host
                    )
                    
                    db.add(audit)
                    await db.commit()
                    
            except Exception as e:
                logger.error(f"Erro ao criar audit log: {str(e)}")
        
        return response
    
    def _determine_action(self, request: Request) -> str:
        """Determina a ação baseado no método HTTP"""
        method_map = {
            "POST": "create",
            "PUT": "update",
            "PATCH": "update",
            "DELETE": "delete"
        }
        return method_map.get(request.method, "unknown")