# app/dependencies.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.auth import decode_token, extract_tenant_id

security = HTTPBearer()

class TenantContext:
    def __init__(self, tenant_id: str, username: str, token_data: dict):
        self.tenant_id = tenant_id
        self.username = username
        self.token_data = token_data

async def get_current_tenant(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TenantContext:
    """Extrai informações do tenant do token JWT"""
    token = credentials.credentials
    token_data = decode_token(token)
    
    tenant_id = extract_tenant_id(token_data)
    username = token_data.get("preferred_username", "unknown")
    
    return TenantContext(
        tenant_id=tenant_id,
        username=username,
        token_data=token_data
    )