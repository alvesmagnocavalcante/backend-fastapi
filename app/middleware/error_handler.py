# app/middleware/error_handler.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from fastapi import status
import logging
import traceback

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    Middleware para capturar e formatar erros globalmente
    """
    
    async def dispatch(self, request: Request, call_next):
        try:
            response = await call_next(request)
            return response
            
        except Exception as e:
            tenant_id = getattr(request.state, 'tenant_id', 'unknown')
            username = getattr(request.state, 'username', 'unknown')
            
            # Log completo do erro
            logger.error(
                f"[{tenant_id}] Erro não tratado - User: {username} - "
                f"Path: {request.url.path} - Error: {str(e)}\n"
                f"Traceback: {traceback.format_exc()}"
            )
            
            # Resposta formatada
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "detail": "Erro interno do servidor",
                    "error": str(e),
                    "path": request.url.path,
                    "tenant_id": tenant_id
                }
            )