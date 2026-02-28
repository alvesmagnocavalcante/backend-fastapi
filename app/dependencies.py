# app/dependencies.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from app.services.keycloak import KeycloakService
from app.schemas.auth import TenantInfo

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TenantInfo:
    """
    Extrai informações do usuário e tenant do token JWT
    """
    token = credentials.credentials
    
    try:
        user_info = KeycloakService.decode_token(token)
        return TenantInfo(**user_info)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_tenant_id(current_user: TenantInfo = Depends(get_current_user)) -> str:
    """
    Retorna apenas o tenant_id
    """
    return current_user.tenant_id