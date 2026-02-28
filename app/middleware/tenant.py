# app/middleware/tenant.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from app.services.keycloak import KeycloakService
from fastapi import status
from fastapi.responses import JSONResponse
import logging

logger = logging.getLogger(__name__)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware para extrair e validar tenant_id de cada request
    """
    
    # Rotas que não precisam de autenticação
    PUBLIC_PATHS = [
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
    ]
    
    async def dispatch(self, request: Request, call_next):
        # Ignora rotas públicas
        if any(request.url.path.startswith(path) for path in self.PUBLIC_PATHS):
            return await call_next(request)
        
        # Extrai token do header
        auth_header = request.headers.get("Authorization", "")
        
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Token não fornecido"}
            )
        
        token = auth_header.replace("Bearer ", "")
        
        try:
            # Decodifica token e extrai tenant_id
            user_info = KeycloakService.decode_token(token)
            
            # Injeta tenant_id e user_info no request.state
            request.state.tenant_id = user_info['tenant_id']
            request.state.username = user_info['username']
            request.state.user_info = user_info
            
            logger.debug(f"Request de tenant: {user_info['tenant_id']} - user: {user_info['username']}")
            
            response = await call_next(request)
            
            # Adiciona headers de tenant na resposta
            response.headers["X-Tenant-ID"] = user_info['tenant_id']
            
            return response
            
        except Exception as e:
            logger.error(f"Erro no TenantMiddleware: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": str(e)}
            )