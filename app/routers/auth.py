# app/routers/auth.py
from fastapi import APIRouter, HTTPException, status
from app.schemas import LoginRequest, TokenResponse, RefreshRequest
from app.auth import keycloak_login, keycloak_refresh, keycloak_logout

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Login via Keycloak"""
    data = await keycloak_login(request.username, request.password)
    
    return TokenResponse(
        access_token=data["access_token"],
        refresh_token=data["refresh_token"],
        expires_in=data["expires_in"],
        username=request.username
    )

@router.post("/refresh")
async def refresh_token(request: RefreshRequest):
    """Renova access token"""
    data = await keycloak_refresh(request.refresh_token)
    
    return {
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "expires_in": data["expires_in"]
    }

@router.post("/logout")
async def logout(request: RefreshRequest):
    """Logout"""
    await keycloak_logout(request.refresh_token)
    return {"message": "Logout realizado com sucesso"}