# app/middleware/rate_limit.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from fastapi import status
import time
from collections import defaultdict
from typing import Dict, Tuple
import logging

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware para rate limiting por tenant
    """
    
    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, list] = defaultdict(list)
    
    async def dispatch(self, request: Request, call_next):
        # Ignora rotas públicas
        if request.url.path in ["/", "/health", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Obtém tenant_id do request.state (injetado pelo TenantMiddleware)
        tenant_id = getattr(request.state, 'tenant_id', request.client.host)
        
        current_time = time.time()
        minute_ago = current_time - 60
        
        # Remove requisições antigas (mais de 1 minuto)
        self.requests[tenant_id] = [
            req_time for req_time in self.requests[tenant_id]
            if req_time > minute_ago
        ]
        
        # Verifica limite
        if len(self.requests[tenant_id]) >= self.requests_per_minute:
            logger.warning(f"Rate limit excedido para tenant: {tenant_id}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Limite de requisições excedido. Tente novamente em 1 minuto.",
                    "tenant_id": tenant_id,
                    "limit": self.requests_per_minute
                }
            )
        
        # Adiciona nova requisição
        self.requests[tenant_id].append(current_time)
        
        response = await call_next(request)
        
        # Adiciona headers de rate limit
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(
            self.requests_per_minute - len(self.requests[tenant_id])
        )
        response.headers["X-RateLimit-Reset"] = str(int(current_time + 60))
        
        return response