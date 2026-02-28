# app/services/keycloak.py
import httpx
import jwt
from typing import Optional, Dict
from fastapi import HTTPException, status
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class KeycloakService:
    
    @staticmethod
    async def login(username: str, password: str) -> Dict:
        """Autentica usuário no Keycloak"""
        token_url = (
            f"{settings.KEYCLOAK_SERVER_URL}"
            f"/realms/{settings.KEYCLOAK_REALM}"
            f"/protocol/openid-connect/token"
        )
        
        data = {
            'grant_type': 'password',
            'client_id': settings.KEYCLOAK_CLIENT_ID,
            'client_secret': settings.KEYCLOAK_CLIENT_SECRET,
            'username': username,
            'password': password,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(token_url, data=data, timeout=10)
                
                if response.status_code == 200:
                    token_data = response.json()
                    return {
                        'access_token': token_data['access_token'],
                        'refresh_token': token_data['refresh_token'],
                        'expires_in': token_data['expires_in'],
                        'token_type': 'Bearer',
                        'username': username
                    }
                else:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Credenciais inválidas"
                    )
        except httpx.ConnectError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Keycloak não disponível"
            )
    
    @staticmethod
    async def refresh_token(refresh_token: str) -> Dict:
        """Renova access token"""
        token_url = (
            f"{settings.KEYCLOAK_SERVER_URL}"
            f"/realms/{settings.KEYCLOAK_REALM}"
            f"/protocol/openid-connect/token"
        )
        
        data = {
            'grant_type': 'refresh_token',
            'client_id': settings.KEYCLOAK_CLIENT_ID,
            'client_secret': settings.KEYCLOAK_CLIENT_SECRET,
            'refresh_token': refresh_token,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(token_url, data=data, timeout=10)
                
                if response.status_code == 200:
                    token_data = response.json()
                    return {
                        'access_token': token_data['access_token'],
                        'refresh_token': token_data['refresh_token'],
                        'expires_in': token_data['expires_in'],
                    }
                else:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Refresh token inválido"
                    )
        except httpx.ConnectError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Keycloak não disponível"
            )
    
    @staticmethod
    async def logout(refresh_token: str):
        """Logout do Keycloak"""
        logout_url = (
            f"{settings.KEYCLOAK_SERVER_URL}"
            f"/realms/{settings.KEYCLOAK_REALM}"
            f"/protocol/openid-connect/logout"
        )
        
        data = {
            'client_id': settings.KEYCLOAK_CLIENT_ID,
            'client_secret': settings.KEYCLOAK_CLIENT_SECRET,
            'refresh_token': refresh_token,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                await client.post(logout_url, data=data, timeout=10)
        except Exception as e:
            logger.error(f"Erro no logout: {str(e)}")
    
    @staticmethod
    def decode_token(token: str) -> Dict:
        """Decodifica JWT do Keycloak"""
        try:
            # Decodifica sem validar assinatura (para dev)
            # Em produção, use verify_signature=True com chave pública
            decoded = jwt.decode(
                token,
                options={"verify_signature": False},
                algorithms=["RS256"]
            )
            
            # Extrai tenant_id
            tenant_id = (
                decoded.get('tenant_id') or
                decoded.get('organization') or
                decoded.get('azp') or
                decoded.get('iss', '').split('/')[-1]
            )
            
            if not tenant_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="tenant_id não encontrado no token"
                )
            
            return {
                'username': decoded.get('preferred_username'),
                'email': decoded.get('email', ''),
                'tenant_id': tenant_id,
                'realm': decoded.get('iss', '').split('/')[-1],
                'client_id': decoded.get('azp'),
                'roles': decoded.get('realm_access', {}).get('roles', [])
            }
            
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expirado"
            )
        except jwt.InvalidTokenError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token inválido: {str(e)}"
            )