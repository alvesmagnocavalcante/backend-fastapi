# app/middleware/logging.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
import time
import logging

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware para logar todas as requisições
    """
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Informações do request
        tenant_id = getattr(request.state, 'tenant_id', 'anonymous')
        username = getattr(request.state, 'username', 'anonymous')
        
        logger.info(
            f"[{tenant_id}] {request.method} {request.url.path} "
            f"- User: {username} - IP: {request.client.host}"
        )
        
        # Processa request
        response = await call_next(request)
        
        # Calcula tempo de processamento
        process_time = time.time() - start_time
        
        logger.info(
            f"[{tenant_id}] {request.method} {request.url.path} "
            f"- Status: {response.status_code} - Time: {process_time:.3f}s"
        )
        
        # Adiciona header de tempo de processamento
        response.headers["X-Process-Time"] = str(process_time)
        
        return response