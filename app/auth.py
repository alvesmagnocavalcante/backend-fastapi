# app/auth.py
import httpx
import jwt
from fastapi import HTTPException, status
from app.config import get_settings

settings = get_settings()

async def keycloak_login(username: str, password: str) -> dict:
    """Login via Keycloak"""
    url = f"{settings.KEYCLOAK_SERVER_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/token"
    
    data = {
        "grant_type": "password",
        "client_id": settings.KEYCLOAK_CLIENT_ID,
        "client_secret": settings.KEYCLOAK_CLIENT_SECRET,
        "username": username,
        "password": password,
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(url, data=data, timeout=10)
        
        if response.status_code == 200:
            return response.json()
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas"
        )

async def keycloak_refresh(refresh_token: str) -> dict:
    """Renova token"""
    url = f"{settings.KEYCLOAK_SERVER_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/token"
    
    data = {
        "grant_type": "refresh_token",
        "client_id": settings.KEYCLOAK_CLIENT_ID,
        "client_secret": settings.KEYCLOAK_CLIENT_SECRET,
        "refresh_token": refresh_token,
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(url, data=data, timeout=10)
        
        if response.status_code == 200:
            return response.json()
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token inválido"
        )

async def keycloak_logout(refresh_token: str):
    """Logout via Keycloak"""
    url = f"{settings.KEYCLOAK_SERVER_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/logout"
    
    data = {
        "client_id": settings.KEYCLOAK_CLIENT_ID,
        "client_secret": settings.KEYCLOAK_CLIENT_SECRET,
        "refresh_token": refresh_token,
    }
    
    async with httpx.AsyncClient() as client:
        await client.post(url, data=data, timeout=10)

def decode_token(token: str) -> dict:
    """Decodifica JWT do Keycloak"""
    try:
        # Em produção, valide a assinatura com a chave pública do Keycloak
        decoded = jwt.decode(
            token,
            options={"verify_signature": False},
            algorithms=[settings.JWT_ALGORITHM]
        )
        return decoded
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expirado"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido"
        )

def extract_tenant_id(token_data: dict) -> str:
    """Extrai tenant_id do token"""
    tenant_id = (
        token_data.get("tenant_id") or
        token_data.get("organization") or
        token_data.get("azp") or
        token_data.get("iss", "").split("/")[-1]
    )
    
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="tenant_id não encontrado no token"
        )
    
    return tenant_id