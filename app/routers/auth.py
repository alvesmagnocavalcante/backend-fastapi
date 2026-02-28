# app/routers/auth.py
from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    RefreshRequest,
    UserInfo
)
from app.services.keycloak import KeycloakService
from app.dependencies import get_current_user
from app.schemas.auth import TenantInfo

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Login via Keycloak"""
    return await KeycloakService.login(request.username, request.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: RefreshRequest):
    """Renova access token"""
    return await KeycloakService.refresh_token(request.refresh_token)


@router.post("/logout")
async def logout(request: RefreshRequest):
    """Logout do Keycloak"""
    await KeycloakService.logout(request.refresh_token)
    return {"message": "Logout realizado com sucesso"}


@router.get("/me", response_model=UserInfo)
async def get_user_info(current_user: TenantInfo = Depends(get_current_user)):
    """Retorna informações do usuário autenticado"""
    return UserInfo(
        username=current_user.username,
        email=current_user.email,
        tenant_id=current_user.tenant_id,
        realm=current_user.realm,
        roles=current_user.roles
    )